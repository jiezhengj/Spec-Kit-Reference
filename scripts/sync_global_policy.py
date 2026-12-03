#!/usr/bin/env python3
"""Idempotently merge the fixed personal global policy block into a rule file.

Only Python's standard library is used. The source may come from a local file,
from stdin, or from the GitHub copy of ``GLOBAL_POLICY.md`` fetched through the
``gh`` CLI. The target keeps its UTF-8 BOM and line-ending style; everything
outside the ``SPEC-KIT-GLOBAL-POLICY`` fenced block is preserved byte for byte.
"""

from __future__ import annotations

import argparse
import base64
import codecs
import difflib
import os
import stat
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

START_MARKER = "<!-- SPEC-KIT-GLOBAL-POLICY:START -->"
END_MARKER = "<!-- SPEC-KIT-GLOBAL-POLICY:END -->"
DEFAULT_REPO = "jiezhengj/Spec-Kit-Reference"
DEFAULT_REF = "main"
POLICY_PATH = "GLOBAL_POLICY.md"
UTF8_BOM = codecs.BOM_UTF8


class SyncError(RuntimeError):
    """A safe, user-actionable sync error."""


@dataclass(frozen=True)
class SyncResult:
    status: str  # "up-to-date", "create", "append" or "update"
    path: Path
    current: str
    desired: str
    bom: bytes


@dataclass(frozen=True)
class TargetFile:
    path: Path
    exists: bool
    bom: bytes
    text: str
    eol: str


def normalize_newlines(text: str) -> str:
    """Return text with LF line endings, regardless of the original style."""
    return text.replace("\r\n", "\n").replace("\r", "\n")


def decode_source(raw: bytes, label: str) -> str:
    if raw.startswith(UTF8_BOM):
        raw = raw[len(UTF8_BOM) :]
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as error:
        raise SyncError(f"{label}不是有效的 UTF-8：{error}") from error
    return normalize_newlines(text)


def extract_block(text: str) -> str:
    """Extract the single fenced policy block, including both markers."""
    starts = text.count(START_MARKER)
    ends = text.count(END_MARKER)
    if starts == 0 and ends == 0:
        raise SyncError("来源中缺少 SPEC-KIT-GLOBAL-POLICY 固定标记。")
    if starts != 1 or ends != 1:
        raise SyncError(
            "来源中的 SPEC-KIT-GLOBAL-POLICY 标记必须恰好各出现一次；"
            f"当前 START={starts}、END={ends}。"
        )
    start = text.index(START_MARKER)
    end = text.index(END_MARKER)
    if end < start:
        raise SyncError("来源中的 END 标记位于 START 标记之前，无法确定规则块边界。")
    return text[start : end + len(END_MARKER)]


def read_target(path: Path) -> TargetFile:
    if not path.exists():
        return TargetFile(path=path, exists=False, bom=b"", text="", eol="\n")
    if path.is_dir():
        raise SyncError(f"目标路径是目录而不是文件：{path}")
    raw = path.read_bytes()
    bom = b""
    body = raw
    if raw.startswith(UTF8_BOM):
        bom = UTF8_BOM
        body = raw[len(UTF8_BOM) :]
    try:
        text = body.decode("utf-8")
    except UnicodeDecodeError as error:
        raise SyncError(f"目标文件不是有效的 UTF-8，已停止且未修改：{path}（{error}）") from error
    eol = "\r\n" if "\r\n" in text else "\n"
    return TargetFile(path=path, exists=True, bom=bom, text=text, eol=eol)


def plan_merge(target: TargetFile, source_block_lf: str) -> SyncResult:
    """Compute the merge outcome without touching the filesystem."""
    if not target.exists:
        desired = source_block_lf.rstrip("\n") + "\n"
        return SyncResult("create", target.path, "", desired, target.bom)

    block = source_block_lf.replace("\n", target.eol).rstrip("\r\n")
    text = target.text
    starts = text.count(START_MARKER)
    ends = text.count(END_MARKER)

    if starts == 0 and ends == 0:
        prefix = text
        if prefix:
            if not prefix.endswith(("\n", "\r")):
                prefix += target.eol
            prefix += target.eol
        desired = prefix + block + target.eol
        return SyncResult("append", target.path, text, desired, target.bom)

    if starts == 1 and ends == 1:
        start = text.index(START_MARKER)
        end = text.index(END_MARKER)
        if end < start:
            raise SyncError(
                "目标文件中的 END 标记位于 START 标记之前，已停止且未修改："
                f"{target.path}"
            )
        region_end = end + len(END_MARKER)
        if text[start:region_end] == block:
            return SyncResult("up-to-date", target.path, text, text, target.bom)
        desired = text[:start] + block + text[region_end:]
        return SyncResult("update", target.path, text, desired, target.bom)

    raise SyncError(
        "目标文件中的 SPEC-KIT-GLOBAL-POLICY 标记异常（必须恰好各出现一次）；"
        f"当前 START={starts}、END={ends}，已停止且未修改：{target.path}"
    )


def write_target(target: TargetFile, result: SyncResult) -> None:
    """Atomically replace the target while preserving its permission bits."""
    data = result.bom + result.desired.encode("utf-8")
    parent = target.path.parent
    parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=f".{target.path.name}.", dir=str(parent))
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
        if target.exists:
            os.chmod(temporary, stat.S_IMODE(target.path.stat().st_mode))
        os.replace(temporary, target.path)
    except BaseException:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise


def fetch_github_policy(repo: str, ref: str) -> bytes:
    endpoint = f"repos/{repo}/contents/{POLICY_PATH}?ref={ref}"
    command = ["gh", "api", endpoint, "--jq", ".content"]
    try:
        completed = subprocess.run(
            command,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
    except FileNotFoundError as error:
        raise SyncError(
            "未找到 gh CLI；请安装并登录 GitHub CLI，或改用 --source 指定本地来源。"
        ) from error
    except OSError as error:
        raise SyncError(f"无法启动 gh CLI：{error}") from error

    if completed.returncode != 0:
        detail = (completed.stderr or completed.stdout or "").strip()
        raise SyncError(
            f"gh api 拉取 {repo}@{ref} 失败（退出码 {completed.returncode}）：{detail}"
        )

    payload = completed.stdout.strip()
    if not payload:
        raise SyncError(f"gh api 拉取 {repo}@{ref} 返回了空内容。")
    try:
        return base64.b64decode("".join(payload.split()), validate=True)
    except ValueError as error:
        raise SyncError(f"gh 返回的内容无法按 base64 解码：{error}") from error


def load_source_bytes(args: argparse.Namespace) -> bytes:
    if args.source is not None:
        if args.source == "-":
            buffer = getattr(sys.stdin, "buffer", None)
            if buffer is not None:
                return buffer.read()
            return sys.stdin.read().encode("utf-8")
        path = Path(args.source).expanduser()
        try:
            return path.read_bytes()
        except OSError as error:
            raise SyncError(f"无法读取来源文件 {path}：{error}") from error
    return fetch_github_policy(args.repo, args.ref)


def print_diff(result: SyncResult) -> None:
    before = result.current.splitlines()
    after = result.desired.splitlines()
    diff = difflib.unified_diff(
        before,
        after,
        fromfile="/dev/null" if result.status == "create" else str(result.path),
        tofile=str(result.path) + " (desired)",
        lineterm="",
    )
    rendered = list(diff)
    if rendered:
        print("\n".join(rendered))


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Idempotently merge the personal global SPEC-KIT-GLOBAL-POLICY block."
    )
    parser.add_argument("--target", required=True, help="Global rule file to update.")
    source = parser.add_mutually_exclusive_group()
    source.add_argument(
        "--from-github",
        action="store_true",
        help=f"Fetch {POLICY_PATH} from GitHub via the gh CLI (default).",
    )
    source.add_argument(
        "--source",
        metavar="PATH",
        help="Read the policy block from a local file; use - for stdin.",
    )
    parser.add_argument("--repo", default=DEFAULT_REPO, help="GitHub repository for --from-github.")
    parser.add_argument("--ref", default=DEFAULT_REF, help="Git ref for --from-github.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--check",
        action="store_true",
        help="Only report the status and diff (default).",
    )
    mode.add_argument(
        "--apply",
        action="store_true",
        help="Write the merged result atomically.",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    args = parse_args(argv)
    if sys.version_info < (3, 10):
        print("错误：本脚本需要 Python 3.10 或更高版本。", file=sys.stderr)
        return 1

    apply = bool(args.apply)
    try:
        raw = load_source_bytes(args)
        source_text = decode_source(raw, "来源")
        block = extract_block(source_text)
        target = read_target(Path(args.target).expanduser())
        result = plan_merge(target, block)
    except SyncError as error:
        print(f"错误：{error}", file=sys.stderr)
        return 1
    except OSError as error:
        print(f"错误：{error}", file=sys.stderr)
        return 1

    print(f"{result.status}: {result.path}")
    if result.status != "up-to-date":
        print_diff(result)

    if not apply:
        return 0 if result.status == "up-to-date" else 2

    if result.status == "up-to-date":
        return 0

    try:
        write_target(target, result)
    except OSError as error:
        print(f"错误：写入 {result.path} 失败：{error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

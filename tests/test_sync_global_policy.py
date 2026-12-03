"""Focused tests for the idempotent global policy sync script."""

from __future__ import annotations

import base64
import codecs
import contextlib
import io
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import sync_global_policy as sync


START = sync.START_MARKER
END = sync.END_MARKER
BOM = codecs.BOM_UTF8


def policy_block(body: str = "规则内容") -> str:
    """A source block with LF endings and a trailing newline after END."""
    return f"{START}\n\n# 规则\n\n{body}\n\n{END}\n"


def completed(stdout: str = "", returncode: int = 0, stderr: str = "") -> subprocess.CompletedProcess:
    return subprocess.CompletedProcess(
        args=["gh"], returncode=returncode, stdout=stdout, stderr=stderr
    )


def github_payload(text: str) -> str:
    """Mimic gh's ``--jq .content`` base64 output, wrapped like GitHub does."""
    encoded = base64.b64encode(text.encode("utf-8")).decode("ascii")
    return "\n".join(encoded[i : i + 60] for i in range(0, len(encoded), 60)) + "\n"


class SyncTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self._temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self._temporary.cleanup)
        self.root = Path(self._temporary.name)

    def write(self, name: str, content: bytes) -> Path:
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        return path

    def source_file(self, body: str = "规则内容") -> Path:
        return self.write("source.md", policy_block(body).encode("utf-8"))

    def run_main(self, *args: str, stdin_text: str | None = None):
        stdout = io.StringIO()
        stderr = io.StringIO()
        with contextlib.ExitStack() as stack:
            stack.enter_context(contextlib.redirect_stdout(stdout))
            stack.enter_context(contextlib.redirect_stderr(stderr))
            if stdin_text is not None:
                stack.enter_context(patch.object(sync.sys, "stdin", io.StringIO(stdin_text)))
            code = sync.main(list(args))
        return code, stdout.getvalue(), stderr.getvalue()


class CreateTests(SyncTestCase):
    def test_check_reports_create_without_writing(self) -> None:
        target = self.root / "nested" / "AGENTS.md"
        code, out, err = self.run_main(
            "--source", str(self.source_file()), "--target", str(target), "--check"
        )
        self.assertEqual(code, 2)
        self.assertIn("create:", out)
        self.assertIn("+" + START, out)
        self.assertEqual(err, "")
        self.assertFalse(target.exists())

    def test_apply_creates_parents_and_uses_lf(self) -> None:
        target = self.root / "nested" / "deep" / "AGENTS.md"
        code, out, _ = self.run_main(
            "--source", str(self.source_file()), "--target", str(target), "--apply"
        )
        self.assertEqual(code, 0)
        self.assertIn("create:", out)
        expected = policy_block().rstrip("\n") + "\n"
        self.assertEqual(target.read_bytes(), expected.encode("utf-8"))

    def test_target_tilde_is_expanded(self) -> None:
        target = self.root / "home" / "AGENTS.md"
        with patch.dict(os.environ, {"HOME": str(self.root / "home")}):
            code, _, _ = self.run_main(
                "--source", str(self.source_file()), "--target", "~/AGENTS.md", "--apply"
            )
        self.assertEqual(code, 0)
        self.assertTrue(target.exists())


class AppendTests(SyncTestCase):
    def test_empty_file_gets_block_and_single_newline(self) -> None:
        target = self.write("AGENTS.md", b"")
        code, out, _ = self.run_main(
            "--source", str(self.source_file()), "--target", str(target), "--apply"
        )
        self.assertEqual(code, 0)
        self.assertIn("append:", out)
        self.assertEqual(target.read_bytes(), (policy_block().rstrip("\n") + "\n").encode("utf-8"))

    def test_content_without_trailing_newline_gets_separator(self) -> None:
        target = self.write("AGENTS.md", "旧规则".encode("utf-8"))
        code, _, _ = self.run_main(
            "--source", str(self.source_file()), "--target", str(target), "--apply"
        )
        self.assertEqual(code, 0)
        expected = "旧规则\n\n" + policy_block().rstrip("\n") + "\n"
        self.assertEqual(target.read_bytes(), expected.encode("utf-8"))

    def test_content_with_trailing_newline_gets_blank_line(self) -> None:
        target = self.write("AGENTS.md", "旧规则\n".encode("utf-8"))
        code, _, _ = self.run_main(
            "--source", str(self.source_file()), "--target", str(target), "--apply"
        )
        self.assertEqual(code, 0)
        expected = "旧规则\n\n" + policy_block().rstrip("\n") + "\n"
        self.assertEqual(target.read_bytes(), expected.encode("utf-8"))

    def test_check_only_does_not_write(self) -> None:
        original = "旧规则\n".encode("utf-8")
        target = self.write("AGENTS.md", original)
        code, out, _ = self.run_main(
            "--source", str(self.source_file()), "--target", str(target), "--check"
        )
        self.assertEqual(code, 2)
        self.assertIn("append:", out)
        self.assertEqual(target.read_bytes(), original)

    def test_bom_and_crlf_are_preserved_on_append(self) -> None:
        target = self.write("AGENTS.md", BOM + "旧规则\r\n".encode("utf-8"))
        code, _, _ = self.run_main(
            "--source", str(self.source_file()), "--target", str(target), "--apply"
        )
        self.assertEqual(code, 0)
        block_crlf = policy_block().replace("\n", "\r\n").rstrip("\r\n")
        expected = BOM + ("旧规则\r\n\r\n" + block_crlf + "\r\n").encode("utf-8")
        self.assertEqual(target.read_bytes(), expected)


class ReplaceTests(SyncTestCase):
    def test_identical_block_is_up_to_date_and_not_rewritten(self) -> None:
        original = BOM + policy_block().replace("\n", "\r\n").encode("utf-8")
        target = self.write("AGENTS.md", original)
        before = target.stat()
        code, out, _ = self.run_main(
            "--source", str(self.source_file()), "--target", str(target), "--check"
        )
        self.assertEqual(code, 0)
        self.assertIn("up-to-date:", out)
        code, out, _ = self.run_main(
            "--source", str(self.source_file()), "--target", str(target), "--apply"
        )
        self.assertEqual(code, 0)
        self.assertEqual(target.read_bytes(), original)
        self.assertEqual(target.stat().st_mtime_ns, before.st_mtime_ns)

    def test_outdated_block_is_replaced_and_outside_bytes_kept(self) -> None:
        old_block = policy_block("旧规则").replace("\n", "\r\n").rstrip("\r\n")
        original = BOM + ("前置\r\n" + old_block + "\r\n后置\r\n").encode("utf-8")
        target = self.write("AGENTS.md", original)
        new_block = policy_block("新规则").replace("\n", "\r\n").rstrip("\r\n")
        expected = BOM + ("前置\r\n" + new_block + "\r\n后置\r\n").encode("utf-8")

        code, out, _ = self.run_main(
            "--source", str(self.source_file("新规则")), "--target", str(target), "--apply"
        )
        self.assertEqual(code, 0)
        self.assertIn("update:", out)
        self.assertEqual(target.read_bytes(), expected)

    def test_update_check_reports_diff_without_writing(self) -> None:
        old_block = policy_block("旧规则").replace("\n", "\r\n").rstrip("\r\n")
        original = BOM + ("前置\r\n" + old_block + "\r\n").encode("utf-8")
        target = self.write("AGENTS.md", original)
        code, out, _ = self.run_main(
            "--source", str(self.source_file("新规则")), "--target", str(target), "--check"
        )
        self.assertEqual(code, 2)
        self.assertIn("update:", out)
        self.assertIn("-旧规则", out)
        self.assertIn("+新规则", out)
        self.assertEqual(target.read_bytes(), original)

    def test_permission_bits_are_preserved(self) -> None:
        target = self.write(
            "AGENTS.md",
            (policy_block("旧规则") + "\n").encode("utf-8"),
        )
        os.chmod(target, 0o640)
        code, _, _ = self.run_main(
            "--source", str(self.source_file("新规则")), "--target", str(target), "--apply"
        )
        self.assertEqual(code, 0)
        self.assertEqual(target.stat().st_mode & 0o777, 0o640)


class MarkerErrorTests(SyncTestCase):
    def assert_error_and_unchanged(self, content: bytes) -> None:
        target = self.write("AGENTS.md", content)
        code, _, err = self.run_main(
            "--source", str(self.source_file()), "--target", str(target), "--apply"
        )
        self.assertEqual(code, 1)
        self.assertIn("错误：", err)
        self.assertEqual(target.read_bytes(), content)

    def test_only_start_marker(self) -> None:
        self.assert_error_and_unchanged(f"前置\n{START}\n内容\n".encode("utf-8"))

    def test_only_end_marker(self) -> None:
        self.assert_error_and_unchanged(f"前置\n{END}\n内容\n".encode("utf-8"))

    def test_inverted_markers(self) -> None:
        self.assert_error_and_unchanged(f"{END}\n内容\n{START}\n".encode("utf-8"))

    def test_duplicate_markers(self) -> None:
        self.assert_error_and_unchanged(
            (policy_block() + "\n" + policy_block()).encode("utf-8")
        )

    def test_invalid_utf8_target(self) -> None:
        target = self.write("AGENTS.md", b"\xff\xfe\x00bad")
        code, _, err = self.run_main(
            "--source", str(self.source_file()), "--target", str(target), "--apply"
        )
        self.assertEqual(code, 1)
        self.assertIn("UTF-8", err)
        self.assertEqual(target.read_bytes(), b"\xff\xfe\x00bad")

    def test_target_is_directory(self) -> None:
        directory = self.root / "AGENTS.md"
        directory.mkdir()
        code, _, err = self.run_main(
            "--source", str(self.source_file()), "--target", str(directory), "--apply"
        )
        self.assertEqual(code, 1)
        self.assertIn("目录", err)


class SourceTests(SyncTestCase):
    def test_source_missing_markers_fails(self) -> None:
        source = self.write("source.md", b"no markers here\n")
        target = self.root / "AGENTS.md"
        code, _, err = self.run_main("--source", str(source), "--target", str(target), "--check")
        self.assertEqual(code, 1)
        self.assertIn("缺少", err)
        self.assertFalse(target.exists())

    def test_source_duplicate_markers_fails(self) -> None:
        source = self.write("source.md", (policy_block() + policy_block()).encode("utf-8"))
        code, _, err = self.run_main(
            "--source", str(source), "--target", str(self.root / "AGENTS.md"), "--check"
        )
        self.assertEqual(code, 1)
        self.assertIn("START=2", err)

    def test_source_from_stdin(self) -> None:
        target = self.root / "AGENTS.md"
        code, out, _ = self.run_main(
            "--source", "-", "--target", str(target), "--apply", stdin_text=policy_block()
        )
        self.assertEqual(code, 0)
        self.assertIn("create:", out)
        self.assertTrue(target.exists())

    def test_crlf_source_is_normalized(self) -> None:
        source = self.write("source.md", policy_block().replace("\n", "\r\n").encode("utf-8"))
        target = self.root / "AGENTS.md"
        code, _, _ = self.run_main("--source", str(source), "--target", str(target), "--apply")
        self.assertEqual(code, 0)
        self.assertEqual(target.read_bytes(), (policy_block().rstrip("\n") + "\n").encode("utf-8"))

    def test_default_source_is_github(self) -> None:
        target = self.root / "AGENTS.md"
        with patch.object(
            sync.subprocess, "run", return_value=completed(github_payload(policy_block()))
        ) as run:
            code, out, _ = self.run_main("--target", str(target), "--apply")
        self.assertEqual(code, 0)
        self.assertIn("create:", out)
        self.assertTrue(target.exists())
        command = run.call_args.args[0]
        self.assertEqual(command[0], "gh")
        self.assertIn("repos/jiezhengj/Spec-Kit-Reference/contents/GLOBAL_POLICY.md?ref=main", command)


class GithubTests(SyncTestCase):
    def test_from_github_apply_success(self) -> None:
        target = self.root / "AGENTS.md"
        with patch.object(
            sync.subprocess, "run", return_value=completed(github_payload(policy_block()))
        ):
            code, out, _ = self.run_main(
                "--from-github",
                "--repo",
                "owner/repo",
                "--ref",
                "dev",
                "--target",
                str(target),
                "--apply",
            )
        self.assertEqual(code, 0)
        self.assertIn("create:", out)
        self.assertEqual(target.read_bytes(), (policy_block().rstrip("\n") + "\n").encode("utf-8"))

    def test_from_github_uses_repo_and_ref(self) -> None:
        target = self.root / "AGENTS.md"
        with patch.object(
            sync.subprocess, "run", return_value=completed(github_payload(policy_block()))
        ) as run:
            self.run_main(
                "--from-github",
                "--repo",
                "owner/repo",
                "--ref",
                "dev",
                "--target",
                str(target),
                "--check",
            )
        command = run.call_args.args[0]
        self.assertIn("repos/owner/repo/contents/GLOBAL_POLICY.md?ref=dev", command)

    def test_from_github_command_failure(self) -> None:
        target = self.root / "AGENTS.md"
        with patch.object(
            sync.subprocess,
            "run",
            return_value=completed(returncode=1, stderr="gh: authentication required"),
        ):
            code, _, err = self.run_main("--from-github", "--target", str(target), "--check")
        self.assertEqual(code, 1)
        self.assertIn("authentication required", err)

    def test_from_github_missing_cli(self) -> None:
        target = self.root / "AGENTS.md"
        with patch.object(sync.subprocess, "run", side_effect=FileNotFoundError("gh")):
            code, _, err = self.run_main("--from-github", "--target", str(target), "--check")
        self.assertEqual(code, 1)
        self.assertIn("gh CLI", err)

    def test_from_github_empty_or_invalid_base64(self) -> None:
        target = self.root / "AGENTS.md"
        with patch.object(sync.subprocess, "run", return_value=completed("")):
            code, _, err = self.run_main("--from-github", "--target", str(target), "--check")
        self.assertEqual(code, 1)
        self.assertIn("空内容", err)

        with patch.object(sync.subprocess, "run", return_value=completed("not base64!!")):
            code, _, err = self.run_main("--from-github", "--target", str(target), "--check")
        self.assertEqual(code, 1)
        self.assertIn("base64", err)

    def test_source_and_from_github_are_mutually_exclusive(self) -> None:
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as raised:
            sync.parse_args(
                ["--from-github", "--source", "x", "--target", "y"]
            )
        self.assertEqual(raised.exception.code, 2)


if __name__ == "__main__":
    unittest.main()

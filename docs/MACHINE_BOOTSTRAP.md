# 适用场景

本页用于两种确定性操作，二者步骤相同：

- 新电脑第一次做整机初始化：安装并确认工具链，然后把个人全局规则写入实际加载的规则文件。
- 已初始化电脑同步最新全局规则：重复执行同一流程，只做差异检查并按需更新。

执行者是 Agent，但每一步都要向用户报告结果；涉及安装、升级或写盘时先取得用户明确同意。本流程不需要在本机克隆或保留 `SpecKitReference` 目录，所有资源都从 GitHub 远端按需拉取。

# 触发方式

用户提出“新电脑总初始化”或“同步全局规则”时，先用 `gh` 拉取本页：

~~~bash
gh api -H "Accept: application/vnd.github.raw" \
  "repos/jiezhengj/Spec-Kit-Reference/contents/docs/MACHINE_BOOTSTRAP.md?ref=main"
~~~

若当前环境不支持 `Accept: application/vnd.github.raw`，改用默认 JSON 并解码 `content`：

~~~bash
gh api "repos/jiezhengj/Spec-Kit-Reference/contents/docs/MACHINE_BOOTSTRAP.md?ref=main" \
  --jq .content \
  | python3 -c "import base64, sys; sys.stdout.write(base64.b64decode(sys.stdin.read()).decode('utf-8'))"
~~~

反复执行本页是安全的：下文所有检查都是幂等的，已经满足条件时不再改动任何文件。

# 前置环境检查

先逐项检查，记录版本；不要假设命令存在：

~~~bash
git --version
gh --version
gh auth status
python3 --version
uv --version
~~~

检查规则：

- `git` 缺失：报告缺失，暂停需要仓库操作的部分。
- `gh` 缺失：报告缺失，暂停初始化，因为本流程与远端规则都依赖它。
- `gh` 未登录或认证失效：在本机终端运行 `gh auth login`，完成后再运行 `gh auth status` 确认。
- `python3` 缺失时尝试 `python --version`；版本必须不低于 3.10。Windows 也可用 `py -3 --version`。
- `uv` 缺失：询问用户是否安装；用户同意后再继续安装 Specify CLI。

# 安装或升级 Specify CLI

先检查是否已有 CLI：

~~~bash
specify --version
~~~

未安装时，向用户说明用途并取得同意后运行：

~~~bash
uv tool install specify-cli
~~~

已安装时检查更新：

~~~bash
specify self check
~~~

发现新版本时，先告知可用版本并取得明确批准，再运行：

~~~bash
specify self upgrade
~~~

用户拒绝、离线、超时或当前 CLI 不支持相应命令时，停止该步骤并报告，不重复询问，也不得跳过检查直接继续写全局规则。

# 定位全局规则目标文件

不要写死单一路径，也不要凭系统地区猜测。逐个检查当前机器上可能存在的规则文件，把实际存在的路径列给用户：

- `~/.agents/AGENTS.md`
- `~/.codex/AGENTS.md`
- `~/.claude/CLAUDE.md`
- `~/.gemini/GEMINI.md`

若使用 Magpie Library 等规则托管工具，必须写入它的源规则文件，而不是被工具重新生成并覆盖的导出文件；导出文件上的修改会在下次同步时丢失。无法判断哪一个是源文件时，停止并向用户说明候选路径。

最终目标路径必须由用户确认。只修改确认过的一个文件；不要一次写入多个候选文件。把确认后的路径记为下文命令中的 `$TARGET`。

# 拉取并幂等同步全局规则

把同步脚本下载到临时目录，直接对确认过的目标文件运行检查模式：

~~~bash
workdir="$(mktemp -d)"
gh api -H "Accept: application/vnd.github.raw" \
  "repos/jiezhengj/Spec-Kit-Reference/contents/scripts/sync_global_policy.py?ref=main" \
  > "$workdir/sync_global_policy.py"
python3 "$workdir/sync_global_policy.py" --from-github --target "$TARGET" --check
~~~

Windows PowerShell 可用：

~~~powershell
$workdir = New-Item -ItemType Directory -Path (Join-Path $env:TEMP ([guid]::NewGuid()))
gh api -H "Accept: application/vnd.github.raw" `
  "repos/jiezhengj/Spec-Kit-Reference/contents/scripts/sync_global_policy.py?ref=main" `
  > (Join-Path $workdir "sync_global_policy.py")
python (Join-Path $workdir "sync_global_policy.py") --from-github --target $env:TARGET --check
~~~

根据退出码和输出处理：

- `up-to-date`（退出码 `0`）：目标规则块已是最新，告知用户无需修改，跳到“验收与收尾”。
- `create` / `append` / `update`（退出码 `2`）：脚本会打印 unified diff。把差异完整展示给用户，说明将发生的新增或替换，取得明确确认后再运行同一命令并把 `--check` 换成 `--apply`。
- 退出码 `1`：脚本已拒绝修改。把错误原文报告给用户，先修复来源、`gh` 认证、目标编码或标记异常，不要手工强改。

`--apply` 使用同目录临时文件原子替换，保留目标文件的 UTF-8 BOM、换行风格和权限；规则块以外的内容不会被改写。若脚本判断目标已是 `up-to-date`，`--apply` 不会重写文件。

# 验收与收尾

同步完成后确认：

~~~bash
specify --version
python3 "$workdir/sync_global_policy.py" --from-github --target "$TARGET" --check
~~~

第二条命令必须输出 `up-to-date` 且退出码为 `0`。然后删除临时目录，并明确告知用户：

- 全局规则已写入用户确认的目标文件，新会话会加载更新后的规则。
- 本机不需要保留 `SpecKitReference` 本地目录；后续新项目初始化或规则更新都通过 `gh` 从 `jiezhengj/Spec-Kit-Reference` 的 `main` 分支按需拉取。
- 已 Spec 化的项目继续只依赖项目自己的 `AGENTS.md` 和 `.specify/` 状态。

# 操作前确认

`GLOBAL_POLICY.md` 是个人全局 Spec Kit 规则的仓库内来源。全局规则块使用固定开始和结束标记，不维护政策版本号。部署只修改标记区间，不覆盖用户全局文件中的其他规则。

优先使用整机引导和同步脚本完成部署；纯人工合并只作为脚本不可用时的兜底。完整环境检查和初始化步骤见[新电脑总初始化](MACHINE_BOOTSTRAP.md)。

全局规则只负责判断是否询问用户为新项目启用 Spec Kit，并在用户同意后通过 `gh` 从远端 Reference 读取所需文件。项目内流程由初始化时写入目标项目 `AGENTS.md` 的规则块负责；已 Spec 项目的会话不依赖个人全局文件或本仓库。

# 推荐方式：幂等同步脚本

脚本只使用 Python 标准库，保留目标文件的 UTF-8 BOM、换行风格和权限，并且只替换 `SPEC-KIT-GLOBAL-POLICY` 标记区间；标记外的字节不会被改写。

1. 确认 Agent 实际加载的个人全局规则文件，例如 `~/.agents/AGENTS.md`、`~/.codex/AGENTS.md`、`~/.claude/CLAUDE.md` 或 `~/.gemini/GEMINI.md`。若使用 Magpie Library 等规则托管工具，写入其源规则文件，而不是会被重新生成并覆盖的导出文件。
2. 从远端拉取脚本到临时目录：

~~~bash
workdir="$(mktemp -d)"
gh api -H "Accept: application/vnd.github.raw" \
  "repos/jiezhengj/Spec-Kit-Reference/contents/scripts/sync_global_policy.py?ref=main" \
  > "$workdir/sync_global_policy.py"
~~~

3. 先运行检查模式，审阅状态和 unified diff：

~~~bash
python3 "$workdir/sync_global_policy.py" --from-github --target "$TARGET" --check
~~~

退出码含义：`0` 为 `up-to-date`，`2` 为需要 `create` / `append` / `update`，`1` 为来源、`gh` 认证、编码或标记异常。

4. `up-to-date` 时不做改动。出现 `create` / `append` / `update` 时，把 diff 展示给用户，取得明确确认后再运行：

~~~bash
python3 "$workdir/sync_global_policy.py" --from-github --target "$TARGET" --apply
~~~

5. 再次运行 `--check`，确认返回 `up-to-date`；在新会话中确认 Agent 已加载更新后的规则。

来源除 `--from-github` 外也可用 `--source <path>` 指定本地文件，`--source -` 从 stdin 读取；`--repo` 和 `--ref` 可覆盖默认的 `jiezhengj/Spec-Kit-Reference` 与 `main`。

# 兜底方式：人工合并

脚本不可用或用户要求手工处理时，按以下步骤操作，不做自动覆盖：

1. 确认 Agent 实际加载的个人全局规则文件。
2. 查看 `GLOBAL_POLICY.md` 的固定开始和结束标记及完整内容；标记只用于定位规则块。
3. 只把 `SPEC-KIT-GLOBAL-POLICY` 标记内的块替换到个人文件，原样保留文件其余内容。
4. 检查标记唯一、顺序正确，确认没有覆盖文件中的其他规则；不要添加或更新政策版本号。
5. 在新会话中确认 Agent 已加载更新后的个人规则。

如果个人规则文件中的标记缺失、重复或顺序异常，停止替换并先明确边界。不要通过追加第二个规则块来绕过异常。

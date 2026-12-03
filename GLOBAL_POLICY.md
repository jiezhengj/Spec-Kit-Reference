<!-- SPEC-KIT-GLOBAL-POLICY:START -->

# 适用范围

本规则只判断一个尚未 Spec 化的软件或技术项目是否需要启用 Spec Kit，并在适合时询问用户。它不决定项目内具体工作的 SDD 流程。

判断前读取目标项目根目录 `AGENTS.md`，并检查项目是否已有 `.specify/`：

- 已有 `.specify/`：遵循项目提交的规则和 Spec Kit 状态。本机全局规则不再判断该项目的流程，不读取、探测或使用远端 Reference。
- 没有 `.specify/`：只有当项目属于软件或技术项目，且当前任务要创建或改变技术能力时，才询问用户是否启用 Spec Kit。纯问答、只读调查、代码审查和不改变技术能力的常规维护不触发询问。
- 用户明确要求为项目 Spec 化时视为同意。用户拒绝后，本次工作按普通项目任务继续，不运行 `specify init`；同一任务中不重复询问。

# 新项目 Spec 化

只有用户同意且目标项目不存在 `.specify/` 时，才执行本节。Reference 只用于新项目引导和提供目标项目规则模板，不是目标项目的运行时依赖，也不需要在本机保留副本。

通过 GitHub CLI 从远端仓库 `jiezhengj/Spec-Kit-Reference` 的 `main` 分支按需拉取本次初始化所需的文件：

- `docs/PROJECT_INITIALIZATION.md`：初始化操作步骤。
- `docs/PROJECT_AGENTS_TEMPLATE.md`：一次性写入目标项目 `AGENTS.md` 的规则块。
- `scripts/spec_kit_component_updater.py`：交付到目标项目的组件更新助手。

拉取命令示例：

~~~bash
gh api -H "Accept: application/vnd.github.raw" \
  "repos/jiezhengj/Spec-Kit-Reference/contents/docs/PROJECT_INITIALIZATION.md?ref=main"
gh api -H "Accept: application/vnd.github.raw" \
  "repos/jiezhengj/Spec-Kit-Reference/contents/docs/PROJECT_AGENTS_TEMPLATE.md?ref=main"
gh api -H "Accept: application/vnd.github.raw" \
  "repos/jiezhengj/Spec-Kit-Reference/contents/scripts/spec_kit_component_updater.py?ref=main"
~~~

仅在本次初始化期间读取这些文件。目标项目之后不再读取它们；其规则和组件刷新要求已写入项目自己的 `AGENTS.md`。

`gh` 不可用、未登录或无法拉取远端资源时，说明具体原因并暂停初始化。不得省略本地项目规则块而只运行官方 CLI。

初始化完成后，目标项目提交的 `AGENTS.md` 和 Spec Kit 状态成为项目级规则来源。后续会话不再依赖本机全局规则或远端 Reference，二者是否存在都不改变该项目的流程和更新行为。

<!-- SPEC-KIT-GLOBAL-POLICY:END -->

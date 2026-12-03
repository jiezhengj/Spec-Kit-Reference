# 本仓库文档索引

本索引面向维护 SpecKitReference 的人，以及按照个人全局规则为新项目执行一次性初始化的 Agent。目标项目完成初始化后，其 Agent 只依据目标项目已提交的 `AGENTS.md`、官方 CLI、`.agents/skills` 技能和 `.specify/` 状态工作；不需要读取本仓库。

本仓库不需要在每台电脑上保留副本。全局规则和初始化材料都从 GitHub 仓库 `jiezhengj/Spec-Kit-Reference` 的 `main` 分支通过 `gh api` 按需拉取；新电脑首次使用见[新电脑总初始化](docs/MACHINE_BOOTSTRAP.md)。

## 新项目初始化时

只有在用户同意为尚未 Spec 化的项目启用 Spec Kit 后，初始化 Agent 才读取以下两份文件：

| 文件 | 用途 |
| --- | --- |
| [新项目初始化步骤](docs/PROJECT_INITIALIZATION.md) | 检查 CLI、用 `generic` 集成把技能固定到 `.agents/skills`、初始化项目，并把规则块合并到目标项目。 |
| [目标项目 AGENTS 规则块模板](docs/PROJECT_AGENTS_TEMPLATE.md) | 将用户选择的文档语言填入模板占位符后，写入目标项目根目录 `AGENTS.md`；之后不再依赖本仓库模板。 |
| `scripts/spec_kit_component_updater.py` | 复制到目标项目 `.agent-support/`；项目 Agent 只在七天成功检查窗口到期后启动它，以按需检查并更新已批准的官方组件。 |

这三份文件都通过 `gh` 从远端拉取，不要求本机存在 Reference 目录：

~~~bash
gh api -H "Accept: application/vnd.github.raw" \
  "repos/jiezhengj/Spec-Kit-Reference/contents/docs/PROJECT_INITIALIZATION.md?ref=main"
~~~

模板、助手脚本和初始化步骤内的 `gh api` 命令把路径和文件名替换为对应的 `docs/PROJECT_AGENTS_TEMPLATE.md`、`scripts/spec_kit_component_updater.py` 即可。

目标项目已存在 `.specify/` 时，不走本节，也不因本索引重新初始化。

## 本仓库维护和人工参考

以下中文摘要供本仓库维护者或希望了解官方流程的读者参考。它们不会随初始化复制到目标项目，也不是目标 Agent 的运行时输入。目标 Agent 按项目自己的 `AGENTS.md` 和当前官方 CLI/技能执行；发生差异时，以实际 CLI 帮助、安装的官方技能及官方文档为准。

| 主题 | 文件 | 适用场景 |
| --- | --- | --- |
| 整机初始化 | [新电脑总初始化](docs/MACHINE_BOOTSTRAP.md) | 新电脑首次初始化或已初始化电脑同步全局规则；包含环境检查、CLI 安装与幂等写入步骤，不需要本地 Reference 目录。 |
| 全局规则同步 | `scripts/sync_global_policy.py` | 从 `gh` 或本地来源提取固定规则块，幂等合并到个人全局规则文件；先 `--check` 审阅 diff，再 `--apply`。 |
| Bug Fix | [官方缺陷流程参考](docs/BUGFIX_REFERENCE.md) | 了解官方 Bug Fix 的阶段和产物；目标项目 Agent 不需从 Reference 读取。 |
| Assessment | [官方想法评估参考](docs/ASSESSMENT_REFERENCE.md) | 了解官方 Assessment 的阶段和产物；目标项目 Agent 不需从 Reference 读取。 |
| CLI 与组件更新 | [官方组件更新行为参考](docs/COMPONENT_UPDATE_REFERENCE.md) | 维护或审阅本地政策时核对更新行为；目标项目 Agent 按项目规则与当前 CLI 操作。 |
| 上游依赖 | [上游依赖兼容性规则](docs/UPSTREAM_UPDATE_POLICY.md) | 官方 CLI 契约变化时更新解析器、文档与影响记录；不逐提交跟踪上游。 |
| 全局规则部署 | [部署说明](docs/GLOBAL_POLICY_DEPLOYMENT.md) | 优先用整机引导和同步脚本幂等部署；人工合并作为兜底。 |

本仓库自身的维护边界和验证要求见根目录 `AGENTS.md`。

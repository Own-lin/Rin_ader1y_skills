# Rin Skills

个人维护的 Agent Skills 集合，按主题组织。每个技能目录都有一份 `SKILL.md`，说明何时使用、需要哪些输入，以及会生成什么结果。

## 技能目录

| 主题 | 技能 | 用途 |
| --- | --- | --- |
| 股票与期货 | [金融交易日志](stock/financial-trading-journal/SKILL.md) | 用本地 Markdown 记录交易、查看各标的仓位，并从已平交易中提炼可复用的经验。 |
| 软件工程 | [业务分析与台账](engineering/business-design/SKILL.md) | 按可观察的业务结果拆分需求，核对代码现状，区分历史计划、已实现行为与验证边界。 |
| 软件工程 | [顶层设计](engineering/design-plan/SKILL.md) | 会话概括流程变化、职责和待选取舍，链接到详细设计的范围与协作关系。 |
| 软件工程 | [编码实施规划](engineering/coding-plan/SKILL.md) | 会话说明核心改法和风险，详版按业务结果列出实现依据、保留行为和验收反例。 |
| 软件工程 | [开发工作流](engineering/coding-workflow/SKILL.md) | 按业务结果交接计划、实现、独立验证与审查，按当前 Git 快照核对阶段证据，支持中断恢复。 |
| 软件工程 | [独立代码审查](engineering/review/SKILL.md) | 审查分支、修复和实际合并结果，按四项模板列出期望、实际与证据缺口。附 [Claude Code 与 Codex 接入说明](engineering/review/README.md)。 |
| 软件工程 | [后端日志设计](engineering/backend-logging/SKILL.md) | 为接口、第三方调用和资金状态变化选择记录时点、级别与脱敏字段，结合项目日志约定使用。 |
| 软件工程 | [测试用例设计](engineering/writing-test/SKILL.md) | 核对已有断言，决定哪些行为需要单元或集成测试，附 Java / Spring 示例。 |
| 软件工程 | [测试执行](engineering/execution-test/SKILL.md) | 定向运行新增或修正的用例，复现缺陷，并按变更影响选择回归测试、核对执行结果。 |
| 软件工程 | [工程规范验证](engineering/verification/SKILL.md) | 针对一条工程规范或行为要求，找到目标项目的检查入口，判断现有证据能证明什么。 |
| Agent 工具 | [项目技能编写](agent/project-skill-creator/SKILL.md) | 组织可迁移的技能包，区分随包分发的规则、模板和使用时产生的项目资料。 |
| Agent 工具 | [AGENTS.md 条目评审](agent/agents-md-builder/SKILL.md) | 逐条判断项目约定是否值得长期保留，确定作用范围，发现重复或冲突。 |
| 资料调研 | [信源核验与案例采纳](research/search-adoption/SKILL.md) | 追溯原始材料，交叉验证关键主张，说明哪些案例及结论适用于当前问题。 |
| 摄影 | [实拍构图指导](photography/photography-composition-coach/SKILL.md) | 按场景指导人像、风景与美食取景，涵盖单盘摆盘、食物切面、整桌搭配和用餐动作，支持拍前指导与成片点评。 |

## 使用金融交易日志

在能够读取本仓库的助手中，可以从这句话开始：

> 请按 `stock/financial-trading-journal/SKILL.md`，在当前工作区的「交易日志」目录建立空账本。

建账和入账脚本使用 Python 3.9+ 标准库。账本首页汇总各标的仓位，点击标的可查看按时间倒序排列的日志和每次成交后的余额。手动建账或重建索引的命令见[账本结构与命令](stock/financial-trading-journal/references/journal-layout.md)。

| 何时记录 | 模板 | 记录重点 |
| --- | --- | --- |
| 准备开仓 | [开仓计划](stock/financial-trading-journal/assets/plan.md) | 写明开仓理由、计划价量、止盈止损及失效条件。 |
| 实际成交 | [开仓记录](stock/financial-trading-journal/assets/open.md) | 引用对应计划，填写本批成交均价和数量。分批成交可引用同一计划。 |
| 持仓跟踪或空仓观察 | [分析日志](stock/financial-trading-journal/assets/analysis.md) | 记录新证据、判断变化及下次检查条件。 |
| 部分或全部平仓 | [平仓复盘](stock/financial-trading-journal/assets/close.md) | 解释这次盈亏如何形成，区分有证据的主因与仍待核实的解释。 |

只有已确认的开仓和平仓成交会改变仓位。复盘中可复用的经验汇入账本的 `交易经验.md`，后续开仓计划和分析日志可跨标的引用。见[复盘示例](stock/financial-trading-journal/references/test-cases.md)与[交易经验收录规则](stock/financial-trading-journal/references/lessons.md)。

## 仓库维护与许可

新增或修改技能时，按[仓库指南](AGENTS.md)组织文件并验证受影响的流程。本仓库采用 [MIT 许可证](LICENSE)。

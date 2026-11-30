# Rin Skills

个人维护的 Agent Skills 集合，按主题组织。每个技能目录都有一份 `SKILL.md`，说明何时使用、需要哪些输入，以及会生成什么结果。

## 技能目录

| 主题 | 技能 | 用途 |
| --- | --- | --- |
| 股票与期货 | [金融交易日志](stock/financial-trading-journal/SKILL.md) | 用本地 Markdown 记录交易、查看各标的仓位，并从已平交易中提炼可复用的经验。 |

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

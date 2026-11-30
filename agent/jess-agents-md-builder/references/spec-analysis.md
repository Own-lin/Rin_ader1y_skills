# AGENTS.md 规范分析与来源

核对日期：2026-10-28。用于说明本技能规范的依据；运行时客户端的版本、设置或项目结构变化后，应重新核对相关部分。

## 两项要求的分析

| 待分析要求 | 判断 | 最终采用的解释 |
|---|---|---|
| AGENTS 中的内容必须是每次会话都需要的 | 方向合理，应限定为“每次会话都应知晓”，而不是“每条内容对应的动作每次都要执行”。 | 保留常驻协作边界、简短项目定位、条件规则与能力路由；详细方法按任务加载，历史过程和临时状态留在其工作资料中。 |
| AGENTS 必须索引项目本地 skill、agent、command | 作为本项目的工程约定合理，有利于能力发现与职责分流；开放格式本身没有要求这三类字段。 | 三类都必须纳入发现与索引覆盖，记录实际入口及触发范围；类型不存在时写明未发现，能力很多时可用简短路由连接完整索引，禁止虚构定义或把索引当授权。 |

两项约定通过“常驻简短路由、按需完整读取”兼容：会话开始需要知道到哪里寻找能力，实际使用时才加载对应功能细节。最终执行要求统一维护在[最终规范](agents-md-standard.md)，不将研究过程写入目标项目 AGENTS.md。

## 官方与开放格式依据

| 来源 | 核对结论及用途 |
|---|---|
| [AGENTS.md 开放格式](https://agents.md/) | AGENTS.md 是面向 coding agent 的 Markdown 指引，可包含项目、构建、测试及约定，没有固定必填字段；用于区分开放格式事实与本项目新增约定。 |
| [OpenAI：AGENTS.md 指引](https://learn.chatgpt.com/docs/agent-configuration/agents-md) | Codex 按目录发现并组合指引，识别 AGENTS.override.md，存在加载体积限制；用于要求核对作用路径和客户端实际加载，而非只检查根文件是否存在。 |
| [Claude Code：项目指引与记忆](https://code.claude.com/docs/en/memory) | 当前 Claude Code 是否直接读取 AGENTS.md 取决于版本、设置及已有 CLAUDE.md；不支持直接加载的场景可在 CLAUDE.md 中使用 `@AGENTS.md`。用于避免把跨客户端的文件加载行为视为统一规范。 |
| [Claude Code：Skills](https://code.claude.com/docs/en/skills) | 项目技能可位于 `.claude/skills/`；既有 `.claude/commands/` 仍可工作，命令能力与技能有所重合。用于本地发现及同名资源处理，不要求重复创建 command。 |
| [Claude Code：Subagents](https://code.claude.com/docs/en/sub-agents) | 项目 agent 定义可位于 `.claude/agents/`，与用户级和插件来源区分。用于核对真实的项目本地 agent 入口与作用范围。 |

## 应避免的推导

- 官方列举可写入的项目或测试信息，不等于要求每次会话执行所有测试或完整加载全部资料。
- 普通 Markdown 链接是导航，不保证客户端会自动导入其全文；需要验证实际读取或加载结果。
- AGENTS.md 索引不会自动安装技能、创建 agent、注册命令或取得执行授权。
- 没有固定字段不等于可以填入未经确认的内容；三类索引是本技能明确增加的项目要求。

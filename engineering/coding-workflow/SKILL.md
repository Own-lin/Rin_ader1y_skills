---
name: coding-workflow
description: "Use when 由 Orchestrator 协调开发、功能验证、送审、复审、交付或中断恢复，或 TestCaser 等专业角色收到带任务标识的阶段委托时。直接咨询、单独规划、测试或审查不自动启动完整流程。"
---

# 开发工作流

在指定工作树根目录核对生效指引。按目标项目约定选择各阶段的执行角色。先确认用户要取得的最终结果和已有授权，再选择路径。启动编排不授予写入、跨项目、外发或发布权限。

- 组织、恢复任务或选择下一步时读[执行流程](references/workflow.md)。功能实现或修复后，先交 TestCaser 验证，再由 Plan&Coding 对送审快照完成工程检查，最后送 Reviewer 独立审查。
- 分配或接受阶段任务时读[角色与权限](references/roles.md)。
- 派发、处理结果和核验快照时读[交接与验收](references/handoff.md)。TestCaser 按[测试委托与验证报告](references/handoff.md#测试委托与验证报告)交付。专业角色只做本次委托，返回原请求。
- 调度者每次实际推进前核对原件和[校验工具](scripts/check-stage.mjs)的结果。不能仅凭聊天结论、任务完成标记或退出码宣称验收通过。

## 委托条件

角色表示相互独立的职责。按目标项目实际能力映射到执行者，保留校验输入要求的角色标识。使用 Orca 时沿用原任务和消息关联。其他客户端用能回查的任务、请求和正式答复实现等价交接。缺少独立执行者、原件或可靠关联时，说明受影响的阶段并暂停该部分。

独立审查可使用目标项目已接入的 `review` 角色。单独规划、测试或审查按本次要求结束，不自动派发后续阶段。

## 工具

需要 Node.js 22+ 和 Git。验证技能安装或修改脚本时，从技能目录执行自检。测试在临时 Git 仓库中验证不同快照。

```powershell
node --test tests/check-stage.test.mjs
```

校验实际任务时，在目标 Git 工作树根目录运行。以下示例假设已把整个技能包放在 `.claude/skills/coding-workflow/`。也可将脚本路径替换为本包的实际位置，工作目录仍为目标 Git 根。检查只读，输入来自标准输入或工作树外的 JSON 文件，结果和授权留在任务记录，禁止把运行时材料写入技能包。

```powershell
node .claude/skills/coding-workflow/scripts/check-stage.mjs --snapshot
node .claude/skills/coding-workflow/scripts/check-stage.mjs -
```

第二条从标准输入接收一份完整 JSON。PowerShell 可用 `Get-Content -Raw -Encoding utf8 <文件> | node .claude/skills/coding-workflow/scripts/check-stage.mjs -`，也可直接把文件路径替换末尾的 `-`。退出 0 且 `allowed=true` 仅说明该动作的证据摘要通过检查，退出 1 为阻断，退出 2 为输入或环境错误。快照命令只生成指纹。

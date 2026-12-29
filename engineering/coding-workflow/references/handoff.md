# 交接与验收

## 委托

每次只委托一项阶段交付，可覆盖多项业务结果。主任务保留原始材料，专业角色无需查找其他会话来猜测范围。长材料通过已授权且对接收方可读的路径交接，不发送凭据。

```text
主任务 / 委托编号 / 阶段 / 期望交付
目标项目根目录 / 工作树 / 分支 / base 与待审范围 / 当前快照
用户原始意图 / 意图分析及审阅结论 / 正式方案版本与章节 / 已确认与待决事项及原话位置
允许修改及必须保留的行为 / 禁止操作 / 按业务结果给出验收标准
前序证据和上轮问题位置 / 回传给原请求
```

- 在 Orca 中需要结果时使用 question，以原消息 ID reply。受理、进度和正式交付分开，主动发送 status 不能代替 reply。客户端可能将答复显示为 status，按回传的 requestId、答复方与正式内容核对关联。委托编号由调度者预先分配，另记传输返回的消息 ID。
- 嵌套委托分别保存上游原消息和下游请求 ID。等待下游前，向仍在等答复的上游原请求回传实际派发结果、子请求 ID 和待回事项，明确标记尚未完成。下游交付后再向同一上游原请求回传正式结果。收到未答复通知先核实派发状态，避免重复委托。
- 正式回复注明主任务、委托编号、阶段、结果、当前快照、证据位置和阻断项。调度者核对角色、消息关联、原始报告和当前代码后整理下面的 JSON。不得根据专业角色自报直接填写通过或授权。
- Plan&Coding 交回正式方案、改前基线、实现差异与自测原件，另交送审快照的工程检查。Reviewer 按项目模板单独交回报告，调度元数据在回复中另列。旧报告中本次应修问题逐个关联原因、修复位置及复审结果。变更摘要只覆盖最终快照的本次范围。
- 实施方和测试方在原回复中保留发现或纠正错误的依据，包括已修正的误改、错误断言和误报通过。失败、暂停或转交时也要回传，复用已有证据位置。调度者从原回复和四项审查报告提取候选，按目标项目约定处理，不给 Reviewer 增加报告项或写入职责。

## 按业务结果核对

交接沿用正式方案中的业务结果标题。重名时补对象或入口，跨轮仍有歧义时附已有任务标识。调度者在主任务的原验收条件旁保留发出时可回看的消息、附件版本或 Git 提交与章节。从原件核对，不能只传摘要或会被覆盖的“最新版”。改名时更新现行引用，保留历史委托的原文。

- **交测前**，从每项已确认变化和受影响的保留行为找到验证场景。标明需要补测的入口与反例。待选项只说明受阻范围，不将候选行为列作实施或验收要求。
- **送审前**，从完整差异中每处改变业务结果的行为反查原决定或有效合同，核对相应断言与执行原件。纯文档核对约定内容和文档检查。审查返回后，将对应审查点关联到同一验收条件。
- 缺证、结论冲突或版本不符时，指出哪项结果无法确认，交回相应角色核实。只在原记录补定位，无需另建对照表或逐项签字。

## 测试委托与验证报告

Orchestrator 给 TestCaser 单独分配委托编号。除通用字段外，提供实现快照、改动清单、保留行为与改前用例清单、验收场景、自测原件及上轮失败项。分别说明测试文件写入范围、测试执行范围与环境边界。仅授权执行时复用已有用例，缺失的用例列为待补。仅授权编写时标明未执行。

TestCaser 先核对输入快照，回到原决定或有效合同独立确定预期，不照抄实现或自测结果。按目标项目规定分别核对用例编写与执行授权，检查断言能否识别错误和必要集成是否经过真实连接。只为覆盖缺口补写用例，补写后重新取快照，在该快照完成验证。测试命令若会附带 PMD 等静态扫描，改用可隔离的测试入口，无法隔离则报告受阻。

按原消息 ID 向上层会话正式回复，包含以下内容。

| 报告项 | 可核对内容 |
|---|---|
| 归属与差异 | 主任务、测试委托编号、TestCaser、实现快照与测试完成快照、增改的测试文件 |
| 用例与依据 | 按业务结果关联保护行为或验收条件、预期依据、关键输入、具体断言、实际结果与执行原件。可复用同一用例或合并多例证明一项结果，不能用通过总数推断覆盖。注明复用或补写理由、单元与集成边界、替身及未验证连接 |
| 执行证据 | 工作目录、环境、完整命令、实际执行方、用例标识和原件位置。回归组和变化行为组分列必需、发现、执行、通过、失败、错误、跳过数量 |
| 结论与缺口 | 全部必需场景通过才记 `pass`。断言失败记 `fail`，缺证、漏选、零执行、跳过或环境受阻记 `blocked`。逐项说明失败条件、影响和待办 |

## 用真实快照核对阶段

在目标 Git 根目录用 `--snapshot` 取得当前指纹及清单。它绑定工作树、分支、HEAD、索引和未忽略的 Git 差异，包括未跟踪文件内容。保存清单和原件位置，绝对路径、基线、影响范围和归属仍要单独核实。工作区审查前后分别取证。子模块、被忽略的关键输入或无法可靠取证的内容须单独补证，不能用 HEAD 替代。校验 JSON 放在工作树外，运行时资料留在原任务中。

下例是一次已取得实施授权、准备修改原有功能的演示。所有示例值须从本次记录核实并替换。

```json
{
  "action": "edit", "task": "item-42", "request": "prepare-1", "processed": [],
  "plan": "正式方案所在消息", "authorization": "用户决定所在消息", "pendingDecision": false,
  "scope": "existing",
  "result": { "kind": "final", "action": "edit", "task": "item-42", "request": "prepare-1", "snapshot": "改前指纹", "evidence": "保护用例回执" },
  "baseline": { "snapshot": "改前指纹", "suite": "A,B", "required": 2, "passed": 2, "failed": 0, "errors": 0, "skipped": 0, "evidence": "改前报告" }
}
```

顶层 task、request 和 processed 取自主任务的预期委托及已处理清单，result 取自本次正式回复，action 表示拟放行的动作。每次使用独立委托编号，单独验收决定也要关联请求。相同请求不能二次推进。

| action | 在通用字段及适用基线上补充的证据 |
|---|---|
| edit | 保护原有行为时 baseline.snapshot 必须是当前改前指纹 |
| repair | 当前改前基线，review 的 snapshot、evidence、independent=true 和 verdict=changes，repairPlan、repairAuthorization、已使用的 rounds、stalled、highRisk。高风险另需 repairDecision |
| test | 实现或修复交付的 result.role 为 Plan&Coding，result.snapshot 是当前实现指纹。保留原 baseline，此时尚无 TestCaser 报告。仅用于编排中的功能交测 |
| review | result 对应最终工程检查委托。validation 汇合当前快照的工程检查和 TestCaser 报告，见下例。回归组 regression 须与 baseline 同 suite、同 required。behavior 单列新增或改变的行为 |
| report | review 动作所需证据，加当前 review 的 snapshot、evidence、independent=true、verdict=pass、open=0，intent、consistency、regression、standards 四项均为 pass 或带理由的对象。highRisk 为布尔值，真时另需 humanReview |
| accept | report 动作所需证据，加 report、acceptance，均对应当前快照 |

以下是同一任务送审时的完整示例。调度者从主任务读取本轮预先分配的 `testRequest`，与正式回复的 `testReport.request` 比对。两者使用测试委托编号，与顶层工程检查委托 `request` 分开。逐项核实用例和参数场景后，按测试报告填写两组计数。`suite` 为稳定的用例清单标识。

```json
{
  "action": "review", "task": "item-42", "request": "checks-1", "processed": ["prepare-1", "implementation-1", "test-1"],
  "plan": "正式方案所在消息", "authorization": "用户决定所在消息", "pendingDecision": false,
  "scope": "existing",
  "result": { "kind": "final", "action": "review", "task": "item-42", "request": "checks-1", "snapshot": "送审指纹", "evidence": "工程检查回执" },
  "baseline": { "snapshot": "改前指纹", "suite": "A,B", "required": 2, "passed": 2, "failed": 0, "errors": 0, "skipped": 0, "evidence": "改前报告" },
  "validation": {
    "snapshot": "送审指纹", "checksBy": "Plan&Coding", "checks": "pass", "evidence": "工程检查原件",
    "testRequest": "test-1",
    "testReport": {
      "kind": "final", "role": "TestCaser", "task": "item-42", "request": "test-1",
      "snapshot": "送审指纹", "verdict": "pass", "evidence": "功能验证报告"
    },
    "regression": { "suite": "A,B", "required": 2, "passed": 2, "failed": 0, "errors": 0, "skipped": 0, "evidence": "回归执行记录" },
    "behavior": { "suite": "C", "required": 1, "passed": 1, "failed": 0, "errors": 0, "skipped": 0, "evidence": "新行为执行记录" }
  }
}
```

- 所有指纹均取自各阶段当时的实际快照。repairDecision、humanReview、report、acceptance 格式均为 `{"snapshot":"指纹","evidence":"原件位置"}`。不适用的审查项用 `{"status":"na","reason":"可核对理由"}`。
- scope=existing 表示影响原有行为。独立新增用 new，纯文档用 docs，两者均需 exemption 说明依据，允许省略 baseline 和 regression。独立新增仍需 TestCaser 验证。纯文档跳过 `test`，validation 仅需当前 snapshot、checks=pass 和文档检查 evidence。
- `report`、`accept` 沿用同一送审快照的完整 validation。恢复时旧记录缺测试委托或报告的，先核对原件，无法补证则重新交测。不得将旧自测记录改署为 TestCaser。
- 校验结果仅针对本次动作。脚本不解析用户意图、不验证报告真伪、不代替人工审查，也不保存状态或执行派工。阻断时按 issues 补证、交回修复或请求决定，禁止改填通过。
- 填写 `review.open` 时只计本次尚未关闭的阻断问题。范围外 TODO 和独立的经验收录待办留在任务记录，不计入该值，也不单独触发 `pendingDecision`。涉及本次目标的缺证、检查失败或待决事项仍按原条件阻断。

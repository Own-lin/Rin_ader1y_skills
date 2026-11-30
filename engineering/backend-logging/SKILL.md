---
name: backend-logging
description: "Use when 编写或评审后端接口、第三方调用或核心业务链路，需要决定何时打印日志、选择日志级别或确定记录字段时。仅查询已有服务日志时不适用。"
---

# 后端日志打印

沿一次业务操作检查本服务的请求入口、调用第三方的客户端和推进业务状态的节点。先看现有拦截器、客户端封装和业务代码已记录哪些字段，再补缺失的事件或字段。同一事件在能确认其含义的位置记录一次。

## 选择打印位置与级别

按请求的业务用途选择记录时点和字段，并核对目标项目的日志级别与审计约定。

| 位置与场景 | 何时打印 | 级别与内容 |
|---|---|---|
| 入站普通 GET 查询 | 正常查询无需额外打印业务入参或结果 | 网关或服务器访问日志按现有配置记录。权限拒绝、读取支付卡等敏感数据时，按项目安全审计规则记录相应事件。[RFC 9110 §9.2.1](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.1) · [OWASP 安全事件](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#which-events-to-log) |
| 请求改变业务状态的入站操作，常见于 POST、PUT、PATCH、DELETE | 收到请求时记录关键入参，处理结束时记录实际结果，包括拒绝和失败 | 级别沿用项目对入站请求的约定。例如，PATCH 更新订单状态时，入口记录订单标识和请求的目标状态，结束时记录实际更新结果或失败原因码。返回 204 的删除请求可记录资源标识和删除结果。 |
| 调用普通第三方接口，含 GET | 发出调用前记录请求参数，收到响应后记录结果参数 | 两端均用 `DEBUG`。记录对方接口、业务标识及必要参数，响应侧记录对方业务码和相关结果字段。 |
| 调用涉及支付、转账等核心功能的第三方接口 | 同样记录调用前的请求参数和调用后的结果参数 | 两端均用 `INFO`。通过 GET 向支付渠道查询某笔交易的最终状态也属于此类。 |
| 分账、转账、结算等核心链路 | 在受理、影响资金走向的决策、状态变更及最终结果等实际关键节点记录 | 用 `INFO`。记录业务单号、节点及其决策或结果。状态变更可记录前后状态，完成事件在结果确认后记录。 |

## 选择字段与表述结果

- **按影响记录异常。** 上表的 `DEBUG` 和 `INFO` 用于请求参数、处理结果及业务节点。对于技术异常，可由负责处理的客户端记录 `WARN`（如连接超时），或由最终接住未处理异常的请求入口记录 `ERROR`。检查已有异常处理器，避免逐层重复打印同一堆栈。[OpenTelemetry 异常日志级别](https://opentelemetry.io/docs/specs/semconv/exceptions/exceptions-logs/)
- **资金结果按确认时点打印。** 渠道同步返回受理时记“已受理”。请求已发出、超时未获响应时记“调用超时，渠道结果未知”。有效回调或查单确认终态后可记录渠道结果。只有本地状态更新的事务成功提交后，才记录“本地转账成功”或“结算已完成”。[微信支付商家转账常见问题](https://pay.wechatpay.cn/doc/v3/merchant/4013778940) · [Stripe 网络错误](https://docs.stripe.com/error-low-level#network-errors) · [Spring 事务提交事件](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html)
- **按字段取值。** 挑选能说明业务动作的字段，例如金额、币种、状态和原因码。排除密码、令牌、密钥、签名，对手机号和收款账号脱敏。写入外部文本时，按日志输出格式转义换行符、分隔符，避免一条输入被写成多条日志。所有级别都避免为打印日志而序列化完整请求、响应和请求头。[OWASP 日志数据处理](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#event-collection) · [Spring MVC 敏感数据](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-servlet/logging.html)
- **Java 使用参数化日志。** 如 `log.debug("渠道查询结果 code={}", code)`。占位符会推迟消息格式化，传参时调用的方法仍会执行。如果生成日志字段需要昂贵计算，先判断 `isDebugEnabled()`，或在 SLF4J 2.x 中用 `Supplier` 延迟求值。[SLF4J FAQ](https://www.slf4j.org/faq.html#logging_performance) · [SLF4J Fluent API](https://www.slf4j.org/manual.html#fluent)

例如，渠道先受理转账，随后回调确认成功，本地事务最后提交。如果本地事务回滚，只能确认前三个事件，最后一条成功日志不能打印。

```text
INFO 转账渠道请求 transferId=T-001 amount=100.00 currency=CNY
INFO 转账渠道响应 transferId=T-001 channelCode=ACCEPTED channelRef=C-042
INFO 渠道确认转账成功 transferId=T-001 channelStatus=SUCCESS source=callback
INFO 本地转账状态已提交 transferId=T-001 from=PROCESSING to=SUCCEEDED
```

评审时，指出缺失或多余的打印位置、应使用的级别和必要字段。对宣告资金操作成功的日志，核对打印时是否已取得其描述的渠道确认或本地提交结果。

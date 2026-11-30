# 检索依据与适用边界

以下资料从原测试指导迁入，沿用 2026-10-29 的检索核对记录；拆分不表示重新联网核验。它们来自原始发布方或维护方，包含测试术语、设计技术、工程建议与框架机制，不构成所有项目统一强制的测试标准。

## 资料索引

| 来源 | 支持的内容 | 适用边界 |
|---|---|---|
| [ISTQB CTFL v4.0.1，第 4 章](https://istqb.org/wp-content/uploads/2024/11/ISTQB_CTFL_Syllabus_v4.0.1.pdf) | 等价类、边界值、决策表、状态迁移及结构覆盖。 | 作为用例设计方法；不是某技术栈的工具配置，也不要求每次全部采用。 |
| [Microsoft：单元测试最佳实践](https://learn.microsoft.com/en-us/dotnet/core/testing/unit-testing-best-practices) | 快速、隔离、可重复、自动判定及覆盖率的局限。 | 文档面向 .NET；只提炼通用原则，不移植其框架和替身术语差异。 |
| [Google：Test Behavior, Not Implementation](https://testing.googleblog.com/2013/08/testing-on-toilet-test-behavior-not.html) | 优先通过公开行为断言，降低测试对内部实现的耦合。 | 明确副作用或交互属于契约时，仍可验证相应交互。 |
| [pytest：Anatomy of a test](https://docs.pytest.org/en/stable/explanation/anatomy.html) | Arrange、Act、Assert、Cleanup 的用例结构。 | 提炼跨语言结构，不将 Python fixture 配置套用到其他框架。 |
| [pytest：Flaky tests](https://docs.pytest.org/en/stable/explanation/flaky.html) | 隔离系统状态，识别执行顺序、共享数据和并行污染。 | 不把重试直到通过当作稳定性修复。 |
| [JUnit 5.13.4 User Guide](https://docs.junit.org/5.13.4/user-guide/) | 参数化输入、断言、超时与测试执行能力。 | 为 Java 适配提供参考；不要求目标项目升级到该版本。 |
| [Spring Boot 3.5：Testing Spring Boot Applications](https://docs.spring.io/spring-boot/3.5/reference/testing/spring-boot-applications.html) | 测试切片、模拟 Web 环境、真实 HTTP 服务器及事务边界。 | 注解、包名及自动配置按目标项目版本核对；Web 切片不证明真实数据库或完整部署。 |
| [Spring Framework：Transaction Management](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/tx.html) | 测试管理事务、跨线程超时、ORM flush / clear 与假阳性。 | 回滚依赖实际事务配置与线程范围，不是任意集成测试的自动保证。 |
| [Testcontainers：数据库容器](https://java.testcontainers.org/modules/databases/)、[Docker：运行前提](https://docs.docker.com/testcontainers/) | 使用真实数据库实现，及 Docker API 兼容运行时前提。 | 不把容器启动成功等同于生产配置一致或业务集成通过；不强制所有项目引入容器。 |

## 本技能采用的项目编写标准

下列规则来源于用户要求及本技能的工程取舍，不冒充上述资料的共同结论：

1. 通过“为什么写”与“怎么写”共同审查用例；意图、可发现错误、独立预期、真实边界和增量价值构成准入门槛。
2. 不对常规单一字段传参约束建立独立业务单测；通过真实框架验证生产对象各字段的约束合同，自定义或跨字段规则按行为设例。
3. 涉及策略或抽象协作的功能必须有集成测试，验证真实入口、选择 / 装配及具体实现；其他必须集成的条件按真实连接风险明确列出。
4. 不设通用测试数量、层级比例、覆盖率百分比或框架升级要求；沿用项目已有测试组织与工具。

前 3 项是本次用户明确方向及其可检查的工程化标准；完整裁决见[测试意图与设例门槛](test-intent.md)。版本相关机制发生变化时，应查对应维护方的匹配版本文档；保留事实、建议与本地标准之间的区别。本文件不制定执行命令或运行范围策略。

# 执行依据与适用边界

以下资料从原测试指导迁入，沿用 2026-10-29 的检索核对记录；拆分不表示重新联网核验或适用于任意后续版本。

| 原始来源 | 支持内容 | 边界 |
|---|---|---|
| [Maven Surefire：指定测试](https://maven.apache.org/surefire/maven-surefire-plugin/examples/single-test.html) | 单元测试的类选择参数。 | 插件版本、provider 与多模块配置影响实际集合。 |
| [Maven Failsafe：生命周期](https://maven.apache.org/surefire/maven-failsafe-plugin/)、[指定测试](https://maven.apache.org/surefire/maven-failsafe-plugin/examples/single-test.html) | 集成测试过滤及 `verify` 的清理与结果检查。 | Failsafe 参数不是 Surefire 过滤器，不假设项目已配置绑定。 |
| [Spring Boot 3.5：测试应用](https://docs.spring.io/spring-boot/3.5/reference/testing/spring-boot-applications.html)、[Spring Framework：测试事务](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/tx.html) | 切片、真实服务器及测试管理事务边界。 | 证据范围取决于真实加载的组件与线程，按目标版本核对。 |
| [Testcontainers：数据库容器](https://java.testcontainers.org/modules/databases/)、[Docker：运行前提](https://docs.docker.com/testcontainers/) | 真实数据库实例与兼容容器运行时。 | 不强制容器；实例可用不等于生产配置一致或业务通过。 |

这些来源说明测试工具如何选择和运行用例。选择哪些用例、何时复现缺陷，以及目标项目明确限制执行范围时如何处理，见[变更映射与执行规则](execution-selection.md)。

# Java / Spring 执行适配

选择 Java / Spring 测试命令时读取。先检查项目实际 JDK、测试框架、构建插件、模块及 profile；不要求升级版本或迁移测试框架。

## 命令核对

先通过[执行前提与影响映射](execution-selection.md)。优先使用项目 wrapper；下列只展示 Maven 过滤语法，类名为示例，不在技能仓库直接运行，也不代替项目命令确认。

```powershell
mvn '-Dtest=DiscountPolicyTest' test
mvn '-Dit.test=OrderRepositoryIT' verify
```

- Surefire 的 `test` 与 Failsafe 的 `it.test` 是不同选择器；多模块和不同 provider 的方法过滤规则按实际配置核对。[Surefire：运行指定测试](https://maven.apache.org/surefire/maven-surefire-plugin/examples/single-test.html)
- Failsafe 需要正确配置执行绑定；使用 `verify` 完成清理与结果检查，不只调用 `integration-test`。`verify` 也可能先运行 Surefire 的其他单元测试，不能假定 `it.test` 同时过滤它们。确认所有阶段的实际集合，再寻找项目支持的分别过滤或独立入口；无法隔离则报告受阻。[Failsafe：生命周期](https://maven.apache.org/surefire/maven-failsafe-plugin/)、[指定集成测试](https://maven.apache.org/surefire/maven-failsafe-plugin/examples/single-test.html)
- Gradle 等工具沿用项目已有任务和过滤方式，不猜测存在 `integrationTest`，也不为统一示例新增任务。
- 核对实际报告中的发现、执行、跳过和失败数量，不能把退出码成功且零用例视为测试通过。

## 环境和证据

| 所选测试 | 执行前核对 | 证据边界 |
|---|---|---|
| 纯规则测试 | 真实被测对象、依赖和测试发现配置。 | 隔离测试不证明 Spring 装配和真实基础设施。 |
| Spring 切片或上下文测试 | 实际加载的生产组件、配置及被替换的外围依赖。 | MockMvc、上下文启动不自动证明真实 HTTP、数据库或第三方。 |
| 数据库 / Redis 等集成测试 | 兼容实例、版本和配置、迁移、隔离数据、就绪及清理条件。 | 容器不可用可核对已有隔离环境；全 mock 结果不能充当真实连接证据。 |
| 真实 HTTP、异步或独立事务测试 | 服务端真实事务边界与独立清理机制。 | 测试方法的事务回滚不保证清理其他线程已提交的数据。 |

框架机制的历史依据见[来源](sources.md)，具体包名、自动配置与生命周期以项目实际版本为准。本地测试授权不包含生产连接、外部订单或真实消息发送。

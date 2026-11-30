# Java / Spring 编写适配与示例

目标项目采用 Java / Spring 时读取。先检查项目实际 JDK、JUnit、Spring Boot、构建插件及既有测试；下列工具是可选适配，不要求迁移版本或统一替换现有框架。

## 按目标选择入口

| 目标 | 可选方式 | 注意事项 |
|---|---|---|
| 纯业务规则 | JUnit，必要时配合项目已有 Mockito | 直接构造真实对象；不因使用 Spring 就为每个规则启动上下文。 |
| 同一规则多组输入 | JUnit Jupiter 参数化测试 | 按现有依赖选择 `@CsvSource` 或 `@MethodSource`；每组数据具有独立预期与可辨识名称。 |
| MVC 映射、校验、序列化、安全过滤 | 适合项目版本的 `@WebMvcTest` / MockMvc | mock 服务不能证明真实服务、数据库和完整 HTTP 容器行为；保留本次需要验证的安全配置。 |
| 仓储查询、实体映射 | 适合项目的 JPA / JDBC 测试切片或既有测试配置 | 检查是否被自动替换为嵌入式数据库；原生 SQL、索引和锁相关验证使用适当的真实数据库。 |
| 完整 Spring 装配或真实 HTTP | `@SpringBootTest`，必要时使用 `RANDOM_PORT` | 仅在目标需要该范围时采用；不能把启动成功当成业务验证。 |
| 数据库、缓存等真实依赖 | 既有隔离环境或 Testcontainers | 容器需兼容运行时及可用镜像；选择影响行为的版本与配置，准备迁移和数据。 |

切片、MockMvc 与真实服务器的边界参考 [Spring Boot 测试文档](https://docs.spring.io/spring-boot/3.5/reference/testing/spring-boot-applications.html)。该链接用于说明机制，实际注解所在包、替身注解和自动配置以目标项目版本为准。

## 事务和持久化陷阱

- 测试上的 `@Transactional` 只在符合条件的测试管理事务内默认回滚。真实 HTTP 请求、异步线程或独立事务可能在其外提交；`RANDOM_PORT` 的服务端写入不能依赖测试方法的回滚清理。[Spring Boot：真实服务器测试](https://docs.spring.io/spring-boot/3.5/reference/testing/spring-boot-applications.html)
- ORM 的延迟写入可能掩盖约束错误，验证数据库效果时按需 `flush`；重新加载及生命周期回调还可能需要 `clear`。提交后行为要跨越真实提交边界验证。
- 抢占式超时可能换线程，使操作脱离测试事务。不能只添加 `assertTimeoutPreemptively` 就假定异常与回滚行为不变。[Spring Framework：测试事务管理](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/tx.html)

## 一个用例设计示例

示例契约：对合法的非负订单金额计算应付金额，单位为分，达到 10,000 分减 500 分。以下片段放入目标项目现有测试类，按其包名与真实接口调整；不是随技能交付的新业务实现。测试为什么写：把阈值错写为严格大于、提前减免或漏掉减免时，应有对应断言失败。

```java
@ParameterizedTest(name = "金额 {0} 分，应付 {1} 分")
@CsvSource({"0, 0", "9999, 9999", "10000, 9500", "10001, 9501"})
void givenAmountAroundThreshold_shouldReturnContractPayable(long amount, long expected) {
  DiscountPolicy policy = new DiscountPolicy();

  long actual = policy.payableAmount(amount);

  assertEquals(expected, actual);
}
```

参数及断言独立来自契约，没有 mock 被测对象；9999 / 10000 / 10001 可以发现阈值边界错误。本例保护计费规则，常规传参约束另由对象校验合同覆盖。参数化支持参考 [JUnit 5.13.4 指南](https://docs.junit.org/5.13.4/user-guide/#writing-tests-parameterized-tests)。如果实际 `DiscountPolicy` 参与策略选择或其他抽象协作，本例只覆盖计算规则，还须补该真实协作的集成用例。

## 对象参数校验：验证项目约束合同

示例生产对象 `ChargeRequest` 使用 `@NotBlank` 约束 `stationCode`，使用 `@Min(1)` 约束 `quantity`，提供相应构造方法；实际用例必须引用生产 DTO，不能在测试目录复制一份带相同注解的替代 DTO。为什么写：移除、放错或配错生产字段约束时，真实校验结果必须变化。

```java
// 配合项目已有 JUnit Jupiter、jakarta.validation 与实际校验提供方。
class ChargeRequestValidationTest {
  private static ValidatorFactory factory;
  private static Validator validator;

  @BeforeAll
  static void openValidator() {
    factory = Validation.buildDefaultValidatorFactory();
    validator = factory.getValidator();
  }

  @AfterAll
  static void closeValidator() {
    if (factory != null) {
      factory.close();
    }
  }

  static Stream<Arguments> objectContracts() {
    return Stream.of(
        Arguments.of("合法最小数量", new ChargeRequest("S1", 1), Set.of()),
        Arguments.of("合法普通数量", new ChargeRequest("S1", 2), Set.of()),
        Arguments.of("对象多个约束失效", new ChargeRequest("", 0),
            Set.of("stationCode:NotBlank", "quantity:Min")),
        Arguments.of("数量低于边界", new ChargeRequest("S1", 0),
            Set.of("quantity:Min")));
  }

  @ParameterizedTest(name = "{0}")
  @MethodSource("objectContracts")
  void givenRequest_shouldMatchObjectConstraints(
      String scenario, ChargeRequest request, Set<String> expected) {
    Set<String> actual = validator.validate(request).stream()
        .map(v -> v.getPropertyPath() + ":"
            + v.getConstraintDescriptor().getAnnotation().annotationType().getSimpleName())
        .collect(Collectors.toSet());

    assertEquals(expected, actual);
  }
}
```

所需类型来自项目已有 `org.junit.jupiter.api`、`org.junit.jupiter.params`、`jakarta.validation`、`java.util`、`java.util.stream` 与 `assertEquals` 静态导入；旧版本采用不同命名空间时跟随项目，不机械替换依赖。

参数表属于同一个对象合同，不建立多个 `serviceRejectsNullXxx` 业务单测。断言字段路径和约束类型，避免依赖本地化错误文案。分组校验使用实际组，嵌套校验使用实际子对象；自定义校验器和跨字段行为另补独立用例。需要验证生产框架特殊配置时，使用生产配置创建或注入 Validator，本例的默认工厂不能替代该接入验证。

## 策略或抽象：必须经过真实协作入口

示例生产合同：`FeeService.quote(type, amount)` 通过真实注册表选择实现；`NORMAL` 原价，`MEMBER` 在 10,000 分时减 500 分，未知类型拒绝。`FeeConfiguration` 是实际生产装配入口，由其发现服务、注册表及策略，不在测试配置里补注册。为什么写：漏注册、错误 key、选错实现或丢失返回结果时，单个策略算法单测仍可能全绿，本用例必须失败。

```java
@SpringJUnitConfig(FeeConfiguration.class)
class FeeRoutingIntegrationTest {
  @Autowired
  private FeeService service;

  @ParameterizedTest(name = "类型 {0}，应付 {1} 分")
  @CsvSource({"NORMAL, 10000", "MEMBER, 9500"})
  void givenFeeType_shouldUseRegisteredStrategy(String type, long expected) {
    long actual = service.quote(type, 10000);

    assertEquals(expected, actual);
  }

  @Test
  void givenUnknownFeeType_shouldReject() {
    assertThrows(IllegalArgumentException.class,
        () -> service.quote("UNKNOWN", 10000));
  }
}
```

使用项目已有 `org.springframework.test.context.junit.jupiter.SpringJUnitConfig` 与 `Autowired`。业务类型和合同是说明性示例，放入实际测试时替换成生产入口与已确认预期；未知类型用例仅适用于合同确实拒绝的功能。若实际生产入口需要 Boot 自动配置或条件装配，使用能够加载这些配置的既有测试入口，不以这个窄上下文代替。

必须保留服务、注册表和策略实现为真实对象；外围数据库或网络是否使用替身，取决于本例保护的边界。无需 Spring 的生产协作可直接装配真实对象作为组件集成测试。继承模板、工厂或适配器也按“真实入口 → 抽象协作 → 具体实现 → 结果”的方式设例，不能仅用 `verify(strategy).quote(...)` 代替业务结果断言。

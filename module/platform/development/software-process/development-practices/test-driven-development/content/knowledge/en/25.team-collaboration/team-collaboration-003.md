# Agreeing on Just-Enough Conventions for Test Naming, Data, and Organization

When multiple people write tests together, small differences in naming, data setup, and file organization can make the test suite hard to read and maintain. One person names tests after method names, another describes input states; one uses a class-wide fixture, another builds data inside each case. Without minimal conventions, reviewers must constantly re-learn each author's style. Conversely, over-specifying minor details wastes team time debating formatting and makes tests hard to adapt as design evolves.

The goal of team collaboration is to agree on a few intuitive defaults: test names express behavior, data carries business meaning, file layout helps locate the right tests, and fixtures are shared only when genuinely beneficial. Conventions should support reading, writing, and editing tests within the Red–Green–Refactor cycle. They do not replace the author's judgment and should not force every test into a rigid mold.

This lesson belongs to the **Team Collaboration** chapter of the `SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT` module. Examples use Java and JUnit 5; teams can adapt syntax to their project's language and framework while preserving the goal: clear behavior expression, understandable data, and consistent organization.

## Why Have Shared Conventions?

A test suite is read many more times than the original author writes it. Others need to understand which rule a test protects, what scenario the data represents, and where new tests belong. Minimal conventions help:

- **Faster reading:** familiar names and structure reduce time spent deciphering each file.
- **Behavior-focused review:** reviewers can spot inputs, actions, and expected outcomes right away.
- **Less duplication:** the team knows when to share fixtures and when to keep data local.
- **Fewer shared-state bugs:** everyone knows how to create fresh data and clean up resources.
- **Support for TDD:** new tests land in the right place, state the requirement in their name, and run independently.
- **Easier onboarding:** new members can read a few sample tests and apply the same approach.

A good convention solves a recurring problem the team has faced or is likely to face. If a rule does not make tests clearer, more stable, or easier to find, consider dropping it.

## Choosing One Default Test Naming Style

Test names should describe observable behavior and important conditions. Readers should understand what a test verifies without opening its body to guess.

An easy pattern to apply in Java is:

`<expected_behavior>When<condition>`

Examples:

- `appliesFreeShippingWhenEligibleSubtotalMeetsThreshold`
- `rejectsOrderWhenCustomerIdIsMissing`
- `returnsEmptyWhenOrderDoesNotExist`
- `doesNotRetryWhenMaximumAttemptsHaveBeenReached`

Other patterns can be used if the team is already comfortable with them, such as `should...when...` or `given...when...then...`. What matters is picking one default style, using it consistently within the same codebase, and avoiding generic names like `test1`, `testSuccess`, `testError`, or `worksCorrectly`.

Test names should:

- Use verbs expressing outcomes: `returns`, `rejects`, `creates`, `updates`, `doesNotSend`, `retries`.
- State the condition that changes behavior when that condition matters.
- Avoid mentioning internal method names or algorithms outside the contract.
- Not cram multiple independent behaviors into one name.
- Stay short enough to read in CI reports without sacrificing meaning.

For example, `returnsStandardFeeWhenSubtotalIsBelowFreeShippingThreshold` describes a business rule. A name like `callsCalculateFeeMethod` describes an implementation detail and can become inaccurate during refactoring even when behavior stays unchanged.

### Test Class Names and File Names

For unit tests, a common convention is naming the test class after the class or component under test with a `Test` suffix:

| Production Code | Test Class |
|---|---|
| `ShippingFeePolicy` | `ShippingFeePolicyTest` |
| `OrderConfirmationHandler` | `OrderConfirmationHandlerTest` |
| `RetryPolicy` | `RetryPolicyTest` |
| `JdbcOrderRepository` | `JdbcOrderRepositoryTest` or integration name per project convention |

If the project build distinguishes integration tests with an `IT` suffix, use the configured suffix, such as `JdbcOrderRepositoryIT`. Do not change suffixes arbitrarily if Gradle/Maven tasks or pipelines depend on the current convention.

A test class typically focuses on one unit or one related boundary. There is no need to create a separate class for every small method; nor should all tests of a module be dumped into one giant class. Choose a scope that lets readers find related behaviors without wading through unrelated sections.

## Agreeing on How to Structure a Test Case

Two common ways to express test structure are Arrange–Act–Assert (AAA) and Given–When–Then (GWT). They serve closely aligned goals:

| AAA | GWT | Meaning |
|---|---|---|
| Arrange | Given | Prepare initial data and conditions |
| Act | When | Perform the action under test |
| Assert | Then | Verify the observable outcome |

The team can pick one style as the default. For code-oriented unit tests, AAA is often concise. For tests describing business scenarios, GWT can read more naturally. There is no need to repeat both label sets inside one test.

AAA example:

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class ShippingFeePolicyTest {
    private final ShippingFeePolicy policy = new ShippingFeePolicy();

    @Test
    void chargesStandardFeeWhenEligibleSubtotalIsBelowThreshold() {
        // Arrange
        long eligibleSubtotalVnd = 499_999L;

        // Act
        long actualFeeVnd = policy.feeFor(eligibleSubtotalVnd);

        // Assert
        assertEquals(30_000L, actualFeeVnd);
    }
}
```

`Arrange`, `Act`, `Assert` comments are helpful when tests are long or multi-step. For very short tests, comments can be omitted to avoid noise. The structure should still clearly show setup, action, and verification.

GWT examples can use `@DisplayName` or method names to express scenarios. If using `@Nested`, group by meaningful conditions or states:

```java
import org.junit.jupiter.api.Nested;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class ShippingFeePolicyTest {
    private final ShippingFeePolicy policy = new ShippingFeePolicy();

    @Nested
    class WhenSubtotalIsBelowThreshold {
        @Test
        void returnsStandardShippingFee() {
            long fee = policy.feeFor(499_999L);

            assertEquals(30_000L, fee);
        }
    }

    @Nested
    class WhenSubtotalMeetsThreshold {
        @Test
        void returnsFreeShipping() {
            long fee = policy.feeFor(500_000L);

            assertEquals(0L, fee);
        }
    }
}
```

`@Nested` helps group scenarios sharing context. Avoid nesting too many levels or creating a group with just one test that adds no organizational value. A flat structure with clear test names is often enough.

## Using Assertions to State Clearly What Is Protected

Naming conventions only pay off when assertions also express expectations clearly. The team should agree on a few principles:

- Compare concrete outcomes when the contract specifies exact values.
- Check public state after an action when state is what the caller cares about.
- Check exception types or error codes when rejecting input is part of the contract.
- Verify interactions only when the interaction has external significance, such as not charging twice.
- Use `assertAll` when multiple properties describe one outcome; split tests when they are independent behaviors.
- Avoid assertions that are always true, checking only `not null` when insufficient to prove behavior, or comparing two values computed with the same logic.

For example, a test named `appliesFreeShippingWhenSubtotalMeetsThreshold` needs to check that the fee equals 0, not merely that the result is non-null. The name, data, and assertion must tell the same story.

## Conventions for Choosing and Naming Test Data

Data should help readers understand the scenario. Prefer business-meaningful values, variable names indicating roles, and clear units where needed.

Avoid:

```java
long a = 499_999L;
long b = 30_000L;
assertEquals(b, policy.feeFor(a));
```

Prefer:

```java
long eligibleSubtotalBelowThresholdVnd = 499_999L;
long expectedStandardShippingFeeVnd = 30_000L;

assertEquals(
    expectedStandardShippingFeeVnd,
    policy.feeFor(eligibleSubtotalBelowThresholdVnd)
);
```

Data names should convey:

- Role: `expectedFee`, `actualFee`, `eligibleSubtotal`, `customerId`.
- Units: `amountVnd`, `timeoutMillis`, `durationSeconds` when the data type does not make them clear.
- Scenario: `subtotalAtThreshold`, `expiredCoupon`, `verifiedCustomer`.
- Validity: `validOrder`, `orderWithBlankId` when a test intentionally uses invalid data.

Avoid long names that repeat the entire test name or restate facts already obvious from the type. The goal is clarifying roles, not turning every variable into a sentence.

### Choose Explainable Values

When testing a 500,000 VND threshold, using 499,999, 500,000, and 500,001 has a clear reason. Using 123,456 and 789,012 without explaining their relationship to the rule makes it hard for reviewers to see which boundary is protected.

With complex data, keep relationships between fields consistent. For instance, an order total should match quantities times unit prices; an expiration timestamp should bear a clear relationship to the current time; a `PAID` status should align with payment data. When a test intentionally builds invalid data, the test and variable names should make clear it is an error case.

### Never Use Real Personal Data or Secrets

Test data should be synthetic. Do not put real customer emails, phone numbers, addresses, identifiers, tokens, passwords, or customer records into fixtures and repositories. Use test-reserved email domains, dummy IDs, and generated values. If a project uses datasets processed from another system, follow the organization's approval and anonymization procedures.

## Agreeing on Fixtures and Shared Data

Fixtures are the data and state prepared for tests. Teams should agree on a simple rule: **start with local data; extract a fixture only when duplication genuinely makes tests hard to maintain**.

### Local Data First

For a small test, declaring data inside the method lets readers see the entire scenario at once:

```java
@Test
void rejectsOrderWhenCustomerIdIsMissing() {
    OrderRequest request = new OrderRequest("order-42", " ");

    assertThrows(
        IllegalArgumentException.class,
        () -> orderService.create(request)
    );
}
```

Do not build a shared factory just to substitute a blank string. Keeping data close to the action and assertion usually makes tests easier to understand.

### Factories and Builders for Complex Objects

When multiple tests need the same object structure, you can use domain-named factories or builders:

```java
Order order = anOrder()
    .withId("order-42")
    .forCustomer("customer-17")
    .withLine("COFFEE-250G", 2, 180_000L)
    .build();
```

This is an illustrative API; a project can use custom builders, fixture factories, or existing libraries. Factory names should describe scenarios, such as `aPaidOrder()`, `anExpiredCoupon()`, or `aVerifiedCustomer()`. Avoid generic factories named `createTestData()` returning an object with dozens of opaque fields.

Builders add value when they strip away irrelevant details and highlight the properties under variation. If a builder silently fills in many critical defaults, tests can obscure conditions. Make properties affecting the tested behavior explicit at the call site.

### Distinguishing Shared Fixtures from Object Mothers

A factory providing a standard object for a business role is often called an Object Mother. For example, `aVerifiedCustomer()` creates a verified customer with valid attributes. It helps when many tests need the same default state.

However, if each test must overwrite many fields after receiving an object from an Object Mother, the data becomes hard to follow. In that case, a builder or parameterized factory is usually clearer. Pick a construction approach that lets readers spot immediately which attributes matter.

### Avoid Giant `TestData` Classes

A utility class holding all data for the entire project often grows into a dumping ground for unrelated constants, factories, and helpers. Changing one default can affect many unrelated tests.

Prefer:

- Fixtures placed near the package or feature using them.
- Small factories organized around domain concepts.
- Named constants inside a test class when only that class needs them.
- Immutable data when multiple tests read it.
- Separate fixtures when each test needs mutable state.

Create shared utilities only when several places share the same need and sharing reduces duplication while preserving clear meaning.

## Conventions for Parameterized Data

When multiple examples protect one rule, JUnit 5 provides `@ParameterizedTest` with `@CsvSource`, `@MethodSource`, and other sources. Teams should use parameterization when it clarifies an example table, not just to cut line count.

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import static org.junit.jupiter.api.Assertions.assertEquals;

class ShippingFeePolicyBoundaryTest {
    private final ShippingFeePolicy policy = new ShippingFeePolicy();

    @ParameterizedTest(name = "eligible subtotal {0} VND gives fee {1} VND")
    @CsvSource({
        "499999, 30000",
        "500000, 0",
        "500001, 0"
    })
    void appliesFreeShippingThreshold(long eligibleSubtotalVnd,
                                      long expectedFeeVnd) {
        assertEquals(expectedFeeVnd, policy.feeFor(eligibleSubtotalVnd));
    }
}
```

Parameter names should express roles and units. If a CSV row has many hard-to-read columns or needs multiple objects, `@MethodSource` returning `Arguments` can be clearer. For cases with significantly different actions or outcomes, separate tests are often more readable than an overly wide parameter table.

Do not lump together scenarios that only share data types while serving different business intents. A good parameterized test still has one shared intent.

## Organizing Test Directories and Packages

In a standard Java project, place unit tests in `src/test/java` and mirror the package structure of `src/main/java`. Example:

```text
src/
  main/java/com/example/orders/
    OrderService.java
    ShippingFeePolicy.java
  test/java/com/example/orders/
    OrderServiceTest.java
    ShippingFeePolicyTest.java
```

When a project has multiple test types, use source sets, packages, or class name suffixes according to the existing build configuration:

```text
src/test/java/                 # fast unit tests
src/integrationTest/java/      # integration tests if the build declares the source set
```

Do not invent a new layout just because a subgroup prefers different names. Follow the conventions already used by build tools, IDEs, and CI first. A test placed in a tidy folder that no task runs is worse than an imperfect name.

### Organizing by Component or by Feature?

For small projects, mirroring production packages is usually enough. For large features spanning multiple handlers, policies, and adapters, the team can group tests by feature to read an end-to-end business flow. Choose a structure that makes tests easy to locate and avoids duplicating the same behavior across unclear owners.

Avoid deep directory nesting by individual class or method. Nor should all tests across features be dumped into a generic `tests` package if that breaks connection with production code.

### Separating Unit Tests and Integration Tests

Unit tests should be fast, isolated, and normally require no external services. Integration tests exercise real boundaries such as databases, message brokers, or HTTP clients. Teams should agree on markers so developers can run the fast unit suite while CI runs the integration suite at appropriate stages.

If using the `IT` suffix, JUnit tags, or separate source sets, document how to run them in project docs. Filenames and build configuration must stay consistent; do not let integration tests slip into the unit test task or get skipped in CI.

## Naming Conventions for Test Doubles

Test double names should reflect their role in the test:

| Role | Readable Name Pattern | Meaning |
|---|---|---|
| Stub | `StubExchangeRateProvider` | Returns predefined data |
| Fake | `InMemoryOrderRepository` | Lightweight working implementation |
| Spy/recording | `RecordingEmailGateway` | Records interactions for verification |
| Mock | Named by dependency or role | Verifies expected interactions |
| Dummy | `UnusedAuditContext` | Placeholder value not used |

Not every library uses these terms identically. Names should describe how the object is used in the test and follow the framework's API. Avoid vague names like `Mock1`, `FakeObject`, or `TestService` when responsibility-based names are possible.

Substitute dependencies only at boundaries needing control. Pure domain objects and simple calculations should normally be used directly rather than mocked. When a test checks public outcomes, do not mock every internal call just to make the test easier to write.

## Keeping Tests Independent, Deterministic, and Parallel-Safe

Team conventions should protect test independence. One test must not rely on an earlier test having run or leave behind state for the next test.

Helpful defaults:

- Create fresh mutable objects for each test.
- Use deterministic data; avoid random numbers or real time unless the source is controlled.
- Use `Clock.fixed` when testing time-based rules.
- Use isolated databases/schemas or unique IDs for integration tests.
- Clean up executors, schedulers, temporary files, and containers according to lifecycle.
- Do not share mutable static variables across tests.
- Do not assume execution order or completion order of async tasks.
- Do not use `Thread.sleep()` to wait for state; use latches, futures with timeouts, or controllable schedulers.

A test that passes alone but fails in the full suite usually signals shared state, ordering assumptions, or uncleaned resources. When this happens, fix the root cause instead of adding arbitrary delays.

## Using JUnit 5 Consistently Without Overusing Annotations

JUnit 5 provides features like `@Test`, `@Nested`, `@ParameterizedTest`, `@MethodSource`, `@BeforeEach`, and `@AfterEach`. Teams should agree on a few rules:

- Use `@BeforeEach` for preparation genuinely shared by tests in the class.
- Keep data specific to one scenario close to that test.
- Use `@AfterEach` or `AutoCloseable` to clean up resources created in a test.
- Use `@Nested` when grouping by state improves readability.
- Use parameterized tests when examples share one rule.
- Use `@DisplayName` when display names make reports easier to read, while keeping method names meaningful.
- Avoid deeply layered hidden setups that force readers to trace multiple helpers to understand inputs.

Do not use an annotation simply because the framework supports it. A simple test with local data is often clearer than a complex fixture with many lifecycle hooks.

## Balancing Consistency and Author Judgment

Conventions are shared defaults to reduce coordination cost, not laws banning every exception. A case with special data, an integration test needing its own fixture, or a property-based test with a different structure can still make sense.

When deviating from defaults, authors should explain why in code or the review description if the reason is not obvious. Reviewers should judge based on clarity, stability, and maintainability rather than merely checking template conformance.

If the team disagrees on a convention:

1. Identify the concrete problem the current convention causes.
2. Compare two or three examples in the codebase instead of debating abstractly.
3. Choose the option that helps readers understand behavior and lowers maintenance cost.
4. Record the decision briefly where the team looks things up.
5. Trial it in a small scope and adjust if issues arise.

A heavy approval process is unnecessary for every naming tweak. For small decisions, agreeing in review and updating a sample test is usually enough.

## Bringing Conventions into Code Review

Reviewers can use a consistent set of questions:

- Do test names clearly state behavior and conditions?
- Is the data meaningful and are related fields consistent?
- Are inputs, actions, and assertions easy to recognize?
- Does the test verify contract outcomes rather than internal details?
- Do fixtures hide important values or create shared state?
- Do tests run independently and deterministically?
- Are tests placed in the right package/source set and executed by CI?
- Do test doubles have role-reflecting names and substitute only necessary dependencies?
- Can setup be simplified or independent behaviors split?

Reviews should prioritize issues causing wrong results, flakiness, or reader confusion. Do not block a behaviorally correct change just because the author used a reasonable test naming variant differing from the doc example, unless the team explicitly adopted a strict convention for technical reasons.

## Process for Establishing and Maintaining Team Conventions

A lightweight approach:

1. **Observe existing code:** find what causes hard-to-read tests, hard-to-find files, or flaky tests.
2. **Pick small defaults:** agree on class/test names, AAA or GWT structure, data naming, and fixture placement.
3. **Write reference examples:** one unit test class, one parameterized test, and one moderately complex fixture.
4. **Apply during TDD:** use conventions when adding new Red tests, implementing Green, and refactoring.
5. **Bring into review:** reference conventions when they solve practical problems.
6. **Adjust based on feedback:** if a convention adds boilerplate or hides data, revise it.
7. **Keep docs short:** record principles, examples, and common exceptions where members can find them easily.

There is no need to rewrite all old tests immediately. When touching a class to add behavior, improve names or fixtures within a reasonable scope without turning feature work into a repository-wide reformat.

## Common Mistakes

- **Overly detailed conventions:** forcing every test to share the same line count, comments, or layout regardless of purpose. Keep defaults brief and allow reasoned exceptions.
- **Test names mentioning only methods:** `testCalculate()` does not tell what outcome is protected. Name by behavior and condition.
- **Overly long names repeating data:** names become unreadable prose. Keep only details that distinguish scenarios.
- **Abbreviated or meaningless data:** `a`, `b`, `x1` hide context. Use role names and units where needed.
- **Premature shared fixtures:** creating a factory for a single simple test adds abstraction layers. Start with local data.
- **Oversized shared fixtures:** changing one default impacts unrelated tests. Split by domain concept and feature.
- **Builders with too many hidden defaults:** readers cannot see actual test data. Make key properties explicit at the usage site.
- **Too many setup layers:** tracing multiple helpers just to understand a test. Keep data and actions close together.
- **Directory layout mismatched with build:** tests do not run or run under the wrong task. Follow existing source sets and conventions.
- **Sharing mutable state:** tests depend on order and cannot run safely in parallel. Create isolated data or immutable fixtures.
- **Mocking every object:** tests check implementation instead of behavior. Use real domain objects and swap dependencies only at boundaries needing control.
- **Reviewing form over risk:** focusing on underscores or comment placement while missing wrong assertions. Prioritize correctness and comprehension.

## Team Conventions Checklist

- [ ] The team has an intuitive default for test class names and test method names.
- [ ] Test names describe behavior and important conditions.
- [ ] The team picks AAA or GWT as a default presentation without requiring both.
- [ ] Assertions verify contract outcomes or contract-level interactions.
- [ ] Test data carries business meaning, clear names, and appropriate units.
- [ ] Sensitive data is replaced with synthetic data.
- [ ] Local data is preferred; fixtures are shared only with clear benefit.
- [ ] Factories/builders have domain names and do not hide key properties.
- [ ] Package/source set structure aligns with the current build and CI.
- [ ] Tests are independent, deterministic, and clean up resources per lifecycle.
- [ ] Test doubles have role-reflecting names and do not substitute unnecessarily.
- [ ] Conventions allow reasonable exceptions and are revised when no longer helpful.

## Conclusion

Good team conventions help everyone read and add tests in a familiar way without increasing ceremony. Agree on test names that express behavior, meaningful data, package layouts aligned with the build, and just-enough fixture sharing. Start with local data, extract factories when genuine duplication appears, keep tests independent, and use assertions that protect contracts. Within Red–Green–Refactor, these defaults make new tests easier to review, failures simpler to diagnose, and refactoring safer. When a convention stops helping the team work better, adjust it using concrete examples rather than keeping it out of habit.

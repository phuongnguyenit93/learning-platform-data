# Writing Your First Test Case with JUnit Jupiter

JUnit Jupiter is the testing API for Java commonly used to write and run automated tests in a project. When practicing Test-Driven Development (TDD), developers use Jupiter to describe expected behavior, run the test and observe a **Red** result, write just enough code to reach **Green**, and then **Refactor** while keeping tests passing.

This lesson walks through creating a first test case, reading test structure, running with Maven or Gradle, expanding boundary-case checks, and isolating dependencies. Examples use shipping fee calculation rules to illustrate behavior-focused testing.

## 1. Where Does JUnit Jupiter Sit in JUnit 5?

JUnit 5 is a testing architecture composed of three cooperating parts:

- **JUnit Platform:** The foundation for launching and discovering test suites from IDEs, Maven, Gradle, or other tools.
- **JUnit Jupiter:** The programming model and API for writing JUnit 5–style tests, including annotations, assertions, and extensions.
- **JUnit Vintage:** An engine supporting execution of JUnit 3 and JUnit 4 tests on JUnit Platform during migration.

When we say "writing tests with JUnit Jupiter," we refer to Jupiter's API and programming model. The Jupiter engine is responsible for discovering and running those tests on the Platform. For new Java projects, configuring Jupiter and enabling JUnit Platform for the test runner is usually all that is needed.

## 2. Adding JUnit Jupiter to the Project

First, check whether the project uses Maven or Gradle and which Java version it supports. Prefer JUnit versions managed centrally via a BOM, version catalog, or shared team configuration to avoid mixing API and engine versions.

### Maven

Add the `junit-jupiter` dependency with `test` scope in `pom.xml`. The `junit.version` value should be declared in `properties` or managed by the project's BOM.

```xml
<properties>
    <junit.version>VERSION_MANAGED_BY_PROJECT</junit.version>
</properties>

<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>${junit.version}</version>
        <scope>test</scope>
    </dependency>
</dependencies>
```

Maven requires a Maven Surefire Plugin version that supports JUnit Platform to discover and run Jupiter tests. If the project already has plugin configuration or a parent POM managing plugins, use that configuration instead of adding a conflicting version.

### Gradle Kotlin DSL

In `build.gradle.kts`, declare the test dependency and configure the `test` task to use JUnit Platform:

```kotlin
dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:VERSION_MANAGED_BY_PROJECT")
}

tasks.test {
    useJUnitPlatform()
}
```

Replace `VERSION_MANAGED_BY_PROJECT` with the version managed by the project. If the project uses Groovy DSL, dependency syntax differs slightly, but you still need to enable `useJUnitPlatform()` for the test task.

Typically, production code resides in `src/main/java` and test code resides in `src/test/java`. Keeping the test class in the same package as the class under test makes finding classes and accessing package APIs easier. A test class usually ends with `Test`, such as `ShippingFeeCalculatorTest`.

## 3. Structure of a Jupiter Test Case

A basic test case consists of three parts following the **Arrange – Act – Assert** pattern:

1. **Arrange:** Create the objects and input data needed.
2. **Act:** Invoke the behavior under test.
3. **Assert:** Compare the actual result against the expected result.

Small example:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class CalculatorTest {
    @Test
    void addsTwoNumbers() {
        // Arrange
        var calculator = new Calculator();

        // Act
        var result = calculator.add(2, 3);

        // Assert
        assertEquals(5, result);
    }
}
```

`@Test` marks the method as a Jupiter test case. `assertEquals(expected, actual)` verifies that the actual value equals the expected value. When results do not match, JUnit reports a test failure and displays both values for investigation.

Several conventions keep tests readable:

- Name tests after the behavior and condition, e.g., `returnsFreeShippingWhenOrderMeetsThreshold`.
- Each test focuses on a single behavior that can be understood independently.
- Use clear input data and concrete expected outcomes.
- Do not depend on execution order or leftover state from other tests.
- Test observable behavior through public APIs, avoiding coupling tests to internal implementation details.

## 4. Writing the First Test Case Using Red–Green–Refactor

Suppose the business requirement is: orders with a subtotal below 500,000 VND incur a 30,000 VND shipping fee; orders of 500,000 VND or more receive free shipping. Negative totals are invalid input.

We will develop `ShippingFeeCalculator` using TDD. The rule to test is described independently of implementation: input is the order subtotal, output is the shipping fee.

### Step 1: Red — Write the Test First

Create `ShippingFeeCalculatorTest.java` in `src/test/java`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class ShippingFeeCalculatorTest {
    @Test
    void chargesStandardFeeBelowFreeShippingThreshold() {
        var calculator = new ShippingFeeCalculator();

        assertEquals(30_000L, calculator.calculate(499_999L));
    }
}
```

The test states the behavior clearly: when the subtotal is 499,999 VND, the shipping fee must be 30,000 VND. If the production class does not exist yet, create a minimal skeleton so the project compiles, for example:

```java
public class ShippingFeeCalculator {
    public long calculate(long orderTotal) {
        return 0L;
    }
}
```

Run the test. It compiles but fails at the assertion because the actual result is `0`, whereas `30000` was expected. This is a useful Red signal: the test executed and proved the required behavior is not yet implemented. If the test fails merely due to missing imports, misconfiguration, or compilation errors, fix the environment issue first; a compilation error does not substitute for the behavioral feedback we want to observe.

### Step 2: Green — Write Minimal Code to Make the Test Pass

Replace the temporary body with an implementation of the rule:

```java
public final class ShippingFeeCalculator {
    private static final long FREE_SHIPPING_THRESHOLD = 500_000L;
    private static final long STANDARD_SHIPPING_FEE = 30_000L;

    public long calculate(long orderTotal) {
        if (orderTotal < 0) {
            throw new IllegalArgumentException("Order total cannot be negative");
        }

        return orderTotal >= FREE_SHIPPING_THRESHOLD
            ? 0L
            : STANDARD_SHIPPING_FEE;
    }
}
```

Re-run `ShippingFeeCalculatorTest`. The expected outcome is that the test turns passing: the shipping fee for an order of 499,999 VND equals 30,000 VND. The current code satisfies the tested rule without introducing unnecessary complexity.

### Step 3: Expand Boundary-Case Tests

Once the first case passes, add cases immediately below, exactly at, and immediately above the threshold. JUnit Jupiter supports parameterized tests via `@ParameterizedTest` and `@CsvSource`, allowing the same behavior to run with multiple datasets:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class ShippingFeeCalculatorTest {
    private final ShippingFeeCalculator calculator = new ShippingFeeCalculator();

    @ParameterizedTest
    @CsvSource({
        "0, 30000",
        "499999, 30000",
        "500000, 0",
        "500001, 0"
    })
    void calculatesShippingFeeAtAndAroundThreshold(
        long orderTotal,
        long expectedFee
    ) {
        assertEquals(expectedFee, calculator.calculate(orderTotal));
    }

    @Test
    void rejectsNegativeOrderTotal() {
        assertThrows(
            IllegalArgumentException.class,
            () -> calculator.calculate(-1L)
        );
    }
}
```

`@CsvSource` supplies each pair of order subtotal and expected fee. JUnit runs the parameterized method once per data row. The negative test case verifies the error contract: negative input must throw `IllegalArgumentException`. These tests cover the threshold value and both sides of the threshold while also checking invalid input.

If adding a new case fails, determine whether the bug is in the production rule or in how the test was written. Adjust the code to meet the requirement, re-run all related tests, and only then proceed. Do not change expected results just to turn a wrong implementation green.

### Step 4: Refactor — Improve the Design

Once tests pass, review constant names, method names, and conditional structure. For example, extracting the threshold and fee into named constants makes business meaning clearer. If multiple shipping policies emerge later, consider moving policies into a separate object or injecting configuration via the constructor.

After each structural change, re-run the tests. Refactoring is complete only when observable behavior remains unchanged. Avoid adding abstractions merely to make an example look more complex; let real needs and maintenance pain guide design changes.

## 5. Commonly Used Annotations and Assertions

JUnit Jupiter provides annotations for organizing tests and assertions for verifying outcomes.

| Annotation | Purpose |
|---|---|
| `@Test` | Marks a standard test method. |
| `@DisplayName` | Sets a readable display name for a test class or method. |
| `@BeforeEach` | Runs a setup method before each test case. |
| `@AfterEach` | Runs a teardown method after each test case. |
| `@BeforeAll` | Runs once before all test cases in the class; by default the method usually needs to be `static`. |
| `@AfterAll` | Runs once after all test cases in the class; by default the method usually needs to be `static`. |
| `@Nested` | Groups related tests in nested classes. |
| `@ParameterizedTest` | Runs the same test method with multiple parameter sets. |
| `@Disabled` | Temporarily skips a test; state the reason clearly and track it to avoid leaving it forgotten. |

Basic assertions:

| Assertion | When to Use |
|---|---|
| `assertEquals(expected, actual)` | Actual result must equal expected value. |
| `assertTrue(condition)` / `assertFalse(condition)` | Condition must be true or false. |
| `assertNull(value)` / `assertNotNull(value)` | Checks whether a value is null or non-null. |
| `assertThrows(Exception.class, executable)` | Verifies that an action throws the expected exception type. |
| `assertAll(...)` | Groups multiple assertions so JUnit reports all failures in the group. |

Exception verification should check the right exception type and, when the message is part of the contract, may also check the message:

```java
var exception = assertThrows(
    IllegalArgumentException.class,
    () -> calculator.calculate(-1L)
);

assertEquals("Order total cannot be negative", exception.getMessage());
```

Check the message only when it is stable and meaningful to callers. If the message is purely an internal detail, checking the exception type alone is less brittle.

## 6. Running Tests and Reading Results

You can run a test class from the IDE by clicking the run icon next to the class or method. In a terminal, use the command matching your project's build tool.

With Maven Wrapper on Windows:

```powershell
.\mvnw.cmd -Dtest=ShippingFeeCalculatorTest test
```

With Gradle Wrapper on Windows:

```powershell
.\gradlew.bat test --tests "*ShippingFeeCalculatorTest"
```

In practice, run tests from the project root and use the wrapper committed to the repository. If the project has no wrapper, use the Maven or Gradle command installed and managed by the team.

Results typically report the number of tests run, passed, failed, and skipped. When a test fails:

1. Read the test method name and assertion message to see which behavior failed.
2. Compare expected against actual; inspect input data and boundary conditions.
3. Read the stack trace at the test line and the production code call site.
4. Fix the root cause, re-run the failing case, and then run the entire related test group.

Common configuration issues:

- **No tests found:** Verify the file is in the test source set, the class name follows build tool conventions, and the method has `@Test` from package `org.junit.jupiter.api`.
- **Jupiter annotations not recognized:** Check the `junit-jupiter` dependency, engine, and JUnit Platform activation.
- **`@ParameterizedTest` not found:** Check whether dependencies include the Jupiter Params module; the `junit-jupiter` aggregator artifact normally includes it.
- **Errors from mixed JUnit versions:** Check the dependency tree, BOM, and plugins to ensure API, engine, and Platform versions are compatible.
- **Test passes in isolation but fails when running the whole class:** Check for shared state, uncleaned data, or execution-order dependencies.

## 7. Testing Dependencies with Test Doubles

A unit test should focus on the behavior of the object under test. If the object depends on a database, network, or another service, consider replacing that dependency with a **test double** to control data and avoid unintentionally turning unit tests into integration tests.

Three common types of test doubles:

- **Stub:** Returns predetermined data to create a test scenario, e.g., always reporting an item as in stock.
- **Fake:** A simplified yet working implementation, e.g., an in-memory repository replacing a real database.
- **Mock:** Records calls to verify interactions when the interaction itself is part of the contract under test.

Design dependencies via interfaces or constructor injection so production implementations can be supplied in the application and test doubles in tests. For instance, `OrderService` can receive an `InventoryGateway` through its constructor; tests pass a small test-created fake. This controls inventory results without calling an external service.

You do not need to mock every dependency. If an object is simple and deterministic, using it directly can make tests easier to read. Overusing mocks or verifying too many internal calls makes tests fragile during refactoring even when external behavior has not changed. When the goal is to verify how real components communicate, write integration tests in an appropriate environment.

## 8. Principles for Useful and Reliable Tests

- **Test by behavior:** Names and assertions express what callers observe, not line-by-line internal code.
- **Keep tests independent:** Each case prepares its own data and does not rely on execution order or state from other cases.
- **Prioritize speed:** Unit tests should not call real networks or services; keep tests small so they run frequently in the TDD cycle.
- **Intentional data:** Select representative values, near-boundary values, and invalid inputs according to business rules.
- **Do not mask failures:** Avoid catching broad exceptions and ignoring them, overly loose assertions, or marking `@Disabled` without a tracked reason.
- **Separate levels clearly:** Jupiter can be used for many test types; the test level is determined by the actual scope and dependencies under test, not by the `@Test` annotation.
- **Re-run after refactoring:** Every structural change must be protected by the relevant test suite before completion.

## 9. Hands-On Exercise

Create a `DiscountCalculator` class with the rule: orders of 1,000,000 VND or more receive a 10% discount; orders below the threshold receive no discount; negative totals are invalid.

Follow these steps in order:

1. Write a Jupiter test verifying that an order of 1,000,000 VND receives a 100,000 VND discount. Run and observe Red.
2. Write the minimal code to make the test pass (Green).
3. Add tests for 999,999 VND, 1,000,001 VND, and negative totals. You may use `@ParameterizedTest` for valid values.
4. Refactor constant names and calculation structure if needed; re-run all tests.
5. Add one more test case for an input of 0 and explain the expected outcome according to the given rule.

When finished, answer for yourself: which test was written before the code, which tests guard boundary cases, and are there any dependencies that need a test double? Explain clearly based on the test scope.

## Conclusion

JUnit Jupiter provides `@Test`, assertions, parameterized tests, and organizational tools to turn expected behavior into automated feedback. When combined with TDD, start from a small test, observe a meaningful Red, write minimal code for Green, then Refactor and re-run tests. Add boundary data, manage dependencies with test doubles when needed, and keep unit tests fast and independent so code can change safely.

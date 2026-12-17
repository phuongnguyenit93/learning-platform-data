# Why Testing First Drives Design and Creates Early Feedback

Test-Driven Development (TDD) is a software development approach in which every change begins with a small test describing the desired behavior. We write the test first, run it to confirm that it fails, write just enough code for the test to pass, and then improve the structure while keeping tests green. This cycle is commonly called **Red–Green–Refactor**.

Testing first helps clarify requirements as soon as a change begins. When you have to write an example with inputs and an expected outcome, you must decide how the component will be called, which cases are accepted, and which errors must be reported. Tests therefore both verify behavior and give feedback on the design of the interface that other code will use. If tests are small, independent, and fast, defects are detected right after the related change, when the cause is still easy to spot.

TDD does not guarantee that a program is free of bugs, nor does it automatically produce a good architecture. Its value comes from short feedback loops, clear behavioral decisions, and regularly keeping code in a verifiable state.

## 1. How Testing First Creates Early Feedback

A requirement such as “eligible orders receive free shipping” still has many ambiguities: what is the minimum value, how is an order exactly at the threshold handled, and are negative values valid? When translating the requirement into tests, these questions must be resolved with concrete examples.

Tests provide feedback at multiple points:

- **Before writing code:** tests help uncover ambiguous requirements, missing boundary cases, or awkward interfaces.
- **Right after a small change:** tests pinpoint which behavior is not yet correct without needing to start the entire application or manually operate the UI.
- **While improving structure:** the test suite confirms that renaming, extracting functions, or reorganizing code does not alter committed behavior.
- **When fixing bugs later:** regression tests preserve the example that once caused a defect, helping detect if the bug reappears.

Feedback is truly fast only when tests have short execution times and stable results. An in-memory unit test is usually well suited for checking business rules. Tests that require a real database, network, or external service remain important, but should be organized at the appropriate integration layer so they do not slow down every Red–Green–Refactor loop.

## 2. The Red–Green–Refactor Cycle

Red–Green–Refactor is a short cycle repeated for each small behavior:

1. **Red — write a failing test.** Pick a specific behavior, write a test expressing the expected result, and run the test. The test must fail because the behavior has not been implemented yet or the result is not yet right. A compilation error caused by a misspelled class name or missing import is not good enough evidence for the Red step; fix the test error so you can observe failure at the expected assertion.
2. **Green — make the test pass.** Write the least amount of production code possible to satisfy the test. Focus on the behavior currently requested without rushing to build unrequested options or unnecessary abstraction layers. Re-run the relevant test and existing tests.
3. **Refactor — improve the structure.** While tests are green, make the code easier to read and change: name things clearly, eliminate duplication, divide responsibilities reasonably, or clarify dependency boundaries. Do not intentionally add new behavior in this step. Re-run tests to confirm that behavior is preserved.

```mermaid
flowchart LR
    A[Pick a small behavior] --> B[RED: write test and confirm failure]
    B --> C[GREEN: write minimal code to pass]
    C --> D[REFACTOR: improve structure]
    D --> E[Re-run related tests and test suite]
    E --> A
```

You should not skip observing the result at each step. If a newly added test turns green immediately, the behavior may already exist, the test may not actually be checking what needs to be checked, or the test may be using data that makes no difference. If a test turns red due to an unrelated error, fix that cause first and re-run to know precisely what is failing.

## 3. TDD Example with Java and JUnit 5

Suppose the system needs to calculate shipping fees based on the order subtotal, with these rules:

- Subtotals of 500,000 VND or more receive free shipping.
- Subtotals below the threshold must pay 30,000 VND.
- Negative subtotals are invalid data.

We use `long` to represent whole VND amounts in this example, avoiding floating-point errors when calculating money. In real projects, use the data type and rounding rules agreed upon for the domain.

### Red Step: Describe the First Behavior

Start with a test for an order just below the free-shipping threshold:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ShippingFeeCalculatorTest {

    @Test
    void chargesStandardFeeBelowFreeShippingThreshold() {
        ShippingFeeCalculator calculator = new ShippingFeeCalculator();

        assertEquals(30_000L, calculator.calculate(499_999L));
    }
}
```

So that the test can compile and run, you can create a minimal class with a temporary return value:

```java
final class ShippingFeeCalculator {
    long calculate(long subtotal) {
        return 0L;
    }
}
```

When running the test, JUnit reports an actual result of `0` while the expected result is `30_000`. This is a meaningful failure: the test successfully called the method, and the assertion pinpoints the missing behavior.

### Green Step: Implement the First Behavior

Replace the temporary body with logic that satisfies the first test:

```java
final class ShippingFeeCalculator {
    private static final long FREE_SHIPPING_THRESHOLD = 500_000L;
    private static final long STANDARD_FEE = 30_000L;

    long calculate(long subtotal) {
        return subtotal >= FREE_SHIPPING_THRESHOLD ? 0L : STANDARD_FEE;
    }
}
```

Re-run the first test. When the assertion passes, we have evidence for the below-threshold behavior. There is no need yet to add multi-tier fee configuration, a promotions system, or a general policy engine if current requirements do not ask for them.

### Expanding Tests to Check Boundaries

Next, add examples on both sides of the threshold and for invalid data. JUnit 5 supports `@ParameterizedTest` and `@CsvSource` to test multiple datasets against the same rule:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class ShippingFeeCalculatorTest {
    private final ShippingFeeCalculator calculator = new ShippingFeeCalculator();

    @ParameterizedTest
    @CsvSource({
        "0, 30000",
        "499999, 30000",
        "500000, 0",
        "500001, 0"
    })
    void calculatesFeeAtAndAroundFreeShippingThreshold(
            long subtotal, long expectedFee) {
        assertEquals(expectedFee, calculator.calculate(subtotal));
    }

    @Test
    void rejectsNegativeSubtotal() {
        assertThrows(
            IllegalArgumentException.class,
            () -> calculator.calculate(-1L)
        );
    }
}
```

The new tests verify both the exact threshold value and both sides of the threshold. If the condition in the code is accidentally changed from `>=` to `>`, the test at `500000` will detect the discrepancy. The negative data test verifies the input contract via the declared exception type.

The negative data test will fail against the first Green version because `-1` still receives the standard fee. This is new feedback leading to the next change: validating input before calculating the fee. After adding this check, the complete production class is:

```java
final class ShippingFeeCalculator {
    private static final long FREE_SHIPPING_THRESHOLD = 500_000L;
    private static final long STANDARD_FEE = 30_000L;

    long calculate(long subtotal) {
        if (subtotal < 0) {
            throw new IllegalArgumentException("Subtotal must not be negative");
        }

        return subtotal >= FREE_SHIPPING_THRESHOLD ? 0L : STANDARD_FEE;
    }
}
```

In a Gradle project, the test configuration needs JUnit Jupiter and the JUnit 5 platform enabled; the example below assumes library versions are managed by a version catalog or BOM:

```groovy
dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter")
}

tasks.test {
    useJUnitPlatform()
}
```

### Refactor Step: Improve While Preserving Behavior

Once the tests are all green, you can keep the threshold and standard fee as clearly named constants as in the example above. If the fee calculation logic starts branching by delivery zone, customer type, or weight, tests can reveal that the method is taking on too many responsibilities. At that point, extract the appropriate policy or move configuration into a separate component, step by step with confirming tests.

Just because you can introduce an additional interface, factory, or strategy does not mean you should. Good refactoring clarifies the structure needed for current requirements while keeping tests easy to understand. If you are only renaming a variable or extracting a simple expression, there is no need to add a new architectural layer.

## 4. Why Can Testing First Drive Design?

When writing tests first, the developer stands in the shoes of the consumer using the functionality. This creates several useful design effects:

- **Clarifying the public interface.** A test must instantiate objects, call methods, and inspect results. If it takes too many steps or requires accessing internal state, the API may be awkward to use.
- **Encouraging clear responsibilities.** A test focused on one behavior helps identify when a class or method is doing too much. Separating responsibilities properly usually makes both production code and tests simpler.
- **Exposing dependencies.** If a test has to connect to the network, wait on a real clock, or boot the entire system just to check a single rule, business logic may be tightly coupled to infrastructure.
- **Encouraging explicit dependencies.** Passing a repository, payment gateway, or clock through a constructor shows readers what a component needs and allows tests to replace that dependency with a test double.
- **Keeping design behavior-oriented.** Tests should check observable outcomes through the public interface. When tests depend on private fields, internal call orders, or specific class structures, a behavior-preserving refactoring can break tests.

Hard-to-write tests can be a design signal, though they do not always prove a design is wrong. An inherently complex business process may require substantial setup data. Examine whether the complexity comes from genuine business rules or from hidden dependencies, shared state, and mixed responsibilities.

## 5. Handling Dependencies with Test Doubles

A component often depends on a database, external service, file system, clock, or random number generator. Calling real dependencies in every unit test makes tests slow, hard to reproduce, and prone to failing due to the environment. A **test double** is a replacement object used in tests to control or observe a dependency.

For example, an invoicing service needs an exchange rate. We route fetching the exchange rate through an interface:

```java
import java.math.BigDecimal;
import java.util.Objects;

interface ExchangeRateProvider {
    BigDecimal vndPerUnit(String currency);
}

final class InvoiceService {
    private final ExchangeRateProvider exchangeRates;

    InvoiceService(ExchangeRateProvider exchangeRates) {
        this.exchangeRates = Objects.requireNonNull(exchangeRates);
    }

    BigDecimal totalInVnd(BigDecimal amount, String currency) {
        return amount.multiply(exchangeRates.vndPerUnit(currency));
    }
}
```

In a unit test, you can pass a stub returning a fixed exchange rate:

```java
import org.junit.jupiter.api.Test;

import java.math.BigDecimal;

import static org.junit.jupiter.api.Assertions.assertEquals;

class InvoiceServiceTest {

    @Test
    void calculatesTotalUsingProvidedExchangeRate() {
        ExchangeRateProvider fixedRate = currency -> {
            assertEquals("USD", currency);
            return new BigDecimal("25.0");
        };
        InvoiceService service = new InvoiceService(fixedRate);

        BigDecimal actual = service.totalInVnd(
            new BigDecimal("10.0"), "USD");

        assertEquals(0, new BigDecimal("250.0").compareTo(actual));
    }
}
```

The test does not need to call an external exchange-rate service. It controls the returned data, runs fast, and produces repeatable results. This abbreviated example only illustrates replacing a dependency; real monetary systems also have to specify precision, scale, and rounding rules.

Common types of test doubles:

| Type | Purpose | Example |
|---|---|---|
| Dummy | Provides a value to pass in, though the test never uses it. | A required parameter object in a constructor. |
| Stub | Returns predefined data to test the outcome of the component under test. | `ExchangeRateProvider` always returning a fixed rate. |
| Fake | Has a simple yet working implementation within the test scope. | A repository storing data in a `Map` instead of a database. |
| Mock | Records or verifies expected interactions. | Verifying the payment gateway is called with the amount to charge. |

Mocks are useful when an interaction is part of the contract, such as sending a notification after an order is confirmed. Do not mock every class or verify every internal call. If a test only cares about the business outcome, a stub or fake is usually less constraining. Overusing mocks makes tests dependent on implementation details and makes refactoring difficult.

Some dependencies often need to be controlled specifically:

- **Time:** inject `java.time.Clock` into components that read time; in tests use `Clock.fixed(...)` to create a deterministic point in time.
- **Stored data:** use a fake repository in unit tests and test the adapter against a real database at the integration layer.
- **Network and external services:** use stubs or mocks to simulate success responses, errors, and timeouts; maintain separate integration tests for real connection configurations.
- **Randomness:** pass a controllable number generator or seed so test results are repeatable.

## 6. Choosing Boundary Cases Intentionally

Good tests cover input classes and boundaries that are meaningful to the business rule. Writing more identical tests does not necessarily increase confidence. Look for points where the outcome can change, data can be invalid, or state can transition in multiple directions.

| Category to Consider | Question | Example |
|---|---|---|
| Normal values | Does the common path work? | An order with a subtotal between 0 and the free shipping threshold. |
| Boundaries | Where does a condition change the outcome? | 499,999, 500,000, and 500,001 VND. |
| Invalid data | Which inputs does the system reject and how does it report errors? | Negative subtotal, unsupported currency code. |
| Empty or missing data | How does the component behave when there is no data? | Empty item list, missing required field. |
| State and ordering | Does the outcome depend on previous operations? | Submitting the same request twice, canceling a paid order. |
| Dependency failures | How does the system react when an external component fails? | Timeout, payment declined, storage error. |

A helpful technique is partitioning inputs into equivalence classes: values within the same class are processed by the same rule. Then pick a representative for each class and test right along the boundaries between them. With the condition “500,000 or more,” testing right at 500,000 is especially important because it distinguishes `>=` from `>`.

There is no need to generate every possible combination. Prioritize cases tied to rules, failure consequences, and the system’s defect history. For arithmetic operations, consider overflow, precision, and rounding. For multi-step workflows, consider invalid states, repeated operations, and mid-process failures.

## 7. Keeping the Feedback Loop Fast and Reliable

TDD is useful only when the team can run tests frequently. Several practices help keep the loop short:

1. Write a test for one small behavior, naming it to express the condition and expected result.
2. Prepare data right inside the test or via shared data-builder helpers with clear intent.
3. Avoid real network calls, `Thread.sleep`, depending on the current clock time, or sharing state across unit tests.
4. Run the recently changed test first for fast feedback, then run the full relevant test suite before completing the change.
5. When a test fails, read the assertion and input data first; determine whether it is a production, test, or environment error before fixing it.
6. Keep tests independent so they can run individually or in any order and still produce the same result.

Test names should describe behavior rather than internal method names. The **Arrange–Act–Assert** structure helps readers see the input data, the action being tested, and the expected result. Each test should have one primary objective; if a test checks multiple unrelated behaviors, it becomes harder to tell which part failed when it breaks.

Unit tests do not replace integration tests or end-to-end tests. Unit tests verify small logic in a controlled environment. Integration tests verify that components connect properly with each other, such as a repository working with a database. End-to-end tests verify a critical flow from the user's perspective. Dividing layers properly gives fast feedback for frequently changing logic while still checking the system's real boundaries.

## 8. Common Mistakes When Practicing TDD

- **Writing tests without verifying the Red step:** a test might always stay green or fail to actually check the desired behavior. Run the test before writing logic and read the failure reason.
- **Accepting compilation errors as Red evidence:** syntax errors or missing imports have not verified the assertion. Bring the code to a runnable state to observe the targeted failure.
- **Writing too much code in the Green step:** implementing multiple untested scenarios enlarges the scope of change and makes it hard to know which parts are actually needed.
- **Refactoring while tests are still red:** when behavior is not yet confirmed, changing structure simultaneously makes root causes harder to find. Get tests back to green first.
- **Testing internal details:** tests calling private methods or verifying call orders outside the contract break easily when structure is improved.
- **Overusing mocks:** mocking every dependency makes tests verbose and tightly coupled to implementation. Simulate only boundaries that need control or interactions that need verification.
- **Neglecting integration tests:** unit tests with fakes do not prove that database access, network configuration, or real systems are configured accurately.
- **Allowing flaky tests:** depending on time, execution order, shared data, or external services makes the team reluctant to run tests regularly.

## 9. Applying TDD When Fixing Bugs and Working with Legacy Code

For a reproduced bug, start with a regression test expressing the bug-triggering condition and the required correct result. Run the test to confirm it fails on the current version, fix the code with the smallest change, and then re-run the new test along with related tests. The regression test preserves knowledge about the defect and prevents it from returning in future changes.

For legacy code without tests, you can begin with **characterization tests**: recording current behavior on flows that need to stay intact before refactoring. If an existing behavior is already known to be a bug, write the test for the desired correct result and confirm it fails before fixing it; do not turn a known bug into a contract to preserve. Once an area of code is protected, improve it in small pieces instead of rewriting everything at once.

TDD works when the team chooses the right behaviors, observes all three Red–Green–Refactor steps, and keeps tests easy to run. Writing tests first forces requirements to become concrete, reveals the interface from the caller's perspective, and exposes hard-to-control dependencies. When tests are designed at the right layers, they generate early feedback so the team can change code more safely across many development cycles.

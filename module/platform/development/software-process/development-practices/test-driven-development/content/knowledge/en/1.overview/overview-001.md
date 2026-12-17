# What Test-Driven Development (TDD) Is and Which Problems It Solves

Test-Driven Development (abbreviated as TDD) is a way of developing software in which a developer writes an automated test for the desired behavior before writing the production code to produce that behavior. Each small change goes through the **Red–Green–Refactor** cycle: create a failing test, write the minimum amount of code to make the test pass, then improve the design while keeping all tests passing.

TDD turns requirements into executable examples. Instead of relying solely on descriptions such as “orders of sufficient value qualify for free shipping,” the team clearly defines which values qualify for free shipping, which values must pay a fee, and how invalid data is handled. Those examples both guide the implementation and become a safety net when code is changed later.

TDD is a core practice in test-driven software development. When combined with JUnit, test doubles, boundary case testing, and appropriate dependency management, TDD helps create fast feedback, clarify behavior, and reduce the risk of regressions when improving code.

## The Red–Green–Refactor Cycle

```mermaid
flowchart LR
    A[Pick a small behavior] --> B[RED: write a failing test]
    B --> C[GREEN: write minimal code]
    C --> D[REFACTOR: improve design]
    D --> E[Re-run the test suite]
    E --> A
```

### Red: Describe Behavior with a Failing Test

Pick a small rule, write a test expressing the expected result, and run it. The test must fail because the behavior has not yet been implemented or is not yet correct. This step confirms that the test actually detects the missing behavior that needs to be addressed.

A run may fail because the code does not yet compile, but after creating the minimal skeleton so the test can run, you should observe a clear assertion failure, such as the actual value differing from the expected value. If a newly written test passes immediately, check whether it is actually testing the new behavior or merely repeating a case that is already covered.

### Green: Write Just Enough Code

Modify the production code with the simplest solution that can make the current test pass. Do not yet build capabilities that have not been requested, create speculative abstraction layers, or optimize prematurely. After the target test passes, re-run related tests to detect regressions.

### Refactor: Improve Design While Behavior Is Protected

While the test suite is passing, you can rename identifiers, extract functions, eliminate code duplication, clarify responsibilities, or adjust dependency structure. Refactoring must preserve observable behavior. Re-run tests after every meaningful change to know immediately if an edit accidentally breaks the result.

These three steps form a short loop. Each iteration should address only one rule or a small part of a rule. Small loops make it easier to identify the cause of a failure and limit the time you have to hold many unverified changes in your head.

## Which Problems Does TDD Solve?

**Ambiguous or easily misinterpreted requirements.** A test forces the team to specify concrete inputs, outputs, and conditions. For example, “orders from 500,000 VND get free shipping” requires clarifying whether an order of exactly 500,000 VND is free. When a rule is expressed as a test, the coder and the reviewer have a shared example to discuss.

**Regressions when modifying code.** A change can break behavior elsewhere even while the new feature works. The automated test suite records the agreed-upon behaviors; after refactoring or adding rules, the team can re-run them to catch defects early.

**Tightly coupled and hard-to-test designs.** If a class creates a database connection, reads the system clock, and calls an external service directly inside a business function, testing becomes slow and environment-dependent. Writing tests first often exposes such coupling points: to test easily, we need to pass dependencies in from the outside and separate business rules from infrastructure.

**Missed boundary cases.** When having to write examples before implementation, developers have the opportunity to identify near-threshold values, empty data, negative numbers, maximum values, or cases where data is not found. This helps tests cover important behavior instead of only proving that the normal case works.

**Overly slow feedback.** A well-designed unit test usually runs quickly and tests only a small part of the system. Developers recognize errors immediately while the change is still small, instead of waiting until running manual tests or full-system tests.

TDD does not guarantee that software is bug-free. Tests only verify the behaviors and conditions that have been described; incorrect requirements, real-world data differing from expectations, or defects in the integration environment can still slip through. Quality depends on choosing the right behaviors, designing good tests, and combining appropriate testing levels.

## Example: Building a Shipping Fee Calculator with Java and JUnit 5

Suppose a store’s rules are:

- Orders with a subtotal less than 500,000 VND must pay a shipping fee of 30,000 VND.
- Orders with a subtotal of 500,000 VND or more receive free shipping.
- A negative subtotal is invalid data and must be rejected.

We can practice TDD by adding one behavior at a time.

### First Iteration: Orders Below the Threshold Must Pay a Fee

Write the test first:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class ShippingFeeCalculatorTest {
    private final ShippingFeeCalculator calculator =
            new ShippingFeeCalculator();

    @Test
    void chargesStandardFeeBelowFreeShippingThreshold() {
        assertEquals(30_000, calculator.calculate(499_999));
    }
}
```

If the class or method does not exist yet, first create the skeleton so the test code compiles. You can temporarily have the method return `0`; then the test runs but fails because the actual result does not equal `30_000`. After confirming this failure, implement the simple code to return `30_000`. The test transitions to passing.

### Next Iteration: Free Shipping Exactly at the Threshold

Add a test for the value equal to the threshold:

```java
@Test
void waivesFeeAtFreeShippingThreshold() {
    assertEquals(0, calculator.calculate(500_000));
}
```

The version that only returns `30_000` will fail with the new test. Update the calculation to distinguish the two value ranges:

```java
public int calculate(int subtotal) {
    return subtotal >= 500_000 ? 0 : 30_000;
}
```

Re-run both tests. One test verifies the below-threshold case, and the other verifies that the threshold is included in the free group.

### Next Iteration: Rejecting a Negative Subtotal

Add a test for invalid data:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

@Test
void rejectsNegativeSubtotal() {
    assertThrows(
            IllegalArgumentException.class,
            () -> calculator.calculate(-1)
    );
}
```

The current implementation still returns a shipping fee for negative numbers, so the test fails. Add input validation before calculating the fee. Afterward, you can refactor the hardcoded values into constants so their names express the meaning of the rules.

### Result After the Iterations

The complete test suite can use parameterized tests to check multiple values around the threshold:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class ShippingFeeCalculatorTest {
    private final ShippingFeeCalculator calculator =
            new ShippingFeeCalculator();

    @ParameterizedTest
    @CsvSource({
            "0, 30000",
            "499999, 30000",
            "500000, 0",
            "500001, 0"
    })
    void calculatesFeeAtAndAroundThreshold(int subtotal, int expectedFee) {
        assertEquals(expectedFee, calculator.calculate(subtotal));
    }

    @Test
    void rejectsNegativeSubtotal() {
        assertThrows(
                IllegalArgumentException.class,
                () -> calculator.calculate(-1)
        );
    }
}
```

Production code after refactoring:

```java
public final class ShippingFeeCalculator {
    private static final int FREE_SHIPPING_THRESHOLD = 500_000;
    private static final int STANDARD_SHIPPING_FEE = 30_000;

    public int calculate(int subtotal) {
        if (subtotal < 0) {
            throw new IllegalArgumentException(
                    "Subtotal must not be negative"
            );
        }

        return subtotal >= FREE_SHIPPING_THRESHOLD
                ? 0
                : STANDARD_SHIPPING_FEE;
    }
}
```

The example uses integer Vietnamese dong to focus on the threshold rule. For systems supporting multiple currencies or calculations with fractional amounts, you should use an appropriate monetary representation such as `BigDecimal` combined with a currency code, and explicitly specify the rounding rule. TDD helps get those rules stated as tests before implementation.

JUnit 5 provides the commonly used components shown in the example:

| Component | Purpose |
|---|---|
| `@Test` | Marks a test method. |
| `assertEquals(expected, actual)` | Compares the actual result with the expected result. |
| `assertThrows(Type.class, executable)` | Verifies that an operation throws an exception of the expected type. |
| `@ParameterizedTest` and `@CsvSource` | Runs the same behavior with multiple sets of input data. |

Test names should describe the condition and outcome, such as `waivesFeeAtFreeShippingThreshold`. When a test fails, this name helps the reader quickly understand which rule is being violated.

## Intentional Boundary Testing

Boundary cases usually cluster around the point where the result changes. For a free shipping threshold, values just below, equal to, and just above the threshold are more meaningful than many random values in the middle of the range. An example table helps the team see the verified range:

| Input | Expected Result | Meaning |
|---:|---:|---|
| `-1` | Rejected | Invalid data. |
| `0` | `30,000` | Smallest valid value. |
| `499,999` | `30,000` | Just below the threshold. |
| `500,000` | `0` | Exactly at the threshold. |
| `500,001` | `0` | Just above the threshold. |

Not every function has a single numeric threshold. Depending on the business domain, consider equivalence classes and special situations such as empty strings, `null` values, empty lists, nonexistent codes, duplicate records, month transitions, or different time zones. Choose cases based on real rules and risks; there is no need to add data just to inflate the number of tests.

When multiple inputs test the same rule, JUnit parameterized tests help avoid code duplication. However, each row of data needs a clear meaning. When a case fails, the input information must be sufficient to identify the row of data causing the failure.

## Managing Dependencies and Using Test Doubles

A unit test should focus on the behavior of the component under test. If that component calls a database, API, payment system, or system clock, test results can become slow, hard to reproduce, or environment-dependent. You can reduce the issue by injecting dependencies via a constructor or parameter, typically through a small interface expressing what the business logic needs.

For example, an order service needs to know whether a SKU is still in stock:

```java
interface StockGateway {
    boolean hasStock(String sku);
}

final class OrderService {
    private final StockGateway stock;

    OrderService(StockGateway stock) {
        this.stock = stock;
    }

    void place(String sku) {
        if (!stock.hasStock(sku)) {
            throw new IllegalStateException("Out of stock");
        }
        // Continue processing the order.
    }
}
```

In the out-of-stock test case, pass a substitute object that always returns `false`:

```java
@Test
void rejectsOrderWhenStockIsUnavailable() {
    OrderService service = new OrderService(sku -> false);

    assertThrows(
            IllegalStateException.class,
            () -> service.place("SKU-1")
    );
}
```

The substitute object in the example is a *stub*: it returns a predefined answer so the test focuses on `OrderService`'s decision. Common types of test doubles include:

| Type | Role | Usage Example |
|---|---|---|
| Stub | Returns predefined data or results. | Inventory always reports out of stock. |
| Fake | Has a simple but working implementation. | Repository storing data in memory. |
| Mock | Records and verifies calls or interactions. | Verifying the service sends a charge request according to the contract. |
| Spy | Wraps or observes a real object to track certain calls. | Observing how many times a collaborator is called when necessary. |

JUnit 5 provides the test runner framework and assertions; it does not natively provide full mocking capabilities. You can write small stubs or fakes in Java, or use a library such as Mockito when interaction verification is genuinely needed. Prefer checking observable outcomes and state. Only verify calls when the interaction itself is part of the contract, such as not sending a payment charge request when an order is invalid. Mocking too many internal details can make tests brittle whenever the class structure changes.

For time-varying dependencies, inject a controllable time source, such as `Clock` in Java, to test fixed dates and times. For random data, pass a reproducible number generator or seed. Avoid letting tests depend on real time, Internet services, or uncontrolled shared data.

## Organizing Test Levels

TDD usually starts with unit tests because the feedback loop needs to be fast. However, a system still needs multiple levels of testing:

| Test Level | Scope | When to Use |
|---|---|---|
| Unit | A function or a component with controlled dependencies. | Verifying business rules, conditional branches, and boundary cases inside the TDD loop. |
| Integration | Two or more components working together, e.g., a repository with a test database. | Verifying configuration, queries, data mapping, and contracts between components. |
| Acceptance or End-to-End | A business flow across multiple parts of the system. | Verifying critical journeys from the user or business perspective. |

Do not replace every integration test with mocks. Mocks can verify that a component calls the right interface, but they do not prove that the real adapter connects properly to the database or sends the right format to an external service. Keep an appropriate number of integration tests to verify those boundaries. End-to-end tests are usually more time-consuming, so focus on high-value flows.

## How to Practice TDD in Daily Work

1. **Clarify a rule.** Rewrite the requirement into observable conditions and outcomes. If anything is unclear, ask the business owner before guessing an interpretation.
2. **Choose the smallest useful example.** Start with the normal case or the most important rule, then add boundary values and invalid data.
3. **Write the test and verify Red.** Run the new test itself, read the failure reason, and make sure it fails because of the missing behavior.
4. **Implement just enough for Green.** Re-run the new test and related tests. Avoid adding behavior that has not been requested or driven by a test.
5. **Refactor step by step.** Improve naming, structure, and dependency management. After each change, re-run the appropriate test suite.
6. **Expand the verification scope.** Run integration tests or broader tests when changes touch databases, APIs, configuration, or cross-component business flows.
7. **Integrate tests into the shared workflow.** Run the fast test suite during development and let CI run the necessary tests before merging changes.

When working with legacy code that has no tests, you can start with a *characterization test* that records current behavior at the boundary that needs to change. Then make small changes following the TDD cycle. If you discover that current behavior contradicts requirements, clearly agree on the target behavior before updating the test; you should not silently change the expected result just to make the new code pass the test.

## Signs That TDD Is Not Being Applied Well

- **Tests are always green on the first run:** the test may not cover the new behavior or may be checking an unrelated result. Verify that the test can detect the expected defect.
- **Writing an overly large test:** when the test fails, it is hard to tell which rule caused the failure. Split the behavior into smaller examples.
- **Mocking every dependency:** tests may only verify how classes call each other and stop testing real behavior. Use fakes or integration tests where appropriate.
- **Skipping refactoring:** code and tests can continue to bloat, duplicate, or become hard to read. Dedicate a separate step to improving design while the test suite is passing.
- **Testing internal details:** tests tightly coupled to private method names or non-contract call orders easily break when the implementation is reorganized. Test through meaningful public behavior.
- **Equating coverage with quality:** the percentage of executed lines does not tell you whether assertions are right or whether risky cases have been tested. Read the content and value of each test.
- **Letting tests depend on the environment:** tests using shared data, real clocks, or external services can be flaky. Control dependencies and separate integration tests from the fast unit loop.

TDD is especially useful for business rules describable by examples, algorithms with many branches, data processing, and code that is frequently refactored. For areas with too many unknowns, the team may need a short spike to explore the technology or confirm feasibility, and then write tests for the behavior once it is understood. The important thing is using tests to clarify decisions and preserve agreed-upon behavior, rather than treating test count as an end in itself.

## Conclusion

TDD is a repeatable development rhythm: write a failing test to express behavior, write minimal code to make the test pass, and refactor under the protection of the test suite. This approach helps surface misunderstandings and regressions early, encourages controllable dependency management, and brings boundary cases into the design from the start. When combining JUnit, appropriately scoped test doubles, and integration tests at necessary boundaries, TDD creates fast feedback and helps teams change software more safely.

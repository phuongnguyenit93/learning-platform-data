# Keeping Tests as Readable, Maintainable Usage Examples

In Test-Driven Development (TDD), tests are written first to describe expected behavior, guide minimal implementation, and protect behavior during refactoring. As a result, a good test suite also serves as executable usage documentation: by reading the test name, input data, and expected outcome, readers understand how the component is meant to be used.

For the **Practicing Test-Driven Development in the Red–Green–Refactor Cycle** module, writing readable and maintainable JUnit tests helps teams receive fast feedback, understand code contracts clearly, and change designs safely. Tests must be specific enough to catch bugs while remaining focused enough not to become a burden whenever internal structure changes.

## Tests as Usage Examples

Production code shows how the system is implemented. Good tests show how a component is expected to be used. For example, the name `calculatesDiscountForEligibleMember` paired with concrete inputs and outputs communicates a rule far more clearly than a generic name like `testCalculate`.

A valuable test typically answers three questions:

- **What context is being prepared?** Which data and state are relevant to the behavior?
- **What action is being performed?** What is the user or caller requesting?
- **What outcome must be observed?** Which return value, saved state, or boundary interaction proves the behavior is correct?

When tests answer these questions, they help newcomers learn the API, help reviewers verify requirements, and help maintainers see which changes might break a contract. Tests do not need to describe every line of code or explain things already obvious from variable names.

## Organizing a Test with Arrange–Act–Assert

A common structure is **Arrange–Act–Assert (AAA)**:

1. **Arrange:** create the objects, data, and dependencies needed.
2. **Act:** invoke the action under test.
3. **Assert:** verify the meaningful outcome or effect.

For example, suppose a store grants a 10% discount to eligible members when the order value reaches at least 500,000 VND:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class DiscountCalculatorTest {
    @Test
    void appliesMemberDiscountAtMinimumEligibleSubtotal() {
        // Arrange
        var calculator = new DiscountCalculator();
        int subtotal = 500_000;
        boolean member = true;

        // Act
        int discount = calculator.discountFor(subtotal, member);

        // Assert
        assertEquals(50_000, discount);
    }
}
```

The AAA sections do not require comments if the structure is already clear. What matters is that readers recognize which data forms the context, which call is the main action, and which assertion describes the outcome. For short tests, blank lines and clear variable names are usually enough.

If Arrange is much longer than Act and Assert, investigate why. The object may require too many dependencies, test data may be overly complex, or fixtures may be hiding a confusing structure. You can use test-specific factories or builders, provided the scenario's key attributes stay visible.

## Naming Tests After Behavior

The test name is the first thing readers see when a test fails. Names should describe behavior and key conditions, avoiding implementation details or overly broad names.

| Unclear Name | Better Behavior-Oriented Name | Reason |
| --- | --- | --- |
| `testDiscount()` | `appliesMemberDiscountAtMinimumEligibleSubtotal()` | States customer type and boundary condition |
| `testEmpty()` | `rejectsEmptyCart()` | States expected behavior |
| `testSave()` | `storesOrderAfterSuccessfulValidation()` | States outcome and condition |
| `testException()` | `rejectsNegativeQuantity()` | States error-triggering input |

There are multiple valid naming conventions. Some teams use `should...when...`, some use `given...when...then...`, and others use natural descriptive sentences with `@DisplayName`. Choose one consistent convention across the project and keep names concise yet informative. There is no need to repeat the class name in every test method if the class name already provides context.

Example with JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.assertTrue;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.DisplayName;

class CartTest {
    @Test
    @DisplayName("A newly created cart starts empty")
    void startsEmpty() {
        var cart = new Cart();

        assertTrue(cart.isEmpty());
    }
}
```

Method names can stay in English per codebase conventions, while `@DisplayName` supplies a team-friendly description. Crucially, the name must not promise a behavior that the assertions do not actually verify.

## Each Test Should Focus on One Behavior

A test should have one primary reason to fail. If one test method checks price calculation, email sending, database saving, and report formatting, a failure makes it hard to know which contract was violated. Splitting scenarios into focused tests helps failure reports pinpoint issues faster.

"One behavior" does not necessarily equal one assertion. A single behavior may have multiple outcomes to verify. For instance, when placing an order succeeds, the test can verify that the order was saved with the right total and that a receipt was requested to be sent. Those assertions together describe one use case. Conversely, do not lump unrelated cases together just because they share the same object.

Avoid writing one large test with multiple conditional branches inside. If different rules need verification, split them into separately named tests. When using `assertAll`, group related assertions so JUnit reports all failures within the same scenario:

```java
import static org.junit.jupiter.api.Assertions.assertAll;
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class OrderSummaryTest {
    @Test
    void exposesExpectedSummaryForCompletedOrder() {
        var summary = new OrderSummary("ORD-42", 290_000, "COMPLETED");

        assertAll(
                () -> assertEquals("ORD-42", summary.orderNumber()),
                () -> assertEquals(290_000, summary.total()),
                () -> assertEquals("COMPLETED", summary.status())
        );
    }
}
```

Group assertions only when they belong to the same contract. `assertAll` is not a way to turn multiple independent scenarios into one hard-to-read test.

## Choosing Meaningful Test Data

Test data is part of the story. Values like `1`, `2`, or `100` may be valid, yet they do not self-explain why they were chosen. Use data representative of the business domain, name significant values, and highlight boundary cases.

For example, with a discount policy at the 500,000 VND threshold, key cases include:

- `499_999`: just below the threshold, no discount.
- `500_000`: right at the threshold, discounted.
- `500_001`: just above the threshold, discounted.
- Non-member customer: no discount even when meeting the threshold.
- Negative value: rejected if the contract stipulates subtotal cannot be negative.

JUnit 5 supports parameterized tests to express multiple datasets verifying a single rule. Example:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class DiscountCalculatorBoundaryTest {
    private final DiscountCalculator calculator = new DiscountCalculator();

    @ParameterizedTest(name = "subtotal {0} produces discount {1}")
    @CsvSource({
            "499999, 0",
            "500000, 50000",
            "500001, 50000"
    })
    void appliesDiscountAtAndAboveMinimumSubtotal(int subtotal, int expected) {
        assertEquals(expected, calculator.discountFor(subtotal, true));
    }
}
```

Parameterized tests fit when datasets are examples of the same rule and share the same verification logic. If each case has a different meaning or behavior, create separate test methods with specific names. Avoid an overly long data table where readers lose track of what each row represents.

For complex data, you can use test object creation methods or builders. However, attributes that determine behavior need to appear clearly in the test. For example, `anOrder().withStatus(PAID).withTotal(500_000).build()` can be easier to read than a multi-parameter constructor, but if a builder silently fills in important defaults, readers may overlook the condition actually being tested.

## Using Fixtures and Helpers Without Obscuring Intent

A **test fixture** is the data and objects prepared to support a test. Fixtures can be created inside each method, via helper methods, or via JUnit lifecycle hooks like `@BeforeEach`. Choose the simplest approach that keeps the scenario's context clear to readers.

For example, a helper method can reduce repetition when multiple tests need the same valid object:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class OrderTest {
    private Order aValidOrder() {
        return new Order("ORD-42", "buyer@example.test", 290_000);
    }

    @Test
    void exposesItsNumber() {
        var order = aValidOrder();

        assertEquals("ORD-42", order.number());
    }
}
```

Helpers should have names stating what data they create, such as `aValidOrder()` or `anOrderWithExpiredPayment()`. Avoid generic names like `setup()` or `createData()` when they do not describe the resulting state.

JUnit 5 provides `@BeforeEach` to run setup before each test. Use it for shared fixtures that are genuinely needed:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class DiscountCalculatorTest {
    private DiscountCalculator calculator;

    @BeforeEach
    void setUp() {
        calculator = new DiscountCalculator();
    }

    @Test
    void givesNoDiscountToNonMember() {
        assertEquals(0, calculator.discountFor(600_000, false));
    }
}
```

Do not put all data into `@BeforeEach` if each test needs a different context. When reading a test, readers should not have to open several helpers or superclasses to find the values determining the outcome. Per-method preparation is often better when it clarifies scenario conditions.

A practical rule is to abstract repetition only when the abstraction makes intent clearer. Repeating a one-line object construction is usually less harmful than a generic helper with many parameters and hidden branches.

## Testing Behavior Instead of Implementation Details

Durable tests focus on contracts observable by callers: return values, public state, or meaningful interactions with external systems. Avoid depending on private methods, variable names, internal function call counts, or execution order outside the contract.

For example, if the goal is to verify an order is saved, check the data through a fake repository or query the exposed state. There is no need to verify whether `PlaceOrderService` called a helper method named `buildOrder()`. If the team later renames or merges that method, external behavior remains intact and the test should not fail.

Mocks are useful when an interaction is part of the contract—for example, a payment gateway must receive a capture request with the right order ID and amount. Mocks become harmful when verifying every internal call merely to mirror the current structure. Consider options in order:

- Use real objects if they are lightweight, deterministic, and require no infrastructure.
- Use fakes or stubs if you need to provide replacement data or simulate a dependency.
- Use mocks to verify a meaningful boundary interaction.
- Use integration tests when verifying that an adapter works with a real database, network, or framework.

Test double names should express their role in the scenario, such as `InMemoryOrderRepository` or `RecordingPaymentGateway`. Names like `Mock1` or `FakeService` do not help readers understand which behavior is being replaced.

## Isolating Tests and Avoiding Shared State

Each test must be able to run independently and produce the same result when run alone, with its class, or in a different order. If a test depends on data created by an earlier test, the suite becomes flaky and hard to investigate.

To preserve independence:

- Create fresh state for each test via `@BeforeEach` or local fixtures.
- Do not rely on test execution order.
- Do not share mutable objects or static data that can be altered between tests.
- Replace time, random numbers, network, and filesystem with controllable dependencies in unit tests.
- Clean up created resources, especially when using databases, files, or test containers.
- Do not call real external services in unit tests; test integrations at the right layer with a test environment.

Avoid `Thread.sleep()` to wait for an action to finish. Fixed waits slow down tests and depend on the environment. For time-based logic, inject a `Clock` into the component so tests can supply a fixed instant. For asynchronous processing, use conditional waiting with explicit timeouts in integration tests rather than assuming completion durations.

## Choosing Clear Assertions

Assertions are the evidence that behavior meets expectations. A test can run to completion without catching bugs if assertions check the wrong value, are too loose, or verify something meaningless.

Some guidelines:

- Use specific assertions like `assertEquals`, `assertTrue`, `assertNull`, or `assertThrows` to express the condition under test.
- Place expected and actual in the exact JUnit API order, usually `assertEquals(expected, actual)`.
- When checking exceptions, verify the exact exception type and, when needed, important details in the message.
- Do not check only that an object is not `null` if the contract requires specific fields to hold values.
- Do not use an overly broad assertion that obscures meaningful differences, such as comparing raw JSON strings when property order does not matter.
- Add an assertion message when it helps explain a subtle value or a parameterized case.

Example of verifying an exception in JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

class QuantityTest {
    @Test
    void rejectsZeroQuantity() {
        var exception = assertThrows(IllegalArgumentException.class,
                () -> new CartLine(100, 0));

        assertEquals("quantity must be positive", exception.getMessage());
    }
}
```

Check exception messages only when the wording belongs to a contract that must remain stable; otherwise, verifying the exception type may suffice and keep tests less brittle.

## Organizing the Test Suite by Behavior and Scope

Typically, a test class name corresponds to the component or concept under test, such as `DiscountCalculatorTest` for `DiscountCalculator`. Group tests by behavior or business rule rather than mirroring every private method of the production class.

For a class with multiple behavior groups, JUnit 5 `@Nested` can group related scenarios:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Nested;
import org.junit.jupiter.api.Test;

class DiscountCalculatorTest {
    private final DiscountCalculator calculator = new DiscountCalculator();

    @Nested
    class EligibleMember {
        @Test
        void receivesDiscountAtThreshold() {
            assertEquals(50_000, calculator.discountFor(500_000, true));
        }
    }

    @Nested
    class NonMember {
        @Test
        void receivesNoDiscount() {
            assertEquals(0, calculator.discountFor(600_000, false));
        }
    }
}
```

`@Nested` is useful when a group has a clear shared context. Do not create many nested levels that lengthen test name paths or force readers to open multiple classes to understand one case. For a few simple tests, a flat class is easier to read.

Distinguish the goals of different test levels:

| Test Level | Main Question | Structural Characteristics |
| --- | --- | --- |
| Unit test | Does a small rule or component behave correctly? | Fast, independent, minimal external dependencies |
| Integration test | Do components or adapters collaborate properly across real boundaries? | Uses controlled test infrastructure with explicit setup and teardown |
| End-to-end test | Does a critical system flow work from start to finish? | Broad coverage, typically fewer tests, data and environment tightly managed |

Names, structures, and fixtures at each level should reflect that scope. Do not turn a unit test into an integration test just because booting the whole framework feels convenient. Conversely, do not mock everything in an integration test to the point where the integration boundary is no longer tested.

## Structural Patterns That Make Tests Hard to Maintain

### Overly Long, Multi-Goal Tests

A long test may be verifying an entire workflow or preparing too much data. Split by observable behavior, use clearly named helpers, and keep the main action easy to spot.

### Generic Helpers with Too Many Parameters

Helpers like `createObject(a, b, c, flag1, flag2, mode)` force readers to memorize the positional meaning of each argument. Use builders with clear field names or several scenario-specific factories. Do not build a custom test DSL if it is harder to understand than the production API.

### Assertions Unaligned with the Test Name

If the name says "rejects negative quantity" while the assertion only verifies that the object was created, the test does not accurately describe the contract. Keep the name, action, and assertion aligned on the same behavior.

### Dependence on Time or Environment

Tests using the current date, network services, or shared directories can behave differently on local machines and CI. Inject `Clock`, provide deterministic data, and use isolated test environments.

### Testing Internal Details

Tests invoking private methods via reflection or verifying the order of every internal call make refactoring expensive. Test through public APIs or contracts at the right boundaries.

### Overly Broad Shared Fixtures

A global fixture with many attributes mutated by every test leaves each test depending on hard-to-see state. Create small scenario-specific fixtures, keep them immutable when possible, and share only what is truly stable.

## Refactoring Tests in the TDD Cycle

Tests are code too and need refactoring. In the Red–Green–Refactor cycle, after tests turn green, improve both production code and test code when doing so clarifies structure. You can rename tests, consolidate repeated data, extract helpers, or adjust fixtures without changing the verified behavioral meaning.

A safe workflow:

1. Write a test for a small behavior and run it to observe the Red state.
2. Write minimal code to turn the test Green.
3. Run all related tests to establish a stable baseline.
4. Refactor production or test structure in small steps.
5. Rerun tests after every refactor; if a failure occurs, determine whether the contract changed unintentionally or the test depended on implementation details.

When refactoring tests, do not delete an assertion just because it gets in the way of a change. First identify which contract that assertion protects. If the contract still matters, rewrite the test at the right behavioral level. If the assertion only checked an internal detail no longer needed, you can remove it after confirming important behaviors remain protected elsewhere.

## Test Quality Review Process

When reviewing a change that adds or modifies tests, you can use these questions:

- Does the test name clearly state the behavior and key conditions?
- Does the prepared data clarify the scenario or hide decisive conditions?
- Can readers recognize Arrange, Act, and Assert?
- Do assertions verify the right outcome or contract interaction?
- Do the tests cover relevant boundary and error cases?
- Can the test run independently, deterministically, and without order dependence?
- Do test doubles replace the right boundaries and have names expressing their roles?
- Does changing internal structure while preserving behavior break the tests? If so, is that dependency genuinely part of the contract?
- Are execution time and environment setup appropriate for the test level?

There is no need to satisfy every criterion by adding excessive numbers of tests. The goal is a sufficient, understandable set of tests capable of detecting changes that break behavior. Coverage can tell you which code was not executed, but it cannot tell you whether assertions are strong or whether examples clearly express requirements.

## Practice Roadmap

Learners can build test-structuring skills through progressive exercises:

| Stage | Exercise | Target Outcome |
| --- | --- | --- |
| 1. Write simple tests | Write AAA tests for a fee-calculation or unit-conversion function | Clear test names; easy-to-follow inputs and expected values |
| 2. Express boundary cases | Add values just below, at, and just above thresholds; use `@ParameterizedTest` where appropriate | Each dataset represents a clearly explained rule |
| 3. Organize fixtures | Create helpers or builders for complex objects | Context-named helpers; important conditions remain visible |
| 4. Test dependencies | Use fake repositories or mocks at external boundaries | Tests focus on behavior and do not call real services |
| 5. Organize test suites | Group by behavior, using `@Nested` if it improves readability | Related tests can be found from class and method names |
| 6. Maintain and review | Refactor tests, run isolated and full suites, inspect flaky failures | Tests stay stable, readable, and protect contracts after changes |

A good test is a short, accurate, executable example of how to use a component. When readers can understand conditions, actions, and outcomes without tracing through multiple helper layers, the test suite supports both daily development and long-term maintenance. In TDD, that quality ensures every Red–Green–Refactor cycle yields reliable feedback and keeps the design adaptable.
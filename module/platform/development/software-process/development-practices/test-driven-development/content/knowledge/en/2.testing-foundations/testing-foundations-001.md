# Observable Behavior and the Unit of Behavior to Test

In **Test-Driven Development (TDD)**, a test describes what a user or caller can observe when the system receives an input or performs an operation. We write a test example first, observe it fail, implement the minimal code for the test to pass, and then improve the design while preserving all verified behaviors. This approach falls under TDD software development practices: using fast feedback from tests, JUnit, test doubles, and boundary cases to change code safely.

The first step is identifying the right **behavior to protect**. If a test targets implementation details instead of meaningful outcomes, it may fail after a refactoring even though the software still does the right thing. Conversely, a test that clearly describes the behavioral contract helps detect when a change breaks a rule the system must follow.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish observable behavior from internal implementation details.
- Translate a business requirement into examples with inputs and expected outcomes.
- Choose an appropriate unit of behavior to test, rather than assuming every method or every class is a unit.
- Identify normal cases, boundary cases, and error conditions needed in a test suite.
- Use JUnit and test doubles to verify the behavior of a component with external dependencies.

## 1. What Is Observable Behavior?

Observable behavior is a meaningful outcome that a consumer of a component can perceive across that component's boundary. A boundary may be a public method call, an API, an outgoing message, or a user action. Depending on the system's contract, evidence of behavior can be:

| Outcome type | What a test can observe | Example |
|---|---|---|
| Return value | A value or data structure returned to the caller | Shipping fee is 30,000 VND |
| State | Readable state after an operation | Order transitions from `PENDING` to `PAID` |
| Side effect or collaboration | Meaningful external effect per the contract | The system sends a payment request with the exact amount |
| Error outcome | Specified error type or error response | Rejecting a negative total with a valid exception |

Not every internal call is observable behavior. Variable names, `private` methods, the call order of helper functions, loop structures, or using a `HashMap` instead of a `TreeMap` are usually implementation details. If changing those details still gives consumers the same result under the contract, behavioral tests should not have to change.

An internal interaction is only worth verifying when it produces a meaningful external effect. For example, sending a charge request to a payment gateway is part of the checkout contract; calling a helper method named `calculateSubtotal()` usually is not. This distinction helps avoid tests that merely verify an internal method was called.

## 2. Turning Requirements into Test Examples

Business requirements are often stated in natural language: "Orders reaching the threshold receive free shipping." To make this testable, clarify the conditions and outcomes:

1. Identify the input data that affects the rule.
2. Identify the outcome the caller is entitled to expect.
3. Clarify boundary operators, such as "greater than" versus "greater than or equal to."
4. Identify invalid data and how the system should respond.
5. Choose examples sufficient to distinguish a correct implementation from likely incorrect ones.

Consider the following shipping fee rule:

- Order subtotal below 500,000 VND: shipping fee is 30,000 VND.
- Order subtotal of 500,000 VND or more: shipping fee is 0 VND.
- Negative order subtotal: the operation is rejected with `IllegalArgumentException`.

The key examples can be organized into a table:

| Order subtotal | Expected result | Reason to test |
|---:|---:|---|
| 499,999 VND | 30,000 VND | Verifies the case just below the threshold |
| 500,000 VND | 0 VND | Verifies the exact threshold |
| 500,001 VND | 0 VND | Verifies the case just above the threshold |
| -1 VND | Input error raised | Verifies the rule rejecting invalid data |

The three values around the threshold help catch common mistakes such as using `>` instead of `>=`. Testing only an order with a very large total can miss a bug at exactly 500,000 VND. This is why boundary cases usually provide far more value than generating many random examples.

## 3. The Unit of Behavior to Test

A unit of behavior is a meaningful rule, outcome, or state transition that we want to verify independently through examples. This unit **does not necessarily correspond one-to-one with a method or a class**:

- One method may implement several distinct rules, such as applying a discount code, calculating tax, and calculating shipping fees. Each rule may need its own examples.
- One rule may span multiple classes. For example, "when payment succeeds, the order is marked as paid" may involve the checkout service, payment gateway, and order repository.
- One class may contain several independent behaviors, or it may simply coordinate other components to complete a larger behavior.

Choose the unit so that one test answers one specific question: "Given this condition, what must the system do?" If the test fails, the test name and assertions should help the reader understand which rule was violated.

### Choosing Test Scope by Boundary

| Scope | Appropriate unit of behavior | Typical verification approach |
|---|---|---|
| Pure function or object | A calculation or rule requiring no external services | Call directly and assert on the return value |
| Stateful object | An operation that conditionally changes state | Set up initial state, perform the operation, read the resulting state |
| Coordinating service | A business outcome passing through one or more dependencies | Use fakes or stubs for dependencies and assert on meaningful outcomes/effects |
| Integration | Contract between components or with an external system | Test across the real boundary, such as an API, database, or adapter |

For the shipping fee rule above, `ShippingFeeCalculator` can be tested directly because the calculation needs no network, database, or system clock. When testing the checkout flow, we might need a fake payment gateway and an in-memory order repository to verify the coordinated outcome.

Place tests at the smallest scope that still verifies the behavior of interest. Unit tests usually run fast and point to defects close to where they originate. Integration tests verify contracts that test doubles cannot prove, such as whether a query is compatible with the real database. A balanced test suite typically has many fast tests for rules and a targeted set of integration tests for important boundaries.

## 4. Using TDD to Specify a Unit of Behavior

The example below uses Java and JUnit 5. We start with the behavior "charge the standard fee when the order subtotal is below the free-shipping threshold."

### Red — write a failing example first

Create a test describing the expected outcome:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class ShippingFeeCalculatorTest {
    @Test
    void chargesStandardFeeBelowFreeShippingThreshold() {
        ShippingFeeCalculator calculator = new ShippingFeeCalculator();

        BigDecimal actual = calculator.calculate(new BigDecimal("499999"));

        assertEquals(0, actual.compareTo(new BigDecimal("30000")));
    }
}
```

If the class does not exist yet, first create the skeleton class and method so the test code compiles. It can temporarily return `BigDecimal.ZERO`:

```java
import java.math.BigDecimal;

public class ShippingFeeCalculator {
    public BigDecimal calculate(BigDecimal subtotal) {
        return BigDecimal.ZERO;
    }
}
```

Run the test with JUnit. The test must fail because the actual result is 0 VND while the example expects 30,000 VND. A red test is meaningful when it executes and fails because the behavior has not been implemented yet; compilation errors from typos in a class name or missing imports are not a substitute for that feedback.

### Green — write the minimal code

Implement the rule so the example passes:

```java
import java.math.BigDecimal;

public class ShippingFeeCalculator {
    private static final BigDecimal FREE_SHIPPING_THRESHOLD =
            new BigDecimal("500000");
    private static final BigDecimal STANDARD_FEE =
            new BigDecimal("30000");

    public BigDecimal calculate(BigDecimal subtotal) {
        if (subtotal.signum() < 0) {
            throw new IllegalArgumentException("Subtotal must not be negative");
        }

        if (subtotal.compareTo(FREE_SHIPPING_THRESHOLD) >= 0) {
            return BigDecimal.ZERO;
        }

        return STANDARD_FEE;
    }
}
```

Here `compareTo` is used to compare `BigDecimal` values because `equals` also considers scale. For example, `new BigDecimal("0.0").equals(new BigDecimal("0"))` is `false`, even though both represent the same numeric amount. Checking results with `compareTo` keeps the test focused on the monetary amount.

Next, add examples at the threshold, above the threshold, and with a negative subtotal:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class ShippingFeeCalculatorBoundaryTest {
    private final ShippingFeeCalculator calculator = new ShippingFeeCalculator();

    @Test
    void waivesFeeAtFreeShippingThreshold() {
        BigDecimal actual = calculator.calculate(new BigDecimal("500000"));

        assertEquals(0, actual.compareTo(BigDecimal.ZERO));
    }

    @Test
    void waivesFeeAboveFreeShippingThreshold() {
        BigDecimal actual = calculator.calculate(new BigDecimal("500001"));

        assertEquals(0, actual.compareTo(BigDecimal.ZERO));
    }

    @Test
    void rejectsNegativeSubtotal() {
        assertThrows(
                IllegalArgumentException.class,
                () -> calculator.calculate(new BigDecimal("-1")));
    }
}
```

These tests verify three parts of the contract: the threshold is applied inclusively, values above the threshold are free, and negative input is rejected. If `>=` is changed to `>`, the test at exactly 500,000 VND will fail. If the negative check is removed, the error test will fail.

### Refactor — improve the design while behavior is protected

When all tests are green, you can improve the code without changing contracted outcomes. For example:

- Name constants to explain the meaning of thresholds and fee rates.
- Extract input validation if this rule is reused in multiple places.
- Make thresholds and fee rates configurable if they vary by region or policy.
- Remove unnecessary branches or intermediate variables.

After each change, rerun the relevant tests and the appropriate project test suite. If a refactoring causes a behavioral test to fail, check whether the behavior accidentally changed or whether the test itself depended on implementation details. Only modify a test when the behavioral contract genuinely changes or the original example misstated the requirement.

## 5. Testing State and Dependency Effects

Not every behavior is expressed through a return value. For stateful objects, verify the observable state after the operation. For instance, when an order is paid successfully, the state read from the order repository must be `PAID`; when payment is declined, the order must remain in its unpaid state per business rules.

When behavior depends on external services, clearly define the collaboration boundary. A test double replaces a dependency in a test to create controlled conditions. Common types include:

| Test double | Role | When to use |
|---|---|---|
| Stub | Returns predefined data | When simulating a payment gateway approving or declining a transaction |
| Fake | Provides a simple working implementation | When needing an in-memory order repository to read back state after an operation |
| Mock | Records and verifies expected interactions | When sending an external request is an essential part of the contract |

For example, a checkout test can configure a `PaymentGateway` stub to return a success result, then use a fake `OrderRepository` to assert that the order transitions to `PAID`. When the gateway declines, the test asserts that the order is not marked as paid. If it is necessary to verify that the charge request was sent with the right order ID and amount, a mock can verify that exact interaction.

Only verify interactions when they are externally meaningful. Checking that a helper function was called once usually couples tests to code organization. Checking that the payment gateway received the correct amount is useful because sending the wrong amount has business consequences. Overusing mocks also forces tests to change whenever class structure changes, even when behavior stays the same.

Dependencies such as current time, random numbers, network, and the filesystem can also make tests hard to repeat. When they affect behavior, pass them across a replaceable boundary. For example, inject a `Clock` into a service to test expiration deadlines against a fixed point in time rather than relying on the test runner's real clock.

## 6. Choosing Normal, Boundary, and Error Cases

For each unit of behavior, think in terms of the following groups:

- **Normal cases:** valid, common inputs passing through the primary rule.
- **Boundary cases:** values just below, at, and just above thresholds; empty lists or single-element lists; maximum or minimum limits.
- **Invalid cases:** missing required data, out-of-domain values, or states where the operation cannot be performed.
- **Dependency failure cases:** timeouts, rejections, lost connections, or invalid responses, if the component is responsible for handling those scenarios.

There is no need to write tests for every input combination. Partition inputs that share the same processing rule, then pick representative examples and focus on areas with high risk of error. For a numeric threshold, three points around the threshold usually provide clear value. For a multi-state workflow, test valid state transitions and transitions that must be rejected.

## 7. Writing Clear and Maintainable Tests

A good test helps readers understand the context, the action, and the expected outcome. The Arrange–Act–Assert structure is a simple way to make these three parts explicit:

1. **Arrange:** set up the objects, data, and test doubles needed.
2. **Act:** perform a single operation representing the behavior under test.
3. **Assert:** verify the observable outcome.

Test names should describe the condition and outcome, such as `waivesFeeAtFreeShippingThreshold`. Avoid generic names like `testCalculate` or `testCase2`, because they do not indicate which rule was violated when a test fails.

Signs that a test needs review include:

- The test directly reads or modifies `private` fields solely to assert internal state.
- The test verifies too many helper calls or call orders outside the contract.
- One test checks multiple unrelated rules, making failure messages hard to pinpoint.
- The test depends on the network, real time, or shared data, causing intermittent pass/fail results.
- The test only checks that code ran without asserting a meaningful outcome.

Do not force every test to have only a single assertion statement. One behavior may need several related assertions to describe the outcome completely, but each test should have one clear purpose and an easy-to-understand failure reason.

## 8. Practical Workflow Before Writing Code

Before starting a Red–Green–Refactor cycle for a requirement, ask yourself:

- Who or what component observes the result of this behavior?
- What are the inputs and preconditions?
- Is the right outcome expressed via a return value, state, side effect, or error?
- Which rules need separate examples? What is the smallest meaningful unit of behavior?
- Which boundary values could expose comparison or limit-handling bugs?
- Are there external dependencies that need a stub, fake, mock, or an integration test?
- If internal structure changes while preserving the contract, will the test stay green?

Once the answers are clear enough, write a concrete example and run it. Read the failure reason carefully, implement the minimal code, and rerun. Once green, refactor in small steps and keep using the test suite for feedback. A suite of tests focused on observable behavior becomes living documentation of the system's contract while helping the team catch regressions early when developing with TDD.

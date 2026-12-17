# Relationship Between TDD, Automated Testing, and Regression Prevention

Test-Driven Development (TDD), automated testing, and regression testing are three closely related concepts, yet they answer different questions during software development:

- **Automated testing** answers the question: how can we check a program's behavior repeatably, quickly, and consistently?
- **TDD** answers the question: when do we write tests and how do we use test results to guide code design and implementation?
- **Regression testing** answers the question: after changing software, how do we detect behaviors that used to work correctly but are now broken?

Automated testing provides the means to execute checks and assert outcomes. TDD organizes the use of that means into the Red–Green–Refactor development cycle. When maintained and run regularly, the written tests become part of the regression safety net. TDD therefore supports regression prevention, though it does not automatically guarantee bug-free software: the safety net only catches behaviors that tests describe and assert adequately.

## 1. Distinguishing the Three Concepts

### Automated Testing Is the Means of Execution

An automated test is executable code that sets up conditions, invokes the software, and compares actual results against expected results. Instead of having a tester repeat every step manually, tools run those steps and report results consistently.

For example, a test can verify that a discount calculation function receiving input `1000` and rate `10` returns `900`. When rules change or code is edited, the same test can re-run in seconds.

Automated tests can be written before, during, or after code implementation. Merely having automated tests does not mean a team is practicing TDD.

### TDD Is a Test-Driven Development Method

In TDD, a developer writes a test expressing the desired behavior before writing the production code that satisfies that behavior. The basic cycle consists of three steps:

1. **Red:** write a new test and run it. The test must fail because the behavior has not been implemented yet or is not yet correct.
2. **Green:** write the minimum production code to make the test pass.
3. **Refactor:** improve the structure and expressiveness of the code while keeping all tests green.

This cycle happens in small changes. Each new test clarifies one more rule; each test run provides feedback on whether the implementation satisfies that rule.

### Regression Testing Is the Goal of Protecting Existing Behavior

A regression bug occurs when a change breaks functionality that previously worked properly. For example, a team optimizes order price calculation and inadvertently causes orders with a 0 discount rate to be calculated incorrectly.

Regression tests are tests re-run after changes to detect this kind of defect. They can be unit, integration, UI, or other automated test scripts. A test written through TDD usually continues to have regression value after the feature is completed.

| Concept | Primary Role | When Used |
|---|---|---|
| Automated testing | Execute and verify behavior programmatically | During development, code checks, and continuous integration pipelines |
| TDD | Use tests to guide each step of development | Before and while implementing a behavior |
| Regression testing | Detect old behavior broken after changes | After bug fixes, refactoring, upgrades, or adding features |

## 2. How Does TDD Create a Regression Safety Net?

The connection forms through accumulating meaningful tests:

1. A requirement is translated into a concrete example of inputs and expected outputs.
2. The developer writes a test for that example before implementation.
3. After the code moves to the Green state, the test is retained in the project's test suite.
4. When related code changes, the test suite re-runs and warns if the result differs from the confirmed behavior.

In this way, tests not only help finish the current feature, they also record part of the team's understanding of the system. Future developers can change the implementation and still get feedback if they accidentally break verified behavior.

For instance, if a discount rule specifies that a 0% rate does not alter the price, the test for this case documents the rule. Months later, when a developer replaces the pricing algorithm, the test continues verifying that inputs with a 0% rate are still handled properly.

This works best when tests focus on **observable behavior**. If a test only verifies that an internal method was called or mirrors the current structure of the code, it can fail after a refactoring even when functionality remains correct. Conversely, a test with clear assertions on business outcomes generally protects behavior across multiple implementations.

## 3. TDD Example with JUnit 5

Suppose the system needs a `DiscountCalculator` to compute the remaining points after applying a discount rate. The rules in the example are:

- Input points must be non-negative.
- The discount rate must be between 0 and 100.
- The result equals the initial points minus the discounted portion.

The example uses integers to focus on the TDD cycle; real monetary systems need to specify storage units and rounding rules clearly.

### Red: Write the Test First

Create a JUnit 5 test for the basic behavior:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class DiscountCalculatorTest {
    private final DiscountCalculator calculator = new DiscountCalculator();

    @Test
    void appliesPercentageDiscount() {
        assertEquals(900, calculator.apply(1000, 10));
    }
}
```

If the `DiscountCalculator` class does not exist yet, the project will not compile. You can create a skeleton class with a temporary return value to observe the test failing at the behavioral level:

```java
class DiscountCalculator {
    int apply(int amount, int percent) {
        return amount;
    }
}
```

When running the test, the actual result is `1000` while the expected result is `900`. This is the Red state: the test has indicated the gap between current behavior and the requirement.

### Green: Write Minimal Code to Make the Test Pass

Update the implementation to calculate the discount and reject out-of-rule data:

```java
class DiscountCalculator {
    int apply(int amount, int percent) {
        if (amount < 0 || percent < 0 || percent > 100) {
            throw new IllegalArgumentException("Invalid discount input");
        }

        return amount - amount * percent / 100;
    }
}
```

Re-run the test. When the result is `900`, the test turns Green. In this step, the goal is to meet the tested requirement with a simple, easy-to-understand solution.

### Adding Boundary Tests

A single basic test does not confirm all rules. Add boundary and invalid cases:

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class DiscountCalculatorBoundaryTest {
    private final DiscountCalculator calculator = new DiscountCalculator();

    @ParameterizedTest
    @CsvSource({
        "0, 10, 0",
        "1000, 0, 1000",
        "1000, 100, 0"
    })
    void handlesBoundaryValues(int amount, int percent, int expected) {
        assertEquals(expected, calculator.apply(amount, percent));
    }

    @Test
    void rejectsNegativeAmount() {
        assertThrows(IllegalArgumentException.class,
            () -> calculator.apply(-1, 10));
    }

    @Test
    void rejectsPercentageAboveOneHundred() {
        assertThrows(IllegalArgumentException.class,
            () -> calculator.apply(1000, 101));
    }
}
```

`@ParameterizedTest` and `@CsvSource` help run the same check across multiple datasets. `assertThrows` verifies that the program responds properly to invalid inputs. As new tests are added, they also become regression checks for the boundary rules.

### Refactor: Improve Structure While Tests Stay Green

Once enough tests are in place, the developer can rename variables for clarity, extract validation into a dedicated method, or remove duplicated code. After each change, re-run all related tests. If the result remains green, the team has evidence that the structure changed while the tested behaviors remained intact.

There is no need to create a new class or method just to check off the Refactor step. Only refactor when there is a clear benefit such as reducing duplication, clarifying responsibilities, or simplifying the flow. Do not change business behavior during this step.

## 4. Boundary Testing Reduces Regression Gaps

Bugs often appear on infrequent inputs or on the boundary between two rules. Therefore, beyond the common success case, identify groups of data that can alter behavior:

- **Minimum and maximum values:** 0, 1, allowed limits, just below and just above limits.
- **Empty or missing data:** empty strings, empty lists, `null` values if the API permits receiving them.
- **Invalid data:** negative numbers, malformed formats, out-of-range percentages, or disallowed states.
- **Domain-specific special cases:** rounding, duplicates, element ordering, time zones, month transitions, or leap years.
- **Dependency and state failures:** external service rejection, timeouts, lost connections, or repeated operations.

Do not add data arbitrarily. Each case should represent an explainable rule or risk. For a function accepting a percentage, for instance, values 0 and 100 test the two valid endpoints; -1 and 101 test right outside the valid domain.

## 5. Handling Dependencies with Test Doubles

A component often calls a database, payment service, system clock, or external API. If unit tests always connect to real systems, the test suite can become slow, hard to repeat, and prone to failing due to network or environment data.

A **test double** is an object replacing a real dependency in a test environment. Common forms include:

- **Stub:** returns predefined data to test how a component reacts to a specific outcome.
- **Fake:** has a simple yet working implementation, such as an in-memory data store instead of a real database.
- **Mock:** allows verifying whether an interaction occurred, such as ensuring the payment gateway is called only when an order is valid.

For example, a checkout service might depend on an interface:

```java
interface PaymentGateway {
    boolean charge(String orderId, int amount);
}

class CheckoutService {
    private final PaymentGateway paymentGateway;

    CheckoutService(PaymentGateway paymentGateway) {
        this.paymentGateway = paymentGateway;
    }

    boolean checkout(String orderId, int amount) {
        if (amount <= 0) {
            return false;
        }
        return paymentGateway.charge(orderId, amount);
    }
}
```

In a test, you can pass a simple stub to simulate successful payment:

```java
import static org.junit.jupiter.api.Assertions.assertTrue;

PaymentGateway approvedGateway = (orderId, amount) -> true;
CheckoutService service = new CheckoutService(approvedGateway);

assertTrue(service.checkout("ORDER-1", 500));
```

Injecting dependencies from the outside allows tests to substitute real services with test doubles. Unit tests can thus focus on `CheckoutService`'s decision without sending real payment requests. A separate integration test is still needed to verify that the adapter or connection configuration to the payment gateway works properly.

Test doubles must be used intentionally. If you mock every internal call, tests can become tightly coupled to how the code is written and break easily during refactoring. Prefer asserting outcomes or effects meaningful to users; only verify interactions when the interaction itself is an essential part of the contract, such as not charging when an order is invalid.

## 6. Combining Test Levels to Protect the System

A reliable regression test suite usually consists of multiple levels, because each level catches a different class of problems:

- **Unit tests:** run quickly, focusing on a single function or component. TDD usually starts at this level because feedback is fast and helps clarify small rules.
- **Integration tests:** verify that multiple components collaborate properly, such as a service with a database or an adapter with an API. They catch configuration, data mapping, and integration contract defects that unit stubs cannot verify.
- **End-to-end tests:** verify a complete business flow across the application layers. They are valuable for critical journeys but are usually slower and costlier to maintain.

Not every behavior needs to be tested at every level. Choose the lowest level that can reliably verify the rule of interest, then supplement with integration or end-to-end tests for risks at boundaries between components.

In continuous integration (CI) workflows, the system can automatically run the test suite when creating a pull request or pushing commits. A common flow runs unit tests first, followed by integration tests, and then the appropriate group of end-to-end tests. When a test fails, the team reviews the result, identifies the offending change, and fixes it before merging code.

## 7. Using TDD to Handle Discovered Regression Bugs

When users or monitoring systems report a bug, a TDD-like cycle can be applied:

1. Reproduce the bug with a small example having clear inputs and an expected result.
2. Write an automated test expressing that bug.
3. Run the test and confirm it fails on the buggy version.
4. Fix the code so the test passes.
5. Re-run related test suites to look for unintended side effects.
6. Keep the new test in the codebase so similar bugs are caught if they reappear.

Confirming that the test fails before fixing is critical: it shows the test actually reproduces the issue rather than passing without checking the true cause. After the fix, that test becomes a long-term regression test.

## 8. Limitations to Manage

TDD and automated testing improve defect detection capability, but effectiveness depends on test quality and how the team operates them:

- **Missing tests for critical behavior:** a green test suite does not prove all requirements are right. Review business rules, boundary cases, and error flows.
- **Overly weak assertions:** a test that only checks a non-null result can miss wrong values. Verify precisely what the user or dependent component needs to receive.
- **Environment-dependent tests:** shared data, real clocks, network calls, and execution order can cause intermittent failures. Isolate data and control dependencies so results are stable.
- **Over-mocking:** tests may check internal structure rather than behavior. Keep mocks at dependency boundaries and prefer testing through public interfaces.
- **Overly slow test suites:** if feedback takes too long, developers tend to run them less often. Keep unit tests fast and selectively choose integration and end-to-end tests to run at each stage.
- **Treating coverage as quality:** the percentage of executed lines does not tell whether assertions are right or strong enough. Use coverage as a signal to find untested areas, not as sole proof of quality.

## 9. Recommended Practice Workflow

For each change, the team can apply the following sequence:

1. Clarify desired behavior using success, boundary, and error examples.
2. Choose the appropriate test level; start with unit tests when the rule can be isolated.
3. Write a JUnit test describing the behavior and run it to observe the Red state.
4. Write minimal code to reach Green, then refactor when there is a clear reason.
5. Use test doubles to isolate external dependencies in unit tests; add integration tests for real boundaries.
6. Re-run related tests and the regression suite in CI.
7. When a bug is found, retain a bug-reproducing test before fixing to protect behavior afterward.

When a team maintains this workflow, automated testing provides frequent feedback, TDD produces tests right during development, and the regression suite accumulates evidence that confirmed behaviors continue working after changes. That combination helps developers refactor and extend software with greater confidence, while shortening the time needed to locate root causes when a change introduces a defect.

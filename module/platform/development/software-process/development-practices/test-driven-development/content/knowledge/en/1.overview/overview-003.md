# The Red–Green–Refactor Cycle and the Role of the Test List

In the **Overview** chapter of the **SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT** module, Test-Driven Development (TDD) is practiced through the Red–Green–Refactor cycle: describe behavior with a failing test, write just enough code to make the test pass, and then improve the design. The learning scope also includes JUnit, test doubles, boundary case testing, and handling dependencies to receive fast feedback, enabling safe code changes. This lesson explains that iterative rhythm and how to use a test list to guide the work.

## TDD Starts from Observable Behavior

In TDD, a test describes what the user or calling component expects from the system. A test should express meaningful inputs, actions, and outcomes; it should not depend on implementation details such as local variable names or how a method is split into private helper functions.

Writing tests first forces the development team to clarify requirements using concrete examples. If you cannot yet state the expected result for an input, the requirement may still be ambiguous. When tests run fast and stably, every small change provides clear feedback.

TDD is typically described in three consecutive steps:

1. **Red:** write a test for the next behavior and run it. The test must fail because the behavior has not been implemented yet or the result is not yet right.
2. **Green:** modify the code in the simplest way so that the new test and all existing tests pass.
3. **Refactor:** while the tests are green, improve code structure without changing observable behavior; then re-run the tests.

After the refactoring step, the cycle returns to Red with the next example. Each iteration should be small enough that the developer clearly understands which test is driving the change and why the new code makes it pass.

## Executing a Red–Green–Refactor Iteration

Suppose a store has the following shipping fee calculation rules:

- Orders with a subtotal below 500,000 VND incur a standard shipping fee of 30,000 VND.
- Orders of 500,000 VND or more receive free standard shipping.
- Express delivery adds 20,000 VND, even when the order qualifies for free standard shipping.
- Negative order subtotals are invalid data and must be rejected.

We can use JUnit 5 to develop each behavior incrementally.

### 1. Red: Describe the First Example

Start with the case where the order is below the free shipping threshold:

~~~java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ShippingFeeCalculatorTest {
    @Test
    void chargesStandardFeeBelowThreshold() {
        ShippingFeeCalculator calculator = new ShippingFeeCalculator();

        assertEquals(30_000, calculator.calculate(499_999, false));
    }
}
~~~

So that the code can compile in the example, assume the initial class has a method returning **0**:

~~~java
final class ShippingFeeCalculator {
    int calculate(int subtotal, boolean express) {
        return 0;
    }
}
~~~

Running the test produces a failure because the actual value is **0**, while the expected value is **30,000**. This is a useful Red state: the test ran, and it failed specifically on the behavior that needs to be added.

If the test fails due to missing imports, syntax errors, or an unconfigured JUnit environment, that is not yet proof that the business requirement has been tested. Before proceeding, fix the test execution error and verify the cause of the failure.

### 2. Green: Write Just Enough Code

Replace the method body with the simplest way to satisfy the current example:

~~~java
final class ShippingFeeCalculator {
    int calculate(int subtotal, boolean express) {
        return 30_000;
    }
}
~~~

Re-run the test. The result turns Green because the behavior under test is now correct. At this point, the code does not yet handle the free threshold or express delivery. That is acceptable: we are only solving one chosen example.

### 3. Red Then Green for the Boundary Case

Add a test for the exact threshold of 500,000 VND:

~~~java
@Test
void waivesStandardFeeAtThreshold() {
    ShippingFeeCalculator calculator = new ShippingFeeCalculator();

    assertEquals(0, calculator.calculate(500_000, false));
}
~~~

With the implementation returning a fixed **30_000**, the new test fails. Update the code to reflect the threshold rule:

~~~java
final class ShippingFeeCalculator {
    int calculate(int subtotal, boolean express) {
        return subtotal >= 500_000 ? 0 : 30_000;
    }
}
~~~

Run all tests. Both the below-threshold case and the at-threshold case must pass together. The equals sign in the condition is critical: **>=** expresses that an order of exactly 500,000 VND already qualifies for free shipping.

### 4. Red Then Green for Express Delivery

Next, describe the express delivery surcharge:

~~~java
@Test
void addsExpressSurchargeToStandardFee() {
    ShippingFeeCalculator calculator = new ShippingFeeCalculator();

    assertEquals(50_000, calculator.calculate(100_000, true));
}
~~~

This test fails when the code only computes the standard fee. Add the surcharge:

~~~java
final class ShippingFeeCalculator {
    int calculate(int subtotal, boolean express) {
        int baseFee = subtotal >= 500_000 ? 0 : 30_000;
        return baseFee + (express ? 20_000 : 0);
    }
}
~~~

An additional example confirms that express delivery still charges the surcharge when standard shipping is free:

~~~java
@Test
void keepsExpressSurchargeWhenStandardShippingIsFree() {
    ShippingFeeCalculator calculator = new ShippingFeeCalculator();

    assertEquals(20_000, calculator.calculate(500_000, true));
}
~~~

This example helps prevent a common misinterpretation: free standard shipping does not mean all surcharges are waived.

### 5. Red Then Green for Invalid Data

The final rule requires rejecting negative order subtotals:

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;

@Test
void rejectsNegativeSubtotal() {
    ShippingFeeCalculator calculator = new ShippingFeeCalculator();

    assertThrows(
        IllegalArgumentException.class,
        () -> calculator.calculate(-1, false)
    );
}
~~~

The test will fail if the method still returns a fee. Add input validation before computing:

~~~java
final class ShippingFeeCalculator {
    int calculate(int subtotal, boolean express) {
        if (subtotal < 0) {
            throw new IllegalArgumentException("subtotal must be non-negative");
        }

        int baseFee = subtotal >= 500_000 ? 0 : 30_000;
        return baseFee + (express ? 20_000 : 0);
    }
}
~~~

## How Does the Test List Guide the Cycle?

A test list is where you record the behaviors and scenarios that need to be tested. It turns broad requirements into small examples that can be worked through one by one. This list is updated as requirements are explored; it is not an immutable plan written once at the beginning of a project.

For the shipping fee example, an initial list might look like this:

| Behavior to Test | Representative Input | Expected Outcome |
|---|---:|---:|
| Zero subtotal order | 0, standard shipping | 30,000 VND |
| Order below threshold | 499,999, standard shipping | 30,000 VND |
| Order at threshold | 500,000, standard shipping | 0 VND |
| Express below threshold | 100,000, express shipping | 50,000 VND |
| Express at threshold | 500,000, express shipping | 20,000 VND |
| Negative order value | -1, standard shipping | Throws IllegalArgumentException |

This list supports TDD in several ways:

- **Remembering behavioral scope:** known rules are captured so they are not overlooked while focusing on one small change.
- **Choosing the next step:** the developer picks a valuable example, typically starting with the basic flow and expanding to boundaries, invalid data, and other business branches.
- **Tracking progress:** items can be marked as in progress, tested, and verified. An item should only be considered complete when the test actually runs and verifies the right result.
- **Reflecting newly learned details:** if discussions with users reveal a new rule, add the corresponding example to the list instead of relying on memory.
- **Supporting scope decisions:** the list shows which behaviors have tests and which questions remain unclear. It helps the team discuss risks without equating test count with quality.

A test list does not need to list every possible combination of inputs. Choose examples capable of distinguishing correct implementations from incorrect ones. In the example above, the two values 499,999 and 500,000 check both sides of the boundary; the express-at-threshold case checks the combination of two rules. When multiple values follow the same rule, JUnit supports **@ParameterizedTest** to reduce duplication:

~~~java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import static org.junit.jupiter.api.Assertions.assertEquals;

class StandardShippingFeeTest {
    @ParameterizedTest
    @CsvSource({
        "0, 30000",
        "499999, 30000",
        "500000, 0"
    })
    void calculatesStandardFeeAtBoundaries(int subtotal, int expectedFee) {
        ShippingFeeCalculator calculator = new ShippingFeeCalculator();

        assertEquals(expectedFee, calculator.calculate(subtotal, false));
    }
}
~~~

Parameterized tests are appropriate when multiple examples verify the same rule. If each example has a distinct business meaning or needs its own explanatory message, separate test methods may be easier to read.

## Refactoring While the Test Suite Is Green

Once the examples pass, review the code structure. In this example, numbers and conditions can be named so readers understand their business meaning:

~~~java
final class ShippingFeeCalculator {
    private static final int FREE_SHIPPING_THRESHOLD = 500_000;
    private static final int STANDARD_FEE = 30_000;
    private static final int EXPRESS_SURCHARGE = 20_000;

    int calculate(int subtotal, boolean express) {
        if (subtotal < 0) {
            throw new IllegalArgumentException("subtotal must be non-negative");
        }

        int baseFee = subtotal >= FREE_SHIPPING_THRESHOLD ? 0 : STANDARD_FEE;
        return baseFee + (express ? EXPRESS_SURCHARGE : 0);
    }
}
~~~

Naming constants clarifies the meaning of the numbers and makes policy changes easier. Behavior must remain unchanged: re-run the entire test suite after refactoring to confirm this.

Some changes commonly suited for this step include:

- Naming variables, methods, and constants after business concepts.
- Extracting a section of logic with a clear responsibility into its own method.
- Removing duplicated code or unnecessary conditional branches.
- Simplifying structure so adding the next rule carries less risk.

If a test is Red, bring the behavior back to a passing state first. Refactoring when the test suite is not green makes it hard to tell whether an error comes from new behavior or from a structural change.

## When Code Must Work with External Dependencies

A class may depend on a database, an HTTP service, the system clock, or a payment system. These dependencies make tests slow or unstable if every run has to access the real system.

You can pass dependencies through a constructor or an interface so tests actively supply test doubles. For instance, a service that needs to look up fees by region can accept a **RateProvider** interface; in unit tests, a stub returns fixed fee rates so results are predictable. A fake can provide a lightweight in-memory implementation. A mock can verify an important interaction when that interaction itself is part of the contract.

Choose test doubles by purpose:

- **Stub:** returns predefined data to check the result of the code under test.
- **Fake:** a simple implementation that actually works, such as an in-memory data store.
- **Mock:** records or verifies calls when a specific interaction needs to be guaranteed.

Do not mock every object out of habit. If a test only verifies a sequence of internal calls without checking meaningful behavior, it breaks easily when code structure changes. Keep unit tests fast and deterministic; use appropriate integration tests to verify connections with databases, HTTP, or real systems.

## Habits That Keep the Feedback Loop Reliable

- Write a small test for a single behavior before modifying code.
- Run the test and read the failure reason; ensure it fails because the result is not yet right.
- Add only the amount of code needed to make the test green.
- Run the entire relevant test suite after each change.
- Refactor only when the test suite is green, then re-run to confirm behavior.
- Prefer independent, readable tests with clear data that do not depend on execution order.
- Add boundary cases when the test list or requirements exploration reveals new risks.

Signs that TDD is being practiced superficially include writing tests without running them before editing code, tests being green from the very beginning without proving missing behavior, or adding too much code before receiving feedback. Also review tests when dependence on time, network, or shared state causes results to intermittently pass and fail.

TDD does not guarantee that every defect will be caught, nor does it mean having to test every input combination. Its value comes from short, repeatable feedback: each example clarifies a rule, each change is verified right away, and every refactoring has a test suite protecting confirmed behavior. The test list keeps upcoming examples in view, helping the team move forward step by step with intent.

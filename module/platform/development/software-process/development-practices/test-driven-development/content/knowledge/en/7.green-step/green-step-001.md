# Writing the Minimal Implementation That Satisfies the New Case and Previous Cases

In Test-Driven Development (TDD), the Green step begins after a new test has run Red because the required behavior is not yet satisfied. The goal of this step is to write the smallest amount of production code that is behaviorally correct so that the new test turns green while all existing tests continue to pass. Afterward, the Refactor step focuses on improving structure while preserving the verified results.

"Smallest" here refers to the scope of the solution needed for the current contract. It does not mean writing sloppy code, hardcoding data for a single test, or ignoring cases stated in the requirements. A good Green implementation solves the general rule expressed through the examples, rather than only making a single input return the right result. Together, the new and existing tests form the boundaries for the implementation.

## Learning Objectives

After this lesson, you will be able to:

- Explain the goal of the Green step in the Red–Green–Refactor cycle.
- Distinguish a minimal implementation from writing code just to please a single test.
- Extend code incrementally when adding test cases while keeping previous cases passing.
- Use JUnit to verify both new tests and regression tests.
- Recognize when code needs to be changed, when the behavior is already supported, and when the test itself needs to be reviewed.
- Avoid introducing unrequested abstractions or features during the Green step.

## 1. The Goal of the Green Step

A TDD cycle typically has three parts:

1. **Red:** write an example describing the required behavior and run it to confirm the test fails because the behavior is not yet implemented.
2. **Green:** write the minimal implementation so that the new test passes, while keeping previous tests passing.
3. **Refactor:** improve structure, naming, and code organization without changing the verified behavior.

In the Green step, the primary question is: "What is the least we need to change in production code so that all current examples pass?" The scope includes both the new case and previous cases, because a change that turns the new test green while breaking an existing rule has not completed Green.

For example, if the system calculates shipping fees, a new test might require free shipping at the 500,000 VND threshold. A new condition might make that test pass, but if orders below the threshold also become free, the implementation has broken previous behavior. Therefore, Green is always the state of the relevant test set, not just the test just written.

## 2. What Does "Minimal" Mean?

A minimal implementation must satisfy all of the following requirements:

- **Contract-compliant:** results match the agreed requirements and test examples.
- **Sufficiently general:** handles the described rule, not just a single specific value in a test.
- **Does not break old behavior:** all previous test cases continue to pass.
- **Does not expand arbitrarily:** does not yet add unrequested configuration, abstractions, optimizations, or features.
- **Readable and modifiable:** the code is clear enough to evolve in the next cycle.

Let us distinguish three approaches:

| Approach | Characteristics | Assessment |
|---|---|---|
| Minimal implementation | Adds just the required rule and handles the confirmed examples | Appropriate for Green |
| Hardcoding to the test | Compares input against the exact value of one test and returns a known result | Only turns the current test green; does not implement the general rule |
| Premature design | Creates a framework, multiple abstraction layers, or unrequested options | Increases scope and cost without evidence of need |

For example, if the requirement states "orders below the threshold incur the standard fee, and orders at or above the threshold get free shipping," code that checks a threshold is necessary. Writing a separate branch for `500000` and handling other numbers arbitrarily is hardcoding. Conversely, creating a multi-region fee policy system, plugins, and a dynamic configuration engine when there is only one fixed rule is premature design.

## 3. Process for Executing Green

When a test has just run Red, proceed step by step:

### Step 1: Confirm the Cause of Red

Read the failure message and confirm that the test compiled, was discovered, and executed. For assertion errors, check the actual and expected values. For exceptions, determine whether the exception is the expected outcome or caused by a fixture or environment issue.

A compilation error, missing dependency, misconfigured JUnit setup, or unstarted test service does not prove that business behavior is missing. Fix the execution condition or error in the test before using that result to drive implementation.

### Step 2: Identify the Rule to Add

Restate it in one sentence: given which inputs and conditions, what result must the system return? Compare against existing cases to know whether the new rule adds a branch, extends the input domain, or changes an old contract.

If the new test contradicts an old test, stop to verify the requirement. Either the rule has changed, or one of the two tests describes the contract incorrectly. Do not unilaterally delete an old test just to reduce the failure count.

### Step 3: Choose the Smallest Change in Production Code

Locate where the responsibility for the behavior lives and make the change at the appropriate boundary. Prefer reusing the existing structure. Only add a new class, method, or dependency when it helps implement the required rule or makes the behavior testable.

### Step 4: Run the New Test and All Related Tests

Run the new test for fast feedback, then run the related test class or test group. When the scope of the change is large enough, run a broader test suite according to the project workflow. Verify that no existing tests are broken.

### Step 5: Stop When the Relevant Test Set Is Green

When the new test and previous tests all pass, the Green step is complete. Record this state and move to Refactor if needed. Do not continue adding other features in the same step just because you happen to have that file open.

## 4. Step-by-Step Example with JUnit 5

Consider the shipping fee calculation rules:

- Order subtotal below 500,000 VND: shipping fee is 30,000 VND.
- Order subtotal of 500,000 VND or more: shipping fee is 0 VND.
- Negative order subtotal: input is rejected with `IllegalArgumentException`.

The examples use `BigDecimal` to represent money and JUnit 5 for testing.

### First Case: Standard Fee Below Threshold

Test:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class ShippingFeeCalculatorTest {
    @Test
    void chargesStandardFeeBelowThreshold() {
        ShippingFeeCalculator calculator = new ShippingFeeCalculator();

        BigDecimal fee = calculator.calculate(new BigDecimal("100000"));

        assertEquals(0, fee.compareTo(new BigDecimal("30000")));
    }
}
```

Before an implementation exists, this test may be Red because the class or method does not exist yet. After creating the necessary skeleton, run it again and confirm that the test fails because the result is not yet correct.

The smallest Green implementation for the current case can be:

```java
import java.math.BigDecimal;

public class ShippingFeeCalculator {
    public BigDecimal calculate(BigDecimal subtotal) {
        return new BigDecimal("30000");
    }
}
```

This is the first step to satisfy the standard fee example. With only one case, there is no evidence yet requiring a free-shipping branch. Next, we add a new example to clarify the rule at the threshold.

### New Case: Free Shipping at Exact Threshold

Add test:

```java
@Test
void waivesFeeAtThreshold() {
    ShippingFeeCalculator calculator = new ShippingFeeCalculator();

    BigDecimal fee = calculator.calculate(new BigDecimal("500000"));

    assertEquals(0, fee.compareTo(BigDecimal.ZERO));
}
```

The new test will be Red with the current implementation because the method always returns 30,000 VND. The rule to add is: if the subtotal meets or exceeds the threshold, return 0 VND. Updated implementation:

```java
import java.math.BigDecimal;

public class ShippingFeeCalculator {
    private static final BigDecimal FREE_SHIPPING_THRESHOLD =
            new BigDecimal("500000");
    private static final BigDecimal STANDARD_FEE =
            new BigDecimal("30000");

    public BigDecimal calculate(BigDecimal subtotal) {
        if (subtotal.compareTo(FREE_SHIPPING_THRESHOLD) >= 0) {
            return BigDecimal.ZERO;
        }

        return STANDARD_FEE;
    }
}
```

After the change, run both `chargesStandardFeeBelowThreshold` and `waivesFeeAtThreshold`. The first case must continue to stay green; the new case must also be green. If you only run the new test, you might miss that the free-shipping condition mistakenly applies to all orders.

### New Case: Free Shipping Above Threshold

Add an example with a subtotal of 500,001 VND:

```java
@Test
void waivesFeeAboveThreshold() {
    ShippingFeeCalculator calculator = new ShippingFeeCalculator();

    BigDecimal fee = calculator.calculate(new BigDecimal("500001"));

    assertEquals(0, fee.compareTo(BigDecimal.ZERO));
}
```

With the current implementation, this test already passes without modifying any code. That is completely valid: Green does not require changing code for every new test. A new test may confirm that the already-implemented rule naturally supports that additional case. Make sure the test actually executes and the assertion checks the right result.

### New Case: Reject Negative Subtotal

Add test:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

@Test
void rejectsNegativeSubtotal() {
    ShippingFeeCalculator calculator = new ShippingFeeCalculator();

    assertThrows(
            IllegalArgumentException.class,
            () -> calculator.calculate(new BigDecimal("-1")));
}
```

This test is Red because the current implementation treats a negative number as a subtotal below the threshold and returns the standard fee. Add input validation before applying the threshold rule:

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

Re-run all four tests: below threshold, at threshold, above threshold, and negative input. The test set must be green before moving to Refactor. Using `signum()` and `compareTo()` is appropriate for `BigDecimal`; do not use `equals()` to compare monetary amounts when scale may differ.

## 5. Using Previous Cases as a Regression Safety Net

Every green test is an example of behavior to preserve. When adding a new branch, previous cases act as a regression safety net. Run them after every change that could affect the outcome.

For example, if `>=` is changed to `>`, the case at exactly 500,000 VND will fail. If the negative-number check is removed, the negative-input case will fail. If the standard fee is changed to 0, the below-threshold case will fail. Different tests catch different wrong implementations.

### Choosing an Appropriate Execution Order

During development, you can run the newly added test first for quick feedback, then run the entire related test class. For example, with Gradle and JUnit Platform:

```bash
./gradlew test --tests '*ShippingFeeCalculatorTest'
```

The command is only an example; use the task name and test selector appropriate for your project. When a change touches multiple components, run a broader test scope. Reports must clearly state whether an individual test, a test class, or the full suite was run.

### When an Existing Test Fails

Do not immediately edit or delete the old test. Determine:

1. Did the new change inadvertently break a previous rule?
2. Does the old test still reflect the current requirements?
3. Does the test depend on a changed fixture, data, or environment?
4. Is there a general rule that needs to be implemented in a different location?

If requirements have changed, update the test according to the confirmed business decision. If the new code broke old behavior, fix the code. If the test is wrong, fix the test with a clear reason and retain evidence of the actual contract.

## 6. Avoiding Implementations That Only Please a Single Test

An individual test usually observes only a few points in the input space. If code is written solely to match those exact points, the implementation may fail to satisfy the general rule. This is why TDD adds examples incrementally and requires keeping all previous examples green.

Signs of an implementation overfitted to a test:

- Comparing input against the exact constant appearing in the test and returning a fixed result.
- Adding separate branches for each test case or sample input.
- Returning the expected value without basing it on the business rule.
- Using mocks or stubs to make a test green even though the behavior of the component under test is not yet correct.
- Ignoring other inputs that are already part of the contract.

Bad example:

```java
public BigDecimal calculate(BigDecimal subtotal) {
    if (subtotal.compareTo(new BigDecimal("500000")) == 0) {
        return BigDecimal.ZERO;
    }

    if (subtotal.compareTo(new BigDecimal("100000")) == 0) {
        return new BigDecimal("30000");
    }

    return BigDecimal.ZERO;
}
```

This code matches the two sample inputs but does not express the rule "below the threshold incurs the standard fee." A subtotal of 200,000 VND is wrongly given free shipping. A proper implementation must express the relationship between the input and the threshold, such as the condition `subtotal.compareTo(FREE_SHIPPING_THRESHOLD) >= 0` in the earlier example.

### Using Additional Examples to Test Generalization

When a test can be turned green in multiple ways, add examples that distinguish those implementations. For shipping fees, three points—below, at, and above the threshold—distinguish `>`, `>=`, and a hardcoded branch. For list data, adding a second element can expose code that only processes the first element.

You do not need to add hundreds of random tests. Choose examples capable of detecting a specific wrong implementation, prioritizing boundaries and high-risk rules.

## 7. Do Not Over-Expand During the Green Step

Green focuses on making the current test set pass. Avoid introducing unnecessary changes for the newly selected behavior:

- Creating a generic abstraction when there is only one use case and no requirement for variation.
- Adding configuration for thresholds or fees when the current policy is fixed and configuration is not yet needed.
- Optimizing performance before there is a measurable issue.
- Refactoring multiple classes at once before reaching a stable green state.
- Adding exception handling or validation not yet in the contract.

However, do not use "minimal" as an excuse to ignore known requirements. If the requirement specifies that negative inputs must be rejected, that check belongs in Green as soon as there is a test for that behavior. If the system needs to handle `null`, clarify the contract and write a test before adding handling.

A useful rule of thumb is: add only the code needed to implement the described behavior and preserve old behaviors; leave broader structural improvements for Refactor after reaching a green state.

## 8. When Is Green Complete?

Green is complete when all of the following conditions are met:

- The new test has executed and passed.
- Previous tests within the relevant scope continue to pass.
- No compilation, discovery, or setup errors are mistaken for test results.
- The code expresses the required rule rather than hardcoding sample data.
- There are no changes beyond the scope needed for the current behavior.
- The test run result is reproducible in the project's test environment.

When a new test is already green right after writing it without any code changes, confirm that the behavior was already supported and that the test genuinely verifies what is intended. When all conditions are met, there is no need to make a superficial change just to look like you worked during the Green step.

If the new test and old tests cannot be green together, the requirements may be inconsistent. Pause to verify the rule before continuing. Do not edit old tests based on guesswork or add special-case conditions in code to mask the contradiction.

## 9. Transitioning from Green to Refactor

After all related tests are green, review the code for improvement opportunities:

- Do constant, method, and variable names accurately express their business meaning?
- Is there duplicated logic that should be consolidated?
- Is a single method taking on multiple responsibilities?
- Does the rule reside in a place that matches the component's responsibility?
- Can dependencies be made easier to control and test?

Refactoring should be performed in small steps. After each change, re-run the tests to confirm behavior has not changed. If a test fails, investigate whether the new structure changed behavior or whether the test depends on implementation details. When a new behavior needs to be added, return to Red with a new example rather than sneaking that feature into Refactor.

## 10. Common Mistakes in the Green Step

- **Running only the new test:** missing regressions in previous cases. Run the new test and all related tests.
- **Hardcoding:** matching exact test data without implementing the general rule. Use discriminating examples and implement based on business relationships.
- **Adding too many features:** making the change scope large and making it hard to tell which part caused a failure. Limit code to the current behavior.
- **Premature refactoring:** making broad structural changes before reaching a stable green state. Finish Green first, then improve the design.
- **Editing tests to match the code:** destroying the specification value of tests. Only edit tests when the requirement or the example itself has been confirmed wrong.
- **Ignoring environment errors:** mistaking setup or discovery errors for Red. Confirm the test actually executes before implementing.
- **Forcing a change even though the test already passes:** a new test may confirm behavior that is already supported. No code change is needed if no rule is missing.
- **Failing to check known edge cases:** if the contract specifies boundaries, add corresponding tests before marking the behavior complete.

## 11. Green Practice Checklist

Before moving to Refactor, check:

- [ ] The previous Red test failed because the behavior was not yet satisfied.
- [ ] The rule required by the new test is clearly understood.
- [ ] The implementation adds only the logic needed for that rule.
- [ ] The code handles general relationships and conditions rather than hardcoding test data.
- [ ] The new test has turned green.
- [ ] All previous tests within the relevant scope remain green.
- [ ] There are no unresolved setup, discovery, or environment errors.
- [ ] Specified edge cases are included in the test list.
- [ ] No out-of-scope features or abstractions were added.
- [ ] Run results are clearly recorded so Refactor can proceed.

In the Green step, let the test examples shape the scope of implementation: add just the missing rule, preserve confirmed behaviors, and stop when the relevant test set is green. This approach keeps every small change backed by clear evidence, creating a safe foundation for the Refactor step and subsequent TDD cycles.

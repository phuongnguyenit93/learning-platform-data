# Keep Requirements Accurate Instead of Weakening Assertions to Avoid Failure

In Test-Driven Development (TDD), the **Red** step is only meaningful when a test fails because the behavior being built has not yet been satisfied. Expected outcomes in tests must come from confirmed requirements. When actual results do not match, investigate the cause and fix the code or clarify the requirement; never change expected to the current value, loosen assertion conditions, or skip the test case just to get a green build.

A good test is an executable expression of a business rule. If assertions are weakened so they always pass, the team loses the defect-detection capability the test was created to provide. This lesson explains how to keep requirements intact during the Red step, how to distinguish a meaningful failure from a configuration error, and how to use JUnit Jupiter to protect expected outcomes.

## 1. The Role of Assertions in TDD

Assertions compare what a test observes against what the requirement specifies. For example, if a policy states eligible orders receive a 10% discount, the assertion must verify the exact discount amount under that rule. It does not merely confirm that the method ran, returned a number, or threw no errors.

In the Red–Green–Refactor cycle:

1. **Red:** Write a test expressing an unmet behavior, run it, and observe failure specifically at the condition under test.
2. **Green:** Make minimal production code changes to satisfy the requirement and make the test pass.
3. **Refactor:** Improve structure while the test suite continues protecting confirmed behavior.

Expected values must be determined independently of actual values. Using the program's output as the expected value makes the test repeat the very behavior it is supposed to verify. This is why assertions should not be written by observing a result and adjusting expected to match it.

## 2. Derive Expected Values from Requirement Sources

Before writing assertions, identify which source describes the behavior to protect. Depending on the project, that source may be acceptance criteria, agreed business rules, API contracts, product specifications, design decisions, or examples confirmed by the owner.

A reliable expected value should answer:

- **Input conditions:** Which data and states are being considered?
- **Rules:** Which condition or formula must apply?
- **Outcome:** Which value, state, exception, or side effect is expected?
- **Boundaries:** What happens just below, right at, and just above the threshold?
- **Scope:** Does the rule apply to all cases or only a specific user type, order, or state?

For instance, a requirement that "orders from 1,000,000 VND receive a 10% discount" still needs clarification on which amount the discount applies to, whether there is a discount cap, how rounding works, and whether it applies before or after tax. If those details affect the outcome, confirm them before locking down expected values. Do not pick a calculation method simply because it makes the test easy to pass.

For the running example in this lesson, suppose the rules are clearly confirmed as follows:

- Orders with a total less than 1,000,000 VND receive no discount.
- Orders with a total of 1,000,000 VND or more receive a 10% discount on the order total.
- Monetary amounts are represented in the smallest integer currency unit; examples use multiples of 10 so no rounding rule arises.
- Negative order totals are invalid input.

From this, expected values can be calculated in advance:

| Input order total | Condition | Expected discount |
|---:|---|---:|
| 999,999 | Below threshold | 0 |
| 1,000,000 | At threshold | 100,000 |
| 1,100,000 | Above threshold | 110,000 |

The numbers in the table come from confirmed rules, not from running the program.

## 3. What Does a Meaningful Red Failure Look Like?

Suppose we are building `DiscountPolicy`. First, write the JUnit Jupiter test:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class DiscountPolicyTest {
    @ParameterizedTest
    @CsvSource({
        "999999, 0",
        "1000000, 100000",
        "1100000, 110000"
    })
    void calculatesDiscountFromConfirmedPolicy(
        long orderTotal,
        long expectedDiscount
    ) {
        var policy = new DiscountPolicy();

        assertEquals(expectedDiscount, policy.discountFor(orderTotal));
    }
}
```

To establish a starting point, assume the production method is not implemented yet:

```java
public final class DiscountPolicy {
    public long discountFor(long orderTotal) {
        return 0L;
    }
}
```

When running the test, the 999,999 VND case passes because expected is 0. The two eligible cases fail: expected is 100,000 and 110,000 respectively, while actual is 0 in both. This is a properly targeted Red signal: the test suite was discovered and executed, and the discount behavior does not exist yet.

A meaningful Red typically has these characteristics:

- The project compiles successfully and the test engine actually executed the test case.
- The new test case fails at the assertion describing the behavior under development.
- Error messages show expected and actual differing in a way consistent with the known gap.
- Previous baseline tests still pass, or pre-existing failures are tracked separately.
- Upon re-checking requirements and data, expected remains accurate.

Compilation errors, missing dependencies, test engine not found, unreachable test environments, or fixture initialization errors are not meaningful Red signals about behavior. Fix those issues first to find out whether the test fails for the right reason.

## 4. Ways Weakening Assertions Destroys Test Value

When a test fails, several edits look like fast progress but actually erode requirement protection.

### Changing Expected to the Current Actual

Suppose the test requires a 100,000 VND discount, but the program returns 0. Changing the assertion to:

```java
assertEquals(0L, policy.discountFor(1_000_000L));
```

merely makes the test accept wrong behavior relative to the agreed rule. The true expected value remains 100,000 VND. Fix the discount calculation to meet the requirement.

### Replacing an Exact Check with an Overly Broad Condition

Example:

```java
long actual = policy.discountFor(1_000_000L);
assertTrue(actual >= 0L);
```

This condition passes if the program returns 0, 1, or an absurdly large wrong amount. It fails to verify the 10% discount rule. Use the assertion matching the contract: `assertEquals(100_000L, actual)`.

### Using Unjustified Tolerance Margins

With floating-point math, JUnit allows a delta for approximate comparisons. However, if the business requires an exact monetary amount, arbitrarily setting a wide delta to hide discrepancies is invalid. Use tolerance margins only when requirements explicitly define permissible precision, such as physical measurements or numerical algorithms. For money, prefer data types and rounding rules that are confirmed, typically integers in minor units or `BigDecimal` with explicit scale and rounding mode.

### Checking Only Part of the Result

If the requirement states an order transitions to `PAID` and records the exact paid amount, checking only that status is non-null or that no exception was thrown is insufficient. Verify all essential parts of the contract:

```java
assertEquals(OrderStatus.PAID, order.status());
assertEquals(100_000L, order.paidAmount());
```

There is no need to assert every internal detail. Pick the outcomes that callers or business logic genuinely observe and depend on.

### Disabling or Deleting Failing Test Cases

Adding `@Disabled`, deleting tests, removing assertions, or adding conditionals to skip execution can turn a report green without fixing the bug. Only temporarily disable a test with a clear technical reason, an owner, and a restoration plan; never use it to hide an unmet requirement.

### Catching Overly Broad Exceptions

If the requirement is to reject negative input with `IllegalArgumentException`, testing `assertThrows(Exception.class, ...)` can accept unrelated errors like `NullPointerException`. Assert the specific exception type, and assert the message when the message is part of the contract.

## 5. Use Assertions That Match the Behavior

JUnit Jupiter offers many assertions. Pick the one that accurately reflects the requirement:

| Assertion | Use when | Avoid using instead of |
|---|---|---|
| `assertEquals(expected, actual)` | Values or states must match exactly | Checking specific numeric values with broad conditions like `assertTrue(actual >= 0)` |
| `assertTrue(condition)` / `assertFalse(condition)` | The requirement is genuinely a boolean predicate | Verifying a concrete numeric value or state |
| `assertNull(value)` / `assertNotNull(value)` | Nullability is part of the contract | Checking the contents of a non-null value |
| `assertThrows(ExpectedType.class, executable)` | The call must throw a specific exception type | Catching generic `Exception` to accept any error |
| `assertAll(...)` | Multiple independent conditions should be reported in one test | Grouping unrelated behaviors into a hard-to-diagnose test |

Example checking negative input:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class DiscountPolicyInvalidInputTest {
    @Test
    void rejectsNegativeOrderTotal() {
        var policy = new DiscountPolicy();

        assertThrows(
            IllegalArgumentException.class,
            () -> policy.discountFor(-1L)
        );
    }
}
```

`assertThrows` in Jupiter accepts exceptions of the expected type or its subtypes. If the project needs to verify the exact exception class, `assertThrowsExactly` can be used in JUnit Jupiter versions supporting that API. Do not assert on error messages if messages are internal details not committed to stability.

## 6. When Is Changing Expected Permitted?

An expected value once written is not forbidden from changing forever. Tests must reflect accurate requirements. If a requirement is clarified or changed through an authorized decision, expected values must be updated too. The crucial point is that the change must originate from new business information, not from a desire to make a red test turn green.

For example, initially the team understood the discount applied from 1,000,000 VND. After the product owner confirms the actual policy is "strictly above 1,000,000 VND", the condition right at the threshold must change. In that case:

1. Record the decision or update the acceptance criteria.
2. Identify clearly which cases are affected, especially boundary values.
3. Update expected values and test case names to match the new policy.
4. Re-run related tests to confirm the new behavior.

Such justified updates to expected values constitute maintaining tests against revised requirements. Without a new decision, keep the original expected value and fix the code to satisfy it.

## 7. Analyze Failures Before Editing

When a test case fails, investigate in order:

1. **Read the assertion message:** identify the method, input, expected, and actual. Check whether the failure occurred at the expected assertion.
2. **Cross-check requirement sources:** recompute expected independently using examples, formulas, or acceptance criteria. If ambiguous, ask the owner instead of guessing.
3. **Inspect test setup data:** confirm fixtures, mocks, stubs, fakes, and initial state match the scenario being described.
4. **Isolate production code:** follow the stack trace and call flow to find the missing or wrongly implemented rule.
5. **Choose the smallest change:** fix the code to meet the requirement; do not change assertions just because actual differs from expected.
6. **Re-run:** confirm the fixed case passes, then run related test groups to catch regressions.

If the test fails due to environment or external data, restore stable run conditions before concluding production code is wrong. If older tests were already red before adding new behavior, note and handle that baseline separately so it is not confused with the newly created Red.

## 8. Example of Turning Green Without Loosening Assertions

After the test in Section 3 fails as predicted, implement the minimal rule:

```java
public final class DiscountPolicy {
    private static final long MINIMUM_ORDER_TOTAL = 1_000_000L;

    public long discountFor(long orderTotal) {
        if (orderTotal < 0) {
            throw new IllegalArgumentException("Order total cannot be negative");
        }

        if (orderTotal < MINIMUM_ORDER_TOTAL) {
            return 0L;
        }

        return orderTotal / 10;
    }
}
```

Re-run `DiscountPolicyTest`. Cases below, at, and above the threshold must pass with the original expected values. Add a test for negative order totals to confirm invalid input is rejected. Then you may refactor names, structure, or policy representation without altering required outcomes.

The key in the Green step is fixing the implementation to satisfy well-grounded assertions. If you feel forced to change expected, pause and verify whether the requirement genuinely changed.

## 9. Protect Boundary Cases Without Weakening Tests

Many defects appear at rule boundaries. For a threshold, test at least:

- Value immediately below the threshold.
- Value exactly equal to the threshold.
- Value immediately above the threshold.
- Smallest or largest meaningful value in the data domain.
- Invalid values such as negative numbers, null, or out-of-range inputs if the data type permits them.

For the discount policy, a parameterized test table can express boundary values clearly:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class DiscountPolicyBoundaryTest {
    private final DiscountPolicy policy = new DiscountPolicy();

    @ParameterizedTest
    @CsvSource({
        "0, 0",
        "999999, 0",
        "1000000, 100000",
        "1000010, 100001"
    })
    void appliesDiscountAtTheConfirmedThreshold(
        long orderTotal,
        long expectedDiscount
    ) {
        assertEquals(expectedDiscount, policy.discountFor(orderTotal));
    }
}
```

The example above assumes results are computed using integer division and the rounding policy has been defined appropriately for the values used. If rounding rules are unclear, do not add arbitrary tolerances or alter expected values; clarify the policy before adding odd-cent cases to the test suite.

## 10. Signs of Weakened Tests

| Sign | Why it is dangerous | How to address |
|---|---|---|
| Expected changed to match actual without a new requirement decision | Wrong behavior becomes the accepted test standard | Restore expected from confirmed requirements; investigate production code. |
| Assertion only checks "no error" or "non-null" | Fails to verify specific business outcomes | Assert exact values, states, or exceptions per contract. |
| Arbitrary delta or value range used | Errors can slip through | Only use tolerance defined by requirements; for money define scale and rounding explicitly. |
| Test deleted or marked `@Disabled` to get a green build | Loses protection for important behavior | Restore the test and fix the root cause; disable only with reason and tracking. |
| Overly generic exception caught | Unrelated errors can make the test pass | Assert the specific exception type per contract. |
| Input data altered to avoid failing branch | Risky cases are no longer tested | Keep representative data and add boundary cases. |
| Assertion coupled to internal details | Refactoring breaks tests even when behavior is right | Verify observable outcomes via public interfaces. |

## 11. Checklist for the Red Step

Before moving to Green, verify:

- [ ] Requirements and expected values have clear, confirmed sources.
- [ ] Test names describe specific behaviors and conditions.
- [ ] Input data accurately represents the scenario under test.
- [ ] Assertions verify exact contract values, states, or exceptions.
- [ ] Tests compile and run through the test engine.
- [ ] Failure occurs at the expected assertion because behavior is unmet.
- [ ] Expected values were not altered, assertions loosened, tests skipped, or data changed just to get green.
- [ ] Baseline or environment failures are clearly separated from new failures.

When these conditions hold, Red provides a concrete implementation goal. If any condition fails, clarify requirements or fix configuration and fixtures before proceeding.

## 12. Practice Exercise

A system has the rule: `GOLD` tier customers receive a 15% discount on orders from 500,000 VND; `STANDARD` tier customers receive no discount. Negative totals are invalid. Assume the policy has no discount cap and uses values divisible by 20 so no rounding arises.

Carry out the following:

1. Write an expected-value table for a `GOLD` customer at 499,999, 500,000, and 500,020 VND; add one `STANDARD` case with a total above the threshold.
2. Write parameterized tests with JUnit Jupiter to protect those outcomes.
3. Create an initial implementation that always returns 0, run the tests, and record the exact failing cases.
4. Try rewriting expected to actual or replacing `assertEquals` with `assertTrue(discount >= 0)`. Explain why this no longer protects the policy.
5. Restore the accurate expected values, implement the rule so all cases pass, and add a test rejecting negative totals.

The desired deliverable is a test suite in which every expected value traces back to a business rule, and a Red run that can be explained by missing behavior.

## Conclusion

In the Red step, keeping expected values accurate is what turns tests into a trustworthy standard for the behavior being built. When an assertion fails, verify requirements, data, and the cause in code; change expected values only when a new business decision arrives. By keeping assertions precise, testing boundaries, and distinguishing behavioral defects from environment errors, the team can move to Green with a clear goal and preserve the test suite's value across future Refactor cycles.

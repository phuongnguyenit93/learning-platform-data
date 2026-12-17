# Temporarily Using Concrete Values When Appropriate for the Current Step

In Test-Driven Development (TDD), the Green step requires writing the simplest code that makes a failing test pass. Early on, returning a concrete value directly is sometimes the shortest way to satisfy the first example. As more tests describe other cases, the code is adjusted to express the general rule that the tests collectively confirm.

This is an incremental development technique. A concrete value can help a team move forward when a new requirement is only described through a narrow behavior. It is not a license to turn tests green by ignoring inputs, faking results, or keeping an incorrect implementation once new evidence exists.

This lesson explains when it is appropriate to temporarily use concrete values in Green, how subsequent tests guide generalization, and how to recognize when to move from a fixed result to the real rule.

## 1. The Goal of the Green Step

The Red–Green–Refactor cycle has three steps:

1. **Red:** write a test describing the desired behavior and observe it fail.
2. **Green:** write the minimal amount of code to make that test pass.
3. **Refactor:** improve structure and naming while keeping all related tests passing.

Green focuses on satisfying the current evidence. When there is only one test, we do not necessarily know the best general structure yet. Writing a general algorithm before having clear examples can make the code more complex than required and slow down feedback.

For example, the first test only requires the shipping policy to return 30,000 VND for a small order. If no other rules have been stated, the shortest implementation may be to return 30,000 VND. The next test may require free shipping at a threshold; at that point, the fixed implementation no longer suffices and must change.

What matters is that **each new test has the right to expose the limitations of the current code**. Developers use that evidence to add behavior rather than guessing every possible scenario upfront.

## 2. Example: Starting with a Concrete Value

Suppose the store's initial requirement is: a small order incurs a shipping fee of 30,000 VND. We do not yet have information about free shipping, other fee tiers, or negative-data cases.

Write the first test using JUnit 5:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class ShippingFeePolicyTest {
    private final ShippingFeePolicy policy = new ShippingFeePolicy();

    @Test
    void returnsStandardFeeForSmallOrder() {
        assertEquals(30_000L, policy.feeFor(100_000L));
    }
}
~~~

The test fails to compile or fails because the class and method do not exist yet. This is Red. To make the test pass, a very small implementation can be written:

~~~java
public final class ShippingFeePolicy {
    public long feeFor(long subtotal) {
        return 30_000L;
    }
}
~~~

For the single behavior requested and tested, the value 30,000 VND satisfies the test. This is Green. We do not yet need configuration, interfaces, rate tables, or a rule engine without a requirement supporting them.

However, this implementation only satisfies the current evidence. It does not prove that every order must pay 30,000 VND. When the next test describes a different behavior, the code must be adjusted.

## 3. Letting the Next Test Drive Generalization

Suppose the business rule is clarified: orders of 500,000 VND or more qualify for free shipping. Write a test for the exact threshold point:

~~~java
@Test
void grantsFreeShippingAtThreshold() {
    assertEquals(0L, policy.feeFor(500_000L));
}
~~~

The new test fails against the implementation that returns 30,000 VND for all inputs. At this point, a fixed result is no longer sufficient. We need to express the difference between the two input domains:

~~~java
public final class ShippingFeePolicy {
    private static final long FREE_SHIPPING_THRESHOLD = 500_000L;
    private static final long STANDARD_FEE = 30_000L;

    public long feeFor(long subtotal) {
        if (subtotal >= FREE_SHIPPING_THRESHOLD) {
            return 0L;
        }
        return STANDARD_FEE;
    }
}
~~~

The new code makes both tests pass. We moved from a fixed result to a business condition because the new test forced us to do so.

Next, add a test for the case just below the threshold:

~~~java
@Test
void chargesStandardFeeBelowThreshold() {
    assertEquals(30_000L, policy.feeFor(499_999L));
}
~~~

And the case just above the threshold:

~~~java
@Test
void grantsFreeShippingAboveThreshold() {
    assertEquals(0L, policy.feeFor(500_001L));
}
~~~

These two tests help verify the boundary of the condition. If the operator **>=** is accidentally changed to **>**, the test at exactly 500,000 VND will fail. If changed to **<=**, the test above the threshold will detect the discrepancy.

Finally, an input data rule is added: negative subtotals are invalid.

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;

@Test
void rejectsNegativeSubtotal() {
    assertThrows(
        IllegalArgumentException.class,
        () -> policy.feeFor(-1L)
    );
}
~~~

The implementation is extended to satisfy the new requirement:

~~~java
public final class ShippingFeePolicy {
    private static final long FREE_SHIPPING_THRESHOLD = 500_000L;
    private static final long STANDARD_FEE = 30_000L;

    public long feeFor(long subtotal) {
        if (subtotal < 0) {
            throw new IllegalArgumentException("subtotal must not be negative");
        }
        if (subtotal >= FREE_SHIPPING_THRESHOLD) {
            return 0L;
        }
        return STANDARD_FEE;
    }
}
~~~

Each step adds one observable behavior and makes the code grow based on real demand. We do not need to write a complex rule set upfront before tests or requirements prove it is necessary.

## 4. What Can a Concrete Value Be?

In the Green step, a "concrete value" can be a number, a string, a simple result object, or a predefined response. For example:

| Behavior under test | Potentially suitable minimal implementation |
|---|---|
| A call returns a specified default message | Return that message string |
| An initial calculation has a single input set | Return the test-confirmed result, then add tests for other inputs |
| A policy currently has only one fee tier | Return that specific fee |
| An adapter is being tested with a simulated response | Use a stub returning a predefined response in the test |

Not every concrete value is temporary code. A constant such as **STANDARD_FEE** can be a stable business rule and should be named to avoid magic numbers. A stub in a test may also return a fixed value because the test's purpose is to verify the component calling the stub. Distinguish those cases from hardcoding a result in production code just to pass a single test.

### Fixed Values in Production Code vs. Test Doubles

A test double is an object that replaces a real dependency in a test environment. A stub returns predefined data to control the test scenario. For example, when testing an ordering service, a payment gateway stub can always return an "approved" result. The fixed value here resides in the test double, helping the test focus on how the ordering service handles the response.

~~~java
PaymentGateway gateway = request ->
    new PaymentResult("payment-1", PaymentStatus.APPROVED);
~~~

The fixed value in the test double is intentional for the test scenario. It does not claim that every real transaction is approved. Conversely, if production code always returns **APPROVED** regardless of the request, that is wrong behavior and can cause severe consequences.

## 5. When Should You Temporarily Use Concrete Values?

This approach can be considered when all of the following conditions fit:

- The current test describes a narrow, clear behavior with only one result to satisfy.
- No test or requirement yet forces the implementation to distinguish multiple inputs.
- Returning the value directly is the simplest way to confirm the Red–Green cycle is working.
- A follow-up test can be added to test the limits of the current implementation.
- That value does not bypass known safety checks, access controls, validation, or data rules.

For example, in a small TDD exercise for a message formatter, the first test only verifies the default message. Returning the exact requested string can be a reasonable Green step. When a new test requires inserting a username or handling another language, the code must be generalized to the new behavior.

### When Should You Generalize Immediately?

If the requirement already states a rule for multiple inputs, or existing tests already cover different cases, write logic that expresses that rule. Do not cling to a fixed result when evidence already shows it is wrong.

| Situation | Appropriate decision |
|---|---|
| Only one concrete example and no general rule yet | May start with a concrete result |
| Two examples produce different results based on a condition | Write a conditional branch |
| Multiple tests prove a formula or algorithm | Implement the general rule confirmed by the tests |
| Requirements have defined valid domains and edge cases | Handle those domains and boundaries within the requirement scope |
| Behavior involves security, authorization, or monetary transactions | Do not use a fixed result to bypass known rules |

A useful principle is not to create unrequested generality, while also not ignoring generality that has already been requested.

## 6. Distinguishing Minimal Green from "Making the Test Pass at All Costs"

Green does not mean any trick that makes the current assertion pass is acceptable. The implementation must satisfy the intent of the requirement and be able to evolve when new tests arrive.

The following practices are not genuine Green:

- Changing the expected value in a test just to match wrong code output.
- Deleting assertions or skipping a failing test without verifying a requirement change.
- Ignoring an input parameter when tests have already proven that parameter affects the result.
- Returning a fixed success result for all transactions, even when tests or requirements demand error handling.
- Using a mock to replace the very logic under test.
- Adding special branches that only recognize test data instead of implementing the business rule.

For example, if tests require **feeFor(100_000)** to return 30,000 and **feeFor(500_000)** to return 0, an implementation that only returns 30,000 is no longer Green once the second test appears. Similarly, writing **if (subtotal == 100_000) return 30_000; if (subtotal == 500_000) return 0;** may pass two specific examples but fails to express the rule of free shipping from the threshold upward. A test for 600,000 or 500,001 will expose the issue.

Aim for explainable business behavior rather than code designed to specifically recognize inputs from the test suite.

## 7. From Concrete Values to Maintainable Code

Once tests have forced generalization, improve the structure in the Refactor step. For the shipping fee example, you can:

- Define the threshold and standard fee as named constants.
- Use data types appropriate for the monetary domain; avoid floating-point numbers for currency calculations.
- Extract input validation if the validation rule is used in multiple places.
- Keep methods short and let names express business meaning.
- Do not add interfaces, factories, or configuration just because they might be needed in the future.

The following example preserves the test-verified behavior while naming the business values:

~~~java
public final class ShippingFeePolicy {
    private static final long FREE_SHIPPING_THRESHOLD = 500_000L;
    private static final long STANDARD_SHIPPING_FEE = 30_000L;

    public long feeFor(long subtotal) {
        validateSubtotal(subtotal);
        return qualifiesForFreeShipping(subtotal)
            ? 0L
            : STANDARD_SHIPPING_FEE;
    }

    private void validateSubtotal(long subtotal) {
        if (subtotal < 0) {
            throw new IllegalArgumentException("subtotal must not be negative");
        }
    }

    private boolean qualifiesForFreeShipping(long subtotal) {
        return subtotal >= FREE_SHIPPING_THRESHOLD;
    }
}
~~~

Extracting methods is only useful if it clarifies meaning or reduces duplication in the real context. For a very small class, the simpler version may be easier to read. Refactoring is improving design based on current needs, not adding boilerplate structure.

## 8. A Concrete Workflow in JUnit

When practicing TDD for a new behavior, you can follow this sequence:

1. Write a small test describing the desired outcome with a clear name.
2. Run the test and confirm it fails for the right reason.
3. Write the smallest implementation that satisfies the test. If there is only one concrete behavior, a fixed value may suffice.
4. Re-run the test and confirm Green.
5. Add a test for a different input or result to challenge the assumptions of the current code.
6. When the new test reveals a general rule, update the code to satisfy all tests.
7. Re-run related tests, then refactor without changing behavior.

The shipping fee example can evolve according to this table:

| Turn | New test | Code response | Change direction |
|---|---|---|---|
| 1 | Small order pays 30,000 fee | Fixed value is sufficient | Return 30,000 |
| 2 | Order at threshold gets free shipping | Test fails | Add threshold condition |
| 3 | Orders below and above threshold | Verify boundaries | Keep operator and constants accurate |
| 4 | Negative subtotal is rejected | Test fails without validation | Add input check |
| 5 | Refactor names and extract rules | Tests must stay green | Improve structure, no behavior change |

On each turn, add only enough code to satisfy the described behavior. If a new test fails, read the input, expected, actual, and stack trace to determine what needs to change. Do not edit a test just to hide an unexplained discrepancy.

## 9. Self-Check Questions

- What behavior described in the current test am I satisfying?
- Is a concrete value genuinely the simplest way to satisfy that behavior?
- Has any test or requirement already proven that the result must vary by input?
- Am I skipping any known business rule or edge case?
- What next test could challenge the assumption the current code relies on?
- When generalization is needed, can the code express the rule clearly and readably?
- After refactoring, do all related tests continue to pass?

In the Green step, temporarily using a concrete value can be a reasonable choice when it satisfies the exact small behavior under test. When a new test provides evidence that the behavior depends on conditions or multiple inputs, extend the implementation according to that rule. This approach keeps the TDD feedback loop short, avoids premature building, and lets design evolve based on real requirements.

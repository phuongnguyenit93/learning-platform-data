# Choosing Observable Outcomes Aligned with the Test Purpose

A test is valuable when it detects incorrect behavior that a user or caller can observe. Therefore, when writing an assertion, start by asking: **what does this test need to prove?** Then choose the appropriate observable outcome, such as a return value, persisted state, a thrown exception, or a required interaction with another system.

In Test-Driven Development (TDD), the assertion is the part that most clearly expresses the expected outcome of an example. A test can run and turn green yet still be weak if it only verifies an internal detail, checks something trivial, or fails to distinguish correct behavior from incorrect behavior. Choosing the right observable outcome allows the Red–Green–Refactor cycle to drive design around the component's contract and protect the behaviors that truly matter.

This lesson belongs to the **Assertions** section of the `SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT` module. The content focuses on how to identify the test purpose, choose what data to assert, use JUnit 5 assertions, and avoid false-green tests or tests overly coupled to implementation details.

## Starting from the Test Purpose

Before choosing an assertion, briefly state the behavior the test needs to protect. For example:

> When the eligible subtotal reaches 500,000 VND, the policy returns a 5% discount rate.

The purpose here is to verify the policy's calculation result. The appropriate observable outcome is the returned percentage value. There is no need to verify which private method was called or what value an internal variable holds.

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class DiscountPolicyTest {
    @Test
    void appliesFivePercentAtMinimumEligibleSubtotal() {
        DiscountPolicy policy = new DiscountPolicy();

        int rate = policy.rateFor(500_000L);

        assertEquals(5, rate);
    }
}
```

Identify three elements:

1. **Behavior to verify:** which rule or responsibility is under test?
2. **Meaningful external outcome:** what value, state, error, or side effect can the caller observe?
3. **Condition distinguishing right from wrong:** if the implementation fails in a common way, will this assertion fail?

If you cannot answer the second question, the behavior may not yet be described clearly enough. If the assertion still passes when the business outcome is wrong, choose a different observation capable of catching the defect.

## Types of Observable Outcomes

Depending on the test purpose, the outcome to assert may belong to one or more of the following groups:

| Purpose | Observable outcome | Assertion example |
|---|---|---|
| Verify a calculation or query | Return value | `assertEquals(expected, actual)` |
| Verify a state change | Post-action state | Check that the order transitions to `CONFIRMED` |
| Verify persisted data | Content retrievable via repository | Compare the saved order with expected data |
| Verify invalid input handling | Exception type or error response | `assertThrows(...)` |
| Verify a list or collection | Elements and order if ordering is part of the contract | `assertIterableEquals(...)` |
| Verify a required side effect | Event or call at a system boundary | Verify a notification is sent exactly once when required |
| Verify multiple attributes of the same result | Independent attributes belonging to the same behavior | `assertAll(...)` |

Not every test needs to assert all groups. Choose the most direct observation for the target under test and only add other assertions when they protect an important part of the same behavior.

## Asserting Return Values

For pure functions or components with a clear return value, assert that value. For example, a shipping fee policy returns `0` when an order reaches the threshold and `30_000` when it falls below:

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class ShippingFeePolicyTest {
    private final ShippingFeePolicy policy = new ShippingFeePolicy();

    @Test
    void waivesShippingAtTheThreshold() {
        long fee = policy.feeFor(500_000L);

        assertEquals(0L, fee);
    }

    @Test
    void chargesStandardFeeBelowTheThreshold() {
        long fee = policy.feeFor(499_999L);

        assertEquals(30_000L, fee);
    }
}
```

The expected value should be specified independently of the code under test. Avoid writing `assertEquals(policy.expectedFeeFor(input), policy.feeFor(input))` if both methods use the same rule and could share the same bug. When the expectation is computed by the very logic under test, defects can be masked.

For floating-point results, specify an appropriate precision for the requirement. JUnit allows passing an acceptable tolerance (delta) when comparing `double` or `float`:

```java
assertEquals(0.3, calculator.sum(0.1, 0.2), 0.000001);
```

For monetary values, it is usually best to use an integer type in the smallest currency unit or `BigDecimal` according to domain conventions. `BigDecimal.equals` compares both value and scale, so `10.0` and `10.00` are not equal under `equals`. If the policy only cares about the numeric value, you can use `compareTo`:

```java
import java.math.BigDecimal;
import static org.junit.jupiter.api.Assertions.assertEquals;

BigDecimal actual = new BigDecimal("10.00");
BigDecimal expected = new BigDecimal("10.0");

assertEquals(0, actual.compareTo(expected));
```

Choose the comparison approach that accurately reflects the contract: if scale is part of the formatting or currency rule, check it; if only numeric comparison is needed, use an appropriate numeric comparison.

## Asserting Post-Action State

Some behaviors do not return a meaningful result but mutate the state of an object or system. In such cases, observe the post-action state through the public interface.

For example, when confirming an order, its status must transition from `PENDING` to `CONFIRMED`:

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class OrderTest {
    @Test
    void confirmationChangesOrderStatus() {
        Order order = new Order("order-42", OrderStatus.PENDING);

        order.confirm();

        assertEquals(OrderStatus.CONFIRMED, order.status());
    }
}
```

The assertion checks the public state that consumers care about. It does not need to know which field `confirm()` updates, whether it uses a setter, or whether it calls a helper function. If the internal structure changes later while the observed state remains right, the test continues to hold value.

When testing a service that persists data, you can query it back through the repository after the action. For example, after creating an order, assert that the order can be found with the expected ID and status. If using a fake repository in a unit test, the result only proves that the service interacts properly with the fake repository's contract; integration tests are still needed to verify persistence in the real database.

## Asserting Exceptions and Error Responses

If the contract requires rejecting invalid data, assert the exact exception type or error response. Simply checking that "an error occurred" is usually insufficient, because an unrelated error could also make the test pass.

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertEquals;

class DiscountPolicyValidationTest {
    @Test
    void rejectsNegativeSubtotal() {
        DiscountPolicy policy = new DiscountPolicy();

        IllegalArgumentException error = assertThrows(
            IllegalArgumentException.class,
            () -> policy.rateFor(-1L)
        );

        assertEquals("subtotal must be non-negative", error.getMessage());
    }
}
```

`assertThrows` returns the thrown exception, so you can inspect additional details if the message is part of the contract. Do not assert the entire message text if the message is only for logging or may change without affecting behavior. When only the error type matters, asserting the exception type is enough.

For APIs or services that return error codes, assert the meaningful code and response payload. For instance, an invalid request might have to return HTTP 400 with error code `INVALID_ADDRESS`. Checking only the status code might miss cases where the system returns the wrong error category; checking every technical field in the payload can make the test brittle. Choose fields that belong to the public contract.

## Asserting Collections and Structured Data

When the result is a list, collection, or object with multiple attributes, decide clearly which ordering, cardinality, and contents belong to the contract.

```java
import java.util.List;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertIterableEquals;

class EligibleProductsTest {
    @Test
    void returnsEligibleProductsInDisplayOrder() {
        List<String> products = List.of("book", "pen", "bag");
        List<String> result = new ProductFilter().eligibleProducts(products);

        assertIterableEquals(List.of("book", "bag"), result);
    }
}
```

`assertIterableEquals` is appropriate when element order is meaningful. If the contract only requires the set of elements without specifying order, compare sets or check membership in an order-independent way. Do not impose ordering in a test if the product does not guarantee it.

For objects with multiple important attributes, JUnit 5 provides `assertAll` to execute a group of assertions and report all failures in the group:

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertAll;
import static org.junit.jupiter.api.Assertions.assertEquals;

class OrderSummaryTest {
    @Test
    void calculatesSummaryForConfirmedOrder() {
        OrderSummary summary = OrderSummary.forConfirmedOrder(
            2, 100_000L, 30_000L
        );

        assertAll("order summary",
            () -> assertEquals(2, summary.itemCount()),
            () -> assertEquals(200_000L, summary.subtotal()),
            () -> assertEquals(30_000L, summary.shippingFee()),
            () -> assertEquals(230_000L, summary.total())
        );
    }
}
```

Group assertions only when they describe the same outcome or contract together. If assertions check independent behaviors, separate them into distinct test methods so each test name states its goal clearly and each TDD cycle stays focused.

## Asserting Interactions When the Interaction Is the Contract

Some meaningful behaviors lie in side effects or interactions with another system: sending notifications, publishing events, calling a payment gateway, or writing data. In those cases, you may need to assert that the required interaction occurred with the right arguments.

For example, if the contract specifies that confirming an order must emit a confirmation event, the test can use a spy or mock at the event boundary to verify that the event was sent exactly once with the corresponding order ID.

However, do not verify every internal method call. Whether a class calls `calculateSubtotal()` before `calculateTax()` may just be an implementation detail. If the final result is correct, that internal ordering does not necessarily need to be locked down. Check interactions when they have independent external significance—for example, not charging a payment twice or publishing an event when an order is confirmed.

Whenever possible, verify state outcomes or events through public interfaces. Mocks are useful at boundaries where side effects are hard to observe directly; fakes or stubs may fit better when supplying stable dependency data. Choose test doubles based on the test goal, avoiding turning the test into a mirror of the implementation.

## Choosing the Right Assertion Granularity

Too few assertions can miss defects; too many or overly detailed assertions make tests hard to maintain. Choose assertion granularity according to the contract:

| Assertion approach | When appropriate | Risk if misused |
|---|---|---|
| Single return value | A clear calculation or decision | May miss important side effects if the behavior has multiple outcomes |
| Public state | Action mutates domain state | May check too many unrelated attributes |
| Specific exception | Contract specifies rejecting input | Asserting internal messages causes brittleness |
| Multiple related assertions | One result has multiple meaningful attributes | Bundling independent behaviors makes diagnosis harder |
| Boundary interaction | Side effect is part of the contract | Verifying internal calls makes refactoring difficult |
| Collection comparison | Collection content or order is behavior to protect | Enforcing order when the contract does not specify it |

A useful rule of thumb is: **assert what the consumer needs to know, at the most stable level possible**. Do not assert every readable value just because the testing tool allows it.

## Recognizing Weak or Misaligned Assertions

A test can pass without proving the required behavior. Common warning signs include:

- **Checking only non-null:** `assertNotNull(result)` does not prove the result has the right content or state. Check meaningful values if that is the goal.
- **Tautological assertions:** `assertTrue(true)` or comparing two identical constants does not test production code.
- **Not asserting any outcome:** calling a method without checking its return value, state, or side effects.
- **Expectations computed with the same logic:** expected and actual results can both be wrong. Define expectations independently.
- **Checking internal details:** tests fail during refactoring even though public behavior has not changed.
- **Checking only an insufficient part:** asserting HTTP 200 without checking the critical data the API must return.
- **Asserting overly fragile details:** checking millisecond-precision timestamps, unguaranteed ordering, or full technical messages makes tests flaky.
- **Test name mismatched with assertion:** the name says "rejects negative orders" while the assertion only checks that an object was created.

When you spot a weak assertion, rewrite the test purpose as a single sentence, identify the observable outcome, and choose an assertion that will fail if that behavior is broken.

## Assertions in the Red–Green–Refactor Cycle

Assertions should be designed right when writing the test in the Red step:

1. **Red:** choose a behavior and expected outcome. Write an assertion that distinguishes the right behavior from the current unsupported state, then run it to confirm it fails for the right reason.
2. **Green:** write the minimal code to change the observed outcome to the expected value. Re-run the test and verify it passes.
3. **Refactor:** improve structure without changing observable outcomes. Re-run the test to verify the contract still holds.
4. **Expand:** add new examples for boundaries, errors, or the next rule; choose assertions matching each new goal.

For example, with the shipping fee policy, the first cycle may assert a fee of 0 at the threshold. The next cycle asserts the standard fee just below the threshold. When adding a negative order case, the appropriate assertion shifts from return-value comparison to exception verification. Each outcome type reflects a distinct objective.

## Assertion Selection Checklist

Before finishing a test, ask yourself:

- [ ] Does the test name clearly state the behavior being protected?
- [ ] Is the asserted outcome something the consumer can observe or part of the contract?
- [ ] Will the assertion fail if the important behavior is implemented incorrectly?
- [ ] Is the expected value determined independently of the logic under test?
- [ ] Do numeric precision, collection ordering, and error details accurately reflect the requirements?
- [ ] Are interactions verified only when the interaction itself is part of the contract?
- [ ] Do grouped assertions check a single behavior, with independent behaviors separated?
- [ ] Does the test avoid unnecessary dependence on internal details?
- [ ] Does the test produce stable, repeatable results?

## Conclusion

Choose assertions based on the test purpose and outcomes observable by consumers: return values, state, persisted data, exceptions, collections, or meaningful interactions. JUnit 5 provides suitable assertions for each outcome type, but the tool does not replace defining the contract. A good assertion must detect incorrect behavior, use an independent expectation, and avoid coupling to implementation details. Selecting the right observable outcome from the Red step gives the team reliable feedback to write code in Green and refactor safely.

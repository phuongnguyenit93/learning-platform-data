# Narrow the Scope of a Test Case When the Next Implementation Step Is Unclear

In Test-Driven Development (TDD), a new test sometimes fails, yet the result does not indicate which part of the code should change. The test case may be describing multiple rules at once, constructing overly complex data, or calling through too many components. When that happens, the next step in **Red** is to narrow the test case's scope to find the smallest unmet behavior.

Narrowing scope means keeping the conditions necessary to reproduce the problem while removing data, operations, and dependencies unrelated to the behavior under investigation. When a test becomes small and specific, we can clearly see which input causes the failure, what result is expected, and which rule must be implemented first.

The goal is not to turn the test green by removing assertions or lowering requirements. The goal is to make the failure signal easier to interpret while preserving the meaning of the oracle. If the expected outcome is unknown because the business rule is still ambiguous, clarify the rule before writing more code.

## When Should Scope Be Narrowed?

A test case usually needs shrinking when one or more of the following signs appear:

- The test name contains multiple behaviors, such as calculating prices, checking stock, charging payment, and sending notifications all together.
- A single test method has many Arrange steps, multiple Act calls, or multiple assertions checking unrelated outcomes.
- On failure, you only know the overall result is wrong without being able to identify which rule caused the discrepancy.
- Setup data contains many fields or records while only a small subset relates to the failure.
- The test calls multiple services, databases, system clocks, or external resources.
- A parameterized test fails on one data row, yet the report does not clearly show which case failed.
- The test fails only when run alongside many other tests or when executed in parallel.
- The test author does not yet know which class, method, or conditional branch to create to make it pass.

A large test is not necessarily wrong. Integration tests and end-to-end tests normally span multiple components because that is their purpose. However, when searching for the next implementation step in TDD, a small test at the right level usually gives faster feedback and isolates causes better.

## Distinguish Narrowing Test Scope from Reducing Requirements

Before editing, identify which parts are necessary conditions to prove the behavior and which parts merely add complexity to the test case.

| Can be shrunk | Must be preserved |
|---|---|
| Number of records, line items, or objects that do not affect the rule under test. | Inputs that trigger the behavior or branch to be verified. |
| Unrelated setup steps, such as sending emails in a fee calculation test. | Business conditions such as threshold values, account status, or access permissions. |
| Real dependencies replaceable with stubs/fakes when the goal is testing a single class's decision. | Input contracts, expected outcomes, and error semantics. |
| Assertions checking details outside the current test case's goal can be split into another test. | Assertions proving the core behavior being described. |
| Data can be replaced with small, clear, easy-to-compute values. | The relationship between inputs and outputs per the confirmed oracle. |

Do not omit boundary cases simply because they make tests harder to read. If a bug only occurs right at the threshold, the threshold value is an essential part of the test case. If the behavior under test is "do not send a payment request when out of stock", the interaction of not calling the payment gateway is part of the contract that must be kept.

## Process for Narrowing Scope in the Red Step

When a test fails and the next step is unclear, proceed step by step:

1. **Re-read the test name and oracle.** Write it as one sentence: under what condition must which component produce what outcome? If you cannot state this clearly, the requirement may not be specific enough yet.
2. **Confirm the failure is reproducible.** Run the failing test by itself. Record input, expected, actual, and error message. Distinguish assertion failures from compilation, setup, or environment errors.
3. **Separate independent behaviors.** If a test case checks multiple rules, create a dedicated test for each rule with an independent outcome.
4. **Shrink the data.** Reduce the number of objects, fields, and setup steps; keep only the minimal data that still reproduces the failure.
5. **Isolate dependencies.** If the target is one class's decision, replace external services with stubs or fakes to control responses.
6. **Keep one behavior and focused assertion.** Ensure the test name, input, and assertion describe the same single rule.
7. **Re-run and check the Red signal.** The test must still fail because the behavior is unimplemented or wrong. If it turns green, check whether shrinking accidentally dropped the fault-inducing condition.
8. **Pick the smallest implementation step.** Once the rule is identified, change just enough code to pass the test, then re-run related tests.

```mermaid
flowchart TD
    A[Test fails, next fix unclear] --> B[Read expected, actual, and oracle]
    B --> C{Failed specifically at assertion?}
    C -->|No| D[Fix discovery, setup, or environment]
    D --> B
    C -->|Yes| E[Split behaviors and shrink data]
    E --> F[Isolate unrelated dependencies]
    F --> G[Re-run smaller test case]
    G --> H{Still reproduces the same failure?}
    H -->|No| I[Restore essential condition]
    I --> E
    H -->|Yes| J[Identify small rule to implement]
    J --> K[Write minimal code for Green]
    K --> L[Refactor and run related tests]
```

## Example: Shrinking an Order Total Calculation Test

Suppose a checkout flow involves many rules: summing line items, applying member discounts, validating promo codes, calculating shipping fees, computing tax, and calling the payment gateway. An end-to-end test might create multiple products, a member account, a promo code, and mock services, then check the final total.

If the total is wrong, there are many possibilities: line-item price wrong, discount wrong, shipping fee wrong, tax wrong, or rules applied in the wrong order. The failure result does not yet point to the next implementation step.

### Overly Broad Test Case

The example below illustrates a test with too many responsibilities:

```java
@Test
void completesCheckoutForMemberUsingPromotion() {
    Cart cart = cartWithThreeProducts();
    Customer member = activeMember();
    Promotion promotion = validPromotion("SAVE10");

    CheckoutResult result = checkoutService.checkout(
            member,
            cart,
            promotion.code()
    );

    assertEquals(270_000, result.subtotal());
    assertEquals(27_000, result.discount());
    assertEquals(30_000, result.shippingFee());
    assertEquals(273_000, result.total());
    assertEquals(PaymentStatus.AUTHORIZED, result.paymentStatus());
    verify(notificationGateway).sendReceipt(member.email(), result);
}
```

When `total` is wrong, you have to trace multiple calculations and interactions. If the current goal is to confirm the minimum threshold for applying a discount, the products, shipping fee, payment, and email all make the test case broader than necessary.

### Identify One Small Rule

Suppose the requirement is confirmed: orders with a subtotal of 200,000 VND or more receive a 10% discount; orders below the threshold receive no discount. We extract this rule into an independent policy and test right at the threshold:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class DiscountPolicyTest {
    private final DiscountPolicy policy = new DiscountPolicy();

    @Test
    void appliesTenPercentAtMinimumSubtotal() {
        assertEquals(20_000, policy.discountFor(200_000));
    }
}
```

Suppose the current code uses the wrong condition:

```java
final class DiscountPolicy {
    int discountFor(int subtotal) {
        if (subtotal <= 200_000) {
            return 0;
        }
        return subtotal / 10;
    }
}
```

The test reports `expected: 20000 but was: 0`. This signal pinpoints the exact comparison condition at the threshold. The smallest Green step is changing `subtotal <= 200_000` to `subtotal < 200_000`:

```java
final class DiscountPolicy {
    int discountFor(int subtotal) {
        if (subtotal < 200_000) {
            return 0;
        }
        return subtotal / 10;
    }
}
```

Once the target test passes, add or run cases right around the threshold to protect both sides:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class DiscountPolicyBoundaryTest {
    private final DiscountPolicy policy = new DiscountPolicy();

    @ParameterizedTest
    @CsvSource({
            "199999, 0",
            "200000, 20000",
            "200001, 20000"
    })
    void calculatesDiscountAtAndAroundMinimum(
            int subtotal,
            int expectedDiscount
    ) {
        assertEquals(expectedDiscount, policy.discountFor(subtotal));
    }
}
```

This example shows that shrinking does not discard the original requirement. We simply isolate one discount calculation rule from the multi-component checkout flow, resolve it with a small Red–Green–Refactor cycle, and can then return to integration tests to confirm the parts collaborate properly.

## Shrink Data While Preserving the Failure

A test case sometimes fails with a large data set. Instead of reading all the data, find the minimal subset that still reproduces the failure.

For example, an order-filtering function fails when processing a list of thousands of items. You can progressively reduce it:

- From thousands of orders down to a few dozen orders.
- From dozens down to two or three relevant orders.
- Drop fields that do not affect the filter condition.
- Replace timestamps, IDs, and amounts with small, easy-to-inspect values.
- Keep ordering, boundary values, or duplicate relationships if those are the cause.

After each reduction step, re-run the test. If the failure disappears, the condition just removed may be part of the root cause; restore it and try removing a different part. For very large data sets, you can split the set into chunks and eliminate unneeded parts iteratively, similar to *delta debugging*. No special tool is required for small cases; the principle is to alter one group of data at a time and check whether the failure persists.

For instance, if a bug only occurs when two orders share the same customer ID, do not shrink the data down to a single order and conclude you have isolated the behavior. The relationship between the two records is an essential condition to preserve. The minimal test case may consist of just those two records.

## Split One Test Case into Small Behaviors

A single test method may assert multiple independent results. When one assertion fails, the remaining assertions can clutter result reading or obscure the next step. Consider splitting by behavior:

```java
@Test
void calculatesOrderSummary() {
    OrderSummary summary = service.summarize(sampleOrder());

    assertEquals(3, summary.itemCount());
    assertEquals(150_000, summary.subtotal());
    assertEquals(30_000, summary.shippingFee());
    assertEquals(180_000, summary.total());
}
```

If the outputs represent rules that can change independently, you can split them:

```java
@Test
void countsOrderItems() {
    assertEquals(3, service.summarize(sampleOrder()).itemCount());
}

@Test
void calculatesOrderSubtotal() {
    assertEquals(150_000, service.summarize(sampleOrder()).subtotal());
}

@Test
void calculatesShippingFeeForOrder() {
    assertEquals(30_000, service.summarize(sampleOrder()).shippingFee());
}
```

If calling `summarize` three times produces the exact same state and is inexpensive, this style is easy to read. If setup is expensive or the results depend on a single operation, you can use a shared immutable fixture or grouped assertions with `assertAll`. Do not mechanically split every assertion into its own test if they genuinely describe one single contract and duplicating setup makes tests harder to maintain.

## Isolate Dependencies to Clarify the Implementation Step

If a test invokes a database, API, system clock, or payment system, the outcome can be influenced by many components. When the target is the logic of the class under test, pass dependencies via constructor or parameters and use test doubles to control responses.

For example, an order service needs to check stock before creating an order:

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
        // Proceed to create order.
    }
}
```

If the goal is to verify the out-of-stock behavior, use a simple stub:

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

This test case does not need to spin up a real inventory store, create products, or make API calls. It focuses on `OrderService`'s decision. Afterward, a separate integration test can confirm the `StockGateway` adapter queries the inventory service properly.

Do not isolate a dependency if the behavior under test lies at that very boundary. If you are testing how a repository converts a query result into `Optional.empty()` or translates a connection failure into an application exception, test the adapter with the real technology or an appropriate integration environment.

## Handle Parameterized Tests When Only One Case Fails

Parameterized tests run one rule across many inputs. When one data row fails, use the input details in the report to reproduce that exact row. Once the cause is found, keep that data row in the parameterized suite if it represents a boundary or equivalence class worth protecting.

Example:

```java
@ParameterizedTest
@CsvSource({
        "199999, 0",
        "200000, 20000",
        "200001, 20000",
        "500000, 50000"
})
void calculatesDiscount(int subtotal, int expected) {
    assertEquals(expected, policy.discountFor(subtotal));
}
```

If only the `200000` row fails, you can run that case in isolation via a temporary test method or the test library's data filtering. Once you understand the bug, put the case back into the shared data set and name the method clearly. Never delete a failing row just to turn the overall report green.

With JUnit 5, you can include the input in the assertion message to make reports easier to read:

```java
assertEquals(
        expected,
        policy.discountFor(subtotal),
        "Incorrect result at subtotal=" + subtotal
);
```

## Choose the Right Test Level

Narrowing scope also means picking the right test level for the question you need to answer:

| Test level | Use when | Appropriate way to narrow |
|---|---|---|
| Unit test | Need to verify a single rule or decision of one component. | Use minimal data and stubs/fakes for dependencies. |
| Integration test | Need to verify two or more components collaborating at a boundary. | Keep the exact adapter and service under test; remove unrelated components. |
| Acceptance/end-to-end | Need to verify a complete business flow from the user's perspective. | Reduce steps and data in the scenario while keeping the real boundaries in scope. |

It is not always right to convert an end-to-end test into a unit test. If the failure relates to serialization, connection configuration, or database transactions, a unit test with mocks cannot prove the real boundary works. You can create a small unit test to clarify logic and keep a separate integration test to protect the integration contract.

## When It Is Already Small Yet the Expected Outcome Is Still Unclear

Sometimes a test case is already small, yet it remains unclear what result to expect. This may be a requirements issue rather than a test-size issue.

For example, a policy stating "promo code is valid until June 30" does not clarify whether the code stays valid throughout June 30 or expires as soon as that day begins. Do not choose an expected value based on the current implementation. Record the question, clarify timezone and cutoff time with the rule owner, and only then finalize the oracle.

Signs that requirements need clarification:

- Two interpretations are both plausible yet produce different outcomes.
- Specifications, examples, and current behavior contradict each other.
- Units, precision, timing of application, or rule precedence are unclear.
- What must happen when a dependency is unavailable is undefined.
- The test passes only when expected values are arbitrarily adjusted.

While waiting for clarification, write tests for the already-clear parts of the contract and mark the remaining part as pending decision. Do not let a guessed assertion become an implicit system rule.

## Ways Shrinking Destroys Test Value

- **Deleting a failing assertion:** the test may turn green, but the behavior needing protection is gone. Keep core assertions and investigate the root cause.
- **Changing expected to match actual:** only update when the oracle or requirement has changed and been confirmed.
- **Dropping boundary values:** bugs often hide in comparison operators or state transition moments. Keep values that trigger boundaries.
- **Replacing real dependencies in integration tests:** can eliminate the exact boundary you need to verify. Use test doubles at the unit level and keep integration tests separate.
- **Shrinking data until the bug stops reproducing:** change one part at a time and re-run after each step; restore essential conditions when the error disappears.
- **Bundling multiple behaviors back into one test:** makes reports hard to diagnose. Keep independent behaviors as separate cases when doing so improves readability.
- **Crafting tests just to make existing code pass:** tests must originate from expected behavior, not from accidental outcomes of the implementation.
- **Mistaking setup errors for Red:** compilation, discovery, or connection errors do not prove product behavior is missing. Fix run conditions before evaluating assertions.

## Checklist Before Moving from Red to Green

- [ ] I can describe the test case with one clear behavior and expected outcome.
- [ ] The oracle comes from confirmed requirements, business rules, or authoritative sources.
- [ ] I ran the test in isolation and confirmed it fails on the relevant assertion.
- [ ] Input data has been reduced to the minimum that still reproduces the failure.
- [ ] Dependencies outside the target scope have been appropriately isolated.
- [ ] I know which small condition or branch needs to change for the test to pass.
- [ ] I did not drop assertions or boundary cases just to turn the test green.
- [ ] Independent behaviors have been split into separate tests or have a clear reason to stay grouped.

When the next implementation step is unclear, return to the test case and clarify each part: oracle, inputs, behavior, dependencies, and assertions. A small test case that still reproduces the exact failure points to the rule needing implementation, keeps the Green step properly scoped, and creates a foundation for safe refactoring.

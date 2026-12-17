# Keeping One Behavior Clear Even When Multiple Related Assertions Are Needed

A good test case focuses on one observable behavior. That does not mean each test is allowed only a single assertion. One business behavior can produce several related outcomes: a confirmed order has an order ID, a status, an item count, a total amount, and a currency. Checking those properties together can help the test express a complete, single contract.

What needs to stay clear is the **scope of the behavior that the test is protecting**. Multiple assertions verifying one business outcome usually form an easy-to-understand test. Multiple assertions checking unrelated scenarios or rules can make a test hard to read, hard to diagnose, and brittle when things change.

With JUnit 5, the `assertAll` method lets you group related assertions. When one assertion fails, JUnit still executes the remaining assertions in the group and reports the failures together. This lesson presents how to choose test scope, organize multiple assertions, and decide when to split a test into smaller tests.

## 1. One Behavior Does Not Mean One Assertion

Distinguish between two concepts:

- **Behavior:** what the system commits to doing under a specific condition.
- **Assertion:** a check used to verify one part of that commitment.

For example: "When payment succeeds, the system returns an accurate order confirmation." This is one behavior. To verify an accurate confirmation, the test may need to check the order ID, status, total amount, and item count. These assertions together describe one business outcome.

Conversely, "payment succeeds" and "card is declined" are two different scenarios. They have different input conditions and expected outcomes, so they generally belong in two separate tests.

| Question | Decision Guidance |
|---|---|
| Do the assertions together describe one outcome or contract? | Can be kept together in one test |
| Do they use the same condition and one main action? | Can be grouped if the outcomes are related |
| Does one assertion failing render the remaining assertions meaningless? | Consider splitting or reordering |
| Do the assertions belong to different scenarios? | Split into separate tests |
| Can the test name clearly describe everything being verified? | If not, the scope may be too broad |

The goal is that a test can be explained in one short sentence. If you need multiple unrelated sentences to explain what a test does, consider splitting the test.

## 2. Starting from the Arrange–Act–Assert Structure

Arrange–Act–Assert (AAA) gives a test a clear sequence:

1. **Arrange:** prepare the required conditions, data, and dependencies.
2. **Act:** perform one main action that the test intends to verify.
3. **Assert:** verify the observable outcome.

For example, a customer checks out a valid cart. The behavior to protect is that the service returns a confirmation accurately describing the accepted order:

~~~java
import static org.junit.jupiter.api.Assertions.assertAll;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

import org.junit.jupiter.api.Test;

class CheckoutServiceTest {
    @Test
    void successfulCheckoutReturnsCompleteConfirmation() {
        // Arrange
        Cart cart = CartTestData.withTwoItemsTotaling(25_000L);
        CheckoutService service = new CheckoutService(
            new ApprovedPaymentGateway(),
            new FixedOrderIdGenerator("order-42")
        );

        // Act
        OrderConfirmation confirmation = service.checkout(cart);

        // Assert
        assertNotNull(confirmation);
        assertAll(
            "confirmation for a successful checkout",
            () -> assertEquals("order-42", confirmation.orderId()),
            () -> assertEquals(OrderStatus.CONFIRMED, confirmation.status()),
            () -> assertEquals(2, confirmation.itemCount()),
            () -> assertEquals(25_000L, confirmation.totalInCents()),
            () -> assertEquals("VND", confirmation.currency())
        );
    }
}
~~~

`CartTestData`, `ApprovedPaymentGateway`, `FixedOrderIdGenerator`, `CheckoutService`, and `OrderConfirmation` represent application components; names and constructors should be adapted to the actual project. The fixed order ID generator makes the test result repeatable. The key point of the example is that the test prepares one cart, performs one checkout, and verifies multiple attributes of the same confirmation.

Order ID, status, item count, total, and currency are not five independent behaviors. They are attributes that make up the outcome of one behavior: an accurate confirmation for a successful checkout. Putting them in the same test helps readers see the full contract of that outcome.

`assertNotNull` is placed before `assertAll` because the assertions inside need to access `confirmation`. If the confirmation object is null, the test stops at that foundational failure instead of generating multiple unhelpful property-access errors.

## 3. Using assertAll in JUnit 5

Normally, sequentially called assertions stop the test immediately at the first failing assertion:

~~~java
assertEquals("order-42", confirmation.orderId());
assertEquals(OrderStatus.CONFIRMED, confirmation.status());
assertEquals(25_000L, confirmation.totalInCents());
~~~

This style is completely valid and appropriate when a later assertion depends on a previous result or when you want to stop immediately on the first error. However, if the properties are independent and describe the same outcome, `assertAll` collects all discrepancies in a single run:

~~~java
assertAll(
    "order confirmation",
    () -> assertEquals("order-42", confirmation.orderId()),
    () -> assertEquals(OrderStatus.CONFIRMED, confirmation.status()),
    () -> assertEquals(25_000L, confirmation.totalInCents())
);
~~~

Each lambda is an `Executable` that JUnit runs. If one assertion fails, JUnit records that failure and continues with the remaining lambdas. After running the entire group, JUnit reports an aggregated error so developers see every attribute that is wrong.

### Grouping Assertions by Meaningful Section

When a result has multiple groups of properties, you can nest `assertAll` for structured reporting:

~~~java
assertAll(
    "order confirmation",
    () -> assertAll(
        "identity and state",
        () -> assertEquals("order-42", confirmation.orderId()),
        () -> assertEquals(OrderStatus.CONFIRMED, confirmation.status())
    ),
    () -> assertAll(
        "order summary",
        () -> assertEquals(2, confirmation.itemCount()),
        () -> assertEquals(25_000L, confirmation.totalInCents()),
        () -> assertEquals("VND", confirmation.currency())
    )
);
~~~

Nested groups make the error message show which part of the confirmation is incorrect. There is no need to create many levels of grouping if they do not make the result easier to understand.

### When Should assertAll Be Used?

`assertAll` is especially useful when:

- Multiple independent properties of the same result object need to be verified.
- An API response has multiple fields belonging to a single contract.
- A business state has several related conditions that must all hold true.
- Developers will save time by seeing all discrepancies in a single run.

`assertAll` does not need to be used for every test. For a simple result, a single clear assertion is usually easier to read. For a chain of checks where a later step depends on an earlier one, fail-fast can be more appropriate.

## 4. Keeping Assertions Independent and Meaningful

An effective group of assertions should have the following characteristics:

1. Each assertion checks a nameable property or condition.
2. The assertions belong to the same behavior or contract.
3. One assertion failing does not make the other assertions meaningless.
4. Assertions do not mutate state when executed.
5. Expected results come from clear requirements or test data.

Good example:

~~~java
assertAll(
    "saved customer profile",
    () -> assertEquals("customer-7", profile.id()),
    () -> assertEquals("An", profile.firstName()),
    () -> assertEquals("Nguyen", profile.lastName()),
    () -> assertEquals("an@example.test", profile.email())
);
~~~

The assertions together verify that a customer profile was saved accurately. If the email is wrong, the other identifying attributes can still be checked and reported.

Example to reconsider:

~~~java
assertAll(
    () -> assertEquals("customer-7", profile.id()),
    () -> assertEquals(0, inventory.availableQuantity("item-1")),
    () -> assertEquals("SENT", emailGateway.lastMessageStatus()),
    () -> assertEquals(200, unrelatedHealthEndpoint.statusCode())
);
~~~

These assertions belong to different components and behaviors. One test may be checking too many responsibilities at once. When it fails, it is hard to know whether the reader should investigate profile saving, inventory updates, email sending, or the health endpoint. Split into tests per contract or per behavior, unless the explicit goal is to verify an end-to-end flow that encompasses all of those effects.

## 5. When Should a Test Be Split into Multiple Tests?

A test should be split when verification parts can fail independently for different reasons and do not together describe one behavior.

For example, a checkout test class might have:

~~~java
@Test
void successfulCheckoutReturnsConfirmedOrder() {
    // One behavior: payment is approved and returns an order confirmation.
}

@Test
void declinedPaymentDoesNotConfirmOrder() {
    // Another behavior: payment is declined.
}

@Test
void invalidCartIsRejectedBeforePayment() {
    // Another behavior: the cart is invalid.
}
~~~

Do not put all three scenarios into one test just because they all relate to checkout. They have distinct conditions, outcomes, and failure causes. Splitting tests ensures reports pinpoint exactly which scenario is broken.

Signs that splitting is needed include:

- The test has multiple Act steps for different business actions.
- The test name needs multiple "and" clauses to describe unrelated outcomes.
- The test fails frequently in a part unrelated to what is being changed.
- Data preparation for the assertions diverges so much that multiple separate scenarios must be created.
- One assertion can only run after a conditional branch of another assertion executes.
- One test must verify multiple independent states across multiple components.

However, do not mechanically split every assertion into its own test. If five assertions verify five fields of a single response, creating five nearly identical tests duplicates Arrange and Act while losing the holistic view of the contract.

## 6. Assertions for Outcomes and Side Effects

A behavior can include both a return value and a meaningful side effect. For example, when a valid order is paid, the service returns a confirmation and sends a payment capture request. If sending exactly one request is part of the business contract, the test can check both:

~~~java
import java.util.List;

@Test
void successfulCheckoutReturnsConfirmationAndRequestsPaymentOnce() {
    Cart cart = CartTestData.withTwoItemsTotaling(25_000L);
    RecordingPaymentGateway gateway = new RecordingPaymentGateway();
    CheckoutService service = new CheckoutService(gateway);

    OrderConfirmation confirmation = service.checkout(cart);

    List<PaymentRequest> requests = gateway.paymentRequests();
    assertEquals(1, requests.size());
    PaymentRequest paymentRequest = requests.get(0);

    assertAll(
        "successful checkout",
        () -> assertEquals(OrderStatus.CONFIRMED, confirmation.status()),
        () -> assertEquals(25_000L, confirmation.totalInCents()),
        () -> assertEquals(25_000L, paymentRequest.amountInCents())
    );
}
~~~

This example uses a fake or recording test double to capture the received request. Verifying that one payment request was sent is meaningful because it shows the system performed the required external effect.

If a test has to verify dozens of internal calls like getters, setters, or the call order of private methods, that may indicate the test is coupled to the implementation. Verify interactions only when they are part of the contract being protected.

Additionally, do not use `assertAll` to group actions that mutate the system. The lambdas in the group should perform assertions on already-produced results. Execute the main action once in Act and then inspect the post-action state.

## 7. Verifying Exceptions with Multiple Related Assertions

An error behavior may also need multiple assertions. For instance, suppose the application defines `InvalidSubtotalException`, a subclass of `IllegalArgumentException` with a `code()` method. When a negative subtotal is passed to the shipping policy, the system must reject it with the right exception type and error code:

~~~java
import static org.junit.jupiter.api.Assertions.assertAll;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

@Test
void negativeSubtotalIsRejectedWithActionableError() {
    InvalidSubtotalException exception = assertThrows(
        InvalidSubtotalException.class,
        () -> policy.feeFor(-1L)
    );

    assertAll(
        "invalid subtotal error",
        () -> assertEquals(
            "subtotal must not be negative",
            exception.getMessage()
        ),
        () -> assertEquals("INVALID_SUBTOTAL", exception.code())
    );
}
~~~

`assertThrows` already verifies the exception type and returns the exception object for further checks. The subsequent assertions together describe the error contract: the message and error code help callers understand the cause. If the system does not specify an error code, check the message only when it is a stable part of the contract.

Do not assert the entire stack trace or volatile internal wording if callers do not rely on them. Checking a stable error code or exception type is usually more resilient.

## 8. Naming Tests and Assertions for Readability

The test name should describe the condition and main behavior, while the `assertAll` group name can describe the part of the outcome being verified:

~~~java
@Test
void successfulCheckoutReturnsCompleteConfirmation() {
    // Arrange
    // Act

    assertAll(
        "confirmation for a successful checkout",
        // assertions
    );
}
~~~

Useful guidelines:

- Use test names like `successfulCheckoutReturnsCompleteConfirmation`.
- Name groups after the object or outcome, e.g., `order identity`, `payment summary`.
- Use explicit expected values; avoid computing expected values with the exact same formula as production code.
- Keep important input data right inside the test or in clearly named fixtures.
- Do not put implementation details into the test name if they are not the behavior being protected.

If a test has multiple assertions, readers should see the connection between them right from the test name and group names.

## 9. Avoiding Hard-to-Maintain Uses of Multiple Assertions

**Grouping unrelated assertions.** Using `assertAll` does not turn different behaviors into one behavior. A group should contain only checks that share the same condition and business outcome.

**Duplicate assertions.** Checking the same value multiple times through different expressions makes tests longer without increasing confidence. Each assertion should add new information.

**Checking too many details.** An object may have many internal fields outside the public contract. Choose the properties that callers need to rely on.

**Computing expected values with the same logic as production.** If the test calls an expected-value helper with the exact same formula as production, both can share the same bug. Prefer concrete expected values or an independent data source.

**Using `assertAll` when assertions depend on each other.** If a later step needs a safe result from an earlier step, use a regular assertion first or split the test. For example, verify the object is not null before accessing its properties.

**Using multiple unrelated Act steps in the same test.** A test should have one main action. If you need to verify multiple states after that action, use multiple assertions; if you need to execute multiple scenarios, split the test.

## 10. Process for Deciding the Number of Assertions

When writing a test in TDD, follow these steps:

1. Write the behavior to protect in one sentence: "When ..., the system ...".
2. Prepare one condition and one dataset for that behavior.
3. Perform one main action.
4. List the meaningful properties or effects that prove the behavior occurred.
5. Group assertions if they together describe one outcome and are independent of each other.
6. Split the test if any part checks a different scenario, condition, or rule.
7. Run the test and read the full failure message to identify discrepancies.
8. When refactoring tests, preserve the meaning of the assertions and rerun the tests.

Decision diagram:

~~~text
Assertions in the same test
          |
          v
Same behavior or contract?
       /       \
     Yes        No
      |          |
      v          v
Same observable  Split into
outcome?         separate tests
  /      \
Yes       No
 |         |
 v         v
Can group  Consider splitting
with       the test or redefining
assertAll  the behavior
~~~

## 11. Self-Check List

- [ ] The test name describes an observable behavior.
- [ ] The test has one clear condition and one main action.
- [ ] Every assertion contributes to verifying the same behavior or contract.
- [ ] Assertions are independent and safe to execute inside `assertAll`.
- [ ] Cases belonging to other scenarios are split into separate tests.
- [ ] Assertions check meaningful outcomes without locking onto internal details.
- [ ] Expected data is explicit and does not duplicate production logic.
- [ ] Assertion groups have names that make failure messages easy to read.
- [ ] Related tests still pass after refactoring.

A test may need multiple assertions to fully describe one behavior. When assertions verify the same business outcome, grouping them makes the test clearer and failure reports more useful. When they belong to different scenarios or responsibilities, split the test. This organization keeps each test focused on an understandable goal while still checking everything callers need to rely on.
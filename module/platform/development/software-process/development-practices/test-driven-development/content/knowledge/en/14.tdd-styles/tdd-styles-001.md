# Distinguishing State Verification from Interaction Verification

When writing tests, you need to decide what proves that behavior is correct: **the state or result after an operation**, or **the interactions an object performs with its collaborators**. These two approaches are commonly called state verification and interaction verification.

State verification checks what is observable after the behavior completes, such as an order's status, a balance, a return value, or a saved record. Interaction verification checks that a meaningful call occurred, with the right arguments and number of invocations, such as sending a payment request or publishing a notification. In Test-Driven Development (TDD), understanding the difference helps you choose the right assertions, use test doubles intentionally, and avoid coupling tests too tightly to implementation details.

## 1. What is state verification?

State verification focuses on the observable result of an object after performing a behavior. The test sets up an initial state, invokes the behavior, and compares the final state against the requirement.

For example, when confirming an order, what matters may be that the status transitions from `DRAFT` to `CONFIRMED` and the total amount remains unchanged. The test does not need to know how many internal methods the object calls to perform that transition.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class OrderStateTest {
    @Test
    void confirmingDraftOrderChangesItsState() {
        Order order = Order.draft("ORDER-42", 30_000L);

        order.confirm();

        assertEquals(OrderStatus.CONFIRMED, order.status());
        assertEquals(30_000L, order.total());
    }
}
```

This example assumes a domain model with an `Order.draft` factory, and `confirm`, `status`, and `total` methods. The assertions check the observable contract: the order has been confirmed and the total is preserved. If the team changes the internal implementation while keeping both outcomes true, the test continues to pass.

Forms of state that can be verified include:

- The return value of a function or service.
- The current state of an entity or aggregate.
- Property values after an update.
- Collection contents, balances, totals, or calculated results.
- Data read back from a repository or database in an integration test.
- Exceptions or error results returned according to the contract.

State verification usually fits domain logic, calculations, and objects with clear state. It helps tests express what the caller cares about rather than how the object performs its work.

## 2. What is interaction verification?

Interaction verification checks how the object under test collaborates with another component. A test can verify that:

- A method was called or was not called.
- The call received the right arguments.
- The call happened the exact number of times expected.
- Calls occurred in a specific order if that order is part of the contract.
- A message or request was sent across the boundary under test.

For example, when checking out an order, a business requirement may specify that the system sends the exact order ID and amount to the payment gateway. You can use a mock to verify that the request is sent:

```java
import static org.mockito.Mockito.verify;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceInteractionTest {
    @Mock
    PaymentGateway paymentGateway;

    @Mock
    OrderRepository orderRepository;

    @Mock
    ReceiptSender receiptSender;

    @InjectMocks
    CheckoutService checkoutService;

    @Test
    void sendsTheCorrectPaymentRequest() {
        Order order = Order.confirmed("ORDER-42", 30_000L);

        checkoutService.checkout(order);

        verify(paymentGateway).charge("ORDER-42", 30_000L);
    }
}
```

This is an illustrative example using Mockito with JUnit Jupiter. `@Mock` creates mocks for the dependencies, `@InjectMocks` creates the service and injects the mocks into it, and `verify` checks the invocation. The project needs the `mockito-junit-jupiter` dependency in test scope with a version compatible with the Mockito version in use. If not using annotations, you can create mocks with `Mockito.mock(...)` and instantiate the service directly.

This test confirms that `CheckoutService` sent a payment request with the right order ID and amount. It does not prove that the real payment gateway actually charged the card, because a mock only records calls. Verifying real communication requires integration tests with an appropriate adapter or sandbox environment.

## 3. Comparing the two verification approaches

| Aspect | State verification | Interaction verification |
|---|---|---|
| Core question | After the behavior, what is the result or state? | Whom did the object collaborate with and how? |
| What is observed | Return values, entities, collections, stored data | Calls, arguments, invocation counts, and call order |
| Common checks | `assertEquals`, `assertTrue`, `assertThrows`, and other assertions | Mockito `verify`, `never`, `times`, `InOrder` |
| Common test doubles | Can use fakes or stubs to supply inputs | Usually uses mocks to record invocations |
| Best suited for | Domain rules, calculations, state transitions | Side effects, port communication, outbound messages and commands |
| Risk if misused | Checking only part of the outcome and missing required side effects | Locking tests to implementation details and causing brittle tests |

The two approaches are not mutually exclusive. A single behavior may require both a correct final state and that an important interaction occurred. What to avoid is verifying every internal call when the contract only cares about the outcome.

## 4. When should you prefer state verification?

Prefer state verification when the outcome of the behavior can be observed directly and fully represents the requirement.

Suitable situations:

- An entity transitions state according to business rules.
- A function computes fees, taxes, discounts, or totals.
- An aggregate updates properties consistently.
- A service returns a result that the caller consumes.
- A repository can be checked by reading data back in an integration test.

For example, with a rule that a balance cannot go negative, the test should verify the balance after withdrawal and the account state when the request is rejected:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class AccountStateTest {
    @Test
    void rejectedWithdrawalLeavesBalanceUnchanged() {
        Account account = new Account("ACC-7", 5_000L);

        assertThrows(
            InsufficientFundsException.class,
            () -> account.withdraw(6_000L)
        );

        assertEquals(5_000L, account.balance());
    }
}
```

The test verifies an important postcondition: an invalid withdrawal does not modify the balance. There is no need to mock an internal method such as `validateBalance` or check how many times a getter was called.

## 5. When should you use interaction verification?

Interaction verification is useful when a call across a boundary is part of the requirement and cannot be inferred fully from the final state alone.

Examples:

- Sending a request to a payment gateway with the exact amount and reference ID.
- Publishing an event after an order is confirmed.
- Not sending an email or message when a business operation is rejected.
- Calling a shipping service once with the right address and package.
- Recording a mandatory audit entry.
- Performing no write operations when the validation step fails.

Suppose a requirement states: if payment is declined, the order remains in `CONFIRMED` status, the paid status is not saved, and no receipt is sent. A test can combine state verification and interaction verification:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutFailureTest {
    @Mock
    PaymentGateway paymentGateway;

    @Mock
    OrderRepository orderRepository;

    @Mock
    ReceiptSender receiptSender;

    @InjectMocks
    CheckoutService checkoutService;

    @Test
    void rejectedPaymentDoesNotMarkOrderPaidOrSendReceipt() {
        Order order = Order.confirmed("ORDER-42", 30_000L);
        doThrow(new PaymentDeclinedException())
            .when(paymentGateway).charge("ORDER-42", 30_000L);

        assertThrows(
            PaymentDeclinedException.class,
            () -> checkoutService.checkout(order)
        );

        assertEquals(OrderStatus.CONFIRMED, order.status());
        verify(orderRepository, never()).save(order);
        verify(receiptSender, never()).send("ORDER-42");
    }
}
```

The assertion verifies that the order status remains `CONFIRMED`. The `verify(..., never())` checks confirm that the two forbidden side effects did not happen. The two kinds of checks protect different aspects of the same requirement.

Note: this example assumes `CheckoutService.checkout` only saves and sends the receipt after `PaymentGateway.charge` completes successfully. Method names and types are illustrative; your project should adapt them to its actual API.

## 6. Verifying invocation counts, arguments, and order

When verifying interactions, check only the details that genuinely matter to the contract.

### Invocation counts

Mockito provides ways to check how many times a method is called:

```java
verify(paymentGateway).charge("ORDER-42", 30_000L); // exactly once
verify(receiptSender, never()).send("ORDER-42");    // zero times
verify(auditLog, times(2)).record("PAYMENT_RETRY"); // exactly twice
```

`verify(mock).method(...)` checks for a single invocation by default. Only use `times(n)` when the invocation count is specified or carries business meaning, such as retrying at most twice.

### Arguments

Check exact arguments when the values passed across a boundary are part of the contract. For complex arguments, `ArgumentCaptor` can help inspect their contents:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;

import org.mockito.ArgumentCaptor;

ArgumentCaptor<PaymentRequest> captor =
    ArgumentCaptor.forClass(PaymentRequest.class);

verify(paymentGateway).charge(captor.capture());

PaymentRequest request = captor.getValue();
assertEquals("ORDER-42", request.orderId());
assertEquals(30_000L, request.amount());
```

A captor fits well when you need to inspect multiple properties of the object being sent. If `PaymentRequest` defines `equals` over the full contract, comparing expected and actual directly may be simpler.

### Call order

Only verify order when order changes meaning or is a mandatory requirement. For example, the system must confirm that payment succeeded before publishing the `OrderPaid` event:

```java
import static org.mockito.Mockito.inOrder;

import org.mockito.InOrder;

InOrder order = inOrder(paymentGateway, eventPublisher);
order.verify(paymentGateway).charge("ORDER-42", 30_000L);
order.verify(eventPublisher).publish(new OrderPaid("ORDER-42"));
```

If the contract only requires both actions to happen without specifying order, verify each call separately. Adding unnecessary ordering constraints causes tests to fail when the implementation switches to another still-valid sequence.

## 7. Avoiding interaction overspecification

A test can become brittle if it verifies every internal call instead of meaningful outcomes. For instance, if `CheckoutService` calls `calculateTotal`, `formatOrderId`, `loadCustomerName`, and `validateAddress`, verifying each of those calls individually rarely protects the user's contract.

Signs of overspecification:

- Tests verify internal getters or helpers even when the final outcome already expresses the full behavior.
- Tests enforce call order that is not specified.
- Tests use `verifyNoMoreInteractions` on every mock, causing an unrelated auxiliary interaction to fail the test.
- Changing the implementation while preserving behavior forces updates to many tests.
- Stateful domain objects are mocked instead of using simple real objects.

`verifyNoMoreInteractions` can be useful when a contract genuinely forbids any other interaction, but it should not be used by default on every mock. A good test protects important behavior and allows internal refactoring without pointless assertion updates.

## 8. Choosing the right test double

State verification and interaction verification often use test doubles differently:

| Test double | Characteristics | Common usage |
|---|---|---|
| Dummy | Object passed in but never used in the test scenario | Filling a required parameter that is irrelevant to the behavior. |
| Stub | Returns fixed data or canned results | Producing responses from a payment gateway or inventory service. |
| Fake | Simplified working implementation | In-memory repository for checking state or business rules. |
| Mock | Records and allows verification of interactions | Confirming payment commands, event publishing, or suppressed notifications. |
| Spy | Wraps or observes a real object | Observing interactions when necessary, though it can couple tests more tightly. |

Not every test double is a mock. Stubs primarily control scenario inputs; mocks primarily help verify collaborative behavior. A fake object can let you verify state after an operation without verifying internal calls.

Prefer real objects for small domain logic, value objects, and easy-to-construct data structures. Use fakes when you need a simplified implementation of a data boundary. Use mocks when interacting with a dependency is an essential part of the requirement.

## 9. State verification and interaction verification in TDD styles

Two styles are commonly referenced:

- **Classical TDD (Detroit/Chicago style):** Typically prefers real objects and verifies observable state or results. Test doubles are used selectively, usually to replace external dependencies.
- **Mockist TDD (London style):** Typically uses mocks to check how an object collaborates with other objects, evolving design across interaction boundaries.

These are practical tendencies, not two absolute rules. A team may use state verification for entities and domain logic, while using interaction verification at payment gateway, message broker, or notification service boundaries. Choose verification based on contract and risk, not on style labels.

## 10. Verification selection matrix

| Scenario | Preferred verification | Reason |
|---|---|---|
| Function calculating total amount | State/result | The return value expresses the rule directly. |
| Entity transitioning from `DRAFT` to `CONFIRMED` | State | The new state is the business outcome. |
| Service sending a payment request with the exact amount | Interaction | The call across the payment gateway is the contract to verify. |
| Failed payment must keep order `CONFIRMED` and send no receipt | Combination of both | Need to check both state and absence of side effects. |
| Repository saving and reading data accurately with a real database | State via integration test | Need to verify data is actually written and read. |
| Service calling an internal helper | Usually no interaction verification needed | This is usually an implementation detail. |
| Publishing an event after payment, order specified | Interaction and order | Sequencing is part of the contract. |

## 11. Workflow for writing tests in TDD

1. **Read the requirement:** Identify observable outcomes, state that must change, and mandatory or forbidden side effects.
2. **Choose the boundary:** Determine which object should be tested directly and which dependencies are out of scope.
3. **Choose the verification approach:** Use state verification if state fully expresses the requirement; use interaction verification if collaborative calls are the contract; combine when needed.
4. **Write a small test:** Prepare isolated data, invoke one behavior, and add only necessary assertions.
5. **Observe Red:** Confirm the test fails because the behavior is missing, not because of bad configuration or fixtures.
6. **Implement Green:** Write just enough code to satisfy the contract.
7. **Refactor:** Improve the design and keep tests focused on meaningful behavior.
8. **Add integration tests:** When real adapters or services must be verified, use an appropriate integration environment; mocks do not prove real integration works.

## 12. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Checking only mock calls | Calls may be right while the final state is wrong | Add state assertions when state belongs to the contract. |
| Checking only state | Missing required or forbidden side effects | Verify interactions at meaningful boundaries. |
| Mocking every object | Tests become hard to read and tightly coupled to internal structure | Use real objects for domain logic; mock external dependencies when needed. |
| Verifying every call | Harmless refactoring breaks tests | Only verify interactions with business or architectural meaning. |
| Verifying arbitrary call order | Tests restrict valid implementations | Only use `InOrder` when order is part of the contract. |
| Thinking mocks prove real services work | Missing network, serialization, configuration, or contract bugs | Add integration tests or contract tests. |
| Using `verifyNoMoreInteractions` by default | Tests become overly sensitive to auxiliary interactions | Only use when you genuinely must guarantee no other interactions occur. |

## 13. Practice exercise

An `OrderService` confirms an order, saves the order, and publishes an `OrderConfirmed` event. The requirements specify:

- An empty order cannot be confirmed.
- A valid order transitions to `CONFIRMED`.
- The confirmed order is saved once.
- The event is published exactly once after saving succeeds.
- If saving fails, no event is published and the order status must be handled according to the agreed policy.

Carry out the following:

1. Write state verification tests for confirming an empty order and a valid order.
2. Use mocks for the repository and event publisher to verify the save and event publication calls.
3. Write a test for when the repository throws an error; verify that the event is not published.
4. Only verify the save-then-publish order if that order belongs to the contract.
5. Try changing the internal structure while preserving behavior. Observe which tests stay stable and which depend too heavily on the implementation.
6. Propose an integration test to verify that a real event is published or written to a test broker.

After finishing, note clearly which assertions check state, which check interactions, and why each assertion is necessary to protect the requirement.

## Conclusion

State verification answers the question "after the behavior, what is true?", whereas interaction verification answers "how did the object collaborate?". Use state verification for outcomes and domain rules; use interaction verification for side effects and boundary contracts; combine them when requirements demand both. In TDD, choosing the right verification keeps tests both protective of critical behavior and flexible enough to refactor without being tied to implementation details.

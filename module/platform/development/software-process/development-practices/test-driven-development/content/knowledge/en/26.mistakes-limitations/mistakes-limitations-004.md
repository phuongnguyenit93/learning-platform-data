# Overusing Mocks and Verifying Interactions Outside the Contract

Mocks help isolate a component from dependencies, provide deterministic responses, and observe certain calls. However, if every object is mocked or every internal call is verified, tests can become brittle: a refactoring change that does not alter behavior still causes many tests to fail. When that happens, the team ends up updating tests to match code structure instead of using tests to protect what the product promises.

In Test-Driven Development (TDD), tests should describe behavior meaningful to the caller or collaborating systems. An interaction only needs to be verified when it is part of the contract: for example, the payment gateway must receive the right amount, a notification must be published after an order is confirmed, or an operation must not be executed twice. Internal helper calls, getters, mappers, or incidental call order usually do not belong to that contract.

This lesson helps recognize mock overuse, distinguish state verification from behavior verification, select the right test double, and write JUnit 5/Mockito tests focused on the contract. The goal is to keep tests sensitive enough to business bugs while still allowing implementation changes.

## 1. Which Contract Should a Test Protect?

A reliable test begins with the question: what can the caller observe and rely upon?

The contract may include:

- Returned results, such as total amount, status, or a list of data.
- Persisted state, such as an order transitioning to `CONFIRMED`.
- External side effects, such as a payment request or a published event.
- Rejection conditions, such as an invalid order not being charged.
- Call-count constraints, such as a payment request being sent only once.
- Required ordering between effects, if that order has business or protocol significance.

The contract usually does not include:

- Which `private` method is called.
- How many times a helper is called if the count does not affect the outcome.
- In what order a getter or mapper is called.
- Which intermediate objects are instantiated.
- Whether a class uses composition or inheritance.
- How an operation is internally split into smaller calls.

For instance, the requirement "a valid order is confirmed and the total is calculated accurately" does not automatically mean the test must verify `cart.getItems()`, `item.getPrice()`, `mapper.toEntity()`, and `repository.save()` in sequence. Those calls are implementation details. The test should inspect the order state or published outcome.

Conversely, if the requirement specifies "do not send a charge request when inventory is insufficient", verifying that the payment gateway is not called is part of the contract because it protects an important external side effect.

## 2. Distinguishing State Verification and Interaction Verification

There are two common ways to verify behavior:

**State verification** observes the result or state after an operation. For example: the order has `CONFIRMED` status, remaining inventory is 3 items, or the total is 23,500 VND.

**Behavior verification** observes how a collaborating object is called. For example: the payment gateway receives a request for 23,500 VND, or the publisher emits an `OrderConfirmed` event.

| Question | Usually Appropriate Verification |
|---|---|
| What is the total after discount? | State verification |
| Has the order transitioned to confirmed status? | State verification |
| Was a payment request sent with the exact amount? | Behavior verification |
| Did an invalid order avoid triggering a charge? | Behavior verification |
| Was an internal mapper called exactly once? | Only verify if the call count is an observable contract |
| Did the repository save the right final state? | State verification, often via a real repository or fake |

Prefer state verification when the outcome can be observed directly and stably. Use behavior verification when a side effect or communication is what needs protection and cannot be reliably inferred from final state.

The two approaches are not mutually exclusive. A test can check the order state while also verifying that a payment request was sent exactly once. Each assertion should answer a clear part of the contract.

## 3. Signs of Mock Overuse

A test may be over-mocking when:

- Almost every dependency is replaced with a mock, including value objects, collections, or simple domain classes.
- The Arrange section is several times longer than Act and Assert because of configuring numerous calls.
- The test verifies getters, setters, or helpers unobservable by the caller.
- The test checks internal call order even when order has no business meaning.
- Refactoring that renames or extracts methods breaks tests even though results do not change.
- The test uses `verifyNoMoreInteractions` on multiple mocks and repeatedly fails when implementation adds a harmless call.
- A test requires deep multi-layer object mocking just to set up data.
- Tests pass even though real collaborator implementations could be broken because all collaborators were replaced.

Over-mocking creates two problems. First, tests lock tightly onto the current structure. Second, tests reconstruct collaborator behavior through mock configuration, so they may fail to check how real components cooperate.

Having many mocks does not automatically make a test wrong. A component can genuinely have multiple external boundaries. What needs evaluation is whether each mock represents a dependency that needs control or exists merely to serve the current implementation.

## 4. Example of a Brittle Test Verifying Internal Details

Suppose `CheckoutService` calculates the order total, saves the order, and calls a payment gateway. A test overly coupled to the implementation might look like this:

~~~java
@Test
void checkoutUsesEveryInternalCollaboratorInExpectedOrder() {
    when(cart.getItems()).thenReturn(List.of(item));
    when(item.getQuantity()).thenReturn(2);
    when(item.getUnitPrice()).thenReturn(10_000L);
    when(discountPolicy.discountFor(20_000L)).thenReturn(1_000L);
    when(orderMapper.toEntity(cart, 19_000L)).thenReturn(order);
    when(orderRepository.save(order)).thenReturn(order);

    service.checkout(cart);

    InOrder orderOfCalls = inOrder(
        cart, item, discountPolicy, orderMapper, orderRepository
    );
    orderOfCalls.verify(cart).getItems();
    orderOfCalls.verify(item).getQuantity();
    orderOfCalls.verify(item).getUnitPrice();
    orderOfCalls.verify(discountPolicy).discountFor(20_000L);
    orderOfCalls.verify(orderMapper).toEntity(cart, 19_000L);
    orderOfCalls.verify(orderRepository).save(order);
}
~~~

This illustrative snippet can fail if the team:

- Computes the subtotal via an aggregate method on `Cart` instead of calling getters per item.
- Moves the discount calculation into another policy.
- Instantiates `Order` directly instead of using a mapper.
- Saves the order before performing a pure calculation with no side effects.
- Changes data organization while still producing the same result.

If the contract only requires saving an order with a total of 19,000 VND, assertions on every getter and mapper order do not help protect the contract. They only describe the code's current execution path.

A better test can use real domain objects and a fake repository to observe persisted state:

~~~java
final class InMemoryOrderRepository implements OrderRepository {
    private final List<Order> saved = new ArrayList<>();

    @Override
    public Order save(Order order) {
        saved.add(order);
        return order;
    }

    List<Order> savedOrders() {
        return List.copyOf(saved);
    }
}

@Test
void storesOrderWithDiscountedTotal() {
    InMemoryOrderRepository repository = new InMemoryOrderRepository();
    CheckoutService service = new CheckoutService(
        repository,
        new PercentageDiscountPolicy(5)
    );
    Cart cart = Cart.of(new LineItem("P-1", 2, 10_000L));

    service.checkout(cart);

    assertEquals(1, repository.savedOrders().size());
    assertEquals(19_000L, repository.savedOrders().get(0).totalInCents());
}
~~~

The example assumes the corresponding domain types and constructors already exist. The fake repository stores real state in memory; the test checks the number of saved orders and the total amount. It does not need to know in what order the service calls getters or mappers.

## 5. When Does an Interaction Truly Belong to the Contract?

An interaction should be verified when it has meaning independent of the implementation and can be observed by users, external systems, or operations.

Cases that typically need verification:

**Costly or irreversible effects.** For example, charging money, issuing an invoice, sending a notification, or sending a device control command.

**Must not happen under a specific condition.** For example, an invalid cart must not trigger calling the payment gateway.

**Execution count matters.** For example, do not charge twice for the same confirmation.

**Outgoing payload is part of the contract.** For example, amount, transaction ID, correlation ID, or event type must be accurate.

**Ordering is mandatory.** For example, authorization must be checked before performing a sensitive action, or state must be persisted before publishing an event according to the chosen consistency contract.

Cases that typically do not need `verify`:

- A getter called to read data.
- A helper called exactly once.
- A mapper method called before or after a pure method.
- Which factory creates an internal object.
- How many times a cache is read if outcome and performance are not part of the test's contract.

If it is unclear whether an interaction belongs to the contract, rewrite the requirement as a sentence with subject and effect: "When X happens, the system must/must not send Y." If you cannot state a business or communication reason for the assertion, it may be an implementation detail.

## 6. Example of Reasonable Mocking: Verifying a Payment Request

Suppose upon successful checkout, the application must send the exact amount to `PaymentGateway` and send it only once. This is an external effect that can create real transactions, so interaction verification makes sense.

Port:

~~~java
public interface PaymentGateway {
    PaymentResult charge(PaymentRequest request);
}

public record PaymentRequest(String orderId, long amountInCents) {}

public record PaymentResult(String transactionId) {}
~~~

Test using Mockito:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class PaymentCheckoutTest {
    @Mock
    private PaymentGateway gateway;

    @InjectMocks
    private PaymentCheckoutService service;

    @Test
    void chargesTheConfirmedOrderAmountExactlyOnce() {
        when(gateway.charge(any(PaymentRequest.class)))
            .thenReturn(new PaymentResult("txn-42"));

        service.payFor(orderWithIdAndTotal("order-7", 23_500L));

        ArgumentCaptor<PaymentRequest> request =
            ArgumentCaptor.forClass(PaymentRequest.class);
        verify(gateway, times(1)).charge(request.capture());

        assertEquals("order-7", request.getValue().orderId());
        assertEquals(23_500L, request.getValue().amountInCents());
    }
}
~~~

The test does not verify getters on `Order`, how the service constructs `PaymentRequest`, or the order of helpers. It checks three contract items: the gateway is called once, for the right order, and with the right amount.

An additional test can protect the rejection condition:

~~~java
@Test
void doesNotChargeWhenOrderIsNotPayable() {
    assertThrows(
        OrderNotPayableException.class,
        () -> service.payFor(cancelledOrder())
    );

    verifyNoInteractions(gateway);
}
~~~

Here `verifyNoInteractions` is meaningful because any payment call is a forbidden effect when the order is cancelled. If the mock is also used for another independent interaction in the same test, verify specifically that the payment method is not called rather than forbidding all interactions.

## 7. Avoid Verifying All Interactions After an Important Assertion

Mockito provides `verifyNoMoreInteractions`, but it should not be added out of habit to every test.

For example:

~~~java
verify(gateway).charge(request);
verifyNoMoreInteractions(gateway);
~~~

The second assertion requires no other calls on the mock. If the implementation adds a status query or records a metric that does not affect the payment contract, the test can fail even when business behavior remains correct.

Only use `verifyNoMoreInteractions` when the contract genuinely requires the mock to receive no further interactions, such as an adapter allowed to send only one command to a device in a specific safety scenario. In most tests, verifying important calls is enough.

Similarly, `verify(mock, times(1))` can often be shortened to `verify(mock)` since Mockito verifies once by default. Use `times(1)` when it clarifies a count requirement or when comparing different call counts.

Do not verify every interaction on all mocks in a test just to make sure "nothing extra happens." Focus on effects that the contract requires or forbids.

## 8. Do Not Check Call Order If Order Has No Meaning

`InOrder` is useful when sequence is part of the contract. For example, an adapter must validate a token before sending a sensitive command, or the system must record an event before publishing it across an external boundary under the chosen consistency policy.

However, if ordering only reflects how the code was written, verifying it makes the test brittle:

~~~java
InOrder order = inOrder(repository, mapper);
order.verify(mapper).toEntity(command);
order.verify(repository).save(any(Order.class));
~~~

If the contract only requires saving the right order, the test can verify the persisted object rather than locking onto mapper-then-repository ordering. If the mapper is a pure transformation, changing where the mapper is called creates no observable difference.

Before using `InOrder`, answer:

- Is this order required by business or protocol rules?
- What bug, side effect, or risk could reversing the order cause?
- Can the final outcome be verified instead of internal sequence?

If you cannot state a consequence of reversing the order, do not lock the test to that order.

## 9. Choose the Right Type of Test Double

A mock is not the default choice for every dependency. Choose test doubles by purpose:

| Type | Use When | Example |
|---|---|---|
| Real object | Cheap, deterministic, and without side effects | Value objects, pure policies, collections |
| Dummy | Only needed as a parameter to satisfy signature; test does not use it | Context unread in the branch under test |
| Stub | Predefined responses are needed | Gateway returning an approved payment |
| Fake | Simple working stateful implementation is needed | In-memory repository |
| Spy | Need to observe a real object while keeping most real behavior | Tracking a collection or lightweight adapter |
| Mock | Need to verify a meaningful interaction | Gateway receiving the right payment request |

A mock configured with `thenReturn` is often being used as a stub. When a test uses `verify` to check calls, it is using a mock for behavior verification. A test double's role is defined by the test's objective, not merely the library class name.

### Why Should Value Objects Usually Be Real Objects?

Value objects like `Money`, `Address`, `DateRange`, or `OrderLine` are usually small, make no network calls, and have clear rules. Mocking them can bypass the exact logic the test needs to trust.

For instance, instead of mocking `Money` to return 10,000 when `amount()` is called, construct a real `Money` and inspect the outcome. Real objects make tests easier to read and reflect actual calculations better.

## 10. Use Fakes to Reduce Mocks and Verify State

If you need to verify what data a repository persisted, an in-memory fake is often more natural than a mock with many stubs and captors:

~~~java
final class InMemoryOrderRepository implements OrderRepository {
    private final Map<String, Order> orders = new HashMap<>();

    @Override
    public Order save(Order order) {
        orders.put(order.id(), order);
        return order;
    }

    @Override
    public Optional<Order> findById(String id) {
        return Optional.ofNullable(orders.get(id));
    }
}
~~~

The test can call the service and then read back the state:

~~~java
@Test
void savesOrderWithConfirmedStatus() {
    InMemoryOrderRepository repository = new InMemoryOrderRepository();
    OrderService service = new OrderService(repository);

    service.confirm(orderDraft("order-7"));

    Order saved = repository.findById("order-7").orElseThrow();
    assertEquals(OrderStatus.CONFIRMED, saved.status());
}
~~~

Fakes help test service behavior via state. However, fakes do not prove that real database SQL, transactions, or mappings work properly. Those require dedicated integration tests against the corresponding database management system.

## 11. When Many Mocks Signal That Design Needs Review

A test having to create six or seven mocks to verify a simple operation can indicate that the object under test has too many responsibilities or unclear dependency boundaries.

Consider:

- Is the class orchestrating too many rules?
- Can related operations be grouped into a meaningful service or port?
- Are dependencies exposed merely to test an internal detail?
- Can real domain objects be constructed instead of mocks?
- Is one operation simultaneously calculating, persisting, notifying, and formatting data?
- Can the use case be split into steps with clearer contracts?

Do not create an interface for every class just to make mocking easier. Abstractions should reflect a meaningful boundary, such as a payment gateway, data repository, or system clock. A pure calculation class can usually be instantiated directly in tests.

If excessive mocking signals a complex design, write behavioral tests first and then refactor structure to reduce dependencies. Do not add more wrapper classes just to make tests pass.

## 12. TDD Helps Limit Interactions from the Start

When starting Red, describe the behavior in one sentence:

"When an order is confirmed, the system sends exactly one charge request for the order total."

From this sentence, identify:

- Which result or state needs to be checked?
- Are there any external side effects to verify?
- Which call counts and arguments belong to the contract?
- Which calls are merely implementation?

Then execute Red–Green–Refactor:

### Red — Write Assertions for the Contract

Write a test checking that the payment request happens exactly once with the accurate amount. Do not add `verify` for every getter or helper.

### Green — Minimal Implementation

Inject `PaymentGateway` via constructor, build `PaymentRequest` from order data, and call the gateway. Use a stub to control the response.

### Refactor — Remove Unnecessary Dependencies

If the test needs many mocks for pure objects, replace them with real objects. If `verify` checks internal ordering, remove it or convert it to a state assertion if order does not belong to the contract. Keep the `verify` protecting the payment side effect.

After refactoring, the test must still catch meaningful bugs: not calling the gateway, calling twice, sending the wrong amount, or charging an order not allowed to be paid.

## 13. Evaluating an Interaction Assertion

Before adding `verify`, check the assertion against these questions:

| Question | If the Answer Is "No" |
|---|---|
| Is the interaction observable by users, external systems, or operations? | It may be an implementation detail |
| Does the contract specify the outgoing data? | Checking the final outcome may suffice |
| Does the call count affect cost, state, or correctness? | No need to lock the call count |
| Does changing the order have consequences? | No need to use `InOrder` |
| Can state or result be checked more clearly? | Prefer state assertions |
| Does the mock represent a real boundary? | Consider a real object or fake |

A good interaction assertion can explain its business reason. For instance: "verify `charge` is called once because sending twice can double-charge the customer." A reason like "verify `repository.save` is called because the service currently calls it" is insufficient if the contract only cares about persisted state.

## 14. Handling Test Failures After Refactoring

When a mock-using test fails after refactoring, classify the change:

| Change | How to Evaluate |
|---|---|
| Business outcome changed unintentionally | Test is right to catch regression; fix the code |
| External effect skipped or sent wrongly | Keep the interaction test and fix the code |
| Call count changed while contract stayed the same | Assertion may be too tight; consider removing count verification |
| Internal order changed while outcome remained identical | Consider removing `InOrder` |
| Getter or mapper replaced by another calculation | Test should check result instead of calls |
| Mock setup hard to configure after splitting classes | Re-evaluate boundaries and use real objects/fakes where suitable |

Do not delete a test just because it gets in the way during refactoring. Determine whether the test protects the contract or the implementation. If it protects the contract, fix the code to satisfy it. If it locks onto internal details, update the test to reflect public behavior.

## 15. Common Mistakes

**Mocking every dependency out of habit.** Pure objects, value objects, and collections can usually be real. Mocking them lengthens tests and bypasses real behavior.

**Verifying every call.** Verifying getters, helpers, and mappers outside the contract makes tests brittle. Only check meaningful interactions.

**Using `verifyNoMoreInteractions` in every test.** This locks the mock to the current call list and can make harmless refactorings break tests.

**Using `InOrder` without an ordering requirement.** Internal call order can change without affecting behavior. Only verify order when it has real consequences.

**Mocking the object under test.** The test may only verify mock setup instead of real logic. Keep the SUT as a real implementation.

**Using a mock repository to verify every persistence detail.** If the goal is post-operation state, an in-memory fake or a real repository in an integration test may be more suitable.

**Ignoring critical interactions due to over-focusing on state.** A test checking only that the order became `CONFIRMED` can miss the gateway being called twice. When an external effect is part of the contract, verify it.

**Creating meaningless abstractions just to mock.** Interfaces should represent stable boundaries or roles, not a mirror of every class.

## 16. Practical Workflow

When writing or refactoring tests with mocks:

1. State the behavior to protect in caller or business terms.
2. List observable results, states, and external effects.
3. Classify each dependency: pure object, in-memory state, external system, or hard-to-control resource.
4. Use real objects for value objects and pure logic where appropriate.
5. Use stubs to control responses, fakes to check state, and mocks to verify contract interactions.
6. Write tests with Arrange–Act–Assert and one primary action.
7. Only verify data, counts, or order when specified by the contract.
8. Run tests before and after refactoring to confirm behavior is unchanged.
9. When a test fails, distinguish real regressions from implementation-coupled assertions.
10. Remove mock configurations and assertions that no longer serve the contract.

## 17. Self-Check List

- [ ] Each test describes an observable behavior.
- [ ] I know why each mock needs to exist.
- [ ] The SUT is the real implementation, not a mock of itself.
- [ ] Value objects, collections, and pure logic are created as real objects when appropriate.
- [ ] Stubs, fakes, spies, and mocks are chosen for clear purposes.
- [ ] State assertions are preferred when outcomes can be checked directly.
- [ ] Important external interactions are verified with appropriate arguments.
- [ ] Call counts are only checked when meaningful to the contract.
- [ ] Call order is only verified when reversing order has consequences.
- [ ] `verifyNoMoreInteractions` is not used as a default rule.
- [ ] Tests do not check getters, helpers, or mappers merely because current implementation calls them.
- [ ] Fakes or integration tests are used when real persisted state needs verification.
- [ ] Internal refactoring does not break tests if public behavior remains preserved.

Mocks are useful tools when they represent a boundary needing control or an interaction needing protection. Overusing mocks and verifying non-contract calls causes tests to describe implementation rather than behavior. Starting from caller-observable outcomes, using real objects or fakes for pure logic, and verifying only meaningful interactions will keep tests resilient across refactorings while still catching critical bugs.

# Distinguishing Behavior Verification from Locking Down Internal Interaction Chains

Testing is part of loosely coupled design. A good test suite allows internal implementation changes while still catching breakages in the behavior consumers rely on. Conversely, tests that lock down the exact call order of internal helpers, mappers, or repositories can fail after a refactoring even when the outcome observed by users has not changed.

What needs verification is the **behavioral contract at meaningful boundaries**: which inputs are accepted, which outputs are returned, which state is persisted, which external effects must occur, and which errors are published. Internal interaction chains should become part of a test only when that order or call count is genuinely a contract commitment, such as recording payment before issuing confirmation.

This lesson distinguishes state/output-based testing from interaction-based testing, identifies signs of brittle tests, and guides the use of fakes, mocks, contract tests, and integration tests to verify behavior without turning internal structure into an accidental contract.

## 1. Observable Behavior vs. Implementation Details

Consider an order checkout use case. Consumers care that:

- A valid order that is paid results in PAID.
- The order is saved with the appropriate status and payment reference.
- A payment request is sent with the right amount and idempotency key.
- If payment is declined, the order is not marked as paid.
- Provider errors are translated into results or errors according to the application contract.

Consumers generally do not care whether:

- The service calls helper `normalizeAmount` before or after `buildCommand`.
- A mapper is called once or the domain object builds the persistence model itself.
- One private method is split into two private methods.
- The repository executes one SQL query or several statements.
- A coordinator class uses an `if` statement or an internal strategy.

Two implementations can produce the same observable behavior:

~~~mermaid
flowchart LR
    A[Checkout Use Case]
    A --> B1[Implementation A]
    A --> B2[Implementation B]
    B1 --> C[Same public result and side effects]
    B2 --> C
~~~

If tests describe only behavior at the boundary, both implementations pass. If tests assert every private helper call or the call order of internal collaborators, one of the two approaches may be flagged as wrong even though the contract holds.

A helpful question when writing assertions is: **If I refactor the internal classes while keeping the committed results and side effects unchanged, should this test still pass?** If the answer is no, the test may depend on implementation details.

## 2. State-Based, Output-Based, and Interaction-Based Testing

Three approaches are commonly combined:

### State-based testing

The test performs an action and checks the observable state of the object or system:

- The order is saved in the PAID status.
- The balance is updated accurately.
- A record is created with valid data.
- An expired subscription no longer has access.

### Output-based testing

The test checks the return value or public response:

- The use-case result contains the right OrderId and status.
- The API returns the status code and response body per the contract.
- A calculation returns the right total and currency unit.
- An error is translated into the published application error type.

### Interaction-based testing

The test checks whether a collaborator was called with specific data or a specific number of times:

- The payment port receives the right OrderId, amount, and idempotency key.
- The notification port is asked to send a notification after the order is confirmed.
- The repository is called to save necessary changes.
- An operation is not called when a business condition is not met.

| Testing approach | Main question | Typical assertion |
| --- | --- | --- |
| State-based | Is the final state right? | Read back the aggregate or projection |
| Output-based | What result did the consumer receive? | Compare result, response, or error |
| Interaction-based | What did the system ask a collaborator to do? | Verify calls at a port |

No single approach fits every test. State and output testing usually suit verifying business rules and outcomes. Interaction testing is useful when an external side effect is part of the contract or when outcomes cannot be observed through local state. What to avoid is verifying every internal call simply because the test framework allows it.

## 3. Example: Verifying Checkout Use-Case Behavior

Suppose an application has one use case and two outbound ports:

~~~java
public interface PaymentPort {
    PaymentOutcome charge(
            OrderId orderId,
            Money amount,
            IdempotencyKey key
    );
}

public interface OrderRepository {
    void save(Order order);
    Optional<Order> findById(OrderId id);
}

public interface CheckoutUseCase {
    CheckoutResult checkout(
            Order order,
            IdempotencyKey key
    );
}
~~~

The implementation can coordinate the ports:

~~~java
public final class CheckoutService implements CheckoutUseCase {
    private final PaymentPort payments;
    private final OrderRepository orders;

    public CheckoutService(
            PaymentPort payments,
            OrderRepository orders
    ) {
        this.payments = payments;
        this.orders = orders;
    }

    @Override
    public CheckoutResult checkout(
            Order order,
            IdempotencyKey key
    ) {
        PaymentOutcome outcome = payments.charge(
                order.id(),
                order.total(),
                key
        );

        if (outcome instanceof PaymentApproved approved) {
            Order paidOrder = order.markPaid(approved.reference());
            orders.save(paidOrder);
            return CheckoutResult.paid(
                    paidOrder.id(),
                    approved.reference()
            );
        }

        return CheckoutResult.declined(order.id());
    }
}
~~~

A test focused on outputs and state can use fakes:

~~~java
@Test
void approvedPaymentMarksAndStoresOrderAsPaid() {
    Order order = anUnpaidOrder();
    IdempotencyKey key = IdempotencyKey.of("checkout-2048");

    FakePaymentPort payments = new FakePaymentPort(
            PaymentOutcome.approved(
                    PaymentReference.of("pay-771")
            )
    );
    InMemoryOrderRepository orders = new InMemoryOrderRepository();
    CheckoutUseCase checkout = new CheckoutService(payments, orders);

    CheckoutResult result = checkout.checkout(order, key);

    assertEquals(CheckoutStatus.PAID, result.status());
    assertEquals(
            OrderStatus.PAID,
            orders.findById(order.id()).orElseThrow().status()
    );
    assertEquals(
            PaymentReference.of("pay-771"),
            orders.findById(order.id()).orElseThrow().paymentReference()
    );
}
~~~

The test does not care how many private methods or mappers the service uses. It verifies the use-case outcome and state through the test repository. If the implementation switches to a different domain method or adds a helper, the test can remain unchanged.

A separate test checks the interaction contract with the payment provider:

~~~java
@Test
void checkoutRequestsChargeWithOrderAmountAndStableKey() {
    Order order = anUnpaidOrder();
    IdempotencyKey key = IdempotencyKey.of("checkout-2048");
    FakePaymentPort payments = new FakePaymentPort(
            PaymentOutcome.declined()
    );
    CheckoutUseCase checkout = new CheckoutService(
            payments,
            new InMemoryOrderRepository()
    );

    checkout.checkout(order, key);

    assertEquals(1, payments.requests().size());
    PaymentRequest request = payments.requests().get(0);
    assertEquals(order.id(), request.orderId());
    assertEquals(order.total(), request.amount());
    assertEquals(key, request.idempotencyKey());
}
~~~

Here the call count and parameters are meaningful: the same payment intent must use the same idempotency key, and one checkout must not accidentally charge twice. The test still checks the public port of the application service rather than locking down the call order of internal helpers.

## 4. Brittle Tests When Locking Down Internal Interaction Chains

A test might use Mockito to assert the order of every collaborator:

~~~java
@Test
void checkoutCallsEveryInternalCollaboratorInExactOrder() {
    InOrder order = inOrder(validator, mapper, repository, auditLogger);

    service.checkout(command);

    order.verify(validator).validate(command);
    order.verify(mapper).toDomain(command);
    order.verify(repository).save(any(Order.class));
    order.verify(auditLogger).record(any(AuditEntry.class));
    verifyNoMoreInteractions(validator, mapper, repository, auditLogger);
}
~~~

This test can fail if:

- Validation moves into the command constructor.
- The mapper is replaced by a factory or domain method.
- Auditing is recorded via an event handler after the transaction.
- The repository saves once instead of twice.
- A helper is merged or split.

These changes can preserve the external contract. The test is describing how the current implementation is written rather than what consumers need.

### Why Does verifyNoMoreInteractions Often Make Tests Brittle?

`verifyNoMoreInteractions` can be useful when an unexpected call is a genuine bug, but applying it indiscriminately makes every new call a reason for tests to fail. Adding metrics, tracing, auditing, or internal caching can break tests without changing business behavior.

Verify only what is meaningful:

- A payment must not be sent twice for the same key.
- A success notification is not sent when payment is declined.
- The order is not recorded as paid if the provider returns declined.
- An event must be emitted after changes have committed if that order is part of the contract.

There is no need to verify internal helpers or collaborators that have no independent meaning to consumers.

## 5. When Is Interaction Order Part of the Contract?

Not every ordering assertion is wrong. Certain sequences are correctness conditions of the system:

- Authorization must be checked before performing a protected action.
- Data must be committed before acknowledging (ACK) a message.
- An `OrderPaid` event is emitted only after payment status is durably saved.
- Inventory reservation must be held before confirming the order if the business requires preventing overselling.
- Inbox markers must be written and state updated within the same transaction.

In these cases, tests can verify ordering or atomicity at the appropriate boundary. However, verify **causal relationships and observable commitments**, not every intermediate technical step.

For example, instead of checking `mapper -> repository -> logger -> metrics` in exact order, you can verify:

- When the transaction commits successfully, the event is published.
- When the transaction rolls back, no success event is published.
- When payment is declined, there is no `PAID` status and no success receipt.

Integration-level tests can verify transaction/outbox together. Application tests can verify use-case outcomes. Each test should verify the boundary it owns.

## 6. Focus on Ports Rather Than Internal Classes

In a Ports and Adapters architecture, the application core collaborates with ports. Tests should prioritize port contracts and use-case behavior:

~~~mermaid
flowchart TB
    T[Behavior Test]
    T --> U[Use Case]
    U --> P1[Payment Port]
    U --> P2[Order Repository Port]
    P1 -. "Fake / Contract Test" .-> A1[Payment Adapter]
    P2 -. "Fake / Contract Test" .-> A2[Database Adapter]
~~~

Use-case tests can use fakes for ports. Adapter tests confirm that concrete implementations obey the port. Integration tests verify real components working together.

If application tests must mock `OrderMapper`, `OrderValidator`, `OrderFactory`, `OrderAssembler`, and other classes even though they are not external boundaries, abstractions may be over-fragmented or tests are testing implementation rather than behavior.

This does not mean all internal logic must live in one huge class. Splitting classes can still improve cohesion and readability. Simply avoid letting internal structure dictate all assertions of external tests.

## 7. Choosing Test Doubles by Purpose

Common test doubles:

| Type | Role | When useful |
| --- | --- | --- |
| Dummy | Passed in but never used | Satisfying required parameters in a test |
| Stub | Returns predefined results | Testing logic branches based on collaborator outcomes |
| Fake | Simple implementation working for real within test scope | In-memory repository, fake clock, fake gateway |
| Spy | Records usage for later assertions | Verifying meaningful call counts or arguments |
| Mock | Defines interaction expectations and fails if unmet | Boundaries with external side effects or critical call protocols |

Names may vary across frameworks and literature. Choose based on the goal:

- Use stubs to control input outcomes to a use case.
- Use fakes to verify state across a contract with a lightweight implementation.
- Use spies when observing a specific effect is needed.
- Use mocks when interaction is the contract to verify.

Do not use a mock merely because a dependency is injected. If a collaborator is a pure function, simple object, or easily built fake, using a real implementation makes tests more readable and less coupled to structure.

## 8. Example of an Overly Interaction-Focused Test and How to Fix It

Suppose an order-pricing service. Brittle test:

~~~java
verify(discountPolicy).loadFor(customerId);
verify(priceCalculator).calculate(lines);
verify(taxCalculator).calculate(subtotal);
verify(orderFactory).create(customerId, lines, total);
verify(repository).save(any(Order.class));
verifyNoMoreInteractions(
        discountPolicy,
        priceCalculator,
        taxCalculator,
        orderFactory,
        repository
);
~~~

This test forces the service to call these exact five collaborators in its current way. If pricing and tax calculation are merged into one domain policy, or the repository takes a command instead of an entity, the test fails even though the calculated total and saved order remain correct.

Behavior-focused test:

~~~java
@Test
void orderUsesApplicableDiscountAndStoresCorrectTotal() {
    Customer customer = aCustomerEligibleForDiscount();
    List<OrderLine> lines = orderLinesWithSubtotal(Money.vnd(200_000));
    InMemoryOrderRepository repository = new InMemoryOrderRepository();

    OrderPricingService service = new OrderPricingService(
            aTenPercentDiscountPolicy(),
            aTenPercentTaxPolicy(),
            repository
    );

    OrderResult result = service.place(customer, lines);

    assertEquals(Money.vnd(198_000), result.total());
    Order saved = repository.findById(result.orderId()).orElseThrow();
    assertEquals(Money.vnd(198_000), saved.total());
}
~~~

The numbers in the test follow the example rule: a 10% discount from 200,000 leaves 180,000, then adding 10% tax yields 198,000. The test verifies the rule and the final state. How the implementation computes discount and tax can change as long as the contract outcome stays the same.

If applying discount before tax is a business rule, have a dedicated domain test verifying that calculation. There is no need for the application service test to verify calling two specific collaborators in exact internal order if the domain policy already owns the rule.

## 9. Testing Errors and Failure Branches

Behavior tests must also cover failure outcomes. For example, with payment:

~~~java
@Test
void declinedPaymentDoesNotMarkOrderAsPaid() {
    Order order = anUnpaidOrder();
    InMemoryOrderRepository orders = new InMemoryOrderRepository();
    FakePaymentPort payments = new FakePaymentPort(
            PaymentOutcome.declined()
    );
    CheckoutUseCase checkout = new CheckoutService(payments, orders);

    CheckoutResult result = checkout.checkout(
            order,
            IdempotencyKey.of("checkout-2048")
    );

    assertEquals(CheckoutStatus.DECLINED, result.status());
    assertTrue(orders.findById(order.id()).isEmpty());
}
~~~

If the application always saves unpaid orders too, the final assertion should reflect the real contract—for example, that the order exists in `PAYMENT_DECLINED` status rather than having no record. Tests must reflect the chosen business policy, not treat an illustrative example as a default rule.

An interaction test can verify that a success email is not sent when payment is declined:

~~~java
verify(notificationPort, never()).sendPaymentReceipt(any());
~~~

This is a meaningful assertion because a receipt is an external side effect and sending it erroneously misleads users. It does not lock down an internal helper chain.

## 10. Contract Tests for Ports and Adapters

Testing a use case with fakes proves application logic works under the contract the fake provides. However, a fake can diverge from the real implementation. Contract tests verify that multiple implementations obey the same behavior.

For example, `OrderRepository` can have a contract test suite:

~~~java
abstract class OrderRepositoryContract {
    protected abstract OrderRepository repository();

    @Test
    void savedOrderCanBeLoadedById() {
        OrderRepository repository = repository();
        Order order = anUnpaidOrder();

        repository.save(order);

        assertEquals(
                order,
                repository.findById(order.id()).orElseThrow()
        );
    }

    @Test
    void savingSameOrderUpdatesItsStoredState() {
        OrderRepository repository = repository();
        Order order = anUnpaidOrder();
        repository.save(order);
        Order paid = order.markPaid(
                PaymentReference.of("pay-771")
        );

        repository.save(paid);

        assertEquals(
                OrderStatus.PAID,
                repository.findById(order.id()).orElseThrow().status()
        );
    }
}
~~~

Concrete test suites can extend the contract test and supply an in-memory or database repository. The same set of behaviors then runs across multiple adapters.

Contract tests do not replace integration tests. Database adapters still need checks for mapping, transactions, constraints, queries, and configuration against a suitable database. The goal is separating contract verification from infrastructure details.

## 11. Testing Adapters and Side Effects at the Boundary

Adapters are where internal contracts translate to external technologies. Adapter tests should verify:

- Does the outgoing request have the right schema, headers, authentication, and idempotency key?
- Is the provider response mapped properly to internal types?
- How are timeouts, 429, 5xx, and business errors classified?
- Are SDK or HTTP client retries within configured limits?
- Are transactions or serialization handled per the contract?

A mock server or test container can help test adapters against real protocols without verifying private method call chains. For instance, an HTTP adapter test can verify that an actual request is sent to the right endpoint and the provider response is converted accurately.

For side effects, identify the point of observation:

- Event written to the outbox.
- Email requested via the notification port.
- Payment provider receives a request with a stable key.
- Broker receives an event matching the published schema.

Tests should check that exact point. There is no need to verify every method inside the adapter unless it forms a separate contract.

## 12. Avoiding Tests Coupled to Meaningless Ordering

Several patterns tend to create overly rigid tests:

### Verifying Every Call in Order

Using `InOrder` across all collaborators ties tests to how code is currently organized. Use it only when ordering has business or protocol significance.

### Verifying Helper Call Counts

A helper might be called once, multiple times, or cached without changing the outcome. Verify call counts only when execution count creates an observable difference, such as not charging twice.

### Verifying Non-Contract Internal Arguments

An intermediate object can be renamed or restructured. Assertions should focus on values received by public ports or outcomes seen by consumers.

### Using VerifyNoMoreInteractions on Every Mock

This makes adding logging, metrics, tracing, or caching a test-breaking change. Use it when asserting the absence of a specific side effect, such as not sending a receipt when payment is declined.

### Testing Private Methods via Reflection

Private methods are not consumer APIs. If logic is important enough to test independently, consider whether it belongs in a distinct policy or collaborator with a clear responsibility. Otherwise, test through the class's public behavior.

## 13. Readable Tests Typically Have Few Internal Details

A good test tells a clear story:

1. Given an initial state.
2. Perform a consumer action.
3. Observe a meaningful result or state.
4. Check necessary external side effects.

For example:

~~~java
@Test
void successfulCheckoutStoresPaidOrderAndReturnsReceiptReference() {
    // Arrange
    Order order = anUnpaidOrder();
    FakePaymentPort payments = approvedPayment("pay-771");
    InMemoryOrderRepository orders = new InMemoryOrderRepository();
    CheckoutUseCase checkout = new CheckoutService(payments, orders);

    // Act
    CheckoutResult result = checkout.checkout(
            order,
            IdempotencyKey.of("checkout-2048")
    );

    // Assert
    assertEquals(CheckoutStatus.PAID, result.status());
    assertEquals(
            OrderStatus.PAID,
            orders.findById(order.id()).orElseThrow().status()
    );
    assertEquals(
            PaymentReference.of("pay-771"),
            result.paymentReference()
    );
}
~~~

The test reads like an example of the contract. When a failure occurs, the test name and assertions pinpoint the broken behavior. If understanding a test requires many mocks, many verifies, and a long call sequence, examine whether the test describes an overly deep technical scenario.

## 14. When Are Interaction Tests Especially Useful?

Interaction tests fit well when:

- An external side effect must happen exactly once.
- A collaborator must receive specific data per the contract.
- An operation must not happen on an error branch.
- A message or command must be emitted after a condition has committed.
- A resource must be released or cancelled.
- A protocol requires a specific order, such as begin/commit or acquire/release.

Interaction tests are less suitable when:

- You only want to verify a readable business outcome.
- The collaborator is a pure helper inside the same implementation.
- Call count does not affect outcomes or external effects.
- Call order merely reflects the service's current structure.
- Mocks replace so many components that the test runs almost no real logic.

A practical rule: **verify interactions at the boundary where the effect becomes observable; verify outcomes where the business owns the result.**

## 15. Balancing State and Interaction Tests in a Test Suite

A test suite can have multiple layers:

| Test layer | Focus | Typical test doubles |
| --- | --- | --- |
| Domain unit tests | Invariants, rules, and state transitions | Few or no doubles |
| Application behavior tests | Use-case outcomes and port collaboration | Stubs, fakes |
| Interaction tests at ports | Arguments, call counts, and external effects | Mocks, spies |
| Contract tests | Behavior every adapter must preserve | Real implementations or fakes |
| Adapter integration tests | Protocol, mapping, transactions, and technical errors | Mock servers, containers |
| End-to-end tests | Behavior across major boundaries | Integrated system |

You do not need to repeat every assertion at every layer. Domain tests verify detailed rules; application tests verify use cases; adapter tests verify technology translation; end-to-end tests cover only critical flows to keep costs controlled.

## 16. Common Mistakes

| Mistake | Consequence | How to fix |
| --- | --- | --- |
| Verifying every helper call in order | Tests fail on behavior-preserving refactorings | Verify outcomes and boundary contracts |
| Mocking every dependency | Tests only verify how mocks are called, verifying little real logic | Use fakes or lightweight real implementations where appropriate |
| Overusing verifyNoMoreInteractions | Adding metrics or helpers breaks tests | Only forbid interactions that cause wrong side effects |
| Testing private methods via reflection | Tests tightly coupled to class structure | Test through public behavior or extract a meaningful policy |
| Skipping verification of critical side effects | Could send wrong payments, events, or emails | Interaction tests at external ports |
| Checking calls without checking outcomes | Collaborators are called while business logic is still wrong | Assert both outcomes and state |
| Using fakes that violate the real contract | Unit tests pass while real adapters fail | Run contract tests on adapters |
| Asserting order of every operation | Tests enforce non-business ordering | Only assert causally significant ordering |
| Over-testing at the end-to-end layer | Slow suites and hard-to-diagnose failures | Layer unit, application, contract, and integration tests |

## 17. Test Review Process

When writing or updating a test, ask in sequence:

1. **Who is the consumer?** Is the test representing a user, an application service, an adapter, or an internal class?
2. **Which contract must be upheld?** Output, state, error, schema, or external effect?
3. **Are assertions observable?** Can the consumer observe this through an API or port?
4. **Does order truly matter?** If internal ordering changed without changing outcomes, should the test still pass?
5. **Is call count meaningful?** Could a repeated call double-charge or emit duplicate events?
6. **Can a fake replace a mock?** Would a simple implementation make the test read like a business scenario?
7. **Does the test run the real logic needing verification?** If all collaborators are mocked, what logic is actually executing?
8. **Are there contract tests for adapters?** Do the fake and real implementation share the same observable behavior?
9. **Does the test cover error branches and side effects?** Does it verify not sending notifications or not saving invalid state?
10. **Would a valid refactoring break the test?** If so, check which assertion locks down an implementation detail.

Checklist:

- Is the test named after the behavior or expected outcome?
- Are Arrange/Act/Assert clear?
- Do assertions focus on outcomes, state, and meaningful side effects?
- Do mocks appear only at boundaries where interactions need verification?
- Is there unnecessary verification of internal order or `verifyNoMoreInteractions`?
- Are idempotency and call counts checked when preventing duplicate effects?
- Are there contract tests confirming real adapters obey ports?
- Are errors and failure paths tested?
- Does the test stay valid after renaming helpers, mappers, or internal structure?

## 18. Conclusion

Behavior verification keeps tests focused on what consumers are entitled to rely on: outcomes, state, errors, and boundary effects. Locking down internal interaction chains turns tests into an unintended contract with the current implementation, hindering refactoring and raising the cost of change.

Use state/output tests for business rules and outcomes; use interaction tests when calls, arguments, call counts, or ordering are genuine parts of an external contract. Fakes and stubs help control inputs, mocks and spies verify meaningful side effects, and contract and integration tests validate real adapters. A balanced test suite protects important behavior while allowing internal components to be reorganized independently.

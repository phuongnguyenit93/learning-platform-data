# Testing Entities and Allowed State Transitions

In Domain-Driven Design (DDD), an Entity is identified by its identity and has a lifecycle that changes over time. An `Order` can start in draft state, be placed, paid, shipped, or cancelled. Not every transition is valid: a delivered order cannot return to draft; a cancelled order cannot continue being paid as an active order; an order can only be confirmed when necessary business conditions are satisfied.

Testing Entities should therefore focus on **behavior and state transition rules**, rather than merely checking getters/setters or field structure. Tests must prove that valid actions produce the right state, invalid actions are rejected, invariants are always protected, and domain events are emitted only when the business actually accepts the change.

This article guides you through building a state transition matrix, writing unit tests for Entities/Aggregates, verifying boundary conditions, events, time, and identity, and distinguishing which parts require integration tests with persistence. The running example uses an order lifecycle, though the approach applies to Reservation, Subscription, Payment, Shipment, and other stateful Entities.

## 1. Why Test Entities by Behavior?

An Entity maintains continuous identity across changes. Two objects can have the same data yet different identities; one Entity can change state while remaining the same business entity.

Example `Order`:

- Created in `DRAFT` status.
- Can be placed if it has at least one valid order line.
- Can be paid after being placed.
- Can be shipped after payment or according to cash-on-delivery policy.
- Can be cancelled before a certain milestone.
- Cannot be cancelled via the same workflow after being handed over to a carrier.

If an Entity exposes a public setter like `setStatus()`, a caller could jump straight from `DRAFT` to `SHIPPED`, bypassing payment, inventory checks, or required behaviors. Unit tests must verify that the domain API only permits transitions defined by the business.

### 1.1. Testing Getters Does Not Prove Domain Rules

Tests like the following generally have low value:

```java
@Test
void setsStatus() {
    Order order = new Order();
    order.setStatus(OrderStatus.PAID);
    assertEquals(OrderStatus.PAID, order.getStatus());
}
```

This test only proves that the setter works. It does not verify whether the order was allowed to be paid, whether it had been placed beforehand, or whether an `OrderPaid` event was properly recorded.

Behavior tests should invoke methods expressing business intent:

```java
order.markPaid(paymentReference, paidAt);
```

and verify the outcome against domain rules.

### 1.2. Distinguishing Entity and Aggregate Root in Tests

An Entity may reside inside an Aggregate and not be permitted to change independently from outside. For instance, `OrderLine` can be a child Entity of `Order`. If an invariant depends on the order as a whole, test through the `Order` Aggregate Root:

```java
order.changeQuantity(lineId, newQuantity);
```

instead of loading `OrderLine` separately and calling a public setter. Tests should reflect the paths production code is allowed to use.

## 2. Modeling State Transitions Before Writing Tests

Before writing tests, identify valid states and transitions. Without a transition table, a team easily ends up testing only the flows they happen to remember.

Suppose an order has these states:

| Current Status | Action | Next Status | Condition |
|---|---|---|---|
| `DRAFT` | `place()` | `PLACED` | At least one order line, valid pricing data |
| `DRAFT` | `cancel()` | `CANCELLED` | Draft order is allowed to be discarded |
| `PLACED` | `markPaid()` | `PAID` | Valid payment reference |
| `PLACED` | `cancel()` | `CANCELLED` | Not yet shipped and policy allows cancellation |
| `PAID` | `ship()` | `SHIPPED` | Valid shipment reference and shipping conditions met |
| `PAID` | `cancel()` | `CANCELLED` | Only when policy permits and refund handling is coordinated |
| `SHIPPED` | `deliver()` | `DELIVERED` | Valid delivery confirmation |
| `SHIPPED` | `cancel()` | Not allowed | Requires separate recall/return process |
| `DELIVERED` | `cancel()` | Not allowed | If needed, create Return/Refund workflow |
| `CANCELLED` | `markPaid()` | Not allowed | Cancelled order cannot be paid |

This is an illustrative example. A domain might allow payment before placement, shipping on cash-on-delivery, or have other statuses. Domain experts must confirm the actual state machine.

### 2.1. State Transition Diagram

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PLACED: place
    DRAFT --> CANCELLED: cancel
    PLACED --> PAID: markPaid
    PLACED --> CANCELLED: cancel if policy allows
    PAID --> SHIPPED: ship
    PAID --> CANCELLED: cancel and compensate if allowed
    SHIPPED --> DELIVERED: deliver
    CANCELLED --> [*]
    DELIVERED --> [*]
```

The diagram does not show every condition or failure branch. It helps the team visualize states and transition paths, while the state transition matrix records guard conditions and outcomes to test.

### 2.2. Distinguishing States from Independent Attributes

Not every boolean should become a state. `isGiftWrapped` can be an attribute independent of the order lifecycle; `isCancelled` and `isDelivered` typically represent mutually exclusive states. When an Entity has multiple interdependent booleans, check the count of invalid combinations and consider an enum/state machine.

## 3. Building a Test Suite from the Transition Matrix

For each action, verify at least three things:

1. **Precondition:** do the status and input data satisfy the requirements?
2. **State change:** how exactly do the status and related fields change?
3. **Domain side effect:** what events or decisions are produced?

For invalid transitions, verify that the action is rejected and the Entity retains a consistent state.

### 3.1. Test Every Valid Transition

Each edge in the state machine needs at least one test. For example:

- `DRAFT -> PLACED` when valid lines exist.
- `PLACED -> PAID` with a payment reference.
- `PAID -> SHIPPED` with a shipment reference.
- `SHIPPED -> DELIVERED` with delivery confirmation.
- `DRAFT -> CANCELLED` when discarding a draft order.

One test does not necessarily have to cover every field. However, tests must prove the behavior and invariants associated with that transition.

### 3.2. Test Invalid Transitions

Disallowed edges are just as important as valid ones:

- `DRAFT -> SHIPPED`.
- `CANCELLED -> PAID`.
- `DELIVERED -> CANCELLED` via the standard cancellation flow.
- `SHIPPED -> DRAFT`.
- `PLACED -> DELIVERED` if the domain requires payment and shipping in sequence.

One approach is testing by each source status and each action. Do not test just one arbitrary exception and assume all wrong transitions are guarded.

### 3.3. Test Guard Conditions Separately

A transition may be valid in terms of status yet ineligible due to data:

- Cannot place an empty order.
- Cannot mark paid with a blank reference.
- Cannot ship if shipment reference is missing.
- Cannot confirm delivery if delivery timestamp is invalid.
- Cannot cancel if policy rejects it.

Guard tests clarify rejection reasons and prevent a valid state from masking invalid data.

### 3.4. Minimum Test Matrix

| Behavior | Valid Case | Invalid Case |
|---|---|---|
| `place()` | Order has at least one line | Empty order or invalid line |
| `markPaid()` | Order `PLACED`, valid reference | Order `DRAFT`, `CANCELLED`, or blank reference |
| `ship()` | Order `PAID`, valid shipment reference | Unpaid or cancelled order |
| `deliver()` | Order `SHIPPED`, valid delivery evidence | Unshipped order or invalid evidence |
| `cancel()` | Status and policy permit | `SHIPPED`/`DELIVERED` when cancel flow is no longer valid |

## 4. Example Order Entity with Explicit Behavior

The following example uses Java and JUnit 5. Types `OrderId`, `Money`, `OrderLine`, `PaymentReference`, and `ShipmentReference` are simplified to focus on state transitions.

```java
public enum OrderStatus {
    DRAFT,
    PLACED,
    PAID,
    SHIPPED,
    DELIVERED,
    CANCELLED
}
```

Entity:

```java
public final class Order {
    private final OrderId id;
    private final List<OrderLine> lines = new ArrayList<>();
    private OrderStatus status = OrderStatus.DRAFT;
    private PaymentReference paymentReference;
    private ShipmentReference shipmentReference;
    private DeliveryEvidence deliveryEvidence;
    private Instant placedAt;
    private Instant cancelledAt;
    private Instant deliveredAt;
    private final List<DomainEvent> domainEvents = new ArrayList<>();

    public Order(OrderId id) {
        this.id = Objects.requireNonNull(id);
    }

    public void addLine(OrderLine line) {
        requireStatus(OrderStatus.DRAFT);
        lines.add(Objects.requireNonNull(line));
    }

    public void place(Instant now) {
        requireStatus(OrderStatus.DRAFT);
        if (lines.isEmpty()) {
            throw new EmptyOrderException(id);
        }
        Objects.requireNonNull(now);
        this.status = OrderStatus.PLACED;
        this.placedAt = now;
        domainEvents.add(new OrderPlaced(id, now));
    }

    public void markPaid(PaymentReference reference, Instant paidAt) {
        requireStatus(OrderStatus.PLACED);
        Objects.requireNonNull(reference);
        Objects.requireNonNull(paidAt);
        this.paymentReference = reference;
        this.status = OrderStatus.PAID;
        domainEvents.add(new OrderPaid(id, reference, paidAt));
    }

    public void ship(ShipmentReference reference, Instant shippedAt) {
        requireStatus(OrderStatus.PAID);
        Objects.requireNonNull(reference);
        Objects.requireNonNull(shippedAt);
        this.shipmentReference = reference;
        this.status = OrderStatus.SHIPPED;
        domainEvents.add(new OrderShipped(id, reference, shippedAt));
    }

    public void deliver(DeliveryEvidence evidence, Instant deliveredAt) {
        requireStatus(OrderStatus.SHIPPED);
        Objects.requireNonNull(evidence);
        Objects.requireNonNull(deliveredAt);
        this.deliveryEvidence = evidence;
        this.deliveredAt = deliveredAt;
        this.status = OrderStatus.DELIVERED;
        domainEvents.add(new OrderDelivered(id, evidence, deliveredAt));
    }

    public void cancel(String reason, Instant now) {
        if (status != OrderStatus.DRAFT && status != OrderStatus.PLACED
                && status != OrderStatus.PAID) {
            throw new OrderCannotBeCancelledException(id, status);
        }
        if (reason == null || reason.isBlank()) {
            throw new CancellationReasonRequiredException(id);
        }
        Objects.requireNonNull(now);
        this.status = OrderStatus.CANCELLED;
        this.cancelledAt = now;
        domainEvents.add(new OrderCancelled(id, reason, now));
    }

    private void requireStatus(OrderStatus expected) {
        if (status != expected) {
            throw new InvalidOrderTransitionException(id, status, expected);
        }
    }

    public OrderId id() { return id; }
    public OrderStatus status() { return status; }
    public Optional<PaymentReference> paymentReference() {
        return Optional.ofNullable(paymentReference);
    }
    public List<DomainEvent> domainEvents() {
        return List.copyOf(domainEvents);
    }
}
```

This is an illustrative model, not a universal rule for all orders. In a real system, cancelling a paid order may require a refund workflow; the `cancel()` method should not assume money has already been refunded immediately. An application service or process manager coordinates payment compensation, while the aggregate records the appropriate business state.

### 4.1. Avoid Public Status Setters

Do not provide `setStatus(OrderStatus status)` if it lets callers bypass behavior. If an ORM needs special constructors or an access strategy, design separate persistence access and ensure application/domain layers do not use arbitrary setters.

### 4.2. Return Copies of Collections

`domainEvents()` returns `List.copyOf` so callers cannot arbitrarily remove or add events. Similarly, domain collections should be protected from external modification if doing so could break invariants.

## 5. Unit Tests for Valid Transitions

A test should express its precondition, action, and outcome with a clear name.

```java
class OrderTransitionTest {
    private final OrderId orderId = OrderId.of("ORD-100");

    @Test
    void placesDraftOrderWhenItContainsAtLeastOneLine() {
        Order order = new Order(orderId);
        order.addLine(validLine());
        Instant now = Instant.parse("2026-06-01T10:00:00Z");

        order.place(now);

        assertEquals(OrderStatus.PLACED, order.status());
        assertEquals(1, order.domainEvents().size());
        assertInstanceOf(OrderPlaced.class, order.domainEvents().get(0));
    }

    @Test
    void marksPlacedOrderAsPaid() {
        Order order = placedOrder();
        PaymentReference reference = PaymentReference.of("PAY-900");

        order.markPaid(reference, Instant.parse("2026-06-01T10:05:00Z"));

        assertEquals(OrderStatus.PAID, order.status());
        assertEquals(Optional.of(reference), order.paymentReference());
    }
}
```

`placedOrder()` and `validLine()` are test fixtures defined in the test class. The example uses `get(0)` to access the first element, compatible with Java versions prior to collections having `getFirst()`.

### 5.1. Check All Relevant Outcomes

When testing `markPaid()`, besides status, verify that the payment reference is properly attached. If the domain emits `OrderPaid`, verify the event has the right order ID, payment reference, and timestamp. Avoid checking only status and overlooking part of the state.

### 5.2. Do Not Test Meaningless Implementation Details

Tests should not depend on private method call order or internal collection structures if those are not part of the domain contract. Verify state, values, and events observable by callers.

## 6. Testing Invalid Transitions

Negative path tests need to confirm two things:

1. The action is rejected with an appropriate domain error or result.
2. Prior state is not partially mutated.

Example of a draft order that cannot be paid:

```java
@Test
void cannotMarkDraftOrderAsPaid() {
    Order order = new Order(OrderId.of("ORD-101"));
    PaymentReference reference = PaymentReference.of("PAY-901");

    assertThrows(InvalidOrderTransitionException.class,
        () -> order.markPaid(reference, Instant.parse("2026-06-01T10:05:00Z")));

    assertEquals(OrderStatus.DRAFT, order.status());
    assertTrue(order.paymentReference().isEmpty());
    assertTrue(order.domainEvents().isEmpty());
}
```

### 6.1. Verify State Remains Unchanged Upon Rejection

A method might accidentally assign fields before finishing all precondition checks. For example, setting `paymentReference` before checking status. When an exception is thrown, the object still holds a partial mutation.

Write tests checking state after an exception. In the implementation, check preconditions before mutating, or compute results first and apply changes atomically within the Entity/Aggregate scope. An exception is when the rejected action simultaneously performs a defined business transition, such as marking a reservation `EXPIRED` when a caller tries to confirm past the deadline; the test must then verify the resulting `EXPIRED` status per the rule.

### 6.2. Testing Terminal States

States like `CANCELLED` or `DELIVERED` typically disallow certain subsequent actions. Test explicitly:

```java
@Test
void cancelledOrderCannotBePaid() {
    Order order = cancelledOrder();

    assertThrows(InvalidOrderTransitionException.class,
        () -> order.markPaid(PaymentReference.of("PAY-902"), FIXED_TIME));

    assertEquals(OrderStatus.CANCELLED, order.status());
}
```

Do not assume every terminal state is strictly immutable forever. Some domains have correction or reopening actions, but those must be distinct behaviors with clear permissions and conditions, not generic setters.

## 7. Using Parameterized Tests for Multiple Source States

When an action is forbidden in multiple states, parameterized tests express the rule without duplicating near-identical tests.

```java
@ParameterizedTest
@EnumSource(value = OrderStatus.class,
    names = {"DRAFT", "CANCELLED", "SHIPPED", "DELIVERED"})
void cannotMarkPaidFromUnsupportedStatus(OrderStatus sourceStatus) {
    Order order = orderInStatus(sourceStatus);

    assertThrows(InvalidOrderTransitionException.class,
        () -> order.markPaid(PaymentReference.of("PAY-903"), FIXED_TIME));
}
```

`orderInStatus()` should not use a production setter to jump directly into an arbitrary state. Fixtures can be constructed through a sequence of valid behaviors or via a test-scoped factory/builder. If fast construction of any state is needed, provide a helper that builds state via event history or an intentional fixture.

### 7.1. Avoid Fixtures That Violate Invariants

A helper like `setStatusForTest()` may seem convenient, but easily creates objects that could never exist in production. When testing behavior starting from `SHIPPED`, build the order using `place()`, `markPaid()`, and `ship()`, or use a domain factory designed to reconstitute valid state.

### 7.2. Split Tests by Rule if the Matrix Grows Too Large

Parameterized tests fit a uniform rule. If each status has different conditions, separate tests are usually easier to read than a complex, hard-to-follow data table.

## 8. Testing Entity and Aggregate Invariants

An invariant is a condition that must always hold true for valid domain state. Examples:

- Order total is non-negative.
- Line item quantity must be positive.
- A placed order must have at least one line item.
- A paid order must have a payment reference.
- A delivered order must have a shipment reference or delivery evidence per the model.
- A confirmed reservation cannot simultaneously be in an expired state.

### 8.1. Verify Invariants After Every Related Behavior

Do not only test the method that establishes an invariant; test other methods that could break it. For instance, after `place()` succeeds, `addLine()` must not be allowed to alter the order if the domain locks order contents at placement time.

### 8.2. Verify Invariants at the Aggregate Root

If `OrderLine` is a child Entity, callers should not change quantity directly while bypassing total calculation or order status checks. The Aggregate Root provides behaviors like `changeLineQuantity(lineId, quantity)` to protect all related invariants.

### 8.3. Do Not Use Tests to Legitimize Wrong Invariants

Tests only confirm modeled rules. If a domain expert says an order can be shipped before collecting payment due to cash-on-delivery, the state machine must reflect the appropriate payment condition rather than forcing every order through `PAID`. Confirm rules before locking them into tests.

## 9. Testing Time and Boundary Conditions

Time-dependent state transitions frequently have boundary bugs: at the exact moment of expiration, one millisecond before, or one millisecond after.

Avoid calling `Instant.now()` directly inside domain methods if time is part of a rule under test. Pass `Instant now` or a `Clock` abstraction from the application boundary.

Reservation example:

```java
public void confirm(Instant now) {
    if (status != ReservationStatus.HELD) {
        throw new ReservationNotHeldException(id);
    }
    if (!now.isBefore(expiresAt)) {
        throw new ReservationExpiredException(id);
    }
    status = ReservationStatus.CONFIRMED;
}
```

Boundary tests:

```java
@Test
void canConfirmImmediatelyBeforeExpiry() {
    SeatReservation reservation = reservationExpiringAt(FIXED_TIME);

    reservation.confirm(FIXED_TIME.minusNanos(1));

    assertEquals(ReservationStatus.CONFIRMED, reservation.status());
}

@Test
void cannotConfirmAtExpiryInstant() {
    SeatReservation reservation = reservationExpiringAt(FIXED_TIME);

    assertThrows(ReservationExpiredException.class,
        () -> reservation.confirm(FIXED_TIME));
}
```

A rule using `isBefore` means an instant equal to `expiresAt` is already expired. If the domain defines the exact deadline instant as still accepted, the implementation and tests must use different semantics. This is a business decision, not an arbitrary technical choice.

### 9.1. Testing Timezones and Business Dates

If a rule uses local dates such as "expires at end of day in the branch's timezone", test timezone conversion, daylight saving time if applicable, and start/end of day boundaries. Do not compare `LocalDate` with `Instant` while dropping the business timezone.

### 9.2. Do Not Sleep in Unit Tests

Do not use `Thread.sleep()` to wait for expiration. Tests should pass simulated instants or use `Clock.fixed()`/`Clock.offset()` to run deterministically and fast.

## 10. Testing Domain Events Emitted from State Transitions

A Domain Event records a meaningful fact that has occurred. When a state transition is accepted, an Entity/Aggregate can emit events like `OrderPlaced` or `OrderCancelled`.

Tests need to verify:

- The right event type is created.
- The event is linked to the right Entity/Aggregate ID.
- Necessary data such as reason, reference, and timestamp are accurate.
- Rejected actions do not create successful business events.
- Repeated actions have clear semantics: rejected or idempotently returning the prior outcome.

Example:

```java
@Test
void cancellingPlacedOrderRecordsCancellationEvent() {
    Order order = placedOrder();
    String reason = "Customer requested cancellation";
    Instant now = FIXED_TIME;

    order.cancel(reason, now);

    assertEquals(OrderStatus.CANCELLED, order.status());
    List<DomainEvent> events = order.domainEvents();
    OrderCancelled event = assertInstanceOf(
        OrderCancelled.class,
        events.get(events.size() - 1)
    );
    assertEquals(order.id(), event.orderId());
    assertEquals(reason, event.reason());
    assertEquals(now, event.occurredAt());
}
```

If events are dispatched post-commit via an outbox, Entity unit tests only need to verify the domain event was recorded. Integration tests verify the outbox and publisher. Do not invoke a real message broker in Entity unit tests.

### 10.1. Do Not Emit Events Before the Action Is Validated

A common bug is appending an event before checking preconditions. If the action is rejected, the event could remain and accidentally be published later. Negative path tests should verify that the event collection does not grow when an exception occurs.

### 10.2. One Transition Can Emit Multiple Events

One behavior can produce multiple related facts. For example, closing a subscription might record `SubscriptionCancelled` and `AccessRevocationRequested`. When multiple events are emitted together, determine order and semantics; do not just check event count when content is what matters.

## 11. Testing Entity Identity and Equality

Entities are identified by identity rather than purely by all current fields. When two instances representing the same Entity are loaded from two persistence contexts, equality may need to rely on the assigned ID.

Identity tests should consider:

- Same reference must be equal.
- Two new Entities with different identities must not be considered equal merely because fields match.
- Two instances with the same persisted ID are considered the same Entity if that is the chosen semantics.
- Different IDs are unequal even if all other fields are identical.
- `hashCode()` must be consistent with `equals()` and stable under the identity strategy.

Simple example for an Entity with a pre-assigned ID:

```java
@Test
void entitiesWithSameIdentityAreEqual() {
    Customer first = Customer.reconstitute(CustomerId.of("CUS-10"), "An");
    Customer second = Customer.reconstitute(CustomerId.of("CUS-10"), "Binh");

    assertEquals(first, second);
    assertEquals(first.hashCode(), second.hashCode());
}
```

This example shows that a name change does not alter identity. The `reconstitute` factory should only be used in persistence mapping/test fixtures and must guarantee valid state.

### 11.1. Identity Tests Differ from Transition Tests

Do not mix equality tests with state transition tests. An Entity can have correct equality while having buggy state transitions, and vice versa. Separating the two groups makes faults easier to localize.

### 11.2. Generated IDs Need Additional Integration Tests

If IDs are only generated upon persistence, pure unit tests cannot prove proxies, detached entities, or hash-based collections work properly with an ORM. Integration tests against the real provider are needed for those semantics.

## 12. Testing Repeated Behavior and Idempotency

Not every action invoked twice should succeed twice. The domain must define semantics:

- Second `place()`: usually rejected because the order is no longer `DRAFT`.
- Second `releaseReservation()`: may return `already released` if defined as idempotent.
- Second `markPaid()` with the same payment reference: may return already-applied result or reject duplicates, depending on contract.
- `markPaid()` with a different payment reference: usually needs rejection or an explicit adjustment workflow.

Tests should distinguish repeating the same intent from calling a new action with different data.

```java
@Test
void repeatedReleaseKeepsReservationReleased() {
    Reservation reservation = heldReservation();

    reservation.release();
    reservation.release();

    assertEquals(ReservationStatus.RELEASED, reservation.status());
}
```

Entity tests only verify local behavior. If releasing also updates inventory or sends messages, transaction/idempotency tests are needed at the application and persistence boundaries.

## 13. Separating Domain Rules from Authorization and Orchestration

Not every condition belongs in an Entity.

- Intrinsic invariants such as "a delivered order cannot be cancelled via the standard flow" can live in the Aggregate.
- Policies such as "Gold customers get free shipping" can live in a domain policy.
- Actor permissions such as "only warehouse staff can confirm packing" are usually checked at the application/security boundary; if permissions are a domain concept, a domain authorization policy may exist.
- Calling a payment provider, sending emails, or coordinating a Saga belongs to application/infrastructure workflows.

Entity tests should not mock HTTP clients or message brokers if the Entity is not responsible for calling them. Test application services separately to verify orchestration.

### 13.1. Test Authorization at the Right Layer

If a use case only allows actors with a specific role, test the application boundary with a simulated actor context. Do not inject security framework principals into Entities. The domain can receive a value object like `ApprovedBy` or decide based on business permissions already verified at the boundary.

### 13.2. Test Domain Policies Separately

Policies can be tested with input/output tables. Then application tests verify the policy is called with the right data and its result is properly applied to the aggregate. Avoid one giant unit test checking policy, database, HTTP, and Entity simultaneously.

## 14. Unit Tests, Integration Tests, and Concurrency Tests

Each test type verifies a different kind of guarantee.

| Test Type | What Needs Proving | Example |
|---|---|---|
| Entity/Aggregate unit test | Behavior, invariants, and state transitions are correct | `DRAFT -> PLACED`, reject `CANCELLED -> PAID` |
| Domain Policy unit test | Decisions match inputs | Cancellation conditions, discounts, or eligibility |
| Application test | Use case orchestrates repositories, policies, and transaction boundaries properly | Cancelling order requests compensation when needed |
| Persistence integration test | Mapping, load/save, constraints, and optimistic locking work | Two transactions updating same version |
| Contract/integration test | Events/APIs are published and consumers interpret them properly | `OrderCancelled` triggers Shipping update request |
| Concurrency test | Concurrent requests do not break invariants | Capacity not exceeded when two users reserve last slot |

### 14.1. Unit Tests Cannot Prove Database Concurrency

Two Entity instances in two separate unit tests do not simulate two transactions reading the same row and committing concurrently. If an invariant depends on shared data like inventory or capacity, integration tests with a real database and locking/isolation are required.

### 14.2. Persistence Tests Do Not Replace Domain Unit Tests

Do not spin up a database for every state transition. Entity unit tests are faster and pinpoint which rule broke. Integration tests focus on guarantees the persistence provider/database is responsible for.

## 15. Organizing Test Data and Fixtures

Test fixtures should make initial state clear without hiding how that state was reached.

Example:

```java
private Order draftOrderWithOneLine() {
    Order order = new Order(OrderId.of("ORD-200"));
    order.addLine(validLine());
    return order;
}

private Order placedOrder() {
    Order order = draftOrderWithOneLine();
    order.place(FIXED_TIME);
    return order;
}

private Order paidOrder() {
    Order order = placedOrder();
    order.markPaid(PaymentReference.of("PAY-200"), FIXED_TIME.plusSeconds(30));
    return order;
}
```

Helpers clearly demonstrate the valid sequence of behaviors. If many tests need the same fixture, a Test Data Builder can be created:

```java
Order order = anOrder()
    .withOneValidLine()
    .placedAt(FIXED_TIME)
    .paidWith("PAY-200")
    .build();
```

Builders should invoke valid behaviors or build state via controlled factories. Avoid builders capable of constructing any arbitrary combination of fields, as they allow tests to accept states unattainable in production.

### 15.1. Use Small, Explicit Fixtures

Do not build a massive object graph for every test if all that is needed is an Order with one line. Minimal fixtures make it clear exactly which condition is under test.

### 15.2. Do Not Share Mutable Fixtures Across Tests

Each test should create fresh Entities or reset state explicitly. Sharing a single mutable Entity across tests can let execution order affect outcomes.

## 16. Property-Based and Stateful Testing

For Entities with many states and conditions, example-based tests are the foundation. When the input space is large, property-based testing can be added to generate many cases.

Some properties that can be checked:

- Line item quantity is always positive.
- Total amount is non-negative.
- `CANCELLED` cannot transition to `SHIPPED`.
- Every `DELIVERED` state has delivery evidence.
- Applying an idempotent operation twice yields the same result as applying it once.

Stateful/model-based tests can generate command sequences like `place`, `markPaid`, `ship`, `cancel`, `deliver`, then compare the Entity against a simple reference state machine.

Pseudo-code:

```text
for each generated command sequence:
    expected = referenceStateMachine.apply(command)
    actual = domainEntity.apply(command)
    assert actual.status == expected.status
    assert actual.invariantsHold()
```

There is no need to add a property-based framework for every Entity. Use it when the combination space is large, rules have many interactions, or edge bugs are hard to find with a few examples.

## 17. Anti-Patterns When Testing Entities

**Testing only getters/setters.** Tests do not prove behavior or invariants. Call intent-revealing domain methods.

**Testing every method just to hit coverage.** Trivial methods do not need dedicated tests if behavior is proven through meaningful use cases. High coverage does not mean rules are properly verified.

**Using setters to construct arbitrary states.** Fixtures might create states impossible in production. Build via valid behavior sequences or explicit reconstitution factories.

**Testing only the happy path.** Disallowed transitions and guard conditions are where many invariants are protected. Test negative paths.

**Checking exceptions without checking post-error state.** An Entity can be partially mutated before throwing. Verify status and events remain unchanged.

**Mocking the Entity under test.** Mocking the behavior being tested leaves tests no longer verifying the real domain model. Use real objects for Entities/Value Objects.

**Mocking non-existent dependencies in domain behavior.** Pure Entities do not need mocked repositories, HTTP, or brokers. Test the right boundary.

**Using real time in tests.** `Instant.now()` and `sleep()` make tests non-deterministic. Pass fixed clocks/times.

**Verifying events by count only.** A wrong event type or wrong payload could still pass. Verify type, ID, reason, and required timestamps.

**Combining all states into one giant test.** When it fails, it is hard to tell which edge broke. Split tests by behavior or use clearly named parameterized tests.

**Treating unit tests as concurrency proof.** Concurrency requires real transaction/database tests.

**Putting authorization and orchestration inside Entities.** Security frameworks, HTTP, and side effects are not Entity responsibilities. Test at the application boundary.

## 18. Process for Designing an Entity Test Suite

1. Identify the Entity/Aggregate and its identity.
2. Collaborate with domain experts to list meaningful statuses.
3. Draw the state transition diagram and build a transition matrix.
4. Document guard conditions for each action.
5. List invariants that must hold before and after behaviors.
6. Identify events emitted upon state transitions.
7. Write tests for every valid transition.
8. Write tests for forbidden transitions and verify state remains unchanged.
9. Test boundary values, time, duplicates, and idempotency.
10. Separate tests for policies, application orchestration, and persistence/concurrency.
11. Review test names using business language.
12. Add property/stateful tests if the state sequence space is large.

## 19. Review Checklist

Before finalizing Entity tests, check:

- Is the Entity's identity understood and tested separately from state?
- Do business statuses have clear, non-overlapping names?
- Does each valid transition have at least one test?
- Are forbidden transitions explicitly verified?
- Have guard conditions and boundary conditions been tested?
- Do tests verify invariants after behaviors?
- When an action fails, does state remain unchanged?
- Do Domain Events have the right type, ID, reason, and timestamp?
- Do rejected actions avoid emitting success events?
- Do time rules use a fixed clock/time and test deadline boundaries?
- Are semantics for repeated actions/idempotency clear?
- Do fixtures create valid state through domain behaviors?
- Are child Entities tested through the Aggregate Root when invariants belong to the aggregate?
- Are authorization and orchestration tested at the right application boundary?
- Do mapping, optimistic locking, and concurrency have integration tests when needed?
- Do tests focus on behavior rather than implementation details?

## 20. Self-Check Questions

1. Why should Entity tests focus on behavior and state transitions instead of getters/setters?
2. Which test cases does a state transition matrix help uncover?
3. Distinguish statuses from independent attributes using the order example.
4. Why should tests verify Entity state remains unchanged after a rejected action?
5. When should a child Entity be tested through its Aggregate Root?
6. How can exact-instant expiration conditions be tested without `Thread.sleep()`?
7. Which attributes of a Domain Event should be verified after a state transition?
8. How do identity/equality tests differ from lifecycle tests?
9. Why are unit tests insufficient to prove invariants under database concurrency?
10. When do property-based or stateful testing add value?

## Conclusion

Testing Entities in DDD must prove that lifecycles and state transition rules are enforced accurately. Start with a state transition diagram and matrix, then write tests for valid paths, forbidden paths, guard conditions, invariants, events, and boundary conditions. When an action fails, verify the Entity is not partially mutated. Use fixed time, fixtures that construct valid states, and test at proper boundaries: Entity/Aggregate in unit tests, orchestration in application tests, and mapping, locking, and concurrency in integration tests. A solid test suite reflects the business language and enables the team to evolve the model while preserving guaranteed behaviors.

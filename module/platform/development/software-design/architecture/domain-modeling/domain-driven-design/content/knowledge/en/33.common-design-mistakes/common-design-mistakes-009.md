# Using Events Instead of Protecting Mandatory Invariants

In Domain-Driven Design (DDD), a Domain Event is a way to express a meaningful fact that has happened in the domain. Events help other parts of the system react, update read models, send notifications, or continue a workflow. However, a common design mistake is using asynchronous events to protect an invariant that must hold immediately at decision time.

For example, a store has only one unit of a product left, yet two customers place orders concurrently. If Sales confirms both orders immediately and emits `OrderPlaced` for Inventory to process afterward, both orders can get confirmed even though inventory holds only one unit. A consumer receiving the event and discovering insufficient stock later cannot make the initial confirmation decision valid.

Principle to remember: **if a rule must hold before an action is accepted, enforce it where decision authority resides and with a sufficiently atomic mechanism**. Events can announce accepted outcomes or start a workflow with an explicit pending state. Events do not by themselves replace invariant checks, concurrency locking, or recording reservations.

## 1. Distinguishing Invariant, Command, and Event

To avoid this mistake, first use accurate terminology.

### 1.1. An Invariant Is a Condition That Must Always Hold

An invariant is a rule that every valid state of a model or consistency boundary must obey. Examples:

- Reserved stock quantity must not exceed allocatable quantity.
- A reservation can only be confirmed while still active.
- A payment operation must not capture more than the authorized amount.
- An account must not spend beyond its credit limit if the domain forbids it.
- A seat can be allocated to at most one person at a time.

Invariants have scope. An intrinsic invariant of one Aggregate usually must be protected within that Aggregate's transaction. A rule spanning multiple Aggregates or Bounded Contexts requires an explicitly designed consistency mechanism. Do not assume every system-wide rule can be protected by an event handler.

### 1.2. A Command Is a Request to Perform an Action

A Command expresses the caller's intent, for example:

- `ReserveStock` — request to hold a quantity of goods.
- `AuthorizePayment` — request to authorize payment.
- `ConfirmOrder` — request to confirm an order.

A command can be accepted or rejected. When handling a command, the module owning the invariant must verify conditions and make the decision.

### 1.3. An Event Is a Fact That Happened

A Domain Event expresses an accepted business outcome:

- `StockReserved` — goods have been reserved.
- `PaymentAuthorized` — payment has been authorized.
- `OrderConfirmed` — order has been confirmed.

An event is not a request for an arbitrary consumer to decide whether the initial action should happen. If a message represents a request, name and handle it as a command.

### 1.4. Distinguishing Events from State

An event records something that happened at a point in time. State represents the current condition after applying behaviors. For instance, `StockReserved` is an event; `ReservationStatus.ACTIVE` is a reservation's state. Do not treat having published an event as proof that every consumer has finished updating or that system-wide invariants were protected.

## 2. Why Asynchronous Events Cannot Replace Immediate Invariant Checks

When a module publishes an event via a broker or outbox, consumers normally process it after the initial transaction. Between producer commit and consumer processing there can be a delay.

During that window:

- another command can be accepted based on the same stale data;
- messages can arrive late, duplicated, or out of order;
- consumers can stop, fail, or land in a dead-letter queue;
- the broker may be recovering;
- the producer does not know whether consumers have acted yet.

Thus, publishing `OrderPlaced` and waiting for Inventory to respond does not by itself guarantee only one order is confirmed for the last item.

### 2.1. Race Condition When Two Requests Read the Same Value

Suppose stock has one unit left:

```text
available = 1

Request A reads available = 1
Request B reads available = 1

A emits OrderPlaced
B emits OrderPlaced

Inventory consumer handles A -> finds it can reserve
Inventory consumer handles B -> may run on stale projection or reject afterward
```

If both order-acceptance decisions committed before Inventory protected the stock quantity, the system confirmed more commitments than it can fulfill.

### 2.2. Downstream Consumer Processing Cannot Rewind Decision Time

The consumer can reject the reservation, emit `ReservationRejected`, or request order cancellation. Those actions are cleanup after the fact. They do not make the two initially confirmed orders a valid decision.

If the business allows taking orders first and confirming supply afterward, the initial state must honestly reflect that commitment—such as `PENDING_INVENTORY` or `AWAITING_STOCK`. Never display or emit `OrderConfirmed` before mandatory conditions are satisfied.

### 2.3. At-Least-Once Delivery and Message Ordering

Many messaging systems guarantee at-least-once delivery rather than exactly-once. Consumers can receive the same event multiple times. An event may also arrive after another event if partitions, retries, or multiple consumers alter observed order.

Idempotency and version checks are necessary to handle duplicate or late messages, yet they do not replace invariant enforcement at the write boundary.

## 3. Flawed Example: Confirming Orders First, Relying on Events to Reserve Stock Later

Suppose Sales executes:

```java
public void placeOrder(PlaceOrder command) {
    Order order = Order.confirm(command.orderId(), command.lines());
    orderRepository.save(order);
    eventPublisher.publish(new OrderPlaced(order.id()));
}
```

Inventory listens:

```java
public void on(OrderPlaced event) {
    boolean reserved = inventory.reserve(event.orderId());
    if (!reserved) {
        eventPublisher.publish(
            new StockReservationRejected(event.orderId())
        );
    }
}
```

The issue is semantics: Sales confirmed the order before knowing whether Inventory could honor the commitment. `StockReservationRejected` arrives afterward and forces the system to undo an already announced decision.

Consequences may include:

- customers see a confirmed order that is later cancelled;
- Payment was authorized or captured before discovering insufficient stock;
- notifications and analytics recorded a successful order;
- refunds or compensations become mandatory;
- support must explain an unfulfillable promise.

If the business explicitly permits backorders or selling before stock arrives, this can be a valid workflow. Even then, `OrderConfirmed` must carry semantics matching the backorder policy; it must not implicitly imply stock was reserved.

## 4. Protecting Invariants Where Data and Decisions Are Owned

DDD encourages placing behavior and invariants inside the Aggregate Root or domain service/policy belonging to the right Bounded Context. The module owning the authoritative data source must check conditions before accepting commands.

For example, Inventory owns:

- physical or allocatable quantities;
- reservations and reservation lifecycles;
- the rule not to reserve beyond available quantity;
- releasing reservations on cancellation or expiration.

Sales should not read an available number and decide to decrement stock itself. Sales sends a `ReserveStock` command; Inventory returns the outcome.

### 4.1. Aggregates Protect Invariants Within a Consistency Boundary

If `StockItem` is the Aggregate Root owning available quantity, `reserve` behavior can check and update available stock in the same transaction:

```java
public Reservation reserve(
        ReservationId reservationId,
        Quantity requested,
        Instant now) {
    if (requested.isZeroOrNegative()) {
        throw new InvalidReservationQuantity(requested);
    }
    if (available.isLessThan(requested)) {
        throw new InsufficientStock(productId, requested, available);
    }

    available = available.subtract(requested);
    Reservation reservation = Reservation.create(
        reservationId, productId, requested, now);
    domainEvents.add(new StockReserved(reservationId, productId, requested));
    return reservation;
}
```

This is illustrative code. When multiple requests run concurrently on the same Aggregate, in-memory checks alone are insufficient. Repositories and databases must protect concurrent updates using optimistic locking, pessimistic locking, atomic updates, or suitable constraints.

### 4.2. Database Constraints Are an Important Layer of Defense

An atomic update can guarantee available quantity never drops below 0:

```sql
UPDATE stock_balance
SET available_units = available_units - :quantity,
    version = version + 1
WHERE product_id = :product_id
  AND available_units >= :quantity;
```

If 1 row is updated, the reservation secured the requested quantity. If 0, the product lacks sufficient stock or the update condition no longer holds. This statement must run inside a transaction alongside recording the reservation/idempotency record per the data design.

Database constraints like `CHECK (available_units >= 0)` can act as a last line of defense. Constraints do not replace domain behavior because they rarely express full business reasons, yet they guard data against alternate code paths or race conditions.

### 4.3. Optimistic Concurrency Must Handle Conflicts Properly

If two commands both read version 10, only one can advance to the next version. The conflicting command must reload the new state and re-evaluate the decision. Never replay an event or overwrite newer state without re-running the rules.

## 5. Correct Model When Inventory Is a Separate Bounded Context

When Sales and Inventory are separate contexts, Sales cannot directly access Inventory's aggregates. That does not mean asynchronous events must replace the reservation decision.

One approach is calling Inventory's capability command:

```java
ReservationResult result = inventoryApi.reserve(
    new ReserveStock(
        reservationId,
        productId,
        quantity,
        orderId
    )
);

if (result.accepted()) {
    order.confirmWithReservation(result.reservationId());
} else {
    order.rejectForUnavailableStock();
}
```

Inventory is responsible for protecting invariants inside its boundary. Sales confirms Order only upon receiving an accepted result under the contract.

### 5.1. Timeouts Do Not Mean Rejection

If Sales calls Inventory and times out, Sales does not know whether the command was processed. Inventory may have committed the reservation while the response was lost.

Do not infer a timeout as `ReservationRejected`. Use a stable `reservationId` or idempotency key to query the outcome or retry the same intent. The state can remain `RESERVATION_OUTCOME_UNKNOWN` until verified.

### 5.2. Do Not Hold Distributed Transactions Open Over the Network

Do not open a Sales database transaction and wait on an HTTP call to Inventory while holding locks on Sales data. This extends lock duration, increases contention, and still fails to create a safe distributed transaction.

Design explicit intermediate states and recoverable workflows when two contexts commit independently.

## 6. When Eventual Consistency Is an Accepted Requirement

Some businesses do not require immediate confirmation. For instance, a customer submits an order request and the system checks stock within a few seconds. When the business accepts a waiting state, events can initiate a workflow.

What matters is that states and language remain truthful:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_INVENTORY: submit order
    PENDING_INVENTORY --> PENDING_PAYMENT: stock reserved
    PENDING_INVENTORY --> REJECTED: stock unavailable
    PENDING_PAYMENT --> CONFIRMED: payment authorized
    PENDING_PAYMENT --> PAYMENT_UNKNOWN: provider timeout
    PAYMENT_UNKNOWN --> CONFIRMED: authorization verified
    PAYMENT_UNKNOWN --> PAYMENT_FAILED: authorization absent/declined
    PAYMENT_FAILED --> CANCELLED: release reservation
    CONFIRMED --> [*]
    REJECTED --> [*]
    CANCELLED --> [*]
```

`PENDING_INVENTORY` is not an order confirmed to have stock. It is a request currently in progress. When `StockReserved` arrives, the workflow advances to the next step. When `ReservationRejected` arrives, the workflow ends or offers alternatives.

### 6.1. Events Start Processes; Commands Execute Decisions

A workflow can operate as follows:

1. Sales saves Order in `PENDING_INVENTORY` status.
2. Sales writes `OrderSubmitted` to the outbox in the same transaction.
3. The Process Manager receives the event and sends `ReserveStock` command to Inventory.
4. Inventory checks and reserves atomically.
5. Inventory returns the result or emits `StockReserved`/`StockReservationRejected` after commit.
6. The Process Manager updates workflow state and orchestrates the next step.

In this workflow, events serve to trigger work and communicate outcomes. Invariants are not delegated to arbitrary consumers to guard; Inventory still performs the reservation decision inside its own boundary.

### 6.2. Publish Only Facts Accurate to Current State

If an order is awaiting inventory, do not emit `OrderConfirmed`. Emit `OrderSubmitted` or `OrderPendingInventory`. Event names must describe what actually happened.

## 7. Sagas and Compensations Do Not Replace Invariants

A Saga/Process Manager orchestrates a workflow spanning multiple local transactions. When a later step fails, the workflow can run compensating actions for earlier steps.

For example:

1. Inventory reserves successfully.
2. Payment authorization is declined.
3. Workflow sends `ReleaseStock` to release the reservation.
4. Sales transitions Order to the appropriate status.

Compensation is a new business action, not a physical rollback of history. It can fail, arrive late, or require retries. Thus, compensation is not a license to allow invariant violations and hope to fix them later.

If the invariant is "do not confirm an order until stock is reserved", the Saga must keep Order pending until Inventory accepts. If the business permits backorders, that is a different rule and should be modeled explicitly.

### 7.1. Compensation Handles Accepted Side Effects

Refunding after capture, releasing a reservation after payment decline, or cancelling a shipment request are examples of compensation. They unwind a previously valid action within a larger halted workflow.

### 7.2. Compensation Cannot Make Original Outcomes Never Have Happened

If two orders were confirmed for one final product, sending a cancellation event afterward does not erase the customer experience, notifications, or obligations already created. Compensation limits damage, yet does not turn a flawed initial design into proper invariant protection.

## 8. Outbox Guarantees Reliable Event Publishing, Not Invariant Protection for the Producer

Transactional Outbox records domain changes and messages to publish within the same local transaction. This avoids situations where the database commits yet messages are lost, or messages go out while the transaction rolls back.

```mermaid
flowchart LR
    CMD[Command] --> APP[Application]
    APP --> AGG[Aggregate checks invariant]
    AGG --> TX[Local transaction]
    TX --> DB[(Domain data)]
    TX --> OB[(Outbox record)]
    OB --> PUB[Publisher]
    PUB --> BUS[Message broker]
    BUS --> CON[Consumer]
```

Outbox only records events after the local transaction accepts the change. It does not make an unchecked decision correct. If the producer confirms two invalid orders and writes two events to the outbox, the outbox will publish them reliably—yet the business data is already wrong.

### 8.1. Inbox and Idempotency Handle Duplicate Messages

Consumers can store processed event IDs or use operation IDs to ensure the same command does not cause side effects repeatedly. This protects against duplicates, not invariants like available quantity or credit limits.

### 8.2. Consumers Should Check Versions or Sequences When Needed

If a projection depends on order, consumers must detect stale events or missing sequences. Yet not every event requires global ordering; semantics and partition keys should be defined per aggregate or business key.

## 9. Event Sourcing Does Not Automatically Solve Every Invariant Either

Event Sourcing persists event streams as the authoritative data source and commonly uses per-stream optimistic concurrency. It can protect invariants within a single aggregate stream if commands are handled and appended with an expected version.

However:

- single-stream concurrency control does not automatically protect invariants spanning multiple streams;
- two aggregates can both read a stale projection and make incompatible decisions;
- appending an event successfully does not prove other contexts have updated;
- asynchronous projections should not serve as the decision source for mandatory invariants if they can be stale.

For example, two separate reservation event streams do not automatically enforce total reservations against capacity. You need an aggregate/stream owning allocation, an atomic counter, or an appropriate serialization/constraint mechanism.

### 9.1. Event Store and Read Projections Serve Different Roles

The event store holds authoritative history. Projections are built from events for querying or analytics. If a projection lags, it is not a reliable source for deciding a new reservation when an invariant demands immediate truth.

### 9.2. Expected Version Protects Only the Defined Scope

Optimistic concurrency protects the stream being appended to. It does not create an atomic transaction across Sales, Inventory, and Payment. Identify precisely which aggregate and consistency boundary owns each invariant.

## 10. Classify Rules Before Choosing Events

Not every business rule needs to be synchronous. Distinguish:

| Rule Type | Example | Suitable Handling |
|---|---|---|
| Immediate mandatory invariant | Do not reserve beyond available stock | Atomic operation/transaction at Inventory owner |
| Intra-aggregate invariant | Delivered order cannot return directly to DRAFT | Aggregate behavior and state transitions |
| Cross-context prerequisite | Confirm order only after reservation is accepted | Command to owner; workflow keeps pending status if asynchronous |
| Accepted eventual consistency | Search index updates after product price changes | Asynchronous events and projections |
| Notification | Send email after `OrderConfirmed` | Consumer processes event after commit |
| Analytics | Update revenue reports | Event stream/projections/batch per requirements |
| Coordinating policy | When reservation expires, invite next person | Domain event + policy/process manager with explicit state |

One rule may have multiple parts. For instance, "send a waitlist invite when a spot opens" can run asynchronously, yet creating the reservation for the invited person still checks capacity atomically.

## 11. Example Implementing Inventory with Proper Command and Event Roles

A simple contract:

```java
public record ReserveStock(
    ReservationId reservationId,
    ProductId productId,
    Quantity quantity,
    OrderId orderId
) {}

public sealed interface ReservationResult {
    record Accepted(ReservationId reservationId)
        implements ReservationResult {}

    record Rejected(String reasonCode)
        implements ReservationResult {}
}
```

Inventory application service orchestrates:

```java
public ReservationResult reserve(ReserveStock command) {
    return transaction.execute(() -> {
        var existing = reservations.find(command.reservationId());
        if (existing.isPresent()) {
            return existing.get().sameRequest(command)
                ? new ReservationResult.Accepted(existing.get().id())
                : new ReservationResult.Rejected("IDEMPOTENCY_KEY_REUSED");
        }

        StockItem stock = stocks.loadForUpdate(command.productId());
        Reservation reservation = stock.reserve(
            command.reservationId(), command.quantity(), clock.instant());

        reservations.save(reservation);
        stocks.save(stock);
        outbox.addAll(stock.pullDomainEvents());

        return new ReservationResult.Accepted(reservation.id());
    });
}
```

The code above is illustrative. In a real system, ensure idempotency records, stock updates, reservations, and outbox sit within an appropriate transaction; locking or atomic updates must match database and throughput needs. If the transaction hits a conflict, the application must reload and evaluate the command against the new state.

### 11.1. Why Does the Command Result Matter?

Sales needs to know whether Inventory accepted or rejected so it can decide whether Order can be confirmed. `ReservationResult` returns the owner's decision. The `StockReserved` event after commit can serve other consumers, while the command result answers the synchronous use case.

### 11.2. When Results Cannot Be Awaited Synchronously, Use a Pending Workflow

If Inventory only accepts commands via a broker, Sales must store a pending status and await the outcome event. Timeouts or message delays must never turn into fake confirmations or rejections. The workflow needs operation IDs, deadlines, retries, and reconciliation.

## 12. Common Ways to Protect Invariants

Choose mechanisms based on scope and consistency requirements.

### 12.1. Aggregate Transaction

Suitable when invariants reside within one Aggregate and the Aggregate can be loaded/saved in a single transaction. Domain behavior checks before mutating state.

### 12.2. Optimistic Locking

Suitable when contention is moderate and version conflicts can be detected. Conflicting commands must be re-evaluated against the new state.

### 12.3. Pessimistic Locking or Atomic Database Operations

Suitable when updates to a resource must be serialized or when an atomic conditional update is simpler than load-then-write. Consider lock duration, deadlocks, and throughput.

### 12.4. Unique/Check Constraints

Suitable for enforcing uniqueness or data limits at the database level—for example, at most one active reservation per seat, or non-negative available quantity. The domain layer still needs to translate constraint violations into appropriate business outcomes.

### 12.5. Reservation/Hold

Suitable when a context must temporarily hold resources before a larger workflow finishes. Reservations must have explicit identity, owner, quantity, expiry, status, and release/confirm rules.

### 12.6. Process Manager/Saga

Suitable for orchestrating multiple local transactions when eventual consistency is acceptable. Workflows maintain state, track timeouts, and send compensations when needed. They do not replace atomic invariant protection at each owner.

## 13. Testing to Catch Misused Events

Tests must prove invariants hold under realistic conditions, not merely prove that events are emitted.

### 13.1. Unit Tests for Domain Behavior

- Valid reservations decrease available quantity and create a reservation.
- Reservations exceeding available quantity are rejected.
- Expired reservations cannot be confirmed.
- Released reservations cannot be confirmed through the normal flow.
- Rejected actions do not produce `StockReserved` events.

### 13.2. Integration Tests for Concurrency

Initialize one available unit, run two concurrent transactions each reserving one unit. Exactly one reservation must be accepted and available quantity must remain non-negative.

Unit-testing two objects in memory is not sufficient proof. Test actual database isolation, locking, or atomic updates.

### 13.3. Testing Message Delivery and Consumers

- Outbox is written in the same transaction as domain changes.
- Publishers can retry without losing events.
- Consumers handle duplicate messages idempotently.
- Stale or out-of-order events are handled per policy.
- Consumer failures do not lose workflow state.
- Replay/reconciliation can detect projection or workflow drift.

### 13.4. Testing Intermediate State Semantics

If using an eventual workflow, test that an Order in `PENDING_INVENTORY` is not displayed as confirmed. Only once `StockReserved` is verified does the workflow transition appropriately. When reservation is rejected, no `OrderConfirmed` is produced.

### 13.5. Testing Timeouts and Unknown Outcomes

Simulate Inventory committing a reservation while the response is lost. Retrying with the same reservation ID must return the same outcome without decrementing stock a second time. Similarly for Payment, timeouts must not become declines before querying the provider.

## 14. Signs a Design Is Using Events in the Wrong Role

- Producer emits an event and treats the action as succeeded without checking invariants.
- Consumer rejects afterward even though producer already published a confirmed status.
- An eventual-consistency projection is used as the decision source for mandatory stock/credit/capacity rules.
- An event handler is the sole barrier preventing invalid states, without atomicity or concurrency control.
- The system relies on global message ordering that the broker does not guarantee.
- Retries create new reservations/payments because there is no stable idempotency key.
- Compensation is treated as a substitute for pre-commit checks.
- Event names describe intent (`ReserveStock`) rather than a fact that occurred (`StockReserved`).
- Unit tests only assert event publishing without testing invariants under concurrency.
- One context directly updates another context's tables to handle events faster.

When seeing these signs, trace back to the questions: who holds decision authority, when must the invariant hold, and what mechanism guarantees it?

## 15. How to Review an Event-Driven Design

In a design review, trace a concrete command:

1. Write the invariant as one verifiable sentence.
2. Identify the module/aggregate owning the invariant.
3. Identify the exact moment the action is considered accepted.
4. Verify checking and updating sit inside one consistency boundary.
5. Check concurrency: what happens when two requests run simultaneously?
6. Specify the conditions required before emitting the event.
7. Check whether consumers are permitted to lag.
8. Check duplicates, out-of-order delivery, retries, and dead-lettering.
9. For asynchronous workflows, define pending states, timeouts, and recovery.
10. Distinguish compensation from prevention.
11. Write corresponding unit, integration, and contract tests.
12. Have domain experts confirm the semantics of states and customer commitments.

## 16. Decision Table: Synchronous or Asynchronous?

| Question | If Yes | Usually Suitable Approach |
|---|---|---|
| Can the action be accepted only if the invariant already holds right now? | Yes | Check at owner via transaction/atomic operation/locking/constraint |
| Does the caller need the outcome immediately to decide the next step? | Yes | Synchronous command API or equivalent authoritative result |
| Does the business accept a pending status while waiting? | Yes | Asynchronous workflow with pending state and outcome event |
| Does the consumer only update screens or reports after commit? | Yes | Events and eventual-consistency projections |
| Is the action a notification that does not affect the initial decision? | Yes | Publish event after commit |
| Does the workflow span multiple local steps with compensation? | Yes | Saga/Process Manager, with each owner still guarding its own invariants |

This is not an automatic technology selector. Consider domain semantics, latency, failure modes, and the consistency level the business demands.

## 17. Misconceptions to Avoid

**"Using events provides loose coupling, so it is better."** Events reduce direct-call coupling yet increase eventual consistency, retries, and observability needs. They fit when semantics permit delayed handling.

**"Having events guarantees consistent data."** Events only record facts or carry information. Invariants are only protected if decision-makers enforce and commit properly.

**"If the consumer rejects, the producer can roll back."** Consumers typically run in separate transactions. A cancellation event or compensation is a new action, not an atomic rollback of the original transaction.

**"Outbox solves all event problems."** Outbox solves reliability between local commit and publishing. It does not solve overselling, duplicate side effects, or wrong event semantics.

**"Event Sourcing prevents all race conditions."** Expected versions protect individual streams. Cross-stream invariants still require other consistency mechanisms.

**"Just use a Saga to enforce cross-context invariants."** Sagas coordinate progress and compensations. Each context must still protect invariants within its own scope.

**"Timeout means the command failed."** A timeout only means the caller did not receive a response in time. The outcome may already have committed; query/retry using the same operation ID.

**"We can emit `OrderConfirmed` first and fix it if stock runs out."** Valid only if the domain explicitly defines a revocable commitment and customers accept those semantics. Otherwise, stay in a pending state until mandatory conditions are satisfied.

## 18. Evaluation Checklist

Before using events in a workflow with critical invariants, verify:

- Is the invariant written clearly and verifiably?
- Who owns the authoritative data and decision?
- At what moment is the action considered accepted?
- Is the invariant checked before committing/announcing the result?
- Do transactions, locking, optimistic versions, or constraints protect concurrency?
- Do events describe facts that happened rather than unexecuted requests?
- Are events published only after local commit?
- Are outbox/inbox and idempotency designed around failure modes?
- Can consumers handle delayed, duplicate, or out-of-order events?
- Are projections prevented from being misused as decision sources for mandatory invariants?
- If eventual consistency is accepted, are pending states clear to users and systems?
- Are timeouts/unknown outcomes distinguished from declines/rejections?
- Are Saga states, timeouts, retries, and compensations explicit?
- Is compensation distinguished from prevention or atomic rollback?
- Do tests cover concurrency at real persistence boundaries?
- Have domain experts confirmed the semantics of states and commitments?

## 19. Self-Check Questions

1. Distinguish invariant, command, and domain event using the stock reservation example.
2. Why cannot asynchronous events alone protect an invariant that must hold at command acceptance time?
3. What bug can occur when two requests both read `available = 1` if only `OrderPlaced` is emitted?
4. Who should own the stock reservation decision, and which mechanisms can protect it under concurrency?
5. Why does a timeout not mean reservation or payment failed?
6. When is `PENDING_INVENTORY` the right modeling choice?
7. How does Saga compensation differ from invariant prevention?
8. What problem does Transactional Outbox solve, and what does it not solve?
9. What scope does Event Sourcing with expected version protect?
10. Distinguish immediate mandatory invariants from business-accepted eventual consistency.

## Conclusion

Events let components react to facts that occurred, yet do not replace protecting invariants at decision time. When an action is valid only if a mandatory condition already holds, the module owning the data must check and update using a sufficiently atomic consistency mechanism—such as an Aggregate transaction, optimistic locking, atomic database operation, or constraint. If the business accepts asynchronous processing, honestly model pending states, workflows, timeouts, and recovery; only emit confirmation events after corresponding conditions are met. Outbox, idempotency, and Sagas make distributed workflows more reliable, yet each solves a distinct problem. Reviewing invariants, owners, and action-acceptance timing keeps events in their proper role without turning consistency bugs into cleanup work later.

# Avoiding Using Events to Hide Mandatory Same-Transaction Invariants

Domain Events allow parts of a system to react to a business fact that has happened. When an order is placed, related components can receive `OrderPlaced` to update reports, send notifications, or initiate inventory reservation. This reduces direct coupling between components and supports coordination across bounded contexts.

However, events cannot replace checking a mandatory invariant that must hold true at the exact moment an operation is committed. If an order is not allowed to be confirmed without order lines, emitting `OrderConfirmed` and waiting for an event handler to inspect the line list is too late: invalid state may already be saved and other systems may have already reacted. An asynchronous event cannot enforce a condition that must hold within the same transaction.

This lesson focuses on distinguishing synchronous invariants from asynchronous reactions, identifying where rules are owned, designing suitable transactions and Aggregates, and using Domain Events, transactional outboxes, and sagas in their proper roles.

## 1. An Invariant Is a Condition That Must Always Hold True

An invariant is a business rule defining which states are considered valid. It is not merely an input validation in the user interface. Invariants must be protected wherever state mutations are authorized, so every call path obeys the exact same rule.

Examples in an e-commerce system:

- A placed order must have at least one valid order line.
- An order line's quantity must be greater than 0.
- A SKU appears at most once in an order if the model mandates aggregating quantities by SKU.
- Available stock cannot be negative.
- A payment cannot be captured for more than the remaining balance due.
- An order already handed over for delivery cannot be cancelled via a pre-delivery cancellation flow.

Invariants often attach to a specific state or state transition. For example, a draft order can be empty, whereas transitioning to `PLACED` requires at least one order line. The precise rule is "a placed order must have lines," not necessarily "every Order object at every moment must have lines." Distinguishing when rules apply keeps the model flexible yet business-accurate.

### 1.1. Invariants Differ From UI Validation

The UI can check that quantity is greater than 0 to give quick feedback to users. However, clients can be bypassed, and data can arrive from other APIs, message queues, or batch jobs. UI validation only improves user experience; invariants must still be protected in the domain model or authoritative write mechanism.

### 1.2. Invariants Differ From Post-Event Reactions

An invariant decides whether a change is permitted to happen. A policy or event handler describes how the system reacts after a business fact has occurred. The two are related, yet differ in timing and responsibility.

| Question | Invariant | Event Reaction |
|---|---|---|
| Purpose | Prevents invalid state from committing | Performs follow-up work triggered by an event |
| Timing | Before or while the change commits | After the event is created; possibly after commit |
| Ownership | Aggregate or authoritative decision-making component | Event handler, policy, process manager, or consumer |
| On failure | Change is rejected or transaction rolls back | Retry, record failure, compensate, or reprocess |
| Example | Disallow confirming an empty order | Send email after order is placed |

## 2. Why Using Events to Check Invariants Is Dangerous

Suppose `Order.confirm()` changes status to `CONFIRMED` and then emits `OrderConfirmed`. A handler receives the event and checks whether the order has lines. If not, the handler attempts to change the order to `REJECTED`.

This design leaves a window during which invalid state exists. During that window:

- The API may return a successful confirmation response.
- Another consumer may send a confirmation email or create a shipping request.
- Dashboards may display the order as confirmed.
- The checking handler may fail or never execute.
- Events may be delayed, redelivered, or processed out of order.

Correcting state afterward cannot undo every effect that already occurred. That is why you should not emit a success event first and check mandatory conditions later.

### 2.1. Wrong Example: Confirm First, Check Later

```text
// Wrong example: invariant is checked in an asynchronous handler.
public void confirm() {
    status = OrderStatus.CONFIRMED;
    eventBus.publish(new OrderConfirmed(id));
}

// Consumer runs after state has been published.
public void on(OrderConfirmed event) {
    Order order = orders.findById(event.orderId()).orElseThrow();
    if (order.lines().isEmpty()) {
        order.reject();
        orders.save(order);
    }
}
```

The handler is trying to clean up the aftermath of a decision that should have been rejected from the start. Once `OrderConfirmed` has been published externally, other consumers may already believe the order was genuinely confirmed.

### 2.2. Variations Still Have Problems

Renaming the event to `OrderConfirmationRequested` does not solve the issue if the system still persists `CONFIRMED` before checking. Making the consumer synchronous is still rarely a good design if a mandatory rule gets hidden inside an implicit handler whose execution order and transaction participation are unclear.

If a rule must be satisfied before commit, express it as an explicit Aggregate behavior or synchronous validation step inside an authoritative use case. Events can announce the outcome once the decision has been made.

## 3. Protecting Invariants Inside the Aggregate

An Aggregate is the consistency boundary for a group of domain objects. The Aggregate Root is the external entry point and is responsible for protecting the group's invariants. Rules that must hold simultaneously within a single operation should sit at a boundary capable of checking and mutating them consistently.

For example, `Order` owns its lines and order status. The rule "an order must have at least one line when placed" belongs to the `place()` behavior of the Aggregate Root.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.UUID;

record OrderId(UUID value) {}

record OrderLine(String sku, int quantity) {
    OrderLine {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("SKU is required");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be greater than 0");
        }
    }
}

enum OrderStatus {
    DRAFT,
    PLACED,
    CONFIRMED
}

record OrderPlaced(OrderId orderId) {}

final class Order {
    private final OrderId id;
    private final List<OrderLine> lines = new ArrayList<>();
    private OrderStatus status = OrderStatus.DRAFT;

    Order(OrderId id) {
        this.id = Objects.requireNonNull(id);
    }

    public void addLine(OrderLine line) {
        ensureDraft();
        lines.add(Objects.requireNonNull(line));
    }

    public OrderPlaced place() {
        ensureDraft();
        if (lines.isEmpty()) {
            throw new IllegalStateException("Cannot place an empty order");
        }

        status = OrderStatus.PLACED;
        return new OrderPlaced(id);
    }

    private void ensureDraft() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException("Only draft orders can be modified");
        }
    }
}
```

Here, `place()` checks the invariant before transitioning state. If the order is empty, the method throws and the status remains `DRAFT`. The `OrderPlaced` event is created only after the condition is satisfied.

This concise example omits Aggregate persistence, durable event publishing, and concurrency handling. The `OrderPlaced` value is returned so the application layer can write it to the outbox in the same transaction; do not send it directly to a broker before the transaction commits. In real applications, all changes and event recording must sit within a clearly bounded transaction.

### 3.1. Do Not Move Invariants to Application Services Out of Convenience

Application Services coordinate use cases, yet intrinsic Aggregate invariants should be protected by the Aggregate itself. If you only check `if (order.lines().isEmpty())` in the handler before calling `order.place()`, another call path may forget the check.

An Application Service can validate data needed for orchestration, call domain services, or fetch information from another context. However, conditions governing the Aggregate's internal state must be enforced where that state is owned.

### 3.2. Bring Required Data Into the Aggregate Before Deciding

An Aggregate can only protect invariants for which it has sufficient data and decision authority. If a rule depends on mandatory information from elsewhere, define the verification mechanism and desired consistency level clearly. Do not emit a success event assuming a consumer will supply missing facts later.

## 4. Transactions Are the Commit Boundary for Mandatory Changes

A transaction groups data changes into an atomic commit-or-rollback unit according to the datastore's mechanism. For a use case protecting invariants, the usual sequence is:

1. Start transaction.
2. Load Aggregate Root and required data.
3. Invoke business behavior to check invariants and mutate state.
4. Save Aggregate.
5. Write publishable events to the outbox in the same transaction if using a transactional outbox.
6. Commit transaction.
7. After commit, the publisher sends events to the message broker or consumers.

If invariant validation fails, the transaction does not commit business changes. If outbox insertion fails, the transaction also rolls back so new state never exists without the event record to be published.

```mermaid
flowchart TD
    A[Start transaction] --> B[Load Aggregate Root]
    B --> C[Invoke behavior and check invariants]
    C --> D{Valid?}
    D -->|No| E[Rollback / reject command]
    D -->|Yes| F[Save Aggregate]
    F --> G[Write event to Outbox]
    G --> H[Commit transaction]
    H --> I[Publisher reads Outbox]
    I --> J[Publish event after commit]
```

Transactional outbox guarantees that business changes and event-publishing records are written in the same transaction within a supporting datastore. It solves "database committed but message not sent" at the durable persistence level. It does not replace invariant checks, nor does it guarantee consumers receive events strictly once.

## 5. Domain Events Should Announce Established Facts

A Domain Event expresses a business fact that has occurred, typically named in the past tense such as `OrderPlaced`, `PaymentAuthorized`, or `InventoryReserved`.

An event should be created only after the Aggregate or authoritative component confirms the action succeeded. Events are neither requests for action nor places to defer conditions that must be verified before commit.

| Component | Meaning | Example |
|---|---|---|
| Command | Request to perform an action | `PlaceOrder` |
| Invariant | Condition that must hold for the action to be accepted | A placed order must have at least one line |
| Domain Event | Fact that has occurred | `OrderPlaced` |
| Policy | Rule reacting to an event | When an order is placed, request stock reservation |
| Integration Event | Information published across an integration boundary | `OrderPlacedV1` |

An internal Domain Event can trigger multiple reactions. However, if a reaction fails, clarify whether that failure rolls back the original transaction or is work that can be retried after commit. Do not leave this ambiguous.

### 5.1. Synchronous and Asynchronous Domain Events

Synchronous event handlers in the same process can run before the transaction ends. If the handler shares the same transaction and errors propagate back to trigger rollback, it can participate in the synchronous operation. Even so, using handlers as a hiding place for invariants still makes the flow hard to follow: readers must discover which handlers exist, in what order they run, and whether they share the transaction.

For core invariants, prefer explicit behavior on Aggregates or domain services before commit. Use synchronous event handlers for internal reactions only when separating handlers genuinely clarifies the model and transaction contracts are explicit.

Asynchronous events processed after commit fit work that can tolerate delays or retries, such as sending emails, updating read models, generating reports, or initiating workflows in other bounded contexts. They cannot retroactively make an already-committed invalid state valid.

### 5.2. Do Not Publish Success Events Before Commit

If an event is sent to a broker before the database transaction commits, consumers may process an event whose source data ultimately rolls back. This creates inconsistent information.

You can publish after commit using callbacks, yet if the application crashes between commit and publish, the event can be lost. Transactional outbox closes that gap by writing the event in the same transaction and having a separate publisher send it after commit.

## 6. When Invariants Span Multiple Aggregates

A hard question arises when a business rule spans multiple Aggregates. For instance, an order can only be confirmed once inventory is reserved and payment is authorized. `Order`, `Inventory`, and `Payment` may be separate Aggregates or bounded contexts.

First, distinguish two kinds of rules:

- **Internal invariants:** must be protected immediately inside an Aggregate and its transaction. For example, `Inventory` must not reserve more quantity than is available to allocate.
- **Cross-Aggregate coordination conditions:** may require multiple steps, contexts, and processing time. For example, an order transitions to `CONFIRMED` only after receiving stock reservation and payment authorization outcomes.

If the business requires all parts to commit atomically in a single transaction, re-examine Aggregate boundaries, transaction boundaries, or data mechanisms. Do not pretend asynchronous events create atomicity across multiple systems.

### 6.1. Cases That Must Hold Immediately

Suppose two records in the same database participate in a mandatory invariant, and the business allows zero moments where the invariant is violated. A synchronous transaction spanning the changes, locking or proper optimistic concurrency, and database constraints where appropriate may be required.

At the same time, evaluate whether those objects actually belong to the same Aggregate. If they must always change atomically to protect a rule, placing them inside the same consistency boundary can simplify the model. If they have independent lifecycles and ownership, understand the cost of cross-Aggregate transactions.

### 6.2. Cases Accepting Multi-Step Workflows

If the business accepts intermediate states, a saga or process manager can coordinate multiple Aggregates. In that case, the model must explicitly represent waiting states and failure outcomes.

For example, after `OrderPlaced`, the workflow sends `ReserveInventory`. Upon receiving `InventoryReserved`, it sends `AuthorizePayment`. Only upon receiving `PaymentAuthorized` does Ordering send `ConfirmOrder`. If reservation or payment fails, the workflow transitions to an appropriate failure branch and can issue compensating commands.

Crucially: an order in `PENDING_CONFIRMATION` state must not be called `CONFIRMED`. The intermediate state expresses the truth that the workflow has not yet satisfied all conditions.

## 7. Example: Reserving Stock Without Overselling

Suppose the warehouse has 5 available units of a product. Two customers simultaneously order 4 units each. Both screens may read available stock as 5. If the system only checks via a query and then emits `InventoryReservationRequested`, both requests could be accepted based on the same stale data.

### 7.1. Wrong Approach: Checking via Event After Accepting the Request

```java
// Unsafe if relying only on previously read counts.
public void reserve(ReserveInventory command) {
    eventBus.publish(new InventoryReservationRequested(
        command.sku(), command.quantity()
    ));
}

public void on(InventoryReservationRequested event) {
    // Consumer only checks stock after the request was emitted.
    // Two consumers or two executions can race against each other.
}
```

The `InventoryReservationRequested` event only indicates a request, not the fact that stock was reserved. If the system marks the order confirmed based on this request, it can oversell inventory.

### 7.2. Right Approach: Inventory Validates and Mutates in a Concurrency-Controlled Transaction

Inventory's Aggregate or authoritative write mechanism must check available quantity right when handling the command. Example logic inside the Aggregate:

```java
import java.util.UUID;

record Sku(String value) {
    Sku {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("SKU is required");
        }
    }
}

record ReservationId(UUID value) {}
record InventoryReserved(ReservationId reservationId, Sku sku, int quantity) {}

final class InsufficientStock extends RuntimeException {
    InsufficientStock(Sku sku, int available, int requested) {
        super("Insufficient stock for " + sku.value()
            + ": available " + available + ", requested " + requested);
    }
}

final class StockItem {
    private final Sku sku;
    private int onHand;
    private int reserved;

    StockItem(Sku sku, int onHand, int reserved) {
        if (onHand < 0 || reserved < 0 || reserved > onHand) {
            throw new IllegalArgumentException("Invalid stock quantities");
        }
        this.sku = sku;
        this.onHand = onHand;
        this.reserved = reserved;
    }

    InventoryReserved reserve(ReservationId reservationId, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Reserved quantity must be greater than 0");
        }

        int available = onHand - reserved;
        if (quantity > available) {
            throw new InsufficientStock(sku, available, quantity);
        }

        reserved += quantity;
        return new InventoryReserved(reservationId, sku, quantity);
    }
}
```

The `reserve()` behavior checks and increments the reserved quantity within the same Aggregate mutation. Under concurrent requests, loading the Aggregate, invoking the method, and saving requires optimistic locking or appropriate locking so two transactions cannot overwrite each other's result. A database constraint or conditional update statement can also serve as an extra layer of protection.

Illustrative SQL conditional update:

```sql
UPDATE stock_item
SET reserved = reserved + :quantity,
    version = version + 1
WHERE sku = :sku
  AND on_hand - reserved >= :quantity
  AND version = :expectedVersion;
```

The application checks the affected row count. If zero rows updated, the request could not reserve under the current state and must reload or return an appropriate failure result. SQL must be tailored to the actual schema and concurrency strategy.

Only after the reservation transaction commits successfully does the system record and publish `InventoryReserved`. If stock is insufficient, the command is rejected or returns a domain outcome like `InventoryReservationRejected`; no success event is emitted.

### 7.3. Order Waits for Outcomes Instead of Confirming Prematurely

The coordination flow can be illustrated as:

```mermaid
sequenceDiagram
    participant C as Customer
    participant O as Ordering
    participant I as Inventory
    participant P as Payment
    C->>O: PlaceOrder
    O->>O: Check Order invariants
    O-->>O: Persist PENDING_CONFIRMATION state
    O-->>I: ReserveInventory
    I->>I: Check and reserve stock in transaction
    I-->>O: InventoryReserved
    O-->>P: AuthorizePayment
    P->>P: Process authorization in Payment
    P-->>O: PaymentAuthorized
    O->>O: Verify confirmation conditions
    O-->>C: OrderConfirmed
```

If Inventory returns `InventoryReservationRejected`, Ordering can transition the order to `REJECTED` or another pending status. If Payment fails after stock was already reserved, the saga can send `ReleaseInventory`. State names and compensating behaviors must reflect actual business policies.

## 8. Sagas and Compensation Do Not Replace Local Invariants

A saga or process manager coordinates a workflow composed of multiple local transactions. Each step performs a change within its owning Aggregate or context, then emits an event so the next step proceeds. If a step fails, the saga can trigger compensating actions.

Example order workflow:

1. Ordering records the order in a pending state.
2. Inventory reserves stock and emits `InventoryReserved`.
3. Payment authorizes payment and emits `PaymentAuthorized`.
4. Ordering confirms the order after verifying the required outcomes.
5. If payment fails, the saga sends `ReleaseInventory` to release reserved stock.

Each context must still protect its own invariants. Inventory must not reserve beyond available stock merely because the saga will check later. Payment must not capture more than the allowed amount merely because Ordering will reconcile later. Compensation handles the aftermath of a multi-step workflow; it does not legitimize a local transaction that violated an invariant.

### 8.1. Compensation Is Not Rollback

Rollback reverts uncommitted changes to pre-transaction state. Compensation is a new business action designed to offset an already-committed step. For instance, releasing reserved stock is a new action; it can fail, arrive late, or require retries.

Because compensation does not erase history, the model should honestly record intermediate events and states. Never pretend stock was never reserved if a reservation and subsequent release actually occurred.

### 8.2. Designing Idempotency and Duplicate Handling

Message brokers provide at-least-once delivery in many configurations. Consumers may receive the same event multiple times. Handlers must be idempotent, such as storing processed `eventId` values or using a unique `reservationId` so stock is not reserved twice.

Idempotency ensures duplicate messages are handled safely; it does not replace quantity invariants. Consumers must still verify write conditions where data is owned.

## 9. Outbox, Inbox, and Event Processing Order

When events must be emitted outside the process, two common risks appear:

- Database commits successfully yet the application crashes before publishing, losing the event.
- Event is published yet the database transaction rolls back, causing consumers to receive a fact that never committed.

Transactional outbox resolves the first risk and prevents the second by writing an outbox record in the same transaction as Aggregate changes. A publisher reads committed records and sends them to the broker.

Outbox generally provides at-least-once delivery, as the publisher may send successfully and crash before marking sent. Consumers should use an inbox or deduplication mechanism to handle duplicates. Additionally determine:

- Does the event need ordering by Aggregate ID?
- How do consumers handle stale events arriving after newer ones?
- How are event schemas versioned?
- When a consumer fails persistently, who monitors and handles dead-lettered messages?
- Can events be replayed or projections rebuilt?

These mechanisms make event exchange more reliable, yet do not turn events into tools for protecting pre-commit invariants.

## 10. When Can Synchronous Event Handlers Join a Transaction?

Not every event handler must run asynchronously. A domain event can be dispatched synchronously in the same process. If the handler runs in the same transaction, uses the same transaction manager, and errors propagate back for rollback, handler changes can commit or roll back together.

However, evaluate carefully:

- Is handler execution order deterministic?
- Does the handler call external systems or perform non-rollbackable operations?
- Does the handler prolong the transaction or hold locks for long?
- Can readers clearly see the mandatory condition in the use case flow?
- Would calling a domain service or explicit method be clearer than a hidden event handler?

If a mandatory condition must hold for a command to succeed, prefer expressing it explicitly in the Aggregate or authoritative application/domain service. Synchronous handlers can fit decoupled internal reactions, but should not be the sole place readers must search to understand invariants.

## 11. How to Determine Which Aggregate Owns an Invariant

When identifying a rule that must be protected, ask in turn:

1. Which state can cause the rule to be violated?
2. Which context or Aggregate owns that state?
3. Is sufficient data available at the owner to validate the rule?
4. Which changes must commit atomically to uphold the rule?
5. Can related state be grouped into one Aggregate without creating an oversized Aggregate?
6. If spanning multiple Aggregates, does the business accept intermediate states?
7. If accepted, how are waiting states, failures, and compensation modeled?
8. If not accepted, what transaction/concurrency control or boundary changes are required?

```mermaid
flowchart TD
    A[Business rule identified] --> B{Must hold immediately at commit?}
    B -->|No| C[Evaluate events and eventual consistency workflow]
    B -->|Yes| D[Identify state owner]
    D --> E{Does one Aggregate have enough data and authority?}
    E -->|Yes| F[Protect invariant in Aggregate behavior]
    E -->|No| G{Can a synchronous transaction be used?}
    G -->|Yes| H[Design clear transaction and concurrency control]
    G -->|No| I[Prevent successful commit; review boundaries or policies]
    C --> J[Model waiting states, errors, and compensation]
    F --> K[Commit changes and record events durably]
    H --> K
    J --> L[Publish events after commit and handle retries]
```

This diagram is an analytical guide. If a mandatory invariant cannot be protected within an Aggregate or a feasible transaction, that may signal the business model or policy needs clarification.

## 12. Common Mistakes

- **Emitting a success event before checking invariants:** invalid state may already commit and be consumed elsewhere.
- **Using asynchronous events for mandatory validation:** retries or delayed processing do not enforce conditions at commit time.
- **Invoking hidden event handlers instead of Aggregate behavior:** critical rules become hard to find, hard to test, and unclear regarding transaction participation.
- **Publishing events before commit:** consumers can receive events from transactions that roll back.
- **Assuming outbox protects invariants:** outbox ensures durable event persistence and publishing; it does not decide whether business state is valid.
- **Relying on stale read data for decisions:** two concurrent requests can both pass checks and write conflicting results.
- **Confusing sagas with atomic transactions:** sagas coordinate multiple transactions and compensations; they do not make steps a single commit.
- **Using compensation to mask local invariant bugs:** compensating actions cannot substitute for rejecting invalid mutations up front.
- **Marking completion states too early:** recording `CONFIRMED` before mandatory conditions are genuinely satisfied.
- **Ignoring idempotency and event ordering:** duplicate processing by consumers can execute an action multiple times.
- **Cramming all cross-Aggregate rules into one large transaction:** can increase lock contention and coupling; review consistency boundaries.
- **Failing to distinguish domain events from integration events:** internal events and externally published contracts have different goals and schema lifecycles.

## 13. Checklist for Protecting Invariants and Using Events

Before finalizing a flow involving Domain Events, verify:

- [ ] Invariants are clearly articulated with explicit enforcement points.
- [ ] The Aggregate or authoritative component owns state and protects rules.
- [ ] Commands are rejected before commit if invariants are not satisfied.
- [ ] Success events are created only after valid business behavior.
- [ ] Transactions encompass mandatory changes and outbox records when needed.
- [ ] Events are not published before commit.
- [ ] Consumers implement suitable idempotency or deduplication.
- [ ] Cross-context steps have explicit waiting states and failure outcomes.
- [ ] Sagas have appropriate compensation and do not assume compensation always succeeds.
- [ ] Concurrency control prevents two requests from jointly violating invariants.
- [ ] Projections or read models are not used as invariant sources if they can lag.
- [ ] Synchronous handlers, transactions, and execution order are explicit.

## 14. Self-Check Questions

1. How does an invariant differ from UI validation and event reactions?
2. Why is emitting `OrderConfirmed` and then checking whether the order has lines too late?
3. Which Aggregate invariants must an Aggregate Root protect?
4. What does a transaction guarantee, and what does it not guarantee?
5. How does transactional outbox solve event loss? Why does it not replace invariants?
6. When a rule spans multiple Aggregates, how do you decide between a synchronous transaction and a saga?
7. Why are sagas and compensation not equivalent to rollback?
8. How can Inventory avoid over-reserving stock when two requests arrive concurrently?
9. Under what conditions can a synchronous event handler participate in a transaction, and why should invariants still be expressed explicitly?
10. If an order is waiting for stock reservation and payment, what status should be used and when may it transition to `CONFIRMED`?

## Conclusion

Domain Events communicate business facts and coordinate reactions after a change. They are not a mechanism for deferring checks on mandatory invariants that must hold within the same transaction. Invariants must be protected at the Aggregate or authoritative component before state commits.

When a workflow spans multiple Aggregates or bounded contexts, distinguish immediate mandatory conditions from steps that can complete progressively. Use transactions and concurrency control for parts needing immediate consistency; use events, outboxes, and sagas for coordination involving intermediate states, retries, and compensation. When the model clearly expresses decision timing and ownership, events make systems easier to coordinate without hiding critical rules.

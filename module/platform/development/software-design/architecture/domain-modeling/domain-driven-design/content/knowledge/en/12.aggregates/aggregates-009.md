# When a Use Case Involves Multiple Aggregates

In a Domain-Driven Design (DDD) system, a single use case may need to read or modify multiple aggregates. For example, processing an order may involve `Order`, `InventoryItem`, `Payment`, and `Customer`. Each aggregate protects the rules and state under its responsibility, while the use case coordinates them to achieve the user's goal.

This is where we must distinguish an **aggregate's consistency boundary** from a **use case's orchestration boundary**. The aggregate root protects invariants inside the aggregate. The application layer orchestrates the required aggregates, calls repositories to load each root, and determines the sequence of operations. If a workflow can be long-running or span multiple bounded contexts, domain events and a process manager/saga coordinate the asynchronous steps.

Do not bundle all objects into one large aggregate simply because they appear in the same use case. Nor should you assume every operation across multiple aggregates must use a single database transaction. How you coordinate depends on consistency requirements, business ownership, processing duration, and system boundaries.

## After This Lesson

You will be able to:

- Distinguish use cases, aggregate boundaries, and transaction boundaries.
- Explain why application services commonly coordinate multiple aggregate roots.
- Reference other aggregates by ID and access them through their respective repositories.
- Choose between a local transaction and an eventually consistent workflow.
- Use domain events, integration events, and process managers/sagas to coordinate long-running workflows.
- Design compensating actions, retries, timeouts, and idempotency.
- Recognize when aggregate boundaries should be revisited because invariants continually require protection together.

## 1. A Use Case Can Span Multiple Aggregates

An aggregate is the consistency boundary of a group of entities and value objects. The aggregate root is the external entry point for requesting changes to that group. A use case describes a larger goal the system must accomplish.

For example, a customer places an order with two products. To fulfill it, the system may need to:

- Check whether the customer is permitted to place an order.
- Create the `Order` aggregate and save lines with prices at placement time.
- Reserve quantities in one or more inventory aggregates.
- Request the `Payment` aggregate to authorize payment.
- Update order status once required steps complete.
- Create a shipping request once the order is confirmed.

Each part has its own rules. `Order` protects order lifecycle and data; `InventoryItem` protects available quantity; `Payment` protects payment status and amount. One use case can coordinate all of them without turning them into a single aggregate.

### Three Scenarios to Distinguish

A use case "involving multiple aggregates" can take one of the following forms:

1. **Reading multiple aggregates:** an order detail screen needs order details, customer profile, and payment status. No business changes occur.
2. **Updating multiple aggregates in a single local operation:** a transaction within the same bounded context updates an order and reserves stock in the same database.
3. **Orchestrating a workflow across multiple steps or bounded contexts:** create an order, wait for warehouse reservation, wait for payment gateway, and continue as events arrive.

These three cases have different consistency requirements. Reading multiple aggregates typically fits a query/read model. Local updates can use a short transaction if genuinely required. Long-running workflows generally require events and a stateful coordination mechanism.

## 2. Each Aggregate Protects Its Own Invariants

Each aggregate root must guarantee rules that always hold inside its boundary. Examples:

| Aggregate | Invariants That Can Be Protected |
| --- | --- |
| `Order` | Confirmed orders cannot add lines; lines must have valid quantities; only allowed statuses can cancel. |
| `InventoryItem` | Reserved quantity does not exceed allocatable quantity per policy; cannot release more than reserved. |
| `Payment` | Cannot capture more than authorized amount; total refunds do not exceed captured amount. |
| `CustomerAccount` | Blocked accounts cannot perform policy-prohibited actions. |

When a use case needs to modify an aggregate, it loads the root through a repository and invokes business-meaningful behavior. Callers should not pull a child entity from an aggregate and mutate it directly, nor set status fields manually to bypass invariants.

Example:

```java
Order order = orders.findById(orderId)
    .orElseThrow(() -> new OrderNotFoundException(orderId));

order.confirm(); // Order validates confirmation conditions itself
orders.save(order);
```

When stock reservation is needed, the application loads `InventoryItem` via `InventoryRepository` and invokes `reserve(...)`. `Order` does not mutate stock counts itself; `InventoryItem` does not decide order status itself.

### Do Not Turn an Aggregate Into a Giant Object Graph

One aggregate can reference another aggregate by identifier. For instance, `Order` holds `CustomerId` or `PaymentId` when a link is needed. It does not need to hold the full `Customer` or `Payment` object.

Using IDs allows each aggregate to be loaded and updated within its own boundary. It also avoids a single operation accidentally pulling a huge object graph into memory and mutating parts outside the current root's responsibility.

## 3. The Application Layer Coordinates Multiple Aggregates

An application service or command handler is the right place to coordinate a use case spanning multiple aggregates. It understands the use case goal and required sequence, while delegating invariant protection to each aggregate.

An orchestration flow typically includes:

1. Receive a command and identify the actor/use case.
2. Load each required aggregate root via its repository.
3. Invoke domain behaviors on each aggregate.
4. Decide which operations require the same transaction and which can be split into independent steps.
5. Save modified aggregates.
6. Record domain events or integration events to be published.
7. Return the result or processing status to the caller.

The application service should not duplicate rules like "never reserve beyond available stock" or "never capture beyond authorized amount." It invokes `inventory.reserve(...)` and `payment.capture(...)`, letting each aggregate enforce its own rules.

### Example: Synchronous Coordination Within the Same Bounded Context

Suppose orders and inventory belong to the same bounded context, share the same database, and the business requires allocation results to be immediately consistent within the operation. An application service can load both aggregates and update them in one local transaction:

```java
public final class AllocateOrderHandler {
    private final OrderRepository orders;
    private final InventoryRepository inventory;
    private final TransactionRunner transactions;

    public void handle(AllocateOrder command) {
        transactions.run(() -> {
            Order order = orders.findById(command.orderId())
                .orElseThrow(() -> new OrderNotFoundException(command.orderId()));

            for (OrderLineRequest line : order.linesToAllocate()) {
                InventoryItem item = inventory.findByProductId(line.productId())
                    .orElseThrow(() -> new ProductNotStockedException(line.productId()));

                item.reserve(line.quantity());
                inventory.save(item);
            }

            order.markAllocated();
            orders.save(order);
        });
    }
}
```

This is an illustrative example. Interfaces and data types are simplified. If any `InventoryItem.reserve(...)` fails, the transaction can roll back earlier local updates. `Order` and `InventoryItem` still protect their own invariants.

That transaction can be reasonable when aggregates share a bounded context and transactional resource, the number of updated aggregates is bounded, and the business demands an immediate result. However, if an order contains hundreds of items or inventory lives in another system, a large transaction increases lock duration, contention, and deployment coupling.

### Is a Transaction Spanning Multiple Aggregates Forbidden?

Do not turn the guideline "a transaction typically modifies only one aggregate" into an absolute technical law. It is a helpful design principle to keep aggregates small and reduce coupling. A local database transaction can update multiple aggregates when the business genuinely requires atomicity and the objects share a suitable operational boundary.

Before doing so, ask:

- Is there an invariant that genuinely requires atomic protection across those aggregates?
- Do the aggregates belong to the same bounded context and transactional resource?
- Are the number of aggregates and transaction duration bounded?
- Can the workflow be modeled as independent steps with waiting states instead?
- Would merging them into one aggregate make boundaries too large or create unreasonable coupling?

If operations frequently need to roll back together to uphold an invariant, current aggregate boundaries may be wrong. If only workflow coordination is required and the business accepts intermediate states, an asynchronous workflow is usually more fitting.

## 4. Referencing and Loading Aggregates Properly

### Repositories Center on Aggregate Roots

Repositories are normally defined per aggregate root, such as `OrderRepository`, `InventoryRepository`, and `PaymentRepository`. The application service uses each repository to load the needed root.

```java
Order order = orderRepository.findById(orderId).orElseThrow();
InventoryItem stock = inventoryRepository.findByProductId(productId).orElseThrow();
Payment payment = paymentRepository.findById(paymentId).orElseThrow();
```

Do not create `OrderLineRepository` merely because `OrderLine` is stored in a separate table if `OrderLine` is an internal entity of the `Order` aggregate. Modifying lines still goes through `Order` to protect order invariants.

### Hold References to Other Aggregates by ID

If `Order` needs to know which customer placed the order, it can hold `CustomerId`. When a use case needs customer info or behavior, the application loads `Customer` via `CustomerRepository`.

```java
public final class Order {
    private final OrderId id;
    private final CustomerId customerId;
    // Internal components of Order
}
```

This clarifies relationships and ownership. `Order` has no authority to modify customer account state; `Customer` has no authority to modify order lines.

### Do Not Call Repositories from Inside an Aggregate

An aggregate should operate on state and objects it owns. If `Order.confirm()` calls `InventoryRepository` or `PaymentGateway` directly, the domain model becomes coupled to infrastructure and transactions become hard to manage.

The application service loads the required aggregates and coordinates them. If a business rule requires computing across multiple inputs, a domain service can be used with supplied values/objects, while loading and saving aggregates generally remains in the application layer.

### Reading Internal Data via the Root and Query Models

If callers need to inspect order lines, the root can return immutable snapshots or views. Do not return mutable collections or child entities that callers can modify directly.

```java
public List<OrderLineView> lineViews() {
    return lines.values().stream()
        .map(line -> new OrderLineView(
            line.id(), line.productId(), line.quantity()
        ))
        .toList();
}
```

For reports or screens combining multiple aggregates, query handlers can read from dedicated projections or queries. The rule "access through the aggregate root" primarily protects domain model mutations and invariants; it does not mean every read query must load an entire object graph through the root.

## 5. When Is Immediate Consistency Needed vs. Eventual Consistency Acceptable?

The most important decision when a use case touches multiple aggregates is the level of consistency required by the business.

### Strong / Immediate Consistency

A change is considered complete only when all related data is updated successfully within the same local transaction. For example, an internal transfer between two accounts in the same ledger may require debit and credit to succeed or fail together.

If two `Account` aggregates must always uphold the invariant that total debited equals total credited, the team needs to examine model boundaries carefully. A dedicated transfer-transaction aggregate or a clearly designed local transaction can be used. Do not let two independent updates produce invalid state without protection.

### Eventual Consistency

Some workflows tolerate intermediate states for a period of time. For example, an order has been accepted and is awaiting warehouse reservation; only afterward does it await payment and confirmation. Meanwhile, the UI can display `PENDING_ALLOCATION` or `AWAITING_PAYMENT`.

Each aggregate updates its own state in a local transaction. On success, it emits an event so other parts continue. Contexts converge to the appropriate state once steps complete or compensations run.

### Selection Table

| Criterion | Local Transaction Across Aggregates | Asynchronous Workflow |
| --- | --- | --- |
| Duration | Usually short, completing within one request | Can span seconds, minutes, or longer |
| Scope | One controllable transactional resource or bounded context | Can cross multiple services, databases, or partners |
| Consistency | Atomic within the transaction | Eventual consistency, with intermediate states |
| Error handling | Local rollback when transaction fails | Retries, timeouts, compensation, manual intervention if needed |
| Complexity | Locks, contention, transaction size | State coordination, idempotency, event ordering, operational observability |
| Best fit when | Immediate updates needed in a small scope | Long workflows or distributed boundaries |

There is no single right choice for every system. Decisions must be based on the business meaning of intermediate states and the consequences when a step has not yet completed.

## 6. Coordinating Multiple Aggregates with Domain Events

A domain event records a fact that occurred in the model, such as `OrderPlaced`, `StockReserved`, or `PaymentAuthorized`. Once an aggregate completes a behavior, the application can save the aggregate and record events to publish.

Events allow other parts to react without forcing the emitting aggregate to know every consumer directly. For example, when `OrderPlaced` occurs, the workflow can request stock reservation. When `StockReserved` occurs, the workflow proceeds to payment.

### Commands and Events Have Different Meanings

- **Command:** requests an action, such as `ReserveStock` or `AuthorizePayment`.
- **Domain event:** a fact that happened inside a bounded context, such as `StockReserved`.
- **Integration event:** a message published across context/system boundaries for external consumption, such as `StockReservationCompleted`.

A command can be rejected. An event describes what has already occurred. Integration events are exchange contracts requiring clear schemas, versioning, and semantics; do not automatically publish every internal domain event.

### Example Event Flow

```mermaid
flowchart TD
    A[PlaceOrder command]
    B[Order aggregate]
    C((OrderPlaced))
    D[Reservation process]
    E[Inventory aggregate]
    F((StockReserved))
    G[Payment aggregate]
    H((PaymentAuthorized))
    I[Order aggregate]
    J((OrderConfirmed))
    A --> B --> C --> D --> E --> F --> G --> H --> I --> J
```

The diagram depicts a simplified happy path. In practice there may be multiple products, multiple reservation requests, multiple payment attempts, and multiple failure branches. An order may need to wait for all reservation results before proceeding.

## 7. Process Managers and Sagas for Long-Running Workflows

When a use case has multiple asynchronous steps, a component is needed to track progress and decide the next step. This component is often called a **process manager** or implemented following the **Saga** pattern.

A process manager does not replace business aggregates. It holds workflow state, receives events, dispatches commands, and orchestrates the next step. Aggregates still protect their own invariants.

For example, an ordering workflow can track:

```text
OrderPlaced
    -> ReserveStock
        -> StockReserved
            -> AuthorizePayment
                -> PaymentAuthorized
                    -> ConfirmOrder
                -> PaymentRejected
                    -> ReleaseStock
                    -> RejectOrder
        -> StockReservationRejected
            -> RejectOrder
```

If payment fails after inventory has reserved stock, the system sends `ReleaseStock` to release the reservation and transitions the order to the appropriate status.

### A Saga Is Not a Distributed Transaction

A saga breaks one large process into multiple local transactions. Each step commits inside the aggregate/context owning it and emits events to trigger the next step. If a step fails, the saga runs defined compensating actions.

Compensation is not rewinding time. For instance, if inventory has already reserved stock, `ReleaseStock` is a new business action to free the stock. If payment has already been captured, `RefundPayment` may be needed—which is not the same as erasing the capture transaction from history.

### A Process Manager Needs to Persist State

A long-running workflow may need to remember:

- `orderId` and related IDs.
- Which steps have completed.
- Which steps are pending.
- Attempts and timeout timestamps.
- Which compensating actions have been executed.
- The final outcome or a status requiring operator intervention.

This state can be stored in a process manager record or its own aggregate if it has a significant lifecycle and invariants. Do not cram orchestration state into `Order` if it does not belong to the order's responsibilities.

### When to Use a Process Manager?

For a short flow involving only one or two events without complex state tracking, an event handler may suffice. When a workflow has multiple branches, timeouts, retries, multiple aggregates, and compensating actions, a process manager makes progress explicit.

## 8. Designing Compensating Actions and Failure Handling

In asynchronous workflows, you cannot assume every step succeeds. Failure outcomes must be modeled as a normal part of the business.

Example:

| Step | Success | Failure or Timeout | Possible Next Actions |
| --- | --- | --- | --- |
| Stock reservation | `StockReserved` | `StockReservationRejected` or no response | Reject order or retry per policy. |
| Payment authorization | `PaymentAuthorized` | `PaymentRejected` or timeout | Release stock; check transaction status before retrying. |
| Order confirmation | `OrderConfirmed` | Order no longer in valid state | Move workflow to review-needed state or run policy-based compensation. |
| Shipment creation | `ShipmentCreated` | Carrier rejects request | Retry or choose another carrier if business permits. |

### Compensation Must Be Based on Actual State

Do not send `ReleaseStock` if it is unknown whether inventory actually reserved stock. Do not refund if payment was only authorized and never captured. Every compensating action must reference the prior step's outcome and be designed safely for duplicate delivery.

### Timeouts Do Not Equal Failure

A request timeout may happen because the target system processed the request but the response was lost. Before resending a command with financial or inventory side effects, query status or use an idempotency key to avoid applying the effect twice.

### Account for States Requiring Human Intervention

Not every failure can be automatically retried or compensated. For example, inconsistent partner data or an unknown payment status may require operations staff review. Workflow models should include a `MANUAL_REVIEW` state or equivalent if business rules require it.

## 9. Idempotency, Event Ordering, and Reliability

When aggregates coordinate asynchronously, an event can be redelivered, delayed, or arrive out of order. Systems must be designed for those situations.

### Idempotency

A command or event handler is idempotent if processing the same request multiple times produces no unintended duplicate business effect.

For example, `ReserveStock` can carry a unique `reservationId`. If the same command arrives again, `InventoryItem` or the reservation store recognizes the already-processed operation and returns the prior outcome instead of reserving stock a second time.

### Outbox and Inbox

**Transactional Outbox** writes aggregate changes and outbound messages within the same local transaction. A separate publisher sends messages after commit. This mechanism reduces the risk of committed data with lost events.

**Inbox/deduplication** lets consumers record processed events or accepted commands to discard duplicate effects. Recording that marker and updating the aggregate should be designed consistently inside the consumer's transaction.

Outbox does not guarantee the broker receives messages exactly once. The publisher can resend if it is uncertain whether a prior send succeeded; therefore consumers still need idempotency.

### Event Ordering and Aggregate Versions

If `OrderConfirmed` arrives before `StockReserved` due to event delay or parallel processing, consumers must not assume arrival order equals business order. Sequences/versions, workflow states, and transition guards can detect stale or premature events.

Do not apply a naive rule like "drop any event with an older timestamp" if clocks across machines are unsynchronized. Use identifiers, versions, or sequences issued within an authoritative scope instead.

### Bounded Retries

Retries should have limits, exponential backoff, and classification of retryable errors. Invalid-data errors generally do not vanish on repeated retries. After a fixed number of attempts, messages can route to a dead-letter queue or review queue with alerts and controlled reprocessing.

## 10. Concurrent Updates and Contention Between Aggregates

Two use cases may try to reserve quantity on the same `InventoryItem` concurrently. Each individual request may read sufficient stock, yet without concurrency control, total reserved can exceed available quantity.

The `InventoryItem` aggregate must protect invariants in `reserve(...)`, while persistence must protect concurrent updates using optimistic locking, versioning, or an appropriate atomic update mechanism. When conflicts occur, the application can reload and retry if the operation remains valid.

In asynchronous workflows, reservation commands should be processed where inventory is owned. Do not let multiple contexts read a stock replica and independently conclude stock is sufficient. Replicas can serve display needs, while reservation decisions must be made by the authoritative aggregate.

## 11. Reading Multiple Aggregates: Use Appropriate Query/Read Models

A read use case may need to combine data from multiple aggregates without loading each root and pulling full object graphs.

For example, an order screen might display:

- Details and order lines from `Order`.
- Display name from the customer profile.
- Payment status from `Payment`.
- Shipping status from `Shipment`.

A query handler can use a projection or read model combining the needed data. Read models can be updated synchronously from the database or asynchronously from integration events, depending on requirements.

If a read model updates asynchronously, the UI must understand data may lag. Do not use a lagging projection for decisions requiring immediate authoritative data without a verification step.

Separating queries from commands avoids loading aggregates solely for reading. When mutating state, however, the application must still load the aggregate root and invoke domain behavior to protect invariants.

## 12. When Should Aggregate Boundaries Be Reconsidered?

If multiple use cases continually need to load and update the same group of aggregates in one transaction, that can signal misaligned aggregate boundaries. Even so, do not merge them purely for function-call convenience.

Check:

- Is there an invariant that must genuinely hold true across all of those objects?
- Must changes happen atomically according to business rules?
- Do the objects share the same lifecycle and ownership?
- Can intermediate states and event-based coordination be accepted?
- Would a larger aggregate increase contention, data loading, and rate of change?

If the objects must mutate together to protect a core invariant, they may belong in the same aggregate. If they have separate rules, lifecycles, and owners, preserve boundaries and use a coordination workflow.

### Do Not Confuse Data Relationships with Aggregate Boundaries

Two tables linked by a foreign key or two entities appearing on the same screen do not mean they belong to the same aggregate. Aggregate boundaries are decided by invariants and consistency requirements, not database ER diagrams.

### Do Not Use One Giant Aggregate to Avoid Orchestration

Merging `Order`, `Inventory`, `Payment`, and `Shipment` into one aggregate forces one operation to load massive data, take wide locks, and couple teams together. Nor does it solve communicating with external systems or long-running workflows. Explicit orchestration is usually easier to evolve than one aggregate spanning independent lifecycles.

## 13. End-to-End Example: Ordering Workflow Across Multiple Aggregates

Suppose a customer places an order containing multiple products. The workflow must reserve stock, authorize payment, and confirm the order. Inventory and payment may be separate bounded contexts.

### Aggregates and Responsibilities

| Aggregate | Responsibility | Representative Behaviors |
| --- | --- | --- |
| `Order` | Stores purchase request, lines, prices at placement, and order status | `place()`, `confirm()`, `reject()`, `cancel()` |
| `InventoryItem` or `StockReservation` | Protects allocatable quantities and reservation status | `reserve()`, `release()` |
| `Payment` | Tracks authorization, capture, and refunds | `authorize()`, `capture()`, `voidAuthorization()`, `refund()` |
| Process manager | Tracks order progress across steps and decides next commands | `onOrderPlaced()`, `onStockReserved()`, `onPaymentRejected()` |

### Happy Path

1. Application receives `PlaceOrder` and creates/saves `Order` in `PENDING_ALLOCATION`.
2. `OrderPlaced` is written to the outbox within the order's transaction.
3. Process manager receives the event and sends `ReserveStock` to Inventory.
4. Inventory loads aggregates owning each item, checks quantities, and records reservations. On success, it emits `StockReserved`.
5. Process manager waits for results of all required reservations. Once stock is secured, it sends `AuthorizePayment`.
6. Payment processes and emits `PaymentAuthorized` on success.
7. Process manager sends `ConfirmOrder`; `Order` aggregate checks status and transitions to `CONFIRMED`.
8. The workflow finishes and can emit `OrderConfirmed` to trigger fulfillment.

### Failure Paths

If a product lacks sufficient stock, Inventory emits `StockReservationRejected`. The process manager can request releasing any reservations that succeeded, then issue `RejectOrder` or move the order to a staff-review status per policy.

If payment is declined after stock was reserved, the process manager sends `ReleaseStock` for created reservations and asks the order to transition to `PAYMENT_REJECTED` or an equivalent status. If the payment request times out, query status or use an idempotency key before deciding whether to retry or compensate.

### Workflow Diagram

```mermaid
flowchart TD
    A[PlaceOrder]
    B[Save Order: PENDING_ALLOCATION]
    C((OrderPlaced))
    D[Process manager]
    E[ReserveStock]
    F{All items reserved?}
    G[AuthorizePayment]
    H{Payment authorized?}
    I[ConfirmOrder]
    J((OrderConfirmed))
    K[ReleaseStock]
    L[RejectOrder / ManualReview]
    A --> B --> C --> D --> E --> F
    F -->|Yes| G --> H
    H -->|Yes| I --> J
    F -->|No| K --> L
    H -->|No| K --> L
```

This simplified diagram omits details such as multiple reservations, timeouts, retries, and unknown outcomes. In real implementations, the process manager must persist progress and ensure each event mutates state safely.

### Intermediate States Must Carry Business Meaning

While the workflow runs, an order can sit in `PENDING_ALLOCATION`, `AWAITING_PAYMENT`, or `REQUIRES_REVIEW`. These states are not necessarily errors; they reflect an incomplete workflow. Teams must define what users are allowed to do in each state, maximum wait times, and how stuck workflows are resolved.

Do not show `CONFIRMED` right upon receiving a request if stock is not yet reserved or payment conditions are not yet satisfied per policy. State names must accurately reflect facts that have happened.

## 14. Testing Multi-Aggregate Use Cases

Tests must cover both individual aggregate behaviors and the coordination between them.

- **Aggregate unit tests:** verify invariants of `Order`, `InventoryItem`, and `Payment` independently.
- **Application tests:** verify use cases load the right roots, invoke the right behaviors, and persist results in the required order.
- **Process manager tests:** verify incoming events produce subsequent commands, waiting states, failure branches, timeouts, and compensation.
- **Integration tests:** verify transactions, outbox/inbox, serialization, brokers, and repository adapters.
- **Concurrency tests:** verify two concurrent reservation requests cannot oversell inventory.
- **Contract tests:** verify integration events and consumers match published schemas.

Important scenarios:

1. Stock reservation succeeds and payment succeeds.
2. One of several products has insufficient stock.
3. Reservation succeeds partially and another step fails.
4. Payment is declined.
5. Payment times out while the gateway processed it successfully.
6. Events are redelivered or arrive out of order.
7. Consumer crashes after receiving a message but before committing.
8. Two orders compete to reserve the last remaining stock.
9. Process manager restarts mid-workflow.
10. A compensating action fails and needs retry or operator intervention.

## 15. Common Mistakes

- **Merging every aggregate into one large aggregate:** makes consistency boundaries too wide and increases coupling.
- **Letting one aggregate modify another aggregate directly:** bypasses the other root's ownership and invariants.
- **Letting aggregates call repositories or external APIs:** mixes the domain model with orchestration and infrastructure.
- **Assuming every use case must use a single transaction:** unsuited to long-running workflows or distributed systems.
- **Treating "one aggregate per transaction" as an unbreakable rule in every case:** turns a design guideline into dogma and can add unnecessary complexity.
- **Using events in place of commands:** events describe what happened, not requests for action.
- **Treating compensation as a rollback:** compensation is a new business action that can fail and needs tracking.
- **Lacking idempotency:** resent events or commands cause duplicate reservations, charges, or refunds.
- **Treating timeouts as definite failures:** risks repeating an operation that already succeeded at the target system.
- **Using lagging read models for decisions needing immediate data:** risks making decisions on stale state.
- **Missing intermediate states:** UI and operations cannot tell whether a workflow is waiting or stuck.
- **Skipping failure and concurrency tests:** the happy path works while the system fails under load or network faults.

## 16. Process for Designing a Multi-Aggregate Use Case

When a business request touches multiple aggregates, follow these steps:

1. **Describe the use case goal:** what outcome does the actor want, and what defines completion?
2. **List involved aggregates:** which data and decisions does each aggregate own?
3. **Write individual invariants:** identify which root is responsible for protecting each rule.
4. **Define referencing:** use IDs and repositories to load each root; avoid cross-aggregate object graphs.
5. **Identify consistency requirements:** which steps need immediate atomicity, and which tolerate intermediate states?
6. **Choose coordination mechanism:** application service with local transaction, event handlers, or process manager/saga.
7. **Design errors and compensation:** timeouts, retries, rejections, resource releases, and manual intervention.
8. **Ensure reliability:** outbox/inbox, idempotency, versioning, and event ordering handling.
9. **Design observable states:** users and operations need to know where the workflow currently stands.
10. **Test all branches:** success, failure, duplicates, delays, concurrency, and recovery after restart.
11. **Review aggregate boundaries:** if invariants continually force multiple roots to change atomically, revisit the model and ownership.

## Review Checklist

- [ ] Each aggregate has one root and clearly described invariants.
- [ ] The application layer orchestrates use cases and loads aggregates via repositories.
- [ ] Other aggregates are referenced by ID where appropriate.
- [ ] No aggregate directly mutates another aggregate's internal state.
- [ ] Repositories center on aggregate roots; child entities are not accessed independently by accident.
- [ ] Immediate consistency and eventual consistency requirements are distinguished.
- [ ] Local transactions have reasonable scope and duration.
- [ ] Asynchronous workflows have clear states, timeouts, and compensation.
- [ ] Commands, domain events, and integration events are distinguished.
- [ ] Handlers are idempotent and handle duplicate events.
- [ ] Retry, dead-letter, and manual-intervention strategies exist.
- [ ] Lagging read models are not misused for decisions needing authoritative data.
- [ ] Tests cover failures, concurrency, and recovery.

## Conclusion

A use case can coordinate multiple aggregates while keeping each aggregate responsible for protecting its own invariants. The application layer loads and coordinates roots via repositories; each root changes state through its domain behaviors. For local operations requiring atomicity, a multi-aggregate transaction can be appropriate if scope is controlled. For long or distributed workflows, domain events and process managers/sagas coordinate local transactions, intermediate states, and compensating actions. Good design starts from consistency requirements and business ownership, not from a desire to cram every object into a single transaction or aggregate.

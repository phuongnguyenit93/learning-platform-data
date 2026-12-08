# Reactions Within the Same Context and Side-Effect Boundaries

When an order is placed successfully, several things may need to happen next: updating the customer's credit exposure, refreshing order history, sending a confirmation email, requesting inventory reservation, or notifying the shipping system. These reactions all begin from a meaningful occurrence in the domain, yet they do not necessarily share the same consistency requirements, execution timing, or recovery mechanisms.

In Domain-Driven Design (DDD), a **Domain Event** records a business occurrence that has happened. Another component can listen to the event and perform an appropriate reaction. However, the fact that a reaction is triggered by an event does not mean all work should run in the same transaction, or that all side effects belong to the same Bounded Context.

To design this properly, distinguish three boundaries:

- **Model boundary:** Which Bounded Context owns the concept and rules being executed?
- **Consistency boundary:** Which changes must commit or roll back together to protect invariants?
- **Side-effect boundary:** Which work mutates internal data, updates read models, or affects external systems?

A single Domain Event can lead to multiple reactions. Some reactions must complete within the current transaction; some can run after commit; some must be durably delivered to other contexts. Choosing the right boundaries helps the system preserve business truth during failures, retries, or concurrent updates.

After this lesson, you can:

- Explain how Domain Events trigger reactions within the same Bounded Context.
- Distinguish synchronous pre-commit handling, post-commit handling, and asynchronous handling.
- Identify which reactions must stay within the same transaction to protect invariants.
- Recognize side effects outside the transaction such as emails, HTTP calls, and message brokers.
- Use a Transactional Outbox when publishing intent must be persisted alongside domain changes.
- Design handlers capable of handling duplicates, retries, ordering, and failures.
- Distinguish Domain Events from Integration Events and Process Managers.

## 1. Domain Events and Event Handlers

A Domain Event describes something that has happened in the domain, such as `OrderPlaced`, `PaymentCaptured`, `StockReserved`, or `SubscriptionCancelled`. An event handler is the component that reacts when that event appears.

Example in the Sales Context:

```text
Order placed successfully
        |
        v
     OrderPlaced
        |
        +--> Update Buyer credit exposure
        |
        +--> Update Customer Order History
        |
        +--> Create request to send confirmation email
        |
        +--> Publish information for Fulfillment to process
```

Handlers can serve different goals. Updating credit exposure may directly affect the decision to allow the next order. Customer Order History may just be aggregated data for lookup. Email is an external side effect. Fulfillment may belong to a different Bounded Context.

An event handler does not have to be a message consumer running on a broker. It can be an in-process function call, a framework listener, an asynchronous worker, or a consumer in another service. The execution mechanism must match the consistency and reliability requirements of the reaction.

### Events Are Not Commands Controlling Handlers

An event states what happened. It should not mean "run handler X." One event can have multiple independent consumers, and each consumer decides its reaction according to its own responsibilities.

For example, `OrderPlaced` may be of interest to Sales, Customer Insights, and Notification. The event does not need to know how many handlers exist, which classes hold them, or what technology executes them.

## 2. Distinguishing Three Types of Boundaries

Three concepts are often confused when designing event-driven behavior.

| Boundary | Question to Answer | Example |
|---|---|---|
| Bounded Context | Who owns the model and rules? | Sales owns Order; Inventory owns Stock |
| Transaction boundary | Which changes must commit/roll back together? | Order and Buyer Exposure update together in one transaction if an invariant requires it |
| Side-effect boundary | Which impacts occur outside local data changes? | Sending email, publishing messages, calling payment gateway |

Two Aggregates in the same Bounded Context do not automatically have to share one transaction. Conversely, a use case may use one transaction for multiple Aggregates if they share the same transactional resource and the business requires atomicity. Bounded Context defines model and ownership boundaries; transaction boundary defines the commit boundary.

Similarly, handling an event in the same process does not mean the handler's side effects are inside the database transaction. Calling an email API from a synchronous handler cannot be rolled back with the database once the provider has accepted the email request.

## 3. When Should a Reaction Stay Inside the Aggregate?

Not every internal change needs a Domain Event. If a behavior only updates state or protects invariants inside the same Aggregate, execute it directly inside the Aggregate Root's behavior.

For example:

- `Order.place()` checks that the Order has valid lines and transitions state to `Placed`.
- `Order.cancel()` checks cancellation conditions and transitions state.
- `Subscription.renew()` updates the subscription term according to Subscription's own policy.

If `Order.place()` only needs to update `Order`'s own `status` and `placedAt`, there is no need to emit `OrderPlaced` and then write a handler solely to set those same fields. Events are useful when the occurrence needs to be observed by another part of the domain, a projection, or an integration system.

A simple rule:

- Changes internal to an Aggregate and protecting its invariants: place in the Aggregate.
- Occurrences that another part must react to: record a Domain Event.
- Rules coordinating multiple objects with no natural owner: consider an appropriate Domain Service or domain handler.

## 4. Reactions Within the Same Bounded Context

Within the same Bounded Context, handlers can perform reactions belonging to the same domain model. For example, when an Order is placed, Sales may need to record the used credit limit on the Buyer Account.

Suppose Sales has two Aggregates:

- `Order` owns order lines, finalized prices, and order status.
- `BuyerAccount` owns the credit limit and unpaid obligations.

When placing an order, business rules may require that the Buyer Account has sufficient limit and that credit exposure be updated alongside the Order. An `OrderPlaced` handler can load `BuyerAccount` and invoke the `recordOrderExposure()` domain behavior.

```text
Sales Application Service
       |
       v
Order.place()
       |
       v
Domain Event: OrderPlaced
       |
       v
Handler: RecordBuyerExposureOnOrderPlaced
       |
       v
BuyerAccount.recordOrderExposure(amount)
       |
       v
Commit in same transaction (if policy requires atomicity)
```

If the credit limit must always be accurate immediately once the Order is accepted, this reaction may need to run synchronously in the same transaction. If the handler fails because the Buyer Account lacks sufficient limit or hits a version conflict, the entire use case must roll back per policy. An Order must not be placed while its mandatory exposure goes unrecorded.

However, consider whether checking and updating Buyer Account should be performed directly by a Domain Service before Order transitions state. If "placing an order within limit" is a core cross-object decision, a Domain Service can express that coordination more clearly; the Domain Event then records the fact `OrderPlaced`. Do not use an event handler to hide a decision that must finish before the event is emitted.

### Internal Reactions Do Not Always Have to Be Synchronous

Customer Order History can be built from emitted events. If this is merely a lookup projection that can lag by a few seconds, the handler can run asynchronously after commit. Sales can then still accept the Order even if the projection has not finished updating.

The deciding factor is the consequence if the reaction has not completed:

- If an invariant or business commitment would be violated, the reaction must be protected synchronously or via an equivalent mechanism.
- If only read data is temporarily stale, eventual consistency may be acceptable.

## 5. Dispatching Events Before Commit

One implementation option is to collect Domain Events from the Aggregate and dispatch them while the current transaction is still open. Handlers run synchronously and can load/update other Aggregates via repositories in the same transaction.

Flow:

```text
BEGIN TRANSACTION
  Load Order
  Order.place()
  Collect OrderPlaced
  Dispatch Domain Event
    -> Load BuyerAccount
    -> BuyerAccount.recordOrderExposure()
  Save/flush modified Aggregates
COMMIT
```

If a handler throws an exception and that exception propagates to the transaction boundary, the transaction can roll back both Order and BuyerAccount. This is appropriate when changes must be persisted together and a shared database transaction can guarantee that.

### Advantages

- Reactions complete before the use case reports success.
- The same transaction can roll back all internal changes together.
- Domain errors in handlers can prevent committing an invalid state.
- Easy to understand when coordination rules need immediate consistency.

### Costs and Limitations

- Longer transactions because additional handlers run inside them.
- Can increase the number of Aggregates loaded and updated in one transaction.
- Increases contention and optimistic locking conflict risk.
- Handlers can create hard-to-trace reaction chains.
- One slow handler slows down the primary use case.
- Cannot roll back side effects already executed in external systems.

Dispatch before commit only for reactions that truly belong in the same unit of work. Do not call email, HTTP APIs, or message brokers directly in these handlers without appropriate safeguards.

## 6. Dispatching Events After Commit

Another option is to run handlers only after the transaction containing domain changes commits successfully.

Flow:

```text
BEGIN TRANSACTION
  Load Order
  Order.place()
  Save Order
COMMIT
       |
       v
Dispatch after commit
  -> Update read projection
  -> Prepare notification
```

If the transaction rolls back, post-commit handlers do not run. This fits reactions that should happen only after the event has been persisted successfully.

However, in-memory post-commit dispatching has a reliability gap:

1. Database commits successfully.
2. Process stops before handlers run.
3. Order is placed, yet reactions are lost.

If reactions can be regenerated or are non-critical, this may be an acceptable trade-off. If delivery of the reaction must be guaranteed, a durable persistence mechanism for processing intent like Transactional Outbox is required.

### Comparing Before Commit and After Commit

| Criterion | Before Commit | After Commit |
|---|---|---|
| Handler timing | Inside the current transaction | After the transaction succeeds |
| Roll back with source data | Possible, if sharing transaction/resource | No; source data is already committed |
| Best fit | Rules requiring atomicity | Projections, notifications, delay-tolerant reactions |
| Handler failure | Can roll back the use case | Requires retries or separate error handling |
| Transaction duration | Can increase | Shorter source transaction |
| Risk of losing reaction | On error rollback, no event is committed | Can be lost if process stops after commit before dispatch |

No single choice fits every handler. Categorize based on domain requirements and needed reliability.

## 7. Same Bounded Context Does Not Mean Same Transaction

A Bounded Context can have multiple Aggregates with independent lifecycles and invariants. Even when sharing one database, not every reaction needs the same transaction.

Example in Sales:

- `Order` is placed.
- `BuyerAccount` updates credit exposure in use.
- `CustomerOrderHistory` updates a projection.
- `SalesDashboard` updates aggregated metrics.

If the credit limit is an invariant governing whether the next order can be placed, updating BuyerAccount may need to be synchronous. Order history and the dashboard can update asynchronously.

Putting everything into one transaction merely to "reduce complexity" can slow down use cases, increase contention, and let dashboard unavailability block customers from placing orders. Conversely, moving a critical update to eventual consistency can cause the system to accept orders exceeding credit limits.

Ask these questions for each reaction:

- If the reaction fails, is the original command allowed to succeed?
- How long can intermediate states be tolerated?
- Can the reaction be recomputed or rebuilt from events?
- Does order relative to other events need to be guaranteed?
- Which Aggregate's invariants does the reaction affect?
- Are durable retries and observability required?

## 8. Classifying Reactions by Effect

A useful approach is dividing reactions into four groups.

### 8.1. Changing Domain State in the Same Context

The handler performs business behavior on another Aggregate in the same Bounded Context. For example, `OrderPlaced` increases a Buyer Account's exposure.

If two Aggregates must change together to preserve an invariant, the handler can run synchronously in the same transaction or the use case can use a Domain Service to coordinate before raising the event. Concurrency control is needed for each Aggregate, along with full rollback if atomicity is required.

### 8.2. Updating Read Models or Projections

The handler produces data for reads, search, reporting, or dashboards. For example, `OrderPlaced` increments a customer's order count in Customer Order History.

Projections can usually be updated after commit and accept eventual consistency. If a handler fails, the system can retry or rebuild from source events/logs depending on architecture.

### 8.3. Infrastructure or External Side Effects

Examples:

- Sending emails or SMS.
- Calling a payment gateway API.
- Requesting a carrier to create a shipment.
- Publishing messages to a broker.
- Sending webhooks to partners.

These operations cannot roll back with a database transaction. Depending on criticality, they require idempotency, retries, an outbox, progress states, or reconciliation.

### 8.4. Coordinating Long-Running Workflows

If a reaction must wait for multiple events, track state over time, or issue commands to multiple contexts, that may be the responsibility of a Process Manager/Saga. The handler only receives events and updates progress; the Process Manager decides the next step based on current state.

## 9. Domain Events and Integration Events

A Domain Event expresses an occurrence in the model of one Bounded Context. An Integration Event is a contract published for other contexts or systems to react to.

You do not need to send internal Domain Events verbatim to a broker. Internal events may contain data serving context-specific logic or evolve alongside the internal model. When publishing externally, the context should map to an intentional contract.

Example:

```text
Internal Domain Event of Sales:
  OrderPlaced
    - orderId
    - buyerId
    - acceptedPriceBreakdown
    - internalSalesPolicyId

Published Integration Event:
  SalesOrderAccepted
    - orderReference
    - acceptedAt
    - fulfillmentLines (sku, quantity)
    - deliveryAddressSnapshot
```

Fulfillment needs product codes, quantities, and the finalized shipping address. It does not need internal policy IDs or detailed structures of Sales Aggregates.

| Criterion | Domain Event | Integration Event |
|---|---|---|
| Scope | Internal to a Bounded Context | Across context/system boundaries |
| Language | Originating domain model | Consumer-facing contract |
| Payload | Data needed for internal reactions | Minimal published data |
| Evolution | Follows internal model evolution | Requires compatibility and versioning management |
| Delivery | In-process or internal mechanism | Broker, API, webhook, or message transport |

A Domain Event can lead to an Integration Event, but the translation must be intentional. Do not publish every internal event merely because an event dispatcher exists.

## 10. Transactional Outbox Protects Publishing Intent

Suppose Sales needs to save an Order and send `SalesOrderAccepted` to Fulfillment. Two naive approaches can both cause bugs.

**Commit first, publish later:** database commits successfully, but the process crashes before publishing. Fulfillment never receives the information.

**Publish first, commit later:** message is sent, but the database transaction rolls back. Fulfillment processes an Order that was never actually accepted.

Transactional Outbox writes domain changes and the outbound message in the same database transaction:

```text
BEGIN TRANSACTION
  Save Order
  Insert OutboxMessage(SalesOrderAccepted)
COMMIT

Outbox Publisher
  Read pending message
  Publish to broker
  Mark as published
```

If the transaction rolls back, neither the Order nor the outbox record is committed. If commit succeeds, the outbox record persists so the publisher can resend even after a process restart.

### Outbox Does Not Guarantee Exactly-Once Delivery

The publisher can send a message successfully and then crash before marking the record as sent. On restart, the publisher may resend the same message. Thus, when implemented properly, an outbox typically provides *at-least-once delivery*; consumers must handle duplicates.

An outbox record usually needs:

- Unique `messageId` or `eventId`.
- Event type and schema version.
- Serialized payload.
- Created timestamp and sent timestamp.
- Status or delivery checkpoint.
- Correlation/causation references if flow tracking is required.

Do not keep outbox records indefinitely without an archive/cleanup policy. Metrics are needed for backlog size, retry counts, and oldest pending message age.

## 11. Handler Idempotency

When a handler can be invoked multiple times for the same event, it must handle repeated deliveries safely (*idempotent*) or use deduplication.

For instance, `OrderPlaced` increases `BuyerAccount.outstandingExposure` by 500,000 VND. If the same event is processed twice, exposure might become 1,000,000 VND. That is a business bug.

A common strategy is saving processed event IDs in the same transaction as the changes the handler performs:

```text
BEGIN TRANSACTION
  Try insert ProcessedMessage(eventId)
  If duplicate:
      do nothing and return
  Else:
      Load BuyerAccount
      BuyerAccount.recordOrderExposure(amount)
      Save BuyerAccount
COMMIT
```

A unique constraint on `eventId` prevents two competing consumers from successfully processing the same message simultaneously. Recording processed status and domain changes must share a transaction; if recorded first and the domain update fails without rolling back both, the event may be marked done without ever being applied.

### Idempotency Keys and Business References

A separate inbox table is not always necessary. Some domains can use unique references such as `orderId` in an exposure or reservation table to prevent duplicate creation. Choose what fits invariants and query patterns.

For example, Buyer Account can store exposures keyed by `orderId` with a unique constraint per Order. When the event is redelivered, recording the same `orderId` does not create a second exposure entry.

Idempotency does not automatically mean every repeated call returns the exact same response object. It means repeating the same intent does not produce unintended business effects.

## 12. Event Ordering and Handling Late Messages

A handler can receive events late or out of emission order, especially with multiple workers, retries, or broker partitions.

For example:

```text
SubscriptionRenewed (version 8)
SubscriptionSuspended (version 9)
```

If a consumer receives `SubscriptionSuspended` first and then `SubscriptionRenewed`, a naive projection might show the subscription active again even though the newer event actually suspended it.

Ways to handle this:

- Use aggregate version or sequence to detect stale events.
- Maintain ordering per aggregate key if the broker supports partition/ordering keys.
- Have consumers check version before applying events to projections.
- When detecting gaps or missing events, load a snapshot or run reconciliation per policy.
- Do not assume global ordering across all aggregates.

Timestamps are useful for observability but are not always a reliable ordering mechanism because clocks can drift or messages can arrive late. When business order matters, use source-owned sequence/version numbers.

## 13. Avoiding Event Loops and Uncontrolled Chain Reactions

A handler can emit another event when executing domain behavior. This is normal when the reaction chain has clear business meaning. However, if handlers continuously trigger one another, the system can enter a loop.

Bad example:

```text
CustomerUpdated
    -> Handler A updates Customer
    -> emits CustomerUpdated
    -> Handler A runs again
    -> ...
```

Causes can include a handler re-emitting an event merely for saving an object, or two handlers toggling the same state back and forth.

To mitigate this:

- Emit Domain Events only when a genuinely new business occurrence happens.
- Do not emit events simply because the ORM calls `save()` or a technical field updates.
- Name events after specific outcomes, avoiding generic events like `EntityUpdated` for every change.
- Use `correlationId` and `causationId` to trace reaction chains.
- Design idempotent handlers and cap retries.
- Check whether two handlers are contending over the same rule.
- If a sequence of steps has its own state and progress, model a Process Manager/Saga instead of creating hidden listener chains.

## 14. Handlers Should Be Small With Clear Responsibilities

One event can have multiple handlers, but each handler should perform one named, specific reaction.

Examples:

- `RecordBuyerExposureOnOrderPlaced`.
- `UpdateCustomerOrderSummaryOnOrderPlaced`.
- `ScheduleOrderConfirmationEmail`.
- `StartFulfillmentProcessOnSalesOrderAccepted`.

Avoid a monolithic handler like `OrderPlacedHandler` that updates credit, sends emails, calls Inventory, updates dashboards, and writes logs. When one step fails, it becomes hard to tell what completed and what needs retrying.

A handler should:

- Accept a specific event.
- Verify the event falls under its responsibility.
- Load necessary Aggregates via the owning context's repository.
- Invoke domain behavior or query/projection logic appropriately.
- Persist results in the appropriate transaction.
- Handle duplicates, errors, and retries according to contract.

Handlers should not directly mutate internal fields of Aggregates or use repositories from another context to change data outside their ownership.

## 15. Event Handlers and Application Services

An event handler is often an entry point for a reaction, but it does not replace an Application Service or Domain Service.

| Component | Responsibility |
|---|---|
| Aggregate | Changes state and protects local invariants |
| Domain Event | Records what has happened |
| Event Handler | Receives an event and triggers a specific reaction |
| Domain Service | Executes domain rules coordinating multiple objects |
| Application Service | Orchestrates use cases, repositories, and transactions |
| Process Manager/Saga | Tracks long-running workflows, waiting states, and compensation |
| Infrastructure adapter | Sends emails, makes HTTP calls, publishes messages, accesses brokers |

A handler can invoke an Application Service or specialized use case, though avoid creating hard-to-follow handler -> service -> handler chains. If a reaction is just a small domain behavior, the handler can load the Aggregate and call it directly. If it is a multi-step workflow, a clearly named Application Service or Process Manager is a better fit.

## 16. External Side Effects Need Separate Boundaries

A database transaction can only roll back changes belonging to transactional resources it manages. It cannot recall sent emails, HTTP requests already processed by a partner, or messages already consumed.

Example:

```text
BEGIN TRANSACTION
  Order.place()
  SendEmail("Order confirmed")
  Save Order
ROLLBACK
```

If the email was sent before rollback, the customer receives confirmation for an Order that was never persisted. The database cannot "undo" the email.

External side effects should typically be scheduled after commit via an outbox or equivalent durable mechanism. Consumers/publishers handle retries and idempotency.

### Sending Emails

Instead of calling an email provider directly inside a synchronous pre-commit handler, write `OrderConfirmationRequested` to the outbox. A worker reads the message, sends the email, and records delivery status. If the worker stops mid-way, it can retry with an idempotency key or check provider status if supported.

### Calling Payment Gateways

Do not call `capturePayment()` and expect a database rollback to refund the transaction if commit fails. Payments have their own state and lifecycle. Use idempotency keys, persist payment intents/references, handle undetermined outcomes, and reconcile with the provider.

### Calling Inventory or Fulfillment

If Inventory is a separate Bounded Context, Sales should publish Integration Events or send commands per contract. A Process Manager tracks `StockReserved`, `StockUnavailable`, and related results to update Order progress.

## 17. Java Example: Collecting Domain Events From an Aggregate

An Aggregate can record events while executing behavior. Events are retrieved at the application boundary to dispatch or convert into outbox messages.

```java
import java.time.Instant;
import java.util.UUID;

public interface DomainEvent {
    UUID eventId();
    Instant occurredAt();
}

public record OrderPlaced(
        UUID eventId,
        OrderId orderId,
        BuyerId buyerId,
        Money total,
        Instant occurredAt
) implements DomainEvent {}
```

Illustrative Aggregate:

```java
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

public class Order {
    private final OrderId id;
    private final BuyerId buyerId;
    private final List<OrderLine> lines;
    private final List<DomainEvent> pendingEvents = new ArrayList<>();
    private OrderStatus status;

    public void place(Instant now) {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException("Only a draft order can be placed");
        }
        if (lines.isEmpty()) {
            throw new IllegalStateException("Order must contain a line");
        }

        status = OrderStatus.PLACED;
        pendingEvents.add(new OrderPlaced(
            UUID.randomUUID(), id, buyerId, total(), now
        ));
    }

    public List<DomainEvent> pullDomainEvents() {
        List<DomainEvent> events = List.copyOf(pendingEvents);
        pendingEvents.clear();
        return events;
    }
}
```

This snippet is illustrative. In real implementations, consider serialization, restoring pending events after loading an Aggregate, event IDs, event ordering, and saving events within the same transaction. `pullDomainEvents()` should be called at the application/persistence boundary without letting external code mutate the Aggregate's event collection.

`eventId` is generated once when the event is recorded and must stay unchanged when placed in the outbox or retried. Do not generate a new ID on each publisher retry, because consumers must recognize repeated deliveries as the same event.

## 18. Example: Synchronous Dispatch in the Same Transaction

If `OrderPlaced` must update the Buyer Account immediately in the same transaction, the application service can dispatch events before commit:

```java
import java.util.List;
import org.springframework.transaction.annotation.Transactional;

@Transactional
public void placeOrder(OrderId orderId) {
    Order order = orders.findById(orderId)
        .orElseThrow(OrderNotFoundException::new);

    order.place(clock.instant());
    orders.save(order);

    List<DomainEvent> events = order.pullDomainEvents();
    eventDispatcher.dispatch(events);
}
```

Handler:

```java
public interface DomainEventHandler<E extends DomainEvent> {
    void handle(E event);
}

public final class RecordBuyerExposureOnOrderPlaced
        implements DomainEventHandler<OrderPlaced> {

    private final BuyerAccountRepository buyers;

    @Override
    public void handle(OrderPlaced event) {
        BuyerAccount buyer = buyers.findById(event.buyerId())
            .orElseThrow(BuyerAccountNotFoundException::new);

        buyer.recordOrderExposure(event.orderId(), event.total());
        buyers.save(buyer);
    }
}
```

In this example, the handler runs synchronously in the current transaction if the framework and repositories are configured to share the same transaction. If the handler throws an error, the exception must propagate out so the transaction rolls back when the reaction is mandatory. If the handler catches and swallows the error, the Order could commit without updating Buyer Account.

In Spring, transactions roll back by default for unchecked exceptions (`RuntimeException` and `Error`); checked exceptions need `rollbackFor` configured if they must also trigger rollback. This example assumes domain errors are unchecked exceptions or transactions are configured accordingly.

Pre-commit dispatch does not grant every handler permission to call external systems. This handler modifies only internal data in the same transactional resource. Optimistic locking or suitable concurrency control is also needed for Buyer Account.

## 19. Example: Writing Outbox Alongside Domain Changes

For reactions that should run after commit or be sent to external systems, the application service can convert events into outbox messages within the transaction:

```java
import java.util.List;
import org.springframework.transaction.annotation.Transactional;

@Transactional
public void placeOrder(OrderId orderId) {
    Order order = orders.findById(orderId)
        .orElseThrow(OrderNotFoundException::new);

    order.place(clock.instant());
    orders.save(order);

    for (DomainEvent event : order.pullDomainEvents()) {
        outbox.add(OutboxMessage.from(event));
    }
}
```

After commit, a publisher reads the outbox and sends messages. For Integration Events, an adapter should map the Domain Event to a published contract:

```java
public IntegrationMessage toIntegrationMessage(OrderPlaced event) {
    return new SalesOrderAccepted(
        event.eventId(),
        1, // schemaVersion
        event.orderId().value(),
        event.total().amount(),
        event.total().currency().getCurrencyCode(),
        event.occurredAt()
    );
}
```

This is a simplified example; real contracts need consumer-required data, schema version, event ID, and appropriate references. Do not publish domain objects directly if doing so couples consumers to internal structures.

## 20. Handler Failures and Recovery Policies

Do not treat all handler failures identically. Identify the reaction type and failure impact.

| Reaction | If It Fails | Appropriate Strategy |
|---|---|---|
| Updating Aggregate to protect mandatory invariant | Uncommitted/incomplete state is unacceptable | Roll back transaction or coordinate with an equivalent consistency mechanism |
| Updating projection | Delay is acceptable | Retry, rebuild, or replay from source data |
| Sending confirmation email | Order may still remain placed | Outbox, retries, delivery tracking, and dead-lettering when needed |
| Sending Integration Event | Consumers may miss the occurrence | Outbox, retries, monitoring, and idempotency |
| Calling payment provider | Outcome may be undetermined | Idempotency key, status inquiry, and reconciliation |
| Running Saga step | Workflow may remain in intermediate state | Process Manager, retries, and compensation |

An asynchronous handler needs bounded retry policies, backoff, dead-lettering, or exception handling. Infinite retries can let one bad message block a queue or cause overload. For critical reactions, metrics and alerts are needed so operators know messages are backing up.

## 21. Observing and Tracing Reaction Chains

When one event triggers multiple handlers, you must be able to answer:

- Which events originated from which command?
- Which handlers processed the event?
- Did handlers succeed or fail?
- How many retries occurred?
- Was the event processed redundantly?
- Which reactions are pending or routed to dead-letter?

Useful metadata includes:

| Metadata | Purpose |
|---|---|
| `eventId` | Identifies a unique event |
| `aggregateId` | Identifies the Aggregate that emitted the event |
| `aggregateVersion` | Tracks the Aggregate's change sequence |
| `occurredAt` | Business timestamp per the domain source |
| `recordedAt` | Timestamp when the event was stored |
| `correlationId` | Groups steps belonging to the same flow |
| `causationId` | Traces back to the command/event causing the current event |
| `handlerName` | Identifies the consumer that processed it |
| `attempt` | Tracks processing attempt count |

Do not dump personal data or entire Aggregates into logs simply for debugging convenience. Log only necessary metadata and enforce the system's data protection policies.

## 22. Common Mistakes

**Emitting events for every technical change.** Events should express domain-meaningful occurrences, not every ORM flush or updated field.

**Using event handlers instead of Aggregate behavior.** If a change is strictly internal to an Aggregate, perform it directly inside its behavior.

**Assuming same Bounded Context always means same transaction.** Same context only defines model and language scope; transactions must be grounded in invariants and consistency requirements.

**Dispatching before commit and calling email or HTTP.** Side effects can execute even if the database rolls back. Use an outbox or durable post-commit mechanism.

**Dispatching after commit in memory and assuming no events are lost.** The process can crash after commit before handlers run. If durability is needed, persist processing intent in an outbox in the same transaction.

**One handler doing too many things.** Combining unrelated reactions makes failures and retries hard to control. Split handlers by responsibility.

**Not handling duplicates.** Brokers and publishers can redeliver messages. Handlers must be idempotent or deduplicate.

**Assuming events always arrive in order.** Retries and concurrent delivery can make events arrive late or out of order. Use sequence/version when order matters.

**Letting handlers mutate another context's data.** Each context must own its Aggregates and invariants. Use Integration Events or contracts.

**Creating handler loops.** A handler re-emitting old events or two handlers triggering each other can form infinite loops. Emit events only for new business occurrences and trace causation.

**Failing to model workflow progress state.** Long-running workflows need waiting states, failures, retries, and compensation; a chain of listeners cannot replace a Process Manager.

## 23. Process for Designing Reactions From a Domain Event

When introducing a new event, follow these steps:

**Step 1: Confirm the occurrence.** What happened, which Aggregate raised it, and when is it considered a fact?

**Step 2: List consumers.** Which parts within the same context must react? Do any external contexts or systems need the information?

**Step 3: Classify each reaction.** Domain state change, projection update, external side effect, or long-running workflow coordination?

**Step 4: Identify invariants.** If the reaction fails, is the original command allowed to succeed? Which changes must commit together?

**Step 5: Choose dispatch timing.** Before commit for internal reactions needing atomicity; after commit for independent reactions; outbox for reactions needing durable delivery.

**Step 6: Define contracts.** Does the internal event carry sufficient data? Which Integration Event do external consumers need? Are snapshots or only references required?

**Step 7: Design idempotency and ordering.** Event IDs, unique constraints, aggregate versions, correlation/causation, and keyed ordering.

**Step 8: Design failure paths.** Retries, backoff, dead-lettering, reconciliation, compensation, or user notifications.

**Step 9: Verify context boundaries.** Do not let handlers directly access internal models or databases of other contexts.

**Step 10: Test the full flow.** Include rollbacks, crashes after commit, duplicate deliveries, late events, and handler failures.

## 24. Checklist for Domain Event Handlers

- [ ] Events express a business occurrence that has happened.
- [ ] Aggregates emit events after valid domain behavior.
- [ ] Handlers have clear names and responsibilities.
- [ ] Behavior internal to an Aggregate remains on the Aggregate Root.
- [ ] Reactions are classified by domain state, projection, side effect, or process.
- [ ] Transaction boundaries are based on invariants, not solely on Bounded Context.
- [ ] Pre-commit handlers perform only work that can share the same transaction.
- [ ] External side effects are never assumed to roll back with the database.
- [ ] Reactions requiring durable delivery are persisted via Outbox or equivalent.
- [ ] Consumers implement idempotency or deduplication.
- [ ] Event ordering is handled via version/sequence when required.
- [ ] Correlation/causation exist to trace reaction chains.
- [ ] Retries are bounded and dead-letter/reconciliation handling is in place.
- [ ] Handlers do not directly modify Aggregates belonging to other Bounded Contexts.
- [ ] Tests cover rollbacks, duplicates, retries, and external failures.

## 25. Self-Check Exercise

An e-commerce system emits `OrderPlaced` after Sales accepts an order. Required reactions:

1. Record Buyer Account credit exposure in Sales.
2. Update order history so the customer's screen displays the new order.
3. Send an order confirmation email.
4. Request Inventory to reserve stock.
5. Update the daily revenue dashboard.

Classify each reaction and answer:

- Which reaction might need to be in the same transaction as placing the Order?
- Which reactions can run after commit and accept eventual consistency?
- Which reactions should use an Outbox?
- Should Inventory receive an internal Domain Event or an Integration Event?
- If the email sends successfully but the worker crashes before recording the outcome, how do you avoid unintended duplicate emails?
- If `OrderPlaced` is delivered twice, how do you avoid increasing credit exposure twice?
- If the dashboard has not updated yet, should the Order be rolled back?

Hints:

| Reaction | Classification | Potentially Appropriate Handling |
|---|---|---|
| Record Buyer Exposure | Domain state in Sales | Same transaction if credit limit is an invariant needing immediate update; may coordinate via Domain Service before raising event |
| Update order history | Read projection | After commit, retry/rebuild on failure |
| Send email | External side effect | Outbox and worker; idempotency/provider reference if supported |
| Request Inventory stock reservation | Bounded Context integration | Integration Event/command via contract, Outbox, and Process Manager if flow tracking is needed |
| Update dashboard | Projection/reporting | Asynchronous, tolerates lag, and rebuildable |

If the dashboard has not updated yet, rolling back the Order is usually unnecessary since it is aggregated read data. If Inventory fails to reserve stock, the outcome depends on policy: the Order can enter `PendingStock`, transition to `Rejected`, or run a compensation flow. Do not assume every reaction must succeed in a single transaction.

## Conclusion

Domain Events allow other parts of the model to react to a business occurrence that has happened. Yet an event does not predetermine whether reactions must be synchronous, asynchronous, or share a transaction. Classify reactions by domain responsibility, invariants, and actual side effects.

Internal reactions protecting invariants may need to run before commit in the same transaction, or be coordinated explicitly by a use case/Domain Service. Projections and notifications can run after commit if eventual consistency is acceptable. External side effects need durable mechanisms such as Transactional Outbox, idempotency, and retries. When workflows cross Bounded Contexts or span multiple steps, Integration Events and Process Managers/Sagas preserve model ownership and manage intermediate states. Designing small, traceable handlers with clear failure policies makes event-driven behavior far more reliable.

# Timing of Event Dispatch: Before or After Transaction Completion

When a business action modifies an Aggregate, the domain model can record a Domain Event to describe what just happened. For instance, after an order is confirmed, `OrderConfirmed` indicates that a sales commitment has been formed. Other components may need to react to this event to reserve inventory, start shipping, update metrics, or send notifications.

A critical decision is **when to handle or dispatch the event**: before the transaction saving the Aggregate finishes, or after the transaction commits? If dispatched too early, consumers may react to a change that ends up rolling back. If published after commit only via a separate message-send call, the process may crash between commit and publish, causing the event to be lost.

To choose the right timing, distinguish three activities: the Aggregate recording the event in memory; the application handling the event within the current transaction scope; and the system distributing the message to other components. These three activities can occur at different points in time. This lesson analyzes the options, risks, Transactional Outbox, CDC, deduplication, event ordering, and testing approaches.

In `DOMAIN_DRIVEN_DESIGN`, Domain Event is part of tactical design alongside Entity, Value Object, Aggregate, and Repository. It expresses a meaningful occurrence in the domain language and notifies other parts after the event actually occurs.

## 1. Distinguishing Recording, Handling, and Dispatching Events

### 1.1. Aggregate Records the Domain Event

A Domain Event represents a business occurrence that has happened. Names typically use past tense, such as:

- `OrderPlaced`: an order has been placed.
- `OrderConfirmed`: an order has been confirmed.
- `PaymentCaptured`: a payment has been captured.
- `ReservationReleased`: a reservation has been released.

An Aggregate can record events into an internal list when behavior succeeds:

```java
public final class Order {
    private final OrderId id;
    private OrderStatus status;
    private final List<DomainEvent> domainEvents = new ArrayList<>();

    public void confirm(Instant occurredAt) {
        if (status != OrderStatus.PLACED) {
            throw new OrderCannotBeConfirmed(id, status);
        }

        status = OrderStatus.CONFIRMED;
        domainEvents.add(new OrderConfirmed(id, occurredAt));
    }

    public List<DomainEvent> domainEvents() {
        return List.copyOf(domainEvents);
    }

    public void clearDomainEvents() {
        domainEvents.clear();
    }
}
```

Adding an event to a list is not sending a message to a broker. It merely records what happened during the Aggregate's state change. If the transaction later rolls back, the in-memory event must also be discarded and not treated as a committed event.

### 1.2. Handling Events in the Application

The Application layer can retrieve recorded events and invoke handlers. A handler can:

- Update another model or Aggregate.
- Create a follow-up work request.
- Write additional data for auditing or read models.
- Produce an Integration Event to send to external systems.

Whether a handler runs before or after commit determines whether it participates in the same database transaction and whether its effects can be rolled back alongside the initial change.

### 1.3. External Distribution

Distribution (publish/dispatch) forwards the message to one or more subscribers, a message broker, or other systems. This is a boundary where network errors, timeouts, retries, and duplicate deliveries can occur.

```text
Aggregate behavior
       |
       v
Record Domain Event in memory
       |
       v
Application / Unit of Work
       |
       +----> Run internal handlers
       |
       +----> Save Outbox in transaction
                       |
                       v
                 Transaction commit
                       |
                       v
                 Publisher / Broker
                       |
                       v
                 External consumer
```

Avoid using a single word "dispatch" for both invoking internal handlers and sending messages to a broker if the two operations have different transactional semantics. Clearly state which stage the event is in.

## 2. What Does Transaction Completion Mean?

### 2.1. Distinguishing Persist, Flush, and Commit

When using an ORM or transaction manager, these moments are not the same:

1. **In-memory change:** the Aggregate has changed state and recorded an event.
2. **Persist:** the persistence context tracks changes to be saved.
3. **Flush:** the ORM sends SQL statements to the database. Flushing does not mean the transaction has committed.
4. **Commit:** the database confirms transaction completion according to its guarantees; changes become visible to other transactions per isolation semantics.
5. **Publish:** the message is delivered to a broker or subscriber. This is usually outside the database transaction unless a specialized transaction integration mechanism is used.

A post-`flush` callback is not a post-`commit` callback. If the transaction rolls back after a flush, the data can still be undone. When the requirement is to distribute events only after changes have committed, the actual commit boundary must be used.

### 2.2. Why Is Commit an Important Boundary?

Consumers usually treat an event as proof that the business event happened. If `OrderConfirmed` is sent out, Fulfillment may start picking items. If the transaction creating the Order subsequently rolls back, Fulfillment has acted on a commitment that does not exist.

Therefore, an event published as having happened must be tied to the commit outcome of the change that produced it. In event-sourced systems, the boundary of appending to the event stream is the source of truth; however, when using a conventional database, a mechanism is needed to ensure events and state changes do not diverge.

## 3. Dispatching Before Transaction Commit

### 3.1. How It Works

One approach is to invoke handlers immediately after the Aggregate records an event, while the database transaction is still open:

```text
BEGIN TRANSACTION
  Load Order
  Order.confirm()
  Dispatch OrderConfirmed handlers
  Save Order and handler changes
COMMIT
```

If a handler only updates data in the same database and same transaction, the handler's changes can commit or roll back together with the initial Aggregate.

For example, in a small bounded context, `OrderConfirmed` might update an internal statistics table considered part of the same transaction. If any step fails, all database changes can roll back.

### 3.2. Advantages

- Handlers can participate in the same transaction as the Aggregate change.
- An error from a handler can roll back the original transaction if policy requires it.
- Atomicity can be maintained across multiple database changes in the same transaction.
- Internal reactive logic can finish before the use case returns.

### 3.3. Risks

**Events may be acted upon even though the transaction ultimately rolls back.** If a handler sends an email, calls an API, or publishes to a broker, those effects cannot be rolled back by the database.

**Transactions are prolonged.** Handlers may execute multiple queries, call slow services, or wait on the network, increasing lock hold times and deadlock risk.

**Coupling increases.** The initial use case depends on the runtime duration and availability of all synchronous handlers.

**Hard-to-control event loops.** A handler updates another Aggregate and generates a new event, leading to nested execution chains within the same transaction.

**Aggregate boundaries can become blurred.** If multiple Aggregates always have to change in the same transaction to protect an invariant, check whether Aggregate boundaries were drawn correctly.

### 3.4. When Can Pre-Commit Handling Be Appropriate?

Consider it only when the handler:

- Runs in the same process and the same database transaction.
- Performs no non-rollbackable side effects such as sending emails, calling HTTP, or publishing to a broker.
- Truly needs to be atomic with the initial change.
- Has a small scope, predictable runtime, and creates no circular dependencies.

Even in that case, consider whether the processing should be a direct Aggregate behavior, a domain service, or an application service operation rather than an event handler. Domain Events fit best when they express a meaningful occurrence with subscribers that genuinely need to react.

### 3.5. Unsafe Example: Sending Messages Before Commit

```java
@Transactional
public void confirmOrder(OrderId id) {
    Order order = orderRepository.findById(id).orElseThrow();
    order.confirm(clock.instant());
    orderRepository.save(order);

    order.domainEvents().forEach(eventBus::publish);
}
```

If `publish` sends the message to the broker immediately, the broker can receive the event before the database commits. If commit fails or the transaction rolls back, consumers have still received `OrderConfirmed`.

Calling `publish` just before the `return` statement does not guarantee it happens after commit. In many frameworks, the transaction only commits once the transaction-managed method exits cleanly.

## 4. Distributing After Transaction Commit

### 4.1. How It Works

Another approach is to wait for the transaction to commit before calling the publisher:

```text
BEGIN TRANSACTION
  Load Order
  Order.confirm()
  Save Order
COMMIT
  Publish OrderConfirmed
```

This prevents consumers from receiving events for rolled-back changes. Yet if publishing is a separate operation after commit, a window remains where events can be lost.

### 4.2. Advantages

- Consumers receive events only after the source change has committed.
- External side effects do not hold the database transaction open.
- Broker failures do not roll back an already-committed transaction.
- Publishing can be retried without repeating the original business behavior.

### 4.3. The Gap Between Commit and Publish

Consider this sequence:

1. Database commits the Order successfully.
2. Process stops before sending `OrderConfirmed`.
3. Order is already in `CONFIRMED` state, but the broker has no event.

This is the **dual-write problem**: the application must write to two independent systems, the database and the broker. Without a shared distributed transaction, there is no guarantee both operations always succeed together merely by placing publish after commit.

### 4.4. After-Commit Callbacks Do Not Solve Dual Write Alone

Some frameworks allow registering callbacks to run after commit. Callbacks prevent publishing before commit, but if the process crashes after commit and before the callback finishes, the event is still lost.

After-commit callbacks can work for best-effort tasks or systems that tolerate rare notification loss. For events requiring reliable delivery, the intent to publish must be stored atomically with the source data.

## 5. Transactional Outbox: Writing State and Events in the Same Transaction

### 5.1. The Idea

**Transactional Outbox** solves the dual-write gap by writing both the Aggregate and an Outbox record into the same database transaction. A separate process reads the Outbox and publishes messages after the transaction has committed.

```mermaid
flowchart TD
    A[Application handles command] --> B[Aggregate records Domain Event]
    B --> C[BEGIN database transaction]
    C --> D[Save Aggregate]
    D --> E[Save message to Outbox]
    E --> F{Commit succeeded?}
    F -->|No| G[Rollback both Aggregate and Outbox]
    F -->|Yes| H[Outbox Publisher reads committed records]
    H --> I[Publish to Message Broker]
    I --> J[Mark as sent or save checkpoint]
```

If the transaction rolls back, neither the Aggregate state nor the Outbox is saved. If commit succeeds, the Outbox persists durably so the publisher can resend even after a process restart.

### 5.2. What Should an Outbox Table Store?

An illustrative schema:

```sql
CREATE TABLE outbox_messages (
    message_id       UUID PRIMARY KEY,
    aggregate_type   VARCHAR(120) NOT NULL,
    aggregate_id     VARCHAR(160) NOT NULL,
    aggregate_version BIGINT,
    event_type       VARCHAR(200) NOT NULL,
    event_version    INTEGER NOT NULL,
    occurred_at      TIMESTAMP NOT NULL,
    payload          TEXT NOT NULL,
    created_at       TIMESTAMP NOT NULL,
    published_at     TIMESTAMP,
    attempts         INTEGER NOT NULL DEFAULT 0,
    last_error       TEXT
);
```

Commonly needed fields:

- `message_id`: unique identifier of the message so consumers can deduplicate.
- `aggregate_type` and `aggregate_id`: origin of the event.
- `aggregate_version`: helps detect change order or version.
- `event_type` and `event_version`: event kind and schema version.
- `occurred_at`: timestamp when the event occurred in the domain.
- `payload`: serialized event data following the contract.
- `published_at` or equivalent status: record of successful dispatch.
- `attempts` and `last_error`: information supporting retries and operations.

Real schemas may use statuses `PENDING`, `IN_PROGRESS`, `PUBLISHED`, `FAILED`, lease/lock tokens, or CDC checkpoints. Not every system needs every column; design according to operational capabilities and actual traffic.

### 5.3. Writing Aggregate and Outbox in the Same Transaction

The application service can do:

```java
@Transactional
public void confirmOrder(OrderId id) {
    Order order = orderRepository.findById(id).orElseThrow();
    order.confirm(clock.instant());

    orderRepository.save(order);

    for (DomainEvent event : order.domainEvents()) {
        outboxRepository.insert(OutboxMessage.from(event));
    }

}
```

This snippet illustrates a shared database transaction. `orderRepository.save` and `outboxRepository.insert` must use the same transaction manager and the same database transaction. If the two repositories actually commit against two independent databases, atomicity is no longer guaranteed.

In real implementations, a Unit of Work or transaction listener can collect events from modified Aggregates and write Outbox entries automatically. Clear the in-memory event list only after successful commit, or discard the rolled-back Aggregate/Unit of Work and reload state; do not clear events too early and then reuse the object after rollback. Regardless of code organization, the core condition remains that Aggregate data and Outbox commit together or roll back together.

### 5.4. Publisher Reads and Sends Outbox

The publisher runs in the background, finds unsent messages, publishes to the broker, and records the result. Polling can be used:

```text
while running:
    claim a batch of pending outbox messages
    publish each message with message_id
    after broker acknowledgement:
        mark message as published
    on failure:
        increment attempts and schedule retry
```

To run multiple publishers concurrently, a claim/lease or row-locking mechanism is needed so two workers do not process the same batch uncontrolled. On supporting databases, `FOR UPDATE SKIP LOCKED` or an equivalent claim mechanism can be used. Do not hold a database transaction open while waiting for the broker to respond if that causes long locks; claim, publish, and mark steps must be designed to tolerate duplicate sends.

### 5.5. Why Does Outbox Typically Provide At-Least-Once?

The publisher might successfully send a message to the broker yet crash before updating `published_at`. Upon restarting, it sees the message is still unmarked and sends it again.

Therefore, Outbox usually guarantees **at-least-once delivery**: messages will be retried until acknowledged per policy, but may be delivered multiple times. This is a practical trade-off and requires idempotent consumers.

Do not claim a system has end-to-end exactly-once delivery solely because of Outbox or a broker supporting an internal exactly-once mode. You must consider the source database, broker, consumer database, and all downstream side effects.

## 6. Change Data Capture (CDC) and Outbox

### 6.1. What Is CDC?

Change Data Capture reads changes from a database's transaction log or change-tracking mechanism and turns them into a stream. When Outbox is used, CDC can read committed Outbox records and emit them as messages without continuously polling the table.

```text
Application transaction
  ├── Update Aggregate tables
  └── Insert Outbox row
          |
          v
      Database commit
          |
          v
   Transaction log / CDC connector
          |
          v
      Message Broker
```

CDC does not replace the purpose of the Outbox. The Outbox table still defines which business messages need to be emitted; CDC is the transport mechanism moving committed changes from the database to the broker.

### 6.2. How Do Polling Outbox and CDC Differ?

| Criterion | Polling Outbox | CDC From Outbox |
|---|---|---|
| Reading method | Queries unsent records | Reads transaction log / change stream |
| Latency | Depends on polling interval and batch | Can be near real-time |
| Infrastructure | Requires publisher and claim/retry mechanism | Requires connector/CDC platform and offset management |
| Marking sent | Usually updates status or checkpoint | Usually relies on connector offset/checkpoint; may still need retention management |
| Operations | Easy to start, easy to inspect with SQL | More complex, but reduces polling and scales well |
| Fit | Moderate traffic, desire direct control | High traffic or existing CDC platform |

CDC can still replay messages when a connector restarts or offsets are restored. Consumers must still handle duplicates. You also need to manage Outbox retention, schemas, transaction log read permissions, and connector recovery.

## 7. Consumers Must Be Idempotent

### 7.1. Why Can Messages Arrive Multiple Times?

Message delivery can repeat because:

- The publisher did not receive the broker acknowledgement even though the broker accepted it.
- The publisher crashed after publishing but before marking the Outbox.
- The broker redelivered the message when the consumer did not acknowledge.
- The consumer finished processing but crashed before acknowledging the message.
- A CDC connector replayed from the latest offset.

Consumers should never assume each message arrives strictly once.

### 7.2. Using Message ID for Deduplication

Consumers can store processed `message_id` values in an Inbox/Processed Messages table with a unique constraint:

```sql
CREATE TABLE processed_messages (
    consumer_name VARCHAR(120) NOT NULL,
    message_id UUID NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, message_id)
);
```

Within the same transaction as updating consumer data:

1. Attempt to insert `(consumer_name, message_id)`.
2. If the key already exists, the message has already been processed; do not apply effects again.
3. If the insert succeeds, apply the consumer's business changes.
4. Commit both the processing record and the business changes together.
5. Acknowledge the message only after the transaction commits successfully.

Pseudocode example:

```java
@Transactional
public void handle(OrderConfirmed message) {
    boolean firstDelivery = inboxRepository.tryRegister(
        "fulfillment", message.messageId()
    );

    if (!firstDelivery) {
        return;
    }

    fulfillmentService.startFor(message.orderId());
}
```

`tryRegister` must rely on a unique constraint or equivalent atomic operation, not just a query followed by an insert, because two consumers can execute concurrently.

### 7.3. Idempotency Is Not Just Ignoring Duplicate Messages

Some systems do not keep a separate Inbox table, instead making behavior idempotent using a business key or processed state. For example, creating a shipment by `OrderId` with an appropriate unique constraint can prevent creating a second shipment.

Identify which effects might repeat: creating records, charging money, sending emails, incrementing counters, or calling external APIs. If side effects lie outside the consumer's transaction, an idempotency key or reconciliation mechanism at the receiving system is required.

### 7.4. Inbox Retention

If processed message IDs are deleted too early, an old replayed message can trigger effects again. Retention duration for these records should be based on replay windows, broker retention, backup restore capabilities, and operational policies.

## 8. Event Ordering and Multiple Changes on the Same Aggregate

### 8.1. Not All Events Are Delivered in Global Order

Many brokers guarantee order only within a partition or key group, not across the entire system. Two events for the same Order can reach a consumer out of order if published across different streams or partitions.

If order matters, supply a partition key based on `aggregate_id` or an appropriate business identifier so events for the same Aggregate travel through the same stream. Exact mechanics depend on the broker.

### 8.2. Using Aggregate Version or Sequence

Events can carry `aggregate_version` or `event_sequence` so consumers can detect:

- Already-processed events.
- Late-arriving events.
- Gaps in the event stream.
- Two events whose order conflicts with consumer state.

For example, a consumer that already processed version 12 and receives version 10 can ignore it if stale events do not need replay, or route it to reconciliation. If it receives version 14 while expecting version 13, the consumer can defer or re-query depending on requirements.

### 8.3. Do Not Use Timestamps as Absolute Order

Event occurrence times (`occurred_at`) may be generated on nodes with skewed clocks. Two events with close timestamps are insufficient to determine causal order. Versions or sequences issued within an Aggregate boundary are usually more reliable for the change order of that Aggregate itself.

### 8.4. One Event or Multiple Events in the Same Transaction?

One transaction can cause an Aggregate to emit multiple events. The Outbox must preserve required ordering within the same Aggregate. An increasing sequence, transaction-local ordering, or aggregate version with event index can be used. Do not rely on arbitrary SQL query order without an explicit ordering column.

## 9. Domain Events and Integration Events

### 9.1. Domain Events Serve the Domain Model

A Domain Event expresses what happened within a bounded context. It can contain domain types, value objects, and terms suited to the internal model.

Example:

```java
public record OrderConfirmed(
    OrderId orderId,
    Instant occurredAt
) implements DomainEvent {}
```

### 9.2. Integration Events Are Exchange Contracts

When notifying other bounded contexts or external systems, the application can translate a Domain Event into an Integration Event with a published, versioned schema.

```java
public record OrderConfirmedIntegrationEvent(
    UUID messageId,
    String orderReference,
    Instant confirmedAt,
    int schemaVersion
) {}
```

You do not need to use the same class for both. Separation lets the internal model change without breaking consumer contracts. The Outbox usually stores the serialized Integration Event or a stable representation of the message to be published.

### 9.3. Do Not Publish Every Domain Event Externally

Some Domain Events serve only internal logic. Only events meaningful to external consumers need to become Integration Events. Publishing too many internal details couples bounded contexts to each other's models.

## 10. Choosing Dispatch Timing by Handler Type

No single timing fits every handler. Categorize by consistency requirements and side effects.

| Processing Type | Usually Appropriate Timing | Reason and Notes |
|---|---|---|
| Synchronous checks or calculations within the same Aggregate behavior | Inside domain behavior, before recording the event | Part of the domain decision; does not necessarily need an event handler |
| Internal data updates needing atomicity with source transaction | Before commit, in the same transaction if business boundaries allow | Failures can roll back with source changes; avoid network calls |
| Creating Outbox messages | Before commit, in the same transaction | Ensures source data and publishing intent coexist or roll back together |
| Publishing to brokers or external systems | After commit, via Outbox/CDC | Consumers do not see events from uncommitted transactions; supports retries |
| Sending emails, webhooks, or push notifications | After commit, via job/outbox | Non-rollbackable side effects; requires retries and idempotency |
| Updating read models | Usually after commit, asynchronously | Accepts eventual consistency and can be rebuilt |
| Best-effort telemetry | After commit or via a separate observability pipeline | Can tolerate losing some records depending on requirements |

If a pre-commit handler needs to update another Aggregate, examine whether the two parts truly require an atomic invariant. If yes, Aggregate or bounded context boundaries may need review. If not, post-commit events and eventual consistency usually reduce coupling.

## 11. Failure Matrix by Dispatch Timing

| Failure Point | Direct Publish Before Commit | Direct Publish After Commit | Using Outbox |
|---|---|---|---|
| Source transaction rolls back | Consumer may have received wrong event | Not published if callback runs only after commit | Outbox rolls back with Aggregate; no message |
| Process crashes before commit | Message may already be out even though data rolled back | No message yet | Aggregate and Outbox uncommitted; no message |
| Process crashes right after commit | Consumer may have received event even though data was not yet committed then | Event can be lost in the commit-publish gap | Outbox remains in database and will be retried by publisher |
| Broker temporarily down | Can prolong or fail source transaction | Event may be lost without durable retry storage | Outbox retains message for retry when broker recovers |
| Publisher crashes after broker acks but before marking | May send duplicate | May send duplicate on manual retry | May send duplicate; consumers need idempotency |
| Consumer finishes processing without acknowledging | Broker may redeliver | Broker may redeliver | Broker may redeliver; Inbox/idempotency protects effects |

This matrix shows that Outbox does not eliminate all failures. It eliminates the message-loss gap between committing source data and persisting publishing intent. Sending and consuming steps still require retries, idempotency, and operational observability.

## 12. Operating an Outbox Safely

### 12.1. Retrying With Backoff

If the broker or network temporarily fails, the publisher should retry with exponential backoff and jitter to prevent multiple workers from causing load spikes. Distinguish transient errors from unsendable data errors like malformed schemas.

### 12.2. Dead-Lettering and Persistent Failures

A message can fail repeatedly due to an invalid schema, excessive size, or broker rejection. You need an error status, alerts, payload inspection capability, and a fix/replay workflow. Do not silently drop a message after several retries if the business needs it.

### 12.3. Do Not Delete Outbox Records Too Early

Retaining published messages for a period supports auditing and investigations. When cleaning up, consider CDC checkpoints, replay capability, broker retention, and compliance requirements. Tables can be partitioned by time or archived to avoid unbounded growth.

### 12.4. Monitoring Metrics

Useful metrics include:

- Number of pending messages.
- Age of the oldest pending message.
- Latency from commit to publish.
- Publish success rate and retry counts.
- Number of messages in error/dead-letter state.
- Consumer duplicate rate or processing failures.
- Projection/read model lag.

An Outbox can function correctly in code yet stall for hours. Monitoring message age and backlog is usually more informative than only looking at successful publish counts.

## 13. Testing Dispatch Timing

### 13.1. Transaction Rollback Must Not Leave Committed Messages

Tests should verify:

1. Aggregate changes and records an event.
2. Repository saves Aggregate and Outbox.
3. Intentionally force the transaction to roll back.
4. Verify neither the Aggregate change nor the Outbox exists after rollback.
5. Publisher has no corresponding message to send.

### 13.2. Successful Commit Must Leave an Outbox Record

Successful transaction tests should verify Aggregate and Outbox coexist after commit. You do not necessarily have to call a real broker in unit tests; you can check the Outbox record and test the publisher separately.

### 13.3. Duplicate Publisher Sends Remain Safe

Simulate the case where the broker accepted the message but the publisher has not marked success. The publisher resends the same `message_id`. The consumer must produce only one business effect.

### 13.4. Consumer Rollback Must Not Mark Processed

If the consumer writes Inbox and updates data in the same transaction, intentionally fail the update. After rollback, the Inbox record must also roll back so the broker can redeliver the message and the consumer can retry.

### 13.5. Testing Event Ordering

For Aggregates emitting multiple events, verify that publisher and consumer preserve required order by aggregate ID/version. Simulate duplicate events, late events, and missing sequences.

### 13.6. Testing After-Commit Callbacks

If using after-commit callbacks, test that callbacks do not run when the transaction rolls back. Also note the limitation: unit testing callbacks does not prove recovery when the process crashes after commit; Outbox or a durable mechanism is what closes that gap.

## 14. Process for Selecting a Dispatch Strategy

You can follow these steps:

```mermaid
flowchart TD
    A[Aggregate records Domain Event] --> B{Does handler need the same source transaction?}
    B -->|Yes| C{Only updating internal data in same DB?}
    C -->|Yes| D[Handle before commit in same transaction]
    C -->|No| E[Review invariants and boundaries; avoid external side effects]
    B -->|No| F{Does event need reliable delivery after commit?}
    F -->|Yes| G[Transactional Outbox or CDC]
    F -->|No| H[Best-effort after-commit callback if loss is acceptable]
    G --> I[Publisher retries and idempotent consumer]
    D --> J[Test rollback and concurrency]
    E --> J
    H --> K[Monitor event-loss limits]
    I --> L[Test duplicates, ordering, and replay]
```

Before deciding, answer:

1. What does the event mean and who needs to receive it?
2. Must the handler share the same invariant as the source Aggregate?
3. Does the handler update the same database or call external systems?
4. Are consumers allowed to see the event before the source transaction commits?
5. If the process crashes immediately after commit, is losing the event acceptable?
6. Is Outbox, CDC, or a best-effort callback needed?
7. How does the publisher handle retries, leases, and dead-lettering?
8. Which message ID or business key does the consumer use for deduplication?
9. Is per-Aggregate ordering required?
10. How are event schemas versioned and kept compatible?
11. Who monitors backlog, errors, and dispatch latency?

## 15. Common Mistakes

**Publishing as soon as the Aggregate records an event.** Recording in memory does not mean the transaction has committed. Consumers may act on data that will roll back.

**Assuming after-commit callbacks guarantee no message loss.** Callbacks may not execute if the process crashes after commit. For critical events, store publishing intent in the Outbox within the same transaction.

**Assuming Outbox guarantees exactly-once.** The publisher can send successfully and then crash before marking. Design for at-least-once and idempotent consumers.

**Calling HTTP or sending emails in a pre-commit handler.** External side effects do not roll back with the database and can prolong transactions.

**Using an internal event class as a permanent public contract.** The domain model can evolve. Create Integration Events and version schemas when publishing.

**Lacking a message ID.** Without a message identifier, consumers struggle to detect redeliveries and avoid duplicate effects.

**Marking Outbox as sent before broker confirmation.** If the broker did not receive the message, the record is marked complete and may be lost permanently.

**Marking Inbox outside the business processing transaction.** If Inbox commits while the business update rolls back, the next delivery may be skipped even though the effect never happened.

**Using timestamps to infer absolute order.** Clocks across nodes can skew. Use version/sequence within an Aggregate scope when order matters.

**Letting the Outbox grow unbounded or errors go unmonitored.** Retention, archiving, backlog alerts, and dead-letter handling workflows are needed.

## 16. Checklist

Before implementing Domain Event dispatch, check:

- [ ] Aggregates record events only after domain behavior succeeds.
- [ ] Recording events, running handlers, and publishing messages are distinguished.
- [ ] Transaction boundaries and commit timing are clearly defined.
- [ ] Nothing is published externally before commit if consumers interpret events as occurrences that have happened.
- [ ] Pre-commit handlers perform only work that can roll back within the same transaction.
- [ ] The dual-write gap is evaluated if publishing directly after commit.
- [ ] Important events are written to the Outbox in the same transaction as the Aggregate.
- [ ] The publisher sends only committed messages and uses safe retries/claims.
- [ ] Consumers are idempotent via Inbox, message ID, or business key.
- [ ] Inbox and consumer business changes commit together.
- [ ] Event ordering by aggregate ID/version is defined when needed.
- [ ] Domain Events and Integration Events have clear boundaries.
- [ ] Event schemas have versioning and compatibility policies.
- [ ] Monitoring exists for backlog, retries, dead-lettering, and publish latency.
- [ ] Tests cover rollback, crash window, duplicates, ordering, and replay.

## 17. Self-Check Questions

1. Why is adding a Domain Event to a list in an Aggregate not publishing yet?
2. What can happen if `OrderConfirmed` is published before the transaction commits?
3. Why do after-commit callbacks still have an event-loss window?
4. What does the Transactional Outbox guarantee when the database transaction rolls back?
5. Why does Outbox typically provide at-least-once rather than end-to-end exactly-once?
6. How should a consumer combine Inbox and business updates inside a transaction?
7. Does CDC replace Outbox?
8. When the order of events for the same Aggregate matters, what information should be used?
9. When can a pre-commit handler be reasonable?
10. Why should emails not be sent or HTTP calls made in a synchronous pre-commit handler?

**Suggested answers:**

- Question 1: The event has only been recorded in the Aggregate's memory. There is not yet a guarantee that the transaction committed or the message reached consumers.
- Question 2: Consumers might act on a confirmed order while the source transaction subsequently rolls back.
- Question 3: The process can crash after commit but before the callback completes; the database changed, yet the message was not sent.
- Question 4: The Aggregate and Outbox roll back together, leaving no message for an uncommitted change.
- Question 5: The publisher can send successfully and then crash before marking it sent, causing a resend. Consumers need deduplication.
- Question 6: Write the Inbox and business changes in the same transaction; acknowledge the broker only after commit. If the transaction rolls back, the Inbox record rolls back too.
- Question 7: No. Outbox defines which business messages need to be emitted; CDC is one mechanism for reading committed changes from the database to forward messages.
- Question 8: Use aggregate ID as the partition key and aggregate version/sequence to detect duplicates, late arrivals, or missing order.
- Question 9: When the handler only updates internal data in the same database, genuinely needs atomicity with the source change, and performs no external side effects.
- Question 10: Emails/HTTP do not roll back with the database. Consumers or recipients can see effects even if the source transaction fails; network calls also prolong transactions and hold locks.

## Conclusion

Domain Event dispatch timing must be grounded in transaction boundaries and required reliability levels. Pre-commit handling is only suitable for internal work that genuinely needs the same transaction and can roll back. Publishing directly after commit avoids notifying about uncommitted changes, yet still has a message-loss window if the process crashes. For events requiring reliable delivery, Transactional Outbox or CDC from Outbox stores state and publishing intent in the same transaction; the publisher retries after commit and consumers process idempotently. Combining message IDs, version/sequence, operational observability, and failure testing allows bounded contexts to collaborate without trading off domain model correctness.

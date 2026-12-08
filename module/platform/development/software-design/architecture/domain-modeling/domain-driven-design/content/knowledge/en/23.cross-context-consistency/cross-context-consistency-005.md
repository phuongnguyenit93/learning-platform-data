# Transactional Outbox: Bridging Data Persistence and Event Publishing

In a DDD system with multiple Bounded Contexts, a change in one context often needs to be known by another. For example, Ordering confirms an order and Inventory must receive the event to reserve stock; Payment completes payment and Ordering must update the order status. A message broker enables contexts to exchange events without calling each other's databases directly.

The difficulty is that an application often must perform two operations: **writing changes to the database** and **sending an event to the message broker**. These two operations belong to two different resource systems. If the database commits successfully but publishing fails, other contexts never receive the event. If publishing succeeds but the database rolls back, other contexts receive an event describing a change that was never saved.

Transactional Outbox bridges this gap by writing both the business change and an event record in **the same database transaction**. A relay process reads committed Outbox records and sends them to the broker. This ensures the intent to publish an event is durably persisted alongside the business change; the relay can retry on failures.

## 1. The Dual-Write Problem

### 1.1. A Use Case Needs to Write to a Database and Publish a Message

Suppose Ordering handles the order confirmation use case:

1. Change Order status from Submitted to Confirmed.
2. Emit an OrderConfirmed event so Inventory and related contexts can continue processing.

A straightforward implementation:

~~~java
@Transactional
public void confirmOrder(OrderId orderId) {
    Order order = orders.findById(orderId)
        .orElseThrow(() -> new OrderNotFound(orderId));

    order.confirm();
    orders.save(order);

    messageBroker.publish(new OrderConfirmed(order.id()));
}
~~~

This code looks simple but contains two independent writes: a database commit and a broker publish. The transaction annotation typically manages only database resources enrolled in the transaction; it does not automatically make the publish operation part of the database transaction.

### 1.2. Either Order Can Produce Inconsistent Data

If publishing happens before the database commits:

- The broker receives OrderConfirmed.
- Consumers start reserving stock or sending notifications.
- Ordering's database transaction fails and rolls back.
- Consumers have acted upon an order that was never confirmed.

If the database commits first and then publishing happens:

- The database persists Order in Confirmed status.
- The process crashes, the broker loses connectivity, or publish times out.
- The Order is confirmed, but no event exists for other contexts to process.

No sequential call order eliminates both failure windows when two systems do not participate in a shared atomic commit mechanism.

### 1.3. Failure Scenario Matrix

| Operation Order | Failure | Consequence |
|---|---|---|
| Publish then commit | Database rolls back | Consumers receive an event with no corresponding persisted change |
| Commit then publish | Broker does not receive message | Change is saved, but other contexts are not notified |
| Commit then publish | Process stops between operations | No reliable way to know the message still needs to be sent |
| Publish timeout | Broker may or may not have received it | Retrying may create duplicate messages |

This is the dual-write problem: a use case must write to two systems without a shared atomic transaction confirming both.

### 1.4. Why Catching Exceptions and Retrying Isn't Enough

You might try retrying publish in a catch block or using a job scanning unsent records. However, if the "needs sending" state only lives in memory, the process can crash before persisting that state.

A separate status table updated after commit also introduces a new dual write: the business database committed, but updating the delivery status failed. A durable trace written in the same transaction as the original change is required.

## 2. The Idea Behind Transactional Outbox

An Outbox is a table or structure storing integration events that need to be published. When a use case modifies an aggregate, the application writes:

- The aggregate change.
- An Outbox record containing the event to send.

These two writes use the same database connection and the same transaction. Therefore:

- If the transaction commits, both the business change and the Outbox record exist.
- If the transaction rolls back, neither exists.

Another process, commonly called an Outbox Relay or Publisher, reads committed Outbox records and sends messages to the broker.

~~~mermaid
flowchart LR
    A["Application Service"] --> B["Domain Aggregate"]
    B --> C["State change"]
    A --> D["Outbox Repository"]
    C --> E[("Database")]
    D --> E
    E --> F["Outbox Relay"]
    F --> G["Message Broker"]
    G --> H["Consumer in another context"]
~~~

The key point is that the broker does not need to participate in the database transaction. The database transaction only needs to durably save the business change and the intent to publish the event. The relay handles turning that intent into an external message.

## 3. What Does the Outbox Guarantee?

### 3.1. Guarantees Atomicity of Two Records in the Database

Suppose Order and OutboxEvent reside in the same database:

~~~sql
BEGIN;

UPDATE orders
SET status = 'CONFIRMED'
WHERE id = :order_id;

INSERT INTO outbox_event (
    id,
    aggregate_type,
    aggregate_id,
    event_type,
    payload,
    occurred_at
) VALUES (
    :event_id,
    'Order',
    :order_id,
    'OrderConfirmed',
    :payload,
    CURRENT_TIMESTAMP
);

COMMIT;
~~~

If the Outbox INSERT fails, the transaction does not commit and the Order UPDATE rolls back as well. If the transaction commits, the relay can find the stored event.

The SQL example uses conceptual parameter syntax; data types, JSON columns, and ID generation depend on the database.

### 3.2. Does Not Guarantee Broker Exactly-Once Delivery

The Outbox does not make the database and the broker a single atomic transaction. The relay can still send a message successfully and crash before marking the record sent.

Upon restart, the relay sees the record unmarked and sends it again. Therefore, the common model is **at-least-once delivery**: messages may be sent more than once, so consumers must handle redelivery safely.

Do not promote the Outbox as an end-to-end exactly-once mechanism. Its goal is to avoid losing the intent to emit an event after a business change commits, while accepting possible duplicate delivery so retries are safe.

### 3.3. Key Condition: Same Database Transaction

Atomic writes only work when the aggregate and the Outbox record are written within the same transaction on the same database resource supporting that transaction.

If the Outbox resides in a different database, the two writes become a dual write again. If business data lives in two independent databases, an Outbox in one database cannot automatically guarantee atomic commit for both.

In a microservices architecture, each service typically owns its own database and writes a local Outbox alongside its own changes. Coordination across services happens via messages and Saga workflows or eventual consistency.

## 4. Distinguishing Domain Events from Integration Events

### 4.1. Domain Events Express What Happened in the Domain Model

A Domain Event is an event meaningful in the language of a Bounded Context, such as:

- OrderConfirmed.
- RefundApproved.
- StockReserved.

It can be used internally within the domain/application to trigger subsequent behaviors. Domain Events typically carry types and semantics tied to the owning context's domain model.

### 4.2. Integration Events Are Exchange Contracts Between Contexts

An Integration Event is a message published externally so other contexts can understand and react to it. The contract needs to be more stable than internal implementation details.

For example, the domain model may have an Order object with many methods and internal types, whereas the integration event only needs:

~~~json
{
  "eventId": "6a65a5e0-95a6-4cb0-9b57-32fdde44e5b2",
  "eventType": "ordering.order-confirmed",
  "eventVersion": 1,
  "occurredAt": "2026-11-18T08:30:00Z",
  "aggregateId": "order-123",
  "data": {
    "orderId": "order-123",
    "buyerId": "buyer-42",
    "currency": "VND",
    "totalAmount": "1250000"
  }
}
~~~

Consumers do not need to know how the Order class is implemented. They only need a meaningful schema with enough data to fulfill their context's responsibilities.

### 4.3. Mapping Domain Events to Integration Events

The application layer or a dedicated mapper can convert domain events into integration events:

1. The aggregate executes behavior and records domain events.
2. The application layer collects domain events after the behavior.
3. A mapper translates events into public contracts.
4. The Outbox Repository writes integration events in the current database transaction.
5. The relay publishes committed events.

Do not serialize an entire aggregate or ORM entity directly into the Outbox. Doing so couples external contracts to lazy proxies, internal associations, sensitive fields, and database structure.

### 4.4. Snapshot Data at Event Time

The payload should describe the event at the time it occurred. For instance, OrderConfirmed should preserve the total amount and currency confirmed under policy at that moment.

Do not store only the aggregate ID and have the relay load the current Order hours later to build the payload. In the meantime, the Order may have changed address, status, or total; the emitted message would misrepresent the event's point in time.

Create immutable integration events and persist the payload snapshot in the same transaction as the business change.

## 5. Designing the Outbox Table

An Outbox table typically includes the following fields:

| Field | Purpose |
|---|---|
| id | Unique event ID, used as message ID and idempotency key |
| aggregate_type | Type of aggregate emitting the event |
| aggregate_id | Identity of the aggregate |
| aggregate_sequence | Event sequence within an aggregate, if needed |
| event_type | Stable event name |
| event_version | Schema version |
| payload | Integration event content |
| occurred_at | Business occurrence timestamp |
| created_at | Timestamp when the Outbox record was inserted |
| published_at | Timestamp when relay confirmed broker acceptance |
| attempts | Number of relay send attempts |
| next_attempt_at | Earliest time allowed for next retry |
| locked_by / locked_until | Lease info when multiple relays run concurrently |
| last_error | Most recent error, truncated or encoded safely |

Not every system needs all fields. Choose the structure based on retry, observability, ordering, and retention needs.

### 5.1. PostgreSQL Schema Example

~~~sql
CREATE TABLE outbox_event (
    id UUID PRIMARY KEY,
    aggregate_type VARCHAR(120) NOT NULL,
    aggregate_id VARCHAR(160) NOT NULL,
    aggregate_sequence BIGINT,
    event_type VARCHAR(200) NOT NULL,
    event_version INTEGER NOT NULL,
    payload JSONB NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at TIMESTAMPTZ,
    attempts INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    locked_by VARCHAR(120),
    locked_until TIMESTAMPTZ,
    last_error TEXT
);

CREATE INDEX ix_outbox_pending
    ON outbox_event (next_attempt_at, created_at)
    WHERE published_at IS NULL;

CREATE UNIQUE INDEX ux_outbox_aggregate_sequence
    ON outbox_event (
        aggregate_type,
        aggregate_id,
        aggregate_sequence
    )
    WHERE aggregate_sequence IS NOT NULL;
~~~

A partial index on unpublished records keeps the relay from scanning full history. Index syntax and strategies must be verified against the actual database and polling queries.

### 5.2. IDs and Sequences Serve Different Roles

- Event ID uniquely identifies a message across retries.
- Aggregate ID indicates which Entity/Aggregate the event belongs to.
- Aggregate sequence represents event order in the aggregate lifecycle.
- OccurredAt is the business timestamp, not when the broker guaranteed receipt.

Do not rely on timestamps alone to guarantee strict ordering. Two events can share the same timestamp, system clocks can skew, and multiple relays may process concurrently.

### 5.3. Payloads Should Follow a Defined Schema

JSON payloads are often convenient for integration events, but require:

- Defining required and optional fields.
- Specifying formats for monetary amounts, timestamps, IDs, and enums.
- Avoiding serializing Java class names or internal object graphs.
- Including an event version or schema identifier.
- Controlling personal data and secrets.

## 6. Writing Outbox Alongside Aggregate in Spring/JPA

### 6.1. Application Service Coordinates One Transaction

The application service loads the aggregate, executes domain behavior, and writes Outbox records. Both the aggregate repository and the Outbox repository must participate in the same transaction manager and the same database transaction.

~~~java
@Service
public class ConfirmOrderService {
    private final OrderRepository orders;
    private final OutboxRepository outbox;
    private final IntegrationEventMapper eventMapper;

    public ConfirmOrderService(
            OrderRepository orders,
            OutboxRepository outbox,
            IntegrationEventMapper eventMapper) {
        this.orders = orders;
        this.outbox = outbox;
        this.eventMapper = eventMapper;
    }

    @Transactional
    public void confirm(OrderId orderId) {
        Order order = orders.findById(orderId)
            .orElseThrow(() -> new OrderNotFound(orderId));

        order.confirm();

        List<IntegrationEvent> events =
            eventMapper.toIntegrationEvents(order.pullDomainEvents());

        outbox.saveAll(events.stream()
            .map(OutboxRecord::from)
            .toList());
    }
}
~~~

This snippet illustrates coordination. `pullDomainEvents`, the mapper, and `OutboxRecord` are example components implemented according to project conventions. Calling `saveAll` must share the same transaction as the Order change.

If the Outbox insert fails, the exception must trigger transaction rollback according to configured rollback rules. If the application catches the exception and continues committing without proper handling, intended atomicity breaks.

### 6.2. Outbox Writing Repository

~~~java
public interface OutboxRepository {
    void saveAll(List<OutboxRecord> records);
}
~~~

The JPA adapter can use `EntityManager` or a Spring Data repository. Do not open an independent transaction with `REQUIRES_NEW` for the Outbox if the goal is committing alongside aggregate changes.

### 6.3. Integration Event Mapping

~~~java
public record OrderConfirmedV1(
    UUID eventId,
    String orderId,
    String buyerId,
    String currency,
    String totalAmount,
    Instant occurredAt
) implements IntegrationEvent {
}
~~~

The event DTO does not need a direct reference to the Order Entity. Values are copied into immutable data when the use case creates the event.

### 6.4. Watch Out for Transaction Manager and Database Alignment

Placing two statements inside the same `@Transactional` method is insufficient if they actually use two different transaction managers or two different databases. Verify:

- Order repository and Outbox repository use the same database.
- They participate in the same transaction manager.
- No independent propagation commits the Outbox early.
- No asynchronous boundary splits Outbox writing onto another thread.
- The transaction rolls back when either write fails.

This is the core technical requirement of the pattern.

## 7. Outbox Relay: Moving Events from Database to Broker

The Relay is the component that reads committed Outbox records and sends messages to the broker. Two common approaches exist: polling publisher and Change Data Capture (CDC).

### 7.1. Polling Publisher

A polling publisher periodically queries the Outbox table for unsent records:

1. Find a batch of events due to be sent.
2. Claim the batch to prevent multiple workers from sending simultaneously.
3. Commit the claim or lease.
4. Send events to the broker.
5. Once the broker acknowledges, mark events published.
6. On failure, schedule retries.

Polling is easy to implement and requires no separate CDC infrastructure. In return, you must manage poll frequency, batch size, leases, indexes, and query load.

### 7.2. Claiming Records with Multiple Workers

If multiple relays run concurrently, they should not read and send the same batch without coordination. In PostgreSQL, `FOR UPDATE SKIP LOCKED` lets each worker claim distinct rows.

Conceptual example:

~~~sql
WITH candidates AS (
    SELECT id
    FROM outbox_event
    WHERE published_at IS NULL
      AND next_attempt_at <= now()
      AND (locked_until IS NULL OR locked_until < now())
    ORDER BY created_at, id
    LIMIT :batch_size
    FOR UPDATE SKIP LOCKED
)
UPDATE outbox_event AS event
SET locked_by = :worker_id,
    locked_until = now() + interval '30 seconds',
    attempts = attempts + 1
FROM candidates
WHERE event.id = candidates.id
RETURNING event.*;
~~~

The claim transaction should be short and commit before calling the broker. The lease allows another worker to reclaim records if the current worker crashes and the lease expires.

This is a PostgreSQL-specific example; other databases have different locking syntax and claim patterns. Check query plans, lease durations, and behavior when broker processing exceeds the lease.

### 7.3. Sending Messages and Confirming

After claiming, the relay sends payloads to the broker. Only mark published after receiving acknowledgement according to the semantics of the client/broker in use.

~~~java
for (OutboxRecord record : claimedRecords) {
    try {
        broker.publish(
            record.eventType(),
            record.aggregateId(),
            record.payload(),
            record.id().toString()
        );

        outbox.markPublished(record.id(), clock.instant());
    } catch (Exception error) {
        outbox.scheduleRetry(
            record.id(),
            nextAttempt(record.attempts()),
            safeErrorCode(error)
        );
    }
}
~~~

This code illustrates only the flow. Clearly determine whether the publish API is synchronous or asynchronous and whether acknowledgement means the broker accepted, durably persisted, or merely buffered the message on the client.

Do not hold database row locks during broker calls if network latency is unbounded. Claiming via a lease and then sending outside the transaction reduces lock hold times, while permitting duplicate sends if a worker fails between broker acknowledgement and updating the Outbox.

When updating status, the relay should verify the record still belongs to the current worker's lease/token—for example, via `locked_by = :worker_id`. This prevents a stale worker from overwriting a newer claim after lease expiration. `scheduleRetry` must also set `next_attempt_at` and release the lease atomically. Leases/tokens do not eliminate duplicates if the broker already received the event before the worker crashed.

### 7.4. Why Duplicate Delivery Must Be Accepted

Suppose:

1. Relay sends event E.
2. Broker persists E and returns acknowledgement.
3. Relay crashes before updating `published_at`.
4. Lease expires.
5. Another worker resends E.

The database still sees E as unpublished, so retrying is the right behavior to avoid losing events. Consumers may receive E twice; idempotency must be handled on the receiving side.

There is no reliable way to infer from a timeout that the broker never received the message. That is why retries must be combined with event IDs and consumer idempotency.

## 8. Change Data Capture (CDC) as a Relay

### 8.1. What Is CDC?

CDC reads committed changes from the database's transaction log or change stream and forwards them to downstream systems. With Outbox, the application still writes events into the Outbox table in the same transaction; a CDC connector reads new records and emits messages.

For example, ecosystems might use Debezium with Kafka Connect and an Outbox Event Router. Exact configuration depends on the database, connector, and Outbox schema.

### 8.2. Polling vs. CDC

| Criterion | Polling Publisher | CDC |
|---|---|---|
| Read mechanism | Queries unpublished records | Reads transaction log/change stream |
| Latency | Tied to poll interval or batching | Can be near real-time |
| Operations | Manage workers, leases, retries | Manage connectors, offsets, and log retention |
| Database load | Repeated queries and status updates | Log reading; may need schema/table routing |
| Flexibility | Easy to customize per-record logic | Depends on connector and routing capabilities |
| Suitable for | Small/medium systems wanting direct control | Large event-streaming systems or existing CDC setups |

CDC does not eliminate idempotency requirements. Connectors can replay events upon restart or when offsets have not been committed. Consumers still need to handle duplicate messages.

### 8.3. Who Marks Events as Sent?

With polling, the application typically updates Outbox status as published or writes a timestamp. With CDC, the connector manages log offsets; Outbox records can be retained and cleaned up according to retention policies.

Do not configure CDC to track deletes while also purging the Outbox too early without understanding how the connector reads logs and schemas. Cleanup workflows must be compatible with how CDC processes data.

## 9. Retries, Backoff, and Poison Events

### 9.1. Controlled Retries

Broker or network errors can be transient. Relays should retry using exponential backoff with jitter to avoid many workers flooding the broker simultaneously:

~~~text
delay = min(maxDelay, baseDelay * 2^attempt)
nextAttempt = now + delay + randomJitter
~~~

Bound consecutive retry counts or transition to a state requiring intervention as needed. Do not delete an event merely because a few send attempts failed.

### 9.2. Error Classification

- Transient network or broker errors: retry.
- Broker rejection due to quota or unavailability: back off and alert.
- Invalid payload: likely a data/schema error requiring quarantine or a dead-letter workflow.
- Expired credentials: pause or slow down relay and alert operations.
- Oversized event: handle according to broker limits and payload contracts; do not infinitely retry the exact same payload.

### 9.3. Poison Events

A poison event is a record that continuously fails due to a non-transient issue, such as a bad schema or oversized payload. If one bad event blocks an entire batch, subsequent events can starve.

Options:

- Record a status requiring intervention while preserving the payload.
- Move error metadata to a dead-letter store with controlled access.
- Allow operators to retry after fixing dependencies or mappings.
- Retain event ID and attempt history for auditing.
- Alert based on the age of the oldest unsent event.

Do not silently skip or delete failing events, as doing so can drop a cross-context business step.

### 9.4. Do Not Blindly Retry Permanent Errors

Repeatedly retrying an invalid payload will not make it valid. Distinguish transient errors from errors needing intervention. A sound retry policy includes a terminal status or controlled manual handling process.

## 10. Consumer-Side Idempotency

### 10.1. Consumers Must Assume Duplicate Messages

Because relays can redeliver, consumers must handle the same event multiple times without repeating unintended business side effects.

A common approach is an Inbox or ProcessedMessage table:

~~~sql
CREATE TABLE processed_message (
    consumer_name VARCHAR(160) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
~~~

The consumer opens a database transaction, records the event ID, and applies business changes in the same transaction:

~~~java
@Transactional
public void handle(OrderConfirmed event) {
    boolean firstDelivery =
        inbox.tryRecord("inventory-order-confirmed", event.eventId());

    if (!firstDelivery) {
        return;
    }

    Stock stock = stocks.findForOrder(event.orderId())
        .orElseThrow(() -> new StockNotFound(event.orderId()));

    stock.reserve(event.lines());
}
~~~

This example assumes `tryRecord` uses a unique constraint to distinguish the first delivery from duplicate messages. If stock processing fails and the transaction rolls back, the Inbox insert also rolls back; the broker can redeliver for a retry.

### 10.2. Inbox Insert and Business Update Must Share a Transaction

If a consumer marks an event processed and updates business state in a separate transaction, the process can stop between the two operations:

- Inbox recorded but business state not updated: redelivery is skipped, losing processing.
- Business state updated but Inbox not recorded: redelivery can apply the effect a second time.

Putting the Inbox insert and business changes in the same local transaction prevents this failure window when they share the same database.

The consumer must also acknowledge (ack) the message to the broker after the local database transaction commits successfully. If it acks first and the transaction rolls back, the broker may not redeliver even though business changes were never saved. If commit succeeds but ack fails, the broker may redeliver; the Inbox will detect the duplicate delivery.

### 10.3. Idempotency Is Not Just Storing Event IDs

Event ID identifies a single emission instance. If a publisher generates a new event ID on each retry, consumers cannot recognize it as the same message. The relay must keep the event ID unchanged across all retries.

If a business rule must prevent duplicates by business key—for example, an order can only be reserved once—the consumer may also need a unique constraint or idempotency key on Order ID. Event ID and business idempotency address two distinct layers.

Some brokers offer idempotent producers to reduce duplicates caused by retries within a producer session/sequence. That feature helps, but does not replace the Inbox: relays can restart, resend previously committed events, or publish across new producer sessions.

### 10.4. Atomic Inbox Recording

`tryRecord` should use an atomic insert backed by a unique key to accurately answer whether this message has already been recorded by the consumer. In PostgreSQL:

~~~sql
INSERT INTO processed_message (consumer_name, event_id)
VALUES (:consumer_name, :event_id)
ON CONFLICT DO NOTHING
RETURNING event_id;
~~~

A returned row means this delivery was newly recorded; no returned row means the event was previously processed. This avoids relying on a check-then-insert query that suffers from race conditions when two deliveries arrive concurrently. Do not arbitrarily catch a unique-constraint exception and continue using the same transaction, as the provider/database may have already marked the transaction rollback-only.

## 11. Event Ordering per Aggregate

### 11.1. Why Can Ordering Be Inverted?

An Order may emit:

1. OrderSubmitted.
2. OrderConfirmed.
3. OrderCancelled.

If multiple relay workers publish in parallel, the second event can reach the broker before the first. Brokers may also guarantee ordering only within a single partition or stream.

### 11.2. Using Aggregate Sequences

An aggregate can maintain a monotonically increasing sequence for each emitted event. The Outbox stores the sequence alongside aggregate ID:

| Aggregate ID | Sequence | Event |
|---|---:|---|
| order-123 | 1 | OrderSubmitted |
| order-123 | 2 | OrderConfirmed |
| order-123 | 3 | OrderCancelled |

Consumers can inspect the sequence to detect late, duplicate, or missing events. Aggregate ID can serve as a partition key so events for the same aggregate land in the same partition.

### 11.3. Publishing the Next Event Only After the Previous One Is Handled

If strict ordering is a hard requirement, the relay must avoid claiming sequence N+1 while N has not yet been confirmed published. Options include:

- Partitioning workers by aggregate key.
- Querying only the earliest unpublished event per aggregate.
- Using a sequential stream per partition.
- Having consumers check sequences and defer early-arriving events.

The trade-off is reduced throughput and parallelism when one aggregate generates many events. Enforce ordering only at the scope genuinely needed—typically per aggregate or partition—rather than demanding system-wide global ordering.

### 11.4. Timestamps Do Not Replace Sequences

Timestamps can collide, skew across nodes, or reflect record creation time rather than commit order. When business order matters, use a sequence assigned under controlled rules by the aggregate or storage layer.

## 12. Versioning and Evolution of Event Contracts

Integration events are contracts between Bounded Contexts. When contracts evolve, producers and consumers may deploy at different times.

### 12.1. Compatible Changes

Adding optional fields with sensible defaults is usually more compatible than renaming or changing existing field types. Still, compatibility depends on serializers, schema registries, and how consumers handle unknown fields.

### 12.2. Breaking Changes

Changes such as removing required fields, changing semantics, changing units, or altering structure can cause older consumers to misprocess messages.

Solutions may include:

- Incrementing the event version.
- Maintaining backward-compatible consumers during transition periods.
- Emitting the new event alongside the old during planned migrations.
- Using schema registries and compatibility policies.
- Transforming older payloads via adapters when replays are needed.

### 12.3. Old Events May Be Replayed

Outbox records or event archives may be used for incident replays. Therefore, payloads must contain enough information for consumers to interpret events according to their schema version.

Do not reconstruct old events from current aggregate state. Preserve payload snapshots or retain required historical data.

## 13. Payload Security and Privacy

The Outbox stores a copy of data destined for other contexts. That creates an additional storage location that must be secured.

- Include only data consumers genuinely need.
- Never put passwords, access tokens, secrets, or credentials into events.
- Minimize personal data; consider tokens/references instead of full sensitive records.
- Secure databases, logs, dead-letter stores, and admin tools.
- Define retention periods for the Outbox and payload archives.
- Have policies for handling data deletion or anonymization obligations.

Do not write full exception traces or sensitive payloads into `last_error`. Store error codes and sanitized diagnostic details instead.

## 14. Operating and Observing the Outbox

The Outbox creates a durable queue inside the database. If the relay stalls for a long time, unpublished records pile up. Monitor both record count and record age.

Useful metrics:

- Number of unpublished Outbox records.
- Age of the oldest unpublished event.
- Time elapsed from occurred_at to published_at.
- Retry counts and quarantined event counts.
- Event creation rate vs. publish rate.
- Broker acknowledgement failures.
- Batch processing time and records per batch.
- Duplicate messages detected by consumers.

### 14.1. Backlogs and Alerting

A steadily growing backlog may indicate broker unavailability, insufficient relay workers, slow polling queries, or repeatedly failing payloads.

Alerts should be based on the age of unsent events and backlog trends, not just a fixed count threshold. A backlog of 1,000 events may be normal during peak traffic, yet abnormal in a system averaging a few events per minute.

### 14.2. Cleanup and Retention

Published Outbox records can be deleted or archived after a retention period. Retain them long enough for:

- Incident investigation.
- Controlled replays.
- Cross-checking with brokers and consumers.
- Audit requirements.

With CDC, cleanup must follow connector and transaction log requirements. With polling, partition by time or delete in batches to avoid huge cleanup transactions.

Do not delete unpublished records or actively leased records without an explicit recovery workflow.

### 14.3. Manual Operational Controls

Operators may need to:

- View events and retry history.
- Pause the relay.
- Retry an event after fixing underlying errors.
- Move an event to a manual-handling status.
- Look up by event ID, aggregate ID, and correlation ID.

Manual actions must be audited, permission-checked, and guarded against accidentally replaying sensitive payloads.

## 15. Outbox in Sagas and Multi-Bounded Context Workflows

The Outbox is commonly a building block in event-driven architectures and Sagas.

Order placement flow example:

1. Ordering confirms the order and writes OrderConfirmed + Outbox in a local transaction.
2. Relay publishes OrderConfirmed.
3. Inventory receives the event, writes Inbox, and reserves stock in Inventory's transaction.
4. Inventory writes StockReserved or StockReservationRejected to its own Outbox.
5. Ordering receives the outcome and continues the workflow.
6. If reservation fails, Ordering can cancel the order or trigger compensating steps per policy.

Each service owns its own database and writes an Outbox for events it emits. There is no single database transaction spanning the entire Saga.

~~~mermaid
sequenceDiagram
    participant O as Ordering
    participant ODB as Ordering DB
    participant OR as Ordering Relay
    participant B as Broker
    participant I as Inventory
    participant IDB as Inventory DB
    participant IR as Inventory Relay
    O->>ODB: Confirm Order + Outbox
    Note over ODB: Local commit
    OR->>ODB: Read Outbox
    OR->>B: OrderConfirmed
    B->>I: OrderConfirmed
    I->>IDB: Inbox + Reserve Stock + Outbox
    Note over IDB: Local commit
    IR->>IDB: Read Outbox
    IR->>B: StockReserved
    B->>O: StockReserved
~~~

If a step cannot complete, the Saga coordinates retries, timeouts, and compensation. The Outbox ensures emitting each step's events is tied to its local transaction; it does not define compensation policies itself.

## 16. Comparison with Alternatives

| Approach | Advantages | Limitations |
|---|---|---|
| Direct publish inside transaction | Short code, easy to start | Database and broker do not commit atomically; can emit events for rolled-back changes |
| Publish post-commit via in-memory callback | Does not emit when transaction rolls back | Process can crash after commit before sending; publish intent is not durable |
| Transactional Outbox + polling | Easy to understand, direct control of retries and leases | Polling adds query load; requires managing backlogs and duplicates |
| Transactional Outbox + CDC | Low latency, leverages transaction log | More complex connector, offset, schema, and retention operations |
| Distributed transaction/2PC | Can coordinate multiple resources where supported | High coupling, complexity, and support constraints; not the default for microservices |

Not every use case needs an Outbox. If message delivery is non-critical, best-effort may be acceptable. If an event is a required signal for another context to continue a business workflow, Outbox is usually worth considering.

## 17. Testing Transactional Outbox

### 17.1. Aggregate and Outbox Commit Together

Test the happy path:

- Order transitions to Confirmed.
- Outbox contains the right integration event.
- Event ID and payload match the business state at confirmation time.

### 17.2. Rollback Leaves Neither Change

Force the Outbox insert to fail or raise an error prior to commit:

- Order is not saved in Confirmed status.
- Outbox event does not exist.
- No message is published.

This is the most critical test to verify the two writes truly share the same transaction.

### 17.3. Relay Retries

Test scenarios:

- Broker unavailable: event is not marked published.
- Broker acknowledgement succeeds: event is marked published.
- Worker dies after acknowledgement but before marking: event can be resent.
- Lease expires: another worker can claim the event.
- Malformed payload: event is quarantined or moved to intervention status per policy.

### 17.4. Consumer Idempotency

Deliver the same event ID twice:

- First delivery writes Inbox and applies business changes.
- Second delivery is recognized as a duplicate.
- Business effect occurs only once in the consumer's database.

### 17.5. Ordering Tests

If per-aggregate event ordering is required, emit multiple events for the same aggregate and verify relay/consumers do not apply a later sequence before an earlier sequence. Also test that two distinct aggregates can still be processed in parallel.

## 18. Common Mistakes

**Publishing directly before committing.** Consumers can receive events for rolled-back changes. Write to the Outbox in the same transaction and publish after commit.

**Committing database then sending messages without persisting send intent.** Process can crash between the two operations and lose events. Outbox persists emit intent durably.

**Writing Outbox in a separate transaction.** The two writes are no longer atomic. Outbox must join the aggregate write transaction.

**Placing Outbox in a different database.** The dual-write problem returns unless another distributed mechanism is used. Place the Outbox in the event-emitting service's database.

**Assuming Outbox guarantees exactly-once.** Relays can send duplicates. Keep event IDs stable and design idempotent consumers.

**Marking published before broker confirmation.** If publish fails afterward, the event disappears from the pending queue. Update status only after acknowledgement under chosen semantics.

**Holding row locks during broker calls.** Network calls can hang and hold database locks. Use claim/lease with short transactions when appropriate.

**Ignoring event ordering.** Multiple workers can invert order. Use aggregate sequences and partition/claim policies when order matters.

**Serializing ORM Entities directly.** Payloads can drag in lazy relations, sensitive data, and internal contracts. Create dedicated integration event DTOs.

**Constructing payload from current aggregate when relay runs.** State may have changed. Save payload snapshots at business occurrence time.

**Retrying infinitely without observability.** Poison events consume resources and starve batches. Use backoff, error classification, quarantine, and alerts.

**Purging Outbox too early.** Investigation, replay, and CDC may lose needed data. Define retention based on operational needs.

**Skipping Inbox at consumers.** Duplicate deliveries can repeat business effects. Use event IDs, unique constraints, and local transactions.

## 19. Design and Implementation Process

1. Identify which business changes need to be communicated to other contexts.
2. Determine integration events and what data consumers need.
3. Separate internal domain events from public integration events.
4. Design event ID, aggregate ID, sequence, event type, version, and payload.
5. Create the Outbox table in the emitting service's database.
6. Put aggregate writes and Outbox records in the same transaction.
7. Build polling or CDC relay based on scale and operational capability.
8. Design acknowledgement, leases, retries, backoff, and poison-event workflows.
9. Ensure consumer idempotency with Inbox or business idempotency keys.
10. Determine at what aggregate/partition scope event ordering must be preserved.
11. Design schema evolution, retention, cleanup, and payload access control.
12. Test rollbacks, retries, duplicates, ordering, and process crashes.
13. Monitor backlog, event age, publish latency, and consumer failures in production.

~~~mermaid
flowchart TD
    A["Use case changes aggregate"] --> B["Create integration event snapshot"]
    B --> C["Write aggregate + Outbox in same transaction"]
    C --> D{"Transaction commits?"}
    D -->|No| E["Roll back both"]
    D -->|Yes| F["Relay reads committed Outbox"]
    F --> G["Publish to broker"]
    G --> H{"Broker acknowledges?"}
    H -->|No| I["Backoff and retry"]
    I --> F
    H -->|Yes| J["Mark published"]
    G --> K["Consumer receives message"]
    K --> L["Inbox/idempotency + business update"]
~~~

## 20. Pre-Production Outbox Checklist

**Atomicity**

- Do Aggregate and Outbox share the same database transaction?
- Do they use the same transaction manager and datasource?
- Does a failed Outbox insert roll back aggregate changes?
- Are there any code paths publishing directly and bypassing the Outbox?

**Event Contract**

- Is Event ID unique and preserved across retries?
- Is Payload a snapshot at the time the business event occurred?
- Are Event type, version, timestamp, and aggregate identity clear?
- Are sensitive data and internal object graphs excluded?
- Are schema compatibility and replay policies in place?

**Relay**

- Is claim/lease safe when running multiple workers?
- Is published marked only after acknowledgement?
- Do retries have appropriate backoff, jitter, and bounds?
- Can poison events be quarantined and handled manually?
- Is event ordering enforced when required by the business?

**Consumer**

- Is the consumer idempotent for the same event ID?
- Do Inbox insert and business update share the same local transaction?
- Are there business keys/unique constraints to prevent duplicate business effects?
- Are stale events, mismatched versions, and out-of-order events handled?

**Operations**

- Are there dashboards for backlog, oldest event age, and publish latency?
- Are there alerts for stalled relays or stuck events?
- Are retention and cleanup safe for replay/CDC?
- Can operators look up, retry, and audit actions?
- Are correlation IDs present to trace a workflow across multiple contexts?

Transactional Outbox links business changes to the intent to emit events via a single database commit. The relay is responsible for delivering that intent to the broker and retrying when needed; consumers are responsible for handling redeliveries safely. Combining these parts with stable event contracts, appropriate ordering, and operational observability lets Bounded Contexts coordinate more reliably without sharing database transactions across systems.

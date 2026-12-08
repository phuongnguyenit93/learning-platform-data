# At-Most-Once and At-Least-Once Delivery Semantics in Asynchronous Communication

## 1. Context and Objectives

In microservices architecture, a service can publish messages to a message broker for another service to process later. This communication style reduces synchronous coupling, smooths traffic spikes, and supports long-running workflows. However, sending messages over a network always involves uncertainty: a producer sends a message but receives no acknowledgment, a consumer finishes processing and loses connection before acknowledging, a broker restarts, or a consumer receives the same message multiple times.

Therefore, when designing asynchronous communication, you must define **delivery semantics**: how many times a message may be attempted for delivery to a consumer within the scope and conditions guaranteed by the system.

Two common semantics are:

- **At-most-once:** the system does not actively redeliver the same message under the given mechanism once delivery/consumption is recorded. A message may fail to arrive or fail to be processed successfully.
- **At-least-once:** the system can redeliver if it is uncertain whether the previous attempt was processed/acknowledged. When conditions around storage, retries, retention, and recoverability hold, it aims to eventually deliver each message at least once, though **duplicate deliveries may occur**.

More important than terminology is distinguishing **message delivery**, **business processing**, and **external side effects**. At-least-once does not automatically ensure an order is created only once or a customer is charged only once.

### Expected Outcomes

After this lesson, readers can:

1. Explain the difference between at-most-once and at-least-once, along with the consequences of lost or duplicate messages.
2. Identify the impact of acknowledgment / offset commit timing when a consumer fails.
3. Understand the roles of producer retries, broker durability, message retention, and consumer idempotency.
4. Select semantics based on business risk, tolerance for reprocessing, and operational cost.
5. Design consumer flows with local transactions, deduplication/inbox, retries, dead-lettering, and reconciliation.
6. Avoid confusing broker delivery semantics with an end-to-end exactly-once guarantee for the entire business workflow.

## 2. Base Model: Producer → Broker → Consumer

A minimal diagram:

```mermaid
sequenceDiagram
    participant P as Producer
    participant B as Broker
    participant C as Consumer
    P->>B: Publish(eventId, payload)
    B-->>P: Publish acknowledgment
    B->>C: Deliver(eventId, payload)
    C->>C: Validate + business processing
    C-->>B: Ack / commit offset
```

These steps are not a single atomic transaction.

- **Producer** creates the message and may wait for the broker to acknowledge acceptance or durable persistence.
- **Broker** holds and delivers the message according to configured guarantees, such as persistence, replication, and retention.
- **Consumer** receives, processes, and acknowledges consumption—or withholds acknowledgment on error.
- **Business data store** may be the consumer's own database; the broker does not automatically know whether the database transaction committed.
- **External side effects**, such as sending an email or calling a payment gateway, may succeed before the consumer sends its acknowledgment.

A network failure can occur **between any two steps**. Those "non-atomic gaps" determine whether the system can lose or duplicate messages.

## 3. Properly Understanding Three Distinct Guarantee Layers

Architecture documentation should state clearly **which layer a guarantee applies to**:

| Layer | The Real Question | Example |
| --- | --- | --- |
| Producer → Broker | Did the broker receive and store the message? Does the producer retry? | Publish OrderPlaced, await broker ack |
| Broker → Consumer | If the consumer dies before acking, is the message redelivered? | Consumer receives message, processes, then calls basicAck or commits offset |
| Consumer → Business effect | Does receiving the same message twice cause the side effect twice? | Deducting stock twice, sending two emails, charging twice |

A system can use **at-least-once delivery** from the broker yet achieve an **effectively-once business effect** for an operation through idempotency and local transactions. Conversely, even if the broker never duplicates deliveries, it cannot save you from a producer emitting two events with different IDs for the same business request, or a user clicking "Pay" twice.

Therefore, separate three identities:

- **Message identity:** the same logical message received again, retaining the same eventId/messageId.
- **Business operation identity:** the same business request or task, e.g., paymentRequestId, reservationId, or orderId + operationType.
- **Delivery attempt identity:** each physical delivery from broker to consumer, which may have a distinct attempt number or delivery tag.

Two distinct eventIds can still represent **the same business operation** if upstream emitted duplicates. Deduplicating by eventId and enforcing idempotency by business key address different classes of failures.

## 4. At-Most-Once: Possible Loss, No Active Redelivery

### 4.1. Conditional Definition

At-most-once means that within the scope of the delivery mechanism under consideration, **a message is delivered or attempted for processing at most once**. If a failure occurs after the mechanism marks the message consumed, there is no redelivery to compensate.

Common implementations:

- Consumer acknowledges / commits offset **before** completing processing.
- Or the broker discards the message upon delivery without appropriate acknowledgment/requeue support.
- Or the producer does not retry when a send fails or its outcome is unknown, trading potential message loss.

At-most-once is not a promise that **each business operation will run only once across the whole system**. If a producer emits two separate messages from the same action, the consumer can still see two messages. It only describes delivery bounds under a defined scope, identity, and mechanism.

### 4.2. Timeline: Ack First, Process Later

```mermaid
sequenceDiagram
    participant B as Broker
    participant C as Consumer
    participant DB as Business DB
    B->>C: Deliver M
    C-->>B: Ack M / commit offset
    Note over C: Consumer crashes
    Note over B,DB: M is not redelivered
    Note over DB: Business effect has not occurred
```

If the consumer crashes after acking but before writing data, **the message can be lost from a business standpoint**. The broker has already recorded consumption and will not automatically redeliver.

Similarly, if processing fails due to a bug, having acked upfront leaves no automatic retry path unless the application maintains an independent store/replay system.

### 4.3. When Is At-Most-Once Acceptable?

- High-frequency metrics, telemetry, or logs where losing a few data points is acceptable.
- Non-essential UI updates where the underlying data source can be refreshed.
- Ephemeral status signals, such as cursor position or "typing," in loss-tolerant environments.
- Events that can be fully reconstructed from an authoritative data source where losing one message violates no invariant.

**Do not default to at-most-once** for financial transactions, orders, inventory adjustments, access provisioning, or tasks requiring an audit trail. In those cases, losing a message can leave business state silently wrong.

### 4.4. Trade-Offs

Typical benefits: simpler processing path, fewer redeliveries/retries, suitable for low-value data. However, "no duplicates from redelivery" comes at the price of **omission risk**.

At-most-once does not guarantee low latency in all cases, nor does it automatically guarantee correctness. Whether cost is low or high depends on broker type, data, volume, and monitoring.

## 5. At-Least-Once: Prioritize Avoiding Loss, Accept Duplicates

### 5.1. Conditional Definition

At-least-once allows **redelivering** a message when the system has not received reliable confirmation of processing. The goal is for a message to eventually be delivered at least once, provided the broker still holds it, retention/TTL or retry policies have not expired, the consumer/broker can recover, and no unhandled permanent error blocks it.

The term "at-least-once" **must not be understood as an infinite absolute guarantee**. A message deleted by retention, DLQ policy, unrecoverable storage failure, or lost before the broker confirms durable receipt may still fail to produce the desired business effect.

### 5.2. Timeline: Process First, Ack Later

```mermaid
sequenceDiagram
    participant B as Broker
    participant C as Consumer
    participant DB as Business DB
    B->>C: Deliver M
    C->>DB: Apply business change
    DB-->>C: Commit success
    Note over C: Consumer crashes before ack
    B->>C: Redeliver M after recovery
    C->>DB: May attempt same change again
    C-->>B: Ack after handling M
```

**Critical gap:** the database committed, yet the broker never saw the acknowledgment. The broker must assume the consumer did not finish and may redeliver. If business logic is not idempotent, the same side effect can execute a second time.

This is not a broker bug. It is **correct at-least-once behavior** in a situation where "not yet processed" is indistinguishable from "processed but ack lost."

### 5.3. Core Principles

With at-least-once:

1. **Keep message identity stable** across retries/redeliveries.
2. **Do not ack before durable business processing or recoverable processing state is recorded.**
3. **Consumers must be idempotent**, or use duplicate detection bound to the transaction.
4. **Controlled retries** with backoff, caps, error classification, and DLQ routing.
5. **Reconciliation plans** for steps involving external side effects.
6. **Observability** over retries, consumer lag, age, DLQs, duplicates, and processing errors.

## 6. Comparison Table: At-Most-Once vs. At-Least-Once

| Criterion | At-Most-Once | At-Least-Once |
| --- | --- | --- |
| Primary goal | Avoid redelivering a message within configured scope | Avoid dropping messages by allowing redelivery |
| Can messages be lost? | Yes | Still possible if guarantee/retention conditions fail or unrecoverable errors occur |
| Can messages be duplicated? | Not via redelivery within the examined scope | Yes, and must be treated as normal |
| Ack / offset commit | Typically before processing completes | After durable processing |
| Consumer crash after receipt | Can lose the message | Typically leads to redelivery if unacked |
| Idempotency requirement | Still useful against producer duplicates | Essential to prevent duplicate effects |
| Operational cost | Can be lower, less replay | Needs retries, deduplication, DLQs, and monitoring |
| Suitable data | Telemetry not requiring every single point | Many domain events, commands, and critical workflows |
| Notable consequence | Missing data | Repeated execution if unprotected |

**Choosing is not picking between "safe" and "unsafe" via a single label.** You must evaluate the impact of data loss vs. duplicate processing, reconcilability, and operational budget.

## 7. Four Crash Points to Remember

Consider a consumer receiving message M, updating a database, and sending ack.

| Failure Point | If Acked Before Processing | If Acked After Commit |
| --- | --- | --- |
| Crash before receiving M | Depends on broker retention of M | Depends on broker retention of M |
| Crash after receiving, before DB commit | M can be lost if ack was already recorded | M can be redelivered |
| DB commits then crashes before ack | If ack recorded: no redelivery | M can be redelivered: **must be idempotent** |
| Ack succeeds then crashes | No redelivery | No redelivery; business effect must be durable |

For Kafka offset commits, remember offsets record **group consumption progress**, not an external database transaction. For AMQP/RabbitMQ, manual ack confirms delivery processing on a channel, without committing the application's database transaction.

A useful design-review question:

> "If the database has already changed and the consumer dies before the broker knows, will the next run do something dangerous?"

If the answer is "it could charge money or deduct inventory again," the system is not yet safe for at-least-once processing in that flow.

## 8. Producers Can Also Duplicate or Lose Messages

Delivery is not just a consumer concern. Producers and brokers have their own points of uncertainty.

### 8.1. Not Retrying When Publish Outcome Is Unknown

A producer sends a message to the broker; the network times out before the producer receives an ack. Both situations are possible:

- The broker **never received or persisted** the message.
- The broker **received and persisted** it, but the return ack was lost.

If the producer chooses not to retry, messages can be lost. If it retries immediately, duplicates can be created, depending on whether the broker/producer supports idempotent publishing and its guarantee scope.

### 8.2. Retrying Publishes While Preserving Business/Event Identity

When retrying, do not generate a new eventId on each send attempt of **the same logical event**, unless semantics truly treat it as a new event. Preserving eventId, aggregateId, version, and an appropriate business key enables consumers to detect duplicates.

A publishing system can combine:

- Strong enough broker producer acknowledgments for durability requirements.
- Appropriate replication/persistence.
- Producer idempotence where supported by technology.
- Transactional outbox to avoid "DB committed but message never published."
- Retries with backoff and monitoring for permanent errors.

Each mechanism closes a different gap; one mechanism does not automatically replace the others.

### 8.3. Transactional Outbox

Common scenario:

1. Order service writes the order to the DB.
2. Order service publishes OrderPlaced.
3. App crashes between the two steps.

If the DB commit succeeds but publish never happens, downstream never learns about the new order. If publish happens first and the DB rolls back, downstream sees an order that does not exist.

Outbox closes the gap **within the same database transaction**:

```mermaid
sequenceDiagram
    participant A as Order Service
    participant DB as Order DB
    participant R as Outbox Relay
    participant B as Broker
    A->>DB: Begin local transaction
    A->>DB: Insert order
    A->>DB: Insert outbox(eventId, payload)
    A->>DB: Commit
    R->>DB: Read unsent outbox
    R->>B: Publish event
    B-->>R: Broker ack
    R->>DB: Mark/persist delivery progress
```

The relay may crash after the broker accepts the event but before marking the outbox record sent; it can publish **the same event** again. Thus, outbox pairs naturally with **at-least-once publishing** and consumer idempotency.

Do not interpret outbox as an end-to-end exactly-once guarantee. It guarantees business changes and publishing intent are saved together in the same local transaction, while the relay process can still execute multiple times.

## 9. Consumer Idempotency: Same Message, Unchanged Business Outcome

### 9.1. Definition

An operation is **idempotent** if reapplying it with the same identity and conditions produces no additional business effect beyond the first successful execution.

Examples:

- "Set order O-123 status to CONFIRMED if currently PENDING" can be designed idempotently.
- "Decrement inventory by 2 units" is **not** idempotent if re-executed without protection.
- "Record reservation R-100 once" can be idempotent with proper unique constraints and transactions.
- "Send email" is an external side effect; it does not become idempotent merely because a listener checks a simple flag.

Distinguish:

- **Idempotency by state:** checking state machine, version, or conditional update.
- **Idempotency by key:** persisting processed messageId or businessOperationId.
- **Idempotency by external provider:** passing an idempotency key to a payment gateway or external API if supported.

### 9.2. Identifiers Must Be Stable and Properly Scoped

An eventId can prevent reprocessing the same event. However, if two events with different IDs both carry the command "reserve 2 units for reservation R-100," deduplicating solely by eventId can still create two reservations. In that case, you need a unique constraint on **reservationId**, the business operation identity.

A good idempotency key must:

1. Distinguish two genuinely different operations.
2. Stay unchanged across retries/redeliveries of the same operation.
3. Have a clear scope: tenant, consumer, aggregate, or business operation.
4. Have a TTL/retention policy matching the window during which duplicates can arrive.
5. Prevent payload changes under the same key from silently being treated as identical requests when that could cause errors.

For instance, use `(tenantId, reservationId)` as the unique key for a reservation request; if received again with a different quantity, return a conflict error or apply explicit reconciliation rules rather than silently ignoring it.

### 9.3. Transactional Inbox / `processed_messages`

A common pattern for handling at-least-once on relational databases:

- Maintain a table recording processed messages with a unique key on consumer and messageId.
- Within the **same local transaction** as business updates, record the processed marker.
- If a duplicate arrives, the unique constraint detects prior processing and avoids repeating the business effect.
- Only ack the broker **after the transaction commits successfully**.

Illustrative schema:

```sql
CREATE TABLE processed_message (
    consumer_name VARCHAR(100) NOT NULL,
    message_id    VARCHAR(150) NOT NULL,
    processed_at  TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, message_id)
);

CREATE TABLE reservation (
    reservation_id VARCHAR(150) PRIMARY KEY,
    sku            VARCHAR(100) NOT NULL,
    quantity       INTEGER NOT NULL,
    status         VARCHAR(30) NOT NULL
);
```

Here, the unique constraint on `processed_message` handles **duplicate deliveries**; the unique constraint on `reservation` handles **duplicate business commands**. These are two complementary layers of protection.

## 10. Safe At-Least-Once Processing Flow with a Database

### 10.1. Framework-Agnostic Pseudocode

```text
function onMessage(message):
    validate message identity, schema and business key

    begin local DB transaction
        try insert processed_message(consumerName, messageId)
        if insert says "duplicate":
            rollback/finish duplicate path safely
            ack message
            return

        load business aggregate with appropriate concurrency control
        validate state transition / business operation idempotency
        apply business change
        persist aggregate and any outgoing outbox events
    commit local DB transaction

    ack message
```

This pseudocode illustrates the idea without covering every error branch. In many databases, **a unique constraint violation marks the current transaction as failed**; you cannot keep executing SQL as if the transaction were healthy. Use insert-if-not-exists / `ON CONFLICT DO NOTHING` (per database), rollback and re-read, or an appropriate separate-transaction exception strategy.

Key technical requirements:

- Do not apply business changes and mark deduplication **in a separate transaction**.
- Do not rely solely on `SELECT` followed by `INSERT` without a unique constraint; two concurrent consumers can both see "unprocessed."
- Do not ack the broker before local commit.
- For external side effects, save the **intent to call externally** in an outbox/command record and execute separately; you cannot roll back an external provider by rolling back your database.
- When detecting a duplicate, only ack if durable evidence shows it **already succeeded** or the workflow is safely continuing; do not confuse "in progress" with "done."

### 10.2. Java/Spring Boot Example: Transactional Handler Service

The following example uses the SQL insert-if-absent concept for `processed_message` (with an adapter implemented using database-supported primitives). The consumer receives messages via a listener.

```java
public record StockReservedEvent(
    String eventId,
    String reservationId,
    String sku,
    int quantity
) {}

public interface ProcessedMessageStore {
    // Returns true when uniquely inserted in the current transaction.
    // Returns false when (consumer, eventId) already exists.
    boolean tryInsert(String consumer, String eventId);
}

public interface ReservationRepository {
    boolean existsByReservationId(String reservationId);
    void create(String reservationId, String sku, int quantity);
}

@Service
public class StockReservationHandler {
    private static final String CONSUMER = "fulfillment";

    private final ProcessedMessageStore processed;
    private final ReservationRepository reservations;

    public StockReservationHandler(
        ProcessedMessageStore processed,
        ReservationRepository reservations
    ) {
        this.processed = processed;
        this.reservations = reservations;
    }

    @Transactional
    public void handle(StockReservedEvent event) {
        boolean firstDelivery = processed.tryInsert(
            CONSUMER, event.eventId());

        if (!firstDelivery) {
            return; // Already committed from a previous processing attempt.
        }

        if (!reservations.existsByReservationId(
                event.reservationId())) {
            reservations.create(
                event.reservationId(),
                event.sku(),
                event.quantity());
        }
    }
}
```

**Conditions for this example to be valid:** `processed` and `reservations` must share the **same transaction manager and a storage engine supporting atomic commits**; the `reservation` table must have a unique constraint on `reservationId`; and request/payload conflict policies must be defined. A `SELECT existsByReservationId` does not replace a unique constraint or concurrency control.

If the business domain is not merely "create once" but involves multiple states, use a state machine and optimistic locking to guard valid transitions rather than a simplistic "if exists, ignore" everywhere.

### 10.3. Message Receiving and Acknowledgment Adapter

```text
onBrokerDelivery(envelope, ackHandle):
    event = deserializeAndValidate(envelope)

    try:
        transactionalHandler.handle(event)
        ackHandle.ack()          // only after handle commits
    catch TransientFailure:
        retryOrNackWithBackoff()
    catch PermanentBusinessOrSchemaFailure:
        sendToDLQWithEvidenceThenAckOrNackAccordingToPolicy()
```

Know the exact semantics of your broker and framework:

- Some listener containers auto-ack when the method returns normally; others use manual ack.
- Batched messages can share offsets/ranges; committing progress out of order can lose unprocessed messages.
- If a consumer processes with multiple threads concurrently, manage ordering, partition ownership, and ack positions carefully.
- Do not assume "called `ack()`" means the broker definitely recorded it; connection drops can still cause redelivery.

**Acking after commit does not eliminate duplicates.** It shifts priority from "can lose" to "can duplicate," so it must be paired with idempotency.

## 11. Kafka: How Does Offset Commit Affect Semantics?

Apache Kafka typically tracks consumer group progress by offset per topic-partition. For a consumer reading multiple records from a partition, committing offset N means the group considers records prior to N consumed according to application semantics.

### 11.1. At-Most-Once on Kafka

A typical approach is **committing offsets before processing records**:

```text
poll records
commit offsets covering those records
process records
```

If a crash occurs after commit and before processing, records are not automatically re-read by the group from the committed offset. This yields at-most-once within the examined group/partition/offset scope. Potential business message loss is a deliberate trade-off.

Periodic auto-commit of offsets **does not guarantee either at-most-once or at-least-once as intended if code does not control poll, batch processing, and commit timing**. Check actual settings, polling positions, batch handling, and commit execution.

### 11.2. At-Least-Once on Kafka

A typical approach:

```text
poll records
for each record in ordered processing scope:
    perform durable processing
commit offset after successful processing
```

If the consumer crashes before committing the offset, records already processed whose progress was not recorded can be delivered to another consumer in the same group after a rebalance, or to the same consumer after restart.

Points to watch:

- Offset **N+1** is typically committed after successfully processing record at offset N in a partition; avoid off-by-one errors.
- With batches, do not commit past an unprocessed or failed record without a compensating policy.
- During a rebalance, a consumer can lose partition ownership; handle pending work/acks per framework mechanics.
- With parallel processing, offsets cannot simply be committed just because a later record finished while an earlier record is still failing.
- Kafka retention, compaction, broker durability, and producer settings affect recoverability beyond offset-commit logic alone.

### 11.3. Kafka Producer Idempotence and Transactions Do Not Make Everything Exactly-Once

Kafka provides idempotent producers and transactions supporting strong guarantees for certain **read from Kafka → process → write back to Kafka** pipelines, combined with committing consumer offsets inside the Kafka transaction under proper configuration.

However:

- A Kafka transaction **does not automatically cover PostgreSQL, an email gateway, or an external payment API**.
- Consumers using `isolation.level=read_committed` can avoid reading records from aborted Kafka transactions in corresponding flows.
- When consumers update external databases outside Kafka, you still must solve transaction boundaries, duplicate delivery, and idempotency.
- "Exactly once" must always state **what object and scope**: records in a topic, state store, database, or a business side effect.

Therefore, avoid blanket claims like "enabling exactly-once on the broker solves duplicate transactions."

## 12. RabbitMQ/AMQP: Manual Ack and Redelivery

In RabbitMQ's queue model, producers publish messages, the broker delivers to consumers, and consumers confirm with acknowledgments. Basic cases:

- **Auto-ack:** the broker considers the delivery accepted without waiting for business processing to finish. A consumer crash after receipt can lose work; better suited for loss-tolerant cases.
- **Manual ack:** the consumer only calls `basicAck` after work succeeds. If the channel/connection closes while unacked deliveries remain, messages are typically requeued/redelivered according to queue semantics and configuration.
- **basicNack/basicReject:** can reject and choose whether to requeue; requires clear policies to avoid infinite requeue loops.
- **Prefetch:** caps unacked deliveries per consumer/channel, influencing backpressure and fairness.

Illustrative example:

```text
delivery = receiveFromQueue()
try:
    durableProcessWithIdempotency(delivery.message)
    basicAck(delivery.deliveryTag)
catch TransientFailure:
    routeForDelayedRetryOrNackAccordingToPolicy()
catch PoisonMessage:
    routeToDeadLetterForInvestigation()
```

How requeue, dead-letter exchanges, quorum queues, publisher confirms, and persistence behave depends on actual RabbitMQ configuration. Never assume manual ack alone guarantees messages survive every broker failure; queue/message durability and replication are separate parts of the design.

If a consumer receives the same message twice, **`deliveryTag` can change across deliveries**. Do not use `deliveryTag` as a business deduplication key; use `eventId` or `businessOperationId` in payload/headers.

## 13. Retries, Backoff, and Dead-Lettering Are Mandatory

### 13.1. Error Classification

| Error Type | Example | Handling Direction |
| --- | --- | --- |
| Transient infrastructure | DB connection reset, temporary broker loss, HTTP 503 | Retry with backoff and limits, preserving idempotency |
| Permanent invalid payload | Invalid schema, missing required field | Do not hot-retry infinitely; save info to DLQ/triage |
| Business rejection | Insufficient stock, invalid state transition | Record business outcome; do not treat as transient failure |
| Unknown outcome | Timeout after calling gateway; unknown whether charged | Reconcile using the old key before acting again |
| Programming bug | NullPointerException on valid unexpected input | Quarantine message, alert, fix code then replay safely |

**Infinite retries** on permanently failing messages cause hot loops, stall partitions/queues, burn CPU, and starve healthy messages.

### 13.2. Retry Policies Should Specify Concrete Terms

- Maximum attempts or time limit.
- Increasing wait intervals and jitter to prevent thundering herds.
- Distinction between transient and permanent errors.
- Impact on message ordering and keys/partitions.
- Action upon exhaustion: DLQ, retry topic, quarantine, alert, or required business state.
- How to replay without creating duplicate business effects.
- End-to-end timeouts and deadlines so each layer does not retry independently without bound.

### 13.3. Dead-Letter Queue Does Not Mean "Processed"

Moving a message to a DLQ merely moves the problem to a manageable place; the intended business effect still may not have happened. You need:

1. Store `eventId`, safely redacted/handled payload, error, and timestamp.
2. Attach `correlationId`/`causationId` for tracing.
3. Restrict sensitive data and enforce access permissions.
4. Procedures for fixing bugs, replaying, and deciding when skipping is valid.
5. Monitor oldest DLQ age, unresolved message count, and SLAs.
6. Upon replay, ensure idempotent consumers continue preventing duplicate processing.

Do not mark "exactly once" merely because a message was acked after moving to a DLQ: that is the **end of a delivery attempt**, not necessarily business completion.

## 14. At-Least-Once and Handling External Side Effects

Local atomicity has boundaries.

For example, a consumer receives `PaymentRequested`:

1. Calls payment gateway.
2. Gateway authorizes successfully.
3. Consumer crashes before saving result to DB and acking.
4. Broker redelivers the message.

If the listener calls the gateway again with a **new key**, the customer can be authorized/charged twice. Even with an inbox marking the message processed in the DB, whether you mark before or after the external call, no single native ACID transaction covers both the gateway and your DB.

### 14.1. Safer Design

- Generate a stable **payment attempt ID / idempotency key** for one business operation.
- Persist the attempt state and key to the DB before calling the gateway in a recoverable workflow.
- Send the same idempotency key on retries if the gateway supports it.
- When a timeout leaves the outcome unknown, **query/reconcile using the old key** rather than issuing a new request with a different key.
- Persist `PaymentAuthorized`/`Declined` in a local transaction and outbox the event downstream.
- Have exception policies when a provider supports neither idempotency nor status lookup APIs.

### 14.2. Illustrative State Diagram

```mermaid
stateDiagram-v2
    [*] --> Received
    Received --> AttemptRecorded
    AttemptRecorded --> Authorizing
    Authorizing --> Authorized: Gateway confirms
    Authorizing --> Declined: Gateway rejects
    Authorizing --> Unknown: Timeout/connection lost
    Unknown --> Authorized: Reconciliation finds success
    Unknown --> Declined: Reconciliation finds rejection
    Unknown --> ManualReview: Cannot resolve
    Authorized --> EventPending
    Declined --> EventPending
    EventPending --> EventPublished
```

Key point: **Unknown does not equal Failed**. If you do not know whether the gateway processed the request, automatically "retrying as a new request" can cause duplicate side effects.

### 14.3. "Exactly-Once Business Effect" Must Be Concretely Defined

For a pure database write, a unique business key and local transaction can achieve a once-only effect even if messages arrive multiple times. For external APIs, a once-only effect also depends on the **provider's idempotency contract** or a reconciliation mechanism.

Write requirements like: "Each `reservationId` creates at most one valid reservation; `StockReserveRequested` may be redelivered; the consumer uses a unique constraint and transaction." That phrasing is verifiable, unlike claiming "the service processes exactly once."

## 15. How Ordering, Concurrency, and Duplicates Interact

At-least-once/at-most-once is an axis independent of **processing order**.

Suppose an order has two events:

- `OrderConfirmed(version=5)`.
- `OrderCancelled(version=6)`.

If a consumer receives version 6 before version 5, the older message must not revert the order back to Confirmed. You need a state machine and version check, or appropriate partition-key/serialization design.

**Duplicates + out-of-order arrivals** can happen simultaneously; deduplicating by `messageId` handles duplicates, not ordering.

Related techniques:

- Partition/group messages by `aggregateId` when ordering within a partition is needed.
- Use version/sequence numbers and optimistic concurrency.
- Guard transitions via a state machine.
- Buffer or discard stale messages according to policy.
- In parallel consumers, avoid committing/acking past earlier messages that have not yet succeeded.
- Do not assume a system-wide total broker order; many brokers only provide ordering within a bounded scope.

Distinguish **stale/superseded events** from **corrupt messages**. An older event can be safely ignored if the consumer proves state has moved past it, whereas a malformed payload requires separate monitoring.

## 16. Choosing Delivery Semantics by Business Case

### 16.1. Scenario A: Non-Essential Telemetry

A service emits CPU gauges every few seconds. Losing one data point does not break business logic, and a fresh sample arrives shortly.

You can use at-most-once or a pipeline allowing sampling/backpressure drops. The main goal is performance and resource bounds, not replaying every point.

However, if the data feeds billing or compliance, the assumption "losing one point is fine" no longer holds.

### 16.2. Scenario B: Sending Notification Emails

An `OrderConfirmed` event triggers an email:

- Duplicates annoy users; loss may miss critical notices.
- At-least-once provides retries during transient provider outages.
- Requires unique notification intent per event/business key, delivery status tracking, and provider idempotency if available.
- Without provider idempotency, a gap "email sent but DB not updated" remains; you may accept slight duplicate probability, reconcile, or cap retries appropriately.

Do not claim "sends exactly one email" just because the message broker uses manual ack.

### 16.3. Scenario C: Deducting Inventory

Inventory consumer receives `ReserveStockRequested(reservationId, sku, quantity)`.

At-least-once is appropriate when reservations must not be dropped. Use unique `reservationId` and local transactions so stock is never deducted twice; the invariant `available >= quantity` must be protected under concurrency with atomic conditional updates, locks, or versions.

If stock cannot be reserved, return a business rejection rather than retrying endlessly like an infrastructure failure.

### 16.4. Scenario D: Payments and Ledger

Payment services should receive events/commands reliably, but even more mandatory are **business-operation idempotency**, ledger invariants, auditing, and reconciliation. Choosing at-least-once transport is only part of the solution; the DB and payment gateway must prevent duplicate execution where side effects occur.

### 16.5. Decision Matrix

| Business Case | Message Loss | Duplicate Processing | Preferred Direction |
| --- | --- | --- | --- |
| Telemetry sampling | Acceptable | Can inflate counts if unhandled | Can consider at-most-once |
| Cache invalidation | Acceptable depending on TTL/rebuild | Usually low harm | At-least-once or self-healing mechanisms |
| Notification | Can miss customer contact | Can send duplicate messages | At-least-once + dedup intent + provider policy |
| Inventory reservation | Dangerous | Dangerous | At-least-once + business key + atomic DB |
| Payment authorization | Dangerous | Very dangerous | Durable workflow + idempotency + reconciliation |
| Analytics aggregation | Causes undercounting | Causes double counting | At-least-once + dedup/versioning if accuracy required |

This table is an **analytical guide**, not a substitute for decisions based on SLAs, regulations, retention, replay needs, error costs, and specific protocols.

## 17. Observing and Measuring Delivery Semantics

To verify the system behaves as designed, monitor:

| Metric | Meaning |
| --- | --- |
| `publish_success` / `publish_error` | Rate of broker acceptance vs. producer errors |
| `producer_retry_count` | Resend frequency, signal of network/broker instability |
| `delivery_attempt_count` | Number of delivery attempts to consumers |
| `consumer_processing_success/error` | Processing success vs. failure rates |
| `duplicate_detected_count` | Count of deduplicated messages/business keys; should not always be 0 |
| `consumer_lag` / `oldest_message_age` | Backlog level and risk of breaching SLAs |
| `ack/commit failures` | Uncertainty around consumption progress |
| `DLQ depth` / `oldest_DLQ_age` | Quarantined work still unresolved |
| `retry amplification` | Total attempts / unique business operations |
| `business_invariant_violation` | Incidents where duplicate processing caused business corruption |
| `reconciliation_backlog` | Tasks needing reconciliation for unknown states |

A duplicate event that gets **safely ignored** shows idempotency is working, not necessarily an error that must be forced to zero at all costs. The goal is **zero wrong business effects**, while still spotting incidents driving up redeliveries.

### Correlation and Logging

Messages should carry metadata such as `eventId`, `eventType`, `aggregateId`, `occurredAt`, `correlationId`, `causationId`, `schemaVersion`, and `businessOperationId` where appropriate. Avoid exposing tokens, PII, or payment payloads in logs/metric labels.

Logs should distinguish:

- First delivery, processing committed.
- Duplicate delivery, already processed.
- Transient error, retry scheduled.
- Permanent failure, quarantined/DLQ.
- Unknown external outcome, awaiting reconciliation.

This lets operators distinguish **harmless duplicates**, **failed messages**, and **incomplete business operations**.

## 18. Testing Crash and Redelivery Scenarios

Testing only the happy path is insufficient. Deliberately test non-atomic boundaries.

### 18.1. Essential Scenarios

1. **Crash before persisting data:** message is redelivered under at-least-once and the business operation eventually succeeds.
2. **Crash after DB commit before ack:** message is received again without duplicating reservations/ledger entries.
3. **Two consumers receive the same business operation:** unique constraints and concurrency control preserve invariants.
4. **Producer publish timeout after broker commit:** retry may occur; consumer produces no duplicate effects.
5. **Invalid schema / poison message:** does not enter infinite retry loops; message is quarantined with alert.
6. **Transient DB error:** consumer does not ack as succeeded; retries after recovery.
7. **Gateway returns Unknown:** flow does not blindly create a new attempt; reconciles using the old key.
8. **Out-of-order events:** version/state guards prevent state regression.
9. **Consumer rebalance/restart:** safe handling when partition/queue ownership changes.
10. **DLQ replay:** messages are reprocessed without causing duplicate side effects.

### 18.2. Example Expected Results Table

| Test | Delivery Attempts | Expected Business Effect |
| --- | --- | --- |
| Normal processing | 1 | 1 reservation |
| Crash before commit | May be 2+ | After recovery: 1 reservation |
| Crash after commit, before ack | May be 2+ | Still only 1 reservation |
| Same eventId delivered 5 times | 5 | 1 reservation |
| Two eventIds, same reservationId | 2 | 1 reservation or controlled conflict error |
| Insufficient inventory | 1 or per workflow | 0 reservations; clear business rejection |
| Poison message | Bounded retries | 0 effects; DLQ + alert |
| Payment timeout with unknown outcome | Possible multiple message attempts | No new charge with a new key before reconciliation |

Tests should use production-like technologies for transactions and concurrency, such as real databases via Testcontainers and matching brokers in test environments. Fakes/in-memory stores are helpful for domain rules but cannot fully reproduce locking, broker acks, or network failures.

## 19. A Reliable Consumer Design Process

### Step 1: Define the Business Effect

Write one concrete sentence: "Each `reservationId` creates at most one reservation," "Each `paymentAttemptId` results in at most one actual authorization per provider contract," or "Each notification intent has one processing state per policy."

### Step 2: Choose Message Identity and Business Key

Keep IDs stable across retries. Define tenant/consumer/operation scope. Establish rules if the same key arrives with a different payload.

### Step 3: Define Durability and Retention

How long does the broker retain messages, what are retention/TTL and replication settings, at what level do producers acknowledge, where can replays start, and how long is the recovery window?

### Step 4: Choose Ack/Offset Policy

If at-least-once is required, acknowledge after durable processing; if loss is acceptable and at-most-once is desired, set progress tracking accordingly. For batches/concurrency, clearly define progress and failure boundaries.

### Step 5: Design the Local Transaction

Use unique constraints for business keys, deduplication/inbox for message identity, domain invariants, and atomic transactions. Persist outbound events via outbox when needed.

### Step 6: Handle External Side Effects

Never call an external gateway with a new key when the previous call's outcome is unknown. Use provider idempotency, persist durable states, and implement reconciliation.

### Step 7: Design Retries and DLQ

Classify transient/permanent errors, cap attempts, apply backoff, jitter, retention, replay processes, and alerts. Align with end-to-end workflow deadlines.

### Step 8: Test Crash Points

Stop processes right after DB commit and before ack; simulate producer ack loss, duplicates, rebalances, out-of-order arrivals, DLQ replays, and concurrency.

### Step 9: Measure in Production

Monitor duplicate rates, retries, backlogs, DLQs, reconciliation, and business invariant violations. Ensure recovery runbooks exist.

## 20. Common Anti-Patterns

### 20.1. "At-least-once means the broker never loses messages"

False. Check broker durability, producer acks, retention, policies, DLQs, and recoverability. Redelivery also depends on the message still existing and the consumer eventually succeeding.

### 20.2. "Acking after processing is exactly-once"

False. A crash after DB commit and before ack can still cause redelivery. Without idempotency, the same effect can happen twice.

### 20.3. "Deduplicating by eventId makes every operation safe"

Insufficient. Two different eventIds can represent the same business command, or an external side effect can be in an unknown state. Protect both the business key and side-effect boundaries.

### 20.4. "SELECT to check duplicates is enough"

Wrong under concurrency. Two processes can both SELECT, see no row, and both insert. Unique constraints, transaction isolation, and conflict handling provide real protection.

### 20.5. "Retry as much as possible"

Unbounded retries inflate backlogs, duplicates, broker load, and downstream overload. Use retry budgets, backoff, jitter, and DLQ/reconciliation.

### 20.6. "Every error must be retried"

Malformed schemas or business rejections will not turn into successes after more attempts. Separate permanent errors, business rejections, and transient errors.

### 20.7. "No need to worry about message loss because of event sourcing"

Event sourcing addresses storing domain events in a purpose-built store, yet the producer/broker/consumer pipeline still needs publishing, checkpointing, replay, idempotency, and error handling. It does not automatically protect external side effects.

### 20.8. "Enabling Kafka transactions makes database and email both exactly once"

Kafka transactions do not cover all external systems. Define actual exactly-once boundaries and handle external effects with separate contracts.

### 20.9. "Sending to DLQ means the business operation is finished"

A DLQ merely holds currently unprocessable work. If an invoice was not created or stock was not reserved, the business process remains incomplete unless explicit rejection/cancellation rules apply.

### 20.10. "At-most-once never produces duplicate outcomes"

At-most-once message delivery does not stop a producer from emitting two independent messages, two users submitting the same command, or two competing services creating an effect. Business idempotency may still be necessary.

## 21. Hands-On Exercises

### Exercise 1: Distinguishing Loss and Duplicates

A consumer processes `OrderConfirmed` by inserting an invoice record and then acking the message.

**Scenario A:** consumer acks before `INSERT` invoice, then crashes.

**Scenario B:** consumer `INSERT`s invoice and commits, crashes before ack.

Answer:

1. Which scenario risks losing the invoice? Which risks creating two invoices?
2. If switching to at-least-once, what key is needed to protect invoices?
3. Can `unique(orderId, invoiceType)` or another business key be used? What business conditions are required?
4. Why is writing `processed_messages` in a different transaction from `INSERT` invoice insufficient?

**Hint:** A risks losing processing; B risks redelivery after commit. If the invoice has an appropriate unique business key and both updates/inbox are in the same local transaction, redelivery need not create a second invoice.

### Exercise 2: Producer Timeout

A producer publishes `PaymentRequested` and times out waiting for broker acknowledgment. It does not know whether the broker persisted the message.

Propose:

- How should `eventId` and `paymentAttemptId` be preserved across retries?
- Is an outbox needed, and which transaction writes the outbox?
- Should the consumer deduplicate by `eventId` or `paymentAttemptId`?
- If the gateway returns Unknown, what are the reconciliation steps and idempotency key?

**Hint:** keep the same event identity across retries of the same event; protect `paymentAttemptId` as the business operation and do not change keys when the external outcome is unknown.

### Exercise 3: Consumer with Two Reordered Messages

Billing receives `InvoicePaid(version=8)` before `InvoiceIssued(version=7)`. An older message is redelivered two more times.

Design a state machine/version guard to avoid state regression, while distinguishing stale events, duplicate events, and invalid transitions requiring observation.

### Exercise 4: Selecting Semantics for Three Flows

Given three flows: "CPU telemetry every second," "scarce seat reservation," and "skippable marketing emails." Choose semantics based on loss/duplicate tolerance, specify idempotency keys, and define DLQ/retention policies if applicable. No single answer fits all three because their business values and failure consequences differ.

## 22. Microservices Project Implementation Checklist

- [ ] Documentation clearly specifies **which layer** semantics apply to: producer→broker, broker→consumer, or business effect.
- [ ] Analyzed consequences of both **message loss** and **message duplication**.
- [ ] Broker durability, replication, retention, and producer acknowledgments match SLAs.
- [ ] Messages carry a stable `eventId`; include `businessOperationId` when needed.
- [ ] Producer retries preserve the identity of the same logical event.
- [ ] Outbox exists when DB commits and event publishing must occur together.
- [ ] Consumer acks/commits offsets at the right time for the chosen semantics.
- [ ] At-least-once consumers enforce idempotency with unique keys and appropriate transactions.
- [ ] All business invariants remain protected under concurrent processing and duplicates.
- [ ] Do not confuse `eventId` dedup with business-operation dedup.
- [ ] External side effects have idempotency keys or feasible reconciliation.
- [ ] Bounded retries, backoff, jitter, timeouts/deadlines, and DLQ policies are in place.
- [ ] Do not commit offsets past unfinished records in batch/parallel flows.
- [ ] Version/state guards exist if messages can arrive out of order.
- [ ] Logging/tracing/metrics integrated for duplicates, retries, lag, and DLQ.
- [ ] Tested crashes **after DB commit, before ack** and producer retries.
- [ ] Runbook exists for replaying/recovering messages without duplicating business effects.
- [ ] "Exactly once" claims (if any) state exact scope and conditions, without extrapolating to the entire system.

## 23. Summary

The core difference is:

- **At-most-once:** prioritizes avoiding redelivery; **can lose messages** when processing or acknowledgment fails.
- **At-least-once:** prioritizes redelivery opportunities; **can receive duplicates** if processing finishes but acknowledgment is not recorded.

In microservices, at-least-once is commonly chosen for critical business workflows, but it is only reliable with **idempotent consumers, stable business keys, clear transaction boundaries, proper producers/outbox, controlled retries/DLQs, and reconciliation for external side effects**. At-most-once has a place for data that does not require completeness and where redelivery cost is unwarranted.

**Good design does not start by picking a delivery semantics label. It starts by identifying which business rules would be broken by loss or duplication, then designing transaction boundaries and recovery mechanisms so those rules hold.**
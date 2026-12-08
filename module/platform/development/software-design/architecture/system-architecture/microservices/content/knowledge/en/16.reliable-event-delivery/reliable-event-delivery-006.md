# Message Acknowledgment Timing vs. Commit Timing in Microservices

## 1. The Core Problem: Commit First Then Ack, or Ack First Then Commit?

In a microservices architecture communicating via a message broker, a consumer typically follows these steps:

1. Receive a message from the broker.
2. Validate schema, identity, and business rules.
3. Read or modify data in its own database.
4. Commit the local transaction.
5. Notify the broker that the message has been processed: acknowledgment (ack), or record consumer progress via a committed offset.

**The ordering of steps 4 and 5 determines a crucial class of failures:**

- If **ack precedes commit**, the consumer can crash after acking yet before persisting data. The broker treats the message as handled, so business work can be **lost**.
- If **commit precedes ack**, the consumer can crash after committing yet before the broker records the ack. The broker may redeliver the message; business logic must tolerate **duplicate processing**.

You cannot eliminate both windows simply by moving a line of code. In the standard case, **the broker and business database are two systems with independent states and commits**. Therefore, the common strategy for important business messages is **durable local commit first, ack second, combined with idempotency**.

Practical principle:

> **Never acknowledge a message as successful before the protected business effect has durably committed, or before a sufficiently durable intent has been persisted to continue processing safely. When acking after commit, treat redelivery as normal behavior and design idempotent consumers.**

This lesson sits within **Reliable Event Delivery** in Microservices design. Beyond consumers, we must also examine when producers receive publisher confirms and the order between database commits and event publishing.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **DB commit**, **consumer ack**, **offset commit**, **producer confirm**, and **business completion**.
2. Explain accurately the crash windows before/after commit or acknowledgment.
3. Design **at-least-once + idempotent effect** consumers using unique keys, local transactions, and an inbox.
4. Explain why acking before commit can drop messages and acking after commit can cause duplicates.
5. Implement safe patterns on Kafka or RabbitMQ/AMQP within each system's capabilities.
6. Handle failed transactions, retries, redeliveries, poison messages, DLQs, and unknown outcomes.
7. Use transactional outbox to coordinate business transactions and event-publishing intents.
8. Test crash windows through deliberate fault injection instead of running only the happy path.

## 2. Vocabulary and Guarantee Boundaries

### 2.1. Consumer Acknowledgment

**Consumer acknowledgment** is the signal from a consumer telling the broker a delivery can be considered finished per the active protocol. On some brokers, ack removes the delivery from pending state; on log-based systems like Kafka, consumers typically **commit offsets** to record a consumer group's read progress.

Ack/offset commit **is not** proof the database committed. The broker usually cannot see transactions inside PostgreSQL, MySQL, or an external payment API.

### 2.2. Database Commit

**DB commit** is the moment the storage engine confirms the local transaction completed per configured durability/isolation semantics. One transaction can update multiple tables in the same database/resource, such as writing `Order`, `OrderStatusHistory`, and `Outbox`.

DB commit does not automatically confirm the broker received a message, nor does it mark consumer offsets.

### 2.3. Producer Acknowledgment / Publisher Confirm

In the opposite direction, a producer sends a message to the broker and may await a **publisher confirm** or equivalent send outcome. This signal reflects the broker accepting the message under specific settings.

Producer confirm **does not mean consumers processed the message**, let alone that downstream completed its business transaction.

### 2.4. Business Acknowledgment

Some workflows emit dedicated events like `PaymentAuthorized` or `OrderConfirmed` to indicate **a business outcome occurred**. That is not a broker ack. A delivery-acked message might only mean the consumer persisted a processing request to a local durable queue while the business workflow remains `PENDING`.

Clearly state these boundaries:

| Signal | Who emits it? | What question does it answer? | What does it NOT guarantee alone? |
| --- | --- | --- | --- |
| Publish return/confirm | Broker or producer client | To what level did the broker accept/persist the message? | Consumer processed business logic |
| Consumer ack | Consumer to broker | Can delivery be marked done? | Local DB committed if app acks early |
| Offset commit | Kafka consumer/group | From where will the group resume reading? | Business side effect executed once |
| DB commit | Database | Were local changes committed? | Broker received ack or event |
| Business result event | Business owner | What outcome did the workflow reach? | End-to-end broker exactly-once |
| HTTP 200/202 | Service/application | Was request processed/accepted per contract? | All downstream finished if merely returning Accepted |

A reliable system must document **both message delivery and business consequences**, rather than writing a single line "enable manual ack."

## 3. Standard Consumer Diagram

```mermaid
sequenceDiagram
    participant B as Broker
    participant C as Consumer
    participant DB as Business DB
    B->>C: Deliver M(eventId, operationId)
    C->>C: Validate / deserialize
    C->>DB: BEGIN local transaction
    C->>DB: Dedup + apply invariant + write state
    C->>DB: COMMIT
    DB-->>C: Commit success
    C-->>B: ACK / commit offset
    Note over C,B: Ack failure may cause redelivery
```

**Why commit before ack?** If the consumer dies before committing, the message remains unacked so the broker can redeliver it; no business effect occurred and the next attempt can proceed.

**Why is deduplication still required?** If the consumer dies or loses network after committing yet before the broker records the ack, the message can return even though the business change was already persisted.

This is the classic problem of two systems sharing no transaction: the consumer **cannot be certain** the broker received the ack, while the broker **cannot be certain** the consumer committed the DB.

## 4. Scenario A: Ack Before Commit Causes Lost Work

Suppose a `StockReserveRequested` message requests reserving two items for order `O-123`.

```mermaid
sequenceDiagram
    participant B as Broker
    participant C as Inventory Consumer
    participant DB as Inventory DB
    B->>C: Deliver M
    C-->>B: ACK M
    Note over C: Process crash
    Note over B: Broker believes M completed
    Note over DB: No reservation committed
```

The message is considered consumed. The consumer died before persisting the reservation. Unless the broker redelivers or another recovery mechanism exists, the reservation request **is dropped**.

In Kafka, committing an offset covering a record before durable processing can cause the group to resume past that record after a crash. In AMQP with auto-ack or premature manual ack, delivery can also be marked finished before the database changes.

### 4.1. When Is Early Ack Intentionally Acceptable?

Only when the product tolerates dropping some messages, such as:

- High-frequency telemetry/metric points where missing samples do not corrupt critical business meaning.
- Transient display updates refreshable from an authoritative source.
- Non-mandatory logs outside audit/compliance scope, under explicit sampling policies.

For `OrderPlaced`, `PaymentRequested`, `StockReserveRequested`, `CreditChanged`, or commands with financial impact, **early ack is usually inappropriate**.

### 4.2. "Executed Before" Does Not Mean Committed

A very common bug:

```java
@Transactional
public void onMessage(Event event, Acknowledgment ack) {
    repository.save(toEntity(event));
    ack.acknowledge(); // RISK: method has not returned; transaction may not have committed.
}
```

In many proxy-based transaction models, the local transaction commits **after the transaction-wrapped method returns successfully**, not immediately when `repository.save()` runs. Acking inside this method can precede the actual commit.

**Place ack outside the transactional method, after the method call finishes cleanly**, or use a framework mechanism verified to fire post-commit before recording message progress. Distinguish DB transactions from broker transactions.

## 5. Scenario B: Commit Before Ack Causes Duplicates

Suppose the consumer records a reservation, commits, and crashes before sending ack.

```mermaid
sequenceDiagram
    participant B as Broker
    participant C as Inventory Consumer
    participant DB as Inventory DB
    B->>C: Deliver M
    C->>DB: BEGIN
    C->>DB: Reserve stock + insert reservation
    C->>DB: COMMIT
    DB-->>C: Success
    Note over C: Crash before ACK
    B->>C: Redeliver same M
    C->>DB: Check idempotency key
    DB-->>C: Already applied
    C-->>B: ACK after safe no-op
```

If the consumer re-runs `available = available - 2` without idempotency, inventory drops twice. If it initiates a new payment attempt, the user can be double-charged.

**At-least-once delivery treats redelivery as part of the contract**, not a rare bug that "should never happen." Retries/rebalances, dropped connections, and consumer shutdowns can all re-queue messages not yet confirmed complete at the broker.

### 5.1. So Is Ack After Commit Exactly-Once?

No. Ack after commit **reduces the risk of lost processing** when the broker retains messages and retries, yet does not eliminate duplicates. To achieve an **effectively-once business effect** for an operation, consumers need idempotency and transactions where side effects occur.

A system may receive a message three times yet create **exactly one reservation**. Verify the **number of business effects**, not that broker delivery count equals one.

## 6. Crash Window Matrix

| Failure timing | Consumer acks before DB commit | Consumer commits DB before ack |
| --- | --- | --- |
| Before broker delivers M | Depends on broker/storage retaining M | Depends on broker/storage retaining M |
| Delivered M, not yet processed | If already acked: risk of loss | Unacked: eligible for redelivery |
| Mid-DB transaction | If already acked: rollback can drop work | DB rollback: redeliver and retry |
| DB commit succeeded | May avoid redelivery duplicates, yet early ack is dangerous in prior windows | Unacked: eligible for redelivery |
| Sending ack, network drops | Broker may or may not have recorded ack | Broker may or may not have recorded ack; idempotency needed |
| Ack recorded by broker | No redelivery under normal policy | No redelivery under normal policy |
| Consumer restart/rebalance | Whether record is re-read depends on committed progress | Records without ack/committed offset can repeat |

**Explicitly state limits:** brokers do not necessarily retain messages indefinitely. TTL, retention, queue policies, persistence/replication, operator actions, and unrecoverable failures all affect redelivery. Never advertise at-least-once as an absolute promise when those conditions are unverified.

## 7. Where Does the Commit Point Sit in Java/Spring Boot?

### 7.1. Service Method Containing the Local Transaction

Example:

```java
@Service
public class ReserveStockHandler {
    private final StockRepository stockRepository;
    private final ReservationRepository reservationRepository;
    private final ProcessedMessageRepository processedMessages;
    private final OutboxRepository outbox;

    public ReserveStockHandler(
            StockRepository stockRepository,
            ReservationRepository reservationRepository,
            ProcessedMessageRepository processedMessages,
            OutboxRepository outbox) {
        this.stockRepository = stockRepository;
        this.reservationRepository = reservationRepository;
        this.processedMessages = processedMessages;
        this.outbox = outbox;
    }

    @Transactional
    public void handle(ReserveStockRequested event) {
        if (!processedMessages.insertIfAbsent(
                "inventory-reserver", event.eventId())) {
            return; // Already processed successfully in an earlier transaction.
        }

        // Real concurrency guard must be enforced at the DB.
        boolean reserved = stockRepository.reserveAtomically(
            event.sku(), event.quantity());

        if (!reserved) {
            outbox.insert(StockReservationRejected.from(event));
            return;
        }

        reservationRepository.insertUnique(
            event.reservationId(), event.orderId(),
            event.sku(), event.quantity());

        outbox.insert(StockReserved.from(event));
    }
}
```

In this example, when the method **completes cleanly through the Spring transaction proxy**, the transaction manager commits per configuration. If commit fails, the caller receives an exception and **must not ack as successful**.

Implementation notes for real systems:

- Unique `reservationId`, `eventId`, and payload mismatch checks under the same business operation key.
- If inserting the reservation hits a unique violation, roll back the whole transaction (including stock deduction), and optionally read the previously committed result in a separate transaction.
- Business failures such as `OUT_OF_STOCK` are valid terminal semantics; persist the rejection + outbox if downstream needs the outcome.
- Domain state and outbox must share the **same transactional database resource**.
- Validation logic must not mutate data before evaluating error branches.
- An atomic `UPDATE` preventing overselling, such as `WHERE available >= quantity`, is usually safer than an unlocked read-then-write.

### 7.2. Message Adapter Decides When to Ack

Illustrative listener/adapter:

```java
public void onBrokerDelivery(
        ReserveStockRequested event,
        DeliveryAck ack) {
    try {
        handler.handle(event);
        // handle() returned after proxy transaction commit.
        ack.ack();
    } catch (TransientPersistenceException ex) {
        ack.retryLater(ex);
    } catch (InvalidEventException ex) {
        ack.quarantine(ex);
    }
}
```

This is pseudocode illustrating ordering. `DeliveryAck`, exceptions, and retry/quarantine mechanisms require concrete adapters. Do not invent fake ack APIs assuming a broker supports them.

**Important:** `handler.handle` must be invoked through a genuinely `@Transactional`-proxied bean. Self-invocation inside the same object or misconfigured transaction managers breaks the assumption that "return = commit."

### 7.3. Do Not Ack in a Callback Reporting Only `repository.save` Success

With ORM/JPA, `save` may merely add an entity to the persistence context; SQL flushes later and constraint violations can surface only at flush/commit. Ack only after the service transaction completely succeeds.

Test constraint failures occurring **at commit time**. A service can finish its method body and still roll back, so a `try/catch` inside the transaction cannot observe commit failures at the right point.

## 8. Inbox and Business Idempotency

### 8.1. Inbox / `processed_messages`

In the Inventory database:

```sql
CREATE TABLE processed_message (
    consumer_name VARCHAR(100) NOT NULL,
    message_id VARCHAR(160) NOT NULL,
    processed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, message_id)
);
```

The consumer writes the processed `messageId` **in the same transaction** as business changes. When the message is redelivered, the unique constraint reveals the earlier execution committed.

This is not an arbitrary log: a "processed" record must mean **the business effect committed** or "the business outcome was durably persisted" per contract. Never mark processed first and apply side effects in another transaction without a recovery plan.

### 8.2. Avoid Unlocked `SELECT`-then-`INSERT`

Two consumers processing the same message concurrently:

1. Consumer A `SELECT`s, does not see `messageId`.
2. Consumer B `SELECT`s, also sees nothing.
3. Both A and B execute the business effect.
4. Both then `INSERT` the "processed" marker.

Without a unique key and proper transactions, duplicates still occur. Rely on **database-enforced uniqueness**, locks/conditional updates, and conflict handling after rollback.

### 8.3. PostgreSQL `INSERT ... ON CONFLICT DO NOTHING`

Adapter example:

```sql
INSERT INTO processed_message(
    consumer_name, message_id
)
VALUES (:consumerName, :messageId)
ON CONFLICT (consumer_name, message_id)
DO NOTHING;
```

The adapter inspects affected rows to tell a fresh insert from an existing record. This prevents unique-violation errors from aborting the transaction when safely handling duplicates.

Ensure that if `messageId` exists, it represents a **committed result**, not a `PENDING` intent still needing execution. In designs where inbox records carry `PENDING`/`COMPLETED` states and leases for long work, check claim/visibility explicitly instead of assuming "row exists = done."

### 8.4. Business Operation ID Differs from Event ID

If a producer emits two messages with different `eventId`s that both mean `ReserveStock(reservationId=R-123)`, an `eventId`-only inbox lets both pass. Inventory still needs unique `reservationId` so **the same reservation executes only once**.

Three kinds of identity:

| Identity | Guards against | Example |
| --- | --- | --- |
| Message/event ID | Redelivery of the same logical event | `evt-9a1` |
| Business operation ID | Two distinct messages for the same command | reservation `R-123` |
| Delivery attempt | Tracking individual broker deliveries | attempt 1, 2, 3 |

Never mechanically use delivery tags or offsets as business idempotency keys. Offsets are scoped to partitions, delivery tags to channels; neither equals a reservation or payment attempt.

### 8.5. How Long to Keep Idempotency Markers

Purging `processed_messages` too early can let an old message replayed days later cause duplicate effects. Retention should consider:

- How long the broker can redeliver.
- Operational replay/backfill horizons.
- Maximum lifetime of business commands.
- Criticality of side effects.
- Storage/audit/privacy policies.

For financial domains, business-operation uniqueness may need to outlast message TTLs; never rely solely on a short-TTL inbox table.

## 9. Acknowledgment Mechanisms in Kafka

Kafka is a topic-partitioned log. Consumer groups use **committed offsets** to track where to resume reading. Offset commits do not have to occur the moment the application receives a record.

### 9.1. At-Most-Once with Early Offset Commit

```text
records = consumer.poll()
commit offsets covering records
process records and update business DB
```

If the consumer crashes after committing offsets and before committing DB, the group will not automatically re-read the already-marked record. Business processing can be lost.

### 9.2. At-Least-Once with Offset Commit After DB Commit

```text
records = consumer.poll()
for each record in partition order:
    begin DB transaction
    perform durable idempotent business processing
    commit DB transaction
commit only offsets for fully processed records
```

If the consumer crashes after DB commit yet before offset commit, the record can be re-polled after restart/rebalance. The consumer must recognize duplicates.

### 9.3. Offsets Mark the Next Position

After processing offset 17 successfully, the committed offset is typically **18** (the next position to read), not 17. For a batch containing offsets 10, 11, 12, if 12 fails, never commit progress past 12 as if all succeeded.

Watch out for:

- Committing the end of a batch when **one record in the batch failed**, skipping unfinished records.
- Under parallel processing, offset 20 finishing does not mean offset 19 finished; never commit past unprocessed "holes."
- During rebalances, a consumer can lose partition ownership before committing; committed DB changes for earlier records still need idempotency.
- Periodic auto-commit can drift progress away from durable business processing if misconfigured.
- Retention can purge old records before offsets commit, so account for retention and backlog SLOs.

### 9.4. Kafka Transactions Have a Specific Scope

Kafka provides transaction/idempotent producer features yielding strong guarantees for certain **Kafka topic -> processing -> Kafka topic** pipelines when offsets and writes join a Kafka transaction and downstream reads with matching isolation.

However:

- Kafka transactions **do not automatically cover** an independent PostgreSQL DB.
- Kafka transactions **do not roll back** sent emails, HTTP calls, or payment gateways.
- With external DB side effects, local transactions + idempotency + safe offset commits remain necessary.
- To avoid lost outbox publishes, connect local DB commits to publish intents.

Never make sweeping claims like "enabling Kafka exactly-once makes duplicate messages impossible" without stating exact Kafka topic/state-store, DB, and business-effect boundaries.

### 9.5. Spring Kafka: Things to Verify in Your Project

Depending on the Spring Kafka version, listener containers offer multiple ack modes (`record`, `batch`, `manual`, `transactional`). Implementers must verify:

- Is Kafka consumer auto-commit disabled or active?
- When does the container commit offsets relative to listener return and DB commit?
- Are Kafka transactions used, or only DB transactions?
- Does the error handler seek/retry, recover, or DLT unprocessed records?
- Can batch listeners commit offsets past failed records?
- How is partition reassignment handled during rebalances?
- Do transaction/ack callbacks run on the proper lifecycle and thread?

Never copy `MANUAL ack` annotations or settings from an example without testing **crash after DB commit, before offset commit** and **DB commit failure** in your actual framework version.

## 10. Acknowledgment Mechanisms in RabbitMQ/AMQP

In RabbitMQ's queue model, consumers can use **automatic acknowledgment** or **manual acknowledgment**.

### 10.1. Auto Ack

With auto-ack, the broker considers delivery confirmed upon dispatch or without waiting for business effects to complete. If the consumer dies mid-processing, the message can be lost from a business standpoint.

Suitable for workloads tolerating loss, yet inappropriate by default for order creation, stock reservation, or ledger entries.

### 10.2. Manual Ack

The consumer receives a delivery, processes it, and sends `basicAck` only after the local DB transaction commits.

```text
receive delivery M (manual ack)
parse/validate
begin DB transaction
dedup + update domain + outbox
commit DB
basicAck(deliveryTag)
```

If the channel/connection closes while a message remains unacked, RabbitMQ normally requeues the delivery for redelivery per queue semantics and config. The redelivered copy may carry a **different delivery tag**. Use `eventId`/business keys for deduplication, never `deliveryTag`.

### 10.3. Ack, Nack, Reject, and Requeue

- **`basicAck`:** confirms delivery processing succeeded.
- **`basicNack`/`basicReject`:** reports processing failed, optionally requeuing or not per policy.
- **Dead-letter routing:** routes failing messages to quarantine when configured.
- **Prefetch:** caps unacked deliveries; shapes backpressure, fairness, and memory.

Calling `nack(requeue=true)` repeatedly on a permanent schema error creates a **hot retry loop**. Classify errors and add delayed/bounded retries or DLQs.

### 10.4. Publisher Confirms Are Completely Different from Consumer Ack

RabbitMQ offers **publisher confirms** telling producers the broker received/accepted a publish per durability settings. Consumer `basicAck` confirms delivery processing on the consumer side.

These two signals do not substitute for one another:

```mermaid
sequenceDiagram
    participant P as Producer
    participant B as RabbitMQ
    participant C as Consumer
    participant DB as Consumer DB
    P->>B: basic.publish(Event)
    B-->>P: Publisher confirm
    Note over P: Producer can regard publish confirmed
    B->>C: Deliver Event
    C->>DB: Commit business effect
    C-->>B: basicAck delivery
```

Even after a producer receives a publisher confirm, consumers might not have read the message yet. Even after a consumer processes and `basicAck`s, the producer does not automatically know the business outcome without a result event contract.

### 10.5. Queue Durability, Persistence, and Quorum

Manual ack only tells the broker whether a delivery was processed. Durability across broker crashes also depends on queue type, durability/persistence, replication, confirms, and actual configuration.

Never deduce "manual ack = messages can never be lost." Critical commands require designing both **producer-to-broker durability** and **consumer processing**.

## 11. Producer: Commit Database First or Publish First?

For Order Service:

1. Save a new Order.
2. Emit `OrderPlaced` so Inventory and Notification proceed.

Using two independent operations leaves failure windows in both orderings:

### 11.1. DB Commit First, Publish After

```mermaid
sequenceDiagram
    participant O as Order Service
    participant DB as Order DB
    participant B as Broker
    O->>DB: Commit Order
    DB-->>O: Success
    Note over O: Crash
    Note over B: No OrderPlaced event
```

The Order exists, yet downstream may never know. If the event is required for workflow progression, this is a **lost event** after DB commit.

### 11.2. Publish First, DB Commit After

```mermaid
sequenceDiagram
    participant O as Order Service
    participant B as Broker
    participant DB as Order DB
    O->>B: Publish OrderPlaced
    B-->>O: Publisher confirm
    Note over O: DB transaction fails/rolls back
    Note over B: Event exists for missing Order
```

Consumers can process an uncommitted or non-existent order. Even if publishing waits until right before commit, a race always exists when broker and DB lack a shared atomic transaction.

### 11.3. Transactional Outbox

The common solution saves **state and outbox event intent** in the same local DB transaction:

```mermaid
sequenceDiagram
    participant O as Order Service
    participant DB as Order DB
    participant Relay as Outbox Relay
    participant B as Broker
    O->>DB: BEGIN
    O->>DB: INSERT Order
    O->>DB: INSERT Outbox(OrderPlaced, eventId)
    O->>DB: COMMIT
    DB-->>O: Success
    Relay->>DB: Read unsent outbox
    Relay->>B: Publish same eventId
    B-->>Relay: Publisher confirm
    Relay->>DB: Mark delivery progress
```

**Pros:** if Order commits, the outbox intent exists; the relay can resume publishing after crashes. If the transaction rolls back, neither Order nor outbox exists.

**New gap:** the broker can accept the publish and the relay crashes before marking sent. On restart, the relay republishes the same `eventId`. Thus outbox provides **at-least-once publishing**; consumers must be idempotent.

### 11.4. Do Not Rely Solely on "Publish After Transaction Callback"

A post-commit callback publishing directly avoids emitting events for rolled-back DB transactions, yet **does not guarantee delivery**: the process can still crash between commit and callback/publish. When lost events are unacceptable, durable intent like an outbox or an equivalent transactionally integrated mechanism is needed.

## 12. Summary Table of Producer and Consumer Ordering

| Path | Order | Failure window | Required mechanism |
| --- | --- | --- | --- |
| Wrong consumer for critical data | ACK -> DB COMMIT | Crash after ack -> lost processing | Switch to commit before ack |
| At-least-once consumer | DB COMMIT -> ACK | Crash after commit -> duplicate | Inbox + business idempotency |
| Producer risking lost events | DB COMMIT -> publish | Crash after DB commit -> unpublished | Transactional outbox |
| Producer risking phantom events | Publish -> DB COMMIT | DB rollback after publish | Transactional outbox |
| Outbox relay | Publish -> confirm -> mark sent | Crash before mark sent -> duplicate publish | Stable `eventId` + idempotent consumer |
| Consumer calling external API | Call provider -> DB COMMIT -> ACK | Provider succeeds, DB rolls back | Provider idempotency + reconciliation |

"Right order" does not mean all systems commit as a single transaction. It clarifies **priority: avoid dropping work, tolerate controlled retries**, while adding idempotency to preserve correct business outcomes.

## 13. For External Side Effects: DB Commit Is Not Enough

Suppose Payment Consumer receives `PaymentRequested`, calls a gateway to authorize, then writes DB and acks.

1. Gateway executes authorization successfully.
2. Connection times out.
3. Consumer does not know the gateway succeeded.
4. DB has no result yet.
5. Broker redelivers `PaymentRequested`.
6. Consumer calls the gateway again with a new key.

This can create two authorizations even though the consumer follows "DB commit then ack" in normal cases. The reason is that **the external gateway sits outside the local DB transaction**.

### 13.1. Save Intent Before Calling External Systems

A safer model:

- Receive `PaymentRequested` with a stable `paymentAttemptId`.
- In a DB transaction, create or find the payment attempt in `PENDING` state, persisting the idempotency key.
- Commit the processing intent.
- Call the gateway with the **same idempotency key** across retries, if supported by the gateway contract.
- If clearly succeeded or declined, record outcome in a separate transaction plus outbox event.
- If outcome is Unknown, query/reconcile under the same attempt; never issue a fresh request unconditionally.
- Only ack the inbound message after **durably persisting sufficient state to recover and continue**, per workflow policy—not necessarily waiting until every external step finishes.

This distinguishes **acking "safely ingested"** from **acking "entire business process finished."** Acking once work is durable and another worker guarantees continuation is valid, provided that milestone is clearly documented.

### 13.2. Do Not Ack Merely Because an External API Call Succeeded

An HTTP 200 from a provider does not carry the same meaning as a business state recorded/reconciled in the database. If the consumer acks and crashes before persisting the provider reference, the system may not know how to proceed or compensate.

Persist key identifiers and states—or durable intents—before treating the consumer's responsibility as safely handed off.

## 14. Business Failure States Differ from Message Processing Errors

For instance, Inventory receives `ReserveStock` yet stock is exhausted.

**Out-of-stock is a valid business outcome**, not a transient failure for the broker to redeliver hundreds of times.

A sensible flow:

1. Transaction records `REJECTED` or a `StockReservationRejected` event if needed.
2. Commit durable state/intent.
3. Ack the message.
4. Order owner receives the rejection and handles the workflow.

Conversely, if the database connection resets and the transaction fails to commit, do not ack as successful; retry once infrastructure recovers.

### 14.1. Error Matrix

| Error type | Example | Recommended handling |
| --- | --- | --- |
| Business success | Reservation committed | Ack after commit |
| Valid business rejection | `OUT_OF_STOCK`, credit limit exceeded | Persist outcome, ack; emit result event if needed |
| Transient infrastructure | DB timeout, broker disconnect | Do not confirm completion; retry with backoff |
| Invalid payload / unknown schema | Missing required field, deserialization error | Quarantine/DLQ with evidence; avoid tight retry loops |
| Duplicate message | Event ID already committed | Safe no-op or return prior result, then ack |
| Same business key, different payload | Repeated `reservationId` with different quantity | Conflict/alert; never silently apply new command |
| Unknown provider outcome | Gateway timeout after request | Reconcile with stable key before retrying effect |
| Programming bug | Null pointer on valid event | Isolate/alert, fix code, replay safely |
| Commit failure | Unique violation, deadlock, serialization abort | Transaction rolls back; classify/retry within budget |

DLQ only records messages unprocessable per policy; **it does not mean the business process completed**. Maintain replay runbooks and handling for missing outcomes.

## 15. Poison Messages and DLQs: When to Ack?

A permanently broken message cannot be redelivered endlessly on the hot queue. Route it to dead-letter storage and treat the original delivery as handled per policy.

However, if a consumer manually **publishes to a DLQ and then acks the original delivery**, another two-step window opens:

- Ack original before DLQ write is durable -> message lost from both places.
- DLQ publish succeeds before original ack -> crash makes message reappear and can create two DLQ copies.

One solution is using **broker-native dead-lettering** configured with well-understood semantics, or saving durable quarantine intents while tolerating controlled duplicates. Never claim manual publish-to-DLQ + ack is an atomic transaction unless the technology explicitly guarantees it.

### 15.1. What Does a DLQ Need?

- Original event ID and business operation ID.
- Error class and attempt count.
- First-seen and last-failure timestamps.
- Correlation/causation IDs.
- Safe payload metadata without accidentally logging secrets or PII.
- Recovery, replay, time-limit, and owner procedures.
- Consumer idempotency upon re-driving messages.

On replay, preserve **the original business identity**. Changing to a new business ID to "bypass deduplication" can cause harmful duplicate effects.

## 16. Batch Processing and Acknowledgment: Never Skip Failed Records

With batch processing, a consumer may poll 100 records, process 99 cleanly, and fail on record 70. Committing offsets past record 100 can skip earlier unfinished records.

### 16.1. Contiguous Progress Rule

For a Kafka topic-partition, advance committed progress only past a **contiguous range of records** processed successfully per policy. If records 10–14 succeeded, 15 is unfinished, and 16–20 finished in parallel, never commit offset 21 if doing so skips 15.

### 16.2. Parallel Workers

If a listener hands records to a thread pool and returns immediately, the framework may assume the callback finished while workers are still running. Define a clear strategy:

- Ack only once `CompletableFuture`/workers finish and effects commit.
- Never call ack APIs from threads disallowed by the framework/protocol.
- Track in-flight jobs during consumer rebalances/shutdowns.
- Maintain order and never commit past "holes" in a partition.
- Use bounded concurrency/backpressure to avoid polling too many messages.

When a consumer loses partition ownership on rebalance, it may have committed the DB without committing offsets. The next consumer still needs idempotency.

### 16.3. RabbitMQ Multiple Ack

In AMQP, some APIs permit acking multiple deliveries up to a delivery tag. **Do not use multiple ack** if any prior delivery has not finished processing; doing so confirms incomplete deliveries.

Understand channel-scoped delivery tags and channel-close lifecycles. Invoke ack only in ways guaranteed by the framework/protocol not to swallow unfinished work.

## 17. Retry Storms When Acking After Commit

Acking after commit protects against lost work, yet if a permanent error stops the consumer from ever committing, constant redelivery can trigger:

- Requeue hot loops and high CPU.
- A permanently stalled Kafka partition.
- Unbounded queue growth.
- Elevated DB load from repeated transactions.
- Bypassed DLQs due to infinite retries.
- Downstream saturation.

Establish policies:

1. Transient vs. permanent errors.
2. Backoff + jitter, attempt/time limits.
3. Timeouts/deadlines and retry budgets.
4. DLQ/quarantine when unprocessable.
5. Alerts on age/lag rather than error counts alone.
6. Replay/reconciliation once root cause is fixed.

**Never ack before transaction commit as a "trick to cut retries"** if the business effect must be executed.

## 18. Idempotency and Concurrency: Redelivery Across Two Consumers

An advanced scenario: when queue/partition ownership shifts, or independent messages carry the same business key, two consumers can execute concurrently.

If both run `SELECT` seeing "reservation R-123 does not exist" and deduct stock, the business effect still duplicates despite application checks.

### 18.1. Enforce Unique Business Keys in the DB

```sql
CREATE TABLE stock_reservation (
    reservation_id VARCHAR(100) PRIMARY KEY,
    order_id VARCHAR(100) NOT NULL,
    sku VARCHAR(100) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    status VARCHAR(30) NOT NULL
);
```

If a duplicate request with the same `reservationId` arrives, the unique constraint blocks a second reservation record. **All stock changes must share that transaction** so an insert conflict rolls back the stock deduction.

### 18.2. Atomic Stock Update

```sql
UPDATE stock
SET available = available - :quantity
WHERE sku = :sku
  AND available >= :quantity
RETURNING available;
```

If 0 rows update, either the SKU does not exist or stock is insufficient; business code distinguishes per contract. This query prevents overselling in simple models when run inside proper transactions and uniqueness locks.

A Java `if` after `SELECT` fails when concurrent requests both see `stock=5`. Enforce invariants in the authoritative store.

### 18.3. Transaction Isolation

`READ COMMITTED`, `REPEATABLE READ`, and `SERIALIZABLE` vary across DBs. Higher isolation levels can abort transactions on serialization conflicts; applications should retry **the entire transaction** when allowed.

Never rely on a generic isolation level to skip unique constraints and business identity. Specific safeguards must match protected invariants.

## 19. Practice with Spring Boot and RabbitMQ

The example below illustrates **separating a non-transactional listener from a transactional service**, so ack executes only after the service call returns/commits.

```java
@Component
public class ReservationRabbitListener {
    private final ReserveStockHandler handler;

    public ReservationRabbitListener(ReserveStockHandler handler) {
        this.handler = handler;
    }

    @RabbitListener(queues = "stock.reserve")
    public void receive(
        ReserveStockRequested event,
        Channel channel,
        @Header(AmqpHeaders.DELIVERY_TAG) long tag
    ) throws IOException {
        try {
            handler.handle(event);  // @Transactional DB committed upon return.
            channel.basicAck(tag, false);
        } catch (TransientDataAccessException ex) {
            // Real policy should backoff/delay; immediate requeue can hot loop.
            channel.basicNack(tag, false, true);
        } catch (InvalidEventException ex) {
            // Only suitable if DLX/quarantine is configured and monitored.
            channel.basicReject(tag, false);
        }
    }
}
```

**Mandatory conditions for this example:**

- The listener container must be configured for **manual acknowledgment**, not AUTO/auto-ack under other semantics.
- Import Channel, header, and exception types matching your project version.
- Framework containers have their own error handlers, retries, and transaction policies; do not mix manual exception handling with container recovery in ways causing double-acks.
- Test behavior on channel closure, ack failure, and redelivery.
- `handler.handle` must share one local DB transaction for state/inbox/outbox.
- Do not call `basicNack(requeue=true)` continuously for poison messages.
- If using declarative container/AMQP transactions, inspect exact commit timing per resource rather than assuming this sample covers everything.

**This example is a responsibility diagram**, not production config to paste verbatim across all Spring AMQP versions.

## 20. Practice with Spring Kafka: Separating DB Transactions and Offsets

Illustrative listener structure:

```java
@Component
public class OrderEventKafkaListener {
    private final ApplyOrderEventService service;

    public OrderEventKafkaListener(ApplyOrderEventService service) {
        this.service = service;
    }

    @KafkaListener(topics = "orders.events", groupId = "billing")
    public void onEvent(OrderEvent event, Acknowledgment ack) {
        service.applyInLocalTransaction(event);
        // After service returns/commits successfully.
        ack.acknowledge();
    }
}
```

### 20.1. What Must Be Configured/Verified

- Listener container uses proper **manual acknowledgment** and supplies the `Acknowledgment` parameter.
- When the framework converts acknowledgment into an offset commit depends on ack mode; it may not commit in the same stack frame.
- If the service throws an exception / fails commit, the listener does not ack.
- Error handler/seek/retry and DLT policies do not wrongly mark records complete.
- Verify consumer auto-commit is off and cannot accidentally run prior to DB commit.
- If processing batches, manage offsets per record/partition.
- Across rebalances, in-flight tasks, and commit failures, idempotency keeps business effects accurate.

Some modes let the framework manage offsets after listener completion without calling manual ack. The key is **proving progress records only after durable processing**, not forcing every project onto a single annotation or API.

## 21. Reordering Commits Between DB and Broker

Someone may propose: "use a broker transaction and a DB transaction, committing both inside one method."

Depending on the framework, two local transactions can be ordered sequentially; yet without true distributed atomic commit, windows persist:

- DB commits, broker transaction commit fails.
- Broker commits, DB commit fails.
- Coordinator/process crashes between the two commits.

**Placing two `@Transactional` annotations next to each other does not turn two resources into a distributed ACID transaction.**

### 21.1. When 2PC/XA?

Two-phase commit provides atomic commits across resources and drivers genuinely supporting the protocol, at the cost of coordinators, locks, recovery complexity, and availability. Many brokers, external APIs, or cloud services lack suitable end-to-end XA contracts.

For independent microservices, outbox/inbox and idempotent workflows are usually more practical. If adopting distributed transactions, document participating resources, recovery semantics, and failure modes instead of treating it as a default feature.

### 21.2. Do Not Misuse the Term "Exactly Once"

A phrase like "Kafka exactly once" must be scoped explicitly:

- Records in output Kafka topics?
- Kafka Streams state store?
- Consumer local DB?
- Email delivery result?
- Payment captured at an external provider?
- Final saga outcome?

Claim guarantees only for scopes backed by technical/test evidence. External side effects still need business idempotency and reconciliation per provider contracts.

## 22. Unknown States and Ack Decisions

In distributed systems, "request timed out" does not prove "downstream never processed." For example:

1. Inventory A receives `ReserveStock`.
2. Transaction commits cleanly.
3. Response to caller drops.
4. Caller retries via Inventory B.
5. B reads the same database as A.

With a stable `reservationId` and unique key, B returns `ALREADY_RESERVED` or the prior outcome. Generating a fresh `reservationId` would reserve additional stock.

This shows ack boundaries must bind to **business operation identity**, not individual delivery attempts.

### 22.1. Acking Upon Ingestion into a Durable Work Queue?

Valid when a consumer acts as an "ingestion adapter": it receives a message, writes a **durable intent** into a local DB/queue alongside deduplication, and then acks the broker. Another worker processes it later.

However, the system must ensure:

- Work records survive crashes.
- A worker/reconciler reliably reads unfinished items within SLA.
- Downstream steps remain idempotent.
- Visibility timeouts/leases or state machines prevent stuck work.
- Dead-letter/manual handling exists for uncompletable tasks.
- Pending age and recovery capability are monitored.

If written only to an in-memory queue before acking, process crashes lose work. **Durable acceptance differs from business completion**; contracts must state this clearly.

## 23. Practical Risks of Reporting "Success" Too Early

Distinguish:

- Broker ack: consumer need not receive that delivery again under normal policy.
- HTTP 202 Accepted: server accepted the request for asynchronous processing per contract.
- HTTP 200 OK: operation returns its current result per contract.
- Domain event `BusinessCompleted`: the domain owner recorded completion of the business step.

If a Checkout API returns "Order Confirmed" when it merely enqueued `PaymentRequested`, users get misled. Proper designs return `Pending` and expose status queries or result events.

This distinction also applies to **outboxes**: Order can commit `PENDING` and an outbox event before Payment runs authorization; never treat writing the outbox as proof Payment succeeded.

## 24. Metrics and Observability for Ack/Commit

Reliable event delivery systems need dedicated tracking:

| Metric | Meaning |
| --- | --- |
| `consumer_processing_success/error` | Messages processed successfully/failed |
| `local_db_commit_success/failure` | Transaction commits/rollbacks |
| `consumer_ack_success/failure` | Broker progress issues |
| `offset_commit_lag` | Processed records whose group progress is uncommitted |
| `redelivery_count` | Deliveries sent again |
| `duplicate_detected_count` | Idempotency blocking repeated side effects |
| `retry_attempts_per_operation` | Retry amplification |
| `oldest_unacked_age` | Longest-unacknowledged message |
| `consumer_lag` | Unprocessed Kafka/queue data |
| `outbox_oldest_age` | Unpublished event intents |
| `publisher_confirm_error` | Producer/relay unsure broker persisted |
| `DLQ_depth/oldest_age` | Unhandled failed messages |
| `reconciliation_pending_age` | Business effects with unclear outcomes |
| `business_invariant_violation` | High-priority real errors |

Do not try to force `duplicate_detected_count` to 0 by disabling redelivery. **Safely detected and skipped duplicates prove defenses are working.**

### 24.1. Traces and Correlation

Message metadata can include:

- `eventId`, `eventType`, `schemaVersion`.
- `businessOperationId`, `aggregateId`, `aggregateVersion`.
- `correlationId`, `causationId`.
- `occurredAt`/`publishedAt`/`processedAt`.
- Consumer name, retry attempt, and outcome.

Logs should distinguish:

- `FIRST_PROCESSING_COMMITTED`.
- `DUPLICATE_ALREADY_COMMITTED`.
- `TRANSIENT_ERROR_RETRY_SCHEDULED`.
- `REJECTED_BUSINESS_OUTCOME`.
- `QUARANTINED_INVALID_EVENT`.
- `UNKNOWN_EXTERNAL_OUTCOME`.
- `ACK_FAILED_AFTER_COMMIT`.

Never log raw credit card numbers, access tokens, or unnecessary PII in payloads/metric labels. Traces can carry minimized business identifiers without storing entire messages.

## 25. Failure-Window Testing Plan

Happy-path "receive -> save -> ack" proves little safety. Stop processes at every boundary:

### 25.1. Test 1 — Crash Before DB Commit

- Consumer receives message.
- Begins DB transaction, has not committed yet.
- Force-kill process or induce rollback.
- Restart consumer.
- **Expected:** broker can redeliver (per policy, retention, config); next attempt commits effect once.

### 25.2. Test 2 — Crash After DB Commit, Before Ack

- Consumer receives message.
- Commits stock/reservation/inbox cleanly.
- Kill process before acknowledgment.
- Let message redeliver.
- **Expected:** duplicate detected; stock not deducted twice; consumer acks after confirming safe handling.

### 25.3. Test 3 — Late Commit Failure

- Trigger conflict/constraint violation during flush or commit.
- Listener must observe the exception from the transactional service.
- **Expected:** no success ack; all local effects roll back; retry or classify error properly.

### 25.4. Test 4 — Uncertain Ack

- Let DB commit finish.
- Sever broker connection right while sending ack/committing offset.
- **Expected:** whether broker recorded ack or not, any redelivery creates zero duplicate side effects.

### 25.5. Test 5 — Lost Publisher Confirm

- Outbox relay publishes.
- Broker persists yet confirm back to relay drops.
- Relay retries with the same `eventId`.
- **Expected:** consumer is idempotent, final state correct; outbox advances once valid proof/reconciliation arrives.

### 25.6. Test 6 — Batch with Mid-Batch Failure

- Poll offsets 10–19.
- Record 14 fails while later records may run concurrently.
- **Expected:** never commit past record 14 as done; safe replay without duplicating DB-committed effects.

### 25.7. Test 7 — Rebalance, Shutdown, and Takeover

- Consumer A has an in-flight record.
- Partition/channel revoked or connection lost.
- Consumer B receives the record.
- **Expected:** uniqueness and state machines preserve invariants; zero double reservations.

### 25.8. Test 8 — Poison Message and DLQ

- Un-deserializable payload.
- Bounded/delayed retries or DLQ per policy.
- **Expected:** no hot loop; message retains evidence for resolution; backlog alerts; replay keeps business identity.

### 25.9. Test 9 — Unknown External Side Effect

- Payment gateway succeeds yet drops response on timeout.
- Consumer crashes before persisting result.
- Broker redelivers.
- **Expected:** same `paymentAttemptId`/idempotency key and reconciliation; no blind new charge.

### 25.10. Test 10 — Business Rejection

- Inventory lacks stock.
- Persist rejection outcome/outbox cleanly.
- **Expected:** ack after durable outcome; never retry endlessly like a DB outage.

Run these tests against brokers and databases matching production semantics, e.g., appropriate integration environments/Testcontainers. In-memory fakes help test domain rules yet fail to simulate offset commits, channel closures, crashes, network partitions, and unique constraint concurrency.

## 26. End-to-End Scenario: Order -> Inventory -> Payment

### 26.1. Proposed Architecture

```mermaid
flowchart TD
    API["Checkout API"] --> Order["Order Service"]
    Order --> OrderDB[("Order DB + Outbox")]
    OrderDB -. "OrderPlaced event" .-> Broker["Message Broker"]
    Broker --> Inventory["Inventory Consumer"]
    Inventory --> InvDB[("Inventory DB + Inbox + Outbox")]
    InvDB -. "StockReserved or Rejected" .-> Broker
    Broker --> Payment["Payment / Workflow Consumer"]
    Payment --> PayDB[("Payment DB + Attempts + Outbox")]
    Payment --> Gateway["Payment Provider"]
    PayDB -. "PaymentAuthorized or Declined" .-> Broker
    Broker --> Order
```

Each owner has local transactions. Order, Inventory, and Payment do not commit together inside a shared SQL transaction.

### 26.2. Success Flow

1. Order writes `PENDING` and outbox `OrderPlaced` in one local transaction.
2. Outbox relay publishes event and handles broker confirm.
3. Inventory consumes, transactionally deduplicates + reserves stock + writes result outbox.
4. **Inventory acks after transaction commit.**
5. `StockReserved` is relayed to broker (duplicates possible).
6. Payment receives command/result per workflow, managing durable payment attempt IDs.
7. Payment calls gateway with idempotency key, writes result + outbox, and acks once recoverable responsibility is complete.
8. Order consumes result, updates state idempotently, and acks after local commit.

### 26.3. Failure Branches

**Inventory commits then crashes before ack:** `StockReserved` is already in outbox; redelivery of `OrderPlaced` avoids extra reservation because `reservationId` already exists.

**Outbox publishes then crashes before mark sent:** `StockReserved` may emit twice; downstream deduplicates `eventId` and business operation.

**Payment gateway timeout:** Payment holds `UNKNOWN`/`PENDING_RECONCILIATION` and avoids calling unconditionally with a fresh key.

**Order consumer receives duplicate `PaymentAuthorized`:** Order neither transitions state twice nor emits two shipment requests if operation keys/state guards work properly.

**Broker DLQs a critical event:** Workflow stays Pending/Compensating and alarms fire rather than assuming completion simply because the message left the main queue.

### 26.4. Definition of "Complete"

Agree explicitly per milestone:

- Outbox persisted: **publish intent** saved.
- Broker confirmed: message accepted by broker at configured durability.
- Consumer DB committed: consumer's business effect persisted.
- Consumer acked: delivery treated as done by broker per protocol.
- Workflow completed: overall business state reached a valid terminal outcome.

Dashboards can show each milestone separately. Never collapse them into one vague `SUCCESS` flag.

## 27. Anti-Patterns to Avoid

### 27.1. Acking Inside `@Transactional` Before Return

Bug: assuming `repository.save` equals DB commit. Fix: separate listener from transactional handler or use transaction callbacks proven to align with commit timing.

### 27.2. DB Commit After Ack Out of "Fear of Duplicate Messages"

Bug: work can be lost on crash. Fix: commit before ack and handle idempotency, unless the workload intentionally tolerates loss.

### 27.3. Treating Manual Ack as Exactly-Once

Bug: crash after commit before ack still causes redelivery. Fix: inbox, business unique keys, atomic transactions, and replay tests.

### 27.4. Producer Publishes After DB Commit Without an Outbox

Bug: crash between the two steps loses events. Fix: transactional outbox or equivalent durable mechanism.

### 27.5. Outbox Relay Changes `eventId` on Each Retry

Bug: consumer cannot tell two messages represent the same logical event. Fix: store `eventId` once in the outbox and re-emit the same identity.

### 27.6. Writing `processed_message` in a Separate Transaction Before Business State

Bug: crashing after marking processed skips unfinished work on future retries. Fix: share one local transaction, or use a resumable durable work state machine.

### 27.7. Deduplicating Only by Broker Offset / Delivery Tag

Bug: identities do not reflect business operations; replays or producer duplicates carry different broker identities. Fix: stable `eventId` and business operation IDs.

### 27.8. Committing Offset for an Entire Batch Despite One Unfinished Record

Bug: failing records can be skipped. Fix: contiguous partition progress coordinating parallel processing and error handling.

### 27.9. Infinite Immediate Nack/Requeue

Bug: poison messages trigger hot loops and stall queues/partitions. Fix: bounded retries, delay/backoff, DLQ, and replay ops.

### 27.10. Confusing Publisher Confirm with Consumer Business Completion

Bug: producer assumes receiving a confirm means stock/payment finished. Fix: domain result events or contract-based status queries.

### 27.11. Retrying Payment Gateway with a New Idempotency Key After Timeout

Bug: external outcome may have already succeeded. Fix: stable `paymentAttemptId`, provider idempotency, and reconciliation.

### 27.12. Acking Once Enqueued to an In-Memory Executor

Bug: process crash drops work. Fix: durable intent/work queue before ack, plus recovery policies.

### 27.13. Sharing `@Transactional` Across Kafka and DB Assuming XA

Bug: multiple transaction managers do not create cross-resource atomic commits. Fix: document real boundaries, use outbox/inbox, and test crashes between commits.

### 27.14. Ignoring Ack Failures Because "The Message Was Already Processed"

Bug: redeliveries and retry amplification overload systems; even harmless duplicates must be measured. Fix: metrics on processing/commit/ack/duplicates and backlog.

## 28. Design Decision Template: A Consumer's Ack Policy

| Question | Details to specify |
| --- | --- |
| Consumer | Service name, group/queue, owner |
| Business message | Event/command, version, semantics |
| Data owner | Which service holds authoritative state |
| Local atomic writes | Which tables share a transaction |
| Commit boundary | Which handler, which transaction manager |
| Ack mechanism | Kafka offset / AMQP manual ack / framework-managed |
| Ack timing | After local durable commit or resumable durable acceptance |
| Duplicate identity | `eventId`, `businessOperationId` |
| Concurrency control | Unique keys, conditional updates, versions/locks |
| Retry policy | Retryable errors, attempts, delays, budget |
| Poison message | DLQ/quarantine, audit, replay |
| Producer side | Outbox/publisher confirm, stable `eventId` |
| External effects | Provider idempotency, Unknown/reconciliation |
| Batch/parallel | Offset gaps, channel lifecycle, bounded concurrency |
| SLO | Lag, oldest unacked, processing p99, replay completion |
| Tests | Crash before/after commit, lost ack, duplicates, rebalances |

### Compact ADR Template

```markdown
# ADR: Acknowledge StockReserveRequested only after durable commit

## Context
Inventory consumes StockReserveRequested from a durable broker.
A command may be redelivered if ack is lost or consumer restarts.

## Decision
- Inventory is the sole owner of stock and reservations.
- Consumer runs one local DB transaction for:
  processed_message eventId, reservationId uniqueness,
  atomic stock change, reservation record, result outbox.
- The consumer acknowledges only after that transaction commits.
- Duplicate deliveries return a safe no-op/previous result.
- Transient errors are retried with limits and backoff.
- Permanent invalid messages are quarantined with observability.
- The producer uses an outbox and stable eventId.
- No attempt to span DB and broker with a fake atomic transaction.

## Consequences
- A crash after commit and before ack may redeliver the message.
- Inbox and business idempotency are mandatory.
- Poison messages and DLQ require operations ownership.
- Monitoring tracks commit success, ack failure, duplicates and lag.

## Validation
- Kill after DB commit but before ack.
- Cause DB commit failure before ack.
- Replay one event multiple times.
- Run two concurrent requests with the same reservationId.
- Trigger outbox relay publish-confirm ambiguity.
```

## 29. Applied Exercises

### Exercise 1 — Timeline Analysis

Given three steps inside a listener:

A. Update Inventory DB.
B. Ack message.
C. Commit DB transaction.

Build a consequence table for crashes in every gap between steps under two orderings:

1. B -> A -> C.
2. A -> C -> B.

Explain why the second ordering is usually preferable for stock reservations while still requiring idempotency.

### Exercise 2 — Spring `@Transactional` Bug

```java
@Transactional
public void handle(Event event, Acknowledgment ack) {
    entityRepository.save(new Entity(event.id()));
    ack.acknowledge();
}
```

Explain why `ack` can happen before commit, especially when JPA flushes/commits at method exit. Rewrite as a listener calling a transactional service before acknowledging.

### Exercise 3 — Kafka Batch Offsets

A consumer polls offsets 40, 41, 42, 43, 44 of the same partition. Record 42 fails, 40–41 committed DB, and 43–44 finished on parallel workers.

1. Can the consumer commit offset 45?
2. If committing offset 42 (next position after 41), which records get re-read?
3. How does idempotency stop records 43–44 from duplicating effects upon replay?
4. If the framework lacks safe per-record acking in this model, how should coordination change?

### Exercise 4 — Publisher Confirm Differs from Consumer Ack

Order DB committed and outbox relay published `OrderPlaced`. Broker sends publisher confirm, yet Inventory has not received the event.

1. Can Order declare `StockReserved` yet?
2. At which step does consumer ack occur?
3. What happens if the relay crashes after confirm before marking sent?
4. Which different classes of duplicates do `eventId` and `reservationId` address?

### Exercise 5 — Payment Unknown

A consumer calls the gateway; the gateway charges successfully, yet the response times out before Payment DB saves the outcome.

1. Can a DB transaction roll back the charge?
2. Should a new charge be sent using a different `attemptId`?
3. How should durable intent and idempotency keys be stored?
4. When can the inbound message be acked without dropping processing responsibility?

### Exercise 6 — Poison Message

A payload misses a required field, failing the consumer before DB transaction. The broker immediately redelivers on nack.

Design a pipeline with bounded retries, DLQ/quarantine, preserving original identity, alerts, and safe replay after fixing code/schema.

## 30. Implementation Checklist

- [ ] Clearly distinguish producer confirm, consumer ack, offset commit, and DB commit.
- [ ] Delivery semantics chosen based on business loss/duplication consequences.
- [ ] Consumers never ack before local transactions or durable acceptance complete.
- [ ] Transactional services genuinely commit before listeners record broker progress.
- [ ] DB state, dedup/inbox, and outbox share the same local transactional resource when atomicity is needed.
- [ ] `eventId` and `businessOperationId` stay stable across retries/redeliveries.
- [ ] Unique constraints and concurrency controls block duplicate side effects.
- [ ] Transient errors retry with limits/backoff, avoiding hot loops.
- [ ] Business rejections persist/emit outcomes before acking.
- [ ] Invalid messages have quarantine/DLQ, metadata, and replay policies.
- [ ] Offset commits never skip unfinished records in batch/parallel workflows.
- [ ] RabbitMQ manual ack/requeue/prefetch/channel lifecycles are well understood.
- [ ] Kafka ack modes, auto-commit, transaction managers, and error handlers are verified.
- [ ] Producers use an outbox or durable alternative rather than post-commit callbacks alone.
- [ ] Outbox relays preserve `eventId` and consumers tolerate duplicate publishes.
- [ ] External API/gateway side effects have stable idempotency keys and reconciliation.
- [ ] Metrics track DB commit failures, ack failures, duplicates, retries, DLQs, and oldest unacked.
- [ ] Unprocessed messages can recover within retention/TTL limits.
- [ ] Tested crashes before commit, after commit before ack, and uncertain ack outcomes.
- [ ] Tested rebalances/shutdowns, batch gaps, out-of-order, and duplicate concurrency.
- [ ] Verified "durably accepted" acks are never confused with "workflow completed."
- [ ] Documentation/ADRs specify commit boundary ownership and post-ack responsibility.

## 31. Summary

**Message acknowledgment timing relative to commit** determines how a system trades off **risk of lost processing** against **risk of duplicate processing** when consumers, brokers, or networks fail.

- **Ack before DB commit:** can lose business effects if the consumer crashes after ack.
- **DB commit before ack:** enables safer recovery/retries, yet can redeliver messages after effects were persisted.
- **Idempotency + unique business keys + local transactions:** turn redeliveries into operations causing zero repeated side effects.
- **Transactional outbox at producers:** solves the window where DB committed yet publish has not run; relays can still emit duplicates.
- **External side effects:** need stable operation IDs and reconciliation since local DB rollbacks cannot undo external gateways/emails/APIs.

A rule to remember is **"commit durably first, acknowledge after; accept redelivery and handle it safely"**, applied within true boundaries: the broker, DB, durable work acceptance, and business outcome are not a single transaction. A reliable design withstands crashes in every gap between those milestones while preserving invariants and providing clear continuation or reconciliation paths.

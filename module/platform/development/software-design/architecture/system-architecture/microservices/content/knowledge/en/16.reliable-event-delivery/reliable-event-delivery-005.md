# Inbox or Message Receipt Ledger on the Receiving Side

## 1. Why Does the Receiving Side Need an Inbox?

In an asynchronous event-driven microservices system, a producer can send an event through Kafka, RabbitMQ, a cloud queue, or another message broker. The consumer receives the event, updates its database, and then acknowledges to the broker that processing is done.

The issue is that **database processing and message ACK usually do not happen within the same local transaction**.

For example:

~~~text
Order Service
    |
    | OrderPaid(eventId=evt-001, orderId=ord-123)
    v
Message Broker
    |
    v
Fulfillment Consumer
    |
    +--> INSERT shipment into Fulfillment DB
    |
    +--> ACK message / commit offset
~~~

Suppose `INSERT shipment` succeeds, yet the consumer crashes right before ACK. The broker may redeliver **that exact event**. If the handler does not know it processed it previously, it creates another shipment and breaks the rule "each order has only one corresponding fulfillment shipment."

The **Inbox pattern**, or **received-message ledger**, persists a durable record so the receiver knows which messages/operations have already been processed and prevents recreating the same business effect upon redelivery, retry, or replay.

In this lesson, the term **Inbox** covers two related yet distinct variants:

1. **Transactional deduplication ledger:** a table recording applied events; the marker and business data are written in **the same transaction**.
2. **Durable receiver inbox:** stores the raw/envelope event into a durable table and ACKs the broker right after saving; a separate worker subsequently processes the message through its own states and retries.

Both are useful, yet they address different transaction boundaries; choose based on recovery requirements, throughput, and side effects.

### Learning Objectives

- Explain why at-least-once delivery can cause duplicate processing.
- Distinguish Inbox from Outbox, consumer offsets, ACKs, DLQs, and business idempotency.
- Design Inbox/ledger tables with deduplication keys, transactions, and states.
- Understand the **database COMMIT -> broker ACK** order and its failure windows.
- Control concurrency when multiple workers see the same event.
- Handle transient errors, poison messages, replays, and deduplication ledger retention.
- Recognize Inbox limits when handlers send emails, invoke payments, or emit events.
- Write PostgreSQL and Java/Spring examples along with crash/retry test scenarios.

**Key takeaway:** a message delivered once is not a prerequisite for a business effect occurring once. Design **safe repeated execution** because messages can arrive again.

## 2. Terms to Distinguish

| Term | Role | Prevents duplicate processing alone? |
|---|---|---|
| **Message/event ID** | Identifies a specific event published by a producer | No; merely an input key for deduplication |
| **Business operation ID** | Identifies a logical business operation, e.g., a single charge | No; must be stored/checked where the effect occurs |
| **Inbox/processed-message ledger** | Stores evidence the consumer received/applied an event | Can, if atomic with the effect and properly scoped |
| **Broker ACK / offset commit** | Reports consumption progress to the broker | No; ACK can be lost after DB commit |
| **Outbox** | Persists event/command emission intent in the producer's transaction | Does not stop duplicates at consumers |
| **Idempotent handler** | Re-running with the same logical operation yields the right business result | Yes, if it genuinely guards all effects |
| **Dead-letter queue (DLQ)** | Isolates unprocessable messages per policy | Not a complete ledger of processed events |
| **Replay** | Re-reading historical retained data | Can cause duplicates if ledger/logic is unsuitable |
| **Checkpoint/offset** | Read position/progress per partition or queue | Does not prove a business transaction committed |

Do not describe Inbox as "guaranteeing exactly-once delivery." Inbox handles **duplicate business effects** within its designed scope, while the broker can still deliver multiple copies.

## 3. How Does At-Least-Once Delivery Create Duplicates?

### 3.1. The Classic Failure Window

~~~text
T0  Broker delivers message M to consumer
T1  Consumer begins DB transaction
T2  Consumer updates domain state
T3  Consumer COMMITs DB successfully
T4  Consumer crashes / drops network before ACK
T5  Broker sees no valid ACK
T6  Broker redelivers message M
T7  Consumer re-runs handler if no deduplication exists
~~~

The broker does its job **by not losing the message** when it lacks confirmation. From a business standpoint, however, redelivery must not create unwanted shipments, charges, or emails.

Another failure window:

~~~text
Consumer updates DB
    |
ACKs broker too early
    |
DB transaction fails / rolls back
    |
Message is no longer redelivered
~~~

ACKing **before** DB commit without a durable Inbox record risks losing the message's effect.

These two failure modes show why identifying the **durability point** and **ACK ordering** matters more than merely tweaking retry counts.

### 3.2. Inbox Does Not Replace Business Invariant Design

If a `PaymentCaptured` event is emitted twice with **two different `eventId`s** for the same payment operation, a ledger keyed by `eventId` will not detect they belong to the same transaction. You also need **`operationId`, `paymentId`, unique business constraints**, or appropriate business state guards.

Protection can span two layers:

~~~text
Deduplication by event identity:
   "Has event evt-001 already been processed?"

Invariant by business identity:
   "Does a shipment for order ord-123 already exist?"
~~~

Do not use a random event ID reassigned by the broker on each publish as the sole key when you need to recognize the same originating event. Producer contracts must define whether identity stays stable across retries/replays.

## 4. Variant A: Processed-Message Ledger in the Same Transaction

This is the simplest approach when **all protected effects reside in one local database**.

~~~text
Broker delivers event M
       |
       v
BEGIN DB transaction
       |
       +-- INSERT consumer_inbox(consumer, eventId)
       |      if already exists -> skip
       |
       +-- apply business changes
       |
       +-- write outbox event if needed
       |
COMMIT DB transaction
       |
       v
ACK broker / commit offset
~~~

Decisive points:

- The ledger marker and business change **commit or roll back together**.
- On crash **before COMMIT**, both marker and domain write roll back; the broker redelivers and the message is processed again.
- On crash **after COMMIT but before ACK**, the broker redelivers; the unique constraint shows the event was already applied, avoiding extra business writes.
- If ACK fails, the consumer may receive it again without **losing correctness** when properly deduplicated.
- If business state committed yet a downstream external API call remains, use an Outbox/separate worker; do not promise a local transaction protects external side effects.

### 4.1. Why Must the Marker Be in the Same Transaction?

**Wrong:**

~~~text
TX1: INSERT inbox("evt-1") -> COMMIT
Crash
TX2: UPDATE business_state  -> never occurred
Redelivery sees evt-1 present -> skips
=> LOST BUSINESS EFFECT
~~~

**Right when the effect shares the database:**

~~~text
BEGIN
  INSERT inbox("evt-1")
  UPDATE business_state
COMMIT

If crash before COMMIT:
  both roll back

If COMMIT:
  both are durable together
~~~

With workers running across multiple threads/instances, rely on **database unique constraints** to arbitrate races instead of an unlocked `SELECT`-then-`INSERT` check.

## 5. Designing the Schema for an Inbox Ledger

PostgreSQL example:

~~~sql
CREATE TABLE consumer_inbox (
    consumer_name      TEXT NOT NULL,
    event_id           TEXT NOT NULL,
    event_type         TEXT NOT NULL,
    payload_fingerprint TEXT NOT NULL,
    source_producer    TEXT,
    aggregate_id       TEXT,
    aggregate_version  BIGINT,
    processed_at       TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (consumer_name, event_id)
);

CREATE INDEX idx_consumer_inbox_processed_at
    ON consumer_inbox (processed_at);
~~~

### 5.1. Field Meanings

| Field | Purpose |
|---|---|
| **consumer_name** | Deduplication scope belonging to one logical consumer |
| **event_id** | Stable identity of the source event |
| **event_type** | Helps check event routing/version |
| **payload_fingerprint** | Detects same ID with differing payload within contract scope |
| **source_producer** | Identifies producer responsible for the data |
| **aggregate_id** | Supports querying/analysis by entity |
| **aggregate_version** | Supports checking ordering, stale messages, or gaps |
| **processed_at** | Timestamp when local transaction recorded successful processing |

**`consumer_name`** need not equal a Pod name or runtime consumer group name. It is the **logical identity of the effect**.

For example, an `OrderPaid` event might be consumed by:

- **`order-search-v1`** to update a search index.
- **`revenue-analytics-v1`** to add revenue.
- **`notification-intent-v1`** to record a notification intent.

Each consumer needs its own ledger scope. If all three handlers shared a key solely on `eventId` without `consumer_name`, the first handler would trick the remaining two into thinking the event was already processed.

### 5.2. When Changing Handler Versions

If you need to rebuild a projection with completely new logic, you can use a **new projection table + new `consumer_name`** to legitimately re-read all historical events.

However, changing `consumer_name` for a handler with **external side effects** invalidates prior deduplication. Never rename namespaces arbitrarily and accidentally re-send old emails, refunds, or charges.

### 5.3. Should You Store the Full Payload?

For a processed-message ledger, usually only event identity, checksums, and operational metadata are needed. Storing full payloads:

- Increases storage size and cost.
- May copy sensitive PII.
- Complicates retention/deletion/backup policies.
- Can mistakenly be treated as a source of truth.

The **durable receiver inbox** variant may need the envelope/payload for delayed worker processing; store the minimum required, apply proper encryption/access control, and enforce explicit deletion policies.

## 6. PostgreSQL: Preventing Duplicates with `INSERT ... ON CONFLICT`

A basic transaction:

~~~sql
BEGIN;

INSERT INTO consumer_inbox (
    consumer_name,
    event_id,
    event_type,
    payload_fingerprint,
    aggregate_id,
    aggregate_version
)
VALUES (
    'fulfillment-order-paid-v1',
    'evt-001',
    'order.paid.v1',
    'sha256-of-canonical-payload',
    'ord-123',
    4
)
ON CONFLICT (consumer_name, event_id) DO NOTHING;

-- Perform business change ONLY when INSERT actually inserted 1 row.
-- Check affected row count in application code.

INSERT INTO shipments (
    shipment_id,
    order_id,
    status
)
VALUES ('ship-001', 'ord-123', 'PENDING');

COMMIT;
~~~

**Important:** application code **must** verify the Inbox `INSERT` affected row count; never execute the shipment `INSERT` unconditionally like a raw script above. The SQL simply illustrates statements grouped inside one transaction when an event is new.

Add a business unique constraint:

~~~sql
ALTER TABLE shipments
ADD CONSTRAINT uq_shipments_order_id UNIQUE (order_id);
~~~

Business constraints block errors when `eventId`s differ yet `orderId` matches, or when producer logic emits two events with identical intent. If an order permits multiple shipments, design the key around **shipment intent ID / fulfillment request ID** instead of simply `orderId`.

### 6.1. Concurrency: Two Workers See the Same Event

~~~text
Worker A                          Worker B
   |                                 |
BEGIN                              BEGIN
   |                                 |
INSERT inbox(evt-1)                INSERT inbox(evt-1)
   |                                 |
unique constraint resolves conflict rather than relying
on check-then-act SELECT before INSERT
   |                                 |
A commits/rolls back             B receives corresponding result
~~~

In PostgreSQL, unique constraints and transaction isolation decide which worker waits and which inserts the marker. If A commits, B will not create a duplicate marker. If A rolls back, B can insert the marker and process. Test with real concurrency, not only sequential unit tests.

### 6.2. Same ID, Different Payload

If an `eventId` is reused for a different payload, silently ignoring it hides source bugs. When **`ON CONFLICT`** occurs, the system can read the stored fingerprint, compare it against the incoming payload, and alert or quarantine events with anomalous identities.

Fingerprints need a stable definition (canonical JSON, byte representation, or specific business fields). Hashing raw JSON strings with varying key order or whitespace triggers false mismatches. Never treat fingerprints as a replacement for producer signatures/authentication.

## 7. Java/Spring Example: Inbox Processing Transaction

Suppose a consumer receives an **`OrderPaid`** event. It needs to create a **fulfillment intent** in Fulfillment's PostgreSQL DB and record the Inbox marker in the same transaction.

### 7.1. Simple Domain Contract

~~~java
public record OrderPaid(
    String eventId,
    String orderId,
    String paymentId,
    long aggregateVersion
) {}
~~~

Production code needs validation, producer authentication, schema versioning, correlation IDs, and payload hashes; this example focuses on transactions and deduplication.

### 7.2. Handler Using `JdbcTemplate`

~~~java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderPaidHandler {

    private final JdbcTemplate jdbc;

    public OrderPaidHandler(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public ProcessingResult apply(OrderPaid event) {
        int inserted = jdbc.update("""
            INSERT INTO consumer_inbox (
                consumer_name, event_id, event_type,
                payload_fingerprint, aggregate_id, aggregate_version
            )
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT (consumer_name, event_id) DO NOTHING
            """,
            "fulfillment-order-paid-v1",
            event.eventId(),
            "order.paid.v1",
            fingerprint(event),
            event.orderId(),
            event.aggregateVersion()
        );

        if (inserted == 0) {
            // Simplified: production should compare fingerprint
            // and alert if the same eventId carries a different payload.
            return ProcessingResult.DUPLICATE;
        }

        jdbc.update("""
            INSERT INTO fulfillment_intents (
                intent_id, order_id, payment_id, status
            )
            VALUES (?, ?, ?, 'PENDING')
            ON CONFLICT (intent_id) DO NOTHING
            """,
            "fulfill-" + event.paymentId(),
            event.orderId(),
            event.paymentId()
        );

        return ProcessingResult.APPLIED;
    }

    private String fingerprint(OrderPaid event) {
        // Placeholder example: implement deterministic canonicalization + SHA-256.
        return "payload-hash-from-validated-envelope";
    }

    public enum ProcessingResult {
        APPLIED, DUPLICATE
    }
}
~~~

**Operational assumptions of this pattern:**

1. **`fulfillment_intents`** has a unique constraint on **`intent_id`** and required business constraints.
2. **`consumer_inbox`** and **`fulfillment_intents`** share the same transaction manager/database.
3. If a database error happens after the Inbox `INSERT` and before commit, the transaction rolls back; never catch exceptions and commit anyway.
4. **`fingerprint()`** here is a placeholder showing where hashing occurs, not a real implementation; production must use proper canonicalization and hashing.
5. Returning **`DUPLICATE`** only proves a marker exists for the same `eventId`; check payload fingerprint, consumer version, and business state when needed.
6. A fulfillment intent is an **intent to execute**, not proof that goods were shipped or the carrier API succeeded.
7. If the handler must call an external REST API, never place that call inside the transaction simply because **`@Transactional`** is present; separate Outbox/worker and idempotency are needed.

**Why does the code only create an intent?** Because creating a row in the same DB is atomic with the Inbox marker. Calling a shipping carrier over HTTP cannot be rolled back by Fulfillment's local transaction.

### 7.3. Kafka Listener and ACK After DB Commit

Example class layout:

~~~java
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.kafka.support.Acknowledgment;
import org.springframework.stereotype.Component;

@Component
public class OrderPaidConsumer {

    private final OrderPaidHandler handler;

    public OrderPaidConsumer(OrderPaidHandler handler) {
        this.handler = handler;
    }

    @KafkaListener(
        topics = "order-events",
        groupId = "fulfillment-order-paid"
    )
    public void onMessage(OrderPaid event, Acknowledgment ack) {
        // Handler is a separate bean; @Transactional applies via proxy.
        // Success or duplicate has been durably handled.
        handler.apply(event);

        // ACK only after the DB transaction returns successfully.
        ack.acknowledge();
    }
}
~~~

**This pattern requires a `containerFactory` configured for proper manual acknowledgment**, consumer deserializers/schemas, error handlers, and offset commit policies. Do not copy into production while omitting Kafka listener settings. Never swallow exceptions in **`handler.apply`** and then ACK; errors must flow through the broker/retry policy.

**Distinguish ACK from offset commit in Kafka:** commit timing, mechanism, and error handling depend on ack mode, concurrency, error handlers, and Spring Kafka transactional integration. Here, ACK expresses intent to confirm after local commit; actual guarantees must be verified via integration tests with the broker and database.

### 7.4. Offset Commit Issues with Multiple Records

In Kafka, offsets track **per-partition progress**. Do not commit an offset past a later message if an earlier message in the same partition is still failing without corresponding protection. Under parallel processing, design partition ordering, gap handling, and proper checkpoints.

An `eventId` ledger handles redelivery of past messages, yet does not ensure state builds properly if events for the same aggregate apply **out of order**. Ordering still needs its own solution.

## 8. Variant B: Durable Receiver Inbox Before Processing

Not every handler can finish in one short transaction when the broker delivers an event. A service may prefer **durable ingestion**, ACKing the broker early, and processing via an independent worker.

~~~text
Broker
   |
   | message M
   v
Receiver
   |
BEGIN
  INSERT inbox_records(M, status='RECEIVED')
COMMIT
   |
   v
ACK broker
   |
   v
Inbox Worker
   |
   +--> claim/lease record
   +--> run business processing
   +--> mark COMPLETED or schedule retry
~~~

Differences from Variant A:

- ACK can happen once the message is **durably stored**, before business processing completes.
- The Inbox table **becomes an internal queue** requiring workers, retries, monitoring, retention, and capacity/backpressure.
- If a worker crashes, the record remains for further processing.
- If a worker executes an external side effect and crashes before marking `COMPLETED`, the side effect can repeat; idempotency/Outbox or reconciliation is still needed.

This pattern helps **decouple broker consumption pace from business processing pace**, at the cost of higher latency and operational responsibility.

### 8.1. Schema for a Durable Receiver Inbox

~~~sql
CREATE TABLE inbox_records (
    id                  BIGSERIAL PRIMARY KEY,
    consumer_name       TEXT NOT NULL,
    event_id            TEXT NOT NULL,
    event_type          TEXT NOT NULL,
    payload             JSONB NOT NULL,
    status              TEXT NOT NULL DEFAULT 'RECEIVED',
    attempts            INTEGER NOT NULL DEFAULT 0,
    next_attempt_at     TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    leased_by           TEXT,
    lease_until         TIMESTAMPTZ,
    last_error_code     TEXT,
    received_at         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    completed_at        TIMESTAMPTZ,
    UNIQUE (consumer_name, event_id),
    CHECK (status IN (
        'RECEIVED', 'PROCESSING', 'RETRY', 'COMPLETED', 'QUARANTINED'
    ))
);

CREATE INDEX idx_inbox_ready
    ON inbox_records (status, next_attempt_at, id);
~~~

These fields are a design example; evaluate index/cardinality, lock contention, payload size, retention, sensitive-data policies, and scalability.

### 8.2. States

~~~text
                    +-------------------+
                    | RECEIVED          |
                    +---------+---------+
                              |
                           claim
                              v
                    +-------------------+
                    | PROCESSING        |
                    +------+------------+
                           |
                +----------+----------+
                |                     |
             success               transient error
                |                     |
                v                     v
           COMPLETED               RETRY
                                      |
                                next_attempt
                                      |
                                      v
                                  PROCESSING

           permanent failure / exhausted policy
                                      |
                                      v
                                  QUARANTINED
~~~

**`PROCESSING`** must have a lease/claim timeout or equivalent mechanism: if a worker dies, another worker can reclaim the work after the lease expires. Setting `PROCESSING` without a recovery path leaves messages stuck forever.

### 8.3. Claiming Records via Row Locks

PostgreSQL example picking ready messages:

~~~sql
WITH candidates AS (
    SELECT id
    FROM inbox_records
    WHERE (
        status IN ('RECEIVED', 'RETRY')
        OR (status = 'PROCESSING' AND lease_until < NOW())
    )
      AND next_attempt_at <= NOW()
    ORDER BY next_attempt_at, id
    FOR UPDATE SKIP LOCKED
    LIMIT 20
)
UPDATE inbox_records i
SET
    status = 'PROCESSING',
    leased_by = :worker_id,
    lease_until = NOW() + INTERVAL '30 seconds',
    attempts = attempts + 1
FROM candidates
WHERE i.id = candidates.id
RETURNING i.*;
~~~

Workers can split records via **`FOR UPDATE SKIP LOCKED`** once the claim transaction commits properly. A 30-second lease is merely an example, not a universal default.

**Warning:** lease expiration does not prove the old worker has stopped. Two workers may process the same event concurrently when the old worker paused, slowed down, or temporarily disconnected before resuming. To prevent double side effects, use:

- Idempotency on business operations.
- **Fencing tokens / claim versions** if the target resource checks generation.
- Controlled lease renewal for long-running tasks.
- Checking **`leased_by`, `claim_version`** when marking `COMPLETED`.
- Never treating leases as an exactly-once guarantee.

Production designs commonly add a monotonically increasing **`claim_version`**. State updates and fencing-aware resources verify the latest claim generation. If an external API lacks fencing, business idempotency keys remain essential.

### 8.4. Marking `COMPLETED` Safely

A worker may apply business changes in the same DB as `inbox_records`. In that case, put **business update + `COMPLETED` status** in the same local transaction after validating the claim.

If processing includes an external HTTP call, you cannot atomically mark `COMPLETED` alongside the HTTP request; use an outbox/dispatch model and clearly define whether `COMPLETED` means:

- Durable intent to send was created?
- Sent to provider?
- Provider confirmed acceptance?
- Or final business state was verified?

Do not use an ambiguous `COMPLETED` status for steps carrying different levels of assurance.

## 9. How Do the Two Inbox Variants Differ?

| Aspect | Transactional ledger | Durable receiver inbox |
|---|---|---|
| Broker ACK point | After local business transaction commits | After message is durably saved to inbox |
| Initial work | Deduplication + short business update | Persist envelope, process later |
| Needs internal worker | Not required | Yes |
| States | Can be just a processed marker | RECEIVED/PROCESSING/RETRY/COMPLETED |
| Business latency | Depends on handler duration | Can incur queue lag |
| Recovery | Broker redelivery + DB deduplication | Inbox worker retry/claim + DB deduplication |
| Backpressure | Follows broker consumer | Both broker and inbox backlog |
| Risks outside DB | Needs separate Outbox/idempotency | Also needs separate Outbox/idempotency |
| Complexity | Lower if handler uses a single DB | Higher, yet decouples processing cadence |

When choosing, ask **which point counts as "safely received"** in the inter-system contract. Do not ACK the broker early if the local inbox is not genuinely durable.

## 10. Inbox and Transactional Outbox Are Two Halves of Reliable Event Flow

A common pattern pair:

~~~text
Order Service                                Fulfillment Service

BEGIN transaction                           Receive event
  UPDATE order                              |
  INSERT outbox(order.paid)                 v
COMMIT                                      BEGIN transaction
  |                                           INSERT inbox(eventId)
  v                                           INSERT fulfillment_intent
Outbox publisher                           COMMIT
  |                                           |
  +----> Message broker ---------------------+
                                             |
                                           ACK broker
~~~

### Outbox Protects the Sending Side

If Order commits and crashes before publishing, the outbox record remains for the relay to send later. Yet the publisher can emit duplicates if it crashes after the broker accepts the event and before marking the outbox as sent.

### Inbox Protects the Receiving Side

Fulfillment knows which `eventId`s were already applied successfully. If the broker redelivers, it does not create another fulfillment intent.

### Neither Automatically Protects External Side Effects

For instance, Fulfillment must call a shipping carrier. That call should carry a **stable shipment operation ID**, and the provider needs idempotency/status-query support or a reconciliation process.

**Outbox + Inbox help achieve stable business effects**, rather than guaranteeing every network protocol delivers "strictly once" in an absolute sense.

## 11. Why Do Consumer Offsets Not Replace an Inbox?

Some teams ask: "Kafka already has consumer group offsets—why do we still need an Inbox table?"

Because offsets and business state are recorded in **two different places**:

~~~text
Kafka committed offset       Database commit state
          |                          |
          +---------- not mutually atomic -----------+
~~~

Failure windows:

1. DB commits first, Kafka offset commits after: crash -> message redelivery.
2. Kafka offset commits first, DB commits after: crash -> business effect can be lost.
3. DB commit succeeds, Kafka ACK response lost: message may be redelivered.
4. Consumer rebalance or retry causes a record to be processed by another instance.

Inbox binds processing identity to the DB business transaction. Kafka offsets remain necessary to track progress, partition ordering, and broker resources. **The two mechanisms complement each other.**

Some stream processing frameworks or broker transactions provide atomicity within defined scopes, such as Kafka-to-Kafka. Verify exactly which resources belong to the transaction. Never assume it also protects an independent PostgreSQL write or external HTTP charge.

## 12. Choosing the Deduplication Key: `eventId`, `messageId`, or `operationId`?

### 12.1. Event Identity

If a producer re-emits the same event with the **same `eventId`**, consumers can deduplicate on **`(consumerName, eventId)`**.

Pros: clear, preserved across broker redeliveries and replays if envelopes are stable.

Limit: if the producer generates **two differently ID'd events for the same operation**, the ledger will not treat them as duplicates.

### 12.2. Business Operation Identity

Certain actions require operation-level constraints:

- Capturing a payment: **`captureOperationId`**.
- Creating a shipment: **`fulfillmentIntentId`**.
- Reserving inventory: **`reservationOperationId`**.
- Sending a logical webhook notification: **`notificationIntentId`**.

For instance, a consumer receives two `PaymentSucceeded` events with different `eventId`s yet the same **`paymentId`**. If the handler must create one invoice per payment, **`UNIQUE(paymentId)`** or an equivalent unique business key is a vital line of defense.

### 12.3. Aggregate Version

When events of the same aggregate must process in order, some consumers require keys/versions:

~~~text
Order ord-123:
   version 1: CREATED
   version 2: PAID
   version 3: SHIPPED
~~~

A consumer only writes **version 2** after **version 1** if the algorithm relies on sequential changes. If version 3 arrives before version 2, an upsert taking "only higher versions" works for **full-state snapshot events** yet breaks for **delta events that must apply every step**.

A deduplication ledger does not automatically resolve gaps or out-of-order events. You also need:

- Per-aggregate partitioning/ordering when supported by the broker.
- `aggregateVersion` or sequence fields.
- Version guards and missing-event detection policies.
- Buffering/quarantine/retries when predecessors are absent.
- Snapshots/rebuilds to recover if events are lost.

## 13. Multiple Consumers and Multiple Handlers: Ledger Scoping

Suppose **`OrderPaid`** is consumed by three systems:

~~~text
order.paid.v1
      |
      +--> SearchProjectionHandler
      |
      +--> RevenueAnalyticsHandler
      |
      +--> FulfillmentIntentHandler
~~~

If all handlers share one table with `PRIMARY KEY(eventId)`, whichever handler runs first "claims" the event and the other two skip it wrongly.

One solution is `PRIMARY KEY(consumerName, eventId)`, where `consumerName` means the **logical unit owning the effect**.

For a composite consumer performing multiple effects, split ledgers per effect intent or use one unified transaction if all effects live in the same local DB. If one part succeeds and an external step fails, marking the whole event "processed" hides unfinished work.

**Write an explicit contract:** which part does the ledger marker prove **was applied**? Domain state update, outbox intent, notification delivery, or terminal workflow completion?

## 14. Inbox Retention: How Long Should Markers Be Kept?

An overlooked risk:

~~~text
Broker keeps event history for 30 days.
Inbox ledger keeps markers for only 3 days.

Day 10: replay Day 1 events.
Markers were already deleted.
Handler thinks the message is new.
=> May create duplicate side effects.
~~~

Choose the deduplication window based on how long a message can reappear **and** business protection needs.

Factors to consider:

1. Broker retention and replayable history range.
2. Can archives/event stores replay further back than the broker?
3. Retry/reconciliation/DLQ redrive deadlines.
4. Can partner systems re-emit duplicate events months later?
5. Which side effects must never repeat even after years?
6. Can long-lived business unique keys/final states protect invariants without retaining every event marker?
7. Data deletion obligations, regulations, sensitive data, and storage costs.

**No single Inbox TTL fits every system.** For payments/refunds, durable business operation uniqueness may be required long-term; for rebuildable cache projections, markers can follow the projection lifecycle and replay plan.

### 14.1. Do Not Delete Markers Just Because Status Is `COMPLETED`

A ledger adding millions of records daily grows quickly. Partitioning by time, archiving, or policy-based cleanup helps. Before deleting, determine:

- How long old messages from any source can still surface.
- What business unique constraints still guard.
- Which snapshots/checkpoints have become the new recovery baseline.
- Whether replay operators are allowed to bypass old deduplication.
- Which data must be erased under privacy policies.

Shrinking ledger size by cutting TTL to a few hours **is unsafe** if DLQs or replays can bring back old messages days later.

## 15. ACK, Retry, and Dead-Letter Queue: Which Order Is Safe?

### 15.1. Success

~~~text
Receive -> BEGIN -> Inbox + Domain COMMIT -> ACK
~~~

### 15.2. Already-Committed Duplicate

~~~text
Receive -> Inbox check shows already processed
        -> do not re-run business effect
        -> ACK
~~~

### 15.3. Transient Error Before Commit

~~~text
Receive -> BEGIN -> DB error -> ROLLBACK
        -> do not ACK success
        -> retry/backoff per policy
~~~

### 15.4. Poison Message

For example, incompatible schema or invariant-violating data. Do not infinitely retry the same event, blocking the partition/queue.

Policies needed:

- Retry count and backoff.
- Classifying **transient** vs. **permanent** errors.
- Where to quarantine messages, reason codes, and secret-scrubbed stack traces.
- Who owns fixing the data/handler.
- When redrive from DLQ is permitted.
- Before ACKing the original message, is the DLQ/quarantine write **durable**?
- If the broker/DB lacks atomic handoff to DLQ, how are duplicate DLQ writes or failures handled?

**Do not mark `COMPLETED` simply because a message was moved to a DLQ.** Use a status making clear the business effect was not applied or was quarantined per policy.

### 15.5. Infinite Retries on Business Errors Can Be Wrong

An event requesting shipment creation when the order does not yet exist might be an **out-of-order event** needing bounded retries or waiting on a predecessor. Yet if the `orderId` is forged and will never be valid, infinite retries waste resources. Distinguish these via evidence, business timeouts, and investigation paths.

## 16. When Inbox and Business State Live in Two Separate Databases

Suppose the ledger is in PostgreSQL A while business state is in PostgreSQL B. Code runs:

~~~text
INSERT inbox in DB-A -> COMMIT
UPDATE domain in DB-B -> COMMIT
~~~

These are **two local transactions**, not mutually atomic. A crash between the two steps can leave the consumer recording "processed" while never updating the domain.

Options:

- Place the Inbox ledger and business state in the same database/transaction manager if feasible.
- Design a **durable inbox + worker** with progress state and business idempotency so shared transactions are not assumed.
- Use a transactional outbox/command intent when work must cross to another resource.
- If true global atomic commit is required and resources support it, evaluate 2PC/XA with all blocking/recovery trade-offs; do not assume Spring `@Transactional` creates 2PC.
- Adjust service boundaries so invariants needing atomicity live under one owner.

**Checkpoint:** any "processed" marker is final only once the effects it represents are confirmed per contract.

## 17. External Side Effects: Calling Payment, Email, or Webhooks

A ledger can protect database state, yet cannot automatically guard calls outside the transaction.

### 17.1. Classic Bug: Email Sent, Marker Not Saved

~~~text
Consumer receives OrderPaid
   |
Email Provider sends successfully
   |
Consumer crashes before Inbox COMMIT
   |
Broker redelivery
   |
Email sent again
~~~

Reversing the order—saving the marker first and sending email after—means a crash can cause the email never to be sent.

### 17.2. Designing Durable Intent

A safer recovery design:

~~~text
BEGIN DB transaction
    insert inbox(eventId)
    insert notification_outbox(notificationIntentId)
COMMIT
ACK broker

Outbox dispatcher
    |
    +-- send email with stable request/intent ID
    |
    +-- record provider outcome
~~~

If the provider accepts idempotency keys, pass the stable **`notificationIntentId`**. If the provider lacks support, "sent yet lost response" can still happen. You need:

- Bounded retry policies.
- `UNKNOWN`/`PENDING` states when outcomes are unclear.
- Provider status lookup or reconciliation where available.
- Sufficient send/receive logs for support.
- Avoiding claims of "exactly one email" when the system actually uses at-least-once attempts.

### 17.3. Payments and Refunds Are Even More Sensitive

An **`OrderCreated`** event must never trigger a charge without a business operation ID. If a charge times out, never initiate a new charge with a fresh ID. Reuse the same idempotency key per provider contract and reconcile the prior result before deciding to retry or compensate.

An Inbox is only one layer in an **end-to-end idempotency** strategy, not a substitute for a financial state machine.

## 18. Inbox and Replay: How to Rebuild Projections?

Search consumer needs to rebuild its index after a bug. If it re-reads all events using its **old `consumer_name`**, the Inbox sees events already processed and skips everything; the new index stays empty.

Reasonable approach:

1. Identify this as a **projection rebuild**, not a business command workflow.
2. Create a new table/index and new ledger namespace, e.g., `search-projection-v2`.
3. Use a separate consumer group/replay job rather than resetting the live consumer group without a plan.
4. Pick clear snapshots/cutoffs and read sufficient history.
5. Apply events with required ordering/versioning, invoking zero external side effects.
6. Reconcile record counts, states, tombstones, schemas, and lag.
7. Catch up to the live stream and switch read aliases/routes when guardrails pass.
8. Keep rollback capability, then clean up old namespaces per policy.

**Do not apply this namespace-renaming trick to Payment/Notification**, because doing so unlocks re-executing external effects that may have already occurred. For those consumers, reconcile business operation statuses, deduplication keys, and redrive limits.

### 18.1. When History Is No Longer Sufficient

If the broker keeps events for 7 days yet you need to rebuild 30 days of state, a new consumer group cannot recreate purged events. Maintain sufficient archives/snapshots/sources of truth, or explicitly state data gaps. An Inbox storing only event IDs is not a complete event store.

### 18.2. When Event Schemas Changed

Replaying a v1 event through a handler expecting only v3 can break even when `eventId` is valid. You need schema versions, upcasters/adapters, compatible defaults, and tests on historical data. The ledger guards against **duplicates**, not semantic misinterpretation.

## 19. Handling Ordering, Gaps, and Upserts

### 19.1. Idempotent Does Not Mean Commutative

Suppose two events target the same order:

~~~text
v2: OrderPaid
v3: OrderCancelled
~~~

If the consumer receives v3 before v2, deduplicating by `eventId` alone does not guarantee valid results. Handlers must enforce ordering or use order-independent update models.

**Three handling styles:**

- **Full-state event:** each event contains the complete new state; a version guard writes only if the incoming version is higher.
- **Delta event:** applies an increment/decrement, e.g., +5 points; must apply every delta exactly once and handle version gaps.
- **Conditional command/event:** must verify current state and valid state transitions.

### 19.2. Version Guard Example

~~~sql
INSERT INTO order_read_model (
    order_id, status, aggregate_version
)
VALUES (:order_id, :status, :version)
ON CONFLICT (order_id)
DO UPDATE SET
    status = EXCLUDED.status,
    aggregate_version = EXCLUDED.aggregate_version
WHERE order_read_model.aggregate_version
      < EXCLUDED.aggregate_version;
~~~

This fits when events carry **self-contained state snapshots** and "keep highest version" is the desired semantics. It does **not** replace step-by-step delta processing, missing-version detection, or side effects required when a specific transition applies.

### 19.3. Do Not Mark an Event Processed When a Predecessor Is Missing

If a handler requires v2 before v3, yet receives v3 while state is still at v1:

- Reject/defer v3 inside the transaction and roll back the ledger marker, or
- Persist v3 in a durable inbox awaiting proper order per design.

Never mark v3 `COMPLETED` and drop it simply because it cannot apply yet; doing so robs future retries of the chance to apply the valid event.

## 20. Schema for a Detailed Processing State Ledger

In long workflows, a table holding only `eventId`/`processedAt` may be insufficient. You can build a **message processing ledger** tracking step-by-step state:

~~~sql
CREATE TABLE message_processing_ledger (
    consumer_name       TEXT NOT NULL,
    message_id          TEXT NOT NULL,
    business_key        TEXT,
    status              TEXT NOT NULL,
    attempt_count       INTEGER NOT NULL DEFAULT 0,
    claim_version       BIGINT NOT NULL DEFAULT 0,
    last_error_code     TEXT,
    first_seen_at       TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    completed_at        TIMESTAMPTZ,
    PRIMARY KEY (consumer_name, message_id),
    CHECK (status IN (
        'RECEIVED', 'IN_PROGRESS', 'WAITING', 'DONE', 'FAILED'
    ))
);
~~~

Specify:

- When status is **`RECEIVED`**, where is the payload durably stored?
- How do leases/claims and recovery work for **`IN_PROGRESS`**?
- Which condition or callback is **`WAITING`** awaiting?
- Which business effects does **`DONE`** prove are finished?
- Is **`FAILED`** terminal or eligible for redrive?
- How do `eventId` and `businessKey` differ?
- Who updates status, and in which transaction?
- When can markers be purged safely without breaking replays?

Detailed ledger tables improve observability while adding cost and complexity. Pick state granularity matching workflow needs without inventing an ad-hoc "manual transaction coordinator" lacking a clear protocol.

## 21. One Event, Many Effects: Splitting State Properly

For example, an `OrderPaid` consumer must:

1. Update read model.
2. Create invoice intent.
3. Create notification intent.
4. Emit `FulfillmentRequested`.

If all four steps write to **the same database** as state/outbox intents, they can share a transaction and one Inbox marker.

~~~text
BEGIN:
  INSERT Inbox(OrderPaid)
  UPDATE OrderReadModel
  INSERT InvoiceIntent
  INSERT NotificationOutbox
  INSERT FulfillmentOutbox
COMMIT
ACK broker
~~~

However, if step 2 calls an external accounting system immediately and step 3 calls an Email API immediately, a single Inbox marker cannot accurately represent the states of those non-DB effects.

**Principle:** turn external side effects into **durable intents with distinct identities** processed by workers using per-operation idempotency and states. The Inbox marker then has a clear meaning: **all required intents were durably recorded**, rather than claiming all external actions already succeeded.

## 22. Sensitive Data and the Inbox Lifecycle

A durable Inbox may store copies of incoming events containing:

- Customer ID, email, physical address.
- Payment references and order details.
- Tokens/metadata that should not be retained long.
- Sensitive data across multiple schema versions.

Design requirements:

1. Store only fields truly needed for retry/recovery.
2. Apply proper encryption at rest and in transit.
3. Restrict Inbox read access per service/operations team.
4. Avoid logging raw payloads in error logs or traces.
5. Enforce retention and deletion policies compliant with data obligations.
6. Handle copies across backups, archives, DLQs, and snapshots.
7. Prevent replays from resurrecting deleted data.
8. Never use emails/phones/raw user IDs as high-cardinality metric labels.
9. Define who is authorized to redrive side-effecting messages.
10. Audit marker deletions and forced retries.

**Deduplication retention and privacy retention can conflict.** You can retain minimal business operation identities or appropriate hashes/data-minimized keys to preserve long-term idempotency without keeping full sensitive payloads.

## 23. Performance: Does an Inbox Slow Down the Consumer?

An Inbox adds at least one DB operation and unique-index lookup per event. Under heavy load, it can become a bottleneck:

- Unique indexes grow alongside event volume.
- Insert conflicts on hot keys cause contention.
- Oversized tables slow down vacuuming/backups/index maintenance.
- Durable Inboxes storing full JSONB consume significant storage.
- Repeated worker retries generate frequent updates on single rows.
- Multiple messages for the same aggregate contend on business rows.
- Time-based partitioning/purges can degrade deduplication queries if poorly designed.

Conditional optimizations:

1. Match keys and indexes to query patterns; avoid unnecessary indexes.
2. Use `INSERT ... ON CONFLICT` instead of check-then-insert.
3. Keep local transactions short; never hold locks across slow HTTP calls.
4. Partition/archive under retention policies backed by verified replay horizons.
5. Use batch processing **only while preserving atomicity and proper checkpoints**.
6. Bound worker concurrency to database capacity and per-aggregate ordering.
7. Apply backpressure/rate limits to avoid overload.
8. Separate envelope payload from processing metadata when payloads are large.
9. Track processing p95/p99, lock waits, and DB saturation.
10. Never "optimize" by purging markers prematurely at the cost of breaking deduplication.

There is no universal max throughput. A small ledger at 1,000 events/sec and a large ledger at hundreds of thousands of events/sec need different configurations, storage, and partitioning; benchmark against realistic workloads.

## 24. Observability and Alerting

| Metric | Meaning |
|---|---|
| Received message count | Broker message delivery count |
| Unique events applied | Events that actually produced local business effects |
| Duplicate suppressed count | Redeliveries/replays blocked |
| Inbox insert conflict rate | Signal of duplicates or identity errors |
| Inbox backlog size | Durable Inbox records not yet `DONE` |
| Oldest pending age | Longest-waiting unfinished message |
| Worker claim/lease expiry | Detects worker crashes and reclaimed tasks |
| Retry attempts / backoff | Distinguishes transient failures from poison messages |
| Quarantined/DLQ count | Events requiring intervention |
| Handler latency p50/p95/p99 | Local business transaction duration |
| Database lock wait / deadlocks | Contention on unique indexes and domain rows |
| Broker lag / offset commit failures | Consumer distance behind producer |
| Inbox-vs-business mismatch | Marker exists without matching business effect, or vice versa |
| External side-effect duplicate incidents | Severe errors Inbox could not prevent |
| Dedup retention horizon | How long markers still protect |
| Schema mismatch count | Incompatible old/new events |
| Recovery/redrive duration | Incident recovery speed |

Traces/logs can include **`eventId`, `businessOperationId`, `consumerName`, `aggregateId`, `traceId`** while protecting sensitive values; avoid turning them into high-cardinality metric labels. Good alerts do not merely say "Inbox queue is large"—they identify the business capability, backlog age, and stuck message counts by state.

## 25. Tests to Run: Not Just the Happy Path

| Scenario | Simulation method | Expected result |
|---|---|---|
| New event | Broker delivers valid event | One business effect, marker saved |
| Simple duplicate | Deliver same `eventId` twice | Only one business effect |
| Concurrent workers | Two consumers process same ID | Unique constraint lets only one transaction apply |
| Crash before COMMIT | Kill after inserting marker before commit | Marker and business change roll back; redelivery re-processes |
| Crash after COMMIT, before ACK | Kill after DB commit | Broker redelivers; ledger blocks duplicate |
| ACK failure | Simulate broker missing ACK | Redelivery creates no double effect |
| Business update exception | Throw after inbox INSERT | Both marker and domain change roll back |
| Same ID, different payload | Producer sends duplicate `eventId` with different body | Fingerprint mismatch detected, not silently ignored |
| Same operation, different event ID | Send two events for same payment/shipment | Business unique key/idempotency blocks double effect |
| Out-of-order | Send aggregate v3 before v2 | Does not misapply or lose predecessor |
| Missing predecessor | Missing v2 while receiving v3 | Retried/quarantined instead of wrongly marked `DONE` |
| External API timeout | Provider executes yet drops response | Operation status/idempotency blocks duplicate side effects |
| Worker lease expiry | Pause worker past lease | Claim/fencing + idempotency preserve safety |
| Poison message | Permanently invalid event schema | Bounded retries, quarantined/DLQed and monitored |
| Multi-day replay | Replay event past marker TTL | Business safeguards or replay scoping protects |
| Projection rebuild | Build new index with separate namespace | Does not re-trigger notifications/payments |
| Retention cleanup | Purge markers per policy | Does not invalidate published guarantees |
| Consumer rebalance | Partition ownership shifts mid-processing | No early ACK; duplicates blocked |

### 25.1. The Most Valuable Crash Test

~~~text
1. Consumer receives OrderPaid(evt-888).
2. BEGIN transaction.
3. INSERT Inbox(evt-888).
4. INSERT fulfillment_intent(intent-888).
5. COMMIT succeeds.
6. Kill consumer before broker ACK.
7. Restart consumer.
8. Broker redelivers evt-888.
9. Consumer hits Inbox conflict and ACKs.
10. Verify only one intent-888 exists.
~~~

Merely asserting the listener ran twice without throwing does not prove idempotency. Inspect real database state and count resulting records/effects.

### 25.2. Testing ACK Before Commit

Intentionally build a broken test version in a lab: ACK the message, then throw an exception before DB COMMIT. Observe that the broker no longer retries the message normally even though domain state never changed. This demonstrates why choosing the exact ACK point matters.

Never run fault injection in production without safeguards for data and users.

## 26. Complete Architectural Example: `OrderPaid` -> Fulfillment

### 26.1. Sending Side

Order Service receives Payment outcome and updates order state:

~~~text
BEGIN
  UPDATE orders SET status='PAID'
  INSERT order_outbox(
      eventId='evt-123',
      eventType='order.paid.v1',
      payload=...
  )
COMMIT
~~~

The outbox relay publishes **`evt-123`** to the broker. The relay may emit duplicates, yet reuses the same `eventId` per producer contract.

### 26.2. Receiving Side

Fulfillment Consumer processes it:

~~~text
Receive evt-123
   |
BEGIN
  INSERT inbox('fulfillment-order-paid-v1', 'evt-123')
  If duplicate: skip
  If new:
      INSERT fulfillment_intent(
          id='fulfillment:payment-456',
          orderId='ord-123',
          status='PENDING'
      )
      INSERT fulfillment_outbox(
          eventType='fulfillment.requested.v1',
          intentId='fulfillment:payment-456'
      )
COMMIT
   |
ACK
~~~

Fulfillment Dispatcher then calls the shipping system using the stable intent ID. If the provider lacks idempotency, add reconciliation and safe retry policies.

### 26.3. Failure Chain and Outcomes

| Failure point | What remains | On recovery |
|---|---|---|
| Order crashes before COMMIT | No paid order / outbox | Retry business transaction with idempotency |
| Order crashes after COMMIT, before publish | Outbox still holds event | Relay publishes later |
| Relay publishes then crashes before mark sent | Broker may get duplicates | Fulfillment Inbox deduplicates |
| Fulfillment crashes before DB COMMIT | No marker/intent | Broker redelivers for reprocessing |
| Fulfillment crashes after COMMIT, before ACK | Marker + intent exist | Broker redelivers; Inbox skips |
| Fulfillment Dispatcher times out after provider accepted | Intent still needs reconciliation | Never auto-send a new operation with a new key |
| Newer event arrives before dependency | Missing predecessor | Defer/wait or handle per contract |

The goal is not "the network never delivers twice," but that **all redeliveries are absorbed so business state stays right**.

## 27. Anti-Patterns to Avoid

**"Using Kafka consumer groups means no Inbox is needed."** Offsets are not atomic with business DB transactions by default; crashes after commit still trigger redelivery.

**"Check with `SELECT` first, then `INSERT` if absent."** Two workers can both see absent and execute concurrently. Use unique constraints/transactions and business invariants.

**"Keep `eventId` for just 24 hours."** Replays/DLQ redrives 10 days later can re-apply old events. TTL must cover duplicate exposure and business safeguards.

**"Once Inbox is inserted, ACK immediately."** With a processed-message ledger where domain updates have not committed, early ACKs lose effects. With a durable receiver inbox, ACK only after **the Inbox row durably commits** and worker recovery is reliable.

**"Adding `@Transactional` makes two databases and an HTTP API atomic."** Local transactions protect only properly enlisted resources. External APIs do not roll back automatically.

**"Inbox guarantees sending exactly one email."** A DB marker cannot know if the Email Provider accepted a request when the response was lost. Provider idempotency, state tracking, and reconciliation are needed.

**"`eventId` is always unique per business operation."** Two different event IDs can represent the same operation. Independent business keys are needed.

**"Deduplication solves out-of-order events."** Duplicates and ordering are two distinct problems.

**"Any historical event can be replayed."** Side-effecting handlers can re-trigger actions that are no longer valid. Separate projection rebuilds from workflow re-executions.

**"Purge Inbox as fast as possible to save storage."** Can break deduplication within active replay windows.

**"If a worker holds a lease, no other worker can run concurrently."** Pauses/partitions expire leases while the old worker remains alive; fencing/idempotency are required.

## 28. Adopting Inbox in a Legacy System

You do not need to rewrite every consumer in one batch.

### Step 1: Pick a Flow with Clear Consequences

For instance, `OrderPaid -> FulfillmentIntent` or `CustomerRegistered -> WelcomeNotification`. Prioritize flows with real duplicates, identifiable business keys, and operational owners.

### Step 2: Document the Delivery Contract

- Which broker/queue?
- When is the message ACKed / offset committed?
- How are retries and DLQs configured?
- Is Event ID stable across redeliveries/replays?
- Are there concurrent consumers, rebalances, or out-of-order deliveries?

### Step 3: Identify Protected Effects

Specify the business operation ID, invariants, and modified data. When calling external systems outside the DB, design outbox/intents and provider idempotency.

### Step 4: Choose an Inbox Variant

- Short handlers updating only a local DB: **transactional ledger**.
- Need to decouple ingestion from processing, durably buffer payloads, multi-step workflows: **durable receiver inbox**.

### Step 5: Design Schema and Transactions

Add properly scoped unique keys, migrations, indexes, retention, permissions, and metrics. Ensure markers and business state share the transaction when using the ledger variant.

### Step 6: Update ACK Policy

ACK only upon reaching the documented durability milestone. For manual ACKs, verify listener container behavior, concurrency, and actual offset commits.

### Step 7: Failure Testing

Simulate crashes right before/after COMMIT and before ACK; two concurrent workers; duplicate events with different payloads; retries/DLQs; timeouts after external provider acceptance.

### Step 8: Observable Rollout

Monitor duplicate suppression, backlog, handler latency, DB load, DLQs, and business mismatches. Roll out consumer groups incrementally with code/traffic rollback plans—and **never casually wipe ledgers** on rollback.

### Step 9: Write a Runbook

Include how to trace `eventId`, reprocess, repair ledgers, quarantine poison events, reconcile business effects, and who holds redrive authority.

### Step 10: Revisit Retention Using Real Data

Compare broker retention, DLQ durations, archives, replays, and real incidents. Adjust partitioning/retention to honor promised guarantees rather than disk space alone.

## 29. Inbox Contract Document Template

~~~markdown
# Inbox Processing Contract: <consumer-name>

## Purpose
- Event type / producer:
- Protected business effect:
- Consumer owner / on-call:

## Message identity
- eventId / messageId:
- businessOperationId:
- aggregateId / aggregateVersion:
- Does producer keep IDs stable on retry:
- Schema version / compatibility:

## Transaction boundary
- Local DB and Inbox table:
- Unique key:
- Domain tables / outboxes written in same transaction:
- After which step is ACK/offset executed:
- External side effects and idempotency:

## Delivery / ordering
- Broker / consumer group / partition key:
- Delivery semantics:
- Concurrency:
- Ordering/gap policy:
- Retry / backoff / DLQ:
- Manual redrive permissions:

## Retention / replay
- Broker retention:
- Inbox/dedup retention:
- Archive / snapshot:
- Projection rebuild namespace:
- How duplicate external effects are prevented:
- Privacy/deletion policy:

## Observability / recovery
- Metrics and dashboards:
- Tracing fields:
- Poison messages and incident runbook:
- Crash/rebalance tests:
- Reconciliation and cutoffs:
- Review date / owner:
~~~

Keep this template near event contracts and consumer code. Whenever changing ACK behavior, deduplication keys, or reducing retention, update it in the same deployment and run regression tests.

## 30. Applied Exercises

### Exercise 1: Basic Duplicate Handling

A consumer receives **`InventoryReserved(eventId=evt-10, orderId=ord-7)`**. The handler creates a shipment request and ACKs. After creating the shipment request, the consumer crashes before ACK. The broker redelivers `evt-10`.

Tasks:

1. Draw the failure window.
2. Write the required Inbox table and unique key.
3. Define the transaction boundary.
4. Explain where ACK belongs and why.
5. State the additional business constraint needed if the producer emits a new event **`evt-11`** representing the same reservation.

**Hint:** do not block only `evt-10`; recognize the same business **fulfillment intent**.

### Exercise 2: Processed-Message Ledger vs. Durable Receiver Inbox

A consumer receives 50,000 events/minute, and the handler calls a slow API taking several seconds. The engineering team wants to ACK the broker fast to avoid lag, persisting events in PostgreSQL for later processing.

Design:

- Inbox schema including states and leases.
- ACK timing.
- How workers claim work and recover from crashes.
- How to avoid two workers double-processing when leases expire.
- Mechanism preventing duplicate side effects when an external API succeeded yet lost its response.
- Three metrics to detect backlog/risk.

**Hint:** ACKing after durable Inbox persistence is valid under the durable receiver model, yet still requires designing worker retries and post-ACK idempotency.

### Exercise 3: Find Bugs in Java Pseudocode

~~~java
public void onMessage(OrderPaid event) {
    if (!inbox.exists(event.eventId())) {
        emailClient.sendConfirmation(event.orderId());
        inbox.insert(event.eventId());
    }
    ack();
}
~~~

Identify at least six bugs/risks, including:

- Check-then-act race.
- External API outside transaction.
- Email sent without inserting into Inbox.
- ACKing when processing is not durable.
- Missing business operation ID.
- Missing retry/DLQ/reconciliation policy.

Rewrite as a diagram showing durable notification intent + outbox + provider idempotency where supported.

### Exercise 4: Out-of-Order Events

Events for the same order:

~~~text
v1: CREATED
v2: PAID
v3: CANCELLED
~~~

The consumer receives **v3 before v2**. Explain when "keep highest version" works, when waiting for v2 is required, and why an `eventId`-based Inbox cannot answer this question.

### Exercise 5: Retention and Replay

Broker keeps events 30 days; Inbox keeps 7 days; DLQ can redrive after 20 days. Notification consumer sent an email on Day 1. On Day 20, an operator redrives an old event.

Propose:

1. Failure possible if relying only on Inbox.
2. How to choose the deduplication horizon or business notification intent key.
3. How to protect privacy when retaining ledgers long-term.
4. Pre-redrive runbook.
5. Tests to run before altering TTL.

## 31. Pre-Production Checklist

- [ ] Events have stable IDs and business keys where needed.
- [ ] Consumer identity/namespace is defined for the exact scope of effects.
- [ ] DB unique constraints arbitrate concurrency rather than check-then-insert alone.
- [ ] Ledger marker and domain change share one local transaction if using Variant A.
- [ ] If ACKing after durable Inbox persistence, worker recovery/retries are fully designed.
- [ ] ACK/offset never advances past the declared durability point.
- [ ] Crashes before/after COMMIT and before ACK have been tested.
- [ ] Same-ID/different-payload checks exist where needed.
- [ ] Business invariants prevent duplicates across differing `eventId`s.
- [ ] Ordering, aggregate version, and gap policies exist.
- [ ] External side effects use intents/outboxes/idempotency or reconciliation.
- [ ] Worker leases have recovery paths and suitable fencing/idempotency.
- [ ] Retry/DLQ policies separate transient from permanent failures.
- [ ] Never mark `COMPLETED` before the committed effect portion actually applies.
- [ ] Ledger retention aligns with replay/DLQ/archive windows and business guarantees.
- [ ] Projection rebuild plans are isolated from triggering side effects.
- [ ] Sensitive data, backups, and deletions are governed.
- [ ] Metrics track duplicate suppression, backlog, age, mismatches, and incidents.
- [ ] Owners/runbooks exist for manual redrives and reconciliation.
- [ ] DB/index costs and backpressure have been measured under realistic load.

## 32. Key Takeaways

**The Inbox is a durable receipt checkpoint on the receiving side that turns potentially repeated message deliveries into controllable business processing.** With a transactional ledger, the deduplication marker and domain mutation commit in the same local transaction before ACKing the broker. With a durable receiver inbox, the message is persisted and ACKed first, then processed by workers through explicit states and retries.

Inbox **does not** by itself guarantee exactly-once delivery, solve ordering, block two differently ID'd events for the same operation, or atomically guard external HTTP side effects. For reliable event streams, combine **event identity, unique business constraints, Outbox, idempotent consumers, proper checkpoints, retention, DLQs, observability, and reconciliation**. Good design does not attempt to eliminate every duplicate delivery, but ensures **duplicate deliveries never corrupt business outcomes**.

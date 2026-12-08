# Failed Messages, Dead-Letter Queues, and Retry Policies in Microservices Asynchronous Communication

> **Context:** Software Design Architecture → System Architecture → Microservices → Asynchronous Communication.  
> **Goal:** Understand how to detect and classify failures during message processing, design bounded retries, route unprocessable messages to a Dead Letter Queue (DLQ), operate safe redrive workflows, guarantee idempotency, and observe the entire processing lifecycle.

## 1. The Problem: Where Does a Message Go When Processing Fails?

In Microservices architecture, a business action often triggers asynchronous events or commands:

~~~text
Ordering Service
  |
  | OrderSubmitted
  v
Message Broker / Topic
  |
  v
Inventory Consumer
  |
  +--> Inventory Database
  |
  +--> ReservationSucceeded / ReservationRejected
~~~

A consumer may process a message successfully, yet can also encounter situations such as:

- The database is temporarily unavailable, connection pool exhausted, or overloaded.
- An HTTP dependency responds with timeout, 429, or 503.
- The payload is missing required fields, has wrong types, or violates schema compatibility.
- The message matches the schema yet violates a business rule.
- The consumer has a bug and throws an unhandled exception.
- The same message is emitted or redelivered multiple times.
- Side effects were persisted, yet the consumer died before acknowledging (ACK).
- The message expired; processing it today no longer matches the intent emitted three days ago.
- One failing message at the head of a partition/queue stalls every message behind it.

Calling **infinite retry** is insufficient. Retries can amplify load when dependencies are weak, keep a toxic message blocking the stream, trigger retry loops, and cause duplicate side effects.

Conversely, **ACKing immediately on error** loses the message unless a durable failure record exists. **Dumping every failed message into a DLQ** does not fix root causes either: the DLQ grows endlessly while business transactions hang with nobody accountable.

Designs must define **which processing path each error class takes, whether outcomes are durably recorded, how long retries continue, and who decides to reprocess or terminate**.

## 2. Key Components and Terminology

| Term | Meaning | Impact |
|---|---|---|
| **Producer** | Service emitting events/commands to the broker | Needs clear contracts and reliable publishing |
| **Broker** | Infrastructure storing/routing messages | Provides delivery, retention, ack/offset mechanics |
| **Consumer** | Service receiving and processing messages | Must handle errors, duplicates, and concurrency |
| **Message handler** | Logic for a specific message type | Enforces domain invariants accurately |
| **ACK** | Broker-semantic confirmation that a delivery was processed/accepted | Prevents the broker from redelivering that delivery |
| **NACK/Reject** | Signal that delivery could not be processed; behavior varies by broker/config | May requeue, dead-letter, or drop if misconfigured |
| **Retry** | Re-attempting an operation/message after failure | Requires bounds and error classification |
| **Backoff** | Progressively increasing delay between attempts | Dampens retry cascades |
| **Jitter** | Randomized component added to wait times | Prevents synchronized retry bursts |
| **DLQ / DLT** | Dead Letter Queue / Dead Letter Topic holding failed messages for triage | Enables isolation and investigation |
| **Redrive / Replay** | Moving messages from quarantine/logs back into processing | Must control duplicates, ordering, and business side effects |
| **Poison message** | Message that the current consumer repeatedly fails to handle | Caused by data, code, schema, or bugs |
| **Idempotency** | Re-applying the same intent creates no unwanted side effects | Practical necessity under redelivery |
| **Outbox** | Writing publishable events in the same DB transaction as business state | Reduces event-loss window |
| **Inbox / Dedup** | Recording processed or in-progress message identities | Prevents duplicate execution |
| **Visibility timeout / offset** | Broker mechanism managing redelivery or read progress | Must match exact broker semantics |

A DLQ is not one universal protocol: RabbitMQ uses queues and dead-letter exchanges, Amazon SQS uses redrive policies and DLQs, and Apache Kafka typically implements dead-letter or retry topics at the application/framework layer. Never transplant one queue system's ACK/NACK semantics blindly onto another.

## 3. Lifecycle of a Message

A reference diagram:

~~~text
Producer
   |
   | write business state + outbox (when needed)
   v
Broker: Main Queue / Topic
   |
   v
Consumer receives message
   |
   +--> Parse + validate contract
   |
   +--> Deduplicate / check event version
   |
   +--> Execute business operation
   |        |
   |        +--> success --> commit state --> ACK / commit offset
   |
   +--> failure
            |
            v
      Classify failure
            |
            +--> transient --> bounded retry with delay
            |
            +--> permanent --> DLQ / rejection workflow
            |
            +--> unknown outcome --> lookup / reconcile
            |
            +--> exhausted --> DLQ / alert / owner action

DLQ / quarantine
   |
   +--> investigate + repair cause
   |
   +--> controlled redrive / compensate / discard with reason
~~~

This is a logical model—it does not imply every broker provides native retry queues, delayed delivery, or automatic dead-lettering. Many stacks require explicit exchanges/topics, scheduled jobs, or dedicated error handlers.

### Distinguishing Error Handling from Delivery Guarantees

A consumer can:

1. Process successfully and ACK.
2. Fail processing and withhold ACK so the broker redelivers.
3. Durably write the message to retry/DLQ storage and ACK the source delivery.
4. Reject/NACK under the broker's dead-letter policy.
5. Discard an obsolete message when business contracts allow and audit trails record it.

In option 3, safety depends on durable destination writes and broker confirmation. ACKing the source before retry/DLQ publish succeeds risks losing the message. If publish succeeds yet source ACK fails, the message appears in both places; consumers must tolerate duplicates. Systems typically require **at-least-once + idempotency** or matching transactional infrastructure.

## 4. Classify Errors Before Designing Retries

| Error Type | Example | Typically Sensible Handling |
|---|---|---|
| **Transient infrastructure** | DB restart, brief connection timeout | Bounded retry with delay |
| **Rate limit / overload** | HTTP 429, 503, broker throttling | Backoff respecting limits/quotas |
| **Temporary business dependency** | Inventory awaiting synced reference data | Conditional retry with business timeout |
| **Permanent schema/data** | Unparseable JSON, missing required field | Do not fast-retry; quarantine, fix producer/consumer |
| **Permanent business rejection** | Disallowed SKU, order already canceled | Record contract rejection/outcome; usually no retry |
| **Unsupported version** | Consumer cannot parse `eventVersion=99` | Quarantine, upgrade contract or transform |
| **Programming defect** | `NullPointerException` from bug | Quarantine if recurring, alert, deploy fix, then redrive |
| **Unknown side effect** | Payment processed but response lost | Lookup status / idempotency / reconciliation |
| **Expired/stale message** | Expired coupon, reservation past deadline | Check current rules; close/compensate per policy |
| **Poison by resource exhaustion** | Massive payload causing OOM or expensive parse | Quarantine, cap sizes, protect consumer |

**Transient** means likely to recover if waited on, not guaranteed to succeed. **Permanent** means retrying the same payload under identical conditions holds no prospect of success; data, code, versions, or business decisions must change.

Do not classify solely by HTTP status from a dependency: a 404 might be temporary replication lag in a projection, or a permanently non-existent canonical entity. Contracts determine whether to retry or reject.

### Business Rejections Are Not Technical Failures

If Inventory receives `ReserveStock` without enough stock, that may be a valid **`ReservationRejected`** outcome. The consumer should persist the business outcome and ACK the delivery instead of pushing the command to a DLQ as a system failure. If the contract permits waiting briefly for replenishment, transition to a waiting state and retry **per business policy**, rather than throwing exceptions infinitely.

## 5. Designing Envelopes for Investigation and Reprocessing

Messages need enough stable metadata to verify identity, schema, purpose, and lifecycle without relying on UI state or expired logs.

Event envelope example:

~~~json
{
  "messageId": "evt-f68db65f",
  "eventType": "OrderSubmitted",
  "eventVersion": 2,
  "producer": "ordering-service",
  "occurredAt": "2026-11-11T14:00:00Z",
  "aggregateId": "ord-2048",
  "aggregateVersion": 7,
  "correlationId": "journey-18ab",
  "causationId": "cmd-submit-2048",
  "tenantId": "tenant-47",
  "payload": {
    "orderId": "ord-2048",
    "items": [
      {"sku": "book-21", "quantity": 2}
    ]
  }
}
~~~

Field purposes:

- **`messageId`/`eventId`:** unique message identity for deduplication and auditing.
- **`eventType`/`version`:** selects contract and processing logic.
- **`aggregateId`/`version`:** supports ordering checks, state updates, and per-entity idempotency.
- **`correlationId`/`causationId`:** links events to journeys or originating commands.
- **`occurredAt`:** evaluates freshness, TTL, and wait times.
- **`tenantId`:** defines authorization scope; must be validated against trusted sources.
- **`payload`:** minimal business data; omit unnecessary sensitive info.

Never arbitrarily mint a **new `messageId`** when retrying the same event if deduplication relies on the original `messageId`. If creating a wrapped retry delivery, preserve **`originalMessageId`** alongside a separate `retryDeliveryId` if audit logs need it.

### Metadata for Retries

A message routed to retry or DLQ can include:

~~~json
{
  "originalMessageId": "evt-f68db65f",
  "failureId": "fail-809",
  "sourceTopic": "orders.submitted.v2",
  "sourcePartition": 4,
  "sourceOffset": 2917,
  "consumerGroup": "inventory-reservation",
  "firstFailureAt": "2026-11-11T14:01:02Z",
  "lastFailureAt": "2026-11-11T14:03:21Z",
  "attempts": 4,
  "lastErrorCode": "INVENTORY_DB_UNAVAILABLE",
  "nextEligibleAt": "2026-11-11T14:08:21Z",
  "redriveCount": 0,
  "payloadReference": "original-message-preserved"
}
~~~

This is an **illustrative schema**, not an automatic format across all brokers. Kafka offsets do not apply to SQS; RabbitMQ carries different delivery metadata. Fields may live in headers, wrapper bodies, or an application-owned quarantine database.

Crucially: **preserve the original message content** for investigation rather than keeping only the exception string. However, do not dump sensitive payloads into unencrypted or overly permissive logs/DLQs.

## 6. ACK, NACK, Offsets, and Safe Commit Timing

### Foundational Rule

**Confirm a message processed only once the outcome is durably persisted at its target.** An outcome can be a succeeded business state, a valid rejection state, or a confirmed handoff to retry/DLQ storage.

Common mistake:

~~~text
receive message
ACK immediately
run database transaction
database throws exception
--> message is ACKed and business work can be lost
~~~

Safer flow:

~~~text
receive
validate
process in transaction / record durable outcome
commit
ACK / commit offset
~~~

Even then, DB transactions and broker ACKs are usually **not atomic**: DB can commit while the consumer dies before ACK. The broker redelivers, making duplicates normal. Idempotency is mandatory.

### RabbitMQ

RabbitMQ provides consumer acknowledgments and `reject`/`nack` per delivery. Depending on configuration, **`requeue=true`** returns the message to the queue, while `reject`/`nack` with **`requeue=false`** dead-letters if the queue has a DLX configured; without a valid target route, the message risks being dropped.

Do not build tight immediate requeue loops for poison messages. One option is a delayed retry queue with TTL + dead-letter route back to the main queue, or another scheduler; track attempt counts and hop counts carefully to prevent infinite loops.

### Amazon SQS

SQS uses **visibility timeouts**: an in-flight message is temporarily hidden from other consumers. Unless deleted upon completion, it reappears when visibility expires. Issue `DeleteMessage` at the right time and align visibility with processing duration; long tasks may need visibility extensions per policy.

SQS offers **`redrive policy` / `maxReceiveCount`** to move messages to a DLQ after exceeding receive thresholds. Receive counts do not necessarily equal actual business handler completions or end-to-end workflow retries; track separate telemetry.

### Apache Kafka

Kafka uses **offsets and consumer groups**. There is no RabbitMQ-style per-record ACK/NACK. Committing an offset records consumption progress while records stay in Kafka until retention expires. If a failing record is skipped by committing past it without durable retry/DLT persistence, the group can miss processing it.

One strategy is **blocking the partition** until processed, or publishing to a retry/DLT topic and committing progress reliably. Kafka transactions can coordinate consume–produce inside Kafka, yet **do not automatically provide exactly-once with external databases or HTTP providers**.

## 7. Choosing a Retry Model

Three main implementation categories:

| Model | How It Works | Suitable For | Risks |
|---|---|---|---|
| **Immediate in-process retry** | Handler retries quickly within the same delivery | Very brief glitches, few attempts | Blocks thread/partition, retry storms |
| **Delayed broker retry** | Sends message to a delayed queue/topic for redelivery | Retries seconds/minutes later | Must ensure publish succeeds, avoid infinite loops |
| **Scheduled retry store** | Persists failure state and `nextAttemptAt` in DB/job store | Long workflows, complex rules, business waits | Requires operating scheduler and state machine |
| **Manual redrive from DLQ** | Authorized operator/tool selects messages to reprocess | Poison messages or bug fixes | Bulk replay surges, changed current business state |

An architecture may layer them:

~~~text
Main Topic / Queue
    |
    v
Handler
    |
    +--> success ------------------> ACK
    |
    +--> transient, attempt 1 -----> Retry short delay
    |                                  |
    |                                  +--> Main/Retry Consumer
    |
    +--> transient, attempt 2 -----> Retry longer delay
    |
    +--> permanent / exhausted ----> DLQ
                                       |
                                       v
                                 Investigation
                                       |
                            +----------+----------+
                            |                     |
                         Fix + redrive         Compensate/close
~~~

Exactly two retry tiers are not mandatory; policies should match acceptable latency, total message age, system capacity, and business risk.

### Retrying Is Not Always "Return Message to Main Queue"

When multiple messages target the same aggregate, moving a failing message to a retry lane while advancing later messages can invert ordering. For example, `OrderSubmitted` remains unprocessed while a subsequent `OrderCancelled` runs first. Some workflows must **block the partition/key** or enforce sequences/versions to protect correctness.

## 8. Exponential Backoff, Jitter, and Attempt Caps

An illustrative policy:

\[
d_k = \min(d_{\max}, d_0 \times 2^{k-1})
\]

where \(d_0\) is the initial delay, \(d_{\max}\) is the cap, and \(k\) is the retry index. To prevent thousands of consumers from retrying together, add randomized jitter within a valid range.

For instance, **full jitter** picks a random delay in \([0, d_k]\). If you want to avoid near-zero retries, pick a jitter variant with a lower bound. What matters is **implementing an explicit policy and measuring behavior**, not just calling it "exponential."

Illustrative maximum backoff progression:

| Processing Attempt | Delay Before Next Attempt (Cap) |
|---:|---:|
| 1 | Up to 2 seconds |
| 2 | Up to 4 seconds |
| 3 | Up to 8 seconds |
| 4 | Up to 16 seconds |
| 5 | Up to 30 seconds |
| 6 | Move to DLQ / alternate handling |

With jitter, actual delays can be shorter than the cap. Depending on requirements, prolonged outages may warrant minute/hour retry tiers, provided backlog and message age impacts are evaluated.

### Retry Budgets Combine Multiple Limits

A practical policy bounds:

- **`maxAttempts`:** total permitted attempts, explicitly stating whether the initial try is included.
- **`maxElapsedSinceFirstAttempt`:** total elapsed time since the first attempt.
- **`messageExpiresAt` / business deadline:** cutoff after which the action becomes meaningless or unsafe.
- **Per-attempt timeout:** no single attempt may hang forever.
- **`retryable` error set:** only errors classified by contract as recoverable.
- **Retry rate/concurrency budget:** caps retry traffic relative to fresh traffic.
- **`maxRedriveCount`:** number of times a message may leave a DLQ to retry.
- **Circuit-breaker/overload policy:** stop adding load while dependencies remain down.

Even if `maxAttempts` is reached and an earlier defect is fixed, do not blindly redrive every DLQ entry immediately. Evaluate business relevance, current state, and idempotency.

## 9. Classifying Retryable vs. Permanent from Error Codes

Handlers can apply an explicit mapping table:

| Cause | Internal Code | Auto-Retry | Notes |
|---|---|---|---|
| Brief DB timeout | `DB_TIMEOUT` | Yes, bounded | Backoff and circuit breaker |
| DB unique constraint on duplicate event | `DUPLICATE_EVENT` | Usually no | If already succeeded, ACK per idempotency |
| Downstream HTTP 429 | `RATE_LIMITED` | Conditional | Honor `Retry-After` / capacity |
| Downstream HTTP 503 | `DEPENDENCY_UNAVAILABLE` | Conditional | Check business validity deadline |
| Unparseable JSON | `MESSAGE_MALFORMED` | No | Quarantine, inspect producer |
| Unsupported event version | `UNSUPPORTED_EVENT_VERSION` | No | Upgrade consumer or transform safely |
| Order already `CANCELLED` | `ORDER_STATE_CONFLICT` | No or separate flow | Business outcome |
| Insufficient stock | `STOCK_UNAVAILABLE` | Per business policy | May be a valid rejection |
| `NullPointerException` | `HANDLER_BUG` | No infinite fast retries | Alert, fix, redrive |
| Provider timeout after side effect | `OUTCOME_UNKNOWN` | No blind retry | Lookup / reconciliation |
| Message past TTL | `MESSAGE_EXPIRED` | No | Audit / compensate per contract |

This classification reflects **service semantics**, not a universal list across all systems. For instance, a 404 from a read model might be temporary projection lag, whereas a 404 from a canonical entity confirmed absent may be permanent. Never replace domain reasoning with raw HTTP codes alone.

### Error Taxonomy for Messages

Unlike synchronous HTTP responses to clients, message failures can be persisted in internal records or DLQ metadata:

- **`failureCode`:** stable machine-readable code.
- **`failureCategory`:** `TRANSIENT`, `PERMANENT`, `BUSINESS`, `UNKNOWN`, `EXPIRED`.
- **`detectedAt` / `firstSeenAt`:** timestamps.
- **`attempts`, `lastAttemptAt`, `nextEligibleAt`:** retry history.
- **`consumerName`/`version`:** identifies the code version that failed.
- **`originalMessageId`, `correlationId`:** traceability.
- **`diagnosticReference`:** link/ID to logs/traces; never cram huge stack traces into broker headers.
- **`resolutionStatus`:** `OPEN`, `FIX_IN_PROGRESS`, `READY_FOR_REDRIVE`, `REPLAYING`, `RESOLVED`, `CLOSED_WITH_REASON`.

Never mutate the original payload directly during "retries." If schema migration is needed, emit a traceable transformed payload/command recording schema version and transformation reason for auditing.

## 10. Poison Messages and Head-of-Line Blocking Risk

A **poison message** cannot currently succeed under normal redeliveries. It might carry an invalid schema, empty required fields, bad values, or trigger a bug. Yet a message waiting on an external precondition (such as unsynced reference data) can also act "poisonous" temporarily.

When consumers process sequentially per key or partition:

~~~text
partition P:
  event-101 OK
  event-102 FAIL repeatedly
  event-103 WAITING
  event-104 WAITING
~~~

Retrying `event-102` infinitely stalls the entire partition. Moving `event-102` to a DLQ and continuing lets `event-103`/`104` execute without state from `event-102`. This is the **ordering vs. liveness trade-off**.

Options:

1. **Block and alert:** enforce strict ordering for streams that cannot skip events.
2. **Quarantine + continue:** only when downstream enforces version checks, aggregate keys, idempotency, or permits skipping.
3. **In-place repair:** patch handler/config and retry the same event while still valid.
4. **Controlled compensate/skip:** when business confirms the event is obsolete and audits the decision.
5. **Per-aggregate isolation:** prevent one bad key from stalling the whole stream if architecture and broker allow.

Never adopt a blanket rule "skip to DLQ after 3 failures" for financial or mandatory state-mutation events unless a consistency recovery mechanism exists.

## 11. What Is a Dead Letter Queue, and What Is It Not?

A **DLQ** isolates messages that could not be processed by the main pipeline under defined criteria. Goals:

- Preserve evidence for investigation while eliminating hot retry loops.
- Shield main consumer throughput.
- Tie failures to an owner and root cause.
- Enable controlled redrives after fixing data, contracts, or code.
- Provide an audit trail when choosing to skip, compensate, or close business actions.

A DLQ **does not fix errors on its own**. Without ownership, alerts, dashboards, retention, and runbooks, it becomes a "message graveyard."

Nor should a DLQ serve as the sole source of truth for transactions. Business state belongs in the owning service, and critical operations must remain searchable/reconcilable.

### Contents to Retain in a DLQ

Preserve the original message plus:

| Field | Purpose |
|---|---|
| `original topic/queue` | Know where the message came from |
| `message ID/type/version` | Identification and parsing |
| `partition/offset` or delivery metadata | Broker-level investigation |
| `producer/consumer/version` | Spot compatibility bugs |
| `firstFailureAt`/`lastFailureAt` | Track failure age |
| `attempts`/`errorCode` | Understand prior attempts |
| `correlation`/`operation`/`aggregate ID` | Link to business workflows |
| `failure category` | Guide triage path |
| `captured payload/reference` | Redrive without losing content |
| `redriveCount`/`status`/`owner` | Track triage lifecycle |
| `security classification` | Protect sensitive data |

DLQ messages can contain PII, payment details, or secrets. Apply encryption, access control, retention, redaction, and auditing at least as strict as the main queue.

## 12. Designing Safe Routing to a DLQ

A reference model:

~~~text
orders.submitted.main
        |
        v
inventory-reservation-consumer
        |
        +--> processed --> business state + ACK/offset
        |
        +--> retryable error
        |        |
        |        v
        |   inventory.retry.delayed
        |        |
        |        +--> eligible time --> reprocess
        |
        +--> permanent/exhausted
                 |
                 v
        inventory.reservation.dlq
                 |
                 v
          operations dashboard
~~~

Questions to answer:

- Who produces the dead-lettered message: native broker DLX/redrive or consumer application publish?
- If publishing to DLQ fails, does the source message still get redelivered?
- If publish succeeds yet source ACK fails, is duplication handled?
- Can retry queues loop back to the main queue, and do attempt counts increment reliably?
- Is there a circuit breaker when broker/DLQ is unavailable?
- Does the DLQ share a failure domain with the main broker?
- Can messages expire via TTL/retention before investigation?
- Do alerts fire when DLQ depth or oldest age crosses thresholds?

Never ACK the source message merely because an **exception was caught**. Require a durably persisted outcome or safe replay path matching your system's guarantees.

### Shared DLQ vs. Per-Domain DLQ

A centralized DLQ simplifies platform plumbing, yet mixes sensitive data, permissions, and ownership. Per-consumer/domain DLQs clarify accountability:

- `inventory-reservation.dlq` handled by the Inventory team.
- `payment-authorization.dlq` handled by Payments under stricter procedures.
- `notification-email.dlq` can be redriven with lower risk.

Depending on scale, you can share tooling and catalogs while still assigning **who owns** each message and its business outcome.

## 13. Comparing RabbitMQ, SQS, and Kafka on Message Failures

| Aspect | RabbitMQ | Amazon SQS | Apache Kafka |
|---|---|---|---|
| Progress model | Delivery ACK/NACK | `DeleteMessage` and visibility timeout | Consumer group offsets |
| DLQ path | DLX + queue or application publish | DLQ + redrive policy/`maxReceiveCount` | Usually dead-letter/retry topics via app/framework |
| Retry delay | TTL/DLX, delayed exchange plugin, or scheduler | Visibility timeout/delay/scheduler per features | Retry topics, schedulers, or pause/seek per framework |
| Replay | Requeue/publish from DLQ | Redrive/publish from DLQ | Publish from DLT or re-read offsets when appropriate |
| Ordering | Queue/consumer/prefetch dependent | FIFO group constraints; standard gives no strict order | Ordered per partition |
| Duplicates | Expect redeliveries | Standard can duplicate; FIFO still needs idempotency | Replays/rebalances can redeliver |
| Watch-outs | Hot requeues, DLX routing, publisher confirms | Visibility, retention, `maxReceiveCount`, group blocking | Offset commits, partition ordering, DLT is a separate topic |

This is a **conceptual comparison**. Broker settings, versions, managed services, and client libraries alter exact behavior. Never let an abstraction hide differences that affect correctness.

### RabbitMQ: Use `requeue=false` Deliberately

If a queue has a valid dead-letter exchange, `reject`/`nack` without requeue routes messages to the DLX. If no valid target route exists, messages risk being discarded. Configure routes, test failures, and monitor unroutable messages.

When using TTL retry queues looping back to the main queue, prevent infinite loops: maintain stable attempt counters, track age, inspect dead-letter headers, and quarantine past limits.

### SQS: Visibility Is Not a Permanent Lock

Messages reappear when consumers run longer than the visibility timeout. Too long slows crash recovery; too short triggers overlapping duplicate processing. Size timeouts to runtime, extend leases when needed, enforce timeouts/retries, and build idempotency.

In FIFO queues, DLQs/redrives can alter message-group ordering. If order is a business invariant, define blocking, release, or group-level reconciliation policies.

### Kafka: Do Not Assume a Built-In Default DLQ

Kafka retains records in topics until retention expires; consumer frameworks often add dead-letter publishing helpers. Design how producers write to DLTs, how consumers advance offsets, and ensure handoffs never drop records.

Committing an offset only records progress. If DB updates committed yet offsets did not, records reappear after rebalance/crash. Committing offsets before DB writes risks skipping work. For side effects outside Kafka, idempotency and reconciliation remain mandatory.

## 14. Delivery Semantics and Idempotency

Common terms:

- **At-most-once:** can lose messages without active redelivery; unsuitable when business loss is unacceptable.
- **At-least-once:** retries/redeliveries prevent message loss yet allow duplicate processing.
- **Exactly-once:** guaranteed within a tightly defined technical boundary; rarely extends automatically across brokers, databases, and independent HTTP providers.

In practice, many Microservices systems choose **at-least-once delivery + idempotent handlers**. For instance, even if `OrderSubmitted` arrives twice, Inventory creates **one valid reservation**.

### Idempotency by Message ID

One inbox pattern:

~~~sql
CREATE TABLE processed_messages (
    consumer_name VARCHAR(100) NOT NULL,
    message_id VARCHAR(150) NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, message_id)
);
~~~

Within **the same DB transaction**:

1. Check/insert the message ID key under a unique constraint.
2. If already succeeded, treat as duplicate and ACK after verifying policy.
3. If new, apply valid domain mutations.
4. Persist business outcomes and outbox events/domain events if needed.
5. Commit transaction.
6. Afterward, ACK/commit broker progress.

**Important:** Never insert into `processed_messages` and commit separately **before** the business transaction; if the business transaction fails later, redeliveries would falsely look processed. Keep markers and DB side effects in the same transaction, or use an explicit `RECORDED`/`PROCESSING`/`COMPLETED` state machine with recovery.

### Business Idempotency

Different message IDs can still carry **the same business intent** due to producer publish retries or duplicate commands. Therefore, enforce unique business keys—such as reservation per `orderId` and reservation purpose—in addition to message IDs.

Especially for Payments, an HTTP timeout after the request reached the provider cannot be solved solely by a consumer inbox database. You need a **stable provider idempotency key**, transaction status lookup, and reconciliation.

## 15. Transactional Outbox and Inbox

### Producer Dual-Write Problem

If Ordering updates an Order and then publishes an event:

~~~text
DB commit Order=SUBMITTED  --> success
Broker publish event      --> failure
~~~

The service changed state while consumers never saw the event. Reversing the order—publish first, then commit DB—risks emitting events for rolled-back transactions.

**Transactional outbox** persists state and event records in **the same DB transaction**:

~~~text
Ordering transaction:
  UPDATE order state
  INSERT outbox event
  COMMIT

Outbox dispatcher:
  read unpublished event
  publish broker
  mark published
~~~

The dispatcher can publish duplicates if the broker received the event yet the response was lost before marking published. Hence consumers must remain idempotent.

### Consumer-Side Inbox

An inbox tracks processed message/operation IDs to avoid repeating side effects. For a handler updating DB state and emitting a follow-up event:

~~~text
Consumer receives
    |
    v
Begin DB transaction
  - Dedup message ID / business operation ID
  - Validate aggregate state/version
  - Apply state change
  - Insert outgoing event into outbox
  - Record processed marker
Commit
    |
    v
ACK source delivery
~~~

If the source redelivers after DB commit, the unique constraint and processed state let the handler ACK without repeating effects. If the transaction rolls back, the marker rolls back too, allowing safe retries.

Do not conflate outbox/inbox into a promise of "system-wide exactly-once." They close specific DB-broker failure windows rather than automatically governing external payment APIs.

## 16. Handling Duplicates, Out-of-Order, and Missing Events

A consumer cannot ask only "have I seen this event ID?" when ordering matters.

Example:

~~~text
OrderSubmitted (aggregateVersion=7)
OrderCancelled (aggregateVersion=8)
~~~

If version 8 arrives before version 7:

- The consumer must know whether to apply event 8 immediately or wait for event 7.
- Without prerequisite state, it can wait temporarily or request a snapshot/replay.
- When version 7 arrives late, it must never revert status from `CANCELLED` back to `SUBMITTED`.

Strategies:

- Partition/route by `aggregateId` to preserve order where broker supports it.
- Record `aggregateVersion` and apply monotonic / compare-and-set updates.
- Enforce business state machines rejecting backward transitions.
- Detect sequence gaps and fetch missing data from the authoritative source.
- Bound wait-buffer TTLs, alert on gaps, and define recovery for lost events.
- For projections, document eventual consistency and update lag.

**Moving a failed event to DLQ and advancing** can break ordering and corrupt data unless versioning is enforced. DLQ design must consider ordering contracts upfront.

## 17. Risks When Redriving from a DLQ

Redrive puts old messages back into processing. It carries risks because:

- Code changed; the same payload may execute new branches.
- Current data differs from the original point in time.
- Events may have expired, or workflows already compensated.
- Side effects may have already run before the crash or missed ACK.
- Another consumer may have already applied a newer event.
- A surge of redriven load can overwhelm DBs/providers.
- Payloads may require schema transformation.
- Another operator may have already redriven the same message.

Therefore, **never hit "replay all" immediately when dashboards turn red**. Triage and verify first.

### Redrive Governance States

~~~text
NEW_IN_DLQ
  |
  v
TRIAGED
  |
  +--> WAITING_FOR_FIX
  |        |
  |        v
  |   READY_FOR_REDRIVE
  |
  +--> REQUIRES_MANUAL_RECONCILIATION
  |
  +--> CLOSED_WITH_BUSINESS_REASON
  |
  v
REDRIVING
  |
  +--> RESOLVED
  |
  +--> FAILED_AGAIN ---> triage / capped redrive count
~~~

Audit who approved, when, what scope, and based on what evidence. These states belong to an application/operations model rather than being native to every broker.

### Controlled Redrive Procedure

1. **Scope tightly:** by `failureCode`, message type/version, tenant, time range, consumer version, or aggregate.
2. **Identify root cause:** bug, config, provider outage, malformed schema, or obsolete message.
3. **Fix cause:** deploy fix, add mapping, or restore dependency.
4. **Inspect current state:** was the message already applied, did side effects occur, was the operation canceled/expired?
5. **Dry-run when possible:** predict outcomes without side effects; verify schema and authorization.
6. **Canary small batches:** test a small batch in an appropriate environment or guarded production canary.
7. **Rate/concurrency limit:** never slam providers with the entire backlog at once.
8. **Monitor:** successes, duplicates, re-failures, latency, queue lag, and business outcomes.
9. **Halt on bad signals:** rising new errors, ordering issues, or duplicate side effects.
10. **Close the incident:** record reconciliation results, processed messages, obsolete discards, or compensations.

For financial or sensitive transactions, establish approval/review criteria in advance. Never auto-redrive refunds just because an outage ended.

## 18. Edit Payload or Issue a New Message?

Some failures stem from incompatible older payloads. Options:

| Option | When to Use | What Must Be Guaranteed |
|---|---|---|
| **Replay verbatim** | Consumer fixed to understand old contract | Idempotency and valid current state |
| **Transform version** | Published schema migration exists | Transformation rules are versioned/audited |
| **Issue new compensating command** | Old intent can no longer safely run | New command has clear owner, permissions, and idempotency |
| **Close without redrive** | Action is obsolete or resolved out-of-band | Reason, reconciliation, and audit trail |

Never overwrite the original DLQ message directly and lose the raw record. Keep the original payload (or secured reference), transformed version, mapping version, operator, and rationale.

An event is a **fact that happened**, so never "rewrite historical truth" to match present state. If business correction is needed, emit a new adjustment event/command with explicit semantics.

## 19. Message Expiration, TTL, and Business Validity

There are at least three distinct lifetimes:

1. **Broker TTL/retention:** how long a message stays stored in a queue/topic.
2. **Retry deadline:** how long to keep retrying before DLQ/closure.
3. **Business validity:** cutoff after which the intent is no longer valid.

For example, `ReserveStock` may require reserving within 15 minutes; processing it three days later may no longer make business sense. Consumers need `expiresAt` or business deadlines compared against current state.

If a message has expired:

- Do not reserve stock using a stale request.
- Persist `EXPIRED`/`REJECTED` per contract or emit an outcome event.
- If prior side effects occurred, run appropriate compensation/reconciliation.
- Update operation status so users do not wait forever.

Broker TTL does not replace business checks: messages can be delivered before TTL yet processed past the business deadline, or sit in a DLQ longer for investigation.

## 20. Retries, Timeouts, and Uncertain Side Effects

Suppose Payment Service sends a capture command:

~~~text
Consumer receives PaymentRequested
  |
  v
Call payment provider
  |
  +--> Provider captures successfully
  |
  +--> Network response lost
  |
  v
Consumer sees timeout
~~~

At timeout, the outcome is **UNKNOWN**. Retrying with a new payment ID risks double capture.

Handling:

1. Attach a stable business operation ID and idempotency key upfront.
2. Use the same key for provider calls representing the same intent per contract.
3. On timeout → persist `UNKNOWN`/`PENDING_RECONCILIATION`.
4. Query the provider by key/transaction reference if available.
5. Retry only when provider and system semantics guarantee safety.
6. Reconcile and record final outcome, including manual review paths.
7. ACK the source event once recovery state is durably persisted per policy, avoiding blind retry loops over lost responses.

Exact handling can vary across authorization, capture, void, and refund. **A technical "timeout" error is not a terminal business outcome.**

## 21. Which Consumer Outcomes Count as Complete?

Not every consumer failure belongs in a DLQ. Define explicit outcomes:

| Outcome | Example | When Can It Be ACKed? |
|---|---|---|
| **APPLIED** | Inventory reserved successfully | After durable commit |
| **DUPLICATE_ALREADY_APPLIED** | Event ID already processed | After verifying processed record |
| **BUSINESS_REJECTED** | Inventory confirms insufficient stock | After persisting outcome/rejection per contract |
| **DEFERRED** | Handed off to a scheduler-managed workflow | After durable handoff |
| **QUARANTINED** | Unparseable message durably moved to DLQ | Per broker guarantee/routing policy |
| **UNKNOWN_EXTERNAL_OUTCOME** | Payment response lost | After durable reconciliation state saved |
| **UNRECOVERABLE_INTERNAL** | Unhandled bug | Isolated, alerted, redriveable |
| **EXPIRED** | Command past business deadline | After persisting expiration/compensation outcome |

Never ACK merely because a handler caught an exception without a durable outcome. In real brokers, "ACK" corresponds to offset commit or delivery deletion, yet the key question remains: **where was processing responsibility safely transferred?**

## 22. Standardized Per-Service Error-Handling Policy Template

A service policy might be declared as:

~~~yaml
consumer: inventory-reservation
input: orders.submitted
owner: inventory-team
deliveryAssumption: at-least-once
idempotency:
  scope: consumer-name-plus-message-id
  businessKey: order-id-plus-reservation-purpose
retry:
  maxAttemptsIncludingFirst: 5
  initialBackoff: 2s
  maxBackoff: 30s
  jitter: full
  maxElapsedSinceFirstAttempt: 10m
  transientErrorCodes:
    - DB_TIMEOUT
    - DEPENDENCY_UNAVAILABLE
    - RATE_LIMITED
  nonRetryableErrorCodes:
    - MESSAGE_MALFORMED
    - UNSUPPORTED_EVENT_VERSION
    - BUSINESS_RULE_REJECTED
deadLetter:
  destination: inventory-reservation.dlq
  retainOriginalPayload: true
  alertOnNewEntries: true
  owner: inventory-team
redrive:
  requireCurrentStateCheck: true
  canaryBatchSize: 20
  maxRedrives: 2
  rateLimitPerSecond: 5
  recordAudit: true
observability:
  trackAttemptCount: true
  trackMessageAge: true
  trackConsumerLag: true
  trackDlqOldestAge: true
~~~

This is an **illustrative policy template** for application configuration, not YAML directly loadable into every broker or Spring framework. Thresholds must reflect SLOs, load, message business lifetime, and side-effect risks. Messages needing completion within 30 seconds should not share a 10-minute retry policy with non-urgent notifications.

### Standardizing Attempt Counting

"5 attempts" can mean 1 initial attempt + 4 retries, or 5 retries after the initial attempt. Define it explicitly and use one consistent field. When tracking attempts via headers, distinguish:

- Broker redeliveries.
- Actual handler invocations.
- External side-effect calls.
- Committed side effects.
- DLQ redrives under a new recovery campaign.

Inconsistent counting can exhaust budgets prematurely or send messages to DLQs too early.

## 23. Java Example: Handler Outcomes and Error Classification

To avoid mixing business rejections with technical exceptions, standardize outcomes at the application layer.

~~~java
public enum ProcessingOutcome {
    APPLIED,
    ALREADY_APPLIED,
    BUSINESS_REJECTED,
    DEFERRED
}
~~~

Technical exceptions carry explicit categories:

~~~java
public enum FailureCategory {
    TRANSIENT,
    PERMANENT,
    UNKNOWN_OUTCOME
}

public record ProcessingFailure(
        String errorCode,
        FailureCategory category,
        String diagnosticMessage
) {}
~~~

Interface example:

~~~java
public interface MessageProcessor {
    ProcessingOutcome handle(MessageEnvelope envelope)
            throws TransientProcessingException,
                   PermanentProcessingException,
                   UnknownOutcomeException;
}
~~~

`MessageEnvelope` can carry `messageId`, `eventType`, `version`, `occurredAt`, `aggregateId`, `correlationId`, and `payload`. Interface note: exception types and `MessageEnvelope` must be defined in actual code, yet the key takeaway is **modeling business rejections as outcomes**, while categorizing technical failures for retries or alternate paths.

Do not treat every `RuntimeException` as transient and retryable. A `NullPointerException` from a bug will loop endlessly; cap attempts, alert, and preserve the message for fixing.

## 24. Java Example: Retry Decision Algorithm

The Java pseudocode below illustrates policy evaluation; broker acknowledgment, persistent scheduling, and transactions need corresponding adapters.

~~~java
public enum FailureAction {
    RETRY,
    DEAD_LETTER,
    RECONCILE,
    RECORD_REJECTION
}

public record RetryPolicy(
        int maxAttemptsIncludingFirst,
        long maxElapsedMillis,
        long initialDelayMillis,
        long maxDelayMillis
) {}

public record FailureContext(
        FailureCategory category,
        int attemptsIncludingCurrent,
        long elapsedSinceFirstAttemptMillis,
        long remainingBusinessValidityMillis
) {}

public final class FailureDecisionService {
    public FailureAction choose(FailureContext ctx, RetryPolicy policy) {
        if (ctx.category() == FailureCategory.UNKNOWN_OUTCOME) {
            return FailureAction.RECONCILE;
        }

        if (ctx.category() == FailureCategory.PERMANENT) {
            return FailureAction.DEAD_LETTER;
        }

        boolean attemptsRemain =
                ctx.attemptsIncludingCurrent() < policy.maxAttemptsIncludingFirst();

        boolean retryTimeRemains =
                ctx.elapsedSinceFirstAttemptMillis() < policy.maxElapsedMillis();

        boolean businessTimeRemains =
                ctx.remainingBusinessValidityMillis() > 0;

        if (attemptsRemain && retryTimeRemains && businessTimeRemains) {
            return FailureAction.RETRY;
        }
        return FailureAction.DEAD_LETTER;
    }
}
~~~

In production, decisions must also evaluate **planned delay**, overall deadlines, error codes, capacity budgets, circuit breakers, tenant policies, and whether the message still makes business sense. If `remainingBusinessValidityMillis=100 ms` while the next delay is 30 seconds, do not retry. Avoid tests that only assert enums: simulate realistic failures and side effects.

### Backoff with Jitter (Illustrative)

~~~java
import java.util.concurrent.ThreadLocalRandom;

public final class RetryBackoff {
    public static long fullJitterDelayMillis(
            int retryNumber,
            long initialDelayMillis,
            long maxDelayMillis) {

        long cap = initialDelayMillis;

        for (int i = 1; i < retryNumber; i++) {
            if (cap >= maxDelayMillis / 2) {
                cap = maxDelayMillis;
                break;
            }
            cap *= 2;
        }

        cap = Math.min(cap, maxDelayMillis);

        return ThreadLocalRandom.current().nextLong(cap + 1);
    }
}
~~~

This example assumes `initialDelayMillis > 0`, `maxDelayMillis > 0`, and `cap < Long.MAX_VALUE` so `cap + 1` is safe; production code needs input validation and complete overflow protection. In practice, avoid sleeping long durations on broker consumer threads when delayed retry infrastructure exists; hand work off to durable scheduling.

## 25. Consumer Example: ACK Only After Durable Outcome

Broker-neutral structure:

~~~text
onMessage(delivery):
    envelope = parse(delivery)

    if schema invalid:
        durableQuarantine(envelope, reason=INVALID_SCHEMA)
        ack(delivery) only after confirmed quarantine
        return

    if inbox shows already processed:
        ack(delivery)
        return

    try:
        begin transaction
        insert inbox marker with unique consumer+messageId
        apply domain changes
        insert outbox events if necessary
        commit transaction
        ack(delivery)
    catch DomainRejected:
        persist rejection outcome / event (durable)
        ack(delivery)
    catch TransientFailure:
        decision = retry policy
        if retry:
            durableScheduleRetry(original, nextEligibleAt)
        else:
            durableQuarantine(original, EXHAUSTED)
        ack(delivery) only after durable handoff
    catch UnknownExternalOutcome:
        persist reconciliation state
        ack(delivery) only after durable handoff
~~~

**Two key race-condition notes:**

1. If the broker redelivers while one handler is running and the inbox marker has not committed, unique constraints and transaction isolation must prevent concurrent duplicate side effects or serialize via a state machine.
2. If quarantine publish succeeds yet delivery ACK fails, the message appears twice. Inbox/quarantine must support deduplication; never treat ACK as an atomic commit spanning broker and DB.

For handlers with external side effects, do not wrap HTTP calls inside a long DB transaction assuming DB rollback rolls back the provider. Coordinate with durable workflows and idempotency keys.

## 26. Conceptual Spring Boot + RabbitMQ Example

With Spring AMQP, a consumer can use a listener annotation. This is a conceptual responsibility sketch, not full production configuration:

~~~java
@Component
public class OrderSubmittedListener {
    private final ReservationUseCase reservationUseCase;

    public OrderSubmittedListener(ReservationUseCase reservationUseCase) {
        this.reservationUseCase = reservationUseCase;
    }

    @RabbitListener(queues = "orders.submitted")
    public void onMessage(OrderSubmittedEvent event) {
        reservationUseCase.reserveOnce(
                event.messageId(),
                event.orderId(),
                event.items()
        );
    }
}
~~~

When the listener finishes, the container ACKs according to configured mode. On exceptions, error handlers, requeue flags, retry interceptors, and DLXs dictate what happens next. Never assume defaults are identical across versions and container modes.

Verify in application config:

- ACK mode: AUTO vs. MANUAL; when transactions actually commit.
- Default requeue behavior when listeners throw exceptions.
- DLX and dead-letter routing keys point to valid destinations.
- Publisher confirms/returns when the app publishes retry/DLQ messages itself.
- Retry interceptors define `maxAttempts`, backoff, and exhaustion handling.
- Prefetch and concurrent consumers.
- Schema converters/serializers and handling of unparseable payloads.
- Metrics for retries, DLQs, and lag/backlogs.
- Crash experiments right before ACK and after DB commit to verify redeliveries.

When using manual acknowledgment, verify **no ACK before commit**, and no continuous NACK/requeue hot loops. Test dead-letter rejection behavior against your exact broker configuration.

## 27. Conceptual Spring Boot + Kafka Example

In Kafka, consumers read by partition/offset. Conceptual example:

~~~java
@Component
public class InventoryEventConsumer {
    private final InventoryEventHandler handler;

    public InventoryEventConsumer(InventoryEventHandler handler) {
        this.handler = handler;
    }

    @KafkaListener(
        topics = "orders.submitted",
        groupId = "inventory-reservation"
    )
    public void consume(OrderSubmittedEvent event) {
        handler.processIdempotently(event);
    }
}
~~~

To handle errors in Spring Kafka, pick exception/retry/DLT mechanisms matching your **actual library version**, such as listener error handlers and dead-letter publishing. Never assume adding an annotation automatically sends failed messages to a DLQ.

Check:

- Which records count as processed when the handler throws an exception?
- Are offsets committed before or after DLT publish and DB commit?
- Do retries block the partition or route to a retry topic?
- Is ordering per aggregate key preserved?
- How are serializer/deserializer failures handled?
- Can consumer rebalances/crashes create duplicates?
- Does DLT publishing confirm persistence?
- When re-reading from older offsets or DLT, are side effects controlled?

**Kafka exactly-once semantics** within Kafka transactions do not automatically guarantee exactly-once for payment providers, email APIs, or external databases. Design idempotency at every boundary.

## 28. DLQ Runbook Documentation

A good runbook answers **what to do when an alert fires**.

### When a New DLQ Entry Arrives

1. Identify consumer name, source, message type, and owner.
2. Pull `failureCode`, attempts, `firstFailureAt`, `lastFailureAt`, and trace/correlation ID.
3. Check whether it is a systemic surge or a single poison message.
4. Check dependency outages, recent rollouts, schema migrations, or bugs.
5. Assess business impact: how many orders/payments/shipments are waiting?
6. Verify whether the message is still valid and whether side effects may already exist.
7. Choose repair, redrive, compensation, or closure with documented reason.
8. Update the ticket/incident and watch backlog drain.

### When DLQ Grows Rapidly

~~~text
DLQ growth spike
    |
    +--> Is producer emitting incompatible schema?
    |      |
    |      +--> stop/rollback producer deployment if appropriate
    |
    +--> Is a dependency unhealthy?
    |      |
    |      +--> reduce retry pressure, restore dependency
    |
    +--> Is the consumer version buggy?
    |      |
    |      +--> rollback/fix consumer, protect pipeline
    |
    +--> Is this overload?
           |
           +--> scale carefully, add backpressure, rate limit redrive
~~~

Redriving the entire backlog before identifying the root cause will repeat failures at scale. Keep a **redrive pause switch** or tight quota during instability.

### When a Message Returns to DLQ After Redrive

- Compare the previous `failureCode` with the latest one.
- Verify the code fix or data patch actually rolled out.
- Confirm the message still holds business meaning.
- Check whether idempotency/inbox rejected it intentionally.
- Block further redrives at `maxRedriveCount`; escalate to owner.
- If compensation is needed, execute an audited, approved compensating action.

## 29. Observability: Measuring Reprocessing as an Operational Product

Do not monitor only "consumer is up." Track metrics reflecting message age, completion, and business impact.

| Metric | Meaning |
|---|---|
| Messages produced/consumed per second | Traffic volume |
| Consumer backlog/lag | Ability to keep pace with producers |
| Oldest message age | Whether backlog stays within SLO |
| Processing duration | Handler execution time |
| First-attempt success rate | Baseline processing health |
| Retry rate / attempt distribution | Extra load from retries |
| Retry queue depth / oldest age | Work queued for retry |
| DLQ entry rate / depth | Quarantined message rate |
| DLQ oldest unresolved age | Aging incidents |
| Redrive success / failure rate | Effectiveness and risk of replay |
| Duplicate detection rate | Redelivery level and idempotency hits |
| Schema errors by version | Contract drift detection |
| Business rejection rate | Valid domain rejections, separated from bugs |
| Unknown outcome / reconciliation backlog | Operations with uncertain external side effects |
| Completion latency | Time from event to terminal business outcome |
| Outbox publishing lag | Risk of delayed events or stuck dispatchers |

A **consumer completion SLO** might read: "99.9% of valid `OrderSubmitted` events result in Inventory recording `RESERVATION_SUCCEEDED` or `REJECTED` within 60 seconds." Success criteria and denominators must be explicit. Messages sent to DLQ generally do not count as business completions unless the workflow defines them as valid rejections.

### Actionable Alerts

Useful signals:

- DLQ spikes abnormally or receives critical-type entries.
- Oldest unresolved message exceeds business limits.
- Retry attempts climb alongside downstream errors/latency.
- Consumer lag grows continuously under steady traffic.
- Outbox lag or unknown payment backlog breaches SLO.
- Schema errors jump right after a deployment.
- Redrive failure spikes or duplicate side effects appear.

Do not page on-call solely over old triaged DLQ totals closed per policy; conversely, never ignore a single DLQ entry representing a critical financial transaction.

## 30. Logs, Traces, and Correlation Across Async Boundaries

An HTTP trace ends when the producer publishes, while the workflow continues minutes or hours later. Therefore:

- Propagate trace context where infrastructure supports it and threat models allow.
- Log stable `correlationId`, `causationId`, `operationId`, and `messageId`.
- On retries/redrives, start new traces/spans linked back to the original message.
- Include `failureCode`, attempt, consumer, topic/queue, and latency in structured logs.
- Never put raw PII payloads in logs or metric labels.
- Build dashboards linking producer publish → broker lag → consumer attempts → DLQ → redrive → final outcome.

Illustrative log record:

~~~json
{
  "timestamp": "2026-11-11T14:08:00Z",
  "level": "WARN",
  "service": "inventory-service",
  "consumer": "inventory-reservation",
  "messageId": "evt-f68db65f",
  "eventType": "OrderSubmitted",
  "eventVersion": 2,
  "correlationId": "journey-18ab",
  "aggregateId": "ord-2048",
  "attempt": 4,
  "failureCode": "DB_TIMEOUT",
  "failureCategory": "TRANSIENT",
  "action": "DEAD_LETTER",
  "source": "orders.submitted",
  "target": "inventory-reservation.dlq",
  "durationMs": 450
}
~~~

Avoid dumping full stack traces on every retry if it creates log spam; log root causes on initial/terminal failures and aggregate metrics in between. Logs/traces must follow retention and access-control policies.

## 31. Security, Sensitive Data, and Redrive Permissions

DLQs hold copies of production messages—which may include customer info, addresses, financial data, tenant IDs, and internal tokens if producers were poorly designed. Therefore:

- Minimize message payloads; use authorized references where suitable.
- Encrypt at rest and in transit; enforce least-privilege IAM/ACLs.
- Separate permissions for **reading DLQs**, **editing metadata**, **redriving**, and **deleting/closing**.
- Audit actor, scope, timestamp, message count, and redrive results.
- Enforce legal/policy retention and data deletion requirements.
- Never paste raw messages into unprotected tickets, chats, or emails.
- Validate tenant permissions during redrive; never trust an unverified `tenantId` in payload.
- Protect consumers against oversized payloads, zip bombs, deep recursion, and malicious schemas.
- Do not let operators edit payment amounts/accounts directly inside a DLQ UI without dedicated business approval workflows.
- Keep lookup paths to verify prior side effects before replaying.

For data-mutating messages, redrive is a production-changing action. Tooling must preview scope and expected impact, rate-limit execution, and provide kill switches.

## 32. Capacity Calculations During Redrive

Suppose a DLQ backlog holds **50,000 messages**, and consumers average **50 messages/second** steadily during redrive alone. Minimum theoretical drain time:

\[
50{,}000 / 50 = 1{,}000\text{ seconds} \approx 16.7\text{ minutes}.
\]

However, that excludes:

- Newly arriving live messages.
- Duplicates, retries, dependency limits, and idempotency checks.
- Separate DB/provider throughput ceilings.
- Batch sizes, concurrency, partition assignment, and backpressure.
- Per-key business ordering and variable processing times.
- Prioritizing live traffic so SLOs do not degrade.

If a downstream provider allows only 10 extra requests/second for redrive, 50,000 messages require at least roughly **5,000 seconds (83.3 minutes)** under a simplified model. Never spin up hundreds of consumers if downstream cannot handle it.

A sound policy allocates capacity quotas between **new traffic** and **redrive**, watches saturation, ramps batches gradually, and halts if error rates climb. The objective is not "empty the DLQ fastest," but **restoring business correctness safely**.

## 33. Applied Scenarios: `OrderSubmitted → ReserveStock`

An e-commerce platform has Ordering publishing `OrderSubmitted`. Inventory consumer creates reservations. Three failures occur.

### Case A — Inventory DB Unavailable

Message is valid, yet the DB times out. This can be a transient error.

1. Record `DB_TIMEOUT` and correlation ID.
2. Retry with backoff/jitter, `maxAttempts`, and max elapsed time.
3. Never ACK source before durable retry handoff or success.
4. When DB recovers, inbox / unique business key prevents duplicate reservations.
5. If budget exhausts, move message to DLQ and mark operation pending triage.
6. Alert based on reservation completion SLO and DLQ age.

Verification: when broker redelivers after DB commit before ACK, only one reservation exists.

### Case B — Unsupported `eventVersion`

Consumer understands `OrderSubmitted` v2, yet receives v99 with no compatibility rules. Retrying the same code and payload will not fix it.

1. Classify `UNSUPPORTED_EVENT_VERSION`.
2. Preserve original payload and metadata in quarantine/DLQ.
3. Notify producer/consumer owners; inspect rollout / schema registry.
4. Deploy compatible consumer or adapter version.
5. Run small-batch canary redrives while verifying current state.
6. Monitor business completion post-reprocessing.

Verification: original message remains retrievable, unmutated directly, with zero hot retry loops.

### Case C — Order Already `CANCELLED` During Redrive

An `OrderSubmitted` stuck for 20 minutes; meanwhile, the customer canceled the order through a valid workflow. Re-reserving stock on redrive would lock inventory needlessly.

1. Look up current state by `orderId`/`aggregateVersion`.
2. Check whether a reservation exists.
3. Since the order is `CANCELLED`, apply policy: skip with `EXPIRED`/`SUPERSEDED` outcome or compensate prior effects.
4. Do not create a new reservation merely because the old message was schema-valid.
5. Audit and sync workflow status so it does not stay `PENDING` forever.

Verification: redrive neither reactivates the order nor leaves stale stock locked.

### Case D — Payment Response Lost After Capture

`PaymentRequested` is sent to provider; provider captures successfully, yet consumer times out.

1. Persist `PENDING_RECONCILIATION` with stable payment operation key.
2. Query/update result from provider.
3. Do not automatically issue a new capture under a new key.
4. If confirmed succeeded, record `PaymentCaptured` and ACK per durable state.
5. If definitively failed, record `PaymentRejected` or compensate per contract.
6. If still unknown, alert on age and route to reconciliation workflow.

Verification: a single business payment is never captured twice across redelivery or redrive.

## 34. Exercises on Retry Calculation and Error Classification

**Problem:** Notification consumer handles `EmailRequested`. Assumptions:

- Maximum 4 attempts **including the first**.
- Max delays before retry 1/2/3 are 2s, 4s, and 8s respectively (with jitter).
- Email provider returns 503 on the first two tries and succeeds on the third.
- Message is redelivered after DB recorded delivery result but before ACK.

**Question 1:** Is DLQ needed?  
**Hint:** No, if the third attempt succeeds and the result persists durably, the consumer confirms per broker semantics. DLQ applies only when exhausting policy or encountering permanent/unknown failures.

**Question 2:** What is the maximum total wait time before the third attempt (excluding actual attempt execution times)?  
**Hint:** 2 + 4 = **6 seconds** using the illustrative upper bounds; with full jitter actual waits can be shorter. Do not mistake this for total deadline—include actual call durations too.

**Question 3:** If the provider already sent the email yet the response was lost, should we resend?  
**Hint:** Never retry blindly if duplicate emails are unacceptable. Check whether the provider API supports idempotency/message IDs, track state, and follow product policy.

**Question 4:** If the broker redelivers after DB commit, what should the handler do?  
**Hint:** Read the inbox/business delivery key, confirm the recorded outcome, and ACK without triggering new side effects. If the provider lacks idempotency and lookups, document actual guarantee limits and reconciliation.

**Question 5:** What if the payload lacks a valid `recipientAddress`?  
**Hint:** Permanent validation error; quarantine or persist business rejection per contract instead of applying the 503 retry policy.

**Question 6:** What if the queue accumulates 10,000 failed messages during a provider outage?  
**Hint:** Use backoff, circuit breakers, retry rate limits, and alerts; avoid continuous `requeue=true` loops that overheat the system.

## 35. Pre-Deployment Checklist Template

### Message Contracts and Data

- [ ] Messages carry `messageId`/`eventType`/`version`, business key, timestamp, and correlation ID.
- [ ] Producers and consumers agree on schemas, versions, and compatibility policies.
- [ ] Business validity deadlines and expired-message handling are defined.
- [ ] Consumers verify authorization and tenant scope at appropriate boundaries.
- [ ] Payloads are minimal, avoiding unnecessary sensitive data.

### Success and Error Handling

- [ ] Clear outcomes defined for applied, duplicate, business rejection, and unknown.
- [ ] ACK/offset commit only after durable business outcome or durable handoff.
- [ ] Tested crashes between DB commit and ACK to confirm safe duplicate handling.
- [ ] Errors classified into transient, permanent, business, unknown, and expired.
- [ ] Bugs and invalid schemas do not retry infinitely.
- [ ] Retries enforce `maxAttempts`, `maxElapsed`, deadlines, backoff, and jitter.
- [ ] Retries do not amplify load unboundedly when dependencies are overloaded.
- [ ] Consumers enforce appropriate inbox/business idempotency keys.
- [ ] External side effects have lookup/reconciliation on timeouts.
- [ ] Never assume automatic exactly-once across brokers and external providers.

### Retry/DLQ

- [ ] Retry destinations and DLQ routes configured and tested.
- [ ] Durable publish/routing verified before ACKing source messages.
- [ ] Attempt counts and redrive counts remain consistent across hops.
- [ ] `maxAge`/TTL/retention supports investigation needs.
- [ ] Ordering/partition keys protected when moving to retry/DLQ.
- [ ] DLQ has owners, alerts, runbooks, and redrive policies.
- [ ] Redrives inspect current business state and existing side effects.
- [ ] Canary batches, rate limits, stop conditions, and audit trails exist.
- [ ] Never modify original messages without keeping audit trails.

### Operations and Security

- [ ] Metrics cover lag, oldest age, retry rates, DLQ growth, and redrive outcomes.
- [ ] Business completion SLOs exist instead of measuring consumer uptime alone.
- [ ] Traces/logs connect producer → broker → consumer → DLQ → final outcome.
- [ ] DLQs are properly encrypted, access-controlled, and retention-governed.
- [ ] Operators have separated permissions for viewing, redriving, and closing messages.
- [ ] Tested consumer rebalances, visibility timeouts, and broker outages.
- [ ] Rehearsed unparseable messages, poison messages, duplicates, and out-of-order arrivals.
- [ ] Reconciliation/compensation plans exist for critical transactions.

## 36. DLQ Message Investigation Record Template

~~~text
Incident / Ticket:
  ID:
  Owner:
  Severity:
  Created At:

Message:
  Original Message ID:
  Event Type / Version:
  Aggregate ID / Version:
  Correlation ID:
  Producer:
  Consumer / Version:
  Source Queue/Topic:
  Failure Destination:
  First Failure:
  Last Failure:
  Attempts:
  Last Failure Code:
  Last Diagnostic Trace Reference:

Business Impact:
  Expected Operation:
  Current Business State:
  Possible Existing Side Effect:
  Expires At:
  Affected Tenant/Scope (restricted):

Decision:
  Root Cause:
  Remediation:
  Redrive Allowed?:
  Redrive Batch/Rate:
  Idempotency Check:
  Ordering Check:
  Approval/Owner:
  Stop Condition:

Outcome:
  Redriven At:
  Final State:
  Reconciliation Evidence:
  Closed By:
  Closed At:
~~~

This record makes DLQ triage a repeatable recovery process, especially when incidents span multiple on-call shifts or deployments.

## 37. Practical Conclusion

Asynchronous communication decouples processing times and absorbs transient failures, yet introduces **redelivery, duplicates, ordering challenges, lag, and uncertain side-effect states**. A reliable pipeline classifies failures by semantics, bounds retries with backoff, isolates unprocessable messages into owned DLQs, and redrives based on current business state.

Never treat a DLQ as permanent storage for ignored errors; never retry infinitely; never ACK before a durable outcome or handoff; and never assume one message delivery equals exactly one business effect.

With **clear message contracts, outbox/inbox, idempotency, retry budgets, DLQ runbooks, observability, and crash/timeout testing**, teams can recover failed messages while protecting the correctness of the entire Microservices system.
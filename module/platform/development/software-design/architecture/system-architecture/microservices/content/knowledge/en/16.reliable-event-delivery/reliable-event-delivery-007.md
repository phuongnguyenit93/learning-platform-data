# Monitoring Latency, Stuck Records, and Forwarding Failures in Reliable Event Delivery

## Learning Objectives

Asynchronous communication lets an initial request finish before the actual business work completes. An Order Service can write `Order(PENDING)` and a transactional outbox record, return `202 Accepted` to the client, and then have a relay deliver the event to the broker. Inventory Consumer receives the event, performs a reservation, saves the outcome, and emits the next event back to Order. Every step can succeed, slow down, fail, or fall into an unknown state.

Without proper monitoring, the system can look healthy at the API gateway because every request returns 202 rapidly, while thousands of outbox records sit unpublished, consumer lag stretches for hours, certain events retry indefinitely, and users see orders stuck `PENDING` past deadlines. **Reliable event delivery is not just about avoiding lost messages; it is also about detecting delayed work, knowing exactly where it is stuck, having recovery paths, and measuring time to final business outcome.**

This lesson focuses on:

- **Latency/lag:** Time from a business milestone to publishing, delivery, processing, and completion; distinguishing individual segments from end-to-end.
- **Stuck records:** Outboxes, inboxes, messages, consumer offsets, or business operations overdue/making no progress despite not reaching a terminal state.
- **Forwarding failures (relay/forwarding failures):** Failures moving outbox/CDC records to the broker, delivering from broker to consumers, or forwarding to target systems/emitting follow-up events.
- **Recovery reliability:** Bounded retries, idempotency, DLQs, replays, reconciliation, supervision, and runbooks.

After this lesson, learners will be able to:

1. Describe the state chain **business commit -> outbox committed -> relay attempted -> broker acknowledged -> consumer received -> business effect committed -> ACK/offset committed -> workflow completed**.
2. Define and measure **outbox age, publish delay, queue depth, consumer lag, oldest unprocessed age, processing time, and end-to-end completion time** without conflating milestones.
3. Design outbox/inbox status schemas with `attemptCount`, `nextAttemptAt`, `lastError`, lease/lock, `publishedAt`, `correlationId`, and idempotency.
4. Detect stuck records using age thresholds, progress, retries, heartbeats/leases, and counts of operations lingering in intermediate states.
5. Classify transient, permanent, ambiguous outcome, poison message, throttling, serialization/schema, broker unavailable, and dependency outage failures.
6. Use **metrics + structured logs + distributed tracing + audit status** to pinpoint break points.
7. Design alerts based on **SLOs and actionability**, with sustained duration windows, priority-based thresholds, and noise reduction.
8. Execute safe recovery runbooks under at-least-once delivery, avoiding multiplying side effects during replays/retries.
9. Test fault injection: relay crash after broker ACK, consumer commit before ACK, CDC lag, network partitions, backlog bursts, and stuck payments.
10. Write ADRs covering thresholds, observability architecture, and operational procedures for event-driven systems.

**Context:** This lesson belongs to **Reliable Event Delivery** under Software Design / System Architecture / Microservices. Examples use Order–Inventory–Payment and the transactional outbox + broker + consumer model. Table names, topics, events, and numbers below are illustrative, not prescribed verbatim standards.

**Principle:** A message ACKed at the broker or an HTTP 202 response **does not mean business work is complete**. Measure both technical transport and business progress.

---

## 1. The Complete Path of an Event

Consider placing an order and reserving inventory:

~~~mermaid
sequenceDiagram
    participant U as User
    participant O as Order Service
    participant DB as Order DB + Outbox
    participant R as Outbox Relay
    participant B as Broker
    participant I as Inventory Consumer
    participant IDB as Inventory DB
    U->>O: POST /orders
    O->>DB: Transaction: Order PENDING + Outbox ReserveInventory
    DB-->>O: COMMIT OK
    O-->>U: 202 Accepted + orderId
    R->>DB: Claim unpublished record
    DB-->>R: Outbox row
    R->>B: Publish ReserveInventory
    B-->>R: Publish acknowledged
    R->>DB: Mark published
    B->>I: Deliver message
    I->>IDB: Reserve idempotently + commit
    IDB-->>I: Commit OK
    I-->>B: ACK/commit offset
    Note over O,I: InventoryReserved result must reach Order to complete workflow
~~~

Several distinct milestones exist here:

1. Request enters Order.
2. Transaction in Order DB commits, persisting state and outbox.
3. Relay detects the record ready to send.
4. Relay performs a publish attempt.
5. Broker responds with acknowledgment per its durability mechanism and settings.
6. Relay updates outbox state.
7. Message is delivered to/read by consumer.
8. Consumer executes side effects and commits state in its domain.
9. Consumer ACKs/commits offset.
10. Result event is published; owning workflow updates terminal state.

**No single ACK milestone proves all steps 1–10 finished.** Good monitoring needs metrics and semantics for each milestone.

### 1.1. Three Classes of Success

| Class | When does it succeed? | Example |
|---|---|---|
| Acceptance | Request received and persisted per contract | `Order(PENDING)` + outbox commit |
| Transport | Event accepted/read by broker per acknowledgment semantics | Publish confirmed, delivery/offset progressed |
| Business completion | Domain owner committed outcome and workflow reached valid state | Reservation `RESERVED`, Order `CONFIRMED`/`REJECTED` |

If a dashboard tracks only HTTP 202 or broker publish success, it misses what matters most: **when does the user receive the business outcome**.

### 1.2. Three Types of Duration

**Queue time:** From enqueue/commit until a worker starts processing.

**Attempt processing time:** From when a worker starts until it commits the outcome or ends the attempt.

**End-to-end business time:** From command acceptance to final outcome, potentially spanning multiple queues, retries, and compensations.

Avoid using one generic `latency` metric for all three, which misleads alerts and diagnostics.

## 2. Define Timestamps Clearly Before Building Metrics

An event may carry:

~~~json
{
  "eventId": "EVT-501",
  "type": "ReserveInventory",
  "aggregateId": "O-101",
  "correlationId": "CORR-O-101",
  "causationId": "CMD-O-101",
  "occurredAt": "2026-11-11T10:00:00Z",
  "schemaVersion": 1,
  "payload": {
    "orderId": "O-101",
    "sku": "SKU-8",
    "quantity": 2
  }
}
~~~

Event metadata aids correlation, yet you must distinguish:

- **`occurredAt`:** When the business event happened, defined by the owner.
- **`outboxCreatedAt`:** When the outbox row was created in the transaction; may match or differ from `occurredAt`.
- **`committedAt`:** When the transaction became durable, if the system has a reliable recorder.
- **`firstAttemptAt`/`lastAttemptAt`:** When the relay attempted publishing.
- **`brokerAcceptedAt`:** When the broker confirmed publish; may lack a direct field on some platforms.
- **`publishedAt`:** When the relay marked done; not absolute proof the broker has or has not delivered.
- **`deliveredAt`/`receivedAt`:** When the consumer saw the message.
- **`processingStartedAt`:** When the worker entered the business handler.
- **`businessCommittedAt`:** When the side effect committed.
- **`ackedAt`/`offsetCommittedAt`:** When the consumer confirmed progress to the broker.
- **`workflowCompletedAt`:** When Order or workflow owner wrote the terminal state.

A flow may compare timestamps across services whose clocks are not perfectly synchronized. For durations **inside a single process**, prefer a monotonic clock. When comparing timestamps across machines, synchronize clocks, account for skew, and never treat tiny negative durations as negative business latencies. Measure certain metrics at a single consistent clock domain (e.g., broker/server) or record latency histograms directly where observed.

## 3. Latency Metrics Must Be Split by Stage

### 3.1. Outbox Waiting Age

Time elapsed since a row became eligible to publish while it remains pending:

~~~text
outbox_wait_age = now - eligibleAt
~~~

`eligibleAt` may be `createdAt` for normal rows or `nextAttemptAt` for deferred attempts. **Do not lose `originalCreatedAt`**, because continuous retries must not erase proof that an operation has waited too long.

Track:

- oldest unpublished outbox age;
- number of unpublished outbox rows;
- row counts by status: `PENDING`, `IN_PROGRESS`, `RETRY_WAIT`, `FAILED`/`QUARANTINED`;
- rows created/sec vs. rows successfully published/sec.

### 3.2. Commit-to-Publish Latency

~~~text
commit_to_publish = brokerPublishConfirmedAt - businessCommittedAt
~~~

This is a key metric for the outbox relay. It reflects outbox wait time, retry delays, broker availability, and relay speed. Without a reliable `committedAt`, use `outboxCreatedAt` and explicitly document it as an approximation.

### 3.3. Broker-to-Consumer Delay

~~~text
broker_to_consumer = consumerReceivedAt - brokerAcceptedAt
~~~

You can use broker message timestamps, offset lag, queue delivery timestamps, or `receivedAt` depending on the platform. Do not infer duration directly from offset lag when message rates vary; 10,000 messages could mean milliseconds or hours depending on throughput.

### 3.4. Processing Latency

~~~text
processing_attempt_duration = processingFinishedAt - processingStartedAt
~~~

Measure p50/p95/p99 histograms split by outcome: success, business rejection, transient failure. If a message retries 10 times, per-attempt histograms cannot substitute for **total business completion time**.

### 3.5. End-to-End Event Latency

~~~text
event_e2e_latency = businessEffectCommittedAt - originalBusinessEventAt
~~~

For multi-event workflows, add:

~~~text
operation_completion_time = terminalStateAt - operationAcceptedAt
~~~

For instance, in Order–Payment, the time until Inventory processes its event is only part of the time until Order becomes `CONFIRMED`. Business SLOs typically require measuring operation completion, not merely relay p99.

### 3.6. Distinguishing Latency from Lag/Backlog

| Quantity | Meaning | Limitation |
|---|---|---|
| API acceptance latency | Is the request accepted quickly? | Does not guarantee background work runs |
| Outbox depth | How many rows await publishing? | Does not show how old each row is |
| Oldest outbox age | Is any row waiting too long? | A single poison row can keep the metric elevated |
| Publish success rate | How many does the relay send cleanly? | Does not prove consumers processed |
| Broker queue depth | How many messages wait in broker? | May exclude inflight/unacked messages |
| Kafka consumer lag | Offset difference from log end | Not a duration; does not always mean processing completed |
| Oldest unprocessed message age | How old is the longest-unfinished message? | Requires accurate ACK/commit semantics |
| Processing p99 | Is the handler slow? | Excludes queue/retry wait times |
| Stuck operations count | How many non-terminal operations are overdue? | Needs domain deadlines and a state model |
| Completion SLO | Fraction of operations finishing on time | Requires knowing outcomes and cohorts |

**Rule:** Always include at least one metric for **the age of unfinished work**, not only message counts.

## 4. The Backlog Math Problem: Calculation Example

Suppose:

- Producer generates 900 events/sec.
- Relay or consumer completes only 600 events/sec.
- Ideal backlog growth rate: 300 events/sec.

After 5 minutes:

~~~text
backlog_growth = (900 - 600) × 300 = 90,000 events
~~~

If each event averages a 2 KB payload, payload data grows by roughly 180 MB—excluding replication, indexes, metadata, and log storage.

If the producer drops to 200 events/sec while the consumer sustains 600 events/sec:

~~~text
net_drain = 600 - 200 = 400 events/sec
time_to_drain = 90,000 / 400 = 225 seconds (approximate)
~~~

This is a simplified model; DB latency, retries, partition skew, and consumer restarts can lengthen actual drain times.

### 4.1. Why `depth = 0` Is Not Enough

Low queue depth can happen because:

- Consumers read messages yet hold them unacked/inflight;
- Offsets committed too early before business transactions;
- Messages expired via retention/TTL while workflows stayed `PENDING`;
- Relay never published, leaving the broker completely empty;
- Events moved to a DLQ/parking lot rather than the main queue;
- Producer stopped creating events due to an app crash.

Dashboards therefore need visibility across **outbox -> broker -> consumer -> workflow**, not just one topic.

### 4.2. Counting Created, Published, Received, and Completed Events

Counters across services may not match 1:1 due to retries, duplicates, fan-out, and multiple consumer groups. Still, when tagged clearly by **event type, source, destination, and logical operation**, they help spot where progress stalls.

Example:

~~~text
Outbox inserted:             10,000 events
Publish confirmed:           10,020 attempts
Unique events published:     10,000 events
Consumer delivery attempts:  10,030 attempts
Unique events processed:     10,000 events
Workflow terminals:           9,990 operations
Still pending:                   10 operations
~~~

These numbers are illustrative. A 10-operation gap does not automatically mean lost events: they may still be within deadline, awaiting a business step, or needing compensation. What matters is **being able to identify and explain them**.

## 5. Transactional Outbox and Observable States

Outbox avoids the failure window between domain commit and event publish:

~~~text
BEGIN TRANSACTION
  INSERT Order(status = PENDING)
  INSERT Outbox(eventId, type, payload, status = PENDING)
COMMIT
~~~

The relay reads the outbox, publishes to the broker, and updates status. If the relay crashes after publishing yet before marking published, the message may republish. Thus outbox offers **at-least-once-ish transfer per configured guarantees**, not automatic cross-system exactly-once side effects.

### 5.1. Illustrative Outbox Schema

~~~sql
CREATE TABLE outbox_events (
    id                VARCHAR(64) PRIMARY KEY,
    aggregate_id      VARCHAR(64) NOT NULL,
    event_type        VARCHAR(128) NOT NULL,
    schema_version    INT NOT NULL,
    payload_json      TEXT NOT NULL,
    correlation_id    VARCHAR(128),
    status            VARCHAR(32) NOT NULL,
    created_at        TIMESTAMP NOT NULL,
    next_attempt_at   TIMESTAMP NOT NULL,
    last_attempt_at   TIMESTAMP,
    published_at      TIMESTAMP,
    attempt_count     INT NOT NULL DEFAULT 0,
    last_error_code   VARCHAR(64),
    last_error_at     TIMESTAMP,
    lease_owner       VARCHAR(128),
    lease_until       TIMESTAMP,
    updated_at        TIMESTAMP NOT NULL
);
~~~

Columns and types are illustrative; you may also need partition keys, destinations, headers, tenant IDs, priorities, payload references, trace contexts, and lengths matching real storage limits.

### 5.2. State Machine

~~~mermaid
stateDiagram-v2
    [*] --> PENDING: Business transaction commit
    PENDING --> IN_PROGRESS: Relay claim + lease
    IN_PROGRESS --> PUBLISHED: Broker ACK + state update
    IN_PROGRESS --> RETRY_WAIT: Transient failure
    RETRY_WAIT --> IN_PROGRESS: nextAttemptAt reached
    IN_PROGRESS --> QUARANTINED: Permanent failure / policy
    IN_PROGRESS --> PENDING: Lease expired + safe re-claim
    QUARANTINED --> RETRY_WAIT: Authorized repair + replay
    PUBLISHED --> [*]
~~~

Not every system uses all of these states. Still, you must be able to answer:

- When did this record commit?
- Has a relay claimed it, and who holds the lease?
- When was the last publish attempt, and which attempt number?
- Is it waiting in valid backoff per policy, or is it stuck?
- Under what durability conditions did the broker confirm?
- Is there an ambiguous outcome from timing out after the broker may have persisted it?
- Who is authorized to fix, replay, or quarantine?
- When is the record cleaned up, and where is audit evidence stored?

### 5.3. When to Mark Published

If the relay marks `PUBLISHED` **before broker confirmation**, a crash between the two drops the message. If it updates **after broker confirmation**, a crash between the two can cause duplicates. Usually we prioritize avoiding loss by allowing safe re-publishing paired with idempotent consumers.

**`PUBLISHED` proves the relay observed broker confirmation and recorded state**, not that every consumer finished or the workflow reached terminal state.

## 6. Detecting Stuck Outbox Records

Not every unpublished record is stuck. A row may sit in `RETRY_WAIT` under valid backoff. Distinguish **on schedule**, **making progress**, **lease expired**, **past business deadline**, and **unable to recover automatically**.

### 6.1. Suggested Criteria

A row can be suspected stuck when:

- `status=PENDING` and `now - createdAt` exceeds the publish SLO threshold;
- `status=IN_PROGRESS` yet `leaseUntil` is in the past;
- `attemptCount` exceeds threshold and `lastAttemptAt` is too old;
- `status=RETRY_WAIT` yet `now > nextAttemptAt + scheduling tolerance` with no new attempt;
- zero relay progress over a long window while outbox depth climbs;
- event was published, yet consumer business effect has not happened on time;
- correlated operation stays `PENDING` even after deadlines expired;
- record repeats multiple retries with the same unrecoverable error.

### 6.2. Example Detection Query

~~~sql
SELECT id, event_type, aggregate_id, status,
       created_at, next_attempt_at, attempt_count,
       last_error_code, lease_owner, lease_until
FROM outbox_events
WHERE
      (status = 'PENDING'
       AND created_at < :publish_slo_cutoff)
   OR (status = 'IN_PROGRESS'
       AND lease_until < :now)
   OR (status = 'RETRY_WAIT'
       AND next_attempt_at < :overdue_cutoff)
ORDER BY created_at ASC
LIMIT 100;
~~~

Illustrative example, not a universally portable SQL query. Appropriate indexes and scan-rate limits are needed so monitoring never overloads the DB. Notably, a `RETRY_WAIT` row whose `nextAttemptAt` has not arrived is **not automatically stuck**, even if `createdAt` is old; business SLOs may still warrant alerting if deadlines pass.

### 6.3. Querying by Status and Age

~~~sql
SELECT status, COUNT(*) AS count_rows
FROM outbox_events
GROUP BY status;
~~~

~~~sql
SELECT MIN(created_at) AS oldest_pending_created_at
FROM outbox_events
WHERE status IN ('PENDING', 'RETRY_WAIT', 'IN_PROGRESS');
~~~

To measure **oldest age** accurately without expensive full table scans, consider dedicated indexes or time-bucketed aggregates. Never turn a heavy monitoring query into the reason the relay slows down.

### 6.4. Leases and Zombie Workers

Multiple relay instances can claim from the same source. If worker A holds a lease and stalls long enough for it to expire, worker B reclaims it. Worker A may later wake up and publish too; the system can emit duplicates.

Use:

- Lease timeouts sized to processing duration;
- Heartbeats/renewals if needed;
- Transactional lock/row claims plus fencing tokens/versions when protecting updates;
- Conditional status updates checking owner/version;
- Stable `eventId`s and idempotent consumers;
- Controlled shutdown/drain handling.

Leases block concurrent workers under normal conditions, yet do not prove exactly-once delivery. After a timeout, publish status can be ambiguous.

## 7. Forwarding Failures: Outbox -> Broker

### 7.1. Error Classification

| Failure | Example | Suggested handling |
|---|---|---|
| Network/connect timeout | Broker unreachable | Backoff + jitter, retry budget, observe |
| Broker unavailable | Cluster lost quorum or leader | Back off rapid sends, bounded retries, alert |
| Broker throttling | Quota/overload, slow-down response | Respect quotas, reduce publish rate |
| Authorization failure | Expired credentials, wrong topic ACL | Alert on config/security, never hot-retry infinitely |
| Unknown destination | Missing topic/exchange | Quarantine or fix route, check configuration |
| Serialization failure | Payload/schema cannot encode | Quarantine, fix data/schema, replay |
| Oversized payload | Exceeds message size limit | Fix contract/payload, do not retry fruitlessly |
| Invalid partition key | Routing key violates contract | Fix mapping and verify ordering |
| Publish ACK timeout | Broker may or may not have stored it | Ambiguous outcome, retry with stable `eventId` |
| State update failure | Publish succeeded, DB mark failed | May publish duplicate, deduplicate downstream |
| CDC connector lag | Log/offset reading slow or stalled | Track connector offsets, checkpoints, retention |
| Outbox DB unavailable | Relay cannot read/claim | Check DB health, never fake published marks |

### 7.2. Do Not Retry Every Error Identically

Brief network glitches recover; bad schemas repeat forever unless data is fixed. Apply retry policies by error class with hard bounds:

- transient: exponential backoff + jitter;
- throttled: honor `Retry-After` or quota policies;
- ambiguous: stable `eventId`, status lookup where supported;
- permanent: quarantine/DLQ as appropriate, alert owner;
- security: fix credentials/ACLs, never loosen permissions carelessly;
- business deadline expired: handle via state machine and reconciliation.

### 7.3. Broker ACK Does Not Universally Mean "Durably Persisted"

Confirmation guarantees depend on broker technology, replication/acks/durability configuration, and failure modes. If the producer merely confirms socket writes or receives a weak acknowledgment, messages can still vanish in crashes. Monitoring must know what `publishConfirmed` actually means in your environment.

### 7.4. Publisher Retries Can Multiply Load

If the broker slows down and every relay worker retries immediately without backoff, a flood of events hits simultaneously upon broker recovery. Cap outbound concurrency, batch sizes, retry budgets, ramp-up speed, and global rates. A broker coming back online does not mean it can absorb an entire drained backlog in one second.

## 8. CDC Relays: Additional Measurement Points

Transactional outboxes can be published via polling relays or Change Data Capture (CDC). With CDC, a connector reads the database log and forwards events to the broker.

~~~mermaid
flowchart LR
    DB[("Domain DB + Outbox")] --> LOG["Transaction Log / CDC"]
    LOG --> CON["CDC Connector"]
    CON --> B[("Event Broker")]
    B --> C["Consumers"]
~~~

Additional metrics to monitor:

- Database log position/LSN or equivalent source checkpoint;
- Connector source offset;
- Time from DB commit until connector reads the change;
- Time connector holds records before publishing;
- Connector status (`RUNNING`/`PAUSED`/`FAILED`);
- Task restarts and parsing/schema errors;
- Whether log retention has enough headroom for the connector to catch up;
- Snapshot/backfill progress;
- Destination topic write errors;
- CDC event ordering and partitioning;
- Whether required changes could be skipped on connector restarts or schema evolution.

**A CDC connector in `RUNNING` state does not prove it is making progress.** A connector can stay alive without advancing its source offset—stuck on a poison record or broken topic permissions. Measure **last successful record/offset/time** and oldest unprocessed age.

### 8.1. Do Not Infer Liveness from Heartbeats Alone

Regular heartbeats prove the process/connection is alive, yet if the production change log has entries while the source offset stands still, the pipeline is stuck. Combine:

- Is connector alive?
- Is source producing data?
- Is connector consuming/advancing?
- Is destination receiving/acknowledging?
- Is downstream consumer processing?

If the source genuinely produces no events, "0 throughput" is normal. Alerts must account for arrival rates and expected workload patterns.

## 9. Broker -> Consumer: Queue Depth, Lag, Offsets, and ACKs

### 9.1. Push-Style Queues

A queue can track:

- ready messages awaiting delivery;
- unacked/inflight messages delivered yet unacknowledged;
- redelivery counts;
- consumer counts;
- oldest ready age;
- dead-letter counts;
- delivery rate and ack rate.

If ready depth is low while unacked is high, workers may be holding too many messages or processing slowly. Never assume the queue is drained.

### 9.2. Log-Based Brokers Like Kafka

Monitor:

- log-end offset and consumer committed offset per partition/group;
- consumer lag per partition;
- log-end growth rate vs. commit rate;
- duration since consumer last polled or committed;
- rebalances and assignment changes;
- consumer processing/commit errors;
- message event-time age or processing-time delay;
- hot partitions / poison records;
- retention and consumer catch-up headroom.

**Offset lag is not time.** Five thousand records could be 0.5 seconds at 10,000/s or hours on a sparse stream. Use age metrics or rate-conditioned estimates.

### 9.3. ACK / Offset Commit Semantics

If a consumer ACKs/commits offsets **before** business commit, crashing after ACK drops work. If it commits domain state **before** ACK, crashing between steps triggers redelivery; idempotency is required.

An ideal sequence:

~~~text
Receive message
  → Validate contract
  → Check duplicate / operation state
  → Commit domain effect + processed marker (+ outbox)
  → ACK/commit offset
~~~

Not every broker supports an atomic transaction spanning an external DB. Accept redeliveries and design tolerant handlers.

### 9.4. One Poison Message Can Stall a Partition

When a consumer must process partition records in order, an event with malformed schema or an unhandled exception can block every record behind it.

Options to weigh:

- Bounded retries for transient failures;
- Quarantine/DLQ for permanent errors;
- Never "skip and move on" when sequencing and domain invariants require processing that record;
- Ensure failed events still have a business owner, audit trail, and recovery plan;
- Support safe replay after bug fixes without breaking idempotency.

No single rule fits every event type: analytics may accept dropping an event per policy; `PaymentCaptured` usually cannot.

## 10. Stuck Records at Consumers and Workflows

An event can leave the outbox and get delivered by the broker, yet the business operation still stalls.

Example:

~~~text
Order PENDING
  → InventoryReserved
  → PaymentCommand queued
  → Payment provider already charged
  → Payment consumer timed out before saving outcome
  → Order remains PAYMENT_PENDING
~~~

This is a **stuck business operation** even if broker queue depth is 0 or the message was mistakenly ACKed. To detect it, the workflow owner must persist state and transition timestamps.

### 10.1. Business State with `updatedAt` and Deadlines

~~~text
ORDER_PENDING:
    acceptedAt
    lastTransitionAt
    expectedNextEvent
    deadlineAt
    retryPolicyReference
    correlationId
    lastKnownOutcome
~~~

Build a scanner or workflow monitor:

~~~text
find operations where
  state not in TERMINAL_STATES
  and now > stateDeadlineAt
~~~

Terminal states might be `CONFIRMED`, `REJECTED`, `CANCELLED`, `FAILED_CLOSED` per contract. A `REVIEW_REQUIRED` state may remain non-terminal if human intervention is needed. **"Overdue" does not automatically mean "definitely failed"** when an uncertain external side effect occurred.

### 10.2. Designing a Recovery State Machine

~~~mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> PROCESSING
    PROCESSING --> COMPLETED: Domain outcome committed
    PROCESSING --> RETRY_WAIT: Transient failure
    RETRY_WAIT --> PROCESSING: Retry due
    PROCESSING --> REVIEW_REQUIRED: Ambiguous outcome
    REVIEW_REQUIRED --> COMPLETED: Reconciled success
    REVIEW_REQUIRED --> FAILED: Reconciled failure
    PROCESSING --> COMPENSATING: Business rollback needed
    COMPENSATING --> CANCELLED: Compensation complete
    COMPENSATING --> REVIEW_REQUIRED: Compensation uncertain
~~~

Never transition `REVIEW_REQUIRED` to `FAILED` merely because a timer expired if the payment provider might have charged. Query by stable `operationId`/idempotency key or reconcile outcomes.

### 10.3. Stuck Detection Must Know Work Types

- Notifications can lag minutes without blocking `OrderConfirmed`;
- Inventory reservations need results before reservation expiry;
- Payments must prevent duplicate charges;
- Audit events must not be lost per policy;
- Export reports can legitimately take tens of minutes;
- Telemetry may allow sampling/dropping.

A blanket threshold of "every message over 30 seconds is stuck" causes false positives. Set SLOs by event type, destination, priority, and business deadline.

## 11. Metrics to Emit from Producers / Outbox / Relays

### 11.1. Counters

Suggested logical names:

~~~text
outbox_events_created_total
outbox_publish_attempts_total{outcome=success|failure}
outbox_publish_confirmed_total
outbox_state_transitions_total{from,to}
outbox_retry_scheduled_total{reason}
outbox_quarantined_total{reason}
relay_errors_total{class}
relay_claim_conflicts_total
relay_lease_expirations_total
~~~

Example labels should hold **service, eventType, destination, errorClass, outcome** with bounded value sets. Never put `eventId`, `orderId`, `correlationId`, `userId`, or arbitrary exception strings as metric labels because of high cardinality.

### 11.2. Gauges

~~~text
outbox_pending_records
outbox_retry_wait_records
outbox_in_progress_records
outbox_quarantined_records
outbox_oldest_pending_age_seconds
outbox_overdue_records
relay_active_workers
relay_last_success_age_seconds
relay_last_progress_age_seconds
~~~

Interpret `last-success` age relative to arrivals: if no events arrive for hours, zero publish successes is normal. A synthetic heartbeat event can test continuous pipelines, provided it travels **the exact same data path** to genuinely validate end-to-end flow.

### 11.3. Histograms

~~~text
outbox_commit_to_publish_seconds
relay_publish_attempt_seconds
broker_publish_ack_seconds
outbox_claim_wait_seconds
relay_retry_delay_seconds
~~~

Measure latency distributions against proper SLOs. A p99 measured only across already-published events hides events **that never published at all**. Pair histograms with oldest pending age and overdue counts.

### 11.4. Using `createdAt` Instead of `requestId` for Age

To compute oldest age, use a reasonably reliable timestamp source. Record `createdAt` works well using DB time, accounting for clock drift between the DB and monitoring process. You can compute SQL age in the DB and export it as a gauge to minimize drift.

## 12. Broker and Consumer Metrics

Suggestions:

~~~text
broker_messages_published_total
broker_publish_failures_total
broker_queue_ready_messages
broker_queue_unacked_messages
broker_oldest_unprocessed_age_seconds
consumer_lag_records{topic,partition,group}
consumer_received_total
consumer_processing_attempts_total{outcome}
consumer_processed_unique_total
consumer_retries_total{reason}
consumer_dlq_total{reason}
consumer_processing_duration_seconds
consumer_queue_wait_seconds
consumer_last_progress_age_seconds
consumer_ack_failures_total
consumer_rebalances_total
~~~

**Note:** Exact metric names, availability, and definitions depend on the broker/client. Kafka consumer lag is usually record/offset-based; RabbitMQ ready/unacked reflect queue state; cloud queues report approximate counts and age metrics. Do not treat them as strictly interchangeable.

### 12.1. Measure Processed Success, Not Only Poll Rate

A consumer polling 1,000 records/s while durably finishing only 100 records/s builds an **in-process** backlog or ACKs wrongly. What matters is unique logical operations durably committed/sec and the age of unfinished work.

### 12.2. Throughput and Attempt Counts Differ

At-least-once delivery creates duplicates. If each event retries 5 times, attempts/sec rises while completed events/sec stalls. Track unique `eventId`/`operationId` (in logs/stores; aggregate metrics), duplicate detection rates, and retry amplification.

### 12.3. Partition Skew

Aggregate consumer lag can look moderate while one specific partition lags heavily due to a hot key, poison record, or stalled worker. Dashboards need operational breakdowns by partition/consumer group, not only totals.

## 13. Tracing Across Async Boundaries

Synchronous distributed traces link easily via HTTP headers. For async flows:

~~~mermaid
flowchart LR
    A["POST /orders\ntrace A"] --> B["Order DB commit"]
    B --> C["Outbox Relay\ntrace/span B"]
    C --> D["Broker"]
    D --> E["Inventory Handler\ntrace/span C"]
    E --> F["Inventory DB commit"]
    F --> G["InventoryReserved event"]
    G --> H["Order workflow transition"]
~~~

Traces may need **context propagation**, span links, or correlation attributes to connect flows spanning seconds, minutes, or process restarts.

### 13.1. Identifiers to Distinguish

- **`traceId`:** Links spans in the tracing system.
- **`spanId`:** Identifies a single operation within a trace.
- **`correlationId`:** Links activities across the same business workflow.
- **`causationId`:** Points to the command/event that triggered the current message.
- **`eventId`/`messageId`:** Message identity for deduplication/auditing.
- **`operationId`/`orderId`:** Stable business identity.
- **`attemptNumber`:** Publish/process attempt number.
- **`destination`/`topic`/`partition`:** Transport routing context.
- **`schemaVersion`:** Aids compatibility diagnostics.

Do not default `orderId` as `traceId`; the two identifiers have different lifecycles, data permissions, and semantics. Link them via controlled attributes.

### 13.2. Why Trace Sampling Can Hide Rare Failures

If you sample only 1% of traces randomly, a rare stuck event may lack a complete trace. Combine:

- Always-on aggregated metrics;
- Structured logs with `correlationId`;
- Tail-based sampling retaining error/slow traces where supported;
- Durable operation/outbox statuses for investigation;
- Audit records for sensitive workflows.

Never rely on tracing as the sole source of truth for business completion; traces can be dropped, have short retention, or miss async span links.

### 13.3. Structured Log Example

~~~text
timestamp=2026-11-11T10:01:00Z
service=order-outbox-relay
eventId=EVT-501
correlationId=CORR-O-101
operationId=O-101
stage=broker_publish
attempt=3
destination=inventory.commands
outcome=FAILED
errorClass=BROKER_TIMEOUT
retryAt=2026-11-11T10:01:30Z
durationMs=850
~~~

Log enough to trace, yet exclude access tokens, sensitive payment/customer details, connection secrets, and unneeded data. `eventId`/`correlationId` belong in logs, not as metric labels.

## 14. Designing Pipeline-Oriented Dashboards

A good dashboard tells the story of "where data is getting stuck."

### Core Panels

| Panel | Key metrics | Question |
|---|---|---|
| Ingress | Business accepted/s | How many operations are entering? |
| Outbox | Created/s vs. confirmed published/s | Is the relay keeping up? |
| Outbox age | Oldest pending + p95 commit-to-publish | How long do events wait? |
| Relay | Attempts, successes, error classes, lease expirations | Where do forwarding errors come from? |
| Broker | Queue depth/lag, oldest message age, storage | Is the broker accumulating or bottlenecked? |
| Consumer | Unique processed/s, processing p99, in-flight | Are consumers genuinely finishing? |
| Retry/DLQ | Retries, quarantined, DLQ age | Are messages failing to self-recover? |
| Workflow | Stuck operations, completion SLO | Do users get results on time? |
| Dependencies | DB latency, 429s, network/TLS failures | Where is the bottleneck? |
| Recovery | Backlog drain rate, reconciliation count | Is the system recovering after outages? |

### 14.1. Every Panel Should Have a Time Dimension

An instantaneous `depth=1,000` is unclear—normal or overloaded? Rising from 0 to 1,000 and dropping quickly may be a healthy burst. Holding steady at 1,000 while oldest age climbs 20 minutes means the pipeline is likely stalled. Plot **arrival vs. completion** trends, age, and last progress.

### 14.2. Business Criticality

Split dashboards/alerts by event class:

- Payment/Inventory commands;
- Order state transitions;
- Notifications;
- Analytics;
- Search projections;
- Audit/security events.

Priorities and deadlines differ. Never let millions of telemetry events drown out 10 uncertain payment operations.

### 14.3. Avoid Alerting Blindness from Missing Metrics

When an exporter disconnects, metrics can vanish and dashboards look like zero. Monitor **metric availability, scraper/up status, heartbeats, and last sample timestamps**. "0 pending" from missing data does not prove a pipeline drained.

## 15. Setting SLOs for Event Delivery

A strong SLO names clear targets and deadlines:

~~~text
SLO A:
99.9% of ReserveInventory outbox events are confirmed by the broker
within 10 seconds of commit, measured across the committed event cohort.

SLO B:
99.5% of ReserveInventory commands are processed by Inventory
within 30 seconds of Order accepting the request.

SLO C:
99.0% of Orders reach a terminal business state
within 2 minutes of acceptance, excluding workflows with published exceptions.
~~~

Numbers are illustrative. Measure baselines and align with business requirements instead of picking arbitrarily.

### 15.1. Numerator and Denominator

If you measure histograms solely over **already-published** events, permanently stuck events never enter the sample, inflating p99 artificially.

Define by **created/accepted cohort**:

~~~text
good = events published within deadline
eligible = events committed long enough ago to evaluate the deadline
SLO = good / eligible
~~~

Similarly, completion SLOs must include all operations old enough to be evaluated, including ones still `PENDING`.

### 15.2. SLO-Based Alert Thresholds

Combine:

- **Fast burn:** High SLO violation rate in a short window;
- **Slow burn:** Sustained cumulative violations;
- **Oldest pending age:** Records exceeding deadlines;
- **Stuck operations count:** High-value operations stalled;
- **Complete outage:** Event creation keeps rising while publish/processing stalls.

A good alert triggers a clear action: throttle intake, check relay, open DLQ runbook, reconcile Payment, or roll back config.

### 15.3. Hysteresis and Sustained Windows

If queue age oscillates around a threshold, alerting every minute and self-resolving causes alert fatigue. Require threshold breaches for e.g. 5 minutes, separate warning/critical by age and growth rate, and add hysteresis so alerts clear only after backlogs drop steadily. For high-value payment workflows, single overdue critical operations may still warrant immediate alerts.

### 15.4. One Alert Must Not Mask Another Failure

Do not alert only on `depth > 1000`. A single poison message stuck for 2 hours has `depth=1` yet still needs attention. Use separate **oldest age** and **per-operation deadline** conditions.

## 16. Common Relay Failures and Symptoms

### 16.1. Broker Outage

**Symptoms:** Outbox pending climbs, oldest age climbs, publish failures and attempts spike; broker connections fail.

**Response:** Verify broker health and quotas, shed producer admissions if completion SLOs are threatened, back off relay to avoid retry storms. Once the broker recovers, drain backlog gradually and monitor deduplication.

### 16.2. Wrong Topic / ACL

**Symptoms:** Spikes in authorization/unknown-topic errors, often right after a deploy/config change; zero publish confirmations despite working network.

**Response:** Diff config versions, principal permissions, destination mappings, and schemas; roll back or fix. Never grant wildcard permissions across all topics just to silence errors.

### 16.3. An Unserializable Event

**Symptoms:** One ID/event type climbs steadily in attempts with the exact same error while other events publish cleanly.

**Response:** Quarantine the event, record `lastErrorClass`, keep payload safe, verify `schemaVersion`; fix producer/serializer or migrate; replay under control. Never delete the outbox row to "bring pending to 0."

### 16.4. Relay Loses Lease

**Symptoms:** `IN_PROGRESS` rows have `leaseUntil` in the past, worker heartbeats stopped, some rows claimed repeatedly.

**Response:** Inspect process/DB locks, lease TTLs, worker pauses, and concurrency. Re-claim conditionally, accepting duplicate publish risk; ensure consumer idempotency.

### 16.5. Publish Succeeds Yet Marking Published Fails

**Symptoms:** Broker holds the message while outbox remains `PENDING`/`IN_PROGRESS` and may retry.

**Response:** Never assume the message was not sent. Relay can retry using the same `eventId`; consumer deduplicates. If the broker supports keyed lookup, inspect it—without turning it into a cross-system transaction.

### 16.6. CDC Connector Stalled

**Symptoms:** Source DB keeps committing outbox rows yet connector offset stops advancing; outbox age climbs; connector might still report `RUNNING`.

**Response:** Check snapshot/CDC task status, source log retention, permissions, schema changes, destination errors, retries. Never blindly reset offsets, which skips records or causes unexpected replays.

### 16.7. Consumer Lag Due to Downstream DB

**Symptoms:** Broker publishing is steady while lag and oldest message age climb; processing p99 rises; DB locks/pools saturate.

**Response:** Reduce concurrency if contending, optimize transactions/indexes, check hot keys, rate-limit producers if needed; do not blindly scale consumers into an already saturated DB.

### 16.8. DLQ Accumulation

**Symptoms:** Main queue appears clear while DLQ count/oldest age grows; business operations remain `PENDING`.

**Response:** Group by `errorClass`/`schemaVersion`, assign owner, fix root cause, replay idempotently within quotas, reconcile state. DLQ does not mean "handled."

## 17. Retries, DLQs, and Parking Lots

Messages can fail transiently from DB timeouts, permanently from incompatible schemas, or ambiguously from external side effects. Retry policies must follow error class.

### 17.1. Bounded Retries

~~~text
attempt 1: immediately when eligible
attempt 2: after 1 second + jitter
attempt 3: after 5 seconds + jitter
attempt 4: after 30 seconds + jitter
attempt 5: after 2 minutes + jitter
thereafter: quarantine/reconcile per contract
~~~

Durations are illustrative. Define `maxAttempts`, maximum elapsed time, business deadlines, and retry budgets per event type. Honor downstream `Retry-After` headers when present. Prevent producer, gateway, relay, and consumer from stacking uncoordinated retries that amplify attempts exponentially.

### 17.2. DLQ Does Not Replace Business Recovery

DLQ messages are stored for later action, yet the workflow owner still needs to know which operations remain non-terminal. A payment event in the DLQ must never automatically become `FAILED` if a charge could have succeeded.

### 17.3. Parking Lot / Quarantine

For errors unresolvable automatically:

- Store `eventId`, `operationId`, destination, `schemaVersion`;
- Record error class, timestamps, attempts;
- Protect payloads containing sensitive data;
- Assign owner/runbook;
- Provide repair and replay procedures;
- Audit who executed actions and why;
- Track quarantine record age;
- Prevent replays from duplicating side effects.

### 17.4. Retry Storms

A multi-minute broker outage can leave millions of events waiting. If all retries fire at minute 5, the broker or DB immediately collapses upon recovery. Use jitter, per-destination token buckets/concurrency caps, phased recovery, and rate ramp-ups.

## 18. Idempotency and Uncertain Outcomes

**At-least-once delivery** can deliver an event multiple times. Tracking duplicate counts is useful, while the real goal is preventing **duplicate business side effects**.

### 18.1. Stable `eventId` and `operationId`

- `eventId`: identifies a specific event for deduplicating redeliveries/re-publishes;
- `operationId`: identifies a logical business command (a charge/reservation) across attempts;
- `correlationId`: links the overall workflow;
- `causationId`: identifies the triggering message.

Differing `eventId`s sharing the same `operationId` still require business idempotency to avoid creating duplicate transactions.

### 18.2. Consumer Inbox / Deduplication

~~~sql
BEGIN;

INSERT INTO processed_events(event_id, processed_at)
VALUES (:event_id, CURRENT_TIMESTAMP);
-- On unique key conflict: handle per "already processed" semantics.

UPDATE inventory_reservations
SET status = 'RESERVED'
WHERE reservation_id = :reservation_id
  AND status = 'PENDING';

INSERT INTO outbox_events (... InventoryReserved ...);

COMMIT;
~~~

This is SQL pseudocode. Production code must handle duplicate conflicts explicitly and prevent the same command from creating multiple outbox events across separate transactions. Enforce unique keys and domain state transition guards.

### 18.3. Crash After Commit Before ACK

~~~mermaid
sequenceDiagram
    participant B as Broker
    participant C as Consumer
    participant DB as Consumer DB
    B->>C: Event E
    C->>DB: Commit business state + processed E
    DB-->>C: Success
    Note over C: Crash before ACK
    B->>C: Redeliver E
    C->>DB: Check processed E
    DB-->>C: Already done
    C-->>B: ACK
~~~

A delivery-attempts metric may increase while unique completed business operations do not double-count. Monitoring must distinguish expected duplicate-delivery recovery from severe duplicate side-effect incidents.

### 18.4. Timeouts After External Side Effects

A payment provider may capture funds and then drop the connection on timeout. Consumers cannot simply retry with a new key without risking double charges. Required measures:

- Stable idempotency keys where supported by providers;
- Transaction status queries;
- Reconciliation;
- `REVIEW_REQUIRED`/`UNKNOWN` states;
- Alerts when outcomes remain unclear past deadlines;
- Audits of manual interventions;
- Never auto-marking `PAYMENT_FAILED` solely due to HTTP timeouts.

## 19. Reconciliation: The Final Layer of Assurance

Some failures cannot be deduced from broker metrics alone:

- Events mistakenly ACKed before DB commit;
- Outbox rows lost due to migration bugs;
- Consumers writing DB yet failing to publish result events;
- An operation staying stale on Order even though Payment finished;
- Critical events sitting un-replayed in a DLQ;
- Incomplete business idempotency records;
- CDC connectors skipping a log segment due to retention.

**Reconciliation** cross-checks sources of truth or participant states to find discrepancies and bring workflows back to valid states.

### 19.1. Operation Reconciliation

Example:

~~~text
Order O-101 = PAYMENT_PENDING over 10 minutes
Payment lookup(operationId=O-101) = AUTHORIZED
Inventory reservation = RESERVED

Action:
  verify ownership and contract
  apply valid state transition on Order
  emit OrderConfirmed if missing
  audit reconciliation
~~~

If the Payment lookup returns nothing yet the provider may still be processing asynchronously, do not conclude `FAILED` prematurely. Recovery may require waiting or deeper investigation.

### 19.2. Outbox Reconciliation

Periodically scan for Orders stuck `PENDING` without corresponding outbox commands, or published outbox events whose workflows never progressed. Verify alignment between business states, outbox rows, and downstream outcomes.

### 19.3. Never Patch Production DB Manually Without Contracts

Running `UPDATE order SET status='CONFIRMED'` directly in production bypasses invariants, audits, and follow-up events. Runbooks should invoke owner-controlled domain repair commands or guarded transactions that preserve idempotency and audits.

### 19.4. Prioritization

- Payment/financial mismatches: high alert, verify no duplicate charges/refunds;
- Expired inventory reservations: run compensation/release;
- Notification delays: bounded retries, never revert `OrderConfirmed`;
- Analytics projection lag: confirm eventual consistency and backfill schedules.

## 20. Runbook: When Oldest Outbox Age Climbs

**Goal:** Find the true cause, protect data, and recover without causing duplicate side effects.

### Step 1 — Confirm the Incident

Check:

- Are outbox pending depth and oldest age climbing steadily, or just a burst?
- Created/sec vs. unique published/sec;
- Relay last progress;
- Error classes, retry rates, lease expirations;
- Broker health, quotas, disk/replication;
- Impact scope by `eventType`, tenant, destination, and zone.

Do not rely on a single gauge since exporters can go stale.

### Step 2 — Locate the Bottleneck

~~~text
Outbox created > published?
  → Relay or broker publish path

Outbox published normally, consumer lag climbing?
  → Broker delivery or consumer processing

Consumer progressing normally, workflow still PENDING?
  → Result events, state transitions, or reconciliation path
~~~

### Step 3 — Stop Load Amplification

Dampen retry storms, cap relay publish concurrency, respect broker quotas; if completion SLOs are endangered, tighten producer/API admission policies. Do not simply add relay replicas if the broker/DB is already saturated.

### Step 4 — Fix the Root Cause

Examples: credentials, routing, broker outage, serializer regression, DB indexes, poison events, CDC connector checkpoints. Deploy/roll back under control; never delete pending rows to make dashboards green.

### Step 5 — Drain Backlog Safely

Ramp publish rates gradually as broker and consumers regain capacity; watch age, consumer lag, error rates, DB p99, and duplicates. If consumers remain slower than producers, backlogs will not clear by themselves.

### Step 6 — Reconcile

Identify overdue operations, uncertain payment outcomes, missing result events, and needed compensations. Verify business terminal states are accurate.

### Step 7 — Close and Document

Record timeline, root cause, affected record counts, violation duration, actions, replay/reconciliation volume, and preventive fixes. Check whether alerts paged the right people on time.

## 21. Runbook: Single Stuck Record

One outbox row `EVENT-789` stays in `RETRY_WAIT` for over an hour while all other rows flow normally.

1. Inspect `eventId`, `operationId`, event type, `createdAt`, and business deadline.
2. Inspect status, `attemptCount`, `lastErrorClass`, `nextAttemptAt`, lease owner.
3. Search logs/traces by `correlationId` and `eventId`.
4. Determine whether the error is permanent or transient; is it a poison message?
5. Check whether the broker already received it earlier; outcome may be ambiguous.
6. If a side effect may have occurred, never replay under a new logical operation key.
7. If payload/schema fixes are needed, follow audited, owner-approved procedures.
8. Replay/quarantine per contract, preserving event ID/causation where appropriate.
9. Track through to business terminal state rather than stopping at broker ACK.
10. Document root cause and add regression tests.

**Even one stuck row can be a critical incident**, especially for Payment/Inventory. Never gate alerts solely on large queue depths.

## 22. Runbook: Consumer Lag Rising While Relay Is Healthy

### Diagnosis

- Publish/sec keeps climbing while unique processed/sec lags behind;
- Kafka per-partition lag or queue ready/unacked grows;
- Processing duration p99 rises;
- DB locks/pools or external API 429s spike;
- Rebalances, consumer crashes, or poison messages;
- Partition skew / hot keys;
- Broker/network throughput limits.

### Conditional Actions

| Cause | Action |
|---|---|
| Too few workers, downstream has capacity | Scale consumers within partition/capacity limits |
| DB lock contention | Optimize transactions, cap concurrency, partition workload |
| External provider quota | Throttle outbound calls, honor `Retry-After` |
| Poison message | Quarantine/DLQ per ordering semantics and owner policy |
| Frequent consumer rebalances | Inspect poll loop, heartbeats, max processing time, assignments |
| Partition hotspot | Inspect key distribution, data model, ordering constraints |
| Broker outage | Fix broker first, bound retries |
| Event schema regression | Roll back/restore compatibility, controlled replay |

**Do not assume scaling consumers is always the answer.** Adding consumers can push more concurrent queries into an exhausted DB, worsening completion latency.

## 23. Business Metrics and User Experience

An API accepting 10,000 orders/minute while 300 orders remain `PENDING` after 30 minutes is a user-facing failure even if all broker producer confirms are green.

Track:

- accepted orders / minute;
- confirmed/rejected / minute;
- p95/p99 acceptance-to-terminal duration;
- orders pending past business deadlines;
- operations in `UNKNOWN`/`REVIEW_REQUIRED`;
- pending compensations;
- replayed records needing intervention;
- fraction needing manual reconciliation;
- support complaints/tickets tied to pending operations if available;
- payment authorization vs. order confirmation parity.

### 23.1. Do Not Confuse Throughput with Success

If a consumer runs 1,000 attempts/s where 900 are retries of 100 unique events, high "attempt throughput" hides sluggish real completion.

### 23.2. Classify Outcomes Properly

`PaymentRejected` due to insufficient funds is a **deterministic business outcome**, not a transport failure. Monitoring should separate business rejections from technical errors. Lumping everything into `error_total` triggers false incidents during normal business traffic.

### 23.3. Total Time Including Compensation

If Order must release Inventory after `PaymentRejected`, time to `CANCELLED` terminal state includes compensation delay. Never measure completion at "sent `ReleaseInventory`" and assume the workflow ended.

## 24. Java Example: Instrumenting an Outbox Relay

Illustrative Java pseudocode using interfaces instead of a specific metrics library.

~~~java
public interface RelayMetrics {
    void publishAttempt(String eventType, String outcome, String errorClass);
    void observePublishDelay(String eventType, double seconds);
    void recordPendingCount(String eventType, long count);
    void recordOldestPendingAge(String eventType, double seconds);
}

public interface OutboxRepository {
    java.util.List<OutboxRecord> claimDueBatch(int maxBatch);
    void markPublished(String eventId, String leaseToken);
    void scheduleRetry(String eventId, String leaseToken,
                       java.time.Instant nextAttemptAt, String errorClass);
    void quarantine(String eventId, String leaseToken, String reason);
}

public interface EventPublisher {
    void publishAndAwaitConfirmation(OutboxRecord row) throws Exception;
}

public record OutboxRecord(
        String eventId,
        String eventType,
        String aggregateId,
        String correlationId,
        String leaseToken,
        java.time.Instant createdAt,
        int attemptCount,
        String payload
) {}
~~~

Relay logic:

~~~java
public final class OutboxRelay {
    private final OutboxRepository repository;
    private final EventPublisher publisher;
    private final RelayMetrics metrics;

    public OutboxRelay(OutboxRepository repository,
                       EventPublisher publisher,
                       RelayMetrics metrics) {
        this.repository = repository;
        this.publisher = publisher;
        this.metrics = metrics;
    }

    public void publishOne(OutboxRecord row) {
        try {
            publisher.publishAndAwaitConfirmation(row);

            // Update must check lease/version to guard against stale workers.
            repository.markPublished(row.eventId(), row.leaseToken());

            metrics.publishAttempt(row.eventType(), "SUCCESS", "none");
            double delay = java.time.Duration.between(
                    row.createdAt(), java.time.Instant.now()
            ).toMillis() / 1000.0;
            metrics.observePublishDelay(row.eventType(), Math.max(delay, 0));
        } catch (Exception ex) {
            String errorClass = classify(ex);
            metrics.publishAttempt(row.eventType(), "FAILED", errorClass);

            // classify() decides transient vs. permanent.
            // scheduleRetry/quarantine must have explicit transactions and policies.
            handleFailure(row, errorClass);
        }
    }

    private String classify(Exception ex) {
        return "TRANSIENT_OR_PERMANENT_BY_POLICY";
    }

    private void handleFailure(OutboxRecord row, String errorClass) {
        // Pseudocode: retry budget, jitter, DLQ/quarantine,
        // no blind retry on ambiguous outcome.
    }
}
~~~

**Example limits:** Not production-ready code. Omits claim transactions, lease heartbeats, connection pooling, retry budgets, circuit breakers, key partitioning, and real metrics library APIs. If `markPublished` fails after publish ACK, `catch` may run and schedule a retry; retain stable `eventId` and consumer idempotency.

### 24.1. Never Use Exception Class Names as High-Cardinality Labels

Metrics should use standardized `errorClass` values: `BROKER_TIMEOUT`, `AUTH`, `PAYLOAD_INVALID`, `SCHEMA`, `UNKNOWN_DESTINATION`, `DB_FAILURE`. Keep full stack traces and specific exceptions in bounded structured logs and traces.

## 25. Pseudocode Example: Stuck-Detection Scanner

~~~text
every interval:
    threshold = now - configuredPublishSlo

    metrics.pending = countOutboxUnpublished()
    metrics.oldestAge = oldestOutboxAge()
    metrics.overdue = countOutbox(createdAt < threshold)

    stuckRows = findOutboxRows(
        status = PENDING and createdAt older than threshold
        OR status = IN_PROGRESS and leaseUntil < now
        OR status = RETRY_WAIT and nextAttemptAt overdue beyond tolerance
    )

    for each row in boundedResult:
        log structured STUCK_DETECTED with eventId, operationId,
            eventType, status, attemptCount, lastErrorClass
        alert or enqueue diagnostic action according to policy

    stuckOperations = findBusinessOperations(
        nonTerminal and stateDeadlineAt < now
    )
    metrics.stuckOperations = count(stuckOperations)
~~~

Scanners must enforce **bounded batches**, indexes, scheduling jitter, and concurrency limits. Never run full table scans every few seconds over hundreds of millions of outbox records. Partitioning/archiving keeps the table performant.

### 25.1. Avoiding Duplicate Alerts

If a scanner detects a stuck event every minute, do not send 60 pages in an hour. Group/deduplicate alerts by service/destination/error class, incident lifecycle, and runbook. For isolated high-value operations, open tickets/cases referencing `operationId` without turning it into a metric label.

### 25.2. Preventing the Scanner from Causing Races

If the scanner auto-retries messages solely due to high age, it can race the main relay and generate duplicate publishes. Separate **detection** from **authorized recovery actions**; all recovery must honor leases/versions, idempotency, and retry policies.

## 26. Illustrative Prometheus/PromQL Queries

Assume the system exports standardized counters/gauges matching the names above. Query syntax below is illustrative; verify your Prometheus version, real labels, and scrape setup.

### 26.1. Event Creation vs. Publish Rates

~~~promql
sum by (service, event_type) (
  rate(outbox_events_created_total[5m])
)
~~~

~~~promql
sum by (service, event_type) (
  rate(outbox_publish_confirmed_total[5m])
)
~~~

If created > unique published persistently, the outbox backlog grows. Watch out if `publish_confirmed` accidentally counts retry attempts due to bad instrumentation; standardize names and semantics.

### 26.2. Oldest Outbox Age

~~~promql
max by (service, event_type) (
  outbox_oldest_pending_age_seconds
)
~~~

This gauge comes from the DB/relay; one poison event can hold it high, so inspect overdue counts and `errorClass` alongside it to isolate the issue.

### 26.3. Publish Failure Rate

~~~promql
sum by (service, destination) (
  rate(outbox_publish_attempts_total{outcome="FAILED"}[5m])
)
/
clamp_min(
  sum by (service, destination) (
    rate(outbox_publish_attempts_total[5m])
  ),
  0.001
)
~~~

This ratio is per **attempt**, not per unique event. During retry storms, many failures can stem from few events. Read it alongside backlog age and affected unique operations.

### 26.4. Illustrative Alert

~~~yaml
groups:
  - name: event-reliability
    rules:
      - alert: OutboxPublishingDelayed
        expr: outbox_oldest_pending_age_seconds > 60
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Outbox oldest pending age exceeds threshold"
          description: "Check relay, broker, retry and outbox state"
~~~

The 60-second threshold is illustrative. Set real alerts per event type/business SLO, guard against missing metrics reading as 0, and attach runbook links and proper access.

## 27. Priority-Based Alert Matrix

| Condition | Suggested severity | Action |
|---|---|---|
| Outbox oldest age rises yet remains under business SLO | Dashboard/warning | Compare created vs. publish rates |
| Publish progress stops while source creates events | Critical if sustained per SLO | Check relay, broker, and source DB |
| Payment operation `UNKNOWN` past deadline | High/critical per risk | Reconcile provider and domain owner |
| Inventory compensation stuck | High | Run recovery/compensation |
| Analytics projection lag rises | Warning per freshness SLO | Inspect consumer/index |
| New poison message in DLQ | Warning/critical per event type | Classify, fix, replay |
| Broker quota nearly full | Critical before retention risk | Throttle producers and expand capacity |
| Metrics exporter stops reporting | Monitoring incident | Restore telemetry; use secondary check |
| Retries spike while unique throughput drops | High | Stop retry amplification; inspect downstream |
| Oldest age drops, backlog draining steadily | Informational | Keep monitoring recovery |

**Never force one severity across all systems.** Affected tenant count, business criticality, and deadlines must be decided upfront. A delayed confirmation email is usually less severe than a captured payment missing from Order state.

## 28. Fault Injection and Test Matrix

| Scenario | Fault method | What to prove |
|---|---|---|
| Relay not running | Stop relay process | Outbox oldest age grows, alert fires |
| Broker unavailable | Block broker network | Retries/backoff run, outbox intact |
| Publish ACK lost | Broker stores, relay misses response | Retries with stable `eventId`, consumer deduplicates |
| Relay crashes after ACK before mark | Kill relay right at boundary | Zero lost events, duplicates handled safely |
| Relay lease expires | Pause worker longer than TTL | Re-claim and version guards work |
| Invalid payload | Emit malformed event schema | Quarantined/DLQed, no hot spin |
| CDC connector stalled | Pause CDC task | Source offset/lag/oldest age reflect stall |
| Consumer crashes before ACK | Commit effect then kill consumer | Redelivery avoids repeating business side effects |
| Consumer ACKs early | Simulate code bug | Test detects lost-event risk, fix policy |
| Poison Kafka partition | Unparseable event at partition head | Per-partition lag alert, ordered recovery plan |
| External provider 429 | Low provider quota | Delayed retries, concurrency limit |
| DB lock contention | Hammer hot aggregate | Bounded scaling, invariants hold |
| Broker backlog burst | Producer > consumer for 10 min | Admission/backpressure, measurable drain time |
| Workflow result event lost | Block `InventoryReserved` | Stuck operation scanner catches it |
| Payment timeout after charge | Provider commits, drops response | `REVIEW_REQUIRED` and reconciliation, no double charge |
| Repeated DLQ replay | Replay same event multiple times | Idempotency and audit trail |
| Metric exporter fails | Block scrape | Missing-data alert fires, no fake `queue=0` |
| Duplicate/out-of-order event | Swap delivery order | Version/state transition guards hold |
| Index/replay after schema update | Deploy newer version | Event compatibility, recovery, and SLO hold |

### 28.1. Test Every Intermediate Boundary

Do not write only "publish succeeded" tests. Inject crashes **before/after commit, before/after broker confirmation, and before/after ACK**, because those exact windows govern loss vs. duplication.

### 28.2. Golden Signals

For each scenario, record:

- accepted operations;
- created outbox rows;
- publish attempts and unique confirmations;
- broker lag/age;
- consumer unique completions;
- terminal operation states;
- retry attempts, DLQ/quarantine;
- time to alert;
- time to drain backlog;
- duplicate side effects (target = 0);
- operations requiring manual reconciliation.

### 28.3. Chaos Tests Must Be Bounded

Run fault injection in safe environments with rollback/cleanup and message caps. For real payment rails, avoid unintended real charges; use sandboxes/test doubles and idempotency.

## 29. Applied Exercise: Building an Event Reliability Dashboard

**Scenario:** Order Service uses an outbox to send `ReserveInventory` and `AuthorizePayment`. A broker, Inventory consumer, Payment consumer, and workflow coordinator exist. When the broker stops for 5 minutes, Order still accepts partial work per policy; backlog grows. One Payment record gets stuck due to a provider timeout.

### Step 1 — Define Milestones and States

Draw a sequence diagram from Order Accepted to Order terminal state. Mark outbox commit, relay attempt, broker confirm, consumer receipt, business commit, and ACK. Indicate data ownership at each milestone.

### Step 2 — Design the Schema

List minimal outbox columns: `eventId`, `aggregateId`, `destination`, `createdAt`, `status`, `attemptCount`, `lastAttemptAt`, `nextAttemptAt`, `lastErrorClass`, `leaseUntil`, `publishedAt`, `correlationId`. Specify scanner indexes.

### Step 3 — Select Metrics

Minimum: outbox pending count, oldest pending age, created/s, unique published/s, broker lag/age, consumer completed/s, processing p99, DLQ count, stuck operations, and completion SLO.

### Step 4 — Define SLOs and Alerts

Propose justified thresholds for `ReserveInventory` and Payment events, hold times, warning/critical levels, and a missing-metrics alert. Link each alert to a runbook and owner.

### Step 5 — Inject Faults

- Relay crash after broker ACK yet before `markPublished`;
- Consumer crash after business commit yet before ACK;
- Broker outage;
- Payment provider 429;
- Poison message;
- CDC lag if using CDC.

For each fault, record expected outbox/broker/operation states, metrics, alerts, and recovery steps.

### Step 6 — Calculate Backlog

If producer emits 900 events/s while relay publishes only 600 events/s for 5 minutes, how much does the backlog grow? If producer drops to 200 events/s and relay stays at 600/s, how long to drain that added backlog in the ideal model?

### Step 7 — Write a Runbook

Create a runbook covering: detect, scope, classify, mitigate, recover, reconcile, verify, and postmortem. Never list "delete pending outbox" or "reset offsets" as default steps.

### Step 8 — Write an ADR

State the rationale for polling vs. CDC, metrics/trace retention, SLOs, retry/DLQ/replay policies, business reconciliation, and operational costs. Define review triggers.

**Deliverables:** Flow diagram, state schema, dashboard metrics, alert definitions, test evidence, runbook, and ADR.

## 30. Review Questions

1. Why does HTTP `202 Accepted` not prove an event reached consumers?
2. Which milestones should be measured between outbox commit and terminal business state?
3. How does commit-to-publish latency differ from consumer processing latency?
4. Why can p99 publish latency over successful events hide permanently stuck events?
5. How does oldest pending age differ from outbox depth?
6. How can broker queue depth be 0 while Orders remain pending?
7. Does Kafka consumer lag measure records or time? Why are age metrics necessary?
8. In RabbitMQ/push queues, how do ready and unacked differ?
9. Why does `publish confirmed` not mean consumers have processed?
10. Which failure window between DB and broker does transactional outbox reduce?
11. What risk arises if a relay crashes after broker ACK before DB mark?
12. When a lease expires yet the old worker wakes up, what guard is required?
13. How does a poison event impact Kafka partition ordering?
14. Why should schema errors not be retried like network timeouts?
15. How can retry storms slow down broker recovery?
16. Is a DLQ a terminal state for a business operation?
17. When a payment provider charged yet the response was lost, what must happen?
18. How do `eventId` and `operationId` play different roles in idempotency?
19. Why can consumer ACK before DB commit drop business work?
20. Why can consumer commit followed by ACK trigger duplicate delivery?
21. How can a CDC connector reporting `RUNNING` still be stuck?
22. How do you detect missing registry/broker/consumer metrics instead of assuming an empty queue?
23. Why does adding consumers fail to fix DB lock contention?
24. Should an overdue `PENDING` operation automatically be marked `FAILED`?
25. How does reconciliation differ from message replay?
26. How would you use `correlationId`, `causationId`, `eventId`, and `traceId`?
27. Why should `eventId` not be a Prometheus label?
28. How do you separate business rejections from technical failures in metrics?
29. Which events belong in an SLO denominator so never-published events are not excluded?
30. Should alerts rely purely on pending counts or include age/progress?
31. When should messages be quarantined rather than delayed-retried?
32. Why is deleting pending outbox rows to turn dashboards green dangerous?
33. How do you verify recovery did not generate duplicate side effects?
34. How do you prove end-to-end completion SLO after a broker outage?
35. How do you catch a single event stuck for hours without waiting for high queue depth?

## 31. Implementation Checklist

- [ ] Accepted, outbox committed, published, received, business committed, ACKed, and workflow terminal milestones have distinct semantics.
- [ ] Outbox rows include `eventId`, `aggregateId`, `correlationId`, `createdAt`, `status`, and retry metadata.
- [ ] Concurrent relays have claim/lease/version protection where needed.
- [ ] Publish confirmations match clearly understood broker durability semantics.
- [ ] Never mark `PUBLISHED` before broker ACK per chosen policy.
- [ ] Consumers are idempotent per event and logical operation.
- [ ] Never ACK/commit offsets before business effects are durable.
- [ ] Track pending/outbox depth, oldest age, publish throughput, error classes.
- [ ] Track broker queue/partition lag, unacked/inflight, oldest message age.
- [ ] Track consumer unique processed/s, retries, processing latency, DLQs.
- [ ] Track stuck workflow operations by business deadline.
- [ ] Completion SLOs use denominators that include still-pending events.
- [ ] Monitoring separates technical errors from business rejections.
- [ ] Never use `eventId`/`userId`/`orderId` as high-cardinality metric labels.
- [ ] Structured logs and traces carry appropriate `correlationId`/`causationId`.
- [ ] Retries follow transient/permanent/ambiguous outcomes, backoff, and jitter.
- [ ] Retry budgets, rate/backpressure policies, and backlog-drain plans exist.
- [ ] DLQ/quarantine have owners, alerts, retention, and replay runbooks.
- [ ] Stuck scanners use indexes and bounded batches without creating lock contention.
- [ ] CDC (if used) is monitored by progress/offset/lag, not just `RUNNING` status.
- [ ] Alerts exist for missing exporter/metrics.
- [ ] Runbooks exist per failure point: outbox, relay, broker, consumer, workflow.
- [ ] Reconciliation exists for Payment/Inventory and ambiguous outcomes.
- [ ] Never auto-retry Payment with a fresh idempotency key on timeout.
- [ ] Tested crashes after broker ACK before mark and after DB commit before ACK.
- [ ] Tested broker outages, poison messages, retry storms, backlog bursts, CDC pauses.
- [ ] Measured time-to-detect, time-to-recover, and backlog drain time.
- [ ] Verified terminal business states and absence of duplicate side effects.
- [ ] Alerts specify owners/runbooks, business-risk severities, and noise-reduction policies.
- [ ] Manual repair/replay actions are audited and followed by postmortems on SLO breaches.

**Conclusion:** Reliable event delivery demands more than seeing a running broker or successful relay sends. The system must know **when an event committed, where it is waiting, how many forwarding attempts ran, whether the broker confirmed it, whether consumers committed business effects, and whether workflows reached terminal states on time**. By combining **oldest-age and backlog metrics, relay/consumer progress, tracing, state machines, SLO-based alerts, idempotency, bounded retries, DLQs, runbooks, and reconciliation**, operations teams detect stuck records early, isolate exact failure points, and recover without dropping or duplicating business effects.

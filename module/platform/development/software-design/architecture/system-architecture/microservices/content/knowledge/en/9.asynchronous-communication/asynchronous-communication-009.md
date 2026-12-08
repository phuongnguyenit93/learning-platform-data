# Retention, Replay, and Side Effects During Reprocessing

## 1. Why Must Retention and Replay Be Designed from the Start?

In asynchronously communicating microservices architectures, producers publish events and consumers process them at potentially different times. Consumers can disconnect, crash, deploy buggy code, or need to rebuild read models from history. When that happens, systems often have to **re-read old messages** (*replay*) and **reprocess** them (*reprocessing*).

For example, an e-commerce system has events:

~~~text
Order Service
    |
    | OrderCreated
    v
Event Broker
    |
    +----> Order Search Projection
    |
    +----> Analytics
    |
    +----> Email Notification
    |
    +----> Fulfillment Workflow
~~~

If Search Projection had a bug for three days, the team may want to replay events to rebuild the search index. Yet running the same event stream accidentally through Email Notification could send customers order confirmation emails a second time. If a payment handler re-runs without controls, side effects are far worse.

Proper design must answer both questions:

1. **How long is event data retained, and is enough preserved for recovery?**
2. **During reprocessing, which side effects are permitted to execute, and which must be blocked or reconciled?**

After completing this lesson, you can:

- Distinguish retention, replay, redelivery, retry, dead-lettering, and reprocessing.
- Choose message storage approaches matching recovery, audit, and cost requirements.
- Understand limits of event logs, message queues, log compaction, and snapshots.
- Identify which consumers can rebuild safely and which produce external side effects.
- Design idempotency, inbox, outbox, and mechanisms preventing duplicate side effects.
- Create replay runbooks with clear scope, start/end boundaries, access controls, and metrics.
- Test scenarios involving consumer failures, broker data deletion, duplicates, and repeated replays.

**Key principle:** replay is an action capable of mutating the system. Being able to re-read an event does not automatically guarantee running the handler again is safe.

## 2. Distinguishing Frequently Conflated Concepts

| Term | Meaning | Example |
|---|---|---|
| **Retention** | Policy governing how long messages stay in a broker or history store | Retain events by configured time or storage size |
| **Replay** | Re-reading previously recorded events | Re-reading `OrderCreated` to rebuild a search index |
| **Reprocessing** | Re-running event-handling logic; may create new states or side effects | Consumer rebuilding projections from older events |
| **Redelivery** | Broker re-sending messages not yet processed/confirmed | Consumer crashes before ack; message redelivered |
| **Retry** | Re-attempting processing after a recoverable error | Calling a dependent API again with backoff |
| **Dead-letter queue (DLQ)** | Isolation location for messages unprocessable per policy | Event with invalid schema or repeated validation error |
| **Checkpoint / offset** | Marker showing how far a consumer has read or processed | Kafka consumer group offset |
| **Snapshot** | Aggregated state at a checkpoint enabling faster rebuilds | Balance / aggregate version at a specific sequence |
| **Log compaction** | Retaining latest records per key under cleanup policies | Latest entity status per key |
| **Tombstone** | Deletion marker in certain keyed log/compaction models | Key with null value on a Kafka compacted topic |

These actions are not equivalent. **Redelivery** happens automatically during normal operations; **historical replay** is usually a deliberate decision to recover or rebuild data. A DLQ is not by default a complete history store. Snapshots speed up state recovery yet may omit intermediate occurrences.

## 3. What Needs Must Retention Answer?

Do not pick retention by copying a popular number across every topic. Identify retention goals:

1. **Survive temporary consumer outages.** If a consumer goes down for two days, unread events must still exist when it returns.
2. **Recover from buggy processing logic.** If a bug corrupts projection data for days before detection, enough history is needed to rebuild.
3. **Onboard new consumers.** A new analytics consumer may need to read from a historical starting point.
4. **Reconcile and investigate incidents.** Requires event payloads, correlation IDs, and corresponding state transitions.
5. **Data retention or deletion mandates.** Not all data may be kept long; privacy and deletion policies impose upper bounds too.
6. **Control cost and performance.** Brokers are not free archival storage; disk, replicas, I/O, egress, and recovery time all carry costs.

A starting estimate for the retention window:

~~~text
Required retention window >=
    maximum expected consumer downtime
  + time to detect, resolve, and recover from incidents
  + buffer for operations / abnormal load
~~~

This is planning guidance, **not a guaranteed formula**: factor in size-based deletion policies, broker cleanup behavior, late bug discovery, and long-term backfill needs. If you need months of replay while keeping broker logs for only a few days, maintain a separate history archive or plan rebuilds from the source of truth.

### 3.1. Storage Estimation Example

Suppose a topic receives roughly **2 million events/day**, averaging **1 KiB** each:

~~~text
Logical daily volume      ≈ 2,000,000 KiB ≈ 1.91 GiB
Over 14 days              ≈ 26.7 GiB of payload data
~~~

This counts only assumed logical payload bytes. Actual disk consumption depends on keys, headers, indexes, compression, segments, replication factors, storage engines, size-based retention, and broker overhead. Measure on real workloads and estimate re-read costs during replays too.

If consumers only need hours of outage recovery while business teams need six months of historical audits, split tiers: brokers serve live operational streams; reliable archives/ledgers serve long-term policy-governed history.

## 4. Message Storage Models and Their Limits

### 4.1. Append-Only Event Log

A log allows consumers to read from saved positions and re-read data still retained. A classic example is a Kafka topic with retention.

~~~text
Partition 0:
offset 100 -> 101 -> 102 -> ... -> 350
                  ^           ^
              checkpoint     latest

Consumers can seek back to offsets still present.
~~~

Key points:

- Offset is a position within a partition, **not a global business identifier**.
- Consumer groups store progress; topics can retain records after consumers read them.
- Time/size retention can purge older records even if a consumer has not processed them yet.
- Once an old offset is deleted, seeking to it will not make deleted records reappear.
- Ordering is generally guaranteed **within one partition**, not across an entire multi-partition topic.
- Compacted topics may no longer retain every historical mutation.

### 4.2. Work Queue

A message queue optimizes assigning jobs to consumers and deleting/marking complete upon ack. Storage and replay behavior depends on the specific broker: RabbitMQ queues, SQS, Kafka logs, and others operate completely differently.

**Never assume** that "once a message is acked, it can still be replayed." In many work queues, completed messages vanish from the queue. If historical rebuilds are required, maintain an event store, archive, or separate log.

### 4.3. Dead-Letter Queues Do Not Replace Archives

DLQs typically hold only **failed messages**, lacking successful events needed to reconstruct state. DLQs also have retention limits, capacity caps, potential sensitive data, and re-drive risks.

DLQ procedures must clarify:

- When do messages move to DLQ?
- Where are failure reasons and retry counts recorded?
- Who decides to patch schemas/code or discard invalid events?
- When replaying from DLQ, are the original event ID and idempotency keys reused?
- How is ordering handled relative to newer events and current data versions?
- When must replay stop to avoid generating further failures?

## 5. Time-Based, Size-Based Retention, and Compaction

In Kafka-based systems, distinguish at least three policies:

### 5.1. Time-Based Retention

Brokers keep logs per configured duration, yet deletion runs per segment and cleanup policy—meaning records do not vanish at an exact millisecond boundary. Do not treat retention duration as a strict millisecond SLA without testing operational cleanup behavior.

### 5.2. Size-Based Retention

Topics can enforce storage-size caps. During traffic surges, old records can purge sooner than expected under time settings. When multiple retention limits apply simultaneously, inspect actual broker and per-partition cleanup rules.

Therefore, the **effective replay window** must be measured directly, not inferred purely from config values.

### 5.3. Log Compaction

Log compaction retains records by **key** so consumers can build the latest keyed state; it does not preserve full change histories for every key.

Example:

~~~text
Events for key = order-42:

offset 10: status = CREATED
offset 25: status = PAID
offset 81: status = SHIPPED

After compaction, some older records may no longer exist.
~~~

If the goal is building the latest lookup-table state, compacted logs can work. If you must replay **every business transition** for auditing or billing, compacted logs do not guarantee necessary data remains.

Tombstones represent key deletions in compacted topics and carry their own retention lifetimes. If a new consumer restores from an older snapshot missing required tombstones, deleted entities can resurrect in projections. Include deletion workflows and compaction behavior in replay strategies.

## 6. Events Need Stable Identity and Semantics

Example envelope for an order-creation event:

~~~json
{
  "eventId": "evt_84c7",
  "eventType": "order.created.v1",
  "aggregateId": "ord_731",
  "aggregateVersion": 1,
  "occurredAt": "2026-11-11T08:00:00Z",
  "correlationId": "req_52d1",
  "producer": "order-service",
  "payload": {
    "orderId": "ord_731",
    "customerId": "cus_93",
    "currency": "VND",
    "totalAmount": 240000
  }
}
~~~

Fields serve distinct purposes:

| Field | Used For | Notes |
|---|---|---|
| **`eventId`** | Identifying an event during dedup/replay | ID must stay stable across redeliveries or replays of the same event |
| **`eventType`/`version`** | Selecting handlers and schemas | Versions must reflect semantic compatibility |
| **`aggregateId`** | Grouping events by entity | Can serve as partition key for per-aggregate ordering |
| **`aggregateVersion`** | Detecting stale, out-of-order, or missing versions | Must be incremented and guarded by producer |
| **`occurredAt`** | Business/event creation timestamp | Distinct from consumer processing time |
| **`correlationId`** | Tracing request flows | Do not substitute for `eventId` |
| **`producer`** | Identifying event owner | Consumers must never mutate producer-owned data directly |
| **`payload`** | Contract data for consumers | Minimize PII; avoid assuming internal fields are present |

Having an `eventId` is **not enough** for idempotency. Consumers must durably store and check IDs. If a producer emits two events with different IDs for the same business operation, `eventId` dedup misses the overlap: you need a business operation ID or domain invariant.

## 7. Redelivered Events Are Normal

Suppose a consumer executes:

~~~text
1. Broker delivers OrderCreated
2. Consumer writes to database
3. Consumer commits successfully
4. Consumer crashes before ack / offset commit
5. Broker redelivers the same event
~~~

If the handler inserts another row or deducts a balance again, state breaks even though the first run succeeded. This is standard **at-least-once delivery**.

Some platforms offer transactions or "exactly-once processing" within tightly scoped stream/broker boundaries. Never extrapolate that into **exactly-once business effects across all external systems**. HTTP payment calls, emails, or databases outside the broker's transaction can still duplicate on crash.

A safe consumer separates:

- **Delivery:** messages may arrive once or many times.
- **Processing:** handlers may re-execute.
- **Business effect:** does the business outcome happen more than once?

What usually needs protecting is **a single business effect per logical operation**, within defined idempotency bounds.

## 8. Side Effects During Reprocessing: Classify Before Replaying

Not every consumer can be replayed the same way.

| Consumer / Task | When Replaying Old Events | Safe Strategy |
|---|---|---|
| **Search projection** | Updates or rebuilds search index | Build into a new index, enforce version/ordering, swap alias after verification |
| **Read model / CQRS projection** | Reconstructs state from events | Build fresh tables, process in order, atomically switch when verified |
| **Analytics** | Risk of double-counting metrics | Recompute into a fresh dataset or upsert by event/business key |
| **Email/SMS** | Risk of sending duplicate alerts | Disable side effects during rebuild mode; dedup by notification intent |
| **Inventory reservation** | Risk of double-reserving stock | Never blindly replay stock commands; verify state and invariants |
| **Payment / refund** | Risk of double charging/refunding | Reconcile with provider, enforce idempotency keys and operation state |
| **Partner webhooks** | May re-trigger third-party workflows | Replay only under controlled policy, partner contracts, and stable event IDs |
| **Audit logs** | Risk of logging duplicates looking like new actions | Tag replay origin, keep stable event identity, never falsify timestamps |
| **Caches** | Risk of overwriting newer data with stale values | Check versions/fencing or invalidate and rebuild |

**Never replay every consumer on a topic just to fix one projection.** Isolate consumer groups and pipelines so replays stay scoped. Use a separate consumer group or rebuild pipeline without disrupting live traffic.

## 9. Designing Idempotent Handlers for Internal State

For state stored in **the same database**, a common pattern is an **inbox** / processed-events table. Save the dedup marker and business mutation in **the same transaction**.

Illustrative PostgreSQL schema:

~~~sql
CREATE TABLE consumer_inbox (
    consumer_name TEXT NOT NULL,
    event_id TEXT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE order_projection (
    order_id TEXT PRIMARY KEY,
    status TEXT NOT NULL,
    aggregate_version BIGINT NOT NULL
);
~~~

Processing flow:

~~~text
BEGIN TRANSACTION

  INSERT (consumer_name, event_id) into consumer_inbox
  with UNIQUE constraint;

  If event already existed:
      skip business effect;

  If event is new:
      apply projection update guarded by aggregate version;

COMMIT TRANSACTION

After commit succeeds:
  ack message / commit matching offset.
~~~

Java example using Spring `JdbcTemplate`, assuming the consumer runs inside a Spring-managed transaction:

~~~java
@Service
public class OrderProjectionHandler {
    private final JdbcTemplate jdbc;

    public OrderProjectionHandler(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void onOrderCreated(OrderCreated event) {
        int accepted = jdbc.update("""
            INSERT INTO consumer_inbox (consumer_name, event_id)
            VALUES (?, ?)
            ON CONFLICT (consumer_name, event_id) DO NOTHING
            """,
            "order-projection-v1",
            event.eventId()
        );

        if (accepted == 0) {
            return; // Event was already processed in this consumer scope.
        }

        jdbc.update("""
            INSERT INTO order_projection (
                order_id, status, aggregate_version
            )
            VALUES (?, ?, ?)
            ON CONFLICT (order_id)
            DO UPDATE SET
                status = EXCLUDED.status,
                aggregate_version = EXCLUDED.aggregate_version
            WHERE order_projection.aggregate_version
                  < EXCLUDED.aggregate_version
            """,
            event.orderId(),
            "CREATED",
            event.aggregateVersion()
        );
    }
}
~~~

This code illustrates **combining marker and projection inside one local transaction**; message receipt, acks, event mapping, ordering, and access controls must be implemented appropriately for production.

Key conditions:

1. **Consumer identity + event ID** defines the dedup scope.
2. Inbox markers and projection mutations must commit or roll back together. Marking "processed" before writing state risks losing effects on crash.
3. Ack/commit offset only after the local transaction succeeds. On crash after commit before ack, redeliveries hit the unique constraint and safely no-op.
4. Version guards keep older events from overwriting newer state; however, domain logic may also need **version gap detection** rather than simple greater-than checks.
5. When rebuilding everything under a new handler version, do not share old inbox markers that would skip every event. Provision fresh projection/inbox namespaces and verify.
6. With multiple sources or missing `aggregateVersion`, design an explicit ordering strategy; never assume versions always exist.

### 9.1. Limits of Dedup Stores

Suppose the broker retains events for 30 days, while the inbox table purges markers after 2 days. Replaying a 10-day-old event finds an expired inbox record and triggers side effects a second time.

Therefore, **dedup retention must match the window during which events can reappear and business rules**. Some domains retain operation IDs or dedup state longer than broker retention. You do not always need infinite markers: use business keys, terminal states, snapshots, archives, or justified retention policies. Deleting dedup markers must be a deliberate decision.

## 10. External Side Effects Outside the Database Need Dedicated Design

A local transaction cannot span email APIs, payment gateways, or partner webhooks.

### 10.1. Avoid Unsafe Patterns

~~~text
Receive OrderPaid
  |
Call Email Provider: email sent
  |
Consumer crashes before ack
  |
OrderPaid redelivered
  |
Call Email Provider again -> duplicate email
~~~

Marking the event processed **before** sending the email does not solve it either: crashing before the send drops the notification.

### 10.2. Transactional Outbox and Idempotent Dispatch

A common pattern:

1. Consumer receives the event and checks idempotency.
2. In one internal transaction, persists data updates, inbox marker, and a **notification intent** into an outbox.
3. Transaction commits; input event is acked per policy.
4. A worker dispatches the notification intent to the provider.
5. On crash/timeout, the worker retries with **the same intent ID / idempotency key** if supported by the provider.
6. If the provider lacks idempotency, reduce risk via delivery states, confirmations/reconciliation, retry rules, and caps—without promising external exactly-once.

~~~text
OrderPaid event
     |
     v
DB transaction:
  dedup event
  update domain state
  insert outbox(notificationIntentId)
     |
     v
COMMIT
     |
     v
Outbox Dispatcher --(stable request ID)--> Email Provider
~~~

**Outbox guarantees emit intent persists atomically with the transaction**, yet workers can still send duplicates when uncertain whether the provider finished. True external once-only execution requires provider cooperation, valid idempotency keys, and/or reconciliation.

### 10.3. Never Turn Replays into Re-Sent Side Effects

During rebuild mode, a handler can:

- Write to the new projection while **suppressing** notification intents.
- Log simulated intents to an audit table to measure impact without dispatching.
- Re-issue only missing actions after reconciling business state and dedup keys.
- Restrict replay configuration strictly, governed by runbooks and metrics.

Never accept a **`replayMode`** flag arbitrarily from external clients to alter business guarantees. It is an operations-controlled mode with restricted permissions and scope. Avoid global toggles that could accidentally silence live notifications.

## 11. Rebuilding Projections vs. Re-Triggering Workflows

This is a critical architectural distinction:

**Projection rebuild** reads historical events to reconstruct a data view. For instance, turning `OrderCreated`, `OrderPaid`, `OrderShipped` into a current order-status table. Done right, reading repeatedly converges on the same projection without issuing new business commands.

**Workflow re-execution** re-runs decision logic and may emit new commands. Re-reading `OrderCreated` and blindly issuing `ReserveInventory` again could re-trigger reservations that already occurred.

Separate them:

~~~text
Historical events
      |
      +--> Pure / idempotent projection rebuild --> New read model
      |
      +--> Side-effecting workflow handler
                |
                +--> Runs only per policy and current business state
~~~

An old event does not mean its action **should re-run in the present**. Business conditions changed: prices, stock levels, refund rules, order status, or customer permissions. Never re-apply today's rules to historical commands without reconciliation and rule versioning.

## 12. Defining Replay Scope Precisely

Never operate with vague instructions like "replay the whole topic from the start." Plans must specify:

| Attribute | Question |
|---|---|
| **Source** | Which topic/partition, archive, event store, or snapshot? |
| **Start point** | Which offset, timestamp, sequence, or event ID? |
| **End point** | Which high-watermark / snapshot cutoff? |
| **Target consumer** | Only a new projection or live groups too? |
| **Processing mode** | Rebuild state, retry missed errors, reconcile, or re-execute workflow? |
| **Side effects** | Are emails, payments, inventory updates, and webhooks blocked? |
| **Schemas** | Are older events compatible with current handlers? |
| **Ordering** | Are ordering, partition keys, and aggregate versions guarded? |
| **Performance** | Max throughput, throttling, rate limits, and broker impact? |
| **Checkpoints** | How is progress saved and resumed if replay interrupts? |
| **Stop conditions** | Under what signals must replay halt immediately? |
| **Verification** | Which record counts, checksums, aggregate states, and KPIs confirm correctness? |

Replay boundaries must be reproducible. Timestamps can be imprecise with late events or multiple partitions; offsets must be recorded **per partition**. When catching up "to present," pick an explicit cutoff so you know when the replay caught up to the stream.

## 13. End-to-End Safe Replay Procedure

### Step 1: Define the Problem and Scope

Example: Search Projection consumer had a bug corrupting order search status for one week. Goal: rebuild the search index, **without** sending emails or issuing fulfillment commands.

Document ticket, owner, data scope, handler version, historical window, and recovery source. Verify required events exist to rebuild.

### Step 2: Pick the Recovery Strategy

Prefer least-disruptive options:

- Restore from a full snapshot and replay subsequent events.
- Read the retained log into a fresh projection.
- Use archives/event stores when broker retention is insufficient.
- Reconcile from authoritative business databases if event history is incomplete.

**Never assume events exist in the broker merely because config says 7-day retention.** Check actual earliest/latest offsets or milestones before starting.

### Step 3: Isolate the Replay Pipeline

Use a dedicated consumer group or rebuild job to avoid shifting live consumer offsets. Write results into **new tables/indexes** instead of overwriting live production views mid-rebuild.

~~~text
Live consumer group   ---> Active read model

Replay consumer group ---> Shadow read model
                              |
                        Full verification
                              |
                        Swap read alias/route
~~~

For systems unable to build side-by-side, arrange maintenance windows, backups, rollbacks, and blast-radius limits before resetting offsets or wiping existing data.

### Step 4: Enforce Appropriate Side-Effect Policy

Projection-only replays must strip or stub external side effects. If recovering missed real operations, work from a reconciled operation list with stable idempotency keys rather than trusting "the handler probably won't resend."

### Step 5: Pin Start, Cutoff, and Versions

Capture per-partition cutoffs (or equivalent sequence bounds), confirm handler compatibility with old event schemas, and record deployed code versions. For huge histories, start from a verified snapshot and replay forward.

### Step 6: Execute Under Control

Run with capped throughput, concurrency, and retries. Monitor consumer lag, error rates, broker latency, DB load, and queue depths. Live traffic must never degrade sharply because a replay saturates shared resources.

### Step 7: Verify Before Cutover

Compare total record counts, business totals, max versions, skipped events, DLQ counts, and checkpoint arrival at cutoff. For sensitive projections, spot-check samples by business ID.

### Step 8: Cut Over and Monitor

For shadow projections, cut over safely (e.g., swapping aliases/routes) and continue tailing live events without dropping records between cutoff and switch time. Keep rollback readiness during observation.

### Step 9: Record Evidence

Log scope, offset ranges, consumer version, counts of read/applied/skipped events, errors, reconciliation results, decision owners, and incidents. That makes future recoveries repeatable.

## 14. Kafka: Traps When Replaying Offsets

Kafka serves here as an example log system; exact behavior depends on version, client libraries, and cluster config.

### 14.1. Consumer Groups and Offsets

A consumer group with committed offsets resumes from its saved position per group rules. **`auto.offset.reset=earliest`** generally applies only when a group **has no valid committed offset**—it does not rewind an active group to the beginning.

Controlled replay approaches:

- Spin up a new consumer group and set the starting position.
- Use the **`seek`** API to target specific offsets.
- Reset a stopped group's offsets via operational tooling where cluster policy allows.

**Warning:** resetting offsets of a live group can make handlers reprocess events and trigger unintended side effects. Using an isolated group for rebuilds is usually much cleaner.

### 14.2. Retention and Earliest Offsets

A topic might hold offsets 2000–9000 while a consumer's checkpoint is 1500. If records before 2000 were deleted, Kafka cannot recover them from that topic. Use archives, snapshots, or authoritative sources.

When time and size retention both apply, inspect the actual **earliest available offset per partition** rather than guessing from retention days.

### 14.3. Partition Ordering

Kafka orders records within a partition by offset. If events for one aggregate hit multiple partitions, **no global order** lets you reconstruct state simply by sorting offsets. Use stable partition keys when per-aggregate order matters and enforce consumer version guards.

If replaying with multiple workers, ensure two workers never write state for the same aggregate out of order; version guards, fencing, or partition affinity may be necessary.

### 14.4. Compaction and Tombstones

Compacted topics can restore latest keyed state yet are **unsuitable** for rebuilding every historical occurrence. Tombstones can purge after their retention window; restoring from an overly old snapshot missing tombstones can resurrect deleted records in projections.

### 14.5. "Exactly Once" Must State Its Scope

Kafka transactions, idempotent producers, and Kafka Streams offer specific processing guarantees **within Kafka** when configured and run properly. They do not turn calls to Email Providers, Payment Gateways, or databases outside Kafka transactions into once-only external effects.

## 15. Schema Evolution and Replaying Old Events

Producers change event schemas over time. Consumers reading old records must know:

- How event types/versions are identified.
- Which fields did not exist or meant something else previously.
- Whether old default values still satisfy current business rules.
- Whether migrations/upcasters convert v1 into the current model.
- How enum names or currency units changed.
- Whether the schema registry keeps historical schemas for the whole replay window.
- How consumers handle missing or out-of-order events.

For example, older events stored amounts in major units while newer events use minor units plus currency. Parsing old events with new assumptions shifts values by orders of magnitude. **Never reinterpret history using current defaults** when business contracts changed.

Write *upcasters* translating historical event shapes into a unified consumer model without distorting original meaning, while preserving controlled access to original records for reconciliation.

## 16. Event Time, Processing Time, and Late Data

During replay, three timestamps diverge sharply:

| Timestamp | Meaning |
|---|---|
| **`occurredAt`** | When the event happened in the source system |
| **`publishedAt`** | When the event was published or received by broker |
| **`processedAt`** | When the consumer processed the event |

If an order from Nov 1 is replayed on Nov 11, **`processedAt` is Nov 11**, yet revenue/orders must aggregate under the **appropriate business date**, normally derived from verified event time. Summing into today's revenue based on processing time corrupts reports during replays.

For windowed stream processing, define late-event policies, watermarks, allowed lateness, and window state retention. Can closed windows update when late events arrive? If not, pipelines need explicit backfills or full window rebuilds.

Do not blindly trust event time either: producer clocks can skew, publishes can delay, or business effective dates may differ from emission time. Documentation must distinguish business timestamps from system timestamps.

## 17. Snapshots Speed Recovery Yet Introduce Risks

Suppose 100 million events take hours to replay. You can load an aggregate/projection snapshot at sequence 95 million and replay only subsequent events.

~~~text
Event history: 1 ......................... 100,000,000
                            |
                        snapshot
                      seq=95,000,000
                            |
                   replay 95,000,001 ...
~~~

Snapshots require:

- Exact sequence/offset markers showing which events are reflected inside the snapshot.
- Data model and snapshot-builder code versions.
- Checksums or integrity validation.
- Proof that snapshot state and checkpoint offsets align consistently.
- Policies for retiring/rebuilding stale snapshots.
- Handling of tombstones and data deletion requests.

If a snapshot captures mid-batch while the checkpoint saves end-of-batch, replay **skips** events omitted from the snapshot. Conversely, an older checkpoint **re-applies** events. Snapshot/checkpoint generation must ensure consistent cuts or rely on strongly idempotent consumers.

## 18. Data Deletion, Privacy, and Replay

Retaining events forever is **not always legal or safe**. Events can carry names, emails, addresses, transactions, or personal data. Systems must comply with applicable retention and right-to-erasure policies.

Design questions:

1. Which events must persist for reconciliation, and which can use minimal data?
2. Can personal data be kept outside event payloads, tokenized, or crypto-shredded?
3. When handling deletion requests, how are archives, backups, DLQs, snapshots, and analytics updated?
4. Could replaying an old archive **resurrect deleted user data** in a rebuilt read model?
5. Are tombstones, deletion registries, or denylists integrated into rebuild pipelines?
6. Who is authorized to access historical data and trigger replays?

Never assume deleting a row in production DB suffices while brokers, archives, and projections keep copies. Plan deletion across the entire data lifecycle and test that replays never resurrect erased information.

## 19. When Retention Falls Short: Recovery Plans

Hypothetical scenario:

~~~text
Broker retains events for ~72 hours.
Inventory Analytics consumer goes down for 5 days.
Earliest available offset surpassed consumer checkpoint.
~~~

The consumer **cannot simply resume** and catch every missed event. Options:

- Replay from an archive/event store holding complete historical events.
- Restore a snapshot from a valid point and catch up on remaining log data.
- Reconcile and rebuild from authoritative business databases.
- When no complete source remains: declare a **data gap**, quantify impact, and execute backfill plans instead of claiming full recovery.

For tax, invoicing, or critical reporting, never silently fill missing days with zeros. Identify authoritative sources and flag unreconciled gaps.

## 20. Transient Retries vs. Historical Replays Need Separate Policies

Messages failing on transient dependencies can retry with bounded backoff. Messages failing due to schema incompatibility need code/schema fixes; retrying identical data thousands of times wastes resources.

| Situation | Handling Approach |
|---|---|
| Transient HTTP 503 | Bounded retries, backoff with jitter |
| Rate limit 429 | Honor `Retry-After` when present and cap total load |
| Legacy schema parse error | Halt/DLQ, add compatibility or upcaster |
| Business invariant violation | Isolate and investigate; no blind retries |
| Projection-repair replay | Scoped re-read with side effects disabled |
| Resending missed notifications | Reconcile intents + provider status; never bulk resend blindly |
| Consumer down past retention | Recover from archive/snapshot or declare data gap |

Separate **poison messages** from **transient failures**. One poison message can stall a partition unless policy governs skipping, quarantining, patching, and replaying.

## 21. Testing Replay Safety

Do not test only that a consumer receives an event. Verify states and side effects after repeated execution:

| Scenario | Action | Expectation |
|---|---|---|
| Redelivery after commit | Crash after DB commit, before ack | No second business effect |
| Retry same `eventId` | Send event twice | Inbox/unique constraint prevents duplicate |
| Full projection replay | Rebuild new read model twice | Converges to identical final state per rules |
| Out-of-order events | Send version 3 then version 2 | Newer state is not overwritten by stale event |
| Missing event | Skip version 2, send version 3 | Gap detected if domain requires continuity |
| Legacy schema | Replay v1 when consumer expects v2 | Upcaster/compatibility handles properly |
| Notification replay | Replay `OrderPaid` | Does not blast duplicate emails unintentionally |
| Payment timeout | Provider succeeds, response lost | No double charge; reconciled cleanly |
| Expired inbox marker | Replay old event | Business safeguards prevent duplicate side effects |
| Replay from archive | Archive holds tombstones/deletes | Deleted records stay deleted |
| Consumer catch-up | Read to cutoff then tail live | Zero missed events at cutover boundary |
| Replay overload | Speed up historical read | Throttling, backpressure, and guardrails hold |
| Short broker retention | Earliest offset passes checkpoint | Missing data flagged; alternate recovery used |

### 21.1. Idempotency Testing Example

For event **`OrderPaid(eventId=evt-88, orderId=ord-10)`**:

1. Deliver event initially; system creates one `PAID` state.
2. Re-send event with the same `eventId`; no extra payment or email created.
3. Crash right after local DB commit yet before ack, then redeliver.
4. Verify database, outbox, and provider state still reflect **one logical operation**.
5. Send the same business operation with a different `eventId` to test operation-ID deduplication, not just `eventId` checks.

Testing only "handler returns success" misses dangerous side-effect bugs.

## 22. Observing Retention and Replay Execution

Metrics and logs to maintain:

| Metric | Meaning |
|---|---|
| Earliest/latest available offset per partition | Measures actual replayable history window |
| Consumer lag by time and record count | Detects lagging consumers |
| Topic/storage growth and cleanup | Tracks real retention, capacity, and costs |
| Replay throughput, checkpoints, estimated backlog | Tracks progress and ETA |
| Accepted/skipped/duplicated/failed event counts | Verifies completeness |
| DLQ volume/age and poison message counts | Spots unrecoverable errors |
| Projection mismatch / reconciliation errors | Measures accuracy of rebuilt views |
| External side-effect calls during replay | Catches unintended emails/webhooks/payments |
| Outbox pending age / retry count | Tracks unfinished outbound actions |
| Schema upcast failures | Catches incompatible historical events |
| Deleted data resurrected | Catches privacy/deletion violations after rebuilds |

Configure alerts and runbooks well before consumer lag risks crossing retention limits. Detecting loss after broker cleanup forces fallback to archives/snapshots.

Avoid putting high-cardinality `eventId`, `aggregateId`, or `customerId` into metric labels; record them in access-controlled logs/traces while keeping metric labels low-cardinality.

## 23. Decision Template for Topic Retention and Replay

~~~markdown
# Retention & Replay Contract: <topic or stream>

## A. Ownership and Purpose
- Producer and business capability:
- Event types / schema versions:
- Primary consumers:
- Sensitive data and access controls:

## B. Retention
- Broker / cleanup policy:
- Time-based retention:
- Size-based retention:
- Compaction/tombstones if enabled:
- Actual earliest available offset and monitoring:
- Archive/snapshot store and separate retention:
- Data deletion, backup, and compliance mechanisms:

## C. Event Contract
- eventId / aggregateId / aggregateVersion:
- Partition key and ordering:
- occurredAt / publishedAt:
- Schema registry and legacy-version reading:

## D. Consumption
- Delivery semantics:
- Ack/checkpoint after which step:
- Inbox/dedup scope and retention:
- Retry/backoff/DLQ policy:
- External side effects and idempotency:

## E. Replay
- Purpose and trigger conditions:
- Authorized operators:
- Source, scope, start point, and cutoff:
- Isolated consumer group / pipeline:
- Side-effect policy:
- Shadow projection and cutover method:
- Rate limits, guardrails, and stop conditions:
- Resume/checkpoint/rollback:
- Verification and reconciliation:

## F. Operations
- Dashboards, alerts, runbooks:
- SLAs/SLOs and recoverability:
- Accountable owner:
- Review date:
~~~

Values in this contract must match **actual configuration and observed behavior**, not wishful thinking. Without archives or long dedup windows, document recovery boundaries explicitly so consumers do not assume infinite replay.

## 24. Hands-On Exercise

An ordering system uses Kafka with three consumers:

- **`OrderSearch`** builds the search index.
- **`CustomerEmail`** sends emails whenever an order is paid.
- **`RevenueAnalytics`** aggregates revenue by business date.

Suppose `OrderEvents` has **7-day** time retention, yet high volume can trigger size-based deletion earlier. `OrderSearch` suffered a logic bug corrupting data starting 10 days ago; `CustomerEmail` and `RevenueAnalytics` stayed healthy. Already-sent emails must not be re-sent.

Tasks:

1. Explain why setting **`auto.offset.reset=earliest`** alone cannot rebuild the full 10 days.
2. Choose an appropriate recovery source: archive, snapshot, or authoritative Order DB. Explain how to verify zero data gaps.
3. Design a replay **only for `OrderSearch`**, covering consumer group, cutoff, shadow index, and cutover.
4. Show how to guarantee `CustomerEmail` never sends duplicate emails when `OrderEvents` are re-read.
5. If `RevenueAnalytics` ever needs rebuilding, explain **`occurredAt`** vs. **`processedAt`** so old revenue is not booked onto replay day.
6. If the broker already purged tombstones for a policy-deleted order, what must the system handle before activating the new index?
7. Propose three metrics and two stop conditions to operate replay safely.
8. Explain how to test redelivery after DB commit and before ack.

**Solution hints:** use a historical source spanning 10 days; build a shadow index with side-effect-free handlers; record per-partition cutoffs; reconcile record counts, states, versions, and deletions; swap aliases after catching up to live. If no authoritative source covers the whole window, explicitly report the unrecoverable data gap rather than declaring success.

## 25. Pre-Deployment Checklist

- [ ] Retention justified by business, recovery, and compliance needs.
- [ ] Understood broker/queue type and replayability after ack.
- [ ] Accounted for time retention, size retention, compaction, and cost.
- [ ] Alerts fire before consumer lag hits retention limits.
- [ ] Archives/snapshots or fallback procedures exist if broker logs fall short.
- [ ] Events carry explicit identity, schema versions, and ordering semantics.
- [ ] Consumers enforce idempotency and proper transaction boundaries.
- [ ] Dedup expiration policy covers late replays without repeating side effects.
- [ ] External side effects use outbox, idempotency, or reconciliation.
- [ ] Projection rebuilds stay separated from command-emitting workflows.
- [ ] Replays enforce scope, cutoffs, checkpoints, throttling, guardrails, and rollback.
- [ ] Legacy events and schemas have compatible reading paths.
- [ ] Tombstone policies prevent resurrecting deleted data.
- [ ] Tests cover duplicates, redeliveries, out-of-order, failures, and side-effect suppression.
- [ ] Reconciliation evidence collected before switching shadow projections live.

## 26. Takeaways

**Retention determines which history remains readable; replay determines how that history is read; reprocessing determines how the system changes when old events run again.** Brokers can redeliver identical messages, compacted topics can lack older events, and consumers can re-execute side effects after crashes. Reliable designs combine aligned retention policies, event identities, idempotency, data ownership, transaction boundaries, side-effect controls, archives/snapshots, observability, and replay runbooks. The goal is not merely restoring read views, but **preventing obsolete business actions from firing anew**.
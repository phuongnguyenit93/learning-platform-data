# Relaying the Outbox via Periodic Polling or CDC in Microservices

> **Context:** Software Design Architecture -> System Architecture -> Microservices -> Reliable Event Delivery.  
> **Topic:** Forwarding Transactional Outbox records from a service's database to a message broker using a **polling publisher** or **Change Data Capture (CDC)**.  
> **Learning Objectives:** Correctly explain the failure window between DB and broker, choose polling/CDC based on needs, build a retryable and observable relay, protect correctness against duplicates, ordering, replay, failover, and operate at production scale.

## 1. The Dual-Write Problem: Why Calling the Broker After DB Writes Is Not Enough

Suppose Ordering Service confirms an order:

~~~text
1. UPDATE orders SET status='SUBMITTED'
2. COMMIT database transaction
3. publish OrderSubmitted to message broker
~~~

If step 2 succeeds but step 3 fails, the order transitions while Inventory, Payment, and Analytics never receive notification. If you reverse the order and publish before COMMIT, the broker can receive an event even though the DB transaction ultimately rolls back.

Two write operations to **two independent systems** do not automatically form an atomic transaction. Common scenarios:

- Broker unavailable right after DB commit.
- Network timeout: broker stored the event, but the application missed the ACK.
- Process crash between the two operations.
- Application retries publishing and emits duplicate events.
- Broker overloaded, publisher lacks backpressure.
- Service deploy/restart while unpublished events exist.
- Event published before the source data actually commits.

**Transactional Outbox** closes the lost-event-intent window by writing **business state and the event record to be published within the same local database transaction**.

~~~text
Ordering Service
      |
      v
BEGIN DB TRANSACTION
  Update Order to SUBMITTED
  Insert OutboxEvent(OrderSubmitted)
COMMIT
      |
      v
Outbox table (durable)
      |
      +------ Polling Relay --------\
      |                              \
      +------ CDC Relay --------------> Message Broker
                                           |
                                 +---------+---------+
                                 |                   |
                           Inventory Consumer  Analytics Consumer
~~~

Polling and CDC are two different ways to **forward** committed outbox records. They do not change the core principle: **the business producer writes the outbox atomically with its state; the relay is responsible for publishing; the consumer tolerates re-delivery**.

## 2. Components and Responsibility Boundaries

| Component | Responsibility | Should NOT assume |
|---|---|---|
| Business Service | Check invariants, update state, write outbox in same transaction | Trying to guarantee DB and broker are one atomic write via two independent APIs |
| Outbox Table | Store durable event intent and metadata to emit | Being a place where any consumer arbitrarily edits business state |
| Polling Relay | Query unpublished records, claim, publish, mark status | Deciding on behalf of the owner which events are facts |
| CDC Connector/Relay | Read DB log changes and emit records/events to broker | Inferring all business semantics just by watching raw row changes |
| Message Broker | Store/distribute events to subscribers | Automatically guaranteeing exactly-once side effects on external DBs |
| Consumer | Process events, deduplicate, update own state | Assuming every event is delivered only once |
| Observability/Operations | Track backlog, age, failures, connector state, recovery | Marking events published without evidence of broker acceptance |

An outbox event is a **durable message-publishing intent** written alongside the domain transaction. Depending on design, the event may be a domain event, integration event, or outbound command. Clearly specify message type, recipients, schema, and business meaning.

## 3. What Does Transactional Outbox Guarantee?

In a DB supporting local transactions, the service executes:

~~~text
BEGIN
  Domain changes
  Outbox event insert
COMMIT
~~~

If the transaction rolls back, both domain changes and the outbox insert roll back together. If COMMIT succeeds, the outbox row exists for the relay to forward later, even if the service dies immediately.

This protects the property:

**Once business state is committed, the corresponding event intent has also been durably recorded in the same transaction.**

However, it **does not automatically guarantee**:

- The relay publishes strictly once.
- Every subscriber processes the event strictly once.
- A newly committed event appears instantaneously in the broker.
- Business event order is preserved if producers/relays run with uncontrolled concurrency.
- External API side effects roll back alongside the DB.
- Outbox rows live forever despite misconfigured retention/cleanup.
- The broker never loses data under weak durability/ACK settings.
- Consumers never skip events due to committing offsets before processing.

The suitable model in most real-world cases is **at-least-once publication + idempotent consumption**, with ordering and data recovery designed explicitly.

## 4. Two Common Forwarding Approaches

### 4.1. Polling Publisher

A worker runs periodically:

1. Reads a batch of outbox records in an unpublished state.
2. Claims or locks those records so other relays do not pick them simultaneously.
3. Publishes to the broker.
4. Waits for appropriate broker acknowledgement.
5. Marks published or records progress; on error, retries with backoff.
6. Cleans up old records after retention.

~~~text
Outbox DB
  |
  | SELECT pending (every interval)
  v
Polling Worker(s)
  |
  | publish with broker confirmation
  v
Message Broker
  |
  +--> Consumers
~~~

### 4.2. Change Data Capture (CDC)

A connector reads committed changes from the DB's transaction log (e.g., PostgreSQL WAL, MySQL binlog, or equivalent) and emits records/events through a pipeline.

~~~text
Outbox DB Transaction Log
          |
          v
CDC Connector
          |
          v
Transformation / Outbox Routing
          |
          v
Message Broker
          |
          v
Consumers
~~~

CDC generally avoids repeatedly scanning the outbox via queries, yet adds connector infrastructure, replication/log retention, offset/checkpoint management, and snapshot/cutover concerns.

**Either can be valid.** The choice depends on event latency, write scale, DB/broker infrastructure, operational capability, and consistency requirements.

## 5. Quick Comparison: Polling vs. CDC

| Criterion | Polling | CDC |
|---|---|---|
| Mechanism | SQL queries for waiting records | Reads committed changes from DB log |
| Latency | Tied to polling interval, load, and scheduling | Typically low when connector/log are healthy |
| DB Load | Queries, locks, status updates, index maintenance | Log streaming and replication overhead |
| Implementation Cost | Simpler when DB + workers already exist | More complex due to connectors, permissions, log ops |
| Scaling | Multiple workers, batches, SKIP LOCKED/leases | Connector tasks, DB-log sequencing, and broker partitions |
| Ordering | Easy to lose order under concurrent claim/publish | Source log ordered, yet downstream still needs keys/ordering |
| Retry | Custom state design, backoff, claims, DLQ | Connector retries, offsets, bad-record handling, consumer retries |
| Observability | SQL backlog/age, relay metrics | Connector status, source lag, log retention, sink lag |
| Recovery | Reclaim expired leases, republish pending | Resume from saved offset if WAL/binlog still available |
| Cleanup | Usually depends on PUBLISHED status | Can use retention/truncation per safe checkpoints |
| DB Support | Standard SQL/transactions/locking | Supported CDC features and log-read permissions |
| Main Risks | DB polling load, hot batches, lease duplicates | Log growth, connector outages, schema/DDL changes, snapshots |
| Best Fit | Small-to-medium systems, minimal ops, sec/min SLAs | High event volume, low lag requirements, existing CDC platform |

This table is a conceptual comparison. Real performance depends on the DB engine, indexes, broker, connector settings, commit rate, network, and operations.

## 6. Minimal Outbox Data Model

A schema might look like:

~~~sql
CREATE TABLE outbox_events (
    id                 UUID PRIMARY KEY,
    aggregate_type     VARCHAR(100) NOT NULL,
    aggregate_id       VARCHAR(150) NOT NULL,
    event_type         VARCHAR(150) NOT NULL,
    event_version      INTEGER NOT NULL,
    aggregate_version  BIGINT,
    partition_key      VARCHAR(200) NOT NULL,
    payload            JSONB NOT NULL,
    headers            JSONB,
    created_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    state              VARCHAR(20) NOT NULL DEFAULT 'PENDING',
    attempts           INTEGER NOT NULL DEFAULT 0,
    available_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at       TIMESTAMPTZ,
    last_error_code    VARCHAR(100),
    locked_by          VARCHAR(150),
    locked_until       TIMESTAMPTZ,
    claim_token        UUID
);
~~~

This is a PostgreSQL example for a **polling-oriented outbox**; a CDC-only outbox may omit `state`, `attempts`, lock fields, or `UPDATE published_at`. Do not include every column simply because the example schema has them.

### Key Fields

| Field | Meaning |
|---|---|
| id / eventId | Stable identity across retries and replays |
| aggregateId | Entity or aggregate of the event |
| aggregateVersion | Version of the source state, if applicable |
| eventType/eventVersion | Integration event contract |
| partitionKey | Keeps events of the same aggregate in the same ordering scope |
| payload | Content to publish; avoid unnecessary secrets |
| headers | Validated correlation/trace/tenant/schema metadata |
| createdAt | DB write time; used to measure age, not automatically commit order |
| state | PENDING, IN_PROGRESS, PUBLISHED, FAILED per polling state machine |
| attempts | Number of relay claims or publish attempts; must be clearly defined |
| availableAt | Retries must not run before this time |
| lockedBy/lockedUntil | Polling worker lease/ownership |
| claimToken | Prevents a worker that lost its lease from wrongly updating status |
| publishedAt | Evidence the app recorded broker acceptance, not necessarily consumer processing |

Do not put secrets in headers/payload. If payloads grow too large, design message size limits or references to storage with proper permissions, retention, and lifecycle controls; do not arbitrarily split events in ways that break atomicity and reliability.

## 7. Service Creates Outbox Row with Business Transaction

Example `SubmitOrder` command:

~~~text
Input:
  orderId = O-101
  commandId = cmd-submit-101

Database transaction:
  SELECT Order FOR UPDATE / optimistic concurrency
  Validate transition DRAFT -> SUBMITTED
  UPDATE Order status=SUBMITTED, version=version+1
  INSERT outbox OrderSubmitted(
      eventId=stableId,
      aggregateId=O-101,
      aggregateVersion=newVersion
  )
  COMMIT
~~~

Key points:

- **Check invariants before commit:** never let the application emit `OrderSubmitted` for an order still in `DRAFT`.
- **Local transaction:** outbox insert and domain update share the DB transaction.
- **Stable event identity:** if the command is retried, deduplicate at the command/business boundary so multiple events are not created for the same transition.
- **Version:** if business ordering matters, record `aggregateVersion`.
- **Payload snapshot:** event contents must reflect the committed transaction state, not be rebuilt from mutable data later.
- **Do not call the broker inside a long transaction** to force atomicity: slow networks hold DB locks/transaction resources, and broker publishes still have unknown outcomes.

If a service updates the DB first and inserts into the outbox in a second transaction, a dual-write gap remains. The outbox only delivers full value when **atomically committed** with the source truth.

## 8. Java/Spring: Writing Domain and Outbox in Same `@Transactional`

~~~java
@Service
public final class SubmitOrderService {
    private final OrderRepository orders;
    private final OutboxRepository outbox;

    public SubmitOrderService(
            OrderRepository orders,
            OutboxRepository outbox) {
        this.orders = orders;
        this.outbox = outbox;
    }

    @Transactional
    public SubmitOrderResult submit(
            String orderId, String commandId) {

        Order order = orders.loadForUpdate(orderId);

        if (order.isSubmitted()) {
            return SubmitOrderResult.alreadyApplied(order.getId());
        }

        order.submit();
        orders.save(order);

        OutboxEvent event = OutboxEvent.orderSubmitted(
                UUID.randomUUID(),
                order.getId(),
                order.getVersion(),
                commandId,
                order.snapshotForIntegration()
        );
        outbox.save(event);

        return SubmitOrderResult.submitted(order.getId());
    }
}
~~~

This snippet illustrates business types that are not fully defined. In production you must:

- Ensure the transaction manager uses the same datasource for domain and outbox.
- Protect command idempotency so retrying the same command does not create another event.
- Use optimistic locking or proper row locks.
- Avoid using a fresh random UUID to represent the same domain transition across retries that could produce multiple commits: the event ID must bind to the successful transaction and be stored durably, or business deduplication must block duplicate transitions.
- Account for `aggregateVersion`, unique constraints, and concurrency tests.
- Never rely on `@Transactional` if the outbox repository actually writes to another DB not participating in that transaction.

## 9. Why Not Publish Directly Inside `@Transactional`?

A common misconception:

~~~java
@Transactional
public void submit(String orderId) {
    orderRepository.submit(orderId);
    kafkaTemplate.send("orders", orderId, event);
}
~~~

Depending on configuration, `send` may be asynchronous. Even if the broker ACKs, the DB transaction can still roll back. If the DB commits and the broker publish fails/is unknown, the code does not automatically form an atomic write across both systems.

Broker/DB transaction mechanisms each have specific scopes and conditions. Unless using a supported distributed transaction protocol with its attendant complexity, **never claim two writes are one**.

Transactional Outbox chooses the trade-off: commit the local transaction first; publish asynchronously and possibly in duplicate, backed by durable proof for retries.

## 10. Polling: The Most Basic Mechanism

A single worker can run:

~~~sql
SELECT id, aggregate_type, aggregate_id, event_type,
       partition_key, payload, headers
FROM outbox_events
WHERE state = 'PENDING'
  AND available_at <= now()
ORDER BY created_at, id
LIMIT 100;
~~~

Then publish each record and mark `PUBLISHED` when the broker confirms.

However, a plain `SELECT` **does not claim exclusively**. Two relay instances can read the same batch and publish duplicates. Duplicates may be acceptable under at-least-once, but left uncontrolled, duplicate volume becomes large and wasteful.

Furthermore, `ORDER BY created_at` does not guarantee exact business commit order: clock differences, transaction timing, and concurrency can cause `createdAt` or sequence ID order to differ from `COMMIT` time. If per-aggregate ordering matters, additional safeguards are needed.

## 11. Multi-Worker Polling: Claiming via `SKIP LOCKED`

A common PostgreSQL approach is claiming a batch inside a transaction:

~~~sql
BEGIN;

WITH selected AS (
    SELECT id
    FROM outbox_events
    WHERE (
        state = 'PENDING'
        AND available_at <= now()
    ) OR (
        state = 'IN_PROGRESS'
        AND locked_until < now()
    )
    ORDER BY created_at, id
    FOR UPDATE SKIP LOCKED
    LIMIT 100
)
UPDATE outbox_events AS o
SET state = 'IN_PROGRESS',
    locked_by = :worker_id,
    locked_until = now() + INTERVAL '60 seconds',
    claim_token = :new_claim_token,
    attempts = attempts + 1
FROM selected AS s
WHERE o.id = s.id
RETURNING o.*;

COMMIT;
~~~

This is a reference pattern. In real PostgreSQL usage, parenthesize predicates accurately, test transaction isolation, indexes, and DB version. Choose a distinct claim token per batch or per row per ownership model, and hold the token in the worker to verify during updates.

**`SKIP LOCKED`** prevents workers from waiting on already-locked rows. Once the claim transaction commits, they can publish outside the DB transaction.

### Why Not Keep the DB Transaction Open While Calling the Broker?

Holding row locks from `SELECT` until broker ACK can:

- Increase DB connection hold times.
- Create long transactions, delaying vacuum/maintenance and raising contention.
- Cause timeouts or deadlocks.
- Reduce throughput.
- Turn a broker outage into DB pressure.

Lease-based claiming separates short DB transactions from network publishing, in exchange for handling lease expirations and duplicates.

### Claiming and Ownership

In a multi-worker environment, a record should only be updated to `PUBLISHED` when the worker still holds valid claim ownership. An illustrative statement:

~~~sql
UPDATE outbox_events
SET state = 'PUBLISHED',
    published_at = now(),
    locked_by = NULL,
    locked_until = NULL
WHERE id = :event_id
  AND state = 'IN_PROGRESS'
  AND claim_token = :claim_token;
~~~

If affected rows = 0, the worker may have lost its lease or another worker processed the record; investigate per policy instead of blindly overwriting.

## 12. Polling State Machine

~~~text
PENDING
   |
   | claim
   v
IN_PROGRESS
   |
   +---- broker ACK confirmed ----> PUBLISHED
   |
   +---- retryable failure -------> PENDING (availableAt in future)
   |
   +---- lease expired -----------> eligible for reclaim
   |
   +---- non-retryable issue -----> BLOCKED / QUARANTINED
~~~

State names may vary, yet semantics must be clear.

**PUBLISHED** means the relay observed the broker accept the message per configured ACK/durability rules. It does **not** mean all consumers have processed it successfully.

**BLOCKED/QUARANTINED** requires an owner and runbook; never delete silently. If a payload fails parsing or the serializer has a persistent bug, retrying every second creates a hot loop and obscures the root cause.

## 13. Polling Interval, Batch Size, and Latency

Simplified, an event committed right after a poll may wait nearly one interval to be noticed. Actual latency also includes:

\[
L_{\text{publish}} =
L_{\text{wait}} + L_{\text{claim}}
+ L_{\text{serialization}} + L_{\text{broker}}
+ L_{\text{mark}}.
\]

With a 1-second interval, p99 latency is not automatically under 1 second: backlog, slow DB queries, broker ACKs, and retries can all exceed it.

Parameters:

| Parameter | Impact |
|---|---|
| pollingInterval | Typical max wait between polls when there is no lag |
| batchSize | Rows claimed per turn; too large causes memory/network bursts |
| workerCount | Throughput and contention across relays |
| maxInFlight | Number of publishes awaiting ACK |
| publishTimeout | Bound on a single network operation |
| leaseDuration | Claim lifetime; must exceed processing time or be renewed |
| retryBackoff | Delay when the broker fails |
| jitter | Prevents workers from retrying simultaneously |
| dbPool/SQLTimeout | Protects DB from a stalled relay |
| cleanupRetention | Outbox size, investigation and replay capability |

Never set a tiny interval without an indexed query, which would force continuous full scans on a table with millions of rows.

## 14. Indexing, Partitioning, and Housekeeping for Polling

An illustrative index:

~~~sql
CREATE INDEX idx_outbox_pending
ON outbox_events (available_at, created_at, id)
WHERE state = 'PENDING';

CREATE INDEX idx_outbox_expired_lease
ON outbox_events (locked_until, id)
WHERE state = 'IN_PROGRESS';
~~~

No single index is universally optimal for every workload. Query predicates, `ORDER BY`, data distribution, and state transitions dictate the execution plan. Measure `EXPLAIN/ANALYZE`, DB CPU, I/O, lock waits, table bloat, and vacuum overhead.

Cleanup:

- Only delete `PUBLISHED` rows after a retention period sufficient for investigation and reconciliation.
- Do not delete `PENDING`, `IN_PROGRESS`, or `BLOCKED` simply because `createdAt` is old.
- Partition tables by day/week to drop eligible data cleanly.
- If longer auditing is required, move processed metadata/payloads to a secure archive.
- Ensure DB/outbox restore procedures remain consistent with broker replay.
- Prevent cleanup jobs and relays from fighting over locks or deleting rows still in scope.

A growing outbox backlog can place heavy load on the primary database. Set SLOs on oldest pending age and storage size, not just CPU/5xx.

## 15. Publish Acknowledgement: When to Mark `PUBLISHED`?

Suppose a worker calls the broker:

~~~text
Worker ---- publish(eventId=E100) ----> Broker
Worker <--- broker ACK confirmed ----- Broker
Worker ---- UPDATE outbox PUBLISHED --> DB
~~~

Verify ACK semantics:

- Kafka: acknowledgement/producer delivery result and durability configuration as required.
- RabbitMQ: publisher confirms and appropriate unroutable-message handling.
- Cloud queues: API send acknowledgement and queue durability contract.
- Bridges/proxies: does ACK mean the destination broker accepted it, or only that the proxy received it?

Marking published **before** receiving confirmation risks losing events if the broker did not actually store them. Marking after confirmation still leaves a duplicate window because the worker can crash before the DB update.

This is an intentional trade-off: **prioritize never dropping event intent, accept duplicate possibility**, and resolve duplicates at consumers.

## 16. Three Failure Windows to Memorize

### A. DB Commit Succeeds, Relay Has Not Published

~~~text
Business + outbox COMMIT
Relay not yet run
Service/worker crashes
~~~

The outbox row remains durable. Upon restart, a worker can find and publish it. This is the primary benefit.

### B. Broker Received Event, Relay Crashes Before Marking `PUBLISHED`

~~~text
Broker stores event E100
ACK is received (or lost)
Relay crashes before DB mark
~~~

After restart, the row may still be `PENDING` or have an expired lease, so a worker republishes E100.

**Result:** the broker may hold duplicates. Consumers must deduplicate using stable `eventId` or business operation ID.

### C. Relay Marks `PUBLISHED`, Yet Broker Did Not Actually Persist

~~~text
Relay marks PUBLISHED too early
Broker rejects/loses after the mark
~~~

Risks permanently losing the event from normal retry paths. Avoid this by waiting for proper broker confirmation and using appropriate infrastructure guarantees.

Do not set status to Published merely because code called `send()`. With asynchronous APIs, respect future/callback completion and broker ACK semantics.

## 17. Lease Expiration and "Zombie" Workers

A worker claims a row with a 60-second lease, then the broker publish hangs for 90 seconds. Another worker sees the expired lease and reclaims the record. Both workers may publish the same event.

This is not necessarily a correctness bug if duplicates are handled. However, prevent the old worker from **writing wrong state** after losing its lease.

Measures:

- Per-attempt claim token or fencing generation.
- Conditional `UPDATE` checking `claim_token`.
- Lease duration based on worst-case publish, or heartbeat/renewal.
- Broker publish timeouts so in-flight calls do not hang indefinitely.
- Bounded concurrency and backpressure.
- Stable `eventId` for consumer deduplication.
- Metrics for lease expirations and duplicate publish attempts.

Fencing tokens only protect updates **where the token is actually checked**; they do not stop the broker from receiving two publishes. Preventing duplicate side effects still requires downstream idempotency.

## 18. Retry/Backoff on Publish Failure

Do not retry infinitely in a tight loop. A policy may include:

- Retryable error classification (broker unavailable, throttling, temporary network).
- Max attempts or max elapsed time before quarantine/manual intervention.
- Exponential backoff + jitter.
- Publish timeouts and circuit breakers.
- Global relay rate limits when the broker or DB is overloaded.
- Separating permanent serialization/schema errors from transient connectivity errors.
- Never deleting unpublished events simply for aging out; if a business deadline passes, decide and audit.
- Alerting when retry backlogs threaten business event propagation SLAs.

Reference formula:

\[
d_k = \min(d_{\max}, d_0 \cdot 2^{k-1}),
\]

with jitter to avoid relays piling load simultaneously. Choose delays based on event delivery SLOs and broker recovery capabilities.

### Illustrative Table

| Attempt | Max delay before next attempt | Action |
|---:|---:|---|
| 1 | 1 second | Transient retry |
| 2 | 2 seconds | Transient retry |
| 3 | 4 seconds | Transient retry |
| 4 | 8 seconds | Transient retry |
| 5 | 16 seconds | Check deadline/budget |
| Exhausted | Per policy | Quarantine/alert/controlled redrive |

Do not treat these numbers as production defaults. A critical payment authorization event may need a different policy and on-call response than an email notification.

## 19. Java: Polling Relay at the Algorithmic Level

Java pseudocode, independent of any specific broker:

~~~java
public final class PollingOutboxRelay {
    private final OutboxStore outboxStore;
    private final EventPublisher publisher;

    public void tick() {
        List<OutboxClaim> claims = outboxStore.claimBatch(
                100,
                Duration.ofSeconds(60)
        );

        for (OutboxClaim claim : claims) {
            try {
                // Must wait for genuine broker confirmation
                publisher.publishAndAwaitAck(
                        claim.partitionKey(),
                        claim.eventId(),
                        claim.payload(),
                        Duration.ofSeconds(10)
                );

                outboxStore.markPublishedIfClaimMatches(
                        claim.eventId(),
                        claim.claimToken()
                );

            } catch (RetryablePublishException e) {
                outboxStore.scheduleRetryIfClaimMatches(
                        claim.eventId(),
                        claim.claimToken(),
                        computeBackoffWithJitter(claim.attempt())
                );

            } catch (NonRetryablePublishException e) {
                outboxStore.quarantineIfClaimMatches(
                        claim.eventId(),
                        claim.claimToken(),
                        e.errorCode()
                );
            }
        }
    }
}
~~~

Interfaces, exceptions, fields, and methods are illustrative; define them in the real application.

Design notes:

1. `claimBatch` uses a short DB transaction.
2. `publishAndAwaitAck` has timeouts and backpressure.
3. Marking `PUBLISHED` checks `claimToken` to guard against lost leases.
4. Do not discard an event if the `markPublished` DB update fails: the publish may have succeeded and needs safe retry.
5. Include a shutdown hook to stop claiming new work and drain in-flight operations within a deadline.
6. Emit per-stage metrics and worker identity.
7. Batches may be processed in parallel across distinct aggregates; per-aggregate ordering requires its own policy.

## 20. Java/Spring: Scheduled Polling and Its Limits

A worker can use `@Scheduled`:

~~~java
@Component
public final class OutboxSchedule {
    private final PollingOutboxRelay relay;

    public OutboxSchedule(PollingOutboxRelay relay) {
        this.relay = relay;
    }

    @Scheduled(fixedDelayString = "1000")
    public void poll() {
        relay.tick();
    }
}
~~~

This example is **not production-ready**: running multiple replicas, executor concurrency, DB locking, relay failures, broker confirms, shutdown/retries, and metrics still need to be designed.

Never place SQL queries, broker publishes, and DB `UPDATE`s inside one long `@Transactional` method just to feel atomic. The broker does not join the local DB transaction.

### When a Single Simple Worker Is Enough

Systems with low event rates, multi-second publication SLOs, low database load, and no CDC platform can start with a single polling worker. Even with one worker, you still need:

- Consumer idempotency.
- Crash durability.
- Indexes for querying pending rows.
- Error/retry states.
- Alerts for backlog and oldest age.
- Defined behavior on deploy/restart.

Do not switch to CDC just because polling looks "less modern"; measure actual need.

## 21. CDC: Reading Committed Logs Instead of Scanning Tables

CDC typically reads changes from the database transaction log. In PostgreSQL, logical decoding informs connectors of committed changes via WAL. In MySQL, CDC can read the binlog when properly configured and authorized.

A general pipeline:

~~~text
Application transaction
  |
  +--> business row changes
  +--> INSERT outbox row
  |
  v
Database commit / transaction log
  |
  v
CDC source connector
  |
  v
Outbox event routing / transformation
  |
  v
Message broker topic
  |
  v
Consumer group
~~~

CDC should not treat raw DB change events as public integration events if table/column fields lack business semantics. An Outbox Event Router or transformation layer picks columns like `eventId`, `aggregateType`, `aggregateId`, `type`, and `payload` to build the message contract.

CDC fits well when you want to reduce SQL polling, already run a Debezium/Kafka Connect platform, or require low publication lag. In return, you must operate connectors, replication slots, log retention, schema changes, offsets, and destination availability.

## 22. Designing a CDC-Oriented Outbox

A CDC schema can be minimal:

~~~sql
CREATE TABLE outbox_events (
    id UUID PRIMARY KEY,
    aggregate_type VARCHAR(100) NOT NULL,
    aggregate_id VARCHAR(150) NOT NULL,
    event_type VARCHAR(150) NOT NULL,
    event_version INTEGER NOT NULL,
    aggregate_version BIGINT,
    payload JSONB NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
~~~

Notes:

- `INSERT` outbox and domain updates share the same local transaction.
- CDC reads committed `INSERT`s.
- Connector/transformation selects routing key, topic, and headers.
- Outbox rows are typically **append-only** for event intent. Polling status `UPDATE`s are unnecessary.
- Deleting outbox records makes CDC see `DELETE`/tombstone or technical events depending on the connector; configure routes/filters so cleanup does not turn into business events.
- Retention cleanup is only safe after verifying the CDC connector has passed the relevant log position; do not delete rows prematurely while the connector has not snapshotted or caught up.
- If an initial snapshot occurs, distinguish historical already-published rows from rows needing replay.

Do not share a single schema across polling and CDC without accounting for how CDC handles `UPDATE`/`DELETE`, row filters, and duplicate messages.

## 23. Debezium and Outbox Event Router: Conceptual Role

A common deployment combines:

1. PostgreSQL/MySQL transaction logs.
2. Debezium source connector.
3. A transform recognizing outbox rows and converting them into integration events.
4. Kafka topics per aggregate type/event routing.
5. Idempotent consumers.

Example outbox row:

~~~json
{
  "id": "b8f3a111-60d0-4d53-9b50-2d79113e74e1",
  "aggregate_type": "Order",
  "aggregate_id": "O-101",
  "event_type": "OrderSubmitted",
  "event_version": 2,
  "aggregate_version": 8,
  "payload": {
    "orderId": "O-101",
    "status": "SUBMITTED"
  }
}
~~~

A target message might be mapped as:

~~~text
topic: domain.orders
key: O-101
headers:
  eventId: b8f3a111-60d0-4d53-9b50-2d79113e74e1
  eventType: OrderSubmitted
  eventVersion: 2
value:
  {"orderId":"O-101","status":"SUBMITTED"}
~~~

This is a logical model, not a version-specific connector configuration. Field names, SMT config, serialization, and routing properties depend on the Debezium/Kafka Connect version in use; consult its documentation and test accordingly.

Do not assume Debezium turns arbitrary table mutations into semantically accurate domain events on its own. Business services must still create semantically sound outbox records.

## 24. Initial CDC Snapshots and the Historical/Current Boundary

A new connector typically must decide what existing rows to read before streaming begins:

- Read only changes after a specific log position?
- Snapshot the entire existing outbox table?
- Which records were already published by a legacy system?
- Do unpublished records need backfilling after migration?
- Will duplicates occur between snapshot and streaming phases?
- Are old records' schemas still compatible with consumers?

If an outbox table already holds one million `PUBLISHED` records from an older relay, enabling a full-table CDC snapshot and re-emitting them can trigger massive duplicate side effects.

Strategies:

1. Start CDC only from a controlled cutover point once all older events are processed/verified.
2. Use a new table or new event stream for the CDC outbox.
3. Use migration markers/filters and a controlled replay procedure.
4. Optionally snapshot specifically unpublished rows and verify data.
5. Evaluate retention and log-position start capabilities against the actual DB/connector.
6. Document event IDs and idempotency whenever overlap occurs.

Every strategy needs proof of **zero lost events** during the cutover window; where duplicates are accepted, consumers must be idempotent.

## 25. CDC Offsets and Database Log Retention

CDC connectors typically persist read progress in an offset/checkpoint store. Upon restart, they resume from the saved position if the required transaction log remains accessible.

If the connector stops for a long time:

~~~text
DB keeps writing
CDC connector is down
WAL/binlog accumulates
Replication lag grows
Storage pressure increases
~~~

Risks:

- PostgreSQL replication slots can retain WAL until disks fill if the connector stops or fails to advance.
- MySQL binlog retention can purge segments needed for resumption, causing errors or forcing a resnapshot.
- Permission or network issues prevent the connector from reading logs.
- DB failover, upgrades, or replication topology changes affect log positions.
- If sink/broker slows down, source connector backpressure and offset lag climb.
- Connector recovery can replay a window of records, creating duplicates.

Monitor **log retention headroom, connector lag, replication slot/binlog size, and source DB disk**, alerting before transactional workloads are impacted. CDC reduces SQL polling, but is not free on source infrastructure.

## 26. CDC Transaction Ordering and Its Limits

Within a single DB log, CDC reflects committed change order per the log's mechanism; this helps preserve source publication order.

However:

- Two transactions modifying the same aggregate can race; the domain needs `aggregateVersion`/optimistic locking.
- Outbox routing across multiple topics/partitions lacks global ordering.
- Connectors can retry/replay on restart.
- Consumers using worker pools can commit v9 before v8 even when the broker stored them in order.
- Topic/partition count migrations alter key routing scopes.
- Multi-database business flows do not automatically create transaction order across services.
- Without version/causation in event payloads, consumers struggle to verify semantics when messages arrive out of order.

**Commit-order observation** does not equal **end-to-end business side-effect order**. Sensitive workflows still need keys/aggregate versions, idempotency, and concurrency control at consumers.

## 27. Routing by Aggregate Key

To improve per-aggregate ordering:

~~~text
Outbox:
  aggregateType = Order
  aggregateId = O-101
  eventType = OrderSubmitted
  aggregateVersion = 8

Broker:
  topic = domain.orders
  key = O-101
~~~

Events for the same order route to the same partition under a consistent partitioner and partition count. Yet:

- Identical keys do not fix a publisher emitting out-of-sequence domain events.
- Increasing partition counts can remap keys during transitions.
- Kafka does not guarantee total order across partitions.
- Asynchronous consumer handlers can scramble completion order.
- Retries/DLTs pulling event v8 out of the main flow let v9 run ahead.
- Multiple outbox relay workers can claim v8/v9 and publish out of order without per-key ordered publication.

Publish an explicit **ordering scope** contract rather than vaguely stating "events are ordered." Where events are independent or commutative, throughput may take precedence over strict ordering.

## 28. Polling and Ordering: The Multi-Worker Weakness

Example:

~~~text
Outbox:
  O-101 v7  -> claimed by Worker A
  O-101 v8  -> claimed by Worker B

Worker A broker timeout 10 seconds
Worker B publishes v8 in 50 ms
~~~

Even with `ORDER BY createdAt`, event v8 can enter the broker before v7. `SKIP LOCKED` distributes work across workers, yet **does not guarantee ordered publication for the same aggregate**.

Strategies:

- Single sequential relay worker if load is small enough.
- Partition outbox ownership by aggregate key, each key having a serial queue.
- Claim by aggregate rather than arbitrary rows; at most one active worker per key.
- Use sequence guards and do not publish v8 until v7 is confirmed or routed to recovery.
- Consumer-side `aggregateVersion` and durable gap handling, if business rules allow.
- Use CDC with transaction-log ordering and proper routing, while still verifying downstream semantics.

Do not assume database auto-increment IDs or `createdAt` always match commit order under concurrent transactions. Identify a **reliable domain sequence source** if strict ordering is required.

## 29. Broker Keys, Topics, and Schema Evolution

An event contract must decide:

| Field | Example | Question |
|---|---|---|
| eventId | UUID | How long is idempotency deduplication retained? |
| type | OrderSubmitted | Does it have stable business meaning? |
| eventVersion | 2 | How do older consumers handle newer versions? |
| aggregateId | O-101 | What is the partitioning and ordering scope? |
| aggregateVersion | 8 | Is it contiguous in the stream subscribers see? |
| occurredAt | ISO-8601 | Is this event time or DB recorded time? |
| correlationId | checkout-55 | How is the workflow traced? |
| payload | JSON/Avro/Protobuf | Any PII, size limits, schema registry? |
| tenantId | opaque reference | How are access control and isolation enforced? |

Do not expose raw outbox table schemas as public contracts when consumers only need domain events. Payloads can be transformed into proper representations, provided transformations are versioned and recoverable without losing original event intent on schema errors.

When `eventVersion` changes, maintain compatibility tests, deprecation policies, and unknown-value handling. Relays can publish bytes pre-serialized at commit time to avoid newer code reinterpreting older data.

## 30. Consumer Idempotency: Key to Both Polling and CDC

Suppose a relay publishes event `E100` yet fails to record success. On retry, `E100` is published again.

The consumer should:

1. Check `eventId` or business operation key.
2. Enforce protection via unique constraints or idempotency state.
3. Perform domain mutations and processed markers in the same local transaction.
4. ACK/commit broker progress after durable outcome.
5. Handle external API side effects separately with idempotency keys/reconciliation.

An inbox table:

~~~sql
CREATE TABLE consumed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Logic example:

~~~text
BEGIN
  INSERT consumed_events (consumer, eventId)
  ON CONFLICT DO NOTHING

  if row already existed:
      COMMIT; ACK as duplicate
  else:
      apply domain state mutation
      insert outbox event if this consumer produces follow-up event
      COMMIT; ACK
~~~

All DB updates must share the transaction so that if a domain mutation fails, the inbox marker rolls back as well. Under parallel processing, unique constraints and transaction isolation must stop two handlers from executing side effects simultaneously.

**Exactly-once is a scoped guarantee.** Do not infer from CDC, Kafka transactional producers, or inboxes that transactions on an external payment provider are automatically exactly-once.

## 31. Oversized Payloads, Serialization, and Schema Errors

An outbox row may contain an oversized payload or unserializable data. Such errors can be permanent for the current relay.

Requirements:

- Enforce event and header size limits.
- Validate schema/payload before committing the outbox where practical.
- Record explicit `eventVersion` and format.
- Prevent new serializers from unexpectedly failing to read older events in the backlog.
- Separate permanent schema errors from transient broker outages.
- Quarantine rows with `errorCode`, `eventId`, owner, and audit trail.
- Provide controlled migration/transformation of bad records while preserving originals.
- Enforce proper access controls since outboxes and DLQs often hold sensitive data.
- Never delete an event merely because a newly deployed relay's code is incompatible with it.

If schema conversion lives inside the relay, maintain versioned converters and contract tests; a bad deployment could otherwise break thousands of pending events that were valid when committed.

## 32. Polling Cleanup and CDC Retention: Do Not Clean Too Early

### Polling

Never delete rows before broker confirmation is durably recorded in the DB. If a cleanup job deletes `PENDING` or `IN_PROGRESS` rows by `createdAt` instead of state/retention, event intent can be lost.

An illustrative policy:

~~~text
PENDING: keep until published or explicitly resolved
IN_PROGRESS: reclaim after lease expiration if needed
BLOCKED: keep for investigation/redrive
PUBLISHED: retain for 7 days; then archive/delete by policy
~~~

### CDC

Do not rely solely on `publishedAt` if a CDC-only outbox omits it. Track which log position the connector has already consumed alongside the retention/snapshot strategy.

If `DELETE`s on the outbox table generate CDC events, transformations must explicitly ignore deletes/tombstones, otherwise cleanup emits spurious non-business events.

### Recovery and Audit

Financial or compliance-related events may need longer metadata/audit retention. Keeping full payloads in the OLTP DB forever increases storage and security blast radius. Separate audit archives/trace metadata according to policy and legal requirements.

## 33. CDC Connector Outages and DB Failover

When the CDC connector is down while the DB service keeps writing to the outbox:

- DB transactions can still commit.
- Publication lag grows.
- Transaction logs may be retained, creating disk pressure.
- Consumers stop receiving new events; async workflows remain pending.
- On connector recovery, backlogs can burst into the broker.
- The connector may replay events from an older checkpoint.
- On DB failover, log positions/slots/permissions must be restored per topology.

Runbook:

1. Check connector status and source/sink connectivity.
2. Inspect replication slot/binlog/WAL retention and disk usage.
3. Determine the latest saved offset/checkpoint.
4. Check broker capacity and consumer lag.
5. Restore the connector via the DB- and version-supported procedure.
6. Throttle backfill throughput if needed to protect production workloads.
7. Monitor duplicates, gaps, and event age.
8. If log segments were lost, plan a resnapshot/reconciliation from the outbox and source of truth instead of resetting offsets arbitrarily.
9. Close the incident only with proof that missing events recovered.

Never drop a replication slot just to free disk space and assume the connector will resume at the same position. Doing so can break continuous streaming and requires a recovery plan.

## 34. Evaluating Whether CDC Fits the Source Database

Before adopting:

- Does the DB reliably support reading committed change logs?
- Are permissions available to enable logical replication/binlog and manage slots?
- Can DBA/Platform teams monitor log retention?
- Do DB failovers/backups support connector resumption?
- Does the connector use least privilege with managed secrets?
- Are schema DDL changes and column type evolutions compatible?
- Is an initial snapshot required?
- Are max retention, disk, and replication lag limits defined?
- Are broker/sink quotas sufficient when backlogs drain?
- Have end-to-end tests covered broker unavailability, connector restarts, and failovers?

CDC is not "zero impact on the DB." Log generation and retention, replication buffers, snapshot reads, and connector metadata all carry operational cost.

## 35. Hybrid: Phased Transition Between Polling and CDC

A system might start with polling and later move to CDC as traffic grows. Running two relays publishing the same outbox table concurrently without coordination creates duplicates and can break ordering.

A migration strategy:

1. Identify which rows the polling relay has already processed.
2. Pick a cutover boundary with matching event IDs and DB checkpoint/transaction position.
3. Ensure no gap between polling's last event and CDC's first event.
4. Where overlap occurs, consumers must be idempotent and duplication must be measured.
5. Use planned connector snapshot modes/filters instead of replaying all `PUBLISHED` history.
6. Run a canary topic/consumer without side effects or shadow comparison if appropriate.
7. Maintain only one live publication owner at a time unless explicitly designed for dual-run.
8. Monitor source-to-broker event parity, event age, and `aggregateVersion` gaps.
9. Rollbacks must track which events were already published rather than blindly turning polling back on.
10. Retire the legacy relay and cleanup fields once sufficient evidence exists.

Never rely solely on `createdAt` timestamps to define an exactly-once boundary under concurrent transactions and clock skew. Control markers, outbox sequences, checkpoints, and reconciliation may be required.

## 36. Distributing to Multiple Brokers or Destinations

A single outbox row might need delivery to Kafka and another integration endpoint. Complexity increases:

~~~text
Outbox event E100
    |
    +--> Kafka cluster A
    |
    +--> Message queue B
    |
    +--> Partner webhook C
~~~

With only a shared `state=PUBLISHED`, you cannot tell which destinations accepted it. Use **per-destination delivery records**, each with its own status/attempts/checkpoint, or publish one canonical event first and bridge out to other destinations.

To avoid new dual-writes:

- One authoritative event stream as the distribution source where suitable.
- Per-destination delivery state and idempotency.
- Per-sink retry policies.
- Per-destination lag/health observability.
- Never assume one broker ACK means other brokers received it.
- Protect data residency/permissions during fan-out.

When an event has many subscribers, **broker fan-out** is usually better than having the producer/relay track every consumer individually. When spanning multiple broker systems, bridging architecture must keep ownership clear.

## 37. Polling Throughput and Backpressure

Suppose the DB writes 2,000 outbox events/sec while polling workers only publish 1,500 events/sec in total. The backlog grows on average by:

\[
2{,}000 - 1{,}500 = 500 \text{ events/sec}.
\]

After 10 minutes:

\[
500 \times 600 = 300{,}000 \text{ events}.
\]

Even without relay errors, the system is falling behind. Left unchecked, oldest event age grows and the outbox table bloats.

Solutions:

- Increase relay throughput within DB and broker limits.
- Use batch claiming/publishing with appropriate `maxInFlight`.
- Scale parallel workers across independent aggregates.
- Optimize indexes/query plans and connection pooling.
- Reduce payload/serialization overhead where possible.
- Isolate high-volume events into separate pipelines.
- Adopt CDC if polling overhead is genuinely the bottleneck.
- Throttle producers or prioritize business-critical events when backlog exceeds budget.
- Define alerts on production rate, publication rate, and oldest pending age.

Do not scale workers indefinitely if broker quotas or DB contention are the bottleneck. Backpressure must reflect real capacity on both sides.

## 38. CDC Lag Also Needs a Latency Budget

CDC pipeline latency decomposes into:

\[
L_{\text{CDC}} =
L_{\text{DB log availability}}
+ L_{\text{connector capture}}
+ L_{\text{transform}}
+ L_{\text{broker ACK}}
+ L_{\text{consumer wait}}.
\]

A "running" connector does not mean events reach consumers within SLO. Lag can arise from log reads, transformations, broker sends, topic partitions, or downstream consumer groups.

Set two separate SLIs:

- **Outbox publication latency:** from local DB commit to broker acceptance.
- **Business outcome latency:** from command/event to downstream business outcome.

If Inventory processes slowly, the outbox relay may be healthy while Orders still fail to complete. Conversely, healthy consumers still stall if the relay lags.

Connect both stages with traces/correlation IDs to separate publisher issues from consumer issues.

## 39. Observability: Metrics for Polling

| Metric | Meaning |
|---|---|
| outbox_pending_count | Waiting events |
| outbox_oldest_pending_age | Longest-waiting unpublished event |
| outbox_claim_rate | Work-claiming rate |
| outbox_publish_rate | Broker-acceptance rate |
| outbox_publish_failure_rate | Failure rate |
| outbox_retry_attempts | Retry distribution |
| outbox_in_progress_count | Currently claimed rows |
| outbox_expired_lease_count | Slow/crashed/timed-out workers |
| outbox_quarantined_count | Failed records needing manual handling |
| outbox_db_query_latency | DB polling cost |
| outbox_broker_ack_latency | Publish latency |
| outbox_cleanup_lag | Table bloat risk |
| relay_worker_count/health | Worker capacity |
| event_age_at_publish | Actual delay reaching broker |

Dashboards should show both **rate** and **age**. A queue of 1,000 events can be fine at 50,000/s throughput, yet dangerous if `oldest age = 2 hours` and the SLO is 30 seconds.

## 40. Observability: Metrics for CDC

| Metric | Meaning |
|---|---|
| connector_running/task_status | Is the connector running? |
| source_log_position_lag | Log reading position offset |
| source_commit_to_capture_lag | Time from commit to capture |
| sink_publish_latency/error | Is the broker receiving data? |
| replication_slot_retained_bytes | Retained log pressure |
| WAL/binlog disk usage | Storage risk |
| connector_restarts/rebalances | Stability |
| snapshot_progress | Initial load state |
| transform_failure_count | Schema/routing errors |
| source_to_sink_record_rate | Throughput |
| event_age_at_sink | Event age at emission |
| consumer_lag | Downstream progress |

Exact metric names depend on DB/connector versions. Build dashboards from metrics actually emitted by your system rather than assuming every connector shares metric names.

### Logs and Traces

Record:

~~~json
{
  "eventId": "b8f3a111-60d0-4d53-9b50-2d79113e74e1",
  "aggregateId": "O-101",
  "eventType": "OrderSubmitted",
  "relayMode": "POLLING",
  "workerId": "relay-2",
  "attempt": 3,
  "action": "PUBLISH_CONFIRMED",
  "durationMs": 112,
  "correlationId": "checkout-55"
}
~~~

Never log full payloads containing PII. Avoid using `eventId`/`aggregateId` as unbounded-cardinality metric labels; keep them in access-controlled structured logs/traces while aggregating metrics by error class/topic/service.

## 41. Alerts and Incident Priority

Actionable alerts:

- Oldest pending age exceeds business publication SLO.
- Publish failure rate spikes or broker unavailable.
- Pending count rises continuously while workers are active.
- Quarantined records appear for critical events.
- CDC source log retention headroom drops rapidly.
- Connector stopped/task failed or offsets stop advancing.
- `aggregateVersion` gaps appear after deploy/migration.
- Consumer duplicates spike abnormally.
- Relay DB query load degrades primary OLTP.
- A service continues committing business state while outbox publishing stops.

Priority must reflect **business impact**. An `OrderSubmitted` delayed 20 minutes before reaching Inventory may need immediate attention; an analytics aggregation event delayed 2 minutes may be less urgent.

Do not page merely because a counter increases during a planned backfill still inside SLO; yet never ignore a single blocked event representing a critical transaction.

## 42. Polling Relay Outage Runbook

1. Inspect `outbox_pending_count` and oldest age.
2. Verify whether source DB is healthy or under lock/CPU pressure.
3. Check worker status, deployments, connection pools, and logs.
4. Check broker availability, ACK latency, and throttling.
5. Inspect `IN_PROGRESS` rows with expired leases or stuck states.
6. Do not bulk-reset states before knowing which events already reached the broker.
7. Restore workers and let expired leases be reclaimed per policy.
8. Monitor duplicate rates and consumer idempotency.
9. Rate-limit backlog draining to prevent overload.
10. Confirm pending age drops and business workflows complete.
11. Investigate root cause; improve circuit breakers/indexes/retries as needed.

Never run `SQL DELETE FROM outbox_events WHERE state!='PUBLISHED'` to clear a backlog. That deletes domain-committed event intents.

## 43. CDC Outage Runbook

1. Determine whether the connector/task failed or is lagging, and check deployed version.
2. Check DB logs/replication slots/binlog retention and disk space.
3. Verify network, credentials, permissions, and connector offset store.
4. Check sink broker/quotas and transformation errors.
5. Identify committed source position, last durable offset, and potential gap range.
6. Restore the connector using DB/connector-supported procedures.
7. If required WAL/binlog segments were lost, do not resume at a random offset; plan a snapshot/reconciliation.
8. Measure event parity between outbox and broker (event IDs/checkpoints) within feasible scope.
9. Let consumers handle duplicates idempotently; watch for ordering gaps.
10. Prevent backlog flushing from overloading the broker/consumers.
11. Obtain proof of recovery up to current position before closing the incident.

A connector with `status=RUNNING` is not enough to prove zero lost events. Lag metrics and contract-based reconciliation are required.

## 44. Recovery from Backups, Restores, and Deployment Rollbacks

A tricky case: restoring a database to a snapshot from 10 minutes ago while the broker still retains events published after that snapshot.

After restore:

- Already-published outbox rows may reappear with `state=PENDING`.
- Rows newer than the snapshot may be missing from the restored DB.
- Domain state may lag behind events downstream already processed.
- Event IDs may be regenerated differently if the application retries workflows.
- CDC log positions/slots may no longer match pre-restore checkpoints.

An **end-to-end recovery plan** is needed, not just DB backups:

1. Assess the DB backup point and broker event commit point.
2. Retain `eventId`, `aggregateVersion`, and transaction sources for reconciliation.
3. Define how to rebuild state or compensate rather than blindly re-emitting.
4. Inspect CDC checkpoints/slots after failover/restore.
5. Consumers must be idempotent and enforce stale-event policies.
6. Audit all adjustments and potential mismatch windows.
7. Rehearse restore drills in a safe environment.

Outbox supports reliable normal publishing, yet does not turn DB restores and broker logs into a time-spanning atomic transaction.

## 45. Security and Sensitive Data

The outbox is a copy of business data inside the producer database. CDC adds a path moving data from logs to platforms outside the DB.

Requirements:

- Encrypt DB/broker connections per policy.
- Least privilege for polling workers (`SELECT`/`UPDATE` on exact tables).
- Least privilege for CDC connectors (required logical replication/binlog permissions, never default superuser).
- Secrets in a secret manager with rotation.
- Restrict which topics/tenants connectors may publish to.
- Separate connector operational privileges from business state modification privileges where possible.
- Minimize sensitive data in payloads/headers.
- Audit manual replays, redrives, and configuration changes.
- Design retention/privacy for outboxes, brokers, DLQs, and logs.
- Never export raw DB changes outside the outbox scope without approval.
- Guard payloads against code injection/schema bombs and enforce size limits.
- Verify tenant authorization at consumers rather than trusting self-reported `tenantId` in payloads.

Notably, a CDC connector configured to capture the entire DB instead of just the outbox can accidentally expose tables containing PII or secrets. Review table capture scopes and destination permissions.

## 46. Failure Testing: Tests More Important Than the Happy Path

| Test | Trigger | What to observe |
|---|---|---|
| DB rollback | Domain transaction fails | No committed outbox event exists |
| Crash after DB commit | Kill service before relay | Event persists and can be published |
| Broker unavailable | Relay cannot send | Pending/retry durably retained, not deleted |
| ACK lost | Broker stores, worker misses ACK | Duplicates may occur; consumer deduplicates |
| Crash after broker ACK | Kill relay before `markPublished` | Relay resends; business effect not duplicated |
| Two polling workers | Concurrent claims | No lost rows; bounded duplicates |
| Expired lease | Worker slower than lease | Zombie cannot overwrite newer claim state |
| Poison payload | Serializer cannot encode/decode | Quarantined/alerted, no tight retry loop |
| CDC restart | Connector down/restarted | Resumes or reconciles, no undetected gaps |
| WAL/binlog retention exhausted | Connector lag exceeds retention | Recovery procedure runs, no false resume claim |
| Schema migration | Outbox columns change | Connector/transform compatible or fails loudly |
| Key ordering | Competing v8/v9 publishes | Consumer protects state version |
| Backlog burst | Many events created quickly | Measured backpressure and SLO behavior |
| Cleanup crash | Cleanup runs alongside relay | Does not delete unsafe pending/in-progress rows |
| DB restore | Restore old snapshot | Reconciliation prevents wrong business state |
| Tenant isolation | Cross-tenant events | No cross-tenant leaks or writes |

Success must be judged across **event durability, event delivery, consumer business outcomes, and absence of unintended duplicates**, not merely whether the connector is alive.

## 47. Milestone Testing and Event Parity Reconciliation

A technical testing method in a test environment:

1. Commit N domain transactions with stable event IDs.
2. Verify exactly N outbox intents committed.
3. Stop the broker and start the relay to observe backlog growth.
4. Restore the broker.
5. Collect event IDs at the destination.
6. Compare the **set of unique event IDs** against outbox committed IDs.
7. Separately record duplicate counts and attempt distributions.
8. Verify consumer side effects occurred once per business key.
9. For ordering-critical aggregates, verify sequence monotonicity.
10. Re-test reconnect/rebalance/failover in another window.

Note: once broker retention and cleanup remove old data, parity must rely on logs/audits/metrics within the evidence window rather than assuming full history remains queryable forever.

## 48. Choosing Polling or CDC: Decision Framework

Write answers to each question:

1. What are average and peak event rates?
2. What is the p95/p99 publication latency SLO?
3. Can the primary DB handle additional polling read/update load?
4. Is there a team/platform to operate CDC connectors, WAL/binlog, and offset stores?
5. Is CDC supported by the DB engine and hosting provider in your environment?
6. If the connector goes down for hours, is log retention sufficient?
7. How strong does per-aggregate ordering need to be?
8. Can outbox records be append-only?
9. Are tracing, metrics, alarms, and incident ownership in place?
10. What are the outbox volume and retention/audit requirements?
11. During retries, are duplicates acceptable and are consumers already idempotent?
12. Are there multiple destinations or a single central broker?

### Suggestion Matrix

| Situation | Option worth considering |
|---|---|
| Small system, low event rate, lean ops team | Simple polling worker |
| Multi-second publication SLO, DB has spare capacity | Polling with indexes/batching |
| High event rate, polling burdens OLTP | CDC with well-operated platform |
| Very low lag needed, Debezium/Kafka Connect already present | CDC |
| DB disallows replication log access | Polling |
| Multiple topics, payloads need transforms/versioning | Either works; design routing/contracts explicitly |
| Strict per-aggregate order with multiple publishers | Must address sequencing/serialization under either mode |
| Legacy polling migrating to CDC | Cutover with checkpoints/parity, not blind dual-publish |

There is no rule saying "CDC is always better than polling." A relay with fewer moving parts that is easy to test and meets SLOs can be the optimal choice.

## 49. Architectural Design Template for Polling

~~~text
Service:
  Ordering

Business transaction:
  Order state change + outbox INSERT in same database transaction.

Outbox:
  Stable UUID eventId, orderId partitionKey,
  eventVersion and aggregateVersion, payload snapshot.

Relay:
  2 workers.
  Bounded batch, SKIP LOCKED claim, per-row lease token.
  Broker ACK required before PUBLISHED update.
  Retry with backoff and jitter.
  Permanent serializer failures quarantined.

Ordering:
  Per-Order delivery preferred.
  Version guard in consumer; no claim-order guarantee assumed.

Cleanup:
  Retain PUBLISHED per business/audit policy.
  Never delete pending or unresolved events silently.

Observability:
  Pending count, oldest age, publish/ACK latency,
  retry rate, lease expiry and duplicate detection.

SLO:
  Outbox publish latency measured at source commit -> broker ACK.

Runbook:
  Recovery from broker outage, stuck leases,
  backlog, deployment and DB restore.
~~~

Worker/batch/lease parameters must be sized via benchmarking, not copied fixed from a template.

## 50. Architectural Design Template for CDC

~~~text
Service:
  Ordering

Business transaction:
  Order state change + outbox INSERT in same database transaction.

Source:
  PostgreSQL with supported logical decoding.
  Outbox table filtered explicitly.
  Change log retention and replication slot monitored.

Connector:
  CDC source + outbox event transformation.
  Durable offset/checkpoint store.
  Versioned connector configuration and managed secrets.

Destination:
  Kafka topic domain.orders.
  Message key orderId.
  eventId/type/version included in headers or payload.

Snapshot:
  Explicit initial snapshot/cutover policy.
  No accidental replay of old published history.

Ordering:
  DB commit log order within source scope.
  Consumer aggregateVersion and idempotency still required.

Recovery:
  WAL retention headroom alerts, connector restart,
  failover and resnapshot/reconciliation runbook.

Observability:
  Connector lag, log retained bytes, transform errors,
  broker ACK and consumer business outcome SLO.
~~~

CDC pairs well with an append-only outbox when implemented with discipline, yet picking a connector does not transfer correctness responsibility to infrastructure.

## 51. Business Scenario: `OrderSubmitted` to Inventory

Ordering submits Order `O-101`:

~~~text
Ordering DB transaction:
  orders[O-101] = SUBMITTED, version=8
  outbox[E101] = OrderSubmitted(O-101, version=8)
COMMIT

Relay:
  publish E101 to domain.orders, key=O-101

Inventory:
  consume E101
  create reservation once
  publish StockReserved or ReservationRejected
~~~

### Scenario 1: Broker Down

Order is `SUBMITTED`, `E101` stays in the outbox. The API can return `PENDING_WORKFLOW`; the system must not display "items reserved" before Inventory confirms.

### Scenario 2: Relay Publishes Duplicates

Inventory inbox/business reservation keys ensure one `OrderSubmitted` intent never creates two reservations.

### Scenario 3: Event v9 Arrives Before v8

If Inventory requires ordering, it needs a version/gap strategy or an appropriate event contract. Never apply v8 onto state already reflecting v9.

### Scenario 4: Order Cancelled During Backlog

When `E101` arrives late, Inventory must check business validity and workflow state per contract. Outbox guarantees the event intent gets emitted, not that an old command remains valid when the consumer executes it.

### Scenario 5: CDC Connector Lags for Minutes

Ordering still writes outbox rows, yet inventory completion lags. End-to-end business SLOs can breach even though local DB transactions succeed. Monitor event age and workflow pending states.

## 52. Business Scenario: `PaymentAuthorized` and Uncertain Outcomes

Payment Service updates payment state and writes an outbox `PaymentAuthorized` in the same transaction. The relay publishes the event to Ordering.

If the relay resends the event, Ordering must not confirm the order twice or emit `RefundRequested` twice. Deduplicate `eventId` and command/business operation IDs.

If Payment calls an external provider before DB commit and hits a timeout, **that is a different problem** from the outbox relay:

- The provider may have authorized/captured.
- Payment must use an idempotency key and reconciliation.
- Never blindly retry `"PaymentRequested"`.
- The outbox should only record an event for an outcome Payment actually has evidence of / recorded.
- `UNKNOWN`/`PENDING_RECONCILIATION` can be a durable state; do not assume `FAILED`.

**Transactional Outbox solves reliable propagation of committed local state**, rather than providing an exactly-once transaction with an external payment provider.

## 53. Calculation Exercise: Backlog and Latency

**Prompt:** A service produces 1,200 events/sec. Polling workers publish 900 events/sec when the broker is healthy. Initial backlog is 0.

**Question A:** After 5 minutes, how much does the backlog grow if rates remain constant?

\[
(1{,}200 - 900) \times 300 = 90{,}000 \text{ events}.
\]

**Question B:** If after 5 minutes the producer stops completely and the relay sustains 900 events/sec, at least how long does it take to drain this backlog in the simple model?

\[
90{,}000 / 900 = 100 \text{ seconds}.
\]

**Question C:** If the relay increases to 1,500 events/sec while the producer continues at 1,200 events/sec, what is the minimum time to clear the 90,000-event backlog?

\[
90{,}000 / (1{,}500 - 1{,}200) = 300 \text{ seconds}.
\]

**Question D:** Why are these results theoretical lower bounds?

Because DB contention, retries, serialization, broker ACKs, cleanup, key skew, downstream backpressure, worker startup, and message processing latency also contribute.

**Question E:** If the event age SLO is 10 seconds, does a 1-second polling interval guarantee meeting the SLO?

No. When backlog grows to 90,000 records, publication age can vastly exceed the polling interval.

## 54. Comparison Exercise: Polling vs. CDC

Given two systems:

**System A:** 50 events/sec, 5-second publication SLO, moderate PostgreSQL, 3 operators, no CDC platform yet.

**System B:** 20,000 events/sec, publication SLO under 500 ms at p95, DBA/SRE team operating Debezium and Kafka Connect, DB supports logical replication.

Analysis:

- System A can start with a polling worker with indexes, batching, retries, idempotency, and alerts.
- System B has strong reasons to benchmark CDC and monitor WAL/slots and connector/sink lag, while still verifying SLOs and capacity.
- Both need outbox local transactions, stable `eventId`s, consumer deduplication, schemas, cleanup, and recovery.
- System A is not "architecturally wrong" for skipping CDC.
- System B may also need to optimize outbox payloads, broker partitions, and consumer throughput; switching to CDC does not solve every bottleneck automatically.

**Open question:** If a single aggregate receives 5,000 events/sec and requires strict processing order, does CDC allow scaling consumer replicas arbitrarily? No: hot keys and domain serialization remain constraints.

## 55. Pre-Deployment Checklist

### Producer and DB Transaction

- [ ] Business state and outbox insert share the same local database transaction.
- [ ] Outbox `eventId` is stable; schema/type/version are explicit.
- [ ] Payload reflects committed business facts, not state inferred from an out-of-transaction cache.
- [ ] Domain invariants and command idempotency are protected.
- [ ] `aggregateId`/version exist if ordering matters.
- [ ] Not publishing to the broker assuming it is atomic with the DB just by sharing `@Transactional`.
- [ ] Payload size limits and PII protections exist.

### Polling Relay

- [ ] Pending queries have appropriate indexes.
- [ ] Batch/interval/`workerCount` chosen via benchmarking.
- [ ] Claims use short transaction scopes and avoid contention.
- [ ] Lease expiry and zombie workers are handled.
- [ ] Never `markPublished` before broker confirmation.
- [ ] Retry/backoff/jitter and permanent error classification exist.
- [ ] Unpublishable records are quarantined with a runbook.
- [ ] Cleanup only deletes after confirmation and retention expiry.
- [ ] Backpressure activates when the broker or DB is overloaded.

### CDC Relay

- [ ] DB supports CDC and appropriate log-read permissions exist.
- [ ] Connector captures only the outbox table, avoiding exposing sensitive tables.
- [ ] Snapshot/cutover policy is documented.
- [ ] Offset/checkpoint store is durable with a recovery procedure.
- [ ] WAL/binlog/replication slot retention is monitored.
- [ ] Tested connector restarts, schema migrations, and DB failovers.
- [ ] Routing/topic/key and transform versions are defined.
- [ ] Outbox deletes/cleanups do not turn into unintended domain events.
- [ ] Resnapshot/reconciliation plan exists if log segments are lost.

### Broker and Consumer

- [ ] Broker ACK semantics/durability are clearly understood.
- [ ] Event ID is preserved across retries/replays.
- [ ] Consumers are idempotent; inbox markers and domain writes are atomic where appropriate.
- [ ] External side effects have idempotency/reconciliation.
- [ ] Per-key ordering requirements are documented rather than inferred from event timestamps.
- [ ] Retry/DLT flows do not break domain state sequencing.
- [ ] Schema evolution has contract tests and unknown-version handling.
- [ ] `Published` is never confused with `BusinessProcessed`.

### Operations

- [ ] Separate publication age SLI and business completion SLO.
- [ ] Dashboards track backlog, oldest age, publish errors, retries.
- [ ] CDC log retention headroom is alerted on.
- [ ] Runbooks exist for broker outages, relay crashes, connector lag, and DB restores.
- [ ] Manual replays are audited and gated by dedicated permissions.
- [ ] Fault injection tested for DB rollback, lost ACK, and crash after publish.
- [ ] Polling<->CDC migrations have cutover markers/checkpoints and parity checks.
- [ ] Data protection/retention applies to outboxes, topics, DLQs, and backups.

## 56. ADR Template for Implementation Decisions

~~~text
ADR: Order Outbox Relay

Context:
  Ordering persists domain transactions in PostgreSQL.
  OrderSubmitted must reach the broker reliably.
  Publication latency SLO: 5 seconds at p99.

Decision:
  Use transactional outbox.
  Start with polling publisher using bounded SQL claims.
  Each event has stable UUID, orderId key, eventVersion and aggregateVersion.

Atomicity:
  Order state transition and outbox insert share one DB transaction.

Delivery:
  At-least-once publication.
  Broker acknowledgement required before marking PUBLISHED.
  Consumers implement idempotency.

Retry:
  Exponential backoff with jitter and bounded attempts.
  Permanent conversion failures enter quarantine.

Concurrency:
  Worker claims use short transactions and lease tokens.
  Ordering-critical events use aggregate sequence safeguards.

Observability:
  Pending count, oldest event age, broker ACK latency,
  lease expirations, retries, business completion SLO.

Retention:
  Published events kept according to audit and recovery policy.
  No deletion of unresolved rows.

Alternative:
  CDC via Debezium/Kafka Connect.
  Reassess when SQL polling load or publication lag exceeds budget.

Recovery:
  Broker outage, crash after ACK, DB restore and event reconciliation.

Owner:
  Ordering Team; platform supports broker/DB infrastructure.
~~~

This is an example ADR, not a ready-made configuration for any arbitrary system. Enforce it via tests, alerts, permissions, and runbooks.

## 57. Frequently Asked Questions

**1. Does a polling outbox guarantee exactly-once?**  
No. It ensures event intent is not lost when a business transaction commits, yet the relay can publish duplicates after crashes/unknown ACKs. Consumers must be idempotent.

**2. Does CDC completely eliminate duplicates?**  
No. Connector restarts/checkpoints/replays and downstream brokers/consumers can still introduce duplicates within different scopes. Verify each system's actual guarantees.

**3. If we already have CDC, do we still need an outbox table?**  
Not mandatory for every use case, but if you want to emit **business events with semantics defined inside the same transaction**, an outbox is very helpful. Raw CDC from domain tables is tied to private schemas and does not equal domain events.

**4. Can we delete a row right after the worker calls `send()`?**  
Not safely without broker confirmation. If the ACK is unknown, you need the ability to retry; choosing at-least-once implies duplicates can happen.

**5. Does `SKIP LOCKED` guarantee events for the same aggregate publish in order?**  
No. It lets workers claim unlocked rows; publication completion across workers can reorder.

**6. Do we need CDC when event volume is low?**  
Not necessarily. Well-indexed and well-monitored polling can be simple and satisfy SLOs.

**7. Do we need polling if we already use Debezium?**  
Generally you should not run two relays publishing the same events in parallel. When running migrations/fallbacks, design cutovers and deduplication rather than enabling both blindly.

**8. What if the connector is down for a long time and WAL has been deleted?**  
Do not assume it can resume. You need a supported resnapshot/reconciliation plan verified not to lose business events.

**9. Does a `PUBLISHED` outbox row mean `OrderConfirmed` has been processed?**  
No. That is relay/broker progress. Downstream business outcomes need separate states/SLIs.

**10. Why not let every consumer `SELECT` the outbox directly?**  
Because the outbox is an owner's implementation detail; direct DB reads create coupling, overly broad permissions, and scaling difficulties. The proper publication channel is the event broker/API contract.

## 58. Conclusion

**Transactional Outbox separates writing business facts from delivering messages without losing event intent after a local transaction commits.** From the outbox table to the broker, systems commonly take two approaches: **Polling** via periodic queries with claims/leases/retries, and **CDC** reading committed change logs through a connector.

Polling is generally easier to start with and needs less infrastructure, yet requires controlling query load, worker concurrency, leases, and backlog. CDC can achieve lower latency and reduce polling queries, yet demands disciplined operation of transaction logs, offsets, snapshots, connector compatibility, and recovery.

Whichever option you pick, the core truths remain unchanged: **publishes can duplicate, consumers must be idempotent, ordering needs explicit scope, event backlogs must be observable, and business outcomes matter more than a relay merely showing RUNNING.**

Good design combines an atomic local transaction, stable event IDs/schemas/keys, broker confirmations, bounded retries, safe cleanup, version/gap handling, consumer inbox/idempotency, publication SLOs, and recovery plans for crashes, outages, failovers, or migrations. Only then can Microservices events be delivered reliably in distributed systems where partial failures are always possible.

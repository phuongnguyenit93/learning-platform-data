# Replaying Events to Rebuild Derived Data

## 1. Lesson Objectives

In microservices systems, beyond databases holding canonical business data, many components maintain **derived data** such as search indexes, materialized views, reporting tables, caches, CQRS read models, and workflow state projections. These copies serve fast queries or specific read needs, yet are not necessarily sources of truth.

For example: Order Service owns orders; it emits `OrderPlaced`, `OrderPaid`, and `OrderCancelled`. Search Service updates its index, Reporting Service computes total revenue, Customer Portal builds the order-history screen, and the Analytics Pipeline maintains analytical data. When an index is lost or reporting code has a bug, **event replay** can rebuild a fresh projection without recreating orders or calling payment providers again.

This lesson belongs to **Disaster Recovery**. Its goal is to understand not merely "reading Kafka from the beginning", but the complete safe design:

1. Identify sources of truth, event histories, and rebuildable data.
2. Assess retention, snapshots, event schemas, and source completeness.
3. Build projectors that are deterministic, idempotent, and tolerant of duplicate/out-of-order events.
4. Isolate replay from side effects such as charging money, sending emails, or dispatching inventory.
5. Run replay in batches with checkpoints, throttling, and live-stream catch-up.
6. Build shadow projections, verify, and then cut over or roll back.
7. Measure RPO, RTO, lag, throughput, mismatches, and data accuracy.
8. Create runbooks and rehearse recovery before an incident occurs.

Examples use Java, SQL, and Kafka; similar ideas apply to CDC, event stores, or other brokers. Addresses, numbers, and versions below are illustrative.

## 2. Distinguishing Source Data and Derived Data

| Type | Examples | Authoritative source | Reasonable recovery method |
|---|---|---|---|
| Domain state | Orders, payments, balances, stock | Domain owner's DB/event store | Backup/restore, ledger, reconciliation |
| Event history | `OrderPlaced`, `PaymentCaptured` | Durable event log/archive if history complete | Restore event history/verify integrity |
| Search index | Product/order queries | Projection from domain data | Snapshot, full replay, snapshot + delta |
| CQRS read model | Checkout status view | Domain events/state machine | Rebuild via projector |
| Analytics mart | Revenue by hour/region | Events + corrections/ledger | Versioned recompute and reconciliation |
| Cache | Summaries, hot objects | Authoritative DB/read model | Rewarm; not always needing replay |
| Workflow projection | Current saga status | Orchestrator or valid event history | Rebuild with pending/compensation rules |
| External side effect | PSP charges, sent emails, shipped parcels | Provider/ledger and domain DB | **Never recreate via replayed commands** |
| Manual corrections | Manual adjustments, exceptional refunds | Audited source | Rebuild only if corrections were recorded |

A table that looks "derived" yet holds manual edits unrecorded in the source may be **impossible to rebuild completely**. To ensure rebuildability, every meaningful correction must carry lineage: who edited, what changed, why, and the corresponding source data.

**Core principle:** event replay aims to reconstruct *views of facts that already happened*, never to *re-trigger business actions*.

## 3. Event Sourcing, Domain Events, and CDC Are Not the Same

### 3.1. Event Sourcing

In event sourcing, an aggregate's state is computed by folding historical events:

~~~text
OrderCreated
  -> ItemAdded
  -> PaymentAuthorized
  -> InventoryReserved
  -> OrderCompleted
~~~

If history is complete and reducers remain compatible, aggregate state or new projections can be rebuilt. Snapshots typically cut compute time.

### 3.2. Domain Events + Transactional Outbox

Many services use a DB as source of truth and write outbox events in the same transaction. Publishers emit events to a broker; consumers build search indexes, reports, or read models.

In this model, **outboxes and brokers are not permanent event stores by default**. Outboxes may be purged after publishing, and Kafka topics might retain only seven days. Rebuilding a two-year index requires full archives or sufficiently recent snapshots + deltas.

### 3.3. Change Data Capture (CDC)

CDC reads DB transaction logs and emits row changes. CDC helps synchronize latest state and populate indexes, yet a row change `UPDATE order SET status=PAID` does not necessarily carry the full business semantics of `PaymentCaptured` or `OrderPaymentSettled`.

| Aspect | Event sourcing | Domain event + outbox | CDC |
|---|---|---|---|
| Primary source of truth | Event history | Domain DB | Domain DB |
| Events carry business semantics | Usually yes | Usually yes | Not necessarily |
| Full replay from day one | If full history retained | Depends on archive/retention | Usually requires snapshot + transaction logs |
| Schema evolution | Event versions/upcasters | Event contracts/upcasters | DB schema mapping |
| Builds projections | Yes | Yes | Yes |
| Main risks | History/schemas/snapshots | Retention gaps | LSN/snapshot/schema changes |

Never conclude "Kafka is running so we can replay from the start". Verify whether the specific historical ranges still exist.

## 4. When Should Events Be Replayed?

Valuable use cases:

- Search index deleted, corrupted mapping, or lost region.
- Reporting Service double-counted revenue due to event redelivery.
- Read model needs a new field already present in event history.
- Migrating from an old search/index engine to a new one.
- Consumer bug caused a projection to miss events over a time window.
- Recovering a summary table from snapshot post-disaster.
- Rebuilding a CQRS projection under a new reducer version.
- Verifying a projection is accurately reproducible via replay.
- Switching to a standby region and catching up derived data.
- Backfilling a historical window affected by a defect.
- Restoring caches/materialized views after data corruption.

Not every scenario calls for full replay. If a few hundred events were missed while source logs remain, catching up from a checkpoint suffices. If a defect affected only one region or tenant, a targeted rebuild may fit. If history is insufficient, restoring from a domain DB snapshot or data warehouse may be the only choice.

## 5. Reference Architecture

~~~mermaid
flowchart LR
    D[(Domain Database)] --> O[(Transactional Outbox)]
    O --> B[(Event Log / Archive)]
    B --> L[Live Consumer]
    L --> P[(Current Projection)]
    B --> R[Isolated Replay Consumer]
    S[(Verified Snapshot)] --> R
    R --> N[(Shadow Projection)]
    N --> V[Validate and Reconcile]
    V --> C[Controlled Cutover]
    C --> A[Read API / Search Alias]
    P --> A
~~~

The architecture has two paths:

- **Live path** continues serving production if current data remains safe.
- **Replay path** uses a separate consumer group and target, processes history, validates results, and only then switches readers.

If the current projection is corrupted, temporarily degrade capability or restore a backup prior to replay. Never serve wrong data to users just to keep dashboards green.

### 5.1. Recovery Boundaries

The replay path needs permission to **read** event history and **write** the shadow read model. It needs zero permission to charge money, ship inventory, send emails, or publish business commands. That structural isolation protects far better than merely setting `replayMode=true`.

## 6. Prerequisites for Reliable Rebuilding

Before planning RTO around replay, verify:

1. **History completeness:** sufficient data from the first event or a compatible snapshot.
2. **Durability:** event logs, archives, and snapshots protected from shared failure domains.
3. **Identity:** event IDs, aggregate IDs, and versions identify duplicates.
4. **Ordering:** sequences, partitioning, or causal rules suffice for the reducer.
5. **Schemas:** all event versions within replay scope are readable.
6. **Determinism:** identical inputs yield identical projection outputs as defined.
7. **Idempotency:** retries/redeliveries do not double-count.
8. **Side-effect isolation:** projectors emit no commands and call no external APIs.
9. **Checkpoints:** batches can restart from durable positions.
10. **Consistency:** snapshots and offsets have clear boundaries.
11. **Capacity:** reads/writes run fast enough without degrading live systems.
12. **Validation:** reconciliation sources and cutover gates exist.
13. **Security/privacy:** legitimately deleted data is not resurrected.

Missing any single prerequisite can render full replay unviable. Document limitations explicitly instead of assuming "event-driven means rebuildable".

## 7. Designing the Event Envelope

Illustrative event:

~~~json
{
  "event_id": "evt-93a7",
  "event_type": "OrderStatusChanged",
  "event_version": 3,
  "aggregate_type": "Order",
  "aggregate_id": "ord-10492",
  "aggregate_sequence": 17,
  "workflow_id": "checkout-10492",
  "producer": "order-service",
  "source_region": "apac",
  "occurred_at": "2026-11-12T02:24:12Z",
  "recorded_at": "2026-11-12T02:24:13Z",
  "correlation_id": "checkout-10492",
  "causation_id": "evt-93a6",
  "payload": {
    "status": "INVENTORY_RESERVED",
    "currency": "VND"
  }
}
~~~

IDs and timestamps are illustrative; production payloads require PII protection policies.

| Field | Role |
|---|---|
| `event_id` | Deduplicate the same event on redelivery |
| `event_type` | Identify state transition type |
| `event_version` | Upcast older payloads |
| `aggregate_id` | Group events belonging to the same entity |
| `aggregate_sequence` | Detect gaps or stale events |
| `workflow_id` | Link services across one journey |
| `occurred_at` | Business occurrence timestamp |
| `recorded_at` | Persistence timestamp |
| `producer` / `source_region` | Provenance and DR scope |
| `correlation_id` / `causation_id` | Link causal chains |

There is no requirement for all events to share a global sequence. **Per-aggregate** sequences usually suffice for single-entity projections. Projections combining multiple domains need dedicated consistency rules.

## 8. Retention and Archives: How Far Back Does History Go?

A topic's `retention.ms` or size cap can purge older messages. Log compaction keeps the latest value per key, yet typically drops intermediate state transitions. You cannot reconstruct payment retry counts from the final state record alone.

| Source | What it can rebuild | Limitations |
|---|---|---|
| Full immutable event log | Replay transitions from start | Storage size, privacy retention, integrity |
| Snapshot + event delta | Current state post-snapshot | Snapshots need exact cutoffs and schemas |
| Compacted topic | Latest state per key | Loses transition history |
| Domain DB snapshot | Latest domain view | Lacks full transaction history |
| CDC snapshot + log | Backfill latest state then update | Must align LSNs/schemas properly |
| Data warehouse/archive | Historical analytics, some backfills | Delayed, lacks operational details or corrections |
| Projection backup | Fast restore | May carry bugs, corruption, or stale versions |

### 8.1. Retention Is Not Purely Technical

When events contain PII, deletion/retention policies may forbid keeping raw events indefinitely. Design models preserving needed business facts without resurrecting validly deleted personal data. Replays must apply tombstones, deletion/correction events, or sanitized data properly.

### 8.2. Archives Must Be Restorable

Object storage holding archive files without ever testing decompression, checksums, offset mapping, and schema versions is insufficient DR evidence. Rehearse restoring, verify date/topic/partition coverage, and confirm actual readability within time budgets.

## 9. Choosing Full Replay, Snapshot + Delta, or Backfill

### 9.1. Full Replay

~~~text
Empty target
  + event 1
  + event 2
  + ...
  + event N
  = rebuilt projection
~~~

Pros: re-runs the entire reducer and supports changed calculation logic. Cons: high cost/duration, relies on full history and upcasters, struggles to meet RTO at large volumes.

### 9.2. Snapshot + Delta

~~~text
Verified snapshot at position S
  + all events strictly after S
  = current projection
~~~

Pros: cuts duration. Cons: snapshot must be consistent, carry cutoff metadata, contain no bugs, and match the projector version.

### 9.3. Domain Snapshot + CDC

Without full event history, restore a domain DB snapshot at a logical point/LSN and apply subsequent change logs. Fits latest-state indexes; insufficient to recompute all historical KPIs if only current state exists.

### 9.4. Selective Rebuild

Filter by aggregate IDs, time ranges, or projection types. Account for out-of-scope dependencies: Customer Lifetime Value may require all customer transactions, not just last month. Never filter events arbitrarily without proving final state accuracy.

### 9.5. Restoring a Projection Backup

Restore the latest backup, apply event deltas, and validate. Fast, yet a buggy projection's backup reproduces the same bug. Assess code version and when defects began.

## 10. Deterministic Reducers: Same Input, Same Output

Projector goal:

\[
S_{n+1}=f(S_n,E_{n+1})
\]

Where `S_n` is prior state and `E_{n+1}` is the canonical event. A sound reducer never depends on:

- `Instant.now()` to derive past business dates.
- Non-deterministic random values or generated IDs.
- Today's prices/exchange rates instead of those at event time.
- Today's external API responses to infer historical decisions.
- Host default timezone/locale.
- Arbitrary arrival order across partitions.
- "Guessed" schemas when fields are missing.
- Unversioned rounding changes.

For instance, when recomputing last year's revenue totals, exchange rates or tax rules must come from events or effective-dated historical references—never current lookup values.

### 10.1. Event Fact vs. Command

`PaymentCaptured` states a fact that happened; it can update statistics tables. `CapturePayment` requests an action; "replaying" that command risks charging twice. Separate commands from events in contracts and topic layout.

## 11. Prohibiting Replay from Producing Business Side Effects

Safe design:

~~~text
Live path:
  command validation
   -> domain transaction
   -> external side effect when authorized
   -> outbox event
   -> normal consumers

Replay path:
  historical event
   -> schema normalization
   -> pure reducer
   -> shadow projection
   -> durable checkpoint
   -> NO external command
~~~

Combine safeguards:

- Replay workers run under dedicated identities with read-only source and restricted target write permissions.
- Never grant PSP/Email/Shipping credentials to replay jobs.
- Block unnecessary egress.
- Never subscribe replay workers to command topics.
- Never reuse a single consumer handler that both updates projections and sends emails.
- Test that no outbound HTTP SDKs or command producers are invoked.
- Approve run IDs, targets, and source positions before execution.
- Log replay operations without logging raw sensitive payloads.
- Monitor unauthorized outbound calls as policy violations.

Putting an `isReplay` flag inside a handler and trusting every branch to honor it is unsafe under high financial risk.

## 12. Duplicate Events, Idempotency, and Business Identity

At-least-once delivery can deliver events multiple times. A replay job inherently rereads events already handled by live consumers. For counters/revenue sums, duplicate events distort totals badly if handlers simply increment.

Protection layers:

1. Unique `event_id` in processed-events/inbox tables.
2. `aggregate_id + aggregate_sequence` to reject stale versions.
3. Unique business keys for logical payments or reservations.
4. Upserts keyed by stable entity IDs.
5. Transactions pairing projection writes with processed-event records.
6. Advancing checkpoints only after data commits.
7. Independent reconciliation to catch bugs missed by dedup.

### 12.1. Event ID Does Not Catch All Duplicates

Two events `E1` and `E2` with distinct IDs might report the same PSP transaction. Deduplicating solely by event ID still counts twice if a producer misfired. For money, reconcile by payment intent/PSP transaction ID and ledger. Never infer from "exactly-once broker" that external side effects happen once.

## 13. Ordering, Sequences, and Event Gaps

Example:

~~~text
Order seq=1 Created
Order seq=2 PaymentAuthorized
Order seq=3 InventoryReserved
Order seq=4 Cancelled
~~~

If `seq=4` processes before `seq=3`, a naive projector could set `CANCELLED` and then let `seq=3` overwrite it with `INVENTORY_RESERVED`. Required controls:

- Partition by aggregate key when the broker supports it.
- Version/sequence checks.
- Gap detection (wait for `seq=3` before applying `seq=4`, or handle per policy).
- State-machine guards rejecting illegal transitions.
- Quarantining records that cannot be applied safely.
- Reconciliation when canonical sources and projections diverge.

### 13.1. Kafka Ordering

Kafka orders within a partition, **with no global ordering across partitions**. If events for one Order span topics or use different partition keys, projectors must understand causal dependencies rather than sorting everything by timestamp.

### 13.2. Reports Combining Multiple Services

Order, Payment, and Refund may lack a shared sequence. Revenue reporting requires event-time windows, business transaction identities, late-event policies, watermarks, or ledger reconciliation. Never treat `occurred_at` as a global linear clock because of clock skew and network delays.

## 14. Schema Evolution and Upcasting

Event versions evolve:

- v1: `amount` in cents with no currency field.
- v2: adds `currency`.
- v3: renames to `amountMinorUnits`, adds tax breakdown.

To replay history, handle every version explicitly:

~~~text
Event v1 / v2 / v3
        |
        v
Deserializer + Version Mapping
        |
        v
Upcaster to CanonicalEvent
        |
        v
Pure Reducer
        |
        v
Versioned Projection
~~~

Java pseudocode:

~~~java
CanonicalPaymentCaptured normalize(EventEnvelope event) {
    return switch (event.version()) {
        case 1 -> upcastV1(event.payload());
        case 2 -> upcastV2(event.payload());
        case 3 -> decodeV3(event.payload());
        default -> throw new UnsupportedEventVersionException(event.version());
    };
}
~~~

If v1 lacks currency and no trustworthy historical reference exists, never hardcode "VND" just because today's system uses VND. Recover historical references or flag affected statistics as non-rebuildable accurately.

### 14.1. Do Not Arbitrarily Mutate Original Events

Editing historical events directly breaks signatures, audits, and snapshot checksums. Prefer immutable events + upcasters + correction events. If migrating an event store is unavoidable, require backups, consistency plans, versions, provenance, and tests.

### 14.2. Versioning the Projector

Record the transformer's commit/image digest, target schema version, supported event versions, reference data version, rounding/timezone semantics, and source positions. A new projector may intentionally alter calculations; validation must distinguish expected semantic changes from corruption.

## 15. Snapshots and Consistent Cutoffs

A snapshot is useful only if you know **which events it has already applied**.

For example, Order A snapshot at `seq=125`. On resume, apply `seq > 125`. Reapplying `seq=125` with non-idempotent addition inflates numbers; starting at `seq=127` skips `seq=126`.

### 15.1. Multi-Partition Snapshots

With Kafka, cutoffs are typically **offset vectors**:

~~~json
{
  "snapshot_id": "order-view-20261112",
  "projector_version": "2.3.1",
  "schema_version": 5,
  "topic": "order-domain-events",
  "partition_offsets": {
    "0": 987654,
    "1": 876540,
    "2": 765432
  },
  "checksum": "example-checksum"
}
~~~

Offsets are illustrative. Explicitly state whether they denote **last applied** or **next to consume**. Off-by-one ambiguity causes lost or duplicated events. Multi-partition snapshots do not automatically represent a globally consistent point; cross-linked aggregates need matching consistency models.

### 15.2. Snapshot Validation

Check:

- Are snapshot files/tables readable with valid checksums?
- Do they contain all data/schemas needed by the new projector?
- Is the source log continuous after the cutoff?
- Was the snapshot produced by a buggy code version?
- Were privacy tombstones/corrections already applied?
- Can it restore within the planned time budget?

## 16. Replaying While the Live Stream Continues

During replay, the source continues receiving new events. "Read from start to present" has no fixed end while users keep placing orders.

Workflow:

~~~text
T0 Create isolated shadow target
T1 Capture replay start position and high watermark H
T2 Replay historical events up to H
T3 Continue with live delta after H
T4 Validate target at declared positions
T5 Wait until lag/consistency conditions are met
T6 Cut over readers/writers in controlled sequence
T7 Continue updates from correct positions
T8 Observe, retain rollback option
~~~

Catching up on live deltas immediately after history avoids pausing live traffic, provided zero gaps exist between snapshots, event history, and the delta feed.

### 16.1. Calculating Catch-Up Time

With backlog `B` events, projector throughput `μ` events/sec, and live ingress rate `λ` events/sec, when `μ > λ`:

\[
T_{\mathrm{drain}}\approx\frac{B}{\mu-\lambda}
\]

For example, B=6 million, replay throughput 5,000/s, and live rate 2,000/s:

\[
T_{\mathrm{drain}}=6{,}000{,}000/3{,}000=2{,}000\text{ seconds}
\]

Approximately 33 minutes 20 seconds, excluding restore, validation, throttling, retries, or cutover. If `μ ≤ λ`, the backlog never drains sustainably. Scale capacity, shed live non-critical load carefully, or start from a fresher snapshot.

### 16.2. Throttling and Protecting Production

Replaying 100 million events can overload brokers, DB/search clusters, or networks. Cap batch sizes, records/sec, concurrent writes, connection pools, and I/O. Watch live SLIs, throttling, CPU, memory, queue lag, and storage. Faster rebuilds are worthless if they take down live Order/Payment traffic.

## 17. A Separate Consumer Group Alone Does Not Guarantee Safety

Never reset a live consumer group to earliest if that consumer executes commands or side effects. Creating a separate replay group still requires:

- Handlers that only write projections.
- Zero credentials for PSP/Shipping/Notification.
- Shadow DB/index targets, never production domain DBs.
- Separate checkpoints, audits, and policies.
- Rate-limited broker reads and search writes.
- Never reusing manually patched data in the old target.
- Never deleting offsets or metadata belonging to live consumers.

A replay group still shares physical cluster resources; logical isolation and capacity isolation are distinct requirements.

## 18. Restartable Checkpoints

A job can run for hours and hit crashes/rebalances. Example metadata:

~~~yaml
rebuild:
  runId: "order-view-v5-20261112"
  source: "order-domain-events"
  target: "order_view_v5_shadow"
  projectorVersion: "2.3.1"
  schemaVersion: 5
  nextOffsets:
    partition-0: 987655
    partition-1: 876541
  lastCommittedBatch: 417
  status: "CATCHING_UP"
~~~

Define clearly:

- Whether offsets mean **next unread** or **last applied**, consistently across components.
- Checkpoints persisted durably, never just local container files.
- Checkpoints advance only after projection commits.
- If broker offsets and DB writes are not in one transaction, consumers must be idempotent on reprocessing.
- Restarts verify run ID, source, target, and schema/version to avoid mixing two rebuilds.
- Multi-partition jobs store checkpoints per partition, never a single global scalar.

### 18.1. Crash Windows

| Crash point | Risk | Design mitigation |
|---|---|---|
| Before projection write | Event unapplied | Replay again |
| After projection write, before checkpoint | Event reread | Dedup/idempotent upsert |
| After checkpoint, before DB commit | Event skipped | Never advance checkpoint before commit |
| Mid-batch writes | Partial target state | Transactions or idempotent batch resume |
| During cutover | Readers see incomplete state | Atomic alias/pointer strategy |
| Post-cutover, writer hits old target | Read model turns stale | Writer routing and cutover gates |

## 19. Illustrative SQL for Read Models

~~~sql
CREATE TABLE order_view_v5 (
    order_id TEXT PRIMARY KEY,
    status TEXT NOT NULL,
    customer_ref TEXT NOT NULL,
    total_minor_units BIGINT,
    currency CHAR(3),
    aggregate_version BIGINT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE order_view_v5_processed_events (
    event_id TEXT PRIMARY KEY,
    aggregate_id TEXT NOT NULL,
    aggregate_sequence BIGINT,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE order_view_v5_checkpoint (
    run_id TEXT NOT NULL,
    partition_id INTEGER NOT NULL,
    next_offset BIGINT NOT NULL,
    projector_version TEXT NOT NULL,
    PRIMARY KEY (run_id, partition_id)
);
~~~

This example omits index tuning, tenant policies, partitioning, and retention. When events hold full snapshot state, use version-guarded upserts:

~~~sql
INSERT INTO order_view_v5 (
    order_id, status, customer_ref, total_minor_units,
    currency, aggregate_version, updated_at
)
VALUES (
    :orderId, :status, :customerRef, :totalMinor,
    :currency, :sequence, :occurredAt
)
ON CONFLICT (order_id)
DO UPDATE SET
    status = EXCLUDED.status,
    customer_ref = EXCLUDED.customer_ref,
    total_minor_units = EXCLUDED.total_minor_units,
    currency = EXCLUDED.currency,
    aggregate_version = EXCLUDED.aggregate_version,
    updated_at = EXCLUDED.updated_at
WHERE order_view_v5.aggregate_version < EXCLUDED.aggregate_version;
~~~

**Use this update pattern only when events carry complete state.** For delta events like `ItemAdded`, run the reducer and sequence checks; never overwrite state with partial payloads.

An ideal batch transaction:

~~~text
BEGIN
  normalize and validate events
  skip already processed event IDs
  validate aggregate sequence and state transitions
  apply reducer changes to shadow tables
  write processed IDs
  persist next checkpoint
COMMIT
~~~

When targeting a search engine lacking multi-document DB transactions, use stable document IDs, external optimistic versioning, idempotent retries, per-batch progress tracking, and reconciliation.

## 20. Java: Separating the Reducer and Replay Coordinator

### 20.1. Pure Reducer

~~~java
public record OrderView(
    String orderId,
    String status,
    long sourceVersion
) {}

public record OrderEvent(
    String orderId,
    long sequence,
    String type
) {}

public final class OrderProjectionReducer {
    public OrderView apply(OrderView previous, OrderEvent event) {
        if (previous != null && event.sequence() <= previous.sourceVersion()) {
            return previous;
        }
        if (previous != null && event.sequence() != previous.sourceVersion() + 1) {
            throw new IllegalStateException("Event gap");
        }
        if (previous == null && event.sequence() != 1) {
            throw new IllegalStateException("Missing initial event");
        }

        String next = switch (event.type()) {
            case "OrderCreated" -> "CREATED";
            case "PaymentAuthorized" -> "PAYMENT_AUTHORIZED";
            case "InventoryReserved" -> "INVENTORY_RESERVED";
            case "OrderCompleted" -> "COMPLETED";
            case "OrderCancelled" -> "CANCELLED";
            default -> throw new IllegalArgumentException(
                "Unsupported type: " + event.type()
            );
        };

        return new OrderView(event.orderId(), next, event.sequence());
    }
}
~~~

This is a minimal template, not a full state machine. Real reducers must validate legal transitions, compensation branches, tenant boundaries, event payloads, and correction histories.

### 20.2. Applying Events in a Database Transaction

~~~java
public void applyOne(EventEnvelope raw) {
    CanonicalEvent event = upcaster.normalize(raw);

    transactionTemplate.executeWithoutResult(tx -> {
        if (inboxRepository.isProcessed(targetVersion, event.id())) {
            return;
        }

        OrderView before = projectionRepository.find(event.aggregateId());
        OrderView after = reducer.apply(before, event.orderEvent());

        projectionRepository.save(after);
        inboxRepository.markProcessed(targetVersion, event.id());
    });
}
~~~

Repositories, records, and services here are hypothetical interfaces. Enforce a **unique constraint** in the DB, as checking `isProcessed` before inserting can race across concurrent workers. Verify atomicity across projection writes, processed records, and checkpoints on your actual DB engine.

### 20.3. Never Reuse Email-Sending Consumers

Wrong:

~~~text
on OrderCompleted:
    update reporting table
    send completion email
~~~

Replaying millions of `OrderCompleted` events would resend emails. Separate `ReportingProjector` from `NotificationCommandHandler`, and deny replay permission to publish notification commands.

## 21. Kafka: Offsets and Commits

A replay consumer group might configure:

~~~properties
bootstrap.servers=broker.example.invalid:9092
group.id=order-view-v5-replay-20261112
enable.auto.commit=false
auto.offset.reset=earliest
max.poll.records=500
isolation.level=read_committed
~~~

This is illustrative, not a complete production config. `auto.offset.reset=earliest` only starts a new group at the **oldest event still retained in the topic**, without recovering purged events. `isolation.level=read_committed` applies to transactional Kafka producers, yet does not establish exactly-once writes to DB/search.

Sequence:

1. Poll records from assigned partitions.
2. Normalize/upcast and validate sequences.
3. Apply to projections and processed IDs.
4. Commit durable transaction.
5. Persist `next_offset` checkpoint.
6. Commit Kafka offsets appropriately.

When DB checkpoints and broker offsets live in separate systems, crashes may cause re-reads; idempotency must handle them safely.

### 21.1. Parallelism

Multiple partitions can run in parallel while preserving per-key ordering. Never scale consumer threads unboundedly once search/DB write throughput saturates. Watch queues, rate limits, broker quotas, and hot partitions.

## 22. Zero-Downtime Search Index Rebuild

One pattern:

~~~text
Current reads --> alias orders-search --> orders-v4
                                           |
Replay job --> create index orders-v5 ------+
                                           |
Validation compares v4 / domain source ----+
                                           |
Atomic alias cutover --> orders-v5
~~~

Steps:

1. Create `orders-v5` with new mappings/analyzers and index settings.
2. Choose source snapshot/history and cutoff.
3. Replay with stable document IDs (e.g., `order_id`), never auto-generated IDs.
4. Enforce version guards so older events never overwrite newer state.
5. Process deletes/tombstones and corrections.
6. Monitor bulk indexing throughput, memory, disk, and search latency.
7. Catch up live deltas to the watermark.
8. Compare document counts, statuses/amounts, query outputs, and access controls.
9. Atomically swap the alias/read pointer per engine capability.
10. Confirm live writers target only the new index post-cutover.
11. Retain the old index for rollback duration before approved cleanup.

An alias swap alone does not guarantee writers switched properly. A consumer still writing to `v4` after the read alias moved to `v5` makes `v5` stale. Cutover must coordinate both **read paths and delta write paths**.

## 23. Rebuilding Caches, Analytics, and Workflow State

### 23.1. Cache

Caches can usually warm from databases/read models. Full replay is unnecessary when sources hold latest state. However, cold-start caches can overload DBs; pre-warm hot keys, throttle, stagger TTLs, and apply contract fallbacks.

### 23.2. Analytics

Regional revenue reports depend on definitions: gross/net, refunds, taxes, timezones, currencies, exchange rates, late events, and corrections. Updating a projector can intentionally alter historical reports. Use versioned metric definitions and reconcile against ledgers.

### 23.3. Saga/Workflow Projections

A checkout may sit in `PaymentAuthorized`, `InventoryReserved`, `Compensating`, or `Completed`. Rebuilding requires transitions and external provider outcomes. Timers and deadlines must derive from recorded timestamps; never replay timer commands to re-trigger automatic refunds.

### 23.4. Materialized Views

Shadow SQL tables/views can rebuild before swapping read pointers. If old and new code expect differing schemas, preserve compatibility during rollout. Matching row counts alone do not prove relations or values are accurate.

## 24. Pre-Cutover Data Validation

| Check layer | Question | How to verify |
|---|---|---|
| Completeness | Are all records/events present? | Counts by date/region/status |
| Schema | Are fields/types/enums valid? | Schema validation |
| Sequence | Are any aggregate versions missing? | Gap detector |
| Idempotency | Any duplicate records/side effects? | Unique constraints/reconciliation |
| Business invariants | No oversell/no double charge? | Domain/ledger checks |
| State machine | Any invalid terminal→non-terminal transitions? | Invariant queries |
| Privacy | Did deleted data resurrect? | Tombstone/deletion checks |
| Freshness | How much source-to-target lag remains? | Checkpoints, event age |
| Read API | Do queries/filters/sorts/auth behave right? | Contract/smoke tests |
| Provenance | Are transformer/snapshot/offsets recorded? | Release record |
| Financial | Do money/tax/refund sums match sources? | Ledger reconciliation |

Do not compare only total row counts. Region A could miss 100 records while Region B duplicates 100, keeping totals equal. Compare across meaningful groupings using checksums/aggregates, sample queries, and full invariants.

### 24.1. Proper Checksumming

To hash tables for comparison, canonicalize record ordering, field ordering, nulls, decimals, timezones, encoding, and schema versions. Never compare a semantically updated v2 table byte-for-byte against v1 and flag false failures. Document expected differences under new definitions.

### 24.2. Quarantine and Missing Data

When encountering undecodable events or sequence gaps, never skip silently and still report replay complete. Route them to quarantine with reason codes, pause or mark the target unready per policy, and investigate sources/archives/schemas. Dropping one event can corrupt every subsequent state of that aggregate.

## 25. Cutover and Rollback

Minimum readiness gate:

- Target fully built per documented source positions and schemas/versions.
- Event lag below approved threshold.
- Zero unresolved critical gaps, corruption, or privacy violations.
- Business invariants and reconciliation pass criteria.
- Read query APIs and authorization are compatible.
- Live writer switch plan to the new target is ready.
- Rollback actions, old-target retention, and approvers are defined.
- SLI dashboards and on-call staff active during transition.

Use atomic alias/pointer swaps, or feature flags canarying a small slice of traffic to the new projection if supported.

### 25.1. Rollback Is More Than Flipping an Alias

If live producers already emit new event schemas unreadable by the old projector, reverting traffic to the old index leaves it unable to stay updated. Maintain compatibility, dual projectors during migration, or a rehearsed roll-forward path.

### 25.2. Post-Cutover

Watch read latency, errors, event lag, data mismatches, and business outcomes. Keep the old target for the agreed rollback window. Never delete it immediately just because health checks turned green.

## 26. RPO and RTO for Derived Data

**RPO** is target acceptable data loss. **RTO** is time needed to restore capability. For derived data, if source event history remains complete, **source** RPO can approach 0, while projections lag during replay/catch-up.

A budget model:

\[
T_{\mathrm{recovery}} =
T_{\mathrm{diagnose}} +
T_{\mathrm{restore}} +
T_{\mathrm{replay}} +
T_{\mathrm{catchup}} +
T_{\mathrm{validate}} +
T_{\mathrm{cutover}}
\]

Steps may overlap depending on design. If search must recover in 20 minutes while full replay takes 6 hours, use fresher snapshots, restore index backups, or offer a time-boxed degraded mode.

| Metric | Meaning |
|---|---|
| Source history coverage | Is there enough data to rebuild? |
| Replay events/sec | Sustainable processing rate |
| Target writes/sec | DB/search bottleneck |
| Backlog remaining | Unapplied record count |
| Oldest unapplied event age | Projection staleness |
| Invalid/upcast failures | Unprocessable events |
| Quarantine count | Records needing intervention |
| Reconciliation mismatches | Differences vs. source |
| Catch-up ETA | Projected time to meet cutover criteria |
| Cutover readiness | Have all gates passed? |
| Live SLI degradation | Is replay hurting live traffic? |

`Consumer lag=0` does not mean recovery finished if the consumer skipped faulty events or wrote wrongly to the target. Success requires source integrity, transformations, checkpoints, validation, and read cutover.

## 27. Security, Privacy, and Auditing

Replaying production data can grant read access to **all historical customer records**, whereas live APIs view only select records. Require:

1. Dedicated workload identities, least privilege, expiring grants if suitable.
2. Read-only source access and restricted shadow target writes.
3. Zero payment, shipping, or notification credentials.
4. Encryption in transit/at rest for events, archives, snapshots, and projections.
5. Audit run ID, approver, source range, schema/projector version, and cutover.
6. Never log unnecessary PII, tokens, secrets, or sensitive payloads.
7. Verify tenant boundaries/data residency during cross-region recovery.
8. Apply deletions/corrections/tombstones so erased data stays erased.
9. Clean up shadow indexes/temp data per retention post-incident.
10. Restrict access to raw event payloads, checkpoint metadata, and backups.
11. Test with synthetic or sanitized data when production data cannot enter test environments.

A shadow projection receiving zero live traffic still holds sensitive production data; never skip security policies just because it is "temporary".

## 28. Sample Runbook: Lost Order Search Index

### Hypothetical Context

Order DB is intact, and event archives and snapshots are verified; index `orders-v4` is corrupted in APAC. Search API returns wrong results or 503; core Order/Payment flows stay operational.

### Step 1 — Declare Incident

Record timestamp, region, capability, impact, and incident owner. Verify domain sources are intact. Never delete backups or mutate the old index before preserving evidence.

### Step 2 — Select Sources

Check snapshot checksums, schema versions, partition offsets, archive coverage, and deletion events. If the snapshot carries a defect, never use it just for faster restore.

### Step 3 — Create Shadow Target

Provision `orders-v5-shadow` with new mappings, permissions, and quotas. Never overwrite the currently serving read model.

### Step 4 — Guard Against Side Effects

Replay workers lack Payment/Notification credentials, holding only source read and shadow write access. Enforce max throughput and abort conditions.

### Step 5 — Restore Snapshot and Replay Deltas

Restore the verified snapshot, consume post-cutoff events, upcast older versions, deduplicate, checkpoint, and watch for gaps/errors.

### Step 6 — Catch Up to Live Stream

Record high watermark and process deltas down to target lag. Confirm zero gaps between snapshot, archive, and live feed.

### Step 7 — Reconcile

Compare order counts by status/date/region, deleted records, ACL/tenant boundaries, sample search queries, and source versions. Never cut over with unresolved major mismatches.

### Step 8 — Cut Over

Atomically swap the alias/read pointer per engine capability, ensure live writers target the new index, run smoke tests, and measure latency/errors.

### Step 9 — Confirm Recovery

Watch event lag, read SLIs, user-facing errors, and business workflow metrics. Keep rollback path for a reasonable period; archive run metadata.

### Step 10 — Postmortem

Record actual RTO/RPO, issues encountered during restore, gap/quarantine counts, follow-up actions, and improvements to retention/snapshots/runbooks.

**Never close the incident just because Pods are Ready or Kafka lag hit 0.** Prove users can query accurate data within committed bounds.

## 29. Scenario: Double-Counting Bug in Reporting

Reporting v3 had a bug: upon Kafka redelivering `PaymentCaptured`, it added revenue twice. Reporting tables were inflated for 48 hours; the Payment ledger stayed accurate.

A strategy:

1. Identify affected time range, release version, and data scope.
2. Stop the buggy writer or isolate targets without blindly resetting live consumers.
3. Fix dedup/unique business identity logic.
4. Pick a pre-bug snapshot or replay full history into a shadow table.
5. Apply the fixed projector with zero PSP calls and zero receipts sent.
6. Reconcile total payments, refunds, currencies, and correction records against the ledger.
7. Document expected differences and source lineage.
8. Switch read/report pointers after domain/Finance approval.
9. Preserve audit trails proving why the old report was wrong and what the new one fixed.
10. Add duplicate/redelivery integration tests to the release pipeline.

Never manually "subtract an estimated number" for speed without knowing exact logical operations and corrections.

## 30. Scenario: Missing Historical Events

Kafka keeps 14 days, the newest snapshot is 30 days old, and the domain DB stores only latest state. Rebuilding a 30-day state-transition report requires the missing 16 days of events.

Options:

- Check alternate event log archives/backups and checksums.
- Search for a fresher snapshot with position metadata.
- Use domain DB latest state to rebuild read models not needing full history.
- Use ledgers/warehouses to reconstruct historical reporting where trustworthy sources exist.
- Disclose the unrecomputable window and mark degraded quality explicitly.
- Open action items to improve archive/snapshot cadence.

Never fabricate historical events with guessed timestamps to hide gaps. Manual corrections require provenance, audit trails, and confidence tags.

## 31. Scenario: Multi-Region Failover

When the primary region loses connectivity, the standby region may receive delayed or missing events. Under dual writers, two regions can create conflicting aggregate versions.

Verify:

- Which region held source authority at each timestamp?
- How are replication lag and RPO measured?
- Are event IDs and aggregate versions present for deduplication?
- Do equivalent checkpoints/offsets exist in the standby region?
- Did split-brain or dual-writer divergence occur?
- Where do PSPs/ledgers confirm real side effects?
- Must data reconcile before rebuilding projections?
- Were deletion/privacy records replicated sufficiently?

Never pick whichever payment event has the "newest timestamp" when regions conflict; resolve domain conflicts and ledger authority first. Replay only rebuilds projections from **adjudicated** sources.

## 32. Pre-Disaster Testing

### 32.1. Unit Tests

- Identical inputs and event orders yield identical outputs.
- Duplicate events leave projections unchanged.
- Sequence gaps are detected.
- Unsupported event versions quarantine/halt per policy.
- Correction and deletion events yield accurate outcomes.
- Projectors make no arbitrary clock/random/external API calls.
- Financial rounding/timezones are deterministic.
- Invalid state transitions are rejected.

### 32.2. Integration Tests

- Consumer crashes after DB commit before offset commit.
- Out-of-order, duplicate, and multi-partition events.
- Skewed snapshot offsets or invalid checksums.
- Search target returning 429/503 with bounded retries.
- Worker restarts/rebalances resuming cleanly from checkpoints.
- Growing backlog when live rate exceeds replay throughput.
- Upcasters handling legacy event versions.
- Replay lacking outbound side-effect permissions.
- Index alias cutover and rollback when query validation fails.

### 32.3. DR Game Days

Seed representative data, deliberately drop a projection **in an authorized test environment**, run snapshot+delta, time execution, and reconcile. Have someone other than the author execute the runbook. Check actual RTO, broker/DB quotas, catch-up ability, and impact on simulated live traffic.

A 1,000-event test does not prove billions of events rebuild within RTO. Capacity tests must reflect realistic data volumes and schema history.

## 33. Common Pitfalls

1. Resetting production consumer groups to earliest and re-triggering business side effects.
2. Replaying through handlers that also send emails or call PSPs.
3. Assuming Kafka topics retain history forever.
4. Lacking clear snapshot cutoffs and offset conventions.
5. Advancing checkpoints before target writes are durable.
6. Relying on event ID alone while missing duplicate logical payment operations.
7. Sorting all events globally by timestamp, ignoring causality/partitioning.
8. Lacking upcasters for older schemas.
9. Rebuilding directly into live serving production tables.
10. Using auto-generated search document IDs, causing duplicates.
11. Failing to replay tombstones, resurrecting deleted data.
12. Running unthrottled replay that degrades live SLOs.
13. Cutting over on lag=0 without reconciling data.
14. Failing to retain rollback targets post-cutover.
15. Trusting a corrupted/buggy snapshot because its file checksum matched.
16. Using `Instant.now()` for historical event business timestamps.
17. Failing to record projector versions and source positions.
18. Lacking replay authorization controls or audits.
19. Treating equal record counts as proof of accurate data.
20. Never testing restores or testing only tiny datasets.
21. Mixing live v4 writers and replay v5 writers on one target without version guards.
22. Silently dropping missing/quarantined events and reporting "complete".
23. Equating projection rebuilds with restoring the domain source of truth.
24. Resolving cross-region conflicts using unreliable clocks.
25. Forgetting business workflow state once indexes turn healthy.

## 34. Practice Exercises

### Exercise A — Assessing Rebuildability

Order DB holds 2 years of data; outbox purges after 3 days, Kafka retains 14 days, and the search index is lost. Can you perform a 2-year full replay? If not, propose snapshots/CDC/archives and identify historical reports still impossible to build from a latest-state DB.

### Exercise B — Computing Catch-Up Time

Backlog 8 million events, replay throughput 6,000/s, live rate 2,000/s. Compute `T_drain`. If replay drops to 1,800/s, can it ever catch up? Propose ways to raise throughput or use fresher snapshots.

### Exercise C — Crash After Write Before Offset

`OrderCompleted(E9)` wrote revenue successfully, then the consumer crashed before committing offsets. `E9` redelivers. Design dedup/transactions/checkpoints to prevent double-counting.

### Exercise D — Old Schema Missing Currency

`PaymentCaptured v1` holds only `amount`, while v2 adds `currency`. Reporting v3 requires per-currency totals. When can historical references upcast it, and when must it be flagged non-rebuildable accurately? Why is defaulting to today's currency dangerous?

### Exercise E — Shadow Index

Outline steps to build `orders-v5`, replay, catch up, validate, swap aliases, and roll back. Explain how to guarantee writers/consumers stop hitting the old index and deletes/tombstones apply completely.

### Exercise F — Side-Effect Isolation

An `OrderCompleted` consumer currently updates reporting and sends emails. You need to replay 10 million events. Separate the pure projector from the notification command handler, design IAM/network policies, and test zero outbound calls.

### Exercise G — DR Drill

Design a game day simulating projection loss. Specify snapshot sources, retention, owners, recovery budgets, fault injection, validation gates, metrics, runbook, and postmortem. Measure RPO/RTO and mismatch counts.

### Exercise H — Multi-Region

During a network partition, two regions update an Order with identical aggregate versions but differing payloads. Can you simply sort by timestamp? Specify authority/conflict resolution and reconciliation steps before replay.

## 35. Operational Checklist

### Preparation

- [ ] Sources of truth and rebuildable projections mapped.
- [ ] Full event history or snapshot+delta covers requirements.
- [ ] Retention, compaction, and archives empirically verified.
- [ ] Event envelopes include identity, version, aggregate key/sequence, and timestamps.
- [ ] Projectors are deterministic/idempotent with upcasters.
- [ ] Late events, gaps, corrections, and deletions/tombstones defined.
- [ ] Replay workload identity lacks side-effect credentials.
- [ ] RTO/RPO, capacity, and runbooks rehearsed.

### Running Replay

- [ ] Run ID, sources/checkpoints, snapshot, and projector version logged.
- [ ] Consumer group and shadow target isolated from live.
- [ ] Batch writes and checkpoints leave no gaps on crashes.
- [ ] Quarantined events have clear reasons and handling.
- [ ] Replay throttled while monitoring live SLOs.
- [ ] Zero commands/notifications or external side effects triggered.
- [ ] Counts, statuses, money, privacy deletes, and state invariants verified.
- [ ] Caught up to defined watermarks and consistency criteria.

### Cutover and Postmortem

- [ ] Owner sign-off after validation.
- [ ] Read alias/pointer and live writer routing synchronized.
- [ ] Rollback path and old-target retention ready.
- [ ] Search/read SLIs, event lag, and business outcomes monitored.
- [ ] Zero unresolved critical mismatches remain.
- [ ] Measured RTO/RPO, incident evidence, and actions documented.
- [ ] Temporary replay permissions revoked and shadow/temp data cleaned per policy.

## 36. Conclusion

**Replay is a tool for reconstructing derived data from trustworthy history, not for re-executing business commands.** To recover safely, confirm whether event history is complete, older schemas are decodable, reducers are deterministic/idempotent, ordering holds, and jobs are genuinely isolated from Payment/Notification/Shipping.

A sound workflow follows: **verify source/snapshot → create shadow projection → checkpointed/throttled replay → live catch-up → reconciliation → rollback-ready cutover → observe user outcomes**.

Success is not a consumer reaching the end of a topic or Pods turning green—it is **users querying accurate data within RTO, source data losing no more than RPO, all corrections/deletions remaining honored, and zero unintended side effects occurring**.
# Reconciling Data When Event Sources and Projections Diverge

## 1. Context: Even with Correct Events, Read Data Can Still Drift

In a microservices system, the service owning business logic typically writes data in one place and emits events to build read-optimized data stores (*projections*, *read models*, *materialized views*, *search indexes*, or summary tables). This separates write traffic from query traffic, supporting CQRS, search, and reporting. However, consuming and processing events is usually **asynchronous**, so projections can lag or drift.

For example, Order Service confirms an order and emits `OrderConfirmed`. Reporting Consumer receives the event to update a revenue table. If the consumer crashes after incrementing the total yet before ACK, the broker may redeliver, adding revenue twice unless the handler is idempotent. Conversely, marking an offset processed before committing the database and crashing can drop the event altogether. Once retention purges the event, replay alone may no longer have enough history to self-heal.

The problem goes beyond "putting the message back on the queue." A **reconciliation** plan must answer:

1. Where is the **authoritative source of truth** determining correct state?
2. Is the projection **legitimately lagging**, or has it **genuinely drifted**?
3. Is the discrepancy **missing, duplicate, out-of-order, wrong content, missing delete**, or a schema/logic bug?
4. How do we **detect accurately**, rather than staring only at message success rates?
5. Can we **reprocess safely**, or must we rebuild the projection?
6. How do we repair **without overwriting newer updates** currently arriving?
7. Who owns the procedures, dashboards, alerts, audits, and exit criteria?

**Central principle:** treat projections as contractually maintained models that can be verified and recovered; never treat broker event emission as proof projections are always right.

## 2. Concepts to Distinguish

| Term | Meaning | Example |
| --- | --- | --- |
| Source of truth | Authoritative holder of business state | Order DB or event store under event sourcing |
| Source event | Published message describing a change/event | `OrderConfirmed(orderId, version)` |
| Event log | Stream of events persisted by offset/sequence and retention | Kafka topic or event store |
| Projection / read model | Derived data serving specific queries | Customer orders table, search index |
| Projector | Consumer updating a projection | `OrderReadModelUpdater` |
| Checkpoint | Safely committed progress marker | Per-partition offset or event cursor |
| Watermark | Progress boundary through which data is assumed applied | Read up through offset 9180 |
| Lag | Processing delay behind the source | Event emitted 5s ago, not yet visible |
| Drift | Invalid discrepancy between expected state and projection | Order `CONFIRMED`, yet search shows `PENDING` past threshold |
| Replay | Re-reading events to reprocess | New consumer group reading from an earlier offset |
| Backfill | Loading missing historical data | Scanning Orders and writing projection |
| Rebuild | Recreating a projection from authoritative sources | Constructing a fresh search index |
| Repair | Controlled correction of mismatched records | Recomputing a specific order from source |

**Note on authority:** If an application uses **event sourcing**, the event store may be the source of truth while the Orders table is a projection. If it uses **transactional database + outbox/CDC**, the Order DB is usually the source of truth while the Kafka topic is the change transport. Never assume "Kafka is always righter than the DB" or vice versa without knowing the system's model.

### 2.1. Projections Need Not Live in a Separate Database

A projection can be a SQL table, search index document, cache, Redis key, graph edge, time-series aggregate, or materialized view. It can reside on the same engine as the source or separate infrastructure. What matters is that it is **data transformed for reading** and requires synchronization rules.

### 2.2. Reconciliation Does Not Always Fix Data Immediately

Reconciliation can split into three distinct phases:

- **Detect:** identify suspicious records, aggregates, partitions, or time windows.
- **Diagnose:** verify root cause, lag levels, and the authoritative source.
- **Repair:** update/rebuild with guards, re-verify, and record an audit trail.

For financial data, the right step is sometimes **quarantine/manual review**, not automatic overwrites based on context-free diffs.

## 3. Classifying Types of Divergence

### 3.1. Missing Events or Missing Records

Source has order `O-8421` in `CONFIRMED` state, yet the projection lacks this order. Causes can include:

- Publisher failed to emit the event after DB commit.
- Broker retention purged the event before consumer read it.
- Consumer ACKed before DB write and crashed.
- Event landed in a DLQ with no workflow monitoring.
- Filters, tenant mappings, or schema transforms dropped the event.
- Backfill missed a time range or partition.

Never glance at one missing row and blame the broker for losing messages; trace across outbox, event log, offsets, inbox, and logs.

### 3.2. Duplicate Event Processing

An `OrderConfirmed` event delivers twice. For a projection doing `set status=CONFIRMED`, repeat handling can be harmless if guarded. For a projection doing `revenue += amount`, repeat handling doubles revenue.

~~~text
Initial revenue = 1,000,000
Event E100 amount=250,000 applied once -> 1,250,000
Redelivery E100 applied again -> 1,500,000  (wrong)
~~~

Duplicate delivery is normal in many at-least-once messaging systems. Pick update algorithms resilient to replay.

### 3.3. Out-of-Order Events

~~~text
OrderCreated(version=1)
OrderConfirmed(version=2)
OrderCancelled(version=3)
~~~

If version 3 arrives first and version 2 arrives later, a "last message wins" handler wrongly writes `CONFIRMED`. Aggregate versions/sequences, conditional updates, and out-of-order rules are required.

### 3.4. Wrong Content from Transforms / Schema Changes

All events arrived, yet a new deployment changed total calculation or currency mapping. Post-deploy projections diverge from source data. Replaying the same events through new code can yield different outputs if logic is non-deterministic or schema migrations were skipped.

### 3.5. Missing Deletes

Source deleted or disabled a product, yet the search index still serves the old document. Emitting only create/update events while skipping Delete/Tombstone leaves stale or disallowed records visible.

### 3.6. Read Data Legitimately Lagging

After an Order commits, the search index takes 2 seconds to reflect it. If the public contract allows 10 seconds of lag, this is not drift needing repair. Reconciliation needs **time thresholds** to avoid false alerts and colliding with normal updates.

## 4. Standard Architecture: Owner, Event Delivery, and Read Models

Typical data flow:

~~~mermaid
flowchart LR
    API["Order API"] --> DB[("Order DB")]
    DB --> O[("Transactional Outbox")]
    O --> P["Publisher / CDC"]
    P --> B[("Event Broker")]
    B --> C["Projection Consumer"]
    C --> R[("Order Read Model")]
    DB --> V["Reconciliation Worker"]
    R --> V
    V --> Q[("Repair Queue / Audit")]
~~~

**Order Service** owns order state. **Projector** transforms Order changes into read models. **Reconciliation Worker** checks consistency, diagnoses mismatches, and repairs data owned by the projection owner.

Event-sourced systems look different: the event store is authoritative, and both Order state and read models derive from the event stream. Comparisons there must select **event store + snapshot/version** rather than blindly treating a current Orders table as sole truth.

### 4.1. Never Let Read Models Become Domain Write Sources

If Search Service sees data differing from Order DB, it must not directly update Order DB to "sync." Respect ownership. Fixing a projection usually means **recomputing from source**, whereas fixing source requires business workflows or dedicated data correction.

### 4.2. Multiple Independent Projections

One `OrderConfirmed` can feed:

- `OrderByCustomer` projection.
- `RevenueDaily` projection.
- `SearchIndex` projection.
- Notification history.
- Analytics warehouse feed.

Each projection has its own owner, checkpoints, deduplication, schema, and update timing. Never conclude `SearchIndex` is up to date simply because `RevenueDaily` looks right. Reconcile **per projection type** and its data contract.

## 5. Identify the Source of Truth Before Comparing

Decision table:

| System | Typical source of truth | Projections to reconcile |
| --- | --- | --- |
| Order DB + Outbox | Order DB at valid snapshot/version | Search, read-only views, analytics |
| Event sourcing | Event store, event sequences, aggregate rules | Current-state views, indexes, reports |
| CDC from MySQL/PostgreSQL | Source database, CDC log in commit order | Downstream data stores |
| Multi-source data warehouse | Respective domain owners for facts; semantic contracts for metrics | Data marts/reporting |
| Payments via provider | Payment Service state reconciled with provider per contract | Order/payment summary read models |

If the source of truth itself can be corrupted by business bugs, reconciliation **cannot automatically prove external real-world truth**. For instance, if Payment DB says `PENDING` while the provider already collected funds, reconcile Payment Service with the provider before using Payment DB to fix reports.

### 5.1. Do Not Compare Different Points in Time as One Snapshot

While the source continuously mutates, a 10-minute scan might compare source state at 10:00 against projection state at 10:10. Observed differences may not be real drift.

Define clear comparison boundaries:

- A consistent snapshot at a specific timestamp or commit sequence.
- Source watermark bounding already-published events.
- Committed projection applied checkpoint.
- A "grace period" for late-arriving data.
- Strategies to hold snapshots or re-check once both sides catch up to the same point.

**Never compare live mutating source against an arbitrary projection and repair immediately** in active write-heavy systems.

## 6. Event Contracts That Support Reconciliation

Well-structured event:

~~~json
{
  "eventId": "evt-order-8421-v7",
  "eventType": "OrderStatusChanged",
  "schemaVersion": 2,
  "aggregateType": "Order",
  "aggregateId": "O-8421",
  "aggregateVersion": 7,
  "occurredAt": "2026-11-11T10:45:00Z",
  "payload": {
    "orderId": "O-8421",
    "status": "CONFIRMED",
    "totalMinor": 250000,
    "currency": "VND"
  }
}
~~~

Roles of each field:

- **`eventId`:** deduplicates a specific event.
- **`aggregateId`:** identifies the entity to update.
- **`aggregateVersion`:** catches stale events, event gaps, and concurrency races.
- **`eventType`:** defines the meaningful transformation.
- **`schemaVersion`:** enables decoding older events.
- **`occurredAt`:** records occurrence time for observability; does not guarantee ordering alone.
- **`payload`:** sufficient data per public/internal contract without leaking unnecessary PII.
- **`tenantId`:** for multi-tenant data, protected and validated at boundaries.

If an event carries only `status` with no key/version, post-incident reconciliation cannot easily distinguish multiple transitions on the same aggregate.

### 6.1. `eventId` Does Not Replace Business Operation ID

Two different events can report on the same Order state. Either the same `eventId` redelivers, or two `eventId`s represent distinct business transitions. Deduplicating by `eventId` must pair with projection **versions and invariants**.

### 6.2. Clock Timestamps Do Not Replace Sequences

Servers experience clock skew; events across partitions arrive out of timestamp order. Updating state purely on `occurredAt` lets a delayed older event overwrite a newer one. Use **authoritative sequences/`aggregateVersion`s** whenever per-aggregate ordering matters.

### 6.3. Event Payloads and Privacy

Reconciliation needs identifiers, not necessarily full customer profiles. Avoid stuffing card numbers, tokens, or PII into events merely for convenient rebuilds. You can reference authoritative sources, provided source endpoints still retain required historical data during replays.

## 7. Guaranteeing Event Emission from Source with Outbox/CDC

One source of drift starts with dual writes:

~~~text
1. UPDATE orders SET status='CONFIRMED'
2. COMMIT database
3. Publish OrderConfirmed
4. Process crashes before step 3
~~~

Without recovery, the source changed yet the event never reaches the broker.

**Transactional Outbox:** business state and outbox record commit in the same local transaction.

~~~sql
BEGIN;

UPDATE orders
SET status = 'CONFIRMED', version = version + 1
WHERE order_id = 'O-8421';

INSERT INTO outbox (
    event_id, aggregate_id, aggregate_version, event_type, payload
)
VALUES (
    'evt-order-8421-v7',
    'O-8421',
    7,
    'OrderStatusChanged',
    '{"orderId":"O-8421","status":"CONFIRMED"}'
);

COMMIT;
~~~

Illustrative SQL; production needs version guards, safely generated `eventId`s, and payloads matching committed state. Publisher/CDC reads the outbox and sends to the broker.

Outbox reduces the risk of **committing business state while losing publish intent**. Publishers can still emit duplicates when crashing after publish before marking sent; consumers must be idempotent.

### 7.1. CDC Can Replay

Change Data Capture reads transaction logs or change streams; connectors can restart, snapshot, hit schema changes, or retry. Never assume CDC delivers strictly once to every downstream. Depending on technology, manage offsets, snapshot barriers, retention, and duplicates.

### 7.2. Retain Outbox Long Enough for Recovery

If a publisher breaks for three days yet the outbox keeps only one day and deletes unsent rows, source and projection diverge permanently. Base retention on worst-case lag, failure policies, and rebuild needs; never purge pending outbox rows simply for aging out.

### 7.3. Design for Auditability

For important updates, preserve a trail across:

- Committed transaction or aggregate version.
- Corresponding outbox event.
- Publish/ACK timestamps.
- Broker topic/partition/offset if applicable.
- Consumer/committed checkpoint.
- Post-processing projection version.

Not every system needs all fields in one table, yet investigators must be able to correlate this trail via stable IDs.

## 8. Idempotent Projectors: Preventing Double Counting and Enabling Safe Reprocessing

Projectors typically run under at-least-once delivery. A standard pattern records an event-processing marker in the same transaction updating the read model.

~~~sql
CREATE TABLE projection_inbox (
    projection_name TEXT NOT NULL,
    event_id TEXT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (projection_name, event_id)
);

CREATE TABLE order_read_model (
    order_id TEXT PRIMARY KEY,
    customer_id TEXT NOT NULL,
    status TEXT NOT NULL,
    total_minor BIGINT NOT NULL,
    currency CHAR(3) NOT NULL,
    last_source_version BIGINT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
~~~

Processing path:

~~~text
Receive event E
BEGIN local projection DB
  Atomically insert (projectionName, eventId) into inbox
  If already present: no-op
  Else:
    Check aggregate version and state transition
    Apply projection changes
COMMIT
ACK broker / commit offset
~~~

If a crash hits before commit, inbox and projection update roll back together. If a crash hits after commit before ACK, redelivery sees the marker and avoids applying twice.

### 8.1. Why Is an Inbox Alone Not Enough?

Two events with different `eventId`s arriving out of order still corrupt read models. An event with a version below `last_source_version` must not overwrite a newer entity version. An event jumping multiple versions indicates a **missing gap**, requiring wait/replay policies or source reconciliation.

### 8.2. Use Conditional Sets/Updates Instead of Blind Increments

When storing order status, versioned updates enforce monotonicity:

~~~sql
UPDATE order_read_model
SET status = 'CONFIRMED',
    last_source_version = 7
WHERE order_id = 'O-8421'
  AND last_source_version < 7;
~~~

However, this is valid only if event version 7 carries full state required by the projection or gaps are handled separately. For delta events like `ItemAdded`, skipping version 6 and applying version 7 loses version 6's effect. Distinguish **state replacement events** from **delta events**.

### 8.3. For Aggregates / Counters

A `RevenueAdded` event must never be added multiple times. Persist individual facts keyed uniquely by `eventId` and aggregate them, or update totals **inside the same transaction as the marker**. When repairing, the safest method is usually **recomputing from authoritative facts**, not blindly adding an unexplained delta difference.

## 9. Ordering and Event Gaps

Suppose Order `O-8421` is at version 10 at source. Projection applied version 8, yet receives version 10 before version 9.

Strategies:

1. **Buffer:** wait for version 9 for a bounded time, then apply in order.
2. **Replay:** fetch missing event version 9 from logs/event store.
3. **Refresh aggregate:** if source exposes a full-state API, recompute projection up to version 10 and skip older deltas.
4. **Mark for reconciliation:** if data is missing, enqueue the record for owned reconciliation.

Never silently apply delta version 10 when version 9 is needed for accurate computation.

### 9.1. Broker Ordering Is Bounded

Kafka guarantees order within a single partition by offset, not globally across partitions. Partition keying by `aggregateId` keeps events for one aggregate in the same partition when producer/config respect that rule. Even then, migrations, multiple sources, retries, or repartitioning still require state/version guards.

### 9.2. Late Events Arriving After Repair

Reconciliation repairs the projection up to version 10. Later, the projector receives a delayed version 9. Without conditional version guards, the projection regresses. **Every projection write path—live projectors and repair workers alike—must obey the monotonic version policy.**

## 10. Checkpoints: Progress Markers Do Not Prove Data Correctness

A consumer may record:

~~~text
topic=orders
partition=2
committedOffset=9180
~~~

This only shows consumption position recorded per broker mechanics; it **does not prove** every event before that offset applied cleanly to the projection if code ACKed early, swallowed exceptions, or suffered write errors.

Under at-least-once, the safer order is:

1. Read event.
2. Commit projection DB transaction (inbox + read model).
3. Commit offset/ACK.

Crashing after step 2 before step 3 causes redelivery, where idempotent handling blocks duplicate effects. Committing offsets before step 2 risks dropping updates.

### 10.1. Per-Partition Checkpoints

Multi-partition topics cannot track only a single "highest topic offset." Track progress per partition or per supported source granularity. When processing a partition in parallel, commit offsets only for **contiguous completed records**, never jumping past an unfinished event without explicit policy.

### 10.2. Checkpoints for Backfills and Repairs

A reconciliation job scanning key ranges can persist:

- Job ID, projection name, and source watermark.
- Scan start/end by partition/range.
- Last completed cursor/`lastKey`.
- Scanned count, mismatch count, and repaired count.
- Retryable errors and next retry timestamp.
- Status: `STOPPED`/`RUNNING`/`COMPLETED`/`NEEDS_REVIEW`.

Advance the cursor only after that batch's findings are **durably persisted**, avoiding skipped ranges on restart.

## 11. Distinguishing Projection Lag from Data Drift

A projection can hold valid state that is merely delayed by backlog.

Example:

~~~text
10:00:00 Order O-8421 version 7 COMMIT
10:00:01 Outbox record published
10:00:02 Broker stores event
10:00:03 Projector processing backlog
10:00:06 Read model updated to version 7
~~~

If the contract permits 10 seconds of staleness, this is normal. If after 30 minutes the read model remains at version 6, investigate.

### 11.1. Defining Freshness SLOs

A team might set:

- 99% of changes reflected in projection within 10 seconds at target load.
- 99.9% of changes reflected within 60 seconds, excluding announced maintenance.
- Every mismatch exceeding the grace period has an owner and reconciliation workflow.

Numbers are illustrative. Specify the starting clock: business commit, outbox creation, broker publish, or event consumption. Measuring only from broker publish misses events stuck in the outbox; measure **end-to-end freshness** as well.

### 11.2. Understanding Lag Across Layers

| Layer | Indicator |
| --- | --- |
| Source -> Outbox | Unpublished records, max outbox age |
| Outbox -> Broker | Publish latency/errors |
| Broker -> Consumer | Per-partition consumer lag |
| Consumer -> Projection | Commit latency, DB write errors |
| Projection -> API | Cache TTL, read replica lag, index refresh delay |
| Reconciliation | Queue age, mismatch age, repair completion |

Never blame every anomaly on "Kafka lag." The broker may be empty while projections appear stale due to old caches or index refresh intervals.

## 12. Defining Projection Correctness Conditions

Before reconciling, formalize the **invariant / expected function**.

Example for `OrderByCustomer`:

~~~text
Projection(OrderId) =
  {
    customerId,
    latestStatus,
    totalMinor,
    currency,
    aggregateVersion
  }
matching Order state at an agreed sourceVersion.
~~~

For `RevenueDaily`:

~~~text
Revenue(day, currency) =
  SUM(eligible confirmed payment facts)
  - SUM(eligible refund facts)
per defined accounting policy.
~~~

This revenue formula is illustrative; production must nail down recognition timing, timezones, currency conversions, settlement/refund logic, and ledger rules. A "wrong" report often stems from two teams using different metric definitions rather than lost events.

### 12.1. Versioned Projection Definitions

If projection logic changes from counting only `OrderConfirmed` to subtracting `Refund`, track `projectionDefinitionVersion` alongside `schemaVersion`. Comparing source data under an old definition against a new projection creates false mismatches.

### 12.2. Avoiding Non-Determinism

A projection rebuilds cleanly when identical sources and definition versions always yield identical outputs. If code reads current wall-clock time, randomness, "live" exchange rates, or mutable lookup services without recording historical values, replays yield divergent results.

Distinguish data **captured at event time**, data looked up by **specific version**, and data where live values are acceptable. For auditability, store sufficient facts/versions for deterministic rebuilds.

## 13. Key-Based Reconciliation Technique

A common technique compares projections against sources across keys at an aligned point:

1. Enumerate `aggregateId`s within a partition/range.
2. Read authoritative state at snapshot/watermark.
3. Compute expected projection under definition version.
4. Read actual projection for the same key.
5. Canonicalize data and compare meaningful fields.
6. Classify mismatches: `missing`, `extra`, `outdated`, `content mismatch`.
7. Repair if safe conditions hold; otherwise queue for review.
8. Re-verify once the projection catches up to the watermark.

### 13.1. Do Not Compare Raw JSON Strings Unnecessarily

JSON differs in key order, whitespace, numeric types, and timestamp formatting while carrying identical meaning. Canonicalize before comparing:

- Select only business fields belonging to the projection.
- Normalize timezones and timestamp precision.
- Normalize monetary amounts to minor units + currency, avoiding ambiguous floats.
- Define whether `null` differs from a missing field.
- Sort arrays if the domain treats them as sets; preserve order if order matters.
- Normalize Unicode where required by contract.
- Strip non-semantic metadata like `updatedAt`/`traceId`.

### 13.2. Do Hashes/Checksums Help?

Hashing canonical business fields detects mismatches quickly:

~~~text
expectedHash = hash(canonical(expectedProjection))
actualHash   = hash(canonical(actualProjection))
~~~

Differing hashes prove canonical data differs; matching hashes provide strong evidence yet do not prove the definition logic is bug-free, and carry theoretical collision risk. Choose a proper hash algorithm and store **`canonicalization version`** if comparing across deploys.

Never hash raw objects containing non-deterministic fields like `generatedAt`, `replicaLatency`, or unstable JSON key ordering.

## 14. Reconciling by Partition, Time Bucket, and Aggregate Version

With billions of records, comparing every key hourly is too costly. Structure reconciliation in tiers:

**Tier 1 — High-level aggregates:** row counts, max versions, min/max timestamps, currency/time-bucket totals.

**Tier 2 — Partitioned checksums:** deterministically ordered aggregate hashes per partition/tenant/time bucket to narrow down suspect slices.

**Tier 3 — Key-level diff:** inspect individual `aggregateId`s inside divergent slices.

**Tier 4 — Repair:** recompute single aggregates or rebuild shards/indexes.

Caveats:

- Matching counts do not prove matching data.
- Matching sums can mask offsetting errors.
- Hashes depend on canonicalization and scope alignment.
- Event-time bucketing differs from processing-time bucketing.
- Comparing across misaligned timestamps triggers false positives.

### 14.1. Sampling vs. Full Reconciliation

Sampling saves cost and spots trends, yet can miss rare high-impact errors. Financial or sensitive datasets may require scheduled full scans, partition rotations, or checking every changed key.

A balanced plan often combines:
- Near-real-time drift signals via versions/lag.
- Incremental reconciliation for recently modified keys.
- Periodic deep reconciliation by partition.
- Full rebuilds/restore tests on schema changes or major incidents.

## 15. Snapshots and Watermarks: Never Repair Using Stale Snapshots

Suppose reconciliation reads source at version 12 and takes 5 seconds to recompute. Meanwhile, the live projector already applied version 13. Unconditionally upserting version 12 regresses data.

A safe strategy:

~~~text
Source snapshot for O-8421: version=12
Expected projection computed for version 12
Actual projection now: version=13
Repair write with guard:
  only update if actualVersion < 12
Result: no-op because actual version 13 is newer.
~~~

To fix **corrupted content at the exact same version** (`version=12` yet hash mismatches), track `projectionDefinitionVersion`/generation and explicit concurrency rules. Checking version alone does not verify content correctness.

### 15.1. Checkpoints Do Not Replace Source Snapshots

A broker offset checkpoint like 9180 does not automatically yield a consistent PostgreSQL snapshot as of that exact moment. Coordinate commit sequences/CDC LSNs or engine-supported snapshot + change-capture boundaries.

### 15.2. CDC Snapshot + Streaming

When reloading large datasets, a viable flow is:

1. Establish a CDC boundary or snapshot watermark.
2. Read a consistent source snapshot per database capabilities.
3. Build the projection from the snapshot.
4. Consume changes emitted from the watermark onward.
5. Catch up to a fresh boundary and cut over.
6. Continue normal streaming.

Verify exactly how your CDC connector handles snapshots, transaction boundaries, offsets, DDL, and event ordering; never guess that a snapshot timestamp alone prevents gaps.

## 16. When to Repair Record-by-Record vs. Rebuild?

| Scenario | Usually suitable option | Why |
| --- | --- | --- |
| A few orders missing from read model | Recompute/upsert by key | Narrow scope, easy to verify |
| One partition missed a range of events | Replay from checkpoint if within retention | Preserves stream semantics, avoids scanning source |
| Transform bug affected millions of records | Rebuild projection with fixed code | Key-by-key repair easily misses records |
| Search index changed mappings/analyzers | Build new index and swap alias | Avoids in-place reindex downtime |
| Authoritative event store, new projection needed | Deterministic replay | Complete history available |
| Events expired past retention, source DB intact | Backfill from source + CDC catch-up | Event log alone lacks history |
| Discrepancy involving real money | Source verification + controlled repair/manual review | Never auto-fix using simple counts |
| Projection merely lagging a few seconds | Wait within SLO / monitor | Avoids overwriting incoming live events |

Do not treat full rebuilds as a knee-jerk fix for every glitch. A full-system rebuild can take hours, overload sources, and incur massive egress.

### 16.1. Repairing from Current State Can Lose History

If a projection needs historical facts, current Order state cannot reconstruct past transitions. For example, daily revenue relies on payment settlement events: inspecting the current Order may not reveal refund dates or prior settlement states. Retain authoritative event stores/ledgers/historical sources per policy.

## 17. Key-Level Incremental Repair: Guarded Solution

A repair command might look like:

~~~json
{
  "repairId": "repair-2026-11-O8421",
  "projection": "OrderByCustomer",
  "aggregateId": "O-8421",
  "expectedSourceVersion": 12,
  "projectionDefinitionVersion": 4,
  "reason": "MISSING_OR_STALE",
  "requestedAt": "2026-11-11T11:00:00Z"
}
~~~

Worker:
1. Verify authorization and tenant boundaries.
2. Read authoritative source/state per contract.
3. Recompute expected projection at the proper version.
4. Read actual projection.
5. Update only when version/generation guards hold.
6. Log before/after hashes/versions for audit without storing extra PII.
7. Mark repair complete after commit.
8. Verify via readback/metrics.

### 17.1. Repair Jobs Must Be Idempotent

If a repair task redelivers after a crash, it must never double counters or overwrite newer projections. Use stable `repairId`s and version-guarded "set/recompute to expected state" actions rather than blindly adding deltas.

### 17.2. Do Not Delete "Extra" Records Before Verifying

A projection holds product `P100`, yet the source scan missed it. Maybe the source scan skipped a tenant partition, used a bad filter, or archived the record. Before deleting, verify authority, soft/hard delete contracts, and snapshot completeness. For legal or audit data, uncontrolled deletes destroy evidence.

## 18. Zero-Downtime Cutover Rebuilds

When drift is widespread or transform logic changed, building fresh is often safer than patching in place.

Rebuild workflow:

~~~mermaid
flowchart TD
    A["Select source snapshot + watermark"] --> B["Create new projection generation"]
    B --> C["Backfill / replay historic data"]
    C --> D["Catch up live events after watermark"]
    D --> E["Validate counts, versions, hashes, queries"]
    E --> F{"Acceptance criteria met?"}
    F -- "No" --> G["Investigate / retry without cutover"]
    F -- "Yes" --> H["Atomic pointer / alias cutover"]
    H --> I["Monitor new generation"]
    I --> J["Retire old generation after rollback window"]
~~~

### 18.1. Use Separate Generations

Create `projection_v2` or `index_v2` instead of deleting the active index while clients query it. Once new data is complete and verified, swap aliases or routing pointers atomically where infrastructure supports it.

For SQL read models, use separate tables or a generation column plus a planned routing layer or view switch. Exact atomicity depends on the engine and deployment setup.

### 18.2. Catching Up with the Live Stream

If rebuilding takes 4 hours, events emitted during those 4 hours must still apply. Options:

- Snapshot + CDC from watermark.
- Dual-consuming live events into the new generation.
- Replaying from protected offsets.
- Comparing checkpoints/versions prior to cutover.

Prevent **gaps** (missed updates across the snapshot/stream boundary) and **duplicate-causing overlaps** (applying the same update from both snapshot and CDC twice). Idempotent designs + version guards handle overlap safely; test CDC snapshot semantics carefully.

### 18.3. Pre-Cutover Verification

Do not compare only row counts:

- Record counts per tenant/partition.
- Status distributions and business aggregates.
- Version checks and checksum/key-level diffs.
- Query correctness across diverse test cases.
- API latency and search relevance if applicable.
- Access control / tenant isolation.
- Freshness/lag once connected to the live stream.
- Rollback readiness and cost of dual-running.

### 18.4. Rollback

Retain the older generation across a policy-defined rollback window so you can switch back if the new generation has bugs. Never delete immediately upon cutover. If data kept mutating, rollbacks also need a catch-up plan rather than pointing blindly back to a stale index.

## 19. Event Sourcing: The Event Stream Is Authoritative

In **event sourcing**, aggregate state is constructed by folding a sequence of events:

~~~text
OrderCreated
ItemAdded
ItemAdded
OrderConfirmed
PaymentCaptured
OrderCancelled
~~~

Current-state projections compute as:

~~~text
state_0 = initialState
state_1 = apply(state_0, event_1)
...
state_n = apply(state_(n-1), event_n)
~~~

Requirements:

- Event schemas contain sufficient information.
- Per-aggregate order is established.
- Transformations are versioned and deterministic.
- Event logs retain full history or pair with trustworthy snapshots.
- Side effects like emails/charges are suppressed while rebuilding read models.

### 19.1. Snapshots Do Not Replace Event History for All Use Cases

Snapshots speed up rebuilds, yet require knowing which `aggregateVersion` the snapshot reflects and which events follow. If a snapshot ages out or corrupts, replaying from the event store may be necessary. Never delete important events simply because a snapshot exists without clear retention/compaction policies.

### 19.2. A Projection Bug Does Not Mean the Event Store Is Wrong

If the event store holds valid sequences, projections can rebuild cleanly. However, the event store can also hold a buggy committed business command; fix that via domain correction/compensating events rather than silently editing or deleting history outside contracts.

## 20. Transactional DB + Outbox: Sources Are Not Necessarily Event Logs

In non-event-sourced architectures, events may carry only **change notifications**, lacking enough history to reconstruct full state. Example:

~~~json
{
  "eventType": "ProductUpdated",
  "productId": "P100",
  "aggregateVersion": 18
}
~~~

If a consumer lags or loses events, querying Catalog Service/DB yields the latest state. Yet if you need hourly price history reports, current Product state does not suffice; you need dedicated history/ledgers or contracted full-content events.

**Rule:** choosing to rebuild from **event logs**, **snapshot databases**, or **business ledgers** must rest on what is authoritative and which history must be preserved.

## 21. Reconciling Aggregates/Counters Requires Extra Care Over State Records

For an order-by-ID projection, you can recompute the entire row from the Order source. For revenue/counters, double-counting and ordering risks are higher.

`RevenueDaily` example:

~~~text
PaymentCaptured(paymentId=P1, amount=200000, currency=VND)
PaymentCaptured(paymentId=P2, amount=300000, currency=VND)
RefundSucceeded(refundId=R1, paymentId=P1, amount=50000)
Expected net (illustrative) = 450000 VND
~~~

If `P1` replays, a handler adding 200,000 again inflates revenue to 650,000. If `RefundSucceeded` is dropped, reports read 50,000 too high.

Safeguards:

- Store individual facts with unique business IDs.
- Define clearly which payments/refunds count and on which accounting date.
- Aggregate from facts rather than unbacked counters.
- Upsert facts idempotently.
- Recompute day/currency partitions from authoritative facts during reconciliation.
- Handle late transactions, timezones, partial refunds, and adjustments.

**Never use `SUM` from a suspect projection to prove that same projection is accurate.** Compare against an independent authoritative source.

### 21.1. Is Patching Counters with Deltas Safe?

Only when you know the exact difference and cause, enforce concurrency guards, and prevent re-applying the delta. Otherwise, recomputing/setting the expected total from snapshots/versions is easier to verify. For reporting, partition/time-bucket rebuilds often fit best.

### 21.2. Metric Definitions Can Differ from Source Data

`OrderCancelled` does not mean every payment was refunded; `RefundPending` differs from `RefundSucceeded`. If revenue reports exclude unsettled amounts, reconciliation must follow **exact accounting rules** rather than simply counting `CONFIRMED` orders.

## 22. Handling Deletes, Tombstones, and TTLs

Projections can diverge in two directions:

- Records missing despite still being valid at source.
- Records remaining despite being deleted or hidden at source.

A **tombstone/delete event** carrying identity/version and deletion semantics instructs downstream to remove or deactivate records. Watch out for:

- "Soft delete" differs from hard delete.
- Cache TTL expiration does not mean source business deletion.
- Search indexes must drop old documents scoped by tenant.
- Event log retention can erase delete history if rebuilding from incomplete snapshots.
- Restoring old backups can accidentally resurrect deleted records.
- Privacy regulations require erasing/hiding data across read models, logs, and archives per legal policy.

### 22.1. Version Guards for Deletes

If `Delete(version=12)` arrives after `Create(version=13)`, never delete the newer record simply because a delete arrived. Store tombstones with versions even after document deletion so stale updates cannot "resurrect" records.

### 22.2. Data Retention and Historical Events

A system needing 12-month rebuild capability while the broker retains 7 days requires archives/event stores or reliable snapshots/backfills. Design projection, event log, source history, and backup retention together.

## 23. Schema Evolution: Why Replaying with New Code Can Differ from Old Data

Events outlive many deployment cycles. Suppose v1 stored `total` as decimal VND, v2 stored `totalMinor` as integer, and v3 added `currency`.

If a projector treats v1 events as v3, it can mis-scale numbers or crash serialization. Systems need:

1. `schemaVersion` stamped in events.
2. Serializers/upcasters or compatibility layers.
3. Defaults/missing-field checks.
4. Tests using historical event fixtures.
5. `projectionDefinitionVersion` tracking.
6. Explicit criteria for full rebuilds.
7. Retaining old-event decoding code as long as replays/backfills need it.

### 23.1. Transforms Depending on External Lookups

If `ProductPriceChanged` carries only `sku` and projectors look up live prices, historical replays compute different prices than when the event fired. When exact history matters, events or authoritative history must store sufficient versioned data.

### 23.2. Schema Migrations Can Trigger False Drift

A v2 projection adds a new field absent in v1. Byte-comparing a v1 hash against a v2 hash flags every record as mismatched. Hash canonical business fields under matching projection definition versions.

## 24. Multi-Tenant Services and Scoping Reconciliation

A multi-tenant SaaS may share brokers/topics/indexes while keeping data isolated by tenant. During reconciliation:

- Every source lookup and projection query must enforce tenant authorization.
- Composite keys must include `tenantId` if business IDs are only unique per tenant.
- Rebuilds must never leak Tenant A data into Tenant B.
- Search aliases/filters must enforce visibility.
- Repair logs must exclude PII payloads or cross-tenant data.
- Batch jobs need rate limits/fairness so one huge tenant cannot starve others.

A data drift bug missing a tenant filter can be far worse than a missing record: it causes a **data breach**. Treat it as a security incident.

## 25. Durable Reconciliation State Model

Reconciliation jobs can run for hours and therefore need durable state:

~~~sql
CREATE TABLE reconciliation_jobs (
    job_id TEXT PRIMARY KEY,
    projection_name TEXT NOT NULL,
    projection_generation TEXT,
    definition_version INTEGER NOT NULL,
    source_watermark TEXT,
    state TEXT NOT NULL,
    next_cursor TEXT,
    scanned_count BIGINT NOT NULL DEFAULT 0,
    mismatch_count BIGINT NOT NULL DEFAULT 0,
    repaired_count BIGINT NOT NULL DEFAULT 0,
    started_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    completed_at TIMESTAMPTZ
);

CREATE TABLE reconciliation_findings (
    job_id TEXT NOT NULL,
    aggregate_id TEXT NOT NULL,
    tenant_id TEXT,
    expected_version BIGINT,
    actual_version BIGINT,
    finding_type TEXT NOT NULL,
    state TEXT NOT NULL,
    expected_hash TEXT,
    actual_hash TEXT,
    last_error_code TEXT,
    PRIMARY KEY (job_id, aggregate_id, tenant_id)
);
~~~

This is a logical example, not a fixed schema; primary key choices depend on how your database handles nullable columns/`tenant_id`. You may use a non-null tenant scope key to prevent `NULL` uniqueness quirks.

### 25.1. Why Track a Job Cursor?

If a job scans one million records and crashes at record 900,000, a persisted cursor lets it resume without restarting from scratch. Update the cursor **only after the batch's findings are durably saved**. Advancing the cursor before commit risks skipping records.

### 25.2. Persisting Repair Audits

Every repair needs:

- Repair/job ID.
- Projection name, generation, and source watermark.
- Authorized key/tenant.
- Expected vs. actual versions/hashes.
- Divergence type.
- Guarded update condition and outcome.
- Automated actor / approving human.
- Timestamp, reason, and incident link.
- Post-repair verification status.

Avoid storing full sensitive records if hashes/references suffice for investigation.

## 26. Two-Phase Reconciliation Algorithm

A practical flow:

### Phase A — Discover

~~~text
start reconciliation job with source watermark W
for each assigned partition or key range:
    read source snapshot at/compatible with W
    compute expected projection under definition D
    read actual projection and its version
    classify differences:
        MISSING, EXTRA, STALE, CONTENT_MISMATCH, GAP
    write findings durably
    commit batch cursor
~~~

### Phase B — Repair

~~~text
for each unresolved finding:
    fetch authoritative state again if needed
    ensure tenant and definition version are correct
    calculate expected state and sourceVersion
    read current projection version/generation
    if a newer correct state already exists:
        mark finding RESOLVED_BY_LIVE_STREAM
    else if guarded update is safe:
        upsert/delete projection using version guard
        verify post-write state
        mark finding REPAIRED
    else:
        mark NEEDS_REVIEW with reason and owner
~~~

Separating discovery and repair controls risk and allows human approval before writes. Smaller systems can process batch-by-batch in one worker, yet **must never skip snapshots/guards** while live traffic runs.

### 26.1. Never Use Unconditional Updates

Example:

~~~sql
UPDATE order_read_model
SET status = 'CONFIRMED',
    last_source_version = 12
WHERE order_id = 'O-8421'
  AND last_source_version < 12;
~~~

This statement merely illustrates a guard. If the projection is already at version 12 with corrupted content, a separate repair mechanism and `projectionDefinitionVersion`/generation are required. If the projection is at version 13, this becomes a safe no-op preventing downgrade.

### 26.2. Reconciling One Record May Span Multiple Tables

`OrderByCustomer` may span a root table and an items table. Patching one table without the other leaves an inconsistent read model. Within one database, commit related changes in a local transaction. Across multiple stores, use generation publishing/swapping or recoverable repair workflows.

## 27. Java/Spring Boot: Version-Guarded Projector Sketch

Illustrative mechanism code, not a runnable project:

~~~java
@Service
public class OrderProjectionHandler {

    private final ProjectionInboxRepository inbox;
    private final OrderReadRepository readModel;

    public OrderProjectionHandler(
            ProjectionInboxRepository inbox,
            OrderReadRepository readModel) {
        this.inbox = inbox;
        this.readModel = readModel;
    }

    @Transactional
    public void onOrderStatusChanged(OrderStatusChanged event) {
        boolean fresh = inbox.tryInsert(
            "order-read-model", event.eventId());

        if (!fresh) {
            return;  // Duplicate message.
        }

        var current = readModel.findByOrderIdForUpdate(
            event.orderId());

        if (current.isPresent()
                && current.get().sourceVersion() >= event.version()) {
            return;  // Older or same-version state.
        }

        if (event.isFullStateEvent()) {
            readModel.upsertFromEvent(event);
        } else {
            readModel.applyDeltaWithGapCheck(event);
        }
    }
}
~~~

Production requirements:

- Inbox marker and projection update share **the same real transaction**.
- `tryInsert` must be atomic via `UNIQUE`/upsert, not unlocked check-then-insert.
- If a version gap occurs, never commit the marker and lose the ability to apply the delta: persist into a pending-gap queue with separate state, or roll back for retry per policy.
- `readModel` needs business keys/tenant scopes, concurrency guards, and schema validation.
- Broker ACK/offset commits after the DB transaction per framework semantics.
- Invalid schemas/permanent errors need DLQ/quarantine and owners.
- Never let this listener send emails/charges in replay mode.

**Warning:** this snippet assumes full-state events can skip intermediate versions for current-state projections; if projections also maintain delta-dependent side effects/counters, process every intermediate transition.

## 28. Java/Spring Boot: Source-Version Repair Sketch

A repair service showing boundaries:

~~~java
@Service
public class OrderProjectionRepair {

    private final OrderAuthoritativeClient source;
    private final OrderReadRepository readModel;
    private final RepairAuditRepository audit;

    public OrderProjectionRepair(
            OrderAuthoritativeClient source,
            OrderReadRepository readModel,
            RepairAuditRepository audit) {
        this.source = source;
        this.readModel = readModel;
        this.audit = audit;
    }

    public void repair(String tenantId, String orderId, String repairId) {
        // Call source outside local read-model DB transaction.
        var authoritative = source.getOrderState(tenantId, orderId);
        var expected = OrderProjectionMapper.map(authoritative);

        // In production: execute guarded upsert and audit atomically.
        boolean applied = readModel.upsertIfVersionOlder(
            tenantId, orderId, expected, authoritative.version());

        audit.recordRepairAttempt(
            repairId, tenantId, orderId,
            authoritative.version(), applied);
    }
}
~~~

Sketch only; omits transaction boundaries, retries, same-version corruption handling, snapshot coherence, permission checks, and race protection. Production should:
- Wrap guarded upsert and audit in one transaction if needed.
- Query authorized endpoints instead of accessing another service's DB directly.
- Enforce retry budgets and deadlines on source lookups.
- Never delete projections blindly if source state is uncertain.
- Keep repair tasks idempotent via `repairId`/operation identity.
- Prevent stale repairs from overwriting newer live updates.

## 29. Case Study 1: `OrderByCustomer` Missing Orders After Outage

**Assumptions:** Order DB holds `O-8421`, version 8, status `CONFIRMED`. `OrderByCustomer` has version 6, status `PENDING`. The broker suffered a 40-minute outage; some events remain in the outbox.

### 29.1. Diagnosis

1. Check Order authoritative state/version.
2. Check whether outbox events version 7/8 committed and published.
3. Inspect broker retention/partitions/offsets.
4. Check projector lag, retries, and DLQs.
5. Inspect inbox event IDs/versions.
6. Verify whether read-model DB writes failed or a consumer ACKed early.
7. Distinguish "not yet arrived" from "checkpoint passed yet state stayed stale."

### 29.2. Recovery

If events remain intact and projector logic is sound, replay idempotently from a safe checkpoint. If events expired or only current state is needed, recompute `O-8421` from Order source and guarded-upsert version 8.

After fixing, verify:
- status and version match.
- `customerId`/tenant match.
- newer live events were not overwritten.
- outbox/broker/consumers have no abnormal backlogs.
- drift monitors stop reporting the mismatch after the grace period.

Never patch one row and ignore the root cause—other orders may be missing too.

## 30. Case Study 2: Search Index Retains Deleted Products

**Assumptions:** Catalog unpublished product `P100`, yet Search API still returns `P100`.

Possible causes:

- `ProductDeleted`/`ProductUnpublished` never emitted.
- Tombstones ignored.
- Search index consumer failed yet ACKed the message.
- Search refresh/cache delayed.
- Index alias still points to an older generation.
- Wrong tenant filter or status filter.
- An older `ProductUpdated` event "resurrected" the document after delete.

### 30.1. Resolution Plan

1. Verify Catalog authoritative state and version.
2. Check delete/unpublish events, outboxes, and indexing logs.
3. Inspect index document version/alias/cache.
4. If the document must be removed, issue a **versioned delete** per policy.
5. Block stale update events from recreating old documents.
6. Add appropriate tombstone/version retention.
7. Test replays, index rebuilds, and data deletion/privacy compliance.

For temporarily unpublished products, updating status/filter flags rather than deleting metadata entirely may be needed depending on domain rules.

## 31. Case Study 3: Revenue Report Double-Counted

**Assumptions:** Payment event `E100` redelivered after a consumer crash. `RevenueDaily` projection added revenue twice.

### 31.1. Detection

- Source payment facts contain unique `paymentId`s.
- `RevenueDaily` sum exceeds the total recomputed from authoritative facts.
- Inbox missed `E100` marker, or marker did not commit with the counter update.
- Broker performed redeliveries after an outage.

### 31.2. Recovery

Do not merely subtract one amount manually if other duplicates may exist. Instead:

1. Confirm business revenue definition by currency/day.
2. Pick snapshot/watermark and authoritative payment/refund facts.
3. Recompute each affected bucket/partition.
4. Persist outputs with generation/version guards or swap summary tables.
5. Fix consumer to deduplicate atomically.
6. Fault-test crashes after commit before ACK.
7. Audit report adjustments and incident root cause.

If data feeds official financial reporting, follow governance approval/reconciliation procedures; never treat read models as accounting ledgers.

## 32. Case Study 4: Event Sourcing with a Buggy Projector Version

**Assumptions:** The event store holds 10 million Order events. One projector version applied buggy discount math for 2 days, corrupting many records.

Appropriate plan:

1. Fix logic/definition and assign a new version.
2. Use the authoritative event store and schema-compatible snapshots/replays.
3. Build the new projection generation alongside live traffic.
4. Catch up to watermark and compare outcomes.
5. Run domain acceptance tests across varied order types.
6. Cut over aliases/routing once evidence passes.
7. Retain old generation during rollback window.
8. Plan handling if post-cutover mismatches emerge.

Never run a blanket `UPDATE` reducing totals across rows if discount rules vary over time and require accurate replay.

## 33. Observability for Projection Integrity

Useful metrics:

| SLI / metric | Meaning |
| --- | --- |
| End-to-end propagation latency p50/p95/p99 | Source commit to projection applied |
| Outbox oldest pending age | Unpublished intents |
| Broker consumer lag per partition | How far behind consumers trail |
| Projection write failure rate | DB/index update failures |
| Inbox duplicate hit rate | Detected redeliveries |
| Version gap count | Missing per-aggregate sequences |
| Out-of-order event count | Older versions arriving after newer ones |
| Drift findings by type | `MISSING`/`EXTRA`/`STALE`/`CONTENT_MISMATCH` |
| Drift rate per million aggregates | Discrepancy rate scaled by size |
| Oldest unresolved drift age | Longest-standing mismatch |
| Reconciliation scan coverage | Keys/partitions checked |
| Reconciliation duration/cost | Cost of running reconciliation |
| Repair success/failure/conflict | Fix efficacy and races with live updates |
| Projection generation freshness | Whether rebuild caught up to live |
| DLQ backlog and age | Unprocessable messages |
| Business anomaly rate | Wrong revenue, leaked products, missing orders |

Keep metric labels bounded. Never attach every `orderId` as a metric label causing high cardinality; put `orderId` in structured logs/traces/audits instead of time-series metrics.

### 33.1. Alerts Must Separate Lag from Drift

A "consumer lag > 1 minute" alert and a "projection has 500 records drifted over 1 hour" alert mean different things. Lag can shrink by adding consumer capacity, whereas drift from early ACKs may persist even after lag returns to 0.

### 33.2. Recovery SLOs

Illustrative example:
- 99% of source changes visible within 30 seconds.
- Ordering data drift detected within 15 minutes.
- Verified mismatches assigned an owner within 30 minutes and remediation within 2 hours.
- Critical projections have documented rebuild plans and rehearsed recovery times.

Align numbers with business needs, load, and cost rather than copying sample SLOs blindly.

## 34. The Cost of Reconciliation

Reconciliation is not free. It consumes:

- Read I/O on authoritative DBs.
- Cross-region/account data transfer.
- CPU for canonicalization/hashing/aggregation.
- Storage for snapshots and staging/index generations.
- Broker replay and consumer compute.
- Write amplification during repairs/reindexing.
- Engineering operations, audits, and exception handling.

### 34.1. Avoid Overloading Production

Never scan the entire Orders table during peak checkout hours if it hurts transaction latency. Options:
- Use consistency-appropriate read replicas/snapshots.
- Small rate-limited batches.
- Partition scans by tenant/date/key.
- Prioritize recently changed keys and critical projections.
- Pause automatically when source load spikes.
- Enforce concurrency caps, retry backoff, and circuit breakers.
- Balance deadlines against data criticality.

A reconciliation job triggering a source outage causes worse harm than the original drift.

### 34.2. Choose Frequency by Risk

A product search index tolerating seconds of eventual consistency can scan daily. A financial revenue/ledger projection may need tighter batch or streaming cross-checks. Base frequency on **cost of divergence**, not merely job runtime cost.

## 35. Access Control and Audit Governance

Reconciliation workers hold broad read privileges and bulk projection-write privileges, making them sensitive components:

- Dedicated service identity with least privilege.
- Never allow repair workers to modify authoritative sources unless under a dedicated authorized workflow.
- Restrict allowed tenants, entities, and mutable fields.
- Require approval for high-impact repairs.
- Protect secrets, audit logs, and sensitive data.
- Provide dry-run mode previewing planned changes.
- Log `jobId`, actor, timestamp, scope, evidence, and outcome.
- Govern retention of findings and backups per regulations.

An unguarded repair script running across the wrong tenant can do worse damage than drift. Enforce kill switches, batch caps, canaries, and rollbacks.

## 36. Recovery After Events Are Lost to Retention or DLQ

### 36.1. Events Still in the Broker

If logs remain intact and projector logic is fixed, spin up a replay consumer group from a safe offset or reset offsets under controlled procedures. Avoid:
- Re-dispatching commands triggering external side effects.
- Double-incrementing counters.
- Applying older events over newer projections.
- Ignoring schema evolution.
- Committing offsets out of sync with projection transactions.

### 36.2. Events No Longer Present

When retention purged required replay events:
- Identify what current state / historical facts remain at the authoritative source.
- Backfill from snapshots/historical databases/object archives.
- Catch up live changes via CDC/watermarks.
- If necessary history cannot be reconstructed, report **recovery limits** clearly and escalate to business owners—never fabricate numbers from current state.

### 36.3. Events in the DLQ

DLQs store broken records without healing projections automatically. Classify schema errors, transient failures, permission errors, and poison messages. Once root cause is fixed, replay under controls; verify inboxes/versions/offsets and re-validate the projection.

### 36.4. After Disaster Recovery

If restoring a projection from an old backup, replay post-snapshot changes or rebuild from source. If restoring source to an earlier point while projections hold newer updates, never simply resume the live projector without assessing consistency and already-executed external side effects. Maintain cross-store DR runbooks.

## 37. Data Divergence Incident Runbook

**Step 1 — Detect.** Drift alert, version gap, DLQ growth, or user-reported wrong record.

**Step 2 — Protect the Business.** If corrupted data drives risky decisions (checkout pricing, stock, tenant data), consider falling back to direct source reads or disabling the broken read path per plan.

**Step 3 — Identify Authoritative Source.** Order DB, event store, or provider? Verify authority before modifying anything.

**Step 4 — Classify.** Lag within SLO, missing, duplicate, out-of-order, content mismatch, or tombstone?

**Step 5 — Stop Ongoing Divergence.** Pause buggy projectors, fix consumer ACK ordering, restore outbox publishers, or fix schema decoders.

**Step 6 — Choose Watermark/Snapshot.** Establish clear boundaries for fair comparison.

**Step 7 — Estimate Scope.** By tenant, partition, time range, aggregate type, and projection generation.

**Step 8 — Dry Run.** Summarize expected mutations, cost, and risk; seek approval if needed.

**Step 9 — Repair or Rebuild.** Use stable job IDs, batches, version guards, and load throttling.

**Step 10 — Catch Up Live.** Ensure new events arriving during repair are neither dropped nor overwritten.

**Step 11 — Verify.** Compare counts/hashes/versions/business invariants at aligned watermarks; test sample APIs and authorization.

**Step 12 — Resume and Monitor.** Watch lag, mismatch recurrence, DLQs, read errors, and performance.

**Step 13 — Postmortem.** Record root cause, affected records, divergence duration, impact, and preventive tests/alerts.

A script exiting cleanly without post-repair verification **does not** close an incident.

## 38. Anti-Patterns to Avoid

**1. Treating broker ACK as proof projections are right.**  
ACK is only a transport protocol step, proving neither transformation nor DB commit correctness.

**2. Comparing live source against projection at mismatched timestamps.**  
Creates false positives and overwrites newer updates.

**3. Resetting offsets and replaying everything directly in production.**  
Can duplicate side effects, overload systems, and scramble ordering.

**4. Blindly adding difference deltas to counters.**  
Doubles on job retries or hides faulty aggregation logic.

**5. Checking only record counts.**  
Equal counts do not guarantee equal contents.

**6. Hashing raw JSON without canonicalization.**  
Field ordering and timestamp formatting cause false mismatches.

**7. Using timestamps as the sole ordering mechanism.**  
Clock skew and event delays cause stale overwrites.

**8. Patching projections with older event versions unguarded.**  
Reconciliation can regress read models.

**9. Updating source from projection because the projection "looks newer."**  
Violates ownership and can overwrite authoritative truth.

**10. Rebuilding while dropping events arriving during backfill.**  
New projections miss an active change window.

**11. Rebuilding from current state when history is needed.**  
Fails to reconstruct past payment/refund facts.

**12. Ignoring deletes/tombstones.**  
Deleted records reappear, violating privacy and correctness.

**13. Neglecting schema/projection definition versions.**  
Replaying through new code changes results silently.

**14. Running non-idempotent repair scripts.**  
Crashes/retries multiply effects or corrupt records.

**15. Leaving DLQs and open findings ownerless.**  
Workflows stay broken forever once alerts quiet down.

**16. Scanning sources aggressively at peak traffic.**  
Reconciliation causes its own outage.

**17. Using shared admin credentials across all DBs.**  
Violates least privilege and expands blast radius.

**18. Confusing lag with drift.**  
Repairs data still legitimately in flight within consistency windows.

**19. Rebuilding without cutover/rollback plans.**  
New search index is broken, yet the old index was already deleted.

**20. Assuming "exactly once" removes the need for reconciliation.**  
Broker guarantees have limited scope; business projections and external effects still require verification.

## 39. Failure-Injection Test Matrix

| Scenario | Outcome to verify |
| --- | --- |
| Source DB commits, publisher crashes before publish | Outbox/CDC emits after restart |
| Publisher publishes yet loses ACK | Redelivery does not multiply projection effects |
| Consumer crashes before projection DB commit | Transaction rolls back, event retries |
| Consumer crashes after DB commit before broker ACK | Inbox deduplicates, no double counting |
| Event version 9 arrives after version 10 | Version guard blocks regression |
| Consumer sees version gap 8 -> 10 | Routed to replay/reconciliation, no faulty delta applied |
| Schema v1 event replayed with v3 code | Upcaster/compatibility works, zero lost fields |
| Source mutates during repair scan | Snapshot/version guard prevents false repairs |
| Repair worker crashes after one batch | Resumes from durable cursor without skipping |
| Repair and live projector update same key | Newer version is never overwritten |
| Index rebuild while live events arrive | Catch-up has no gaps or duplicate effects |
| Delete event arrives late | Tombstone/version policy does not delete newer record |
| Consumer DLQs permanent failure | Finding has an owner; replays cleanly after fix |
| Broker retention drops events | Backfill runs or historical gap surfaced transparently |
| Projection restored from old backup | Replays/catches up to source watermark |
| Reconciliation runs under load | Batch throttling keeps source p99 within bounds |
| Tenants A and B share `orderId` | No cross-tenant comparisons or repairs |
| Duplicate payment/refund facts | Revenue aggregates never double-count |

Test against real databases and brokers near production semantics for commit boundaries, `UNIQUE` constraints, and ordering. Unit mocks easily miss races and transaction nuances.

## 40. Architecture Decision Record Template

~~~markdown
# ADR: Reconciling the OrderByCustomer Projection

Status: Accepted (example)
Owner: Order Read Model Team

## Context
- Order DB is the authoritative source.
- Order Service publishes changes via transactional outbox.
- Kafka may redeliver and events can arrive late.
- Read model serves GET orders by customer.
- Prolonged divergence degrades user-facing accuracy.

## Decision
- Events carry eventId, aggregateId, aggregateVersion, schemaVersion.
- Consumers persist inbox marker and read model in one local transaction.
- Each record stores lastSourceVersion and projectionDefinitionVersion.
- Real-time lag monitoring, version gap alerts, and periodic reconciliation run.
- Reconciliation uses source snapshots/watermarks, key-level diffs, and guarded repairs.
- On large drift, build a new projection generation and catch up CDC before cutover.
- Every repair job has an owner, audit trail, retry budget, and rate limit.

## Limitations
- Read model is eventually consistent within the freshness SLO.
- Kafka offsets do not prove business data correctness.
- Current Order state cannot automatically reconstruct all historical metrics.
- External payment outcomes require verification at Payment owner/provider.
- Rebuilds take time and consume extra storage/compute.

## Validation
- Crash before/after projection DB commit.
- Duplicate/out-of-order events.
- Snapshot/backfill + live catch-up.
- Repair concurrency against live updates.
- Tenant isolation and delete tombstones.
- Restore drills and drift SLOs.

## Review Triggers
- Drift rate or age exceeds thresholds.
- Rebuilds take too long.
- Scanning costs exceed budget.
- Source/broker retention proves insufficient.
~~~

ADRs must state **authoritative sources, correctness scope, acceptable lag, and repair limitations**.

## 41. Reliable Reconciliation Implementation Checklist

- [ ] Defined the authoritative source per aggregate/fact.
- [ ] Distinguished event-sourced vs. DB + outbox/CDC architectures.
- [ ] Projections have owners, source mappings, and definition versions.
- [ ] Events carry stable IDs, aggregate IDs, versions, and schema versions.
- [ ] Source commits and emissions have reliable delivery or recovery.
- [ ] Consumers process idempotently and ACK after durable effects.
- [ ] Per-aggregate gap/out-of-order detection exists.
- [ ] Business invariants define when a projection is valid.
- [ ] Freshness SLOs and grace periods precede declaring drift.
- [ ] Watermark/snapshot strategies support consistent comparisons.
- [ ] Explicit canonicalization governs comparisons/hashing.
- [ ] Incremental scans or partition-level reconciliation fit scale.
- [ ] Repairs use stable job IDs and version/generation guards.
- [ ] Live projectors and repairs obey matching concurrency rules.
- [ ] Replay/backfill plans exist when event logs expire.
- [ ] Rebuild generations, CDC catch-up, cutover, and rollback plans exist.
- [ ] Deletes/tombstones/retention and sensitive data are handled.
- [ ] DR restore tests and recovery runbooks exist.
- [ ] Metrics track lag, drift, repair age, DLQs, outbox backlog, and SLOs.
- [ ] Owners/escalation/manual review exist for unverifiable cases.
- [ ] Rate limits and stop switches prevent reconciliation outages.
- [ ] Fault-tested crashes, duplicates, late events, live-repair races, and tenant boundaries.

## 42. Applied Exercises

### Exercise A — `OrderProjection` Lagging or Wrong?

Order DB has 10,000 orders updated over an hour. Search/read model shows 9,980 records, consumer lag is 4 minutes, and freshness SLO is 10 minutes.

Determine:
1. Why you cannot yet conclude 20 records are permanently lost.
2. Which metrics to check across outbox, broker, DLQ, and projector.
3. When a mismatch becomes drift needing repair.
4. How to pick a comparison watermark.
5. How to verify once the consumer catches up.

### Exercise B — Duplicate Revenue

A consumer receives `PaymentCaptured` twice due to crashing after commit before ACK. The projection kept a single counter and double-counted. Design inbox/business-key uniqueness, authoritative facts, partition recomputation, and post-repair verification.

### Exercise C — Zero-Downtime Search Index Rebuild

Catalog holds one million products; index v1 uses an old analyzer. You must build v2 while products continue updating. Describe snapshot barriers, backfills, live catch-up, version/hash validation, alias swapping, and rollback.

### Exercise D — Out-of-Order + Delete

Product `P100` receives `ProductDeleted(version=12)` followed by `ProductUpdated(version=11)`. How do you ensure the product does not "resurrect"? If a valid `ProductRecreated(version=13)` arrives later, how do you permit the new state?

### Exercise E — Event Log Lacks Retention

A consumer stopped for 20 days, the broker retains 7 days, and the projection needs 12 months of history. Identify what can recover from the current DB, what needs event archives/ledgers, and how to report limitations if history is missing.

### Exercise F — Multi-Tenant Repair

Two tenants both have `orderId O-100`. A job scans globally and upserts by `orderId` omitting `tenantId`. Identify the flaw and design composite keys, access controls, and audits to prevent data leaks.

### Exercise G — Repair Race

Repair reads source `version=12`, live consumer writes `version=13`, and repair subsequently writes status for `version=12`. Design optimistic/CAS guards, same-version hash mismatch handling, and retry policies.

## 43. Self-Check Questions

1. How do source event, event log, source of truth, and projection differ?
2. Why does a committed Kafka offset not prove a projection is right?
3. When is lag valid, and when is it drift?
4. What kinds of mismatches exist besides missing records?
5. Why are duplicate events more dangerous for counter additions?
6. Why are both `eventId` and `aggregateVersion` needed together?
7. When can event version 10 apply without version 9?
8. What failure between DB and broker do CDC/outbox avoid?
9. Why do publishers/consumers still require idempotency?
10. Which false positives do watermarks and snapshots prevent?
11. Why can raw JSON hashes report false mismatches?
12. Do equal record counts suffice to prove two projections match?
13. Which version guard should key-level repairs use?
14. Why must rebuilds catch up live changes?
15. How do projection generations and alias swaps reduce downtime?
16. When are event logs insufficient to reconstruct historical reports?
17. Why do delete tombstones need versions?
18. How does projection definition version differ from event schema version?
19. From where does authority come when reconciling payment facts?
20. When is manual review required instead of auto-repair?
21. Which metrics distinguish publisher, broker, and projector errors?
22. How do you prevent reconciliation scans from overloading the source?
23. How should a job resume after crashing mid-batch?
24. Why not use `traceId` as a business deduplication key?
25. How do you verify repair outcomes instead of trusting a script exited cleanly?

## 44. Conclusion

**Reliable event delivery does not end when a message is sent and ACKed.** An event pipeline's value lies in keeping read data explainable, verifiable, and recoverable against authoritative sources of truth.

To reconcile diverging event sources and projections, establish **authority**, **consistency windows**, **event identities/versions**, **checkpoints/watermarks**, **invariants**, and **rebuild capability**. Outbox/CDC keep committed changes from being dropped; inbox/idempotency keep redeliveries from doubling effects; version guards and snapshot-consistent diffs ensure repairs never regress data while live events flow.

Effective reconciliation does more than find mismatches and overwrite them. It distinguishes lag from true drift, picks suitable replay/repair/rebuild paths, protects access controls and business invariants, accounts for operational costs, and provides audits, owners, and post-repair verification. Designed upfront, projections can tolerate temporary interruptions while keeping **clear, safe, verifiable recovery paths**.

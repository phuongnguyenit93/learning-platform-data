# Recovering Cross-Source Consistency in Microservices

## 1. The Problem: Services Restarting Does Not Mean Data Is Right

In a microservices system, data for a single business workflow often lives in many places: PostgreSQL stores order transactions, Kafka holds events, Elasticsearch powers search, Redis holds caches, object storage holds invoices, an external payment service holds transaction status, and an analytics warehouse receives data via CDC or ETL. Each store has different backup, replication, retention, and recovery points.

After a regional infrastructure outage, accidental table drop, cluster failure, or bad migration deployment, operations may restore each component successfully while the business remains broken:

- The Orders database rolls back to 10:00 while Kafka still holds events through 10:12.
- Consumer offsets are restored at 10:12 while the projection database only holds data up to 10:00: 12 minutes of events may be skipped.
- Kafka emitted `OrderPaid`, yet the Orders DB was restored prior to recording the payment.
- Elasticsearch still holds documents for orders rolled back from the database.
- Caches hold stale prices and permissions contradicting the restored database state.
- The payment provider actually captured funds while the internal ledger lacks the matching record.
- Object storage retains invoice files while metadata points to deleted or altered versions.

**Successful disaster recovery (DR) is not merely getting processes into Running state.** The outcome must be an explainable state where **business invariants** hold or are restored under control, data loss stays within limits, and side effects are not duplicated during replay.

This lesson focuses on **cross-source consistency recovery**: choosing authoritative data sources, determining recovery cuts, coordinating restores, replaying, rebuilding projections, reconciling, and safely reopening traffic.

### Learning Objectives

After this lesson, you can:
1. Distinguish restore availability from restore consistency, RPO from RTO, and physical from logical consistency.
2. Build a dependency map across databases, brokers, caches, search, object storage, and external systems.
3. Identify sources of truth by business fact rather than assuming one universal source across the system.
4. Select recovery points/cuts based on timelines, log positions, and confirmed states.
5. Understand why DB transactions, CDC logs, and Kafka offsets do not automatically form a global transaction.
6. Design outbox/inbox, idempotency, versioning, and safe replay mechanisms.
7. Author runbooks for write isolation, ordered restoration, reconciliation, and reopening services.
8. Verify invariants such as zero duplicate payments, non-negative inventory, and valid state transitions.
9. Build periodic DR tests proving both serving availability and data correctness.

## 2. Diagram of Multiple Data Sources in One Business Workflow

Consider an ordering flow:

```text
                Client / Gateway
                       |
                       v
                   Order Service
                       |
             +---------+---------+
             |                   |
             v                   v
       Orders PostgreSQL      Transactional Outbox
             |                   |
             |                   v
             |             CDC / Relay
             |                   |
             |                   v
             |                Kafka
             |              /    |    \
             v             v     v     v
      Order Query API   Search  Stock  Analytics
                         |       |
                         v       v
                    OpenSearch  Inventory DB

             Payment Service ----> Payment Provider
                   |
                   v
              Payments DB
                   |
                   v
             Object Storage
             (receipts/files)

       Redis caches, IAM, DNS, secrets and backups
       sit around this flow.
```

In this example, a single checkout can leave behind:
- **Order record** in Orders DB.
- **Outbox event** in the same transaction as the order.
- **Kafka record** emitted by the relay.
- **Search document** or read projection from a consumer.
- **Inventory reservation** in Inventory DB.
- **Payment authorization/capture** at the external provider.
- **Payment ledger** in Payments DB.
- **Receipt object** in object storage and reference metadata.
- **Cache entry** in Redis.

During recovery, copies may sit at different timestamps. Trying solely to align every system to one clock timestamp such as "10:05:00" can still fail due to network delays, differing commit times, slow event producers, and replication lag.

Therefore, trace **causal relationships and transaction provenance**, not just timestamps.

## 3. Three Consistency Layers to Distinguish

### 3.1 Physical Consistency

On-disk data has valid internal structures readable by the database or broker. PostgreSQL recovery can use WAL to bring an instance to a transactionally consistent state per its engine mechanics. An improperly taken block storage snapshot may not automatically guarantee application consistency unless coordinated with the database.

**Per-system physical recovery** is necessary, yet insufficient to guarantee cross-system business relationships.

### 3.2 Logical/Data Consistency

Related data items do not contradict one another under contracts:
- Payment ledger for a confirmed order has a matching transaction.
- Inventory does not simultaneously show stock deducted for sale while keeping the reservation active improperly.
- An event is applied by a consumer the right number of times with respect to side effects.
- Search projection reflects the source data version or lags within allowed bounds.

Logical consistency may require **reconciliation and correction**, not just backup restores.

### 3.3 Business Consistency

Business invariants hold:
- Never charge twice for one operation.
- Never finalize an order if payment was not confirmed per workflow rules.
- Ledger debits/credits balance within transactions requiring balance.
- Never issue two official invoices for the same event unless business rules allow.
- Workflow states follow valid state machines and compensations.

A system can be **physically consistent, logically inconsistent, and business-invalid** simultaneously: every DB boots cleanly while two systems disagree on a monetary amount.

### 3.4 Strong, Eventual, and Bounded Consistency

- **Strong consistency** supported within a single DB/transaction does not automatically extend across other services.
- **Eventual consistency** allows replicas/projections to lag temporarily, provided they eventually converge once writes stop and delivery works properly.
- **Bounded staleness** specifies acceptable lag, e.g., search indexes must catch up to sources within 60 seconds per SLO.
- **Causal/order constraints** mandate effect A precedes B, e.g., `OrderCreated` before `OrderPaid` in the state machine.

During DR, explicitly state **consistency goals per step**. Do not block all functionality waiting for caches and search indexes to match the DB if caches can be purged and search rebuilt asynchronously; yet never open payment collection while ledger/idempotency remain inconsistent.

## 4. RPO, RTO, and Recovery Points: Distinct Targets

| Term | Question | Example |
| --- | --- | --- |
| **RPO – Recovery Point Objective** | Maximum acceptable data loss measured back from the incident timestamp? | At most 5 minutes of acknowledged commits lost |
| **RTO – Recovery Time Objective** | How quickly must the function recover? | Checkout returns to accepting transactions within 30 minutes |
| **Recovery point** | Which dataset/log point was actually restored to? | Orders WAL up to a specific LSN |
| **Consistency cut** | Which state boundary is deemed consistent across sources? | All business items up to watermark W with sufficient evidence |
| **Reconciliation window** | What time interval needs reconciliation after sources diverged? | 10:00–10:15 |
| **Catch-up time** | Duration to replay/rebuild projections post-restore | 25 minutes processing backlog |

RTO must count **returning the service to an authorized business state**, not merely "pods running" or "database accepting connections". If DB restore takes 10 minutes but reconciling payments before opening checkout takes 3 hours, real checkout RTO approaches 3 hours.

RPO must consider data **acknowledged/committed** to users. Hourly backups cannot promise a 5-minute RPO without WAL/replication or additional durability. Services can have different RPOs by criticality, yet verify cross-service RPOs are compatible.

Example:
- Orders DB: 5-minute RPO.
- Kafka: retains at least 24 hours of logs and replicates as designed.
- Elasticsearch: rebuildable from source; logical RPO near 0 if sources and logs remain intact.
- Redis cache: purgeable and rewarmable.
- Payment provider: cannot be rolled back with your organization; requires querying actual status.

These models must be validated through backup restore drills, real retention checks, and provider contracts.

## 5. A Single "Source of Truth" for Everything Rarely Exists

In distributed systems, authority over truth is usually **scoped by domain and data type**:

| Fact | Potential authoritative source | Replicas/derived data |
| --- | --- | --- |
| Order workflow state | Orders DB/event log with clear ownership rules | Search, cache, analytics |
| Inventory availability | Inventory DB and reservation ledger | Stock cache, catalog |
| Actual settlement | Payment provider/bank ledger and reconciled internal payment ledger | Order status, dashboards |
| User identity/roles | Identity service per policy | JWT claims/cached permissions within TTL |
| Object contents | Versioned object storage and checksums | Search metadata, CDN cache |
| Audit transactions | Durable append-only audit log per policy | Operational dashboards |
| Customer preferences | Service owning user data | Recommendation profile projections |

You cannot declare "Kafka is always truth" or "PostgreSQL is always truth". Kafka may keep events under short retention; the DB may hold newer aggregate state than the log if a relay has not published yet; an external party like the Payment provider may have completed a transaction not yet recorded internally.

A recovery plan must answer:
1. Who holds final authority for each business fact?
2. Which facts are immutable and externally reconcilable?
3. Which facts are rebuildable projections?
4. Which facts are transient caches safe to discard?
5. Do retention/legal holds forbid deleting or altering data?
6. When two sources conflict, which rule and owner resolve it?

**Never pick whichever source has the newest timestamp as truth by default.** Timestamps can mislead due to clock skew, replication lag, replays, and out-of-order events.

## 6. Recovery Consistency Graph: Mapping Real Relationships

Draw a dependency graph of **data stores and replication flows**, not just HTTP service calls.

```text
Orders DB ──Outbox──> Kafka orders.events
  |                         |
  |                         +──> Search Projection
  |                         +──> Analytics
  |                         +──> Notification
  |
  +──> Query API / cache

Payments DB ──Outbox──> Kafka payments.events
  |                         |
  +──> Provider API          +──> Orders payment state

Inventory DB ──Outbox──> Kafka stock.events
  |
  +──> Reservations

Object Storage ←── Receipt writer / metadata DB
```

For each edge, record:
- Direction: source → sink.
- Type: transaction, CDC, outbox relay, API, event, batch import.
- Identity: event ID, operation ID, aggregate ID, tenant, trace ID.
- Ordering key and version/sequence.
- Offset/watermark/log position if applicable.
- Durability, retention, checkpoints, and replay mechanism.
- At-least-once/at-most-once semantics, deduplication.
- External transactions that cannot be rolled back.
- Owner, runbook, reconciliation queries, and catch-up SLO.

The graph answers "restore X before Y, or Y before X?" and "which source rebuilds what?" instead of restoring every component independently and discovering contradictions afterward.

## 7. What Is a Consistency Cut?

In a single database, you can pick one log recovery point. Across multiple sources lacking a global transaction, **no single wall-clock timestamp automatically corresponds to a consistent state**.

A consistency cut is a set of points/conditions enabling reconstruction of a state that violates no defined causal or business constraints.

Example:

```text
Order DB WAL:        ... LSN A ---- LSN B ---- LSN C
Outbox table:        ... O100 ---- O101 ----- O102
Kafka orders topic:  ... K520 ---- K521 ----- K522
Search consumer:     ... C517 ---- C518 ----- C519

Business transaction Tx42:
  - Order row committed at LSN B
  - Outbox O101 committed in same DB transaction
  - Kafka K521 published later
  - Search projection updated later at C519
```

If Orders DB restores before LSN B while Kafka keeps K521, the event describes an order absent from the restored source database. If Orders DB restores to LSN B while search only reached C517, search lag can be resolved via rebuild/replay.

To select a cut:
1. Identify **committed business facts** that must be preserved or reconciled.
2. Map facts to transaction IDs/log positions/outbox event IDs.
3. Determine downstream watermarks genuinely persisted, not merely fetched.
4. Choose recovery points preserving causal dependencies, or explicitly document the window requiring reconciliation.
5. Never treat Kafka offsets and database LSNs as lying on the same number line.
6. When no cross-source consistent snapshot exists, combine **restore + deterministic replay + reconciliation**.

Consistency cuts are typically **logical**, captured in manifests and evidence rather than an infrastructure flag.

## 8. Coordinated Backups and Restore Manifests

When planning DR, record metadata for backups:

```yaml
recovery_manifest:
  incident_id: "dr-2026-11-12-example"
  recovery_target: "pre-corruption boundary"
  orders:
    backup_id: "orders-base-20261112-0800"
    wal_replay_target: "recorded-LSN-or-timestamp"
    schema_version: "orders-schema-37"
  payments:
    backup_id: "payments-base-20261112-0800"
    wal_replay_target: "recorded-LSN-or-timestamp"
    schema_version: "payments-schema-22"
  kafka:
    cluster_snapshot_ref: "kafka-snapshot-ref"
    topics:
      - "orders.events"
      - "payments.events"
    partition_offsets:
      note: "capture per topic/partition with provenance"
  object_storage:
    inventory_ref: "versioned-object-manifest"
    checksum_catalog: "sha256-manifest"
  projections:
    search:
      strategy: "rebuild-from-orders-source"
  validation:
    expected_invariants:
      - "no-double-capture"
      - "orders-reference-valid-payments"
      - "inventory-reservations-reconciled"
```

This is an **illustrative schema** for decision records, not a config file parsed directly by PostgreSQL/Kafka. A real manifest must hold immutable references and proper access controls, without credentials.

Useful fields:
- Backup start/end timestamps and concurrent write activity.
- LSN/GTID/SCN/log positions, transaction IDs, or DBMS watermarks.
- Snapshot type: application-consistent, crash-consistent, or logical dump.
- Broker offsets/partitions and metadata versions if applicable.
- Schema versions, migration revisions, producer/consumer code versions.
- Object IDs, versions, ETags/checksums, and retention rules.
- Key/certificate requirements to decrypt data.
- Checksums and evidence of the most recent restore test.
- Expected RPO/RTO and actual post-DR results.

**An existing backup does not prove restore succeeds.** Verify integrity, decryption rights, compatibility, and replayability under the target application version.

## 9. Quantifying the Loss and Divergence Window

An incident at 10:15 leaves sources at these recovery points:

| Component | Recovery point | Initial implication |
| --- | --- | --- |
| Orders DB | 10:05 | Up to 10 minutes of acknowledged commits may be lost |
| Payments DB | 10:07 | May diverge from Orders by 2 minutes |
| Kafka `orders.events` | 10:14 | May hold events newer than Orders DB |
| Kafka `payments.events` | 10:12 | Holds events prior to incident timestamp |
| Search index | 10:11 | Derived data may contain orders absent from restored DB |
| Object storage | Versioned through 10:15 | Files exist while metadata may be lost |
| Payment provider | live state | Does not follow internal rollbacks |

You cannot simply compare timestamps and infer order. Build a **reconciliation window** from real events and confirmed checkpoints.

Example investigation framework:
1. Identify operation IDs acknowledged successful to clients from 10:05–10:15.
2. Inspect outbox/event logs to locate events for those operations.
3. Reconcile order/payment/inventory states at authoritative sources.
4. Distinguish "committed", "sent but unacknowledged", and "externally processed but unsaved internally".
5. Pick per-case recovery actions: replay, reconstruct, compensate, refund, or manual review.
6. List facts lacking sufficient evidence; never guess failed vs. succeeded.

Financial transaction systems require offsetting ledgers and reconciliation records per business/regulatory mandates; never overwrite payment state solely from internal DB restores.

## 10. Recovery Sequence: Authoritative Sources First, Then Derived Data

A common sequence, adjusted to your dependency graph:

```text
Declare incident / preserve evidence
             |
             v
Fence writes and prevent duplicate leaders
             |
             v
Recover identity, network, secrets, storage basics
             |
             v
Restore source-of-truth databases + audit/event logs
             |
             v
Reconcile durable business facts / external side effects
             |
             v
Restore or rebuild outbox/inbox/CDC/consumers
             |
             v
Rebuild search/materialized views, clear stale caches
             |
             v
Verify invariants and end-to-end flows
             |
             v
Open read-only traffic -> limited write -> full traffic
             |
             v
Monitor lag, reconciliation, anomalies and close incident
```

In practice, some systems must recover Kafka before DBs to access replay data, some need identity infrastructure first to access backups, and some need DB schemas restored before running CDC. This sequence is a **logical dependency pattern**, not a rigid tool ordering.

Most importantly: **never permit uncontrolled writers/consumers to keep producing side effects while state is being reconstructed**.

## 11. Fencing and Write Isolation Before Restore

A severe DR risk is **split-brain**: the old primary region has not truly stopped while the new secondary accepts writes, or an old consumer keeps running against pre-restore data. Both sides can emit events and issue competing payment requests.

Measures:
- Designate an incident commander and a single owner responsible for write-enabled state.
- Stop/isolate necessary writers; restrict API mutations while optionally keeping read-only up.
- Fence the old primary using verified infrastructure controls; a DNS change alone may not stop old workers.
- Pause outbox relays/CDC connectors and side-effect-producing consumers, or put them in controlled mode.
- Lock or throttle scheduled jobs capable of triggering payments, shipments, or emails.
- Pin routing, epoch/generation tokens, or leader leases if supported.
- Log the exact handoff timestamp and list of still-active instances.

**Never reopen write traffic merely because the secondary is Ready.** First verify the old primary cannot keep issuing competing commits, or reconciliation may never converge.

For multi-region active-active, logic is harder: conflict resolution must be pre-designed by data type, causal metadata, and domain. No restore trick makes arbitrary active-active conflicts valid.

## 12. PostgreSQL PITR and Transaction Boundaries

PostgreSQL supports backups and Point-In-Time Recovery (PITR) using base backups and WAL. Properly configured, WAL replays to a target. Target selection via timestamp, transaction ID, LSN, or named restore point must be verified against your PostgreSQL version/features.

Key points:
- WAL guarantees transactional integrity **within a PostgreSQL instance/cluster per PostgreSQL mechanics**; it does not span Kafka or provider APIs.
- Base backups and WAL archives must be complete, gap-free, and decryptable.
- Choosing a restore target does not undo external side effects outside the database.
- Schema at the recovery point may differ from the deployed app version.
- Logical dumps do not share identical semantics with physical backups/WAL.
- Restoring into an isolated environment before replacing production preserves evidence and reduces errors.

Conceptual example:

```text
Base backup 08:00
  + WAL 08:00 ... 10:05
  → restore Orders DB to agreed target

Then:
  verify schema version
  verify committed order facts
  inspect outbox rows and replay boundary
  reconcile external operations after target
```

**Never assume identical timestamps on two separate PostgreSQL databases yield an atomic cross-database snapshot.** Separate Orders and Payments clusters each have independent WAL and transaction timelines.

### What Does Transactional Outbox Solve?

If Orders writes:
1. Order state.
2. Outbox event describing the state change.

...in the **same DB transaction**, post-restore you should never encounter "Order committed in DB while its outbox row in that same transaction did not commit", provided transaction recovery works and the code actually shared one transaction.

Outbox **does not prove an event was relayed exactly once**. A relay can publish and crash before marking processed; upon recovery it publishes again. Consumers must deduplicate.

## 13. Kafka Logs and Offsets: Immutability Caveats

Kafka stores records by topic/partition and offset. In a consumer group, a committed offset indicates the **expected next read position**, not that all business side effects are durably confirmed in every sink.

Post-DR:
- Kafka logs may hold records published after the DB's recovery point.
- Consumer group offsets may sit ahead of restored data in the sink.
- Producers may retry/re-publish outbox entries, creating duplicate records.
- Retention may have purged records needed for replay.
- Partition counts, key routing, and schema evolution may have changed.
- Newer consumers with altered code/schemas may fail decoding older records.

Rules:
1. Record topics, partitions, offsets, and consumer groups before adjusting anything.
2. Never equate an offset with a transaction ID or WAL LSN.
3. Determine the **checkpoint committed at the sink**, not merely the broker's seen offset.
4. Replay from a boundary early enough to avoid missing events.
5. Guarantee idempotency when replay traverses already-applied events.
6. Never blindly rewind entire production groups when side effects could multiply.
7. Consider spinning up a **recovery consumer group** or isolated replay job to rebuild projections before shifting traffic.

Strong checkpoints include:
- Per partition, "next offset to read" stored in the **same transaction** as projection state (where storage supports it).
- Per-aggregate sequence/version applied at the sink.
- Event IDs stored in an inbox/dedup table alongside business updates.
- CDC watermarks with deterministic provenance and logic.

Without such evidence, recovery may require replaying from an earlier boundary and tolerating **safe** duplicate processing rather than risking a late cutoff.

## 14. Dangerous Case: Consumer Offsets Newer Than the Sink Database

Suppose a consumer processes Orders events to build a PostgreSQL read model:

```text
10:00  Projection DB backup, applied up to Kafka offset 500
10:05  Consumer applied records 501..550
10:06  Consumer committed group offset 551
10:10  Projection DB lost
10:12  Restore projection DB from 10:00 (applied to 500)
10:13  Kafka group still says offset 551
```

Starting the consumer with committed offset 551 skips records 501–550. The projection can show stale state **permanently** for aggregates receiving no newer events.

Resolution:
1. Block live consumers from writing into the restoring projection.
2. Verify which per-partition offset the restored projection backup durably applied.
3. Replay from `501` in this example (or an earlier safe point).
4. Make handlers idempotent/monotonic so replay does not overwrite newer state or duplicate updates.
5. Track catch-up watermarks, backlog age, and reconciled counts.
6. Resume normal consumer operation only once checkpoints and readiness are valid.

**Never blindly reset group offsets to earliest** if events trigger external side effects or retention is very long; a pure projection can rebuild from scratch, whereas billing/payment/email consumers must never be treated like search indexes.

## 15. Reverse Case: Source Database Restored Older Than Kafka

Suppose Orders DB restores to 10:00 while Kafka retains `OrderCreated` and `OrderPaid` through 10:10. Querying Orders DB may show no order while Payments already processed it.

Three possibilities to distinguish:

**A. The event describes a genuine committed transaction lost due to an older DB restore.** If logs/outbox/audits are trustworthy and complete, partial state can be reconstructed by replaying under domain rules, then reconciling downstream effects. Never assume an ID-only event suffices to rebuild full records.

**B. The event resulted from a publish not atomically tied to a DB commit.** It may be a ghost event from a flawed dual write. Verify provenance before treating it as truth.

**C. The event is valid, and an external provider executed a side effect unknown to the DB.** Query/reconcile with the provider rather than merely replaying the event.

Operations:
- Confirm event provenance, event ID, aggregate ID, transaction correlation, and sequence.
- Distinguish durably published events from events already executed by external providers.
- Determine the next valid business state, potentially `PENDING_RECONCILIATION` instead of `CONFIRMED`.
- Use authorized reconciliation APIs/records rather than directly running `UPDATE status = 'CONFIRMED'` from unverified logs.
- Record every correction with an audit trail; never silently alter data while hiding history.

Publishing a log after DB commit does not mean that log can completely replace the DB across all designs.

## 16. Outbox, Inbox, and CDC: Building a "Recovery Path" by Design

### Transactional Outbox

The producer writes business rows and outbox rows in one transaction:

```sql
BEGIN;

INSERT INTO orders (order_id, status, version)
VALUES ('ord-42', 'CREATED', 1);

INSERT INTO outbox_events
  (event_id, aggregate_id, aggregate_version, event_type, payload)
VALUES
  ('evt-42-v1', 'ord-42', 1, 'OrderCreated',
   '{"orderId":"ord-42","status":"CREATED","version":1}');

COMMIT;
```

This SQL is illustrative; real schemas require constraints, tenant columns, transaction isolation, and ID generation. Atomicity applies only when both tables live in the same real DB transaction.

Outbox relay/CDC:
- Reads committed outbox rows.
- Publishes to the broker per contract.
- Persists publish progress recoverably.
- Tolerates republishing after crashes.
- Relies on consumer idempotency/dedup.

**Outbox lowers the risk of "DB committed yet event lost from dual write".** It does not eliminate requirements for replay, schema versioning, and consumer idempotency.

### Inbox/Dedup Consumer

Consumers record event IDs alongside business updates in one DB transaction:

```sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(120) NOT NULL,
    event_id VARCHAR(160) NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
```

Pseudo workflow:

```text
BEGIN DB TRANSACTION
  INSERT processed_events(consumer, event_id)
  IF unique conflict:
      already processed -> no duplicate side effect
  ELSE:
      apply business change
COMMIT
then commit broker offset
```

If DB commits and Kafka offset commit fails, the record replays; inbox recognizes it was already processed. If the sink DB restores from an older backup, inbox also rolls back prior to that event, and replay reapplies the business update. This holds **when business writes and inbox state recover within the same transaction boundary**, while external side effects outside the DB still require separate care.

### CDC Checkpoints

For Debezium or another CDC pipeline, track:
- Source log position/LSN/GTID with provenance.
- Schema history and snapshot mode.
- Connector state, offsets, and sink checkpoints.
- Resume rules after the source undergoes PITR or fails over to another timeline.
- Potential duplicate/snapshot events upon restart.

Never copy old checkpoints across different database incarnations without understanding connector semantics. A PITR-restored source on a new timeline can invalidate old positions.

## 17. Event Versioning and Ordering During Replay

A projection can rebuild accurately only if consumers understand necessary historical events.

Consider a schema like:

```json
{
  "eventId": "evt-42-v3",
  "eventType": "OrderStatusChanged",
  "schemaVersion": 2,
  "aggregateId": "ord-42",
  "aggregateVersion": 3,
  "occurredAt": "2026-11-12T10:05:00Z",
  "data": {
    "status": "PAID"
  }
}
```

Field roles:
- `eventId`: dedup and audit.
- `aggregateId`: identifies target state to update.
- `aggregateVersion` or sequence: detects stale/out-of-order events.
- `schemaVersion`: transforms payloads across consumer versions.
- `occurredAt`: business/observational timestamp; **does not replace** sequence or commit order.
- Correlation/causation IDs: trace causal chains across services.

A projection using optimistic versioning can:
- Accept events matching the exact next sequence.
- Ignore already-applied events.
- Buffer or flag gaps for ahead-of-sequence events.
- Require snapshots/reconciliation when mandatory events are missing.
- Avoid naive `max(timestamp)` because producer clocks drift.

If consumer v3 dropped support for schema v1 while backups and Kafka retention still contain v1, DR replay fails. **Historical data version compatibility is a DR requirement**, not just for rolling deploys.

## 18. Caches: Usually Purge and Warm Up, Never Cling to Stale State

Redis/in-memory caches are usually **derived or disposable state**, with exceptions like sessions, idempotency tokens, rate-limit state, or distributed locks. Classify before wiping.

For pure read caches:
1. Block new writers from populating values while canonical sources are still restoring.
2. Clear or namespace-version potentially stale caches.
3. Boot services ready to tolerate cache misses.
4. Warm up via traffic or rate-limited jobs.
5. Prevent cache stampedes with single-flight, TTL jitter, and concurrency limits.
6. Monitor database load while caches are cold.

For sessions/idempotency/locks:
- Never wipe blindly if keys hold permissions/identity or duplicate-prevention guards.
- Identify durable authorities and safe recovery or re-issuance flows.
- Do not let stale distributed locks hang workflows, yet never release locks until old writers are fenced.

For instance, Orders DB restores to `version=8` while Redis still holds `version=12`. Versioned or epoch-prefixed cache keys prevent serving stale post-DR state; without them, selective flushing is safer than trusting cached entries.

## 19. Search Indexes, Read Models, and Data Warehouses

Elasticsearch/OpenSearch and read models can usually **rebuild** from canonical sources and event streams:

```text
Orders Source DB / Durable Events
              |
              v
        Reindex pipeline
              |
              v
     New index generation v2
              |
              v
       Validate + compare
              |
              v
        Switch read alias
```

Safe practice:
- Create a new generation/index separate from the live serving index.
- Scan a source snapshot with an explicit cutoff, cursor/version.
- Replay or catch up events after the snapshot watermark.
- Prevent duplicates and out-of-order writes via aggregate version/sequence.
- Verify document counts, key coverage, aggregate sums, and sampled query accuracy.
- Atomically switch aliases/read pointers per platform support.
- Monitor indexing lag and keep read rollback ready if needed.

Avoid:
- Treating an old index as truth if the source database rolled back.
- Reindexing concurrently with live writes lacking a watermark/catch-up protocol.
- Reading logs with truncated retention and declaring the projection complete.
- Treating equal document counts as sufficient without relationship and semantic checks.
- Letting analytics dashboards publish "finalized" metrics while rebuilding without status indicators.

For warehouses, ETL/CDC may need to rerun by watermark or batch ID. On replay, use idempotent upserts/merges, controlled partition overwrites, or versioned datasets. If pipelines compute aggregates, check for double-counting when rerunning batches.

## 20. Object Storage: Contents, Versions, and Metadata Must Match

A workflow may store a DB row referencing an object file:

```text
invoice_metadata:
  invoice_id = inv-83
  object_key = invoices/2026/inv-83.pdf
  object_version = version-7
  checksum = sha256:...
```

Post-DR issues include:
- Restored metadata pointing to a missing object.
- Existing object whose DB metadata rolled back.
- Overwritten key lacking version IDs.
- Objects transitioned to archive tiers needing retrieval permissions.
- Encryption keys unavailable in the DR region.

Mechanisms:
1. Enable versioning/immutable retention matching data requirements.
2. Store object IDs/versions/checksums alongside business metadata.
3. Upload via staging → validate → commit metadata → emit event per contract.
4. Maintain orphan-object reconciliation and missing-object detection.
5. During restore, verify checksums and referenced object versions.
6. Never immediately delete orphan objects; they may be reconciliation evidence or under legal hold.
7. For legally binding documents, reissue/cancel requires formal workflows rather than silent regeneration.

Object storage versioning protects objects, yet **does not provide atomic transactions between objects and databases**.

## 21. External Side Effects: Where Internal Restores Cannot "Turn Back Time"

Payment captures, bank transfers, emails, SMS, shipment creation, or external provider calls can complete before DR rolls back to an earlier point.

Example:
1. Orders DB writes `PENDING`.
2. Payment provider receives capture `op-42` and succeeds.
3. Internal Payments DB writes `CAPTURED`.
4. Incident happens.
5. Payments DB restores from a backup prior to step 3.

If a consumer replays the event and sends a **new capture with a different operation ID**, the customer can be charged twice.

Required model:
- **Stable operation ID/idempotency key** assigned before calling external APIs.
- Durable request journal or operation ledger.
- Reconcile with providers via APIs/reports/webhooks under proper permissions.
- `UNKNOWN/PENDING_RECONCILIATION` state when responses are lost.
- Compensation/refunds when business execution erred; never simulate rollback by deleting rows.
- Manual approval for large sums or unverifiable states.
- Audit every decision, lookup, and correction.

Emergency rule: **never let replay automatically re-trigger financial actions or real customer notifications until idempotency/side-effect safety is proven**. Use dry-runs, shadow processors, or isolated environments to test first.

## 22. Distinguishing Replay, Redrive, Rebuild, and Compensation

| Action | Meaning | Common use | Risk |
| --- | --- | --- | --- |
| **Replay** | Re-read events/history in defined order and logic | Rebuild projections, process missed events | Double side effects, schema incompatibility |
| **Redrive** | Move messages from DLQ/retry store back into processing | Transiently failed or fixed events | Reordering, duplicate business effects |
| **Rebuild** | Recreate derived data from canonical state/snapshots | Search indexes, caches, analytics | Wrong watermarks, missing events |
| **Reconciliation** | Compare sources to detect contradictions and decide fixes | Payments, inventory, object metadata | Picking the wrong source of truth |
| **Compensation** | Execute valid reversing business transactions | Refunds, releasing reservations, canceling shipments | Cannot undo every real-world side effect |
| **Restore** | Recover storage from backups/logs | Databases, object stores, brokers | Mismatched points, data loss |

These actions can coexist in one DR plan, yet **do not substitute for one another**. Restoring PostgreSQL does not redrive DLQs. Rebuilding search does not replace payment reconciliation. Refunds are **new audited transactions**, not time travel.

## 23. Designing Idempotency Across Recovery Windows

Idempotency must be audited post-restore because the **dedup store itself** can roll back to an older point. If idempotency keys live in Redis with a 24-hour TTL while broker retention is 7 days, replaying older events can happen after keys expire.

Measures:
- Size **dedup record lifetimes** to cover retry/replay/DR windows.
- Use durable inbox/operation journals for critical side effects instead of short-TTL caches alone.
- Enforce unique business keys at canonical sources.
- With external providers, respect published idempotency key lifetimes and semantics; once expired, reconcile before retrying.
- Write business changes and dedup records in the same DB transaction.
- Preserve stable correlation IDs across services; never mint new operation IDs on retries.
- Post-restore, inspect operations whose idempotency state rolled back and list them for reconciliation.

"At-least-once delivery" consumers cannot guarantee exactly-once side effects via Kafka producer idempotence alone. Correctness must be built at the side-effect boundary.

## 24. Multi-Database and Sagas: Consistency by Invariant, Not Global Rollback

When Orders, Inventory, and Payments own separate databases, there is usually no single spanning ACID transaction. Workflows may use a Saga:

```text
OrderCreated
   |
   v
ReserveInventory
   |
   v
AuthorizePayment
   |
   v
ConfirmOrder
```

If payment fails after reserving stock, the workflow runs `ReleaseInventory` compensation. When DR interrupts mid-flight, recover **Saga state**, not merely individual tables.

Illustrative state machine:

```text
NEW
 -> INVENTORY_RESERVED
 -> PAYMENT_PENDING
 -> CONFIRMED

Failure:
 -> COMPENSATING
 -> RESERVATION_RELEASED
 -> CANCELLED

Unknown:
 -> PENDING_RECONCILIATION
```

Invariants to verify:
- An order cannot invalidly be both `CONFIRMED` and `CANCELLED`.
- One payment capture links cleanly to one business operation.
- Reservations do not stay locked forever on canceled orders without contractual exception.
- Never issue refunds before confirming real capture occurred.
- Every state transition has an audit/causation record.

Late or duplicate events may arrive post-DR; handlers must check state/version before applying. If compensation was sent prior to the incident yet rolled-back DB state does not reflect it, do not resend compensation under a new identity.

## 25. Recovery Order for an Interrupted Saga

Example checkout at incident time:

```text
10:03:00  Order CREATED
10:03:01  Inventory RESERVED
10:03:02  Payment authorized at provider
10:03:03  Payments DB CAPTURED recorded
10:03:04  Order confirmation event emitted
10:03:05  Regional incident
```

Post-restore:
- Orders DB shows only `CREATED`.
- Inventory DB holds the reservation.
- Payments DB shows only `PENDING`.
- Provider already captured.
- Kafka still has `PaymentCaptured` and `OrderConfirmed`.

Never blindly pick "newest DB row" or "last event state". Procedure:
1. Gather facts across sources by `orderId/paymentOperationId`.
2. Verify capture with the provider if uncertain.
3. Record authoritative payment result and idempotency record per policy.
4. Reconcile inventory reservation/capture status.
5. Apply valid transitions to `CONFIRMED` or `PENDING_RECONCILIATION`.
6. Do not re-execute completed side effects; if needed, emit **recovery events** with clear identities and causation.
7. Verify downstream consumers receive the corrected state version.
8. Audit decisions and actors (human or automated).

This is consistency recovery grounded in **business obligations and evidence**, rather than forcing every store back to an identical timestamp.

## 26. Reconciliation: From Comparison to Controlled Repair

A reconciliation pipeline typically includes:

```text
Extract canonical facts and external evidence
                    |
                    v
Normalize IDs, schema versions and time windows
                    |
                    v
Join on business operation/event identity
                    |
                    v
Classify discrepancy
  ├─ Missing internal record
  ├─ Missing external record
  ├─ Duplicate side effect
  ├─ State/version mismatch
  ├─ Pending beyond deadline
  ├─ Missing object/projection
  └─ Unknown / insufficient evidence
                    |
                    v
Choose safe action
  ├─ Replay projection
  ├─ Reconcile provider
  ├─ Apply state correction with audit
  ├─ Compensate under business rules
  └─ Quarantine for manual review
                    |
                    v
Verify invariants and record outcome
```

Reconciliation records should capture:
- `incidentId` and extraction sources/versions.
- `businessOperationId`, `eventId`, `aggregateId`, tenant.
- Source state, sink state, provider evidence, timestamps/positions.
- Mismatch class and severity.
- Permitted action, actor/owner, approvals if needed.
- Before/after facts and audit event ID.
- Outcome, retry count, next investigation step.

Avoid scripts saying "UPDATE every status to match whichever table has the newest timestamp", which ignore side effects, schema versions, and causality.

## 27. Sample SQL to Detect Contradictions

Suppose a reconciliation staging database contains:
- `recovered_orders(order_id, status, payment_operation_id)`.
- `provider_payments(payment_operation_id, provider_status, amount_minor)`.
- `ledger_entries(payment_operation_id, entry_type, amount_minor)`.

Query to find `CONFIRMED` orders lacking evidence of payment success:

```sql
SELECT o.order_id, o.payment_operation_id, o.status
FROM recovered_orders AS o
LEFT JOIN provider_payments AS p
  ON p.payment_operation_id = o.payment_operation_id
WHERE o.status = 'CONFIRMED'
  AND (p.payment_operation_id IS NULL
       OR p.provider_status NOT IN ('AUTHORIZED', 'CAPTURED'));
```

This is an **investigation alert only**. Domains requiring capture before confirmation may reject `AUTHORIZED`, while authorization-first domains accept it. Rules must reflect the business contract.

Query detecting an operation appearing multiple times in staging ledger:

```sql
SELECT payment_operation_id,
       COUNT(*) AS entry_count
FROM ledger_entries
WHERE entry_type = 'CAPTURE'
GROUP BY payment_operation_id
HAVING COUNT(*) > 1;
```

Multiple ledger entries do not automatically prove double capture if one operation splits across multiple accounting lines; join on provider transaction ID, capture identity, and accounting rules. SQL finds **candidate discrepancies**, without replacing business judgment.

For double-entry accounting ledgers, add the invariant `sum(debits) = sum(credits)` per journal/transaction scope and currency; never mix currencies.

## 28. Checkpoints and Watermarks for Derived Data

A fast-rebuilding projection typically needs:
- State snapshot at a point with recorded provenance.
- Watermark of fully applied source positions.
- Mechanism to consume events past the watermark.
- Guards against duplicate replay and out-of-order arrivals.

Example:

```text
Projection snapshot:
  taken_at = 10:00
  kafka_offsets:
    orders.events P0: next=1201
    orders.events P1: next=987
    orders.events P2: next=2250

After restore:
  start P0 at 1201
  start P1 at 987
  start P2 at 2250
  catch up until all partitions reach desired watermark
```

Crucial requirement: the projection snapshot and offset checkpoints must describe **the exact same durable state**. Storing checkpoints outside the DB snapshot without coordination recreates the "offsets ahead of data" bug.

For sources lacking atomic snapshots across data and metadata, a safer pattern is:
1. Start replay earlier with headroom.
2. Enforce idempotency and version guards.
3. Reconcile results post-replay.
4. Permit query traffic only once accuracy criteria are met.

Watermarks must also be interpreted per partition: never treat `max(offsets)` across all partitions as a meaningful global scalar.

## 29. When Retention Is Insufficient for Replay

A DR gap often discovered too late: events needed for replay were purged because Kafka retention was shorter than the gap from the sink's backup to present.

Example:
- Latest Projection DB backup is 3 days old.
- Kafka keeps only 24 hours of events.
- DR loses the projection and must rebuild, missing 2 days of events.

Without a canonical source supporting full snapshots/backfills, data may be **impossible to fully reconstruct**. Evaluate:
- Full scans from source DBs and versioned snapshots.
- Event archives in object storage with checksums/indexes and replay policies.
- Long-term audit logs or CDC archives.
- Business provider reports for reconciliation.
- Facts impossible to verify must be marked unknown and handled manually.

Retention planning:
1. Estimate backup intervals, silent-bug detection times, RTO, and catch-up duration.
2. Ensure event logs/archives cover the required replay window.
3. Test restoring from the oldest backup still inside commitments.
4. Verify schema history and decryption keys remain usable.
5. Explicitly define data loss outside RPO and customer remediation processes.

**You cannot "retry" a lost event if no source remains to regenerate that business fact.**

## 30. Incompatible Data from Migrations and Version Deployments

DR often restores a DB to an older schema version while the cluster intends to run a newer application image.

Example:
- Orders v4 expects column `buyer_display_name`.
- The recovery target precedes adding that column.
- Immediately deploying v4 crashes startup or queries.

Conversely, newer schemas may have dropped columns needed by older images during rollback.

Plan:
- Record application, schema, and contract versions at recovery targets in manifests.
- Deploy an application image **compatible with the restored schema** and retained consumer event versions.
- Run forward migrations safely after backups/validation.
- Never auto-run full startup automation before checking migration prerequisites.
- With expand/contract, retain old/new fields long enough to span rolling deploys and DR windows.
- Keep codecs/transformers able to read historical events needing replay.
- In multi-region setups, track which region applied schema migrations and whether divergence occurred.

DR is not only data restoration; it is also **code/schema/protocol compatibility recovery**.

## 31. Cross-Region Failover and Replication Lag

With primary region A and standby region B:

```text
Region A (primary writes)
     |
     +---- asynchronous replication ----> Region B
                                             |
                                        DR promotion
```

Under async replication, losing A leaves B missing some commits acknowledged to users in A. Actual RPO depends on replica lag and retrievability of remaining WAL. When A returns, never enable independent dual primary writes unless the system was designed for multi-primary conflict resolution.

Runbook:
1. Check replication lag and known recovery points.
2. Fence the old primary and related writers.
3. Promote the standby via DB/platform-supported mechanisms.
4. Identify committed transactions potentially lost and build a reconciliation window.
5. Inspect event/CDC offsets against the new DB timeline.
6. Prevent old-primary relays from publishing events from non-canonical history.
7. Open traffic layer by layer, monitoring consistency and data loss.
8. When returning the old region, rebuild replicas from the new canonical state rather than blindly merging two histories.

Synchronous replication can lower RPO under right conditions, trading latency/availability and still not eliminating all failure modes. Never choose a topology solely for an "RPO=0" label while ignoring partitions, quorum, and system guarantees.

## 32. Phased DR Runbook

### Phase A — Start Incident and Preserve Evidence

- [ ] Declare incident, owner, and blast radius.
- [ ] Identify incident type: data corruption, deletion, region outage, replication divergence, ransomware, or faulty migration.
- [ ] Record request impact, RPO/RTO, and legal/security constraints.
- [ ] Preserve logs, audits, traces, backup metadata, topology, and deployment versions.
- [ ] Prevent experimental recovery actions from overwriting evidence.
- [ ] Restrict execution to properly authorized operators.

### Phase B — Isolate Writes and Designate Authority

- [ ] Fence old writers/leaders if failover is required.
- [ ] Pause mutation APIs and side-effect-producing jobs.
- [ ] Pause broker consumers/CDC/relays per dependency plan.
- [ ] Designate sources of truth per domain fact.
- [ ] Create recovery manifest for DB, broker, object store, providers.
- [ ] Select consistency cut or define reconciliation window if no global snapshot exists.

### Phase C — Restore Data Sources

- [ ] Restore into an isolated environment where feasible.
- [ ] Verify backup integrity, checksums, decryption, schemas.
- [ ] Restore databases transaction-consistently per DB engine mechanics.
- [ ] Identify committed facts and outbox/inbox at recovery points.
- [ ] Recover brokers/logs/archives required for replay.
- [ ] Verify object store versions/metadata.
- [ ] Record actual RPO and unverifiable facts.

### Phase D — Reconcile and Rebuild

- [ ] Reconcile external payments/shipments.
- [ ] Restore dedup/idempotency state or establish safety gates.
- [ ] Replay/rebuild projections from proper checkpoints.
- [ ] Purge/invalidate stale caches.
- [ ] Apply necessary application migrations while preserving compatibility.
- [ ] Verify lag, record counts, checksums, and business invariants.
- [ ] Quarantine unknown cases with owners and deadlines.

### Phase E — Conditionally Reopen Traffic

- [ ] Read-only APIs confirm core data is queryable.
- [ ] Run consumer handlers in dry-run/shadow if side-effect risks remain.
- [ ] Allow limited writes for canary/scoped tenants.
- [ ] Verify real payment/inventory idempotency within authorized bounds.
- [ ] Monitor user-journey SLIs, backlog age, 5xx rates, mismatch counts.
- [ ] Expand only when gates pass, not merely because pods are Running.
- [ ] Record action logs and incident communications.

### Phase F — Conclude and Monitor

- [ ] Confirm actual RTO/RPO and variances against targets.
- [ ] Archive reconciliation evidence and audit trails.
- [ ] Continue watching late events, DLQs, orphan objects, refunds/disputes.
- [ ] Conduct blameless postmortem with action items.
- [ ] Add backup/replay/contract tests covering the incident's failure mode.
- [ ] Verify monitoring and alerts were not left suppressed post-recovery.

Every step needs an owner, reviewed commands, success criteria, and stop conditions. Never run real data recovery scripts as an irreversible blind chain of commands.

## 33. Validation Gate: When Is Recovery Truly Consistent?

A "healthy" service does not prove accurate data. Multi-layer verification is required.

| Layer | Indicator | Example condition |
| --- | --- | --- |
| Storage | Backup/log consistency | DB completes recovery; checksums and schemas match |
| Referential | Data relationships | Zero orders point to missing payment IDs within contract scope |
| Event | Replay completeness | Consumers passed needed watermarks with zero unexplained gaps |
| Derived stores | Projection parity | Counts/checksums/sample queries align with canonical sources |
| Domain | Business invariants | Zero double captures; valid order states |
| External | Provider reconciliation | Zero unreconciled charges above accepted limits |
| Security | Auth/data access | Zero cross-tenant exposure post-restore |
| Performance | Catch-up and latency | Backlog is not growing unboundedly; rebuild does not choke DB |
| User journey | E2E critical flow | Checkout, refunds/status work within targets |
| Audit | Evidence | Manifest, action log, and unknown list recorded |

Search/analytics need not achieve immediate full parity before opening read-only if bounded staleness is communicated; monetary flows require tighter gates.

### Sampling and Full-Scan Checks

- Full scans for aggregate sums and key coverage when feasible.
- Partition/batch checksums to compare large datasets reproducibly.
- Sampling across tenants, order types, schema versions, timestamps, and side-effecting records.
- Compare business totals against provider ledgers by currency and date.
- Detect duplicate records and missing relationships.
- Watch out for false positives from eventual consistency and active repairs; check watermarks before concluding.

Identical checksums alone do not guarantee all **semantic invariants**; a complete record set can still contain a double-processed transaction.

## 34. Realistic RTO: Data Restore May Be Fast While Reconciliation Is Slow

Illustrative DR timeline:

| Phase | Hypothetical duration |
| --- | ---: |
| Detect and isolate writes | 5 minutes |
| Select recovery point, verify backups | 10 minutes |
| Restore Orders/Payments DB | 20 minutes |
| Broker/CDC recovery and replay | 15 minutes |
| Payment/inventory reconciliation | 25 minutes |
| Search rebuild and cache warm-up | 30 minutes |
| User-journey validation | 10 minutes |

Total elapsed time is not always a linear sum; some tasks parallelize while others have strict dependencies. If payment reconciliation must finish before opening checkout, the **critical path** is longer than database restore alone. If search rebuild runs in the background and the UI tolerates slightly stale search temporarily, other functions can open sooner.

RTO must be **interpreted per capability**:
- RTO to read order history.
- RTO to allow creating new orders.
- RTO to finalize payments.
- RTO for full search/analytics fidelity.

"System back in 30 minutes" is too vague without naming functions and consistency criteria.

## 35. Post-Recovery Observability and Alerting

Useful indicators:

| Metric/indicator | Meaning |
| --- | --- |
| `recovery_point_age_seconds` | Age of currently available backup/log point |
| `replication_lag_bytes` / `seconds` | Primary–standby divergence per DB mechanics |
| `wal_archive_gap_count` | Measures incomplete log archiving |
| `outbox_pending_events` | Committed transactions not yet emitted |
| `cdc_source_lag_seconds` | CDC delay relative to source |
| `consumer_group_lag` per partition | Unread records remaining for consumers |
| `oldest_unprocessed_event_age` | Business delay, not just message count |
| `reconciliation_mismatch_count` | Facts conflicting across sources |
| `reconciliation_unknown_count` | Cases lacking sufficient evidence |
| `duplicate_side_effect_detected_total` | Signal that idempotency was bypassed |
| `projection_version_gap_count` | Read model missing sequences |
| `orphan_object_count` | Mismatched objects/metadata |
| `pending_payment_age_seconds` | Payments lacking final outcomes |
| `rebuild_progress` | Percentage of projection rebuilt |
| `business_journey_good_rate` | Users receiving accurate outcomes |
| `recovery_gate_status` | Permission status to reopen each feature |

Metric names are illustrative; instrument appropriately for your stack and avoid high-cardinality labels. Never put raw payment/customer IDs into Prometheus labels or secrets into logs.

Prioritize post-DR alerts on:
- Reconciliation mismatches rising instead of falling.
- Backlog age exceeding retention or SLOs.
- Duplicate side effects, especially captures/refunds/shipments.
- Lingering writers in the old region post-failover.
- Schema/contract errors while consumers replay older events.
- Cold caches saturating the database.
- Corruption or missing WAL/backup segments.

**Never leave alerts muted long-term just to keep dashboards green during restore.** Temporary suppressions need explicit owners and re-enable criteria.

## 36. Periodic DR Testing: Don't Just Check "Do Backups Exist?"

Valuable DR drills reproduce **cross-source mismatches**:

### Drill 1 — Projection DB Lost, Kafka Retains Logs

- Restore search/read-model DB from a snapshot older than consumer offsets.
- Determine the right checkpoint and replay.
- Verify no records are silently skipped and aggregates do not double.
- Measure catch-up time, p95 query latency, and parity.

### Drill 2 — Source DB Restored Before Outbox Publish

- Create an order transaction with an outbox entry.
- Publish the event, then simulate restoring the DB prior to the transaction.
- Observe the event remaining in Kafka and determine reconciliation.
- Verify the ghost event is detected rather than creating an unauthorized order.

### Drill 3 — External Payment Succeeded, Internal Ack Lost

- Provider sandbox accepts `operationId` and returns success.
- Simulate crashing before internal DB persistence.
- Restart/replay with the same `operationId`.
- Verify reconciliation captures the true state without charging again.

### Drill 4 — Outbox Relay Publishes Duplicates

- Relay publishes an event and crashes before recording its checkpoint.
- Restart so it publishes a duplicate.
- Verify inbox/consumer idempotency prevents double effects.

### Drill 5 — Insufficient Kafka Retention

- Restore a projection from a snapshot older than log retention.
- Detect missing events and fall back to full snapshots/archives.
- Never report success if data cannot be rebuilt.

### Drill 6 — Old Primary Returns Post-Failover

- In a test environment, promote the secondary and fence the old primary.
- Restart the old writer and confirm it rejects writes.
- Verify stale outbox events from the old history are not emitted.

### Drill 7 — Schema Mismatch

- Restore DB to an older schema and boot the new image in test.
- Verify compatibility/migration plans and rollback gates.
- Replay older event schema versions through current consumers.

### Drill 8 — Object Metadata Divergence

- Restore an older metadata DB while keeping newer object storage versions.
- Detect missing references and orphan objects.
- Verify versions/checksums and retention.

For every drill, log **actual RPO/RTO, mismatch counts, handling time, manual step failures, and non-automatable parts**. This is the evidence used to improve plans—not a single "backup test PASS" checkbox.

## 37. Cross-Team Recovery Tabletop Exercise

Scenario: at 10:20, Orders PostgreSQL reports storage corruption. Replicas also hold corrupted data due to ongoing replication; latest usable backup is 10:00. Kafka retains events through 10:19, Payments DB through 10:18, and provider settlement reports hold transactions through 10:19.

Participants needed:
- Incident commander/DR owner.
- Orders owner and DBA.
- Payments owner and someone authorized for provider reconciliation.
- Inventory owner.
- Messaging/CDC platform owner.
- Security/Identity owner for secrets/decryption/access.
- Product/support owner communicating user impact.

Questions:
1. Should new order intake stop immediately? Which functions remain read-only?
2. Who ensures the old primary cannot perform competing writes?
3. Based on what evidence do we pick the Orders DB restore target?
4. From Kafka, which events carry sufficient provenance to reconstruct orders?
5. Which payments did the provider confirm that Orders DB lacks?
6. Are inbox/outbox checkpoints still aligned with the new DB timeline?
7. At what watermark must caches and search be invalidated or rebuilt?
8. Which invariants must pass before reopening checkout?
9. Users may have received order-success notifications missing internally; how do we handle them?
10. If the 5-minute RPO target is missed, who decides and communicates confirmed data loss?

Expected outcome is a **runbook with decisions, owners, tools, and evidence**, not "restore the backup and everything will sync itself".

## 38. Anti-Patterns Leading to Post-DR Inconsistency

**"All backups ran at 10:00 so they're definitely synchronized."** Identical timestamps do not guarantee transaction causality or consistent system clocks.

**"PostgreSQL recovered cleanly so no reconciliation is needed."** Internal DB consistency does not verify payment providers, Kafka, or read models.

**"Keep Kafka group offsets unchanged after restoring the sink."** Offsets may sit ahead of sink state and silently skip needed replay.

**"Rewind Kafka groups to earliest for every consumer."** Can re-trigger duplicate payments/shipments/emails or hit purged retention and break ordering.

**"Kafka is the source of truth because events are all there."** Events may be thin notifications lacking full state or emitted non-atomically with the DB.

**"Pick whichever row has the newest `updated_at`."** Clock skew and late events can corrupt state.

**"Wipe all of Redis for simplicity."** Keys holding idempotency, locks, or other unique state cannot be discarded casually.

**"Recover from provider timeouts by resending payment requests."** Timeouts do not prove the provider never processed the request; reconcile using stable operation IDs.

**"Disable all checks to reopen traffic quickly."** Risks duplicate transactions and higher cleanup costs.

**"Rebuild Elasticsearch while sources change without a watermark."** Search can persistently drop updates or overwrite newer versions with stale ones.

**"Turn on secondary without fencing primary."** Split-brain can cause worse divergence than the initial outage.

**"Measure downtime only, ignoring consistency."** Running pod counts do not reflect transactional correctness.

**"Let an automated reconciliation script blindly overwrite every discrepancy."** Lacking classification for unknown/financial/legal cases causes further corruption.

**"DR plan never tested against real retention and code versions."** During a real incident, you discover events expired or consumers cannot decode old schemas.

## 39. Decision Matrix per Data Source

| Source | Recovery priority | Criteria to open traffic | What to avoid |
| --- | --- | --- | --- |
| Orders PostgreSQL | PITR/restore + business reconciliation | Core order state valid; no unmanaged missing critical operations | Accepting writes before fencing old primary |
| Payments DB | Restore + external provider ledger reconcile | Zero uncontrolled double-charge risk | Replaying payment side effects under new IDs |
| Inventory DB | Restore + reservation reconcile | Stock quantities and reservations satisfy invariants | Arbitrarily bumping stock without evidence |
| Kafka event log | Preserve logs/metadata, determine offsets | Clear replay policy and consumer idempotency | Resetting offsets blindly |
| Outbox relay | Restore source/outbox checkpoints | Never emit events lacking canonical transactions | Assuming absolute exactly-once publishing |
| Consumer inbox | Reconcile with sink business state | Durable dedup state | Clearing inbox post-restore without checking replay |
| Search index | New index rebuild + catch-up | Parity or staleness within SLO | Treating stale index as truth |
| Redis cache | Invalidate/warm per key class | Never serve stale security/business state | Blindly flushing idempotency/session keys |
| Object storage | Version/checksum + metadata reconciliation | References and content integrity suffice | Deleting orphan files immediately |
| Analytics warehouse | Backfill and dedup per batch/window | Dashboards show watermarks and data status | Double-counting or publishing incomplete figures |
| External provider | Query/report reconcile | Verified outcome evidence; unknowns quarantined | Re-issuing side effects without shared identity |

No single "right order" fits every domain; real ordering follows **business criticality, dependency graphs, and safety gates**.

## 40. Pre-Incident Readiness Checklist

### Design and Data
- [ ] Every critical business fact has an authoritative owner.
- [ ] Stable business operation IDs and event IDs exist.
- [ ] Versions/sequences exist for state requiring ordering.
- [ ] Cross-service writes use verified outbox/inbox/transaction strategies.
- [ ] External side effects have idempotency/reconciliation paths.
- [ ] Caches and search are classified as derived vs. authoritative.
- [ ] Every freshness/correctness SLO has a clear measurement source.

### Backup and Replay
- [ ] Backups and WAL/archives suffice for RPO/RTO.
- [ ] Restores have been tested, not just backup creation.
- [ ] Manifests capture schemas/versions/checkpoints and checksums.
- [ ] Broker retention or archives cover rebuild windows.
- [ ] CDC source/sink checkpoints include provenance.
- [ ] Object versioning/checksums and decryption keys are available.
- [ ] Plans exist for missing event history and legacy schema versions.

### Operations
- [ ] Mechanisms exist to fence writers/old primaries.
- [ ] Controls exist to halt jobs, consumers, and outbox relays.
- [ ] Runbooks cover read-only/limited-write recovery.
- [ ] Owners exist for provider reconciliation, accounting, and inventory.
- [ ] Monitoring tracks mismatches, backlog age, and duplicate side effects.
- [ ] DR drills test cross-source data consistency.
- [ ] Communication plans cover data loss, pending operations, and unknown states.

## 41. Practice Exercises

### Exercise 1 — Mismatched Restore Timestamps

Orders DB restores to 09:00, Kafka keeps events through 09:20, and Search index sits at 09:15. Identify three possible mismatches, pick an authoritative source via a business example, and describe safe replay/rebuild steps.

### Exercise 2 — Offsets Ahead of Sink

A Projection DB snapshot applied up to offset 300 per partition, while consumer group committed offset is 450. Design recovery checkpoints and idempotent replay logic to recover records 301–449 without dropping data.

### Exercise 3 — Payment Provider Captured

The provider shows capture `operationId=pay-83` succeeded while Payments DB restored to `PENDING`. Design reconciliation, operation journaling, auditing, and criteria before advancing the order to `CONFIRMED`. Why must you not send a capture request under a new operation ID?

### Exercise 4 — Outbox Replay

A transaction writes an order and outbox row; the relay publishes to Kafka and crashes before marking it sent. During DR, the relay republishes. Describe how consumer inbox and idempotency handle this.

### Exercise 5 — Object Storage Versioning

Metadata DB points to `invoices/83.pdf` version 5 while object storage only exposes version 6 under authorized tiers. Design a workflow to inspect versions/checksums, identify missing data, and handle without deleting evidence.

### Exercise 6 — Recovery Manifest

Draft a manifest covering Orders DB, Kafka, Elasticsearch, Redis, and the Payments provider. Record recovery points, schema versions, checkpoints, and mandatory invariants.

### Exercise 7 — Insufficient Retention

Kafka keeps 12 hours while the latest projection snapshot is 36 hours old. Choose among full source snapshots, event archives, and declaring non-recoverability; identify which data must be flagged unknown.

### Exercise 8 — Multi-Region Split-Brain

Region A loses control connectivity yet retains some active writers; Region B is promoted. Design fencing, leader identities, startup gates, and how to bring A back safely as a replica.

### Exercise 9 — Business Invariants

Checkout spans Inventory reservation, Payment capture, and Order confirmation. Write at least five invariants and three validation queries/logic checks post-DR; identify cases needing manual review.

### Exercise 10 — Per-Capability RTO

Restoring Orders DB takes 12 minutes, payment reconciliation another 35 minutes, and search rebuild 60 minutes. Distinguish when order-history read APIs, order-creation APIs, and search can open; explain why RTO is not simply DB startup time.

## 42. Key Takeaways

- **Restoring multiple data stores individually does not guarantee end-to-end business consistency.**
- **RPO measures data loss; RTO must measure time until safe business capability returns**, not just Running processes.
- **No automatic global transaction or universal timestamp spans DBs, Kafka, and external providers.** Build recovery cuts from causal facts, checkpoints, and reconciliation.
- **Authoritative sources must be defined per business fact.** Caches, search, and analytics are usually rebuildable derived data; payment providers and ledgers require reconciliation.
- **Outbox aligns DB state and event intent in one transaction**, yet relays/replays can still produce duplicates.
- **Consumer offsets must match sink recovery points**; offsets newer than a restored DB silently skip data.
- **Idempotency, aggregate versioning, and auditing** make replay safe; external side effects require shared operation identities and reconciliation.
- **Retention, schema history, encryption keys, and backup provenance** determine whether replay is truly feasible.
- **Fencing old writers and freezing side effects** are prerequisites before modifying canonical state during DR.
- **Rebuild projections, verify parity, quarantine unknowns, and reopen traffic via safety gates.**
- **DR drills must test cross-source correctness**, not just check that backup files exist.

### References

- PostgreSQL — Continuous Archiving and Point-in-Time Recovery: https://www.postgresql.org/docs/current/continuous-archiving.html
- Apache Kafka — Consumer Configuration and Offset Management: https://kafka.apache.org/documentation/
- Debezium — Architecture and Change Data Capture: https://debezium.io/documentation/
- AWS — Disaster Recovery of Workloads on AWS: https://docs.aws.amazon.com/wellarchitected/latest/reliability-pillar/disaster-recovery-dr.html
- Google SRE Book — Data Integrity: https://sre.google/sre-book/data-integrity/
- Google SRE Book — Managing Critical State: https://sre.google/sre-book/managing-critical-state/
- Microsoft Azure Architecture Center — Compensating Transaction Pattern: https://learn.microsoft.com/en-us/azure/architecture/patterns/compensating-transaction
- Microsoft Azure Architecture Center — Transactional Outbox Pattern: https://learn.microsoft.com/en-us/azure/architecture/databases/guide/transactional-outbox-cosmos
- AWS S3 — Object Versioning: https://docs.aws.amazon.com/AmazonS3/latest/userguide/Versioning.html

Examples, states, and timelines in this lesson are illustrative. Before running any runbook on production, verify exact database/broker versions, compliance rules, provider capabilities, RPO/RTO targets, and deployment permissions.

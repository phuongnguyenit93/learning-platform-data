# Data Migration, Reconciliation, and Controlling the Parallel Run Phase

> **Topic:** Software Design Architecture → System Architecture → Microservices → Architecture Modernization.  
> **Goal:** design verifiable and recoverable data migrations from legacy systems to microservices; understand backfills, CDC, dual-run, dual-write, reconciliation, cutover, and rollback; and preserve business data accuracy throughout the period both systems coexist.

## 1. The Problem: Moving Applications Is Easier Than Moving Data

An enterprise runs an e-commerce monolith. Customer, Order, Payment, Inventory, and Shipping all reside in a single relational database. The enterprise wants to split them into microservices with separate databases.

New APIs can be deployed incrementally, yet legacy data does not move automatically to new services. During transition, the monolith still accepts orders, some requests route to new services, and batch jobs and webhooks still follow old paths. Without synchronization and reconciliation mechanisms, the new system may miss records, read stale states, create duplicate transactions, or compute totals different from the old system.

Examples:

- Backfill finishes copying the Orders table, yet a new order is created right after the worker reads the end of the table.
- CDC replays events when a consumer restarts; the new projection double-counts revenue.
- The monolith updates a Customer address while Customer Service also writes a new version.
- Dual-write succeeds on the old database yet fails on the new database.
- The two systems apply different rounding rules, causing totals to diverge.
- Cutover shifts 100% of traffic, yet webhooks, batch jobs, and reporting still read from the old source.
- Application rolls back to the monolith, yet the new schema already accepted data that the old schema cannot represent.

**Data migration is a change in ownership, contracts, consistency, and operations**, not merely copying rows from one database to another.

## 2. Concepts to Distinguish

| Concept | Meaning | Purpose |
| --- | --- | --- |
| **Backfill** | Reading historical data and loading it into the target | Moving existing data to the new system |
| **CDC** | Capturing changes occurring after a log/transaction point | Catching up with the source during backfill |
| **Initial snapshot** | Point-in-time consistent data capture | Establishing a reconcilable baseline |
| **Dual-run** | Running two implementations in the same period | Comparing behavior prior to cutover |
| **Shadow traffic** | Copying requests to the new system without returning its responses to users | Safely observing the new system |
| **Dual-write** | One logical operation writing to two stores | Keeping two stores updated, at the risk of partial failure |
| **Dual-read** | Reading two sources to compare or fall back | Detecting divergence or shifting read sources |
| **Reconciliation** | Comparing state against business rules | Detecting and classifying discrepancies |
| **Cutover** | Transferring serving or write authority to the new system | Completing a migration phase |
| **Rollback** | Reverting to the previous version/serving source | Recovering when changes fail criteria |
| **Roll-forward** | Fixing the new system and moving forward | Avoiding rollback when new data cannot be represented in the old system |
| **Source of truth** | The authoritative source for a piece of data/business logic | Preventing multiple places from deciding independently |
| **Watermark/checkpoint** | Safely read/processed position in a stream or log | Resuming without gaps |

Do not use these terms interchangeably. **Dual-run does not mean dual-write**: you can run the new implementation for comparison while only one side holds write authority. That is usually a lower-risk approach.

## 3. Defining Ownership and Business Invariants

Before choosing tools, define which domain belongs to which service.

| Data domain | Post-migration owner | Example data | Who may write |
| --- | --- | --- | --- |
| Customer | Customer Service | Profile, address, contact preferences | Customer Service |
| Order | Order Service | Order, line items, order state | Order Service |
| Payment | Payment Service | Payment attempt, capture, refund, ledger reference | Payment Service |
| Inventory | Inventory Service | Stock balance, reservations, movements | Inventory Service |
| Shipping | Shipping Service | Shipment, label, tracking state | Shipping Service |

This table is illustrative; real systems may subdivide ownership by aggregate or subdomain.

### 3.1. Source of Truth Evolves by Phase

- **Before migration:** the monolith/old database is the authoritative source.
- **Backfill:** the old database remains primary; the target receives copies.
- **Shadow/dual-run:** the old source decides responses; the new system computes results for comparison only.
- **Write cutover:** the new service receives write authority for the migrated domain.
- **Post-cutover:** the new service is authoritative; the old source becomes read-only/archived per policy.
- **Retirement:** remove old write paths after dependencies and retention periods end.

Never let one domain have two uncoordinated authorities. If temporarily dual-writing, enforce a protocol specifying commits, retries, deduplication, and partial-failure handling.

### 3.2. Explicitly Document Business Invariants

Examples:

- One `orderId` identifies one unique order.
- Order total equals the sum of line items, discounts, taxes, and shipping per published rules.
- One payment capture must not be recorded twice for the same logical operation.
- Available stock cannot go negative unless business rules allow overselling.
- A reservation can be released only once.
- A shipment cannot transition backward illegally.
- Customers belong strictly to their tenant and never leak across tenants.

Reconciliation must verify **invariants**, not merely compare row counts.

## 4. Choosing a Migration Strategy

### 4.1. Big-Bang Migration

Stop writes on the old system, copy data, verify, then open the new system.

Pros: consistency is simpler to reason about because of the write-freeze window. Cons: downtime can be long; requires data, indexes, sequences, and external dependencies ready; rollback is hard once the new system accepts writes.

Fits when datasets are small, downtime is acceptable, and freeze/restore procedures are rehearsed.

### 4.2. Trickle Migration

Migrate groups of data, tenants, or partitions while the system remains live.

Pros: smaller blast radius, ability to learn from each wave. Cons: requires clear ownership/routing, maintaining two data paths longer, and complex reconciliation.

Fits when partition/tenant boundaries are relatively independent.

### 4.3. Strangler Pattern

Capabilities migrate off the monolith one by one. A gateway or routing layer directs requests to the new service once a capability is ready; the rest stays on the monolith.

Pros: incremental change without replacing the whole app at once. Cons: intermediate phases introduce extra routes, adapters, duplicated data, and coupling.

Clearly define which requests belong to the new service, which remain on the monolith, and where data is written.

### 4.4. Expand–Migrate–Contract

Suitable for schemas and contracts:

1. **Expand:** add new columns/tables/fields while keeping old paths.
2. **Migrate:** backfill and update consumers to understand both old and new formats.
3. **Contract:** stop using old structures and remove them only after the support window closes.

This reduces the risk of a deployment breaking old application instances that cannot read the new schema.

### 4.5. Migrating by Domain or Tenant

You can migrate Customer first, then Order, then Payment/Inventory as dependencies become ready. A tenant cohort can route to the new service via feature flags.

Avoid migrating half of an aggregate while the monolith still writes the other half under old rules. Choose partitions such that cross-boundary transactions remain manageable.

## 5. Snapshots and CDC Must Share a Correlated Reference Point

A common strategy combines snapshots with CDC:

~~~text
1. Select snapshot or consistent point S.
2. Start retaining CDC from corresponding log position L0.
3. Backfill historical data at S to target.
4. Read CDC from L0 and apply changes after the snapshot.
5. Monitor lag until target catches up to source.
6. Reconcile by key, range, and domain.
7. Cut over only when acceptance criteria pass.
~~~

The order of initializing snapshot vs. CDC depends on the tooling. Starting CDC too late drops changes in the gap. Starting CDC before the snapshot without clear transaction boundaries may apply older events out of order.

Record:

- Snapshot identifier or transaction boundary.
- CDC start position: LSN, binlog position, offset, or equivalent.
- Backfill range/checkpoint.
- Committed consumer checkpoints.
- Transform version.
- Target schema version.
- Counts of records read, written, skipped, and errored.
- Timestamp when data reached consistency criteria.

Do not record only the migration start timestamp. Link the snapshot to the change stream using the exact semantics of your database/CDC tool.

## 6. Resumable Batched Backfills

For large tables, do not load the entire table into memory. Batch by a stable key:

~~~sql
SELECT id, customer_id, status, total_minor, updated_at
FROM legacy_orders
WHERE id > :last_seen_id
ORDER BY id
LIMIT :batch_size;
~~~

This example assumes a monotonically increasing primary key. Avoid offset pagination on large tables where offsets become increasingly expensive or row mutations shift pages.

### 6.1. Choosing a Cursor

A good cursor has a stable, unique ordering, does not mutate during scanning, is indexed, is checkpointable, and avoids skipping records during inserts/updates.

If keys are not monotonic or are composite, use a tuple cursor such as `(created_at, id)` with matching comparison predicates. Never rely solely on `updated_at` if timestamps can collide without a tie-breaker.

### 6.2. Checkpointing in the Right Order

After each batch:

1. Read range.
2. Transform and validate.
3. Upsert into target using an idempotent key.
4. Verify batch output per policy.
5. Advance the stored checkpoint only after the target commit succeeds.

If checkpoints commit before target data, a process crash loses the batch. If target commits before checkpoints save, the batch reruns—so upserts must be idempotent.

### 6.3. Batch Size and Throughput

Large batches raise throughput yet risk long transactions, prolonged locks, memory pressure, WAL backlogs, source DB throttling, and costly retries. Small batches shrink blast radius yet increase round trips.

Choose via load tests and source limits; watch latency/lag. Never copy an example batch size straight into production.

## 7. CDC Captures Changes During Backfill

CDC reads transaction logs or equivalent capture mechanisms to emit inserts, updates, and deletes. Compared to timestamp polling, log-based CDC generally preserves richer transaction metadata and deletes, depending on technology.

CDC sources may include:

- PostgreSQL logical decoding/WAL.
- MySQL binlog.
- SQL Server Change Data Capture.
- Debezium or equivalent connectors.
- Cloud database provider change streams.
- Application-written outbox tables.

Each source carries distinct semantics for transaction boundaries, ordering, snapshot modes, tombstones, schema evolution, retention, and delivery guarantees.

CDC does not automatically guarantee an accurate replica. Determine:

- Do events represent row changes or business events?
- Within what scope is ordering guaranteed?
- How are deletes represented?
- How are snapshot events distinguished from live events?
- Will consumer restarts replay events?
- How are schema changes during capture handled?
- Does log retention exceed backfill/recovery duration?
- If the connector loses its position, can it resume or must it re-snapshot?

Row-level CDC reflects database mutations; it does not carry complete business semantics on its own.

## 8. Preventing Old Snapshots from Overwriting Newer CDC Events

Example:

1. Snapshot reads Order O1 at version 10.
2. Source updates O1 to version 11.
3. CDC emits version 11.
4. Slower backfill writes snapshot version 10 after CDC applied 11.
5. Target regresses to an older state.

Use snapshot watermarks and record versions:

- Snapshots tie to a consistent transaction/LSN point.
- CDC starts from the position linked to the snapshot.
- Target applies changes ordered by version/sequence.
- When snapshot and CDC run concurrently, conditional upserts stop older data from overwriting newer data.
- Or stage the snapshot and merge in deterministic order.

Never rely solely on `updated_at` as a version if clocks skew, collide, or lack monotonicity. Prefer transaction sequences or row versions with explicit semantics.

## 9. Idempotency: Assume Events Can Be Reprocessed

CDC or brokers can replay events. Consumers must tolerate duplicates:

~~~text
Event E-100 arrives -> apply
Consumer crashes before checkpoint
Event E-100 arrives again -> apply safely
~~~

Techniques:

- Globally unique event IDs.
- Recording processed-event IDs or inbox rows.
- Upserts keyed by source primary key and version.
- Conditional updates applying only strictly newer versions.
- Business operations carrying idempotency keys.
- Single transactions combining inbox/checkpoint and target mutation where supported.

Conceptual PostgreSQL example:

~~~sql
INSERT INTO target_orders(id, status, source_version)
VALUES (:id, :status, :version)
ON CONFLICT (id) DO UPDATE
SET status = EXCLUDED.status,
    source_version = EXCLUDED.source_version
WHERE target_orders.source_version < EXCLUDED.source_version;
~~~

Define tie-breakers if multiple events share a version and ensure versions reflect authoritative order. Idempotent upserts cannot fix out-of-order events if versions are unreliable.

## 10. Deletes, Tombstones, and Retention

Backfills usually scan only rows still present in the source. If a record is deleted post-snapshot, CDC must propagate deletes or tombstones; otherwise the target keeps deleted records forever.

Distinguish:

- **Hard delete:** record disappears from the source.
- **Soft delete:** a deleted flag/status updates.
- **Tombstone:** an event signifying a key no longer exists.
- **Retention delete:** removal under storage policies, possibly needing archives/audits.
- **Business cancellation:** a business state whose history must remain.

Do not convert every delete into a hard delete at the target if the new service requires audit trails or legal retention. Transformations must preserve data semantics.

## 11. Schema Mapping and Transformations

Old systems and new services typically have differing schemas:

- Monolith stores `customer_name` in Order rows; new service references `customer_id`.
- Legacy status column has 12 values; new service uses a different state machine.
- Legacy money uses decimals; new service uses integer minor units.
- Legacy timestamps lack explicit timezones.
- One legacy table mixes shipping address and current address.
- Nullable fields carry differing interpretations.

Every transformation should specify:

1. Source field and type.
2. Target field and type.
3. Enum/status mappings.
4. Default/null semantics.
5. Rounding/timezone/encoding rules.
6. Validation constraints.
7. Transform version.
8. Error-record handling.
9. Reversibility and non-invertible fields.

| Source | Target | Rule |
| --- | --- | --- |
| legacy_order_id | order_id | Preserve stable ID or mapping table |
| total_decimal | total_minor | Convert by currency scale and rounding policy |
| status = P | PAYMENT_PENDING | Versioned enum mapping |
| deleted_at | deleted_at/tombstone | Preserve audit history |
| created_local | UTC timestamp | Convert only when source timezone is verified |

Never guess timezones from server location or current locale if historical data omitted timezone metadata.

## 12. Ownership and Database-per-Service

When splitting a monolith, a transitional phase may allow the new service to read the old database. That can serve as a stepping stone, provided there is a plan to end the dependency.

1. Assign tables/aggregates to domains.
2. Designate write owners for each phase.
3. Define API or event contracts for consumers.
4. Backfill domain data into the new store.
5. Sync changes via CDC/outbox.
6. Shift reads by cohort.
7. Transfer write authority to the owning service.
8. Block the monolith from directly writing migrated data.
9. Retain compatibility adapters as long as needed.
10. Revoke old access paths/grants once verified zero consumers remain.

Never let microservices share a single database schema indefinitely and call it database-per-service. Sharing a database server is fine, provided **ownership and data access privileges** are strictly separated.

## 13. Dual-Run and Shadow Traffic

Shadow traffic copies requests to the new system without returning new responses to users and without permitting side effects:

~~~text
Client -> Gateway -> Legacy implementation -> User response
                  \
                   -> New implementation -> Shadow result
                                              |
                                        Compare/log metrics
~~~

Benefits: exercises production-like traffic, serializers, queries, latencies, and error mappings before shifting serving authority.

Risks:

- Shadow requests consume CPU/database/network capacity.
- Unblocked side effects can double-send emails, double-charge payments, or double-emit events.
- Sensitive data may copy into unauthorized scopes.
- Replayed requests may not reproduce exact state at original execution time.
- Comparisons fail if both implementations read differing snapshots.

Shadow traffic must be read-only or use side-effect sandboxes. Never forward production requests to payment providers twice just to compare responses.

Sample by request ratio, internal tenants, SKUs, low-risk operations, or GET/read endpoints first. Keep correlation IDs for matching without logging PII/secrets.

## 14. Dual-Write: Two Writes Are Not One Transaction

Naive example:

~~~java
legacyRepository.save(order);
newOrderRepository.save(order);
~~~

If the first commits and the second times out, the two stores diverge. If the whole method retries, the first may rewrite or duplicate side effects. Two separate databases do not gain an ACID transaction simply because both calls sit inside one Java method.

Failure modes:

1. Legacy commits, target fails.
2. Target commits, legacy fails.
3. Both commit yet caller loses response.
4. One side times out despite having committed.
5. Retries duplicate side effects.
6. Both sides apply different validation/defaults.
7. One side rolls back locally after the other already committed.

**Dual-write is never automatically atomic.**

### 14.1. Transactional Outbox

If the application owns the source database, write the business mutation and outbox row inside one transaction:

~~~sql
BEGIN;

UPDATE legacy_orders
SET status = 'CONFIRMED'
WHERE id = :order_id;

INSERT INTO outbox_events(event_id, aggregate_id, event_type, payload)
VALUES (:event_id, :order_id, 'OrderConfirmed', :payload);

COMMIT;
~~~

A publisher reads the outbox and sends messages. If the publisher crashes after sending yet before marking sent, events redeliver; consumers must deduplicate.

Outbox guarantees **the business mutation and intent to emit an event** commit together in the source database. It does not automatically bind brokers, target DBs, and external side effects into one transaction.

### 14.2. When to Pick CDC, Outbox, or Application Dual-Write?

| Approach | Best fit | Limitations |
| --- | --- | --- |
| Log-based CDC | Copying changes from legacy DB with minimal app edits | Row-level semantics, connector/retention/schema coupling |
| Transactional outbox | Emitting domain events from owning apps | Requires app changes and operating a publisher |
| Application dual-write | Select small, tightly controlled migrations | Partial commits, retries, and ordering complexity |
| Polling `updated_at` | Simple legacy systems with low volume | Misses deletes, timestamp/ordering issues, polling load |
| Database replication | Moving an entire database or read replicas | Does not resolve domain ownership on its own |
| Batch export/import | Small datasets or allowed downtime | Misses post-export changes without extra sync |

Prefer a single write owner paired with outbox/CDC when suitable. Use direct dual-write only when consistency protocols, reconciliation, and rollback plans are thoroughly verified.

## 15. Reconciliation: Multi-Layered Verification

Reconciliation can run after each batch, continuously during CDC, pre-cutover, during canary, post-cutover, or after incidents.

Verification layers:

1. **Counts:** total records by table/domain/partition.
2. **Key coverage:** every key in source exists in target.
3. **Field comparisons:** key fields match post-transformation.
4. **Aggregates:** total amounts, status counts, stock balances.
5. **Business invariants:** order totals, unique payment captures, non-negative stock.
6. **Referential integrity:** cross-domain links exist.
7. **Event consistency:** outbox/event IDs applied.
8. **Freshness:** watermark target has caught up to.
9. **Security/tenancy:** records belong to the right tenants and access boundaries.
10. **Behavioral comparisons:** differences between legacy and new responses.

**Matching row counts does not prove data is right.** Two systems can hold 1 million rows while keys or amounts differ.

## 16. Partitioned Hashing and Reconciliation

For large tables, split data into key/range partitions and compute digests:

~~~text
Partition 0000-0999:
  source count
  target count
  source checksum
  target checksum

Partition 1000-1999:
  source count
  target count
  source checksum
  target checksum
~~~

Hashes work only with consistent canonicalization:

- Standardize field ordering.
- Distinguish null from empty.
- Specify encoding.
- Normalize decimals/rounding.
- Normalize timestamps/timezones.
- Exclude volatile fields only per policy.
- Never hash secrets/plaintext credentials.
- Version the hashing algorithm and field set.

Divergent partition hashes flag differences; drill down by key to pinpoint records. Never rely on a global checksum if you cannot narrow down mismatches.

An Order record might canonicalize to JSON containing `orderId`, `customerId`, `currency`, `totalMinor`, `status`, and `lineItems`. Sort line items only if line order carries no business meaning.

## 17. Reconciling Money and Statuses

Money is a frequent source of drift:

- Legacy uses decimal scale 2.
- Target uses integer minor units.
- Different currencies have different decimal places.
- Are discounts rounded per line or per order?
- Is tax calculated before or after discounts?
- Is shipping included in totals?
- Does null amount mean 0 or unknown?

Do not always multiply by 100 to convert to minor units. Define currency scales, rounding, overflow limits, and calculation order; report discrepancies per currency.

Legacy statuses may also differ from the target state machine. Status `P` may map to `PAYMENT_PENDING`, yet transition history and related transactions matter. An `Order CANCELLED` with a `Payment CAPTURED` not yet refunded cannot be treated as a trivial single-field mapping.

Reconciliation should verify **cross-domain state**, such as Order–Payment–Inventory, not just single-table statuses.

## 18. Classifying and Handling Discrepancies

| Type | Example | Handling |
| --- | --- | --- |
| Expected transform | Legacy enum `P` maps to `PAYMENT_PENDING` | Mark mapping valid |
| Missing target record | Order exists in source, absent in target | Replay/backfill by key |
| Stale target | Target holds an older version | Apply newer CDC event |
| Duplicate target | Two records share one logical ID | Deduplicate per rules and lineage |
| Unexpected target-only | Target holds record absent from source | Investigate origin; never auto-delete |
| Semantic mismatch | Totals/statuses differ | Investigate business rules/transforms |
| Referential gap | Order points to nonexistent customer | Fix dependency or quarantine |
| Unauthorized data | Record belongs to wrong tenant | Isolate and treat as a security incident |
| Legacy ambiguity | Unclear legacy timezone/status | Manual review/business decision |

Every discrepancy needs a stable key, source/target versions, differing fields, severity, owner, action/reason, retry count, checkpoint, and audit trail.

Never run a blind job overwriting target from source across all cases. Post-cutover, the old source is usually no longer authoritative; blind copies can overwrite valid target writes.

## 19. CDC Lag, Watermarks, and Cutover Readiness

Monitor:

- Source log position.
- Read position.
- Applied position in target.
- Age of oldest unprocessed event.
- Queue depth/backlog.
- Retries, dead-letter queues, and poison records.
- Schema versions and transform versions.
- Connector restarts/rebalances.
- Remaining log retention at the source.

Lag measured purely in seconds can mislead under uneven traffic; pair it with log positions and oldest unapplied event age.

Pre-cutover requirements may include:

- All backfill partitions complete.
- CDC applied up to a designated watermark.
- Zero unclassified poison events within critical scope.
- Reconciliation free of severe discrepancies.
- Target within freshness thresholds.
- Soak window producing zero new drift.

Watermarks must have concrete technical meaning and reproducibility. Never simply say "CDC is near real-time" without measuring lag.

## 20. Dual-Read and Fallbacks

Three patterns:

1. **Compare-only:** return primary source result while reading target in the background for comparison.
2. **Canary read:** a cohort receives responses from the target.
3. **Fallback read:** if target fails, read old source when data and semantics allow.

Risks include higher load, mismatched snapshots, stale fallbacks after target accepts new writes, differing cache freshness, and differing authorization.

When comparing, align on identical source versions/watermarks or evaluate records stable prior to a cutoff. Otherwise mismatch rates reflect normal replication lag rather than transformation bugs.

Fallbacks must clearly signal whether responses may be stale or unavailable. Never read legacy to verify a payment did not happen if legacy is no longer authoritative.

## 21. Controlled Dual-Write

When writing to both systems during transition is unavoidable:

- Designate one primary write owner.
- Persist mutations and outbox rows in one transaction at the owner.
- Replicate to target via events carrying IDs/versions.
- Keep consumers idempotent.
- Reconcile continuously.
- Prevent the target from firing side effects a second time.
- Maintain retries/dead-letter queues and replay runbooks.
- Monitor partial successes.
- Set a firm cutoff to stop writing to the old source.

Operations can track internal states:

- **COMMITTED_AT_SOURCE:** source transaction committed.
- **PENDING_REPLICATION:** event not yet applied to target.
- **APPLIED_AT_TARGET:** target applied event/version.
- **RECONCILIATION_REQUIRED:** both sides diverge outside policy.
- **FAILED_PERMANENT:** requires intervention.

These are internal observability states, not necessarily public business API contracts.

## 22. Cutover: Condition-Gated Switching of Reads and Writes

Cutover should operate as a gated state machine:

1. **Pre-check:** backfill complete, CDC lag within limits, target capacity ready.
2. **Freeze risky changes:** restrict schema/behavior changes during the cutover window.
3. **Drain:** finish in-flight source requests/transactions per policy.
4. **Final sync:** wait for CDC to reach the final watermark.
5. **Reconcile:** verify key coverage, aggregates, invariants, and critical discrepancies.
6. **Switch reads:** move read cohorts to target.
7. **Observe:** monitor latency, errors, mismatches, and business metrics.
8. **Switch writes:** transfer write authority per protocol; prevent dual authorities.
9. **Stop old writers:** revoke old write privileges and verify.
10. **Post-cutover reconcile:** continue reconciling through the soak window.
11. **Retire old path:** only after consumers, retention, and rollback dependencies expire.

Reads can shift 1%, 5%, 10%, 25%, 50%, then 100%. Yet **write canaries are harder than read canaries**: never randomly split the same aggregate across two writers. Enforce partition ownership or a single clear authority.

## 23. Rollback and Roll-Forward

Rolling back an application does not automatically roll back data. Before reverting, check:

- Does the new schema hold fields/tables unknown to old code?
- Has the target accepted writes yet?
- Were those writes synced back to the source?
- Does the source still hold write privileges?
- Have event consumers triggered external side effects?
- Can target states map back to source without losing semantics?
- Were destructive or one-way migrations executed?

### 23.1. Before Write Cutover

If the new system only ran shadow/read comparisons without accepting authoritative writes, disabling shadow and keeping source primary is relatively straightforward.

### 23.2. After Write Cutover

Options may require:

- Replicating/translating target writes back to source within a compatibility window.
- Freezing writes, exporting, and reconciling before restoring source authority.
- Keeping target as source of truth while rolling back application versions compatible with target.
- Rolling forward with a fix instead of moving data backward.
- Restoring backups/PITR if data corrupted, then reconciling external side effects.

**Never automatically route traffic back to legacy once target holds new data absent from legacy.** That can lose orders or duplicate payments.

### 23.3. Roll-Forward

Roll-forward is often safer once schemas/data formats changed irreversibly. Deploy fixes, run checkpointed data repairs, and keep authority at target. Rollback vs. roll-forward decisions need runbooks prepared before cutover.

## 24. Expand–Migrate–Contract While Two Versions Coexist

~~~text
Expand:
  Add new fields/tables while keeping old fields.
  Old applications keep running.

Migrate:
  Backfill into new structures.
  New consumers understand old + new.
  Sync ongoing changes via CDC/outbox.

Contract:
  Migrate all consumers.
  Stop writing old fields.
  Verify zero old read paths remain.
  Drop old fields/tables only after support window.
~~~

Never add a `NOT NULL` column without a default and deploy while old code omits that column. Never drop/rename columns before every old consumer has moved off.

Compatibility windows must account for app versions, old events/schemas still queued, CDC backlogs, backup restores, and rollback images reading new data.

## 25. Transaction Boundaries and Dependency Ordering

A single legacy transaction may update multiple tables. Row-level CDC may emit separate row events; if target processes some before others, intermediate inconsistent states can surface.

Check whether connectors preserve transaction metadata and ordering. If domains require atomic aggregates:

- Group changes by transaction boundary.
- Emit outbox domain events inside the same transaction.
- Stage and apply atomically in batches.
- Expose target records only once aggregates are complete.
- Mark incomplete migration states so premature reads are blocked.

A dependency-ordered backfill might run Customer/reference data, Inventory baselines, Orders, Payment references, Shipping, then read models. This is illustrative; some domains need synchronized snapshots at a single point in time.

For cyclic references, consider staged imports, controlled placeholders, or splitting aggregate references; never permanently disable integrity checks.

## 26. Identity Mapping and Data Keys

If source and target use different keys, build stable mappings:

- Legacy numeric IDs to new UUIDs.
- Old customer IDs to service-owned IDs.
- Composite keys to stable external keys.
- Tenant namespaces.
- Foreign keys to API/event references.

Mapping tables should track legacy key, target key, domain, batch, status, and audit info. Enforce uniqueness constraints, backups, and resume support.

Never reuse IDs in ways that confuse new records with old ones. Even when keeping identical IDs, verify namespaces, tenants, and collisions when the new service creates records during backfill.

## 27. Performance and Protecting the Source Database

Backfills can overload source databases:

- Full table scans competing with OLTP.
- CDC reading WAL/binlogs increasing I/O.
- Target writes creating network/CPU pressure.
- Reconciliation hashing re-reading data.
- Index builds consuming disk and I/O.
- Retried batches repeating load.

Safeguards:

- Rate-limit QPS/concurrency against the source.
- Batch and support pause/resume.
- Prioritize production workloads.
- Use read replicas when snapshot semantics permit.
- Monitor CPU, IOPS, locks, replication lag, and WAL retention.
- Run reconciliation off-peak or by partition.
- Include a kill switch for migration workers.
- Prevent backlogs from outrunning CDC log retention.

A fast worker that triples production latency is not a successful migration.

## 28. Observability and Migration Dashboards

| Group | Metric | Meaning |
| --- | --- | --- |
| Backfill | Rows scanned/applied/failed | Progress and errors |
| Checkpoint | Last completed key/partition | Resume state and coverage |
| CDC | Source position, applied position, lag | Catch-up status |
| Errors | Retries, poison records, dead-letter | Unprocessed changes |
| Reconciliation | Match/mismatch by type/severity | Correctness |
| Target | Write latency, DB CPU, index growth | Ingestion health |
| Source | Query latency, locks, WAL/binlog retention | Impact on legacy |
| Cutover | Traffic share, read/write owner | Transition status |
| Business | Orders, captures, stock, refunds | Business outcomes |
| Security | Tenant violations, unexpected accesses | Data protection |

Dashboards must show more than row counts migrated. Track coverage by domain, severity, aggregate, and business invariants. 99.9% rows migrated can still miss one critical payment.

Avoid raw `customerId`/`orderId` or secrets in high-cardinality metric labels. Use access-controlled traces/audits to investigate specific records.

## 29. Data Quality and Quarantine

Records failing transformation should never be silently skipped. Quarantine records should store:

- Source key and source version.
- Batch/event ID.
- Transform version.
- Error category.
- Diagnostics stripped of unnecessary PII/secrets.
- Retryability.
- Owner and status.
- Timestamps and audit trail.
- Resolution decision (repair data vs. accept exception).

Distinguish transient failures from data defects:

- **Transient:** timeouts, rate limits, network resets; bounded retries.
- **Permanent mapping:** unmapped enum; fix transforms or make business decisions.
- **Constraint violations:** duplicate keys, missing parents; inspect source/ordering.
- **Security violations:** tenant mismatches; halt and raise incidents.
- **Schema mismatches:** incompatible producer versions; update consumers/contracts.

Never infinitely retry permanent errors; they bloat backlogs and mask root causes.

## 30. Security and Privacy During Migration

Migrated data often contains PII, payment references, and sensitive information. Enforce:

- Data classification and allowed destinations.
- Encryption in transit and at rest.
- Least privilege for source readers, target writers, and operators.
- Separate migration credentials from runtime credentials.
- Masking/tokenization in test environments.
- Never copy secrets, password hashes, or payment data unnecessarily.
- Audit who reads, exports, transforms, restores, and deletes.
- Retention policies on export files, staging tables, and quarantine.
- Data residency and tenant boundaries.
- Secure deletion once legacy retention expires with approval.

Shadow traffic and CDC can copy data into more places than expected. Verify privacy/access policies before enabling them.

## 31. Testing Migrations Before Production

Meaningful tests require representative datasets and failure modes:

1. Functional mappings: enums, nulls, timezones, money, IDs.
2. Volume tests: near-production scale.
3. Backfill resume: kill workers mid-batch and resume.
4. CDC replays: duplicates, out-of-order events, restarts, schema changes.
5. Delete handling: hard deletes, soft deletes, tombstones.
6. Concurrent updates: source mutating during backfill.
7. Dual-run comparisons: identical inputs and snapshots/versions.
8. Reconciliation: counts, hashes, totals, and invariants.
9. Cutover drills: switching reads/writes in a production-like environment.
10. Rollback drills after target accepted writes.
11. Performance: impact on source, target, and CDC lag.
12. Security: tenant isolation, access controls, logs, and secret handling.

Do not test only happy paths on a few dozen rows. Exercise process crashes, post-commit timeouts, duplicate events, and unavailable targets.

## 32. Phase-by-Phase Runbook

### A. Discovery and Design

- Inventory tables, volumes, indexes, constraints, and consumers.
- Assign domain ownership.
- Define source of truth per phase.
- Document schema mappings and business invariants.
- Clarify snapshot/CDC semantics.
- Finalize freshness, rollback, and cutover criteria.
- Identify owners/escalation contacts.

### B. Prepare Target

- Create schemas/indexes and access policies.
- Create mapping tables/checkpoints.
- Set up CDC/outbox connectors.
- Test target capacity, permissions, and encryption.
- Deploy idempotent consumers and quarantine.
- Configure dashboards/alerts and kill switches.

### C. Snapshot/Backfill

- Select consistent snapshot and CDC start position.
- Run batches by key/partition.
- Idempotent upserts; advance checkpoints post-commit.
- Track rows/errors/lag.
- Pause if source degrades.
- Re-run failed batches under control.

### D. Catch-Up/Reconciliation

- Continuously apply CDC.
- Monitor watermarks and log retention.
- Reconcile by partition/key/aggregate.
- Investigate mismatches and repair with audits.
- Compare shadow behaviors on identical inputs.
- Wait for soak window criteria to pass.

### E. Cutover

- Freeze risky schema/behavior changes.
- Drain source writes per policy.
- Wait for final CDC watermark.
- Verify reconciliation and invariants.
- Switch reads then writes via the gated state machine.
- Revoke old write paths.
- Monitor business/technical metrics.

### F. Stabilize/Retire

- Continue reconciliation.
- Monitor errors, latency, duplicates, and stale reads.
- Migrate consumers still reading old sources.
- Archive/retain old sources per policy.
- Delete old data only with approvals and restore evidence.
- Update runbooks and ownership.

## 33. Cutover Gates

| Gate | Illustrative condition | Evidence |
| --- | --- | --- |
| Backfill | All partitions completed | Checkpoints and batch manifests |
| CDC | Lag below threshold across soak window | Source/target positions |
| Data coverage | Key coverage meets targets | Reconciliation reports |
| Critical invariants | Zero severe mismatches | Business validation |
| Performance | Target meets SLOs | Load/canary metrics |
| Security | Permissions and tenant isolation tested | Audit/security checks |
| Rollback | Rollback/roll-forward paths rehearsed | Drill records |
| Ownership | Single write owner established | Authority/config/audits |
| Dependencies | Consumers, webhooks, jobs routed properly | Inventory and telemetry |
| Operations | On-call/runbooks/alerts ready | Readiness sign-offs |

Thresholds must be set by owners. Never declare "99.99% rows match" while ignoring severe payment mismatches.

## 34. Handling Discrepancies Post-Cutover

If divergence surfaces after target became source of truth:

1. Identify key/domain and source version.
2. Check whether target already received newer writes.
3. Never overwrite target from the old source.
4. Classify discrepancies and assess impact.
5. Determine authoritative records per current owner.
6. Generate idempotent correction commands/events.
7. Run checkpointed, audited repairs.
8. Re-verify invariants.
9. Record root cause and add regression tests.

Post-cutover, legacy data is usually a snapshot or historical record, no longer authoritative. Reconciliation must know repair direction based on current ownership.

## 35. Java Example: Version-Based Idempotent CDC Consumer

~~~java
public record OrderChange(
    String eventId,
    String orderId,
    long sourceVersion,
    String status
) {}

public interface ProcessedEventStore {
    boolean alreadyProcessed(String eventId);
    void markProcessed(String eventId);
}

public interface OrderTargetStore {
    void upsertIfNewer(
        String orderId,
        long sourceVersion,
        String status
    );
}

public final class OrderChangeHandler {
    private final ProcessedEventStore events;
    private final OrderTargetStore target;

    public OrderChangeHandler(
            ProcessedEventStore events,
            OrderTargetStore target
    ) {
        this.events = events;
        this.target = target;
    }

    public void handle(OrderChange change) {
        if (events.alreadyProcessed(change.eventId())) {
            return;
        }

        target.upsertIfNewer(
            change.orderId(),
            change.sourceVersion(),
            change.status()
        );

        events.markProcessed(change.eventId());
    }
}
~~~

This is an illustrative skeleton and does not guarantee atomicity between target upsert and processed-event recording. If the process crashes after upsert yet before `markProcessed`, the event replays. Versioned upserts remain safe if versions are sound; if mutations cause other side effects, use appropriate transactions/inbox/outbox.

In production:

- Combine deduplication and target mutations in one transaction if sharing a database.
- Across separate stores, use inbox/outbox, idempotent state transitions, and reconciliation.
- Duplicate event IDs with differing payloads indicate data corruption—do not silently ignore them.
- Guard ordering and `sourceVersion`.
- Quarantine poison messages.
- Commit offsets/checkpoints only after durable processing per contract.

## 36. Example Total-Amount Reconciliation

Suppose there are 100,000 orders. Report by currency:

| Currency | Source count | Target count | Source total | Target total | Variance |
| --- | ---: | ---: | ---: | ---: | ---: |
| VND | 80,000 | 80,000 | 120,000,000,000 | 120,000,000,000 | 0 |
| USD | 15,000 | 15,000 | 2,500,000 | 2,499,950 | -50 |
| JPY | 5,000 | 5,000 | 40,000,000 | 40,000,000 | 0 |

Illustrative figures. Counts match yet USD totals differ by 50 units; drill down by order/line to inspect rounding, discounts, currency scales, and refunds/cancellations. Never patch the discrepancy by updating aggregate totals; locate the exact records and rules responsible.

Reports should include counts by status/tenant/currency/date, distinct keys, null/invalid fields, duplicate IDs, orphan references, CDC watermarks, lag, severity, and owners.

## 37. Common Anti-Patterns

1. Copying entire tables at once during peak hours.
2. Enabling CDC only after backfill finishes, dropping changes in between.
3. Polling by `updated_at` without a tie-breaker.
4. Advancing checkpoints before target persists durably.
5. Non-idempotent CDC consumers.
6. Ignoring deletes/tombstones.
7. Allowing old snapshots to overwrite newer CDC events.
8. Failing to version transformations.
9. Mapping enums with a catch-all default that corrupts state.
10. Converting decimals to minor units by always multiplying by 100.
11. Dual-writing two repositories sequentially assuming atomicity.
12. Allowing shadow traffic to fire external side effects.
13. Comparing source and target at different snapshots.
14. Reconciling row counts alone.
15. Reporting match rates without severity classification.
16. Fixing discrepancies post-cutover by overwriting target from source.
17. Cutting over while CDC lag keeps growing.
18. Shifting reads/writes without defining ownership.
19. Rolling back the app while forgetting target accepted new data.
20. Letting the monolith keep write access after the new service takes over.
21. Forgetting jobs, webhooks, reports, and partner consumers.
22. Neglecting backfill impact on the source database.
23. Infinitely retrying poison records.
24. Logging PII/secrets in quarantine/logs.
25. Deleting the old database before retention/restore windows expire.
26. Skipping cutover/rollback drills on representative data.

## 38. Implementation Checklist

### Design and Ownership

- [ ] Owner assigned per domain/table/aggregate.
- [ ] Source of truth defined for every migration phase.
- [ ] Business invariants and mapping rules documented.
- [ ] Stable keys/ID mappings and tenant boundaries defined.
- [ ] Schemas/transforms versioned.
- [ ] Compatibility windows and deprecation plans defined.

### Backfill and CDC

- [ ] Snapshot and CDC start position explicitly correlated.
- [ ] Backfill uses keyset pagination/batching.
- [ ] Checkpoints advance only after target commits.
- [ ] Consumers are idempotent and handle out-of-order events.
- [ ] Deletes/tombstones and schema changes handled.
- [ ] Lag, backlogs, log retention, and poison events monitored on dashboards.
- [ ] Pause/resume/kill switch and quarantine implemented.

### Dual-Run and Reconciliation

- [ ] Shadow requests trigger zero side effects.
- [ ] Comparisons align on identical inputs/snapshots/watermarks.
- [ ] Count, key, field, aggregate, and invariant checks active.
- [ ] Discrepancies have severities/owners/actions.
- [ ] Checks go beyond row counts/global hashes.
- [ ] Cross-domain reconciliation exists for Order/Payment/Inventory.

### Cutover and Recovery

- [ ] Cutover gates and soak windows defined.
- [ ] Single clear write owner enforced.
- [ ] Old write paths revoked and verified.
- [ ] Rollback/roll-forward rehearsed after target took writes.
- [ ] Old sources retained until retention/restore sign-off.
- [ ] Audits, on-call coverage, and discrepancy runbooks ready.

## 39. Self-Check Questions

**1. How do backfill and CDC differ?**  
Backfill moves historical data; CDC captures changes after a log/transaction point so the target catches up to the source.

**2. Why link the snapshot to a CDC starting position?**  
To avoid dropping changes between the snapshot and capture start, and to avoid applying older events out of order.

**3. Why does backfill need idempotent upserts?**  
Batches can rerun after crashes; safe upserts prevent duplicates or state regression.

**4. Does dual-run require dual-write?**  
No. You can shadow the new implementation while keeping a single write owner.

**5. Why is dual-writing two databases not atomic?**  
One commit may succeed while the other fails or times out; no automatic shared transaction spans them.

**6. What problem does an outbox solve?**  
Committing business mutations and intent to publish events in the same source transaction; publishers retry and consumers deduplicate.

**7. Do matching row counts prove a migration is correct?**  
No. Field values, keys, aggregates, relationships, and business invariants can still be wrong.

**8. Why handle deletes/tombstones?**  
Handling only inserts/updates leaves deleted source records lingering in the target.

**9. Why can `updated_at` alone fail as a cursor?**  
Timestamps can collide, skew, or lack monotonicity; reliable tie-breakers/versions/transaction positions are needed.

**10. When is rolling back to the monolith dangerous?**  
When the target accepted new writes or schemas/states that legacy cannot represent or has not synced back.

**11. Why block side effects on shadow traffic?**  
Duplicate requests could charge money, send emails, or create orders twice.

**12. In which direction should post-cutover reconciliation repair data?**  
According to the domain's current source of truth, with classification, idempotency, checkpoints, and audits.

**13. Why reconcile money per currency?**  
Currencies differ in scales and rounding; summing across currencies or always multiplying by 100 introduces errors.

**14. Is zero CDC lag in metrics enough to cut over?**  
Not alone; verify concrete watermarks, backlogs/poison events, snapshot coverage, and business invariants.

**15. When can the old database be retired?**  
When zero consumers/write paths need it, retention/backup/legal requirements are satisfied, and rollback/recovery windows are approved closed.

## 40. References

- Martin Fowler — Strangler Fig Application: https://martinfowler.com/bliki/StranglerFigApplication.html
- Martin Fowler — Parallel Change: https://martinfowler.com/bliki/ParallelChange.html
- Debezium Documentation: https://debezium.io/documentation/
- Debezium — Outbox Event Router: https://debezium.io/documentation/reference/stable/transformations/outbox-event-router.html
- PostgreSQL — Logical Decoding: https://www.postgresql.org/docs/current/logicaldecoding.html
- PostgreSQL — WAL: https://www.postgresql.org/docs/current/wal.html
- AWS Prescriptive Guidance — Database migration strategies: https://docs.aws.amazon.com/prescriptive-guidance/latest/migration-databases/welcome.html
- AWS Prescriptive Guidance — CDC migration pattern: https://docs.aws.amazon.com/prescriptive-guidance/latest/patterns/migrate-data-by-using-change-data-capture.html
- Google Cloud — Database migration concepts: https://cloud.google.com/architecture/database-migration-concepts-principles
- Microsoft — Data architecture guide: https://learn.microsoft.com/en-us/azure/architecture/data-guide/
- Apache Kafka — Documentation: https://kafka.apache.org/documentation/
- OpenTelemetry — Observability concepts: https://opentelemetry.io/docs/concepts/

**Key takeaway:** Safe data migration requires a **clear authoritative source per phase**, watermarked snapshots and CDC, idempotent backfills, side-effect-free dual-runs, reconciliation of both data and business invariants, and rehearsed cutovers/rollbacks. Only once the target catches up, critical discrepancies are resolved, and old write paths are locked down should the migration be considered complete.

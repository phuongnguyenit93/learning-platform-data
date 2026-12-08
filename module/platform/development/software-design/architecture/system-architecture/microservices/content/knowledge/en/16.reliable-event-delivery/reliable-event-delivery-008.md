# Cleaning Up Outbox and Inbox Data While Preserving Reprocessing Capability

## 1. Context: Event Delivery Data Cannot Be Kept Forever, Yet Deleting Too Early Breaks Correctness

In a microservices architecture, a service writes business changes to its database and publishes events to other services. The **transactional outbox** and **inbox/idempotent consumer** pair is a standard way to reduce lost messages and duplicate processing during network failures or process restarts.

Example:

    Order Service                       Broker                 Analytics
    ------------------------------      -----------------      ----------------
    DB transaction:
      update Order=CONFIRMED
      insert Outbox(OrderConfirmed)
                |
                v
    Outbox Publisher --publish/ACK-----> topic -------------> Consumer
            |                                               DB transaction:
            |                                                 update projection
            +--mark published                                 insert Inbox(eventId)
                                                               commit
                                                               |
                                                               v
                                                             ACK offset

A week later, the outbox table holds millions of sent rows; Analytics' inbox table holds hundreds of millions of `eventId`s. Operations wants to purge rows to reduce storage costs, index bloat, backup durations, and query slowness.

However:
- An outbox record not yet confirmed by the broker may be **the sole record** holding the obligation to emit the event after the business transaction.
- A published event may need **replay/backfill** to recover consumers, rebuild projections, or investigate incidents.
- A consumer-processed event may reappear due to retries, broker redeliveries, backup restores, DLQ replays, or manual re-drives.
- Deleting inbox markers too early lets an old event be treated as new and trigger duplicate side effects.
- Deleting source events without meaningful archives/snapshots leaves the system unable to rebuild state.

Therefore, **data cleanup is not merely a `DELETE` statement by `created_at`**. It is a decision touching processing proof, replay horizons, deduplication scope, recovery policies, personal data, and operational accountability.

### Learning Objectives

After this lesson, you will be able to:
1. Distinguish the roles and lifecycles of outboxes, inboxes, broker logs, DLQs, snapshots, checkpoints, and audit logs.
2. Identify conditions under which each record type can safely be deleted or archived without losing publish/processing obligations.
3. Design **retention windows** aligned with duplicate reappearance horizons and recovery requirements.
4. Protect idempotency when purging inboxes or replaying historical events.
5. Establish safe archiving, partitioning, batch cleanup, and monitoring procedures.
6. Organize replay/backfill flows supporting crash recovery, versioning, ordering, and historical data.
7. Handle edge cases like consumers down for weeks, poison messages, late-arriving events, database restores, and sensitive-data deletion requests.
8. Build fault-testing strategies, ADRs, and runbooks so cleanup remains auditable and recoverable.

---

## 2. Distinguishing Stores Commonly Lumped Together as "Event Tables"

Never build one cron job deleting from every table named `event` or `message`. Each store serves a distinct purpose.

| Component | Purpose | When is a record safe to delete? |
|---|---|---|
| **Outbox** | Durably persist publish intent with business transaction | After verified publish proof per contract, and no longer needed for policy-backed replay/audit |
| **Inbox / processed-event ledger** | Record processed messages to prevent duplicate consumer effects | When all reappearance paths fall outside supported scope or alternative deduplication guards exist |
| **Broker topic/log** | Transport and retain messages per broker retention | Per broker policies and committed replay horizons; does not simply mirror outbox cleanup |
| **DLQ/quarantine** | Hold failed messages for investigation or replay | After resolution, archival, or expiry per incident procedure |
| **Consumer offset/checkpoint** | Track read progress per partition/stream | Modified only when it will not skip messages still needing processing |
| **Projection/read model** | Store query-optimized state derived from events | Per read-model lifecycle and rebuild capability |
| **Event archive** | Retain history for replay, audit, or reconciliation | Per recovery commitments, security, and retention schedules |
| **Business audit/ledger** | Legal or transactional proof | Per dedicated data policies; never equated with outbox/inbox |

An outbox is not automatically a complete event store. If the system promises rebuilds going back years, design an explicit historical source: a true event store, meaningful archives, snapshots + deltas, or an authoritative snapshot API.

An inbox is not a business source of truth. It typically records only "event X was processed for a specific purpose" to prevent unintended reprocessing.

### 2.1. Why Looking Only at `SENT` Status Is Insufficient

An outbox record marked `SENT` could mean:
- Publisher invoked the send API.
- Broker confirmed durable persistence per settings.
- A relay merely buffered the message.
- An operator manually marked it skipped after an incident.

These meanings are not equivalent. Cleanup contracts must define **acceptable confirmation proof**, e.g., broker publish ACK under proper settings, while noting broker ACKs **do not prove all consumers finished processing**.

### 2.2. Inbox Deduplication Also Has Scope

A processed-event marker may apply per:
- Consumer group.
- Business handler.
- Projection version.
- Tenant.
- Side-effect type.

If two independent handlers read the same `eventId`, they must never share one marker such that Handler A completing causes Handler B to skip. Deduplication keys must reflect the actual processing scope.

---

## 3. What Does Transactional Outbox Guarantee?

Inside a local transaction:

~~~sql
BEGIN;

UPDATE orders
SET status = 'CONFIRMED',
    version = version + 1
WHERE tenant_id = :tenantId
  AND order_id = :orderId
  AND status = 'PENDING_PAYMENT'
  AND version = :expectedVersion;

-- Proceed only if the Order transition succeeded.
INSERT INTO outbox (
    event_id,
    aggregate_id,
    aggregate_version,
    event_type,
    payload,
    publish_status,
    created_at
) VALUES (
    :eventId,
    :orderId,
    :aggregateVersion,
    'OrderConfirmed',
    :payload,
    'NEW',
    CURRENT_TIMESTAMP
);

COMMIT;
~~~

When the Order update and outbox insert share the same proper transaction, committing the business change durably records the publish intent. If the database rolls back, the outbox row never takes effect.

The publisher reads records, sends to the broker, and records publish proof. Because sending to the broker and updating the DB lack an automatic atomic transaction, this scenario must always be considered:

    Publisher sends Event E successfully
    Broker confirms E
    Publisher crashes before writing SENT to outbox
    Publisher restarts, sees E still NEW
    Publisher sends E again

That is why **at-least-once publication + idempotent consumption** is the norm. Deleting the outbox row before publish confirmation can lose events; keeping and retrying can create duplicates. Deduplication is part of the contract.

### 3.1. Outbox Does Not Create System-Wide Exactly-Once

Even when publishers and brokers use certain transaction features, consumer or external side effects can cross those boundaries. "Message sent once" does not mean an email, payment charge, or shipment executed strictly once externally.

Safety must be built end-to-end:
- Stable event IDs unchanged across retries.
- Consumer deduplication or business idempotency.
- Conditional state transitions.
- Local transactions at authoritative owners.
- Reconciliation for out-of-transaction effects.

### 3.2. Do Not Mint a New Event When Merely Retrying Publish

If outbox `eventId=evt-123` is re-sent because an ACK was lost, it must remain recognizable as **the same event**, never generating a new `eventId` just because the publisher made a second API call.

A new event version is valid only when representing a new business fact or an explicit contract amendment, not a transport retry.

---

## 4. What Does Inbox Guarantee and Where Are Its Limits?

Suppose Analytics receives `OrderConfirmed` from the broker. The consumer updates a projection and records the processed marker.

A pattern:

~~~text
receive message(eventId=evt-123)
  begin local DB transaction
    try INSERT processed_event(eventId, handlerScope)
    if unique conflict:
        commit/rollback according to implementation
        ACK without business side effect
        return
    validate event and aggregate version
    apply projection changes
  commit
  ACK broker offset/message
~~~

The processed-event marker and local side effect must be written in **the same transaction** whenever possible. Unique constraints on the deduplication key protect against two workers handling the same event simultaneously.

If the consumer commits the DB and crashes before ACKing the broker, the broker redelivers. Inbox detects `eventId` was already applied, skips the effect, and ACKs.

If the consumer ACKs before committing the DB and crashes, the message may be treated as handled without updating data. Therefore, establish the right commit ordering and at-least-once handling.

### 4.1. An Inbox Marker Is an Assertion Scoped to a Handler Version

An event might have been processed by Handler V1, yet Handler V2 needs to re-apply it to build a new projection. Avoid a global "`evt-123` processed" marker that blocks all future versions.

Deduplication keys can include:

    (consumer_name, handler_or_projection_version, event_id)

or a contract-defined namespace/job ID. Scope by the nature of the side effect, not merely a Java class name.

### 4.2. Inbox Cleanup Can Undermine Deduplication Safety

Suppose marker `evt-123` is purged after 7 days. On day 30, an operator replays old DLQ events; the consumer treats `evt-123` as brand new and triggers shipment creation again.

If markers are purged, at least one of these must hold:
- No supported path can deliver `evt-123` to the same handler again.
- Or the handler enforces **business idempotency** more durable than the marker, e.g., unique `shipment(orderId, shipmentType)`, so effects never duplicate.
- Or replay runs in a deliberately isolated namespace/mode suppressing side effects.
- Or deduplication data is restored from an archive prior to replay.

Do not treat broker retention as the sole boundary on an old message reappearing.

---

## 5. Mapping Every Path Through Which Messages Can Reappear

Before setting retention, list every source that can re-deliver the same `eventId`:

1. Publisher retries after lost broker ACK.
2. Broker redelivers when consumer fails to ACK or crashes.
3. Consumer restarts with an older offset/checkpoint.
4. New consumer group reads retained broker history.
5. DLQ manually reprocessed after schema fixes.
6. Operator re-drives messages from quarantine or backups.
7. Topic restored from backup.
8. Event archive replayed to rebuild a projection.
9. Data migration replays historical messages.
10. Client/service resends a command causing the same business effect.
11. Reconciliation job re-emits events to sync data.
12. Bridge or connector runs its own retry logic.
13. Another region's service recovers after a prolonged partition.
14. Selective replay by tenant/`orderId` to repair lost data.

**Every path needs an owner, purpose, and maximum horizon—or safety mechanisms outlasting any horizon.** If the organization permits unbounded replays, deleting deduplication markers after a finite TTL is safe only when business idempotency guards side effects or replays stay isolated from side effects.

### 5.1. "Past Topic Retention" Is Not Enough

A topic keeping messages for 7 days does not mean an event cannot reappear on day 90. DLQs may retain longer; archives last years; backups or admin scripts can re-drive old events.

If inbox TTL is 7 days just because topic retention is 7 days, verify **no out-of-broker path** can re-feed events into that handler, or enforce business-level deduplication.

### 5.2. "Processed" Must Bind to the Side-Effect Type

For read projections:
- Rebuilding from scratch can intentionally re-apply all events into a new database.
- State reconstructs from historical data; duplicates within one rebuild must be blocked, without letting old projection markers silence the new consumer.

For external side effects:
- Sending emails, charging payments, booking shipments, or granting permissions may be unsafe if replay re-triggers them.
- Separate **projection replay** from **business action replay**.

This is a critical distinction when designing reprocessing capability.

---

## 6. Designing Retention Policies from Recovery Requirements

Retention policies should never be just "keep 30 days for disk space." Determine:

- **Re-send horizon:** What is the maximum publisher retry duration?
- **Consumer lag:** How long can a consumer stay offline before losing broker read access?
- **DLQ horizon:** How long are failed messages kept for investigation/re-drive?
- **Replay window:** From how far back does operations promise rebuilds?
- **Backup/restore:** How many days back can old checkpoints be restored?
- **Incident recovery lag:** How long can detecting and fixing major bugs take?
- **Personal data:** Are there storage limits or erasure obligations under applicable policy?
- **Business idempotency:** Do unique business states protect effects after markers are purged?

A conservative rule of thumb:

    dedupe_retention >= largest_supported_duplicate_arrival_horizon
                        + operational_safety_margin

Here the duplicate arrival horizon extends beyond topic retention alone. If indefinite manual archive replays exist, "keep markers forever" may not be optimal; shift to unique business keys or isolated replay modes to balance cost and side-effect safety.

### 6.1. Window Calculation Example

Suppose a system commits to:
- Broker log kept 7 days.
- DLQ reprocessable for 30 days.
- Backups can restore checkpoints up to 14 days old.
- Incident investigations may require replays within 45 days.
- Operational safety margin of 15 days.

Without alternative deduplication, a 7-day inbox retention is inadequate. A policy might keep markers at least past the 45-day window plus the 15-day margin—**if** all replay paths align and that truly bounds the horizon.

The 60-day number merely illustrates the method. Do not apply it blindly to production, and do not assume taking a simple maximum suffices for every long-lived side effect.

### 6.2. Scoping Retention Policies

An organization may set separate policies for:
- Order lifecycle events.
- Payment/ledger events.
- Audit/security events.
- Email/notification delivery markers.
- Analytics projections.
- Customer deletion/tombstone events.

Do not force every data class onto one TTL when recovery value and data obligations differ. A payment processing inbox needs much more durable business idempotency than deduplication for a rebuildable analytics dashboard.

---

## 7. Conditions for Safe Outbox Cleanup

An outbox record can progress through:

    NEW
      |
      v
    CLAIMED / IN_FLIGHT
      |
      | broker confirm
      v
    PUBLISHED
      |
      | active direct-use window ended
      v
    ARCHIVED / CLEANUP_ELIGIBLE
      |
      v
    PURGED

There may also be `FAILED`, `RETRY_SCHEDULED`, or `DEAD_LETTER`/`OPERATOR_REVIEW`. Exact names vary; clear semantics are what matter.

**Consider deleting outbox rows only after satisfying publish-contract proof**, for instance:
1. Event belongs to a committed business transaction.
2. Broker confirmed receipt at the required durability level.
3. Publish proof is recorded and past required retention.
4. No process still holds a claim or needs retries.
5. If out-of-broker replay is required, a valid archive/event store/snapshot source exists.
6. Audit, retention, privacy, and reconciliation rules permit deletion.

### 7.1. Never Delete `NEW`/`PENDING`/`RETRY` Just for Being Old

A `NEW` outbox row from 30 days ago might represent an un-sent obligation caused by a broken publisher. Deleting it via `older_than_30_days` loses the event.

Overdue records should:
- Escalate alert severity.
- Trigger publisher/lease/serialization investigation.
- Move into quarantine preserving content if truly unpublishable.
- Or be explicitly skipped by an operator under an audited workflow with business justification.

Never equate "old" with "finished."

### 7.2. Broker ACK Differs from Consumer ACK

Once Kafka/broker confirms persistence, the outbox has **handed off to the broker** per contract. That does not prove Analytics, Notification, or Shipping processed it. If tracking consumer completion is required, build a separate model: business acknowledgments, workflow state, consumer lag/checkpoints, or dedicated audits.

Do not default to "wait until every consumer finishes" before cleaning up the outbox; that can become impossible as new consumers appear. When truly needed, define a fixed mandatory consumer set and explicit completion protocol.

### 7.3. When the Outbox Double-Serves as a Replay Log

Some teams treat the outbox as an improvised event archive. Deleting published records destroys replay capability once the broker also expires retention. Decide clearly:
- Archive before purging.
- Maintain a dedicated event store.
- Maintain reliable snapshots plus checkpointed deltas.
- Or explicitly bound replay to a finite window.

Never write "can replay any time" in a README if architecture deletes both broker logs and outboxes.

---

## 8. Conditions for Safe Inbox Cleanup

An inbox marker commonly includes:

    consumer_scope
    event_id
    aggregate_id
    processed_at
    handler_version
    status
    optional_source_partition
    optional_source_offset

Not every design needs all columns. Unique keys must capture the true deduplication scope.

Checks before cleanup:
1. Confirm the processed marker belongs to a **committed transaction** alongside local side effects, not `PENDING`/`FAILED`.
2. Determine how long the message could reappear.
3. Evaluate backup/DLQ/archive restores beyond TTL.
4. Verify which business constraints still block duplicate effects once markers vanish.
5. Distinguish projection-rebuilding replays from replays hitting external systems.
6. Ensure cleanup skips markers needed by active reprocessing jobs/consumers.
7. Monitor post-cleanup metrics and maintain a runbook if old events resurface.

### 8.1. Do Not Rely Solely on `processed_at`

An event processed a year ago could be re-driven today. If contracts allow historical replays, marker age does not prove the event cannot reappear.

Instead of pure TTLs:
- Enforce logical domain deduplication, e.g., unique `order_id` on initial shipments.
- Isolate projection replays into separate databases/namespaces.
- Keep markers in archives capable of fast restore.
- Establish a governed, scoped **replay watermark**.
- Assign new generation IDs for controlled rebuilds.
- Suppress non-idempotent side effects during replays.

### 8.2. Do Not Treat "Highest Consumer Offset" as Proof All Prior Events Finished

With parallel consumer processing:
- Offsets 100 and 102 finished.
- Offset 101 is still running or failed.
- Committing offset 103 and cleaning up 101's state risks losing unfinished work.

Checkpoints must represent a **contiguous safely processed prefix** per partition, not simply the highest offset seen. Systems with reordering/parallelism must track outstanding offsets or enforce contiguous ACK/checkpointing.

### 8.3. Handler A's Markers Must Not Be Deleted Because Handler B Finished

If one topic feeds multiple consumers:
- `InvoiceProjection`: builds read models.
- `FraudRules`: emits alerts.
- `Notification`: sends emails.

Retention horizons, side effects, and replayability differ across all three. Cleanup needs per-consumer policies and namespaces; never share one `processed_event` table lacking `consumerScope`.

---

## 9. Partitioned Cleanup Instead of Unbounded Full-Table Scans/Deletes

On large tables, `DELETE`ing millions of rows in one transaction can:
- Hold locks and trigger contention.
- Cause huge WAL/binlog/replication lag.
- Worsen bloat, slowing indexes and autovacuum.
- Degrade backups, publisher/consumer queries, and app latency.
- Fill transaction logs or cause disk outages.

Techniques:
- **Bounded-size Batch `DELETE`s.**
- **Time-based partitioning** where queries and retention align.
- **Indexes** on `status`, `created_at`/`published_at`, or `retention_expires_at` to select candidates efficiently.
- **Pause/resume and rate limiting** tied to system load.
- **Archive then purge** when history must be kept.
- **Limit transaction duration** and watch replication lag.
- **Test on production-like data** before scheduling.

### 9.1. Illustrative PostgreSQL Batch Cleanup

Suppose the outbox tracks `published_at` updated only after publish confirmation:

~~~sql
WITH candidates AS (
    SELECT event_id
    FROM outbox
    WHERE publish_status = 'PUBLISHED'
      AND published_at < :safeCutoff
      AND archived = TRUE
    ORDER BY published_at, event_id
    LIMIT :batchSize
    FOR UPDATE SKIP LOCKED
)
DELETE FROM outbox o
USING candidates c
WHERE o.event_id = c.event_id
RETURNING o.event_id;
~~~

This is an illustrative pattern, not copy-pasteable across every schema. `archived` must reflect verified archive upload, not a boolean flipped before upload succeeds. If no archival is used, omit `archived = TRUE` while documenting an explicit replay horizon decision.

Mandatory points:
- Delete only `PUBLISHED` per reliable semantics.
- Small batches, commit per batch.
- Indexes tailored to the selection predicate.
- Throttling and circuit-breaker stop thresholds.
- Exclude records with active leases/claims if the state model allows them.
- Never `DELETE` on timestamp alone while ignoring status.
- Monitor deleted row counts and oldest unpublished event age.

### 9.2. Illustrative Inbox Cleanup

~~~sql
WITH candidates AS (
    SELECT consumer_scope, event_id
    FROM processed_event
    WHERE status = 'PROCESSED'
      AND processed_at < :safeCutoff
      AND replay_generation = :closedGeneration
    ORDER BY processed_at
    LIMIT :batchSize
    FOR UPDATE SKIP LOCKED
)
DELETE FROM processed_event p
USING candidates c
WHERE p.consumer_scope = c.consumer_scope
  AND p.event_id = c.event_id;
~~~

The `closedGeneration` condition is valid only if the system **genuinely manages generations/replay scopes**. Never add a dummy field or label rows `old` just to allow deletion while another consumer/replay still relies on those markers.

If you cannot prove a safe deduplication window, prefer keeping markers or redesigning business idempotency before purging.

### 9.3. Partition Drops

For time-partitioned data, dropping an old partition costs far less than bulk `DELETE`s. Yet dropping is hard to undo, requiring:
- Clean partition boundaries.
- Every record in the partition is safe—zero `NEW`/`IN_FLIGHT` rows left.
- Archives/snapshots verified if needed.
- No active queries or locks depending on that partition.
- Controlled schedules and dry-runs.
- Backups/restores or formal approval procedures.

A partition keyed by `created_at` can hold both `PUBLISHED` rows and old stuck `NEW` rows. **Never drop a whole partition merely because most records are published.** Partition by lifecycle/status as well, or safely migrate unresolved rows to an active partition before dropping.

---

## 10. Archiving: Preserving Replay Without Bloating the Hot Database

A system can separate storage:
- Pending events in a hot outbox table.
- Recently published records kept briefly for reconciliation.
- Historical event payloads in object storage or a dedicated event store.
- Metadata indexes enabling lookup by `eventId`, `aggregateId`, tenant, time range, and schema version.

Flow:

    Outbox PUBLISHED
          |
          +----> Archive writer
                    |
                    +-- write immutable segment
                    +-- checksum / manifest
                    +-- verify readable and complete
                    +-- mark archived
          |
          +----> Cleanup worker
                    |
                    +-- select safe records
                    +-- purge hot copies

### 10.1. Never Mark Archived Before Durability

Broken workflow:

    mark archived = TRUE
    upload object
    process crashes during upload
    cleanup deletes row

Data can vanish from both DB and archive.

Safer workflow:
1. Write archive segment to durable storage.
2. Verify checksum, record count, range, and schema metadata.
3. Commit manifest/archive pointer.
4. Mark corresponding records archived using a retryable protocol.
5. Cleanup selects only records with verified archive proof alongside publish/retention rules.

If archive upload succeeds yet marking DB fails, retries can duplicate archive data. Design idempotent archiving, deterministic segment/manifest naming, or deduplication rules.

### 10.2. Manifests Must Suffice for Recovery

An archive manifest can record:
- Archive batch ID.
- Source service/topic/event type.
- Start/end timestamps or partition/offset ranges.
- First/last `eventId` if helpful.
- Record count and checksum.
- Serialization/schema version.
- Compression/encryption format.
- Object location and retention class.
- Verification status.
- Archive timestamp and owner.
- Tooling version used to write/read.

You cannot dump an opaque gzip file and promise "all events are replayable." You must know which events live in which files, verify completeness, and ensure readers can decode them after schemas evolve.

### 10.3. Test Recovery Periodically

An archive has value only when restores actually work:
- Pick an old date range.
- Read manifests and verify checksums.
- Deserialize using matching schemas/upcasters.
- Rebuild into an isolated environment.
- Compare record counts, versions, and outcomes against authoritative sources.
- Measure restore duration and cost.
- Surface archive corruption or missing encryption keys early.

Never wait for the first major outage to test restoring.

---

## 11. Snapshots and Event Replay: Two Complementary Recovery Options

If retaining every integration event is too costly, a projection can be built from a **snapshot + subsequent events**.

Example:

    Snapshot OrderSummary at sourceVersion=500
       |
       +-- OrderUpdated v501
       +-- OrderUpdated v502
       +-- PaymentCaptured v... (projection-specific source)
       +-- ShipmentStatus v...
       |
       v
    New OrderSummary projection

For correctness, determine:
- Exactly which source point does the snapshot reflect?
- Is the delta stream after that point complete and properly ordered?
- Do multiple sources maintain independent checkpoints?
- Was any state produced by direct commands lacking log events?
- Can historical snapshot/contract schemas still be parsed after migrations?
- Which business side effects must be **disabled** during rebuild?

### 11.1. Do Not Assume Integration Events Suffice to Rebuild Full State

An `OrderConfirmed` event might carry only `orderId` and timestamp—not shipping addresses, line-item prices, or full edit history. If those fields were never emitted in integration events, that log alone cannot reconstruct every projection.

Options:
- Event sourcing with a complete domain event store.
- Authoritative snapshots paired with contracted deltas.
- Bulk export/backfill APIs from the data owner.
- Properly scoped and secured data CDC.
- Coordinated multi-source reconstruction.

Describe **real rebuild capability**, rather than assuming having a Kafka topic implies full rebuildability.

### 11.2. Multi-Source Checkpoints

A projection joining Order and Payment lacks a single system-wide offset. Persist checkpoints across:
- Order topic/partition.
- Payment topic/partition.
- Snapshot version/epoch per source.
- Event schema/handler version.

Consistent reconstruction requires understanding time correlation or convergence rules across sources. Taking an Order snapshot at T1 and Payment at T2 may temporarily reflect an intermediate state, which can remain valid if the projection has clear reconciliation and source authority rules.

---

## 12. Safe Replay: Define What "Reprocess" Means

Saying "replay events" can mean at least four distinct actions:
1. **Re-drive delivery:** Re-send messages because a consumer never processed them.
2. **Rebuild projection:** Re-read history to populate a new read model.
3. **Reprocess business command:** Re-execute a business effect.
4. **Audit/inspection:** Re-read purely for analysis with zero side effects.

These carry very different risks. Runbooks must state explicit purpose and boundaries—never expose a single "Replay All" button covering every handler.

### 12.1. Rebuilding Projections in an Isolated Environment

Illustrative procedure:
1. Provision a new projection database or namespace.
2. Assign a `replayJobId`/generation.
3. Load a verified snapshot if needed.
4. Read event archive/broker from checkpoint.
5. Deserialize and upcast schemas cleanly.
6. Apply idempotently with version guards.
7. Reconcile outcomes against the authoritative source.
8. Cut read traffic over to the new projection under controls.
9. Preserve rollback and audit trails.
10. Clean up the old projection per its retention policy.

Never rebuild by wiping the production projection and re-running without knowing completion times or recovery paths. Blue-green projections avoid downtime.

### 12.2. Re-Driving Consumers with Side Effects

Before replaying an event to Notification or Payment adapters:
- Check which effects the event may already have triggered.
- Identify the business idempotency key.
- Query the authoritative source or ledger before retrying.
- Check whether inbox markers are still within retention or purged.
- Throttle replay rate, tenant scope, and event range.
- Run dry-run/sandbox checks where helpful.
- Audit the operator and justification.
- Monitor results and halt immediately if unexpected duplicates appear.

An `OrderConfirmed` message may need to rebuild analytics, yet **must not** automatically re-send confirmation emails years later.

### 12.3. Replay Namespaces and Generations

When building a new projection, assign:

    consumerScope = order-summary-v2
    replayGeneration = rebuild-2026-11
    eventId = evt-123

The new projection's inbox records processing within that generation, unblocked by projection v1's markers. Meanwhile, real email delivery continues using the email intent's idempotency key rather than creating new generations to bypass deduplication.

---

## 13. Preserving Ordering and Checkpoints During Replay

With partitioned brokers, ordering is typically promised within a partition/stream per protocol. Never assume global ordering across all topics or partitions.

### 13.1. Contiguous Watermarks

Suppose a consumer processes offsets in parallel:

    100 -> DONE
    101 -> IN_PROGRESS
    102 -> DONE
    103 -> DONE

Never treat completion watermark as 103 if doing so skips 101. A safe contiguous watermark can only advance to 100 (or the next offset per broker convention) until 101 completes.

Establish:
- Does the watermark mean "last processed" or "next to read"?
- Is it tracked per partition or per aggregate?
- How are in-flight and out-of-order completions handled?
- Do consumer offsets commit before or after local transactions?
- How does crash recovery behave at every boundary?

### 13.2. Aggregate Versions

A projection receives:

    ProductUpdated(product=7, version=12)
    ProductUpdated(product=7, version=10)

If events carry full state, a version guard prevents regression:

~~~sql
UPDATE product_projection
SET title = :title,
    source_version = :version
WHERE product_id = :id
  AND source_version < :version;
~~~

However, if events are deltas (e.g., `QuantityAdded +5`), skipping version 11 corrupts totals. Ensure all deltas apply or rebuild from an appropriate snapshot/version.

### 13.3. Do Not Use Receipt Timestamps for Ordering

Archive replays change receipt order, delivery timing, and new offsets. A new consumer's `receivedAt` proves nothing about business order. Rely on authoritative sequences/versions per contract, or design order-independent convergence where possible.

### 13.4. Tombstones and Delete Events

If `CustomerDeleted(version=15)` was applied and `CustomerUpdated(version=14)` is replayed later, the projection must not resurrect the deleted customer. Tombstones/versions and data-erasure policies must stay enforced even after old hot inbox markers have been cleaned up.

Deduplication by `eventId` is not enough; **domain transition validity** is also required.

---

## 14. Schema Evolution: Historical Data Must Remain Readable

An often overlooked issue: retaining raw payload bytes for 5 years does not mean newer code can decode them.

Examples:
- Event v1 stored `amount` in major currency units.
- Event v2 used `amountMinor` and `currency`.
- Event v3 split payment state into authorized/captured.
- Current consumers understand only v3.

Replaying v1 directly through v3 logic can miscalculate money or corrupt state even when JSON parses cleanly.

### 14.1. Upcasters / Transformers

Pipeline:

    Read archived record
         |
         v
    Identify event type + schemaVersion
         |
         v
    Decode with writer schema
         |
         v
    Upcast/transform into canonical replay model
         |
         v
    Validate semantics and version
         |
         v
    Apply to projection

Test upcasters against real historical samples, not just happy paths. If a field did not exist in v1, define deterministic derivation rules or mark unknown rather than fabricating groundless values.

### 14.2. Preserve Schema Registry Artifacts

If archived events reference schema IDs, ensure registry/schema artifacts remain retrievable throughout the committed replay horizon. Deleting old schemas before purging dependent events renders archives unreadable.

### 14.3. Semantic Compatibility Within Contracts

A schema checker may approve adding an optional field as structurally compatible without catching semantic breaks. Changing `STATUS_SUCCESS` from "funds captured" to "request received" silently breaks replays even with an unchanged schema.

Version **semantics** as well—especially money, units, state machines, and effective timestamps.

---

## 15. Reconciling When Event Delivery Data Is Lost or Purged

Even outbox-backed architectures need reconciliation:
- Publisher outages outlasting broker retention.
- Schema bugs causing consumers to drop/skip events.
- Messages stranded unhandled in DLQs.
- Corrupted archive segments.
- Snapshots missing fields needed for rebuild.
- Consumer checkpoints skipping unprocessed messages due to bugs.

Reconciliation does not always require replaying original bytes if an authoritative API/source can issue accurate snapshots.

### 15.1. `OrderSummary` Reconciliation Example

1. Analytics detects `Order=CONFIRMED` at source while projection shows `PENDING`.
2. Fetch `orderId`/`sourceVersion` from Order via authorized API.
3. Compare `sourceVersion` with `projectionVersion`.
4. If the projection simply lags, prefer catching up from the event stream.
5. If events are permanently missing, backfill state from source per contract.
6. Record the repair operation and evidence rather than masquerading a snapshot repair as an original historical event.
7. Track repaired record counts and missing-event root causes.

### 15.2. Hard Invariants Do Not Depend on Analytics Replays

If Inventory granted two reservations for the same seat, rebuilding projections does not fix the source error. Enforce constraints/atomic decisions at the owner first, then let events/reconciliation converge replicas.

### 15.3. Do Not Re-Emit New Events Under Old `eventId`s with Changed Meaning

A reconciliation job can emit `SnapshotReconciled` or `ProductStateRebuilt` with a new `eventId` and explicit contract. Never forge historical events with old timestamps/IDs when contents are derived from current state. Audits must distinguish historical events from repair events.

---

## 16. Risks of Purging Inbox Data in Services with External Side Effects

Consider Notification sending email upon `OrderConfirmed`:

    consumer receives evt-123
    email sent successfully
    inbox marker persisted
    ACK

If the consumer sends the email and crashes before committing the marker, redelivery can send the email again. A database transaction cannot roll back an already-sent email.

Better designs need a **business operation ID** and queryable delivery state:
- `notificationIntentId = order-confirmation:ord-123`.
- Unique constraint per notification type/target/tenant.
- Persist intent in a local transaction first.
- Worker sends email via provider with idempotency where supported.
- Store provider message ID and result.
- Reconcile unknown outcomes.
- Never rely solely on an `eventId` inbox to guard all external effects.

### 16.1. Dedupe Markers Can Act as a Cache for More Durable Invariants

If only one shipment may be created per order fulfillment key, a unique constraint on that business key can endure long-term. When inbox markers expire, redelivery still cannot create a second shipment.

For effects **lacking lookup or idempotency APIs**, retain markers/ledgers longer, restrict replays, or document approved operational risk policies. No single "purge inbox after N days" fits all providers.

### 16.2. Do Not Delete Business Records Just to Free Inbox Space

Inboxes hold deduplication metadata; payment ledgers hold financial truth. Cleaning up an inbox must never accidentally wipe ledgers or payment idempotency records still needed to stop double charges/refunds.

Each data class needs its own retention policy and approving owner.

---

## 17. DLQs, Poison Messages, and Cleanup

A message can fail processing due to:
- Incompatible schema.
- Invalid business data.
- Consumer bugs.
- Prolonged dependency outages.
- Messages exceeding resource limits.
- Missing decryption permissions or keys.
- An event schema deleted from the registry.

Moving to a DLQ/quarantine unblocks healthy traffic, yet **DLQs are not places to forget data**.

### 17.1. DLQ Handling Conditions

Each record should carry:
- Original `eventId` and source coordinates.
- Classified failure reason.
- Attempt count and latest timestamp.
- Schema/version and handler.
- Tenant/scope if applicable.
- Investigation or re-drive state.
- Owner and resolution deadline.
- Link to runbook/case.

Records must not silently expire if they represent unreflected financial transactions. For optional data eligible to drop per policy, log the decision and audit trail.

### 17.2. Dedupe Retention Must Account for DLQs

If DLQs retain for 60 days while inboxes purge markers after 7 days, re-driving an event that already ran an early side effect before failing later can duplicate that earlier effect.

Therefore:
- Assess which side effects ran prior to failure.
- Track per-step progress in an operation ledger for multi-step handlers.
- Reuse the same idempotency keys on re-drive.
- Or keep markers long enough to span DLQ and recovery windows.

### 17.3. Do Not Mix Poison Messages and Retryable Failures

An unparseable schema will not fix itself after 1,000 retries. A database outage can recover. Policies must separate them to prevent retry storms while preserving diagnosability.

Cleanup runs only once a message has a terminal contract decision or is archived traceably.

---

## 18. A Reference Data Model

### 18.1. Outbox

~~~sql
CREATE TABLE outbox (
    event_id           VARCHAR(128) PRIMARY KEY,
    aggregate_id       VARCHAR(128) NOT NULL,
    aggregate_version  BIGINT NOT NULL,
    event_type         VARCHAR(128) NOT NULL,
    schema_version     INTEGER NOT NULL,
    payload            TEXT NOT NULL,
    publish_status     VARCHAR(32) NOT NULL,
    created_at         TIMESTAMP NOT NULL,
    published_at       TIMESTAMP NULL,
    next_attempt_at    TIMESTAMP NULL,
    attempt_count      INTEGER NOT NULL DEFAULT 0,
    lease_owner        VARCHAR(128) NULL,
    lease_until        TIMESTAMP NULL,
    archived_at        TIMESTAMP NULL
);
~~~

Illustrative schema. Production requires matching timestamp types, indexes, tenant scoping, durability, constraints, partitioning, payload formatting/encryption, and clock conventions.

### 18.2. Inbox

~~~sql
CREATE TABLE processed_event (
    consumer_scope     VARCHAR(128) NOT NULL,
    event_id           VARCHAR(128) NOT NULL,
    handler_generation VARCHAR(128) NOT NULL,
    processed_at       TIMESTAMP NOT NULL,
    source_partition   INTEGER NULL,
    source_offset      BIGINT NULL,
    PRIMARY KEY (consumer_scope, handler_generation, event_id)
);
~~~

Choose `generation` based on business semantics. If a handler triggers business side effects, bumping `generation` must never automatically authorize repeating the same effects.

### 18.3. Archive Manifest

~~~sql
CREATE TABLE event_archive_manifest (
    archive_id       VARCHAR(128) PRIMARY KEY,
    source_name      VARCHAR(128) NOT NULL,
    object_uri       TEXT NOT NULL,
    record_count     BIGINT NOT NULL,
    content_checksum VARCHAR(256) NOT NULL,
    schema_catalog   TEXT NOT NULL,
    interval_start   TIMESTAMP NOT NULL,
    interval_end     TIMESTAMP NOT NULL,
    verified_at      TIMESTAMP NULL,
    created_at       TIMESTAMP NOT NULL
);
~~~

`object_uri` and `checksum` are metadata. Recovery must verify the object exists, decryption keys remain valid, and the manifest matches the exact record set.

---

## 19. Java/Spring: Separating Publisher, Consumer, and Cleanup Responsibilities

Suggested layout:

    order-service/
      domain/
        Order.java
        OrderEvent.java
      application/
        ConfirmOrderUseCase.java
      infrastructure/
        OutboxRepository.java
        BrokerPublisher.java
        OutboxRelayWorker.java
        OutboxArchiver.java
        OutboxCleanupJob.java

    analytics-service/
      application/
        OrderProjectionHandler.java
      infrastructure/
        InboxRepository.java
        ProjectionRepository.java
        ReplayCoordinator.java
        InboxCleanupJob.java

Never combine confirming an Order, publishing messages, and deleting old outbox rows inside one method. Separate duties:
- Domain transaction creates business facts and outbox rows.
- Relay handles publish retries.
- Archiver handles durable historical offloading.
- Cleanup deletes only eligible records.
- Consumer/inbox handles idempotent processing.
- Replay coordinator governs replay scope and limits.

### 19.1. Publisher Pseudocode

~~~java
void relayBatch() {
    List<OutboxEvent> events = outbox.claimReadyBatch(100, leaseDuration);

    for (OutboxEvent event : events) {
        try {
            broker.publishAndAwaitRequiredAck(
                event.eventId(),
                event.partitionKey(),
                event.payload()
            );
            outbox.markPublishedIfLeaseOwned(
                event.eventId(), event.leaseToken()
            );
        } catch (Exception ex) {
            outbox.scheduleRetryIfLeaseOwned(
                event.eventId(), event.leaseToken(), retryPolicy.nextDelay(ex)
            );
        }
    }
}
~~~

This is pseudocode, not built-in Spring or Kafka client APIs.

Notes:
- `markPublished` needs a concurrency guard / lease token.
- If publish succeeds and the process crashes before marking, the event re-emits with the same ID.
- Never delete events in `catch`.
- A publisher whose lease expired must avoid overwriting another publisher's state.
- Retries need rate limits and DLQs/alerts for unrecoverable errors.

### 19.2. Consumer Pseudocode

~~~java
@Transactional
void handle(OrderConfirmed event) {
    boolean first = inbox.tryInsert(
        "order-projection",
        "v2",
        event.eventId()
    );
    if (!first) {
        return;
    }

    OrderProjection projection = projections.lock(event.orderId());
    projection.applyIfNewer(event.aggregateVersion(), event);
    projections.save(projection);
}
~~~

Ensure `tryInsert` and projection updates share the transaction, unique constraints are enforced, and intermediate failures roll back the marker. If an invalid event goes to the DLQ, never mark it `PROCESSED` if the effect did not apply per policy.

### 19.3. Cleanup Pseudocode

~~~java
void cleanupOutbox() {
    if (!retentionPolicy.isApprovedAndActive()) return;

    while (systemLoad.isWithinCleanupBudget()) {
        List<EventId> deleted = outbox.deleteSafePublishedBatch(
            retentionPolicy.safeCutoff(),
            retentionPolicy.batchSize()
        );
        metrics.recordDeletion(deleted.size());

        if (deleted.isEmpty()) break;
        rateLimiter.pauseBetweenBatches();
    }
}
~~~

Compute safe cutoffs from contracts and archival state. Never use `currentTime minus 7 days` alone when age does not imply publish success.

---

## 20. Race Conditions Between Cleanup and Active Processing

Cleanup runs concurrently alongside relays, archivers, consumers, and replay jobs.

### 20.1. Relay Sending While Cleanup Picks the Same Record

If cleanup filters solely by `created_at`, it can delete a record before the relay receives a broker ACK. If sending fails, no record remains to retry.

Solutions:
- Clean up only eligible states.
- Use suitable row locks/leases.
- Transition states atomically.
- Never allow cleanup to alter records with active `CLAIMED` leases.
- Guard states when leases expire while an older worker still runs.

### 20.2. Archival Incomplete While Cleanup Runs Ahead

Flipping `archived=true` before uploading can lose messages. Use verified archival protocols and manifest pointers before marking.

### 20.3. Inbox Cleanup Overlaps Replay Start

An operator starts re-driving 45 days of history while cleanup deletes markers older than 30 days—potentially causing surprise duplicate side effects.

Solutions:
- Register replay plans/leases specifying time/event scope.
- Pause cleanup for affected scopes or retain markers.
- Use isolated replay generations/namespaces for projections.
- Enforce business idempotency wherever side effects can be re-driven.
- Track owners and expiration times on replay locks.

Do not rely on a permanent global "pause cleanup forever" flag; use scoped controls and monitoring.

### 20.4. Database Restore from an Older Backup

After restore:
- Outbox rows can revert to `NEW` for events already published before the outage.
- Inbox can lose markers for events whose external side effects already executed.
- Broker still holds offsets/messages newer than the DB restore.
- Projections can diverge from the source.

Runbooks must specify:
1. Recovery point and potential divergence.
2. External-to-inbox business idempotency.
3. Outboxes likely to re-publish duplicates.
4. How to select safe checkpoints/offsets for replay.
5. Reconciliation checks against authoritative sources.
6. Temporarily pausing side-effecting consumers until risks are assessed.

Backup restores are a major reason why keeping markers for the nominal TTL alone is insufficient to guard all effects.

---

## 21. Data Cleanup and Security / Privacy Obligations

Outboxes, inboxes, and archives can hold:
- Customer IDs, Order IDs.
- Addresses, emails, phone numbers.
- Payment details or provider references.
- Behavioral data and transaction timestamps.
- Tokens or secrets if producers designed payloads poorly.

Never copy entire internal entities into events just for convenience. Data copied into brokers, DLQs, logs, and archives is much harder to erase.

### 21.1. Data Minimization

- Emit only fields needed by approved consumers.
- Use opaque IDs instead of emails/phone numbers as references where possible.
- Exclude secrets, credentials, or disallowed card data from payloads.
- Enforce encryption and key management rules.
- Classify data by retention and purpose.

### 21.2. Privacy Erasure Extends Beyond the Source Database

If a Customer is deleted/redacted upon valid request, copies may exist in:
- Hot outboxes.
- Broker topics.
- Inbox payloads if stored.
- DLQs.
- Archive object storage.
- Projections and analytics.
- Backups.

Design deletion/redaction workflows across copies within applicable obligations, balancing fields that must be kept for accounting/audit compliance. Neither "event logs are immutable so PII can never be erased" nor "wipe entire events ignoring retention obligations" is acceptable.

### 21.3. Tombstones and Cryptographic Erasure

Systems can emit tombstone/redaction events, store minimized personal payloads, or encrypt with scoped keys supporting key destruction when appropriate. Still:
- Key deletion does not erase plaintext copies already created.
- Tombstones do not automatically purge historical payloads in every subscriber/archive.
- Audit logs may need minimal retained metadata.
- Schemas/replay code must tolerate redacted fields.

Design retention and privacy policies upfront rather than leaving erasure to an ad-hoc cron job.

---

## 22. Monitoring and Alerting for Outbox/Inbox Cleanup

Do not measure only "rows deleted." A fast job deleting rows blindly can destroy critical data.

| Metric | Question |
|---|---|
| Outbox `NEW`/`RETRY`/`CLAIMED` counts | Are unpublished obligations piling up? |
| Age of oldest unpublished event | How long has an event been stuck? |
| Publish attempts, failures, broker ACK latency | Is the relay working properly? |
| Published-to-cleanup age | Is data retained per policy? |
| Archive backlog, checksum failures | Is the archive preserving data reliably? |
| Archive verified bytes/records | Do we have proof of coverage? |
| Cleanup eligible vs. deleted counts | Is the job cleaning the right set? |
| Cleanup errors, duration, batch rate | Is cleanup hurting primary traffic? |
| DB disk, WAL, index bloat, replication lag | Is cleanup pressuring the datastore? |
| Inbox markers per consumer scope | How fast does deduplication state grow? |
| Duplicate delivery and dedupe hit rate | How often do events redeliver? |
| Dedupe miss on historical replay | Are old events treated as brand new? |
| Replay jobs running/failed/completed | What is recovery status? |
| Replay lag, time to catch up, last contiguous checkpoint | Is real processing progressing? |
| DLQ size/oldest age/re-drive count | Are messages forgotten? |
| Consumer lag and checkpoint age | Is broker retention at risk of expiring? |
| Reconciliation mismatches/repair actions | Do projections match sources? |
| Unsafe deletions prevented count | Are rows blocked properly when conditions fail? |
| Manual overrides/audit trail | Who bypassed policy and why? |

### 22.1. Critical Alerts

- Outbox `NEW` older than threshold.
- Publisher stalled or abnormal retry surge.
- Archive verification failed.
- Gaps detected in archive manifests.
- Consumer lag approaching broker retention.
- DLQ oldest age exceeding resolution window.
- Cleanup encountering unpublished records or active leases.
- Re-driving an event whose marker expired when the operation lacks business idempotency.
- Spike in duplicate side effects following cleanup.
- Reconciliation backlog past limits.
- Retention/privacy deletions missing policy deadlines.

Long-lived `PUBLISHED` events are not necessarily bugs; they may sit inside replay retention. Distinguish healthy retention from stalled cleanup jobs.

### 22.2. Recovery SLOs

Alongside retention, define targets such as:
- Re-read last 30 days of events when a consumer breaks.
- Rebuild a projection within a target duration.
- Restore from archive within acceptable data-loss bounds.
- Reconcile skipped messages within a set deadline.

Never claim "having an archive gives instant recovery." Measure realistic RTO/RPO and rehearse restores.

---

## 23. Controlled Cleanup Procedure

### Step 1 — Snapshot Operational State Without Mutating Data

Collect:
- Outbox counts by status and age.
- Inbox counts by consumer/generation.
- Broker retention, consumer lag, DLQ backlog.
- Archive coverage and freshness.
- DB size, index size, replication lag.
- Active replay jobs.
- List of side-effecting consumers and their idempotency protections.

### Step 2 — Write Retention Policies per Data Stream

Each stream requires:
- Owner.
- Message and data types.
- Publish/consume guarantees.
- Min/max retention.
- Replay capability.
- Deduplication horizon.
- Security or compliance rationale.
- Cleanup and archival mechanisms.
- Safety conditions and rollback/recovery methods.

### Step 3 — Define Cleanup Predicates

For outbox, a predicate might require:

    status == PUBLISHED
    AND publishedAt < safeCutoff
    AND archivedAndVerified (if required)
    AND noActiveLease
    AND noHoldForIncidentOrCompliance

For inbox, predicates need:

    status == PROCESSED
    AND processedAt < dedupeSafeCutoff
    AND replay/restore policy allows
    AND no active replay requiring marker
    AND business duplicate effects still protected

Enforce and verify predicates in real schemas, not just comments.

### Step 4 — Dry Run and Sample Inspection

Report candidate counts, ages, statuses, types, tenants/scopes, and archive coverage. Inspect old unpublished records, legal holds, and DLQ items.

**Dry runs must never delete or alter markers.** Review with owners before execution.

### Step 5 — Small Batches, Rate Limits, and Stop Conditions

Run indexed batches with short commits, halting immediately when:
- Replication lag exceeds limits.
- Primary DB latency climbs.
- Abnormal deadlocks/lock waits occur.
- Archive verification fails.
- Consumer replays activate on protected scopes.
- Approved deletion volume caps are reached.

### Step 6 — Post-Cleanup Verification

- Oldest unpublished record did not vanish due to cleanup.
- Zero `NEW`/`IN_FLIGHT` rows were deleted.
- Archive manifests remain readable/verifiable.
- Inbox kept markers inside active re-drive horizons.
- Consumer processing, retries, and 5xx show no abnormal spikes.
- DB disk/index/replication metrics improve as expected.
- Deleted counts match audit reports and approved caps.

### Step 7 — Test Restore and Replay

Periodically pick a historical slice within retention, restore into an isolated environment, and rebuild a projection. Measure record counts, checksums, schema conversions, lag, catch-up duration, and discrepancies. Never declare cleanup sustainable without restore proof inside committed horizons.

---

## 24. Common Mistakes

**Mistake 1 — Deleting outbox rows by `created_at` ignoring status.** Unpublished events vanish. Select only rows with verified publish proof.

**Mistake 2 — Treating broker ACK as processed by all consumers.** Broker persistence does not mean every consumer group finished business side effects.

**Mistake 3 — Setting Inbox TTL equal to broker retention while forgetting DLQ/archives.** Old events can reappear weeks later.

**Mistake 4 — Sharing markers across multiple handlers.** Handler A finishes and makes Handler B skip its own work.

**Mistake 5 — Using max offset as a safe checkpoint.** A lower in-flight offset can be skipped under parallel processing.

**Mistake 6 — Deleting records right after publish while claiming unlimited replay.** Once broker purges without archives, no replay data remains.

**Mistake 7 — Marking `archived` before verifying archive upload.** Cleanup can delete the sole copy of an event.

**Mistake 8 — Rebuilding read models by re-sending all events to business handlers.** Can re-send emails, re-create shipments, or re-charge customers.

**Mistake 9 — Deduplicating by `eventId` without guarding non-DB effects.** Crashing between sending email and saving the marker still duplicates.

**Mistake 10 — Generating a fresh `eventId` on every publish retry.** Consumers cannot recognize it as the same event.

**Mistake 11 — Dropping partitions because most rows are old.** A few old `NEW` outbox rows get wiped with the partition.

**Mistake 12 — Failing to keep old schemas/versions long enough.** Archived bytes survive, yet readers can no longer decode them.

**Mistake 13 — Never testing restores.** Broken checksums, missing keys, or corrupt manifests surface only during a major outage.

**Mistake 14 — No runbook for database restores.** Old inbox markers reappear, outboxes republish duplicates, external side effects already happened.

**Mistake 15 — Unthrottled replays.** Heavy replays saturate brokers, databases, and downstream services.

**Mistake 16 — Deleting customer PII from Customer DB while forgetting event archives.** Sensitive copies persist and resurface on replay.

**Mistake 17 — Retaining all markers forever without capacity planning.** Hot DBs/indexes bloat endlessly without archival, partitioning, or business idempotency.

**Mistake 18 — Monitoring only deleted row counts.** Gives zero insight into dropped pending messages, broken rebuilds, or duplicate effects.

---

## 25. Testing Cleanup, Replay, and Recovery

Run key tests with real brokers and datastores, not only mocked repositories.

### 25.1. Outbox Publishes Then Crashes Before Marking

1. Order commits and outbox saves Event E.
2. Publisher sends E, broker confirms.
3. Kill publisher before updating `PUBLISHED` status.
4. Cleanup skips E because status proof is absent.
5. Publisher restarts and resends E with the same `eventId`.
6. Consumer processes once via idempotency.
7. After confirmed publish and retention expiry, cleanup removes E per policy.

### 25.2. Prolonged Publisher Failure

1. Disconnect broker or publisher past normal cleanup age thresholds.
2. `NEW`/`RETRY` rows accumulate in outbox.
3. Run cleanup; verify zero unpublished rows are removed.
4. Confirm oldest-unpublished-age and backlog alerts fire.
5. Restore broker; relay resumes publishing.
6. Verify ordering/`aggregateVersion` and duplicate handling.

### 25.3. Consumer Crashes After Local Commit Before ACK

1. Consumer updates projection and inserts inbox marker in one transaction.
2. Kill consumer before ACKing offset.
3. Broker redelivers event.
4. Consumer detects marker and skips re-applying.
5. ACK proceeds safely.

### 25.4. Inbox Marker Expires Before DLQ Replay

1. Event E is already processed.
2. Inject a copy of E into a simulated DLQ scenario.
3. Run test cleanup to purge the marker.
4. Re-drive E.
5. If handler has side effects, business idempotency blocks duplicates; otherwise policy retains markers or rejects re-drive.
6. Verify metrics and audit trails.

### 25.5. Rebuilding Projections from Archive

1. Pick an event slice already purged from hot outbox/broker.
2. Read manifest and verify checksums.
3. Deserialize older `schemaVersion`s.
4. Provision a new projection namespace.
5. Replay using checkpoints and version guards.
6. Compare against source of truth or verified samples.
7. Crash and resume mid-batch.
8. Verify zero emails/charges/shipments fire during replay.

### 25.6. Restoring an Older Database Backup

1. Execute side effects and emit newer events.
2. Restore an earlier backup in a test environment.
3. Detect outbox/inbox DB divergence from broker and providers.
4. Run idempotency and offset reconciliation.
5. Verify zero duplicate charges or shipments.
6. Rebuild projection from a safe checkpoint.

### 25.7. Race Condition Tests

Run cleanup concurrently with relay claims and archival:
- Never delete unacked `IN_FLIGHT` events.
- Never delete unverified archived events.
- Never hold long locks blocking business transactions.
- Stale workers cannot overwrite states after lease expiration.
- Cleanup respects active replay locks/generations.

### 25.8. Privacy / Retention

Create messages with synthetic sensitive data and run redaction/erasure workflows:
- Copies in hot DBs, brokers, archives, DLQs, and projections comply with policy.
- Required audit data is separated/minimized.
- Replays do not resurrect erased PII.
- Backups/encryption keys follow defined policies.

---

## 26. Sample Scenario: Order, Notification, and Analytics

Assumptions:
- Order emits `OrderConfirmed` via outbox.
- Broker retains messages 7 days.
- Notification sends confirmation emails.
- Analytics builds reporting projections.
- DLQ retains failures up to 45 days.
- Archives support rebuilding Analytics for 180 days.
- Notification inbox initially purges markers after 14 days.
- Analytics inbox initially purges markers after 30 days.

### 26.1. Risk Analysis

For Analytics:
- When rebuilding into a new namespace, old markers do not need to be reused.
- Rebuilds intentionally re-apply all events into the fresh projection.
- Requires meaningful schemas/ordering/snapshots and zero external side effects.
- Marker TTL can be shorter than the archive horizon **if** replays stay isolated and idempotent within the new generation.

For Notification:
- A DLQ replay 45 days later can encounter events whose email already sent yet whose 14-day marker was purged.
- Without a business `notificationIntentId`/unique constraint or provider idempotency, emails risk being re-sent.
- Must either extend marker retention or add a longer-lived deduplication ledger.
- Analytics replays must never feed historical `OrderConfirmed` events back into production Notification.

For Order:
- Clean up outbox only after publish confirmation.
- If archives suffice for rebuilding Analytics, hot outbox rows need not remain 180 days.
- If archives lack full contract data, never promise 180-day rebuild capability.

### 26.2. An Illustrative Policy

| Component | Candidate policy | Safety conditions |
|---|---|---|
| Outbox `NEW`/`RETRY` | Never TTL-delete blindly | Complete only upon publish/review per contract |
| Outbox `PUBLISHED` | Retain briefly then archive/purge | Durable broker ACK, verified archive if required |
| Notification inbox | Retain past re-drive window or use long-lived business ledger | Never send duplicate emails |
| Analytics inbox | Retain per live consumer needs | Rebuild replays use separate namespace/generation |
| DLQ | 45 days per example | Never drop messages holding unresolved obligations |
| Archive | 180 days per example | Manifests, schemas, checksums, restore drills |
| Consumer checkpoint | Per partition and contiguous processed progress | Never skip in-flight events |

This is an illustrative architectural proposal for discussion, not a production default or legal guidance.

---

## 27. Checklist Before Enabling Scheduled Cleanup Jobs

- [ ] Identified owners of every table and message type.
- [ ] Explicitly documented what broker ACK means.
- [ ] Zero `NEW`/`RETRY`/`CLAIMED` outbox rows eligible for deletion by age alone.
- [ ] Every replayable record has a suitable archive/event store/snapshot source.
- [ ] Archive manifests include checksums/schemas and passed restore drills.
- [ ] Accounted for broker retention, DLQ retention, and backup horizons.
- [ ] Inbox deduplication scopes separate handlers/generations as needed.
- [ ] Side-effecting consumers enforce business idempotency where needed.
- [ ] Replays cannot accidentally re-send emails/charges/shipments.
- [ ] Watermarks/checkpoints never jump past unfinished offsets.
- [ ] Batch/partition cleanup does not block business transactions.
- [ ] Rate limits, dry-runs, stop thresholds, and audits exist.
- [ ] Monitoring tracks oldest unpublished, DLQs, lag, and archive gaps.
- [ ] Runbooks exist for restoring after incidents or erroneous cleanup.
- [ ] Sensitive-data, deletion, and retention rules are enforced.
- [ ] Tested races, crashes, duplicates, old schemas, and historical replays.

This checklist aids implementation without replacing system-specific design.

---

## 28. ADR Template for Cleanup and Replay

~~~text
ADR: Outbox/Inbox Cleanup and Replay for <service/stream>

Context and Goals:
Service owner / consumer owners:
Business event types and side effects:
Authoritative data sources:

Outbox:
  Transaction boundary:
  Publish ACK semantics:
  Retry/lease/status model:
  Cleanup eligibility:
  Retention and archive policy:

Inbox:
  Dedupe scope/unique key:
  Transaction with local side effects:
  Duplicate reappearance horizon:
  Dedupe retention and alternative business idempotency:
  Concurrent processing and checkpoint policy:

Broker and DLQ:
  Topic retention:
  DLQ retention and re-drive:
  Consumer lag/recovery assumptions:

Archive/Snapshot:
  Supported replay purposes:
  Event schema versions:
  Manifest/checksum/encryption:
  Snapshot/catch-up boundaries:
  Restore drills and expected recovery time:

Replay:
  Re-drive vs. rebuild vs. audit:
  Side effects enabled?:
  Generation/namespace:
  Rate limits and access control:
  Checkpoint/ordering/reconciliation:
  Canary/rollback procedures:

Cleanup:
  Batch size/partitioning:
  Dry-run/approval:
  Index/DB load limits:
  Pause conditions:
  Audit trail:

Security/Privacy:
  Data classification:
  Retention/deletion obligations:
  DLQ/archive/backup handling:

Observability:
  Oldest unpublished:
  Inbox dedupe failures:
  DLQ backlog:
  Archive verification:
  Replay duration/lag:
  Alerts and runbooks:

Failure tests:
Residual risks, owner, and review date:
~~~

---

## 29. Applied Exercise: Right by Date, Wrong by Obligation

A platform uses this architecture:

    Payment -> Outbox -> Kafka -> OrderProjection
                             -> Notification
                             -> FraudAnalytics

Assumptions:
- Payment commits `PaymentCaptured` and outbox in one transaction.
- Relay publishes at-least-once with stable `eventId`.
- Broker topic retains 10 days.
- DLQ stays under investigation for 60 days.
- Notification sends emails upon `PaymentCaptured`, retaining inbox markers 14 days.
- FraudAnalytics keeps inbox 90 days and can replay 365 days from archive.
- Archive upload writes to object storage, yet the job currently flips `archived=TRUE` **before uploading**.
- A cron job deletes all outbox records older than 30 days ignoring status.
- One consumer commits the highest seen offset despite parallel processing.
- After an incident, an operator replays `PaymentCaptured` from archive back onto the production topic.

### Requirements

1. Show why a cron `DELETE` by `created_at` can lose an unpublished `PaymentCaptured`.
2. Explain the crash window between broker ACK and `SENT` mark, and why consumers need idempotency.
3. Write a safer outbox cleanup predicate verifying status and archival.
4. Analyze the bug of flipping `archived=true` before upload and design a retryable archive/manifest protocol.
5. Assess the risk when Notification inbox retains 14 days while DLQ re-drives up to 60 days.
6. Propose a `notificationIntentId` or business key blocking duplicate emails.
7. Explain how FraudAnalytics rebuilds projections after 300 days without triggering Payment/Notification effects.
8. Design replay generations/namespaces and consumer scope management.
9. With offsets 110, 111, 112 processed in parallel where 111 is unfinished, which checkpoint can safely commit under your chosen convention?
10. State the role of schema registries/upcasters for historical events with old `schemaVersion`s.
11. Propose batch cleanup SQL, indexes, and stop thresholds when replication lag rises.
12. List metrics and alerts for oldest unpublished, DLQ backlog, inbox marker expiry, archive verification, and replay lag.
13. Design tests for publisher crash after broker ACK, consumer crash before ACK, old DB restore, and side-effect-causing replays.
14. Explain how to handle sensitive-data deletion requests across archives and DLQs per policy.
15. Draft a brief ADR covering retention, archival, deduplication horizons, and re-drive permissions.

### Solution Hints

Never delete unpublished outbox rows merely for age. Write, verify, and manifest archives before marking rows purge-eligible. Align inbox TTLs with every reappearance path, or enforce lasting business idempotency constraints. Analytics rebuilds belong in fresh consumer generations targeting isolated projections, never re-firing production side effects.

Offset checkpoints must reflect contiguous partition progress rather than the highest completed offset. Beyond inspecting data, actually rehearse archive restores—an old file missing schemas/keys or failing checksums fails replay goals.

---

## 30. Summary

1. **Outbox preserves event-publishing obligations alongside business transactions**; never delete `NEW`/`RETRY` merely because of age.
2. **Inbox stores deduplication evidence within a processing scope**; deleting markers can allow old events to repeat side effects.
3. **Retention length must account for retries, brokers, DLQs, replays, backups, and restores**, not just topic TTLs.
4. **Broker ACK does not prove all consumers finished**, and published outbox status does not guarantee an event will never be needed again.
5. **Archives/snapshots must be semantically complete and restore-tested** before purging hot copies when replay is promised.
6. **Projection replays and business side-effect replays are distinct operations**; use dedicated namespaces/generations, idempotency, and permissions.
7. **Checkpoints must track contiguous per-partition progress**, never skipping in-flight messages.
8. **Cleanup must run in conditional batches/partitions with concurrency control, rate limits, and audits**, never a single full-table `DELETE`.
9. **Schema evolution, tombstones, ordering, and privacy** are integral to reprocessing historical events.
10. **Claim recoverability only after actually testing recovery**: from archives/checkpoints to accurate projections with zero duplicate side effects.

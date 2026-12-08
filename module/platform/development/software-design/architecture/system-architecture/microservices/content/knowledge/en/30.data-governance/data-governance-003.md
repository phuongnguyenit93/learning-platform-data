# Data Retention, Deletion, and Handling Derived Copies in Microservices

## Learning Objectives

After this lesson, learners will be able to:

1. Explain **data retention**, **data deletion/erasure**, and **derived data** in a microservices architecture.
2. Build a data inventory and lifecycle rules based on **data category, processing purpose, ownership, and business/legal requirements**.
3. Design cross-service data deletion without relying on a system-wide distributed transaction.
4. Distinguish soft delete, hard delete, anonymization, pseudonymization, tombstones, TTL, and crypto-erasure, along with the limitations of each approach.
5. Manage copies across caches, search indexes, event streams, data warehouses, object storage, logs, backups, and third-party systems.
6. Design reliable workflows built on deletion requests, outboxes/events, idempotent consumers, retries, reconciliation, and completion evidence.
7. Monitor **deletion lag**, retention violations, stuck requests, and safe recovery across backup restores or service failures.

Context: in microservices, a single piece of information can exist in many places in many forms. Deleting one row from the source service's database **does not mean** the data has disappeared from the rest of the ecosystem.

## 1. Why Is Data Lifecycle Management Harder with Microservices?

Suppose Customer Service owns customer profiles: name, email, and address. When a customer makes a purchase, other microservices may create data copies for their own purposes:

~~~text
                           Customer Service
                              Customer DB
                                  |
                    +-------------+-------------+
                    |             |             |
                    v             v             v
              API response   Customer event   CDC / Outbox
                    |             |             |
                    v             v             v
             Gateway cache   Order Service   Data Platform
                    |         snapshot DB       |
                    v             |             +--> Warehouse
              Browser cache       +--> Search   +--> BI reports
                                  |             +--> ML features
                                  v
                              Notification
                              provider
~~~

A customer record can appear in:
- **Authoritative data (source of truth)** inside Customer Service.
- **Business snapshots** in Order Service to render transaction history.
- **Redis/Caffeine caches**, API gateways/CDNs, and client devices.
- **Search indexes** containing denormalized documents.
- **Event brokers**, outboxes, CDC logs, dead-letter queues, and replay stores.
- **Object storage** holding attachments, images, exported reports, or documents.
- **Data warehouses, data lakes, analytical marts**, and test datasets.
- **Feature stores, embedding/vector indexes, aggregations**, or models trained on the data.
- **Logs/traces, dumps, snapshots, backups, and third-party systems**.

These places have different owners, retention periods, deletion mechanisms, and consistency levels. Consequently, the requirement "delete customer X" is a **stateful distributed workflow**, not a single SQL DELETE statement.

### Questions to answer

1. What data is stored, where does it live, and which service is responsible for it?
2. What is the purpose of storing each data category, and for how long?
3. When is data eligible for deletion, and when must it be kept under a valid obligation?
4. Using which identifiers can copies be located and deleted?
5. If events are delayed, a service is down, a cache disconnects, or a backup is restored, can old data reappear?
6. How do we prove actions completed, rather than merely "sent a delete command"?

Not all data carries the same retention period. For instance, marketing preferences may need to be deleted earlier than a transaction record retained for reconciliation or compliance. **Exact policies must be determined from requirements applicable to the organization and relevant jurisdictions**, never by guessing a fixed duration for every system.

## 2. Terminology and Critical Boundaries

| Concept | Meaning | Important Caveats |
|---|---|---|
| Retention policy | Rules governing how long and why data is kept | May vary by record category or jurisdiction |
| Retention period | Duration data is permitted/required to be kept | Must define start trigger and end conditions |
| Deletion | Removing data from a system | Does not guarantee all other copies are removed |
| Erasure | Rendering data no longer available as required | Scope and proof depend on technology/policy |
| Soft delete | Marking a record as deleted | Physical data usually remains present |
| Hard delete | Removing records/objects from active storage | May still persist in snapshots and backups |
| Anonymization | Transforming data so individuals cannot be identified per applicable standard | Must evaluate practical re-identification risk |
| Pseudonymization | Replacing identifiers with substitute tokens | Can still be re-linked if keys/mapping tables remain |
| Tombstone | Marker indicating an object/key was deleted | Often used for sync, CDC, or compacted logs |
| Data lineage | Source → copy/transformation relationships | Helps determine the blast radius of a delete command |
| Legal hold | Suspending deletion when valid retention grounds exist | Requires approval, scope, and review expiration |
| Deletion SLA/SLO | Target timeframe for completing deletion | Should distinguish online stores from backups |
| Data minimization | Collecting and storing only necessary data | Reduces cost and risk before deletion is even needed |

### Do not treat soft delete as complete deletion

~~~sql
UPDATE customer
SET deleted_at = now()
WHERE customer_id = :id;
~~~

This statement can be useful to stop serving data or kick off a workflow. However, email, address, and sensitive fields **remain in the table**, and may persist in indexes, audit logs, backups, and access paths for other actors. When real erasure is required, setting `deleted_at` alone is usually insufficient.

### Anonymization is not simple encryption or ID swapping

Replacing an email with a hash may still permit re-identification via dictionary attacks or joining with another table. Pseudonymization lowers direct exposure, yet the data may still legally qualify as personal information under applicable frameworks. Anonymization requires assessing multi-attribute combinations, update frequency, auxiliary data, and re-identification risk.

## 3. Build a Data Inventory Before Writing Deletion Logic

The foundational step is a **data inventory**: a sufficiently thorough list of where data is created, stored, transmitted, transformed, and shared with third parties.

An inventory record should include:

~~~text
data_asset_id
data_category
system_or_service_owner
physical_location
data_subject_or_business_key
purpose
source_of_truth
derived_from
retention_basis
retention_trigger
retention_period
legal_hold_rule
deletion_mechanism
downstream_consumers
backup_policy
evidence_owner
~~~

Example:

| Data Asset | Owner | Provenance | Purpose | Action on Expiration |
|---|---|---|---|---|
| `customer.profile` | Customer Service | User-provided | Account management | Delete/anonymize per policy after checking holds |
| `order.customer_snapshot` | Order Service | Snapshot from profile at order time | Transaction history | Keep required portion or strip unneeded fields |
| `search.customer_document` | Search Service | Events from Customer | Internal lookup | Delete document and block recreation from old events |
| `cache.customer:key` | Customer Service | Copy from DB | Query acceleration | Evict and fallback TTL |
| `analytics.customer_dimension` | Data Platform | CDC/ETL | Analytics | Delete/anonymize across relevant tables, partitions, and views |
| `export.customer.csv` | Reporting | Export query | Specific business need | Set expiry, control sharing, and delete file |
| `customer-backup` | Platform/SRE | System snapshot | Disaster recovery | Expire on backup schedule, control restores |

This table is illustrative. Determine actual retention policies for each asset from the data and business obligations rather than implicitly applying one duration to all.

### Data ownership does not mean arbitrary deletion authority

Each service owns its schema, yet decisions on whether data may be deleted or must be kept may belong to global policies, data stewards, legal, security, or authorized personnel. A service **enforces policies within the data boundaries it owns**, while an orchestrator tracks requests across multiple owners.

If other services directly read Customer Service's database, deletion becomes hard to control because dependencies are invisible at the API/event layer. Bring such data-sharing paths into the inventory and progressively replace them with governed integration contracts.

## 4. Retention Policies Must Describe the Full Lifecycle

A useful retention policy reads like:

> For data group X, serving purpose Y, retained for at most or at least policy duration P starting from event T; upon expiration and absent valid holds, execute action A within operational SLA D, while handling copies B and storing evidence E.

Certain conditions must be explicitly specified:
- **Retention trigger:** collection date, transaction completion date, account closure date, contract termination date, expiration date, or deletion request timestamp.
- **Retention duration:** minimum/maximum storage duration applicable to that data.
- **Timezone and precision:** business calendar days vs. UTC timestamps; avoid DST transition bugs.
- **Eligibility predicate:** deletion criteria—expired, no active hold, not part of an in-flight transaction.
- **Action:** hard delete, redaction, anonymization, aggregate-only, controlled archive, or access block.
- **Derivative propagation:** actions required by systems holding copies.
- **Evidence:** store request ID, status, policy version, and completion timestamp without retaining the deleted content itself.
- **Exceptions:** suspension cases, approvals, and review schedules.

Never use a `retention_days` column without knowing **what point in time it counts from**. For instance, 365 days from order creation vs. 365 days from order completion are vastly different policies for long-running orders.

## 5. Classifying Data by Purpose and Risk Level

Before calculating retention durations, group data by purpose. Illustrative taxonomy:

1. **Transactional data requiring integrity:** invoices, ledgers, payments. May have retention obligations and audit requirements; accidental deletion corrupts accounting records.
2. **Profile and identity data:** name, email, address, phone number. Many fields are no longer needed once an account closes.
3. **Short-lived operational data:** sessions, access logs, traces, request bodies. Should have tight TTLs to limit sensitive data persisting beyond its purpose.
4. **Analytical data:** aggregates, cohorts, raw events, features. Must justify purpose, duration, and ability to delete copies containing identifiers.
5. **Archival and recovery data:** snapshots, backups, object versions. Need separate lifecycles, restricted access, and anti-resurrection controls on restore.

**One business entity does not equal one single deletion policy.** When a user requests account deletion, you may need to remove contact records in Customer Service while retaining a minimized or anonymized transaction record if valid retention grounds apply. Conversely, "keep all data because there is an invoice" is not automatically valid either. Analyze each field and purpose separately.

## 6. Data Lifecycle State Model

~~~text
COLLECT / GENERATE
       |
       v
ACTIVE --update--> ACTIVE
       |
       +--> REPLICATED / DERIVED
       |           |
       |           +--> CACHE / INDEX / WAREHOUSE / EXPORT / BACKUP
       |
       v
RETAINED (used per purpose)
       |
       +--> HOLD (suspends eligible action)
       |
       v
ELIGIBLE_FOR_DELETION
       |
       v
RESTRICTED / TOMBSTONED
       |
       v
DELETION_IN_PROGRESS
       |
       +--> RETRY / RECONCILE
       |
       v
ACTIVE_COPIES_REMOVED
       |
       v
BACKUP_EXPIRY / RESTORE_GUARD
       |
       v
VERIFIED_CLOSED
~~~

This is a conceptual state machine; not every piece of data must traverse every state. A **tombstone** can be retained to prevent an old event from recreating deleted data. **Verified closed** must clearly state its scope: online copies removed, third-party systems confirmed, and backups awaiting policy-based cycle expiration.

Never state "every byte permanently erased" if the system cannot prove it; commitments must match technical capabilities and applicable obligations.

## 7. Two Deletion Triggers: Expiration and Explicit Requests

### 7.1 Retention expiration

A periodic job identifies data past its policy deadline and feeds it into the deletion pipeline.

Example of temporary records with `expires_at`:

~~~sql
SELECT id
FROM temporary_upload
WHERE expires_at <= now()
  AND deleted_at IS NULL
ORDER BY expires_at
LIMIT 1000;
~~~

After selecting candidates, the job must handle conflicts and correctness—for example, data that was just extended, is mid-transaction, or acquired a new legal hold. Eligibility conditions must be re-checked during the actual state mutation step.

### 7.2 Deletion request

An explicit request may come from a user, operations, a privacy system, or a valid internal decision. The workflow must verify identity, requester authority, data scope, active retention grounds, and response deadlines under applicable rules.

Requests can enter via API:

~~~http
POST /internal/data-lifecycle/deletion-requests
Content-Type: application/json
Idempotency-Key: delete-customer-123-request-456

{
  "subjectType": "CUSTOMER",
  "subjectId": "123",
  "reason": "ACCOUNT_CLOSURE",
  "policyVersion": "2026.11"
}
~~~

The endpoint above is for authenticated and authorized internal systems. Never expose a bare delete-by-ID API to arbitrary users without request authentication, auditing, and abuse prevention.

**A request may be retried.** Idempotency keys or business-logic keys must return the same state rather than spawning competing deletion workflows or leaving data in an undefined state.

## 8. Designing a Distributed Deletion Coordinator

In microservices, avoid opening a long-running database transaction across Customer, Order, Search, Analytics, and Notification. Instead, use a **deletion coordinator** that persists request state, dispatches commands to owners, and aggregates results.

~~~text
Authenticated Request / Retention Scheduler
                    |
                    v
             Deletion Coordinator
          (request ID, scope, status)
                    |
                    v
           Transactional Outbox
                    |
                    v
          Durable Event / Command Bus
             /        |         \
            v         v          v
      Customer     Search      Analytics
      Service      Service      Pipeline
          |          |             |
          v          v             v
      Delete DB  Delete docs  Purge / redact
          |          |             |
          +----------+-------------+
                     |
                     v
                ACK / STATUS
                     |
                     v
             Reconcile / Close
~~~

**The coordinator** must not directly access and delete rows across every database if doing so violates ownership or bypasses service business logic. It is far better to send defined commands/events and let each service handle the data it owns.

### Illustrative phases

1. **Validate:** verify request validity, permissions, scope, policy, and applicable holds.
2. **Register:** persist `deletion_request` under a unique key.
3. **Restrict:** mark or block usage of target data to prevent new copies from spawning during cleanup.
4. **Dispatch:** generate per-service/asset commands and emit via outbox/broker.
5. **Execute:** each owner deletes, anonymizes, or retains with justification per approved policy.
6. **Acknowledge:** record each step's result, errors, and confirmation timestamp.
7. **Reconcile:** periodically poll/reconcile to catch lost commands or down services.
8. **Close:** close only when scope is verified; explicitly report remaining copies under backup lifecycles or valid exceptions.

This workflow can be viewed as an asynchronous **saga**. Unlike order placement, many deletion operations cannot be "undone" by recreating data; thus durable state tracking and recoverability matter more than reversal-style compensation.

## 9. Data Model for Deletion Requests

An illustrative PostgreSQL schema:

~~~sql
CREATE TABLE deletion_request (
    request_id UUID PRIMARY KEY,
    subject_type VARCHAR(50) NOT NULL,
    subject_ref VARCHAR(200) NOT NULL,
    reason VARCHAR(100) NOT NULL,
    policy_version VARCHAR(100) NOT NULL,
    status VARCHAR(30) NOT NULL,
    requested_at TIMESTAMPTZ NOT NULL,
    deadline_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE deletion_step (
    request_id UUID NOT NULL REFERENCES deletion_request(request_id),
    target_service VARCHAR(100) NOT NULL,
    asset_type VARCHAR(100) NOT NULL,
    action VARCHAR(50) NOT NULL,
    status VARCHAR(30) NOT NULL,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    last_error_code VARCHAR(100),
    completed_at TIMESTAMPTZ,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (request_id, target_service, asset_type)
);
~~~

In production, `subject_ref` should be a minimal, access-controlled internal ID; never copy emails, national IDs, or street addresses into the coordinator table just for debugging. The coordinator table itself is a data asset requiring its own retention policy.

Example statuses: `RECEIVED`, `VALIDATED`, `RESTRICTED`, `IN_PROGRESS`, `PARTIALLY_COMPLETED`, `BLOCKED_BY_HOLD`, `COMPLETED`, `FAILED_REQUIRES_REVIEW`. Avoid a generic `SUCCESS` status right after emitting an event without receiving confirmations from relevant consumers.

### Store evidence instead of keeping the deleted data

You can record:
- Request ID and request type.
- Step timestamps.
- Policy version and executing service version.
- Outcomes: `PASS`, `FAILED`, `HELD`, `SKIPPED_WITH_REASON`.
- Artifact metadata and reconciliation proof.
- Person or system approving exceptions.

Avoid writing raw payloads, before/after snapshots of sensitive fields, or raw request bodies into audit logs. If evidence must link to sensitive IDs, apply strict authorization, encryption, and retention limits to the evidence store itself.

## 10. Deletion Events/Commands and Idempotency

A message can represent a deletion request with an explicit scope:

~~~json
{
  "eventId": "d851b9f0-5bc0-4fd3-b1b6-278ce37cded6",
  "eventType": "CustomerDeletionRequested",
  "schemaVersion": 1,
  "requestId": "be7cae80-2d95-40b5-a13f-7d51132cc958",
  "subjectType": "CUSTOMER",
  "subjectRef": "customer-123",
  "policyVersion": "2026.11",
  "occurredAt": "2026-11-12T02:00:00Z"
}
~~~

Timestamps and IDs above are illustrative. Events should carry a **minimal reference** rather than the entire record being deleted; placing email/address inside deletion events inadvertently creates another PII copy in brokers, DLQs, monitoring, and data lakes.

### At-least-once delivery and duplicate messages

Message brokers frequently redeliver messages after timeouts or crashes. Consumers must be idempotent: handling the same request/event multiple times produces no different effect than handling it once.

Example recording a processing marker in the **same transaction** as the DB operation:

~~~sql
CREATE TABLE processed_deletion (
    event_id UUID PRIMARY KEY,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
~~~

The consumer attempts to INSERT the marker and delete scoped records in the same transaction. If `event_id` was already processed, it ACKs per policy without re-running unnecessary side effects. However, relying purely on `event_id` does not prevent the same logical deletion request from arriving with a **new `event_id`**; ensure business-layer idempotency by `request_id`/subject/action.

For deletions in object storage or search indexes outside the DB transaction, a DB marker does not give atomicity with the external system. Design steps to be safely retryable—for instance, deleting an already-absent object/document satisfies the postcondition once the target identity and scope are verified.

### Event ordering and data resurrection risks

~~~text
T1: CustomerUpdated(version=7) sent but delayed
T2: CustomerDeletionRequested(version=8) processed
T3: Search index deletes document
T4: CustomerUpdated(version=7) arrives late
T5: Search consumer recreates document from stale event
~~~

Without versions/tombstones, deleted data can reappear. Solutions:
- Every entity has a lifecycle version/generation, or deletion events carry versions sufficient to determine ordering.
- Search/derived-data consumers store tombstones or verify source state when receiving old updates.
- Reject events with a version lower than already-recorded state.
- Snapshot/replay policies recognize deleted data and avoid recreating it from historical logs.

Tombstones themselves need appropriate retention; purging tombstones too early while old events can still be replayed breaks anti-resurrection guarantees.

## 11. Transactional Outbox to Prevent Lost Deletion Commands

If the coordinator updates `deletion_request` in the database and publishes directly to a broker, a failure can happen:

~~~text
DB COMMIT deletion_request = IN_PROGRESS
               |
               X Broker publish fails
               |
        No service receives the command
~~~

A **transactional outbox** writes the state update and outbox event in the same database transaction. A dispatcher reads the outbox, publishes to the broker, and marks rows published. The dispatcher may still send duplicates if it crashes after publishing and before marking, so consumers must remain idempotent.

Minimal schema example:

~~~sql
CREATE TABLE outbox_event (
    id UUID PRIMARY KEY,
    aggregate_type VARCHAR(100) NOT NULL,
    aggregate_id VARCHAR(200) NOT NULL,
    event_type VARCHAR(100) NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at TIMESTAMPTZ
);
~~~

Inside the transaction creating `deletion_request`, also insert an `outbox_event` holding minimal references. After commit, the dispatcher publishes. At large scale, CDC/outbox relays can forward events. Regardless of technology, track outbox lag metrics and reconcile unpublished messages.

Do not keep sensitive payloads in the outbox long-term simply because they are "already published." The outbox itself, CDC streams, and DLQs must have retention policies, access control, and cleanup.

## 12. Designing Deletion in the Primary Database

When deleting in PostgreSQL/MySQL or a similar RDBMS, account for foreign keys, transactions, indexes, locks, and high-volume deletion costs.

### Deleting a single customer

If policy permits deleting the profile record:

~~~sql
DELETE FROM customer_profile
WHERE customer_id = :customer_id;
~~~

This statement is business-safe only if:
- Foreign-key-protected relationships have been handled.
- No legal hold or business state blocks deletion.
- Other writers cannot concurrently recreate a profile for the same customer.
- Caches, search, and downstream data have a cleanup plan.
- Audit/outbox tables do not retain deleted payloads beyond permitted bounds.

For dependent tables, **ON DELETE CASCADE** can help for records truly tied to the parent's lifecycle. However, enabling cascade blindly can wipe out transaction records that must be retained; govern domain ownership and separate retention rules carefully.

### Batched deletion to avoid giant transactions

Example for an expired `temporary_token` table:

~~~sql
WITH expired AS (
    SELECT id
    FROM temporary_token
    WHERE expires_at < now()
      AND legal_hold = false
    ORDER BY id
    LIMIT 1000
    FOR UPDATE SKIP LOCKED
)
DELETE FROM temporary_token t
USING expired e
WHERE t.id = e.id;
~~~

This illustrative PostgreSQL pattern:
- Selects a small batch.
- Ensures expiry/hold predicates are evaluated at execution time.
- Keeps transactions short, committing between batches.
- Monitors locks, WAL/transaction logs, replication lag, and completion time.
- Resumes cleanly after crashes instead of relying on a single multi-million-row DELETE.

If policies change while a job is running, define how eligibility refreshes or lock onto a pinned policy version. For transactional records, never put everything older than a timestamp into a DELETE without business predicates.

### Partition expiration

Large log/event tables can be time-partitioned. When an entire partition shares the same policy and has no exceptions, dropping partitions is far more efficient than row-by-row deletion. However, you cannot drop a partition if any subset of its data has a different retention rule or an active legal hold. Align partition keys with actual retention criteria.

### Do not confuse DELETE with immediate physical byte erasure

In many databases, `DELETE` alters logical row visibility and relies on vacuum/compaction/page reuse to reclaim space; backups and transaction logs follow separate lifecycles. Never claim data was physically overwritten the instant `DELETE` returns. Erasure guarantees must match storage technology, encryption, and storage policies.

## 13. Soft Delete, Tombstones, and Preventing Recreation

**Soft delete** can serve as a temporary step to stop the application from serving data:

~~~sql
ALTER TABLE customer_profile
ADD COLUMN deleted_at TIMESTAMPTZ;
~~~

~~~sql
UPDATE customer_profile
SET deleted_at = now()
WHERE customer_id = :customer_id
  AND deleted_at IS NULL;
~~~

All business queries must filter out deleted records where appropriate. Yet if even one code path forgets `deleted_at IS NULL`, soft delete still leaks data. ORM default filters also fail to protect raw SQL queries or direct ETL reads.

A **tombstone** may hold only a minimal identifier and deletion generation so systems know not to restore the data from older events. Design:
- Who may create or update tombstones?
- How long must tombstones live relative to event, backup, and replay retention?
- Can data left in the tombstone identify an individual?
- If business IDs are reused, what lifecycle generation separates old and new entities?
- When restoring an old snapshot, are tombstones re-applied before opening traffic?

Minimize data inside tombstones; never keep email or full name just to prove deletion.

## 14. Caches and Derived Data in Microservices

Deleting from the primary DB does not clear active caches. Suppose Customer Service has three replicas, each keeping a Caffeine L1 cache and sharing Redis L2. When deleting a customer in DB:
- Redis keys must be deleted or version-bumped.
- Local caches on every pod need eviction or short TTLs.
- API gateways/CDNs may retain stale responses.
- Frontends/mobile apps may hold copies in memory or offline storage.

~~~text
Delete customer in DB
         |
         +--> Redis invalidation
         +--> Local cache invalidation event / bounded TTL
         +--> Gateway/CDN purge where applicable
         +--> Client cache policy / session invalidation
         +--> Reconciliation to detect stale replies
~~~

### TTL is a safety backstop, not an instant deletion guarantee

If policy requires data to stop being served after time T, a 24-hour Redis TTL fails that requirement whenever invalidation can be lost. Enforce freshness bounds, reliable invalidation delivery, and/or deletion-status checks on read paths.

For Caffeine/local caches, publishing a pub/sub event does not guarantee every pod receives it if a pod temporarily disconnects. Solutions include versioned keys, short TTLs, pulling active versions, or invalidation mechanisms that catch up after reconnects.

### Race between deletion and cache loaders

~~~text
T1 Request A cache miss, reads DB before customer is deleted
T2 Deletion coordinator deletes customer and Redis key
T3 Request A finishes reading stale data
T4 Request A writes stale data back into Redis
~~~

To mitigate:
- Use versions/generations and compare-and-set before populating cache.
- Check deletion markers before returning sensitive data.
- Trigger invalidation post-commit combined with version checks.
- Enforce bounded TTLs and run a reconciliation job if needed.
- Block stale writers/loaders from repopulating after tombstone creation.

Calling `redis.del` once after `DELETE` gives no absolute guarantee while in-flight requests exist.

## 15. Search Indexes, Read Models, and Projections

Search Service commonly holds documents containing names, emails, addresses, or metadata sourced from Customer events. A document can vanish from Customer DB yet keep appearing in search results.

When handling a deletion event:
1. Locate all documents by **stable subject ID** or stored mapping.
2. Delete or redact fields per policy.
3. Verify the change is indexed/refreshed such that the search API genuinely stops returning old records.
4. Store a version/tombstone to block older events from reindexing the document.
5. Re-scan with a reconciliation query using appropriate privileges and scope.
6. Update the step status in `deletion_request`.

In many search engines, a successful DELETE/UPDATE API call still needs a refresh/merge interval before query results change; storage may also hold snapshots or replicas. Define **completion based on actual read behavior**, not merely an HTTP 200 from the delete API.

### CQRS/read models need their own lifecycle

Another service may store profile copies to avoid synchronous calls. That is owned derived data, not a "harmless cache." If the read model is rebuilt from an event store, deleted data will return unless the rebuild applies deletion markers or filters historical events.

Every projection reconstruction path must respect deletion policies, including full replay from offset zero, full reindexing, and disaster recovery.

## 16. Event Brokers, Outboxes, CDC, and Dead-Letter Queues

An event carrying a sensitive payload emitted to a broker can persist across:
- Main topics within retention windows.
- Replicas, transaction/segment files, and snapshots.
- Dead-letter topics/queues after processing failures.
- CDC connector buffers or outbox tables.
- Historical event archives or data lake ingestion.
- Consumer-local debug files and logs.

When deletion is needed, distinguish:
- **Preventing PII from entering events by design:** events carry minimal IDs, and consumers fetch needed data from controlled sources.
- **Removing or minimizing new payloads:** evolve event schemas to stop propagating sensitive data.
- **Policies for existing events:** may require retention expiry, tombstones, rewriting, compaction, or encryption/key management depending on technology and requirements.
- **Preventing replay resurrection:** deletion generations, consumer safeguards, and reconciliation.
- **Cleaning DLQs:** do not overlook messages sitting in lightly monitored queues.

### Kafka compacted topics and tombstones

In a log-compacted Kafka topic, a record with the same key and a `null` value acts as a **tombstone** signaling key deletion. However, compaction is asynchronous; segments, retention settings, and other consumers have their own semantics. Never claim emitting a tombstone guarantees immediate erasure of all physical copies.

If a topic uses time-based retention, bound retention windows and govern external snapshots. Consumers may still read older messages prior to compaction, so event handlers should check deletion state/version rather than relying purely on topic state.

## 17. Object Storage, Attachments, and Object Versioning

PDFs, images, exported CSVs, documents, or backups in object storage need dedicated lifecycle policies. A customer deletion request may require finding objects via an owner/subject reference even when filenames do not contain user IDs.

Store mapping metadata:

~~~text
object_id
bucket / container
object_key
object_version_id
owner_service
subject_ref
purpose
created_at
expires_at
retention_class
deletion_state
~~~

An `object_key` itself can leak PII if poorly designed; use opaque keys/IDs and maintain mappings in a controlled metadata store.

**Versioning:** in buckets with object versioning enabled, deleting a key without specifying a version often creates only a delete marker or hides the current version while leaving prior versions intact. Handle non-current versions, lifecycle rules, replication destinations, and immutability rules.

**Retention/immutability:** object locks or WORM mechanisms can block deletion until expiration. Workflows must record holds/exceptions and eligibility dates rather than attempting to bypass controls or falsely reporting completion.

**Pre-signed URLs and CDNs:** when deleting objects, already-issued URLs may remain valid and responses may remain in edge caches; evaluate revocation, short TTLs, and token policies for sensitive content.

### File exports and external sharing

A report exported to CSV and emailed or sent to a partner leaves primary management boundaries. Your data inventory must cover these sharing channels. Define export file lifetimes, re-download permissions, link expirations, vendor deletion requests, and confirmation evidence. Do not promise to recall every copy a recipient already downloaded if technology and contracts cannot enforce it.

## 18. Data Warehouses, Data Lakes, and Analytical Data

Data platforms routinely ingest via CDC, ETL/ELT, or events and spawn multiple layers:

~~~text
Operational DB
     |
     v
Raw landing zone
     |
     v
Cleaned / curated tables
     |
     +--> BI marts
     +--> Aggregations
     +--> Feature store
     +--> Exports
     +--> Model training datasets
~~~

Deleting a customer in an operational DB **does not automatically delete** records in the warehouse. Even after purging raw layers, joined tables, aggregates, or materialized views can retain traces.

Required measures:
1. Every table/asset has an owner and lineage to source data.
2. Use stable subject references wherever per-person deletion may be needed.
3. Pipelines process deletion events as ordered/versioned updates.
4. Handle raw, transformed, marts, materialized views, snapshots, and exports within scope.
5. Backfill/reprocessing jobs must never resurrect tombstoned records.
6. Reconcile to verify no scoped records remain in targeted tables.
7. Properly anonymized aggregates may follow separate policies, provided re-identification risk and provenance are assessed.
8. Test/dev datasets derived from production need matching lifecycles or de-identification prior to copying.

Never claim "it is aggregated so there is definitely no personal data" if small cohort sizes or combined attributes still permit re-identification.

### ML feature stores and machine learning models

If relevant data entered a feature store, embedding index, or training dataset, the workflow must determine whether to delete feature rows, vectors/documents, or update training sets. Training a model on data means its influence cannot be undone simply with a row DELETE; meeting obligations may require unlearning, retraining, re-identification checks, or dedicated policy-driven workflows.

Never promise "immediate removal from the model" if technology cannot prove it. Accurately document what components can be acted on, timelines, and verification methods.

## 19. Logs, Traces, Metrics, and Diagnostic Data

One of the hardest-to-spot copy sources is logs. For example:

~~~text
INFO CustomerUpdated email=user@example.com fullName=...
DEBUG HTTP request body={...}
ERROR request failed, payload={...}
~~~

These lines inadvertently push PII into log aggregation, alerts, monitoring, tracing, incident exports, or tickets. Deleting a customer from the DB does not alter those entries.

**Preventing sensitive data from entering logs upfront** beats trying to delete logs per user afterward:
- Use correlation IDs or opaque subject references instead of emails/names.
- Mask/redact sensitive fields in structured logging and exceptions.
- Never log full HTTP request/response bodies by default.
- Control sampling and retention for traces, spans, and exception stack contexts.
- Never place user IDs, emails, or arbitrary keys into metric labels that explode cardinality and leak info.
- Define retention for logs, cold archives, incident artifacts, and export rights.

A log store may not support fast per-subject row deletion. Therefore, minimize PII at the source, choose appropriate retention windows, and handle special cases honestly within real tool capabilities. Never report total erasure while data still sits in log archives.

## 20. Backups, Snapshots, and the Data Resurrection Problem

Backups are a special case: they are sometimes kept immutable for ransomware/disaster recovery. Deleting an individual subject inside a backup can be technically infeasible or break backup integrity.

Separate two goals:
- **Delete from active systems** within the applicable SLA.
- **Govern backups under defined retention cycles**, with access controls, encryption, and restore procedures.

### A restore guard is mandatory

~~~text
T1 Customer deleted in production
T2 Deletion ledger records customer-123 as deleted
T3 Incident: restore old database snapshot from T0
T4 Restored DB now contains customer-123 again
T5 Restore procedure reapplies deletion ledger / tombstones
T6 Verification before opening traffic
~~~

If a backup/restore rolls the coordinator itself back to an earlier timestamp, the ledger could be lost. Store deletion evidence and required markers across an independent recovery boundary or maintain a reliable replay mechanism so they are not silently rolled back.

A restore runbook should include:
1. Stop or isolate producers/consumers that might consume stale data.
2. Restore data into an access-controlled environment.
3. Identify the snapshot timestamp and deletion requests completed after that time.
4. Re-apply deletions/tombstones in the proper order.
5. Rebuild/reindex/replay with awareness of deletion state.
6. Reconcile to verify subjects are absent from active data.
7. Re-open service traffic only after all guards pass.

**Never attempt to delete immutable backups in violation of policy.** Clearly distinguish mandatory retention cases, expiration periods, and access restrictions. Legal requirements vary by jurisdiction; responsible teams must approve policies before implementation.

### Crypto-erasure

Encrypting each dataset/subject with a separately managed key and then destroying the key can render remaining storage bytes unreadable when properly architected. Yet it is not an automatic silver bullet:
- Does the key survive in backups, caches, HSM replicas, or other systems?
- Was the data ever decrypted and saved in plaintext in search/logs/warehouses?
- Do multiple subjects share a key such that key destruction harms other subjects?
- Can you prove every path to recovering plaintext has been disabled?

Consider crypto-erasure compliant only when key design, operations, and verification genuinely support it.

## 21. Legal Holds and Valid Exceptions

Situations arise where deletion must be deferred or partial due to record-keeping mandates, disputes, audits, or other rules. A reliable workflow must:
- Check holds before transitioning to deletion states.
- Scope holds to **specific data assets/fields**, rather than freezing all of a subject's data by default.
- Record reason, approving owner, review date, and release criteria.
- Restrict access to held data strictly to its authorized purpose.
- Re-evaluate retention eligibility automatically once the hold is released.
- Report deletion request status accurately—never mark `COMPLETED` if required steps remain blocked.

Retention engine example:

~~~text
eligible = now >= expiry_at
           AND no_active_legal_hold_for_asset
           AND no_business_constraint_preventing_deletion
~~~

Retention criteria and legal bases must be established by organizational policy per applicable jurisdiction. Technical documentation does not substitute for legal advice regarding retention durations or erasure rights.

### Preventing "keep forever because of an exception"

Holds require scope and periodic review. If a hold flag persists indefinitely without an owner, data retention is effectively disabled in practice. Alert on overdue hold reviews and audit permission changes.

## 22. Separating Deletion Business Logic and Database: Java/Spring Boot Example

Example of Customer Service handling a profile deletion command:

~~~java
@Service
public class CustomerDeletionHandler {
    private final CustomerRepository customers;
    private final ProcessedDeletionRepository processed;
    private final OutboxRepository outbox;

    public CustomerDeletionHandler(
            CustomerRepository customers,
            ProcessedDeletionRepository processed,
            OutboxRepository outbox) {
        this.customers = customers;
        this.processed = processed;
        this.outbox = outbox;
    }

    @Transactional
    public void handle(DeleteCustomerCommand command) {
        if (processed.existsByRequestId(command.requestId())) {
            return; // command already completed in this service's DB
        }

        CustomerProfile profile =
            customers.findByIdForUpdate(command.subjectRef())
                .orElse(null);

        if (profile != null) {
            if (profile.hasActiveHold()) {
                throw new DeletionBlockedByHoldException();
            }
            customers.delete(profile);
        }

        processed.save(new ProcessedDeletion(command.requestId()));
        outbox.save(DeletionStepCompleted.of(
            command.requestId(), "customer-service"
        ));
    }
}
~~~

**Note:** this code is illustrative Java pseudocode, not a complete module. Repositories, records, transactions, and exceptions must be implemented properly for the application. Checking `existsByRequestId` and then saving a marker still has a race condition if two consumers run concurrently; enforce a **UNIQUE constraint on `request_id`** and handle transaction conflicts properly.

If a deletion task involves external operations like deleting objects, use a separate state machine and work item: commit the DB step, emit an outbox command for object cleanup, retry, and ACK only after verifying the postcondition. Never hold a DB transaction open across long network calls.

### Why not use `@Transactional` for the whole workflow?

Standard Spring `@Transactional` manages transactions across compatible participating resources; it does not provide atomicity across Redis, Kafka, Elasticsearch, S3, warehouses, and third-party APIs. External steps require idempotency, outboxes, retries, timeouts, and reconciliation.

## 23. Safe Retention Jobs and Batch Deletion

A retention scheduler may run hourly or daily, but it must never hold a massive transaction to delete millions of rows at once.

Pattern:

~~~text
Retention Scheduler
     |
     v
Find eligible asset IDs (bounded batch)
     |
     v
Persist deletion requests / work items
     |
     v
Distributed workers (claim/lease)
     |
     v
Owner service executes idempotent deletion
     |
     v
Checkpoint + metrics + reconciliation
~~~

Operational practices:
- Sort by `expiry_at`/ID and size batches to DB capacity.
- Index fields used to locate expired records, including status/hold flags where appropriate.
- Bound batch size, rate limits, and max concurrency to real capacity.
- Use atomic claims, leases, and retries to prevent two workers from competing on the same item.
- Retry transient failures with exponential backoff + jitter; alert and quarantine business errors.
- Do not flood dependencies returning 429/503.
- Monitor lock waits, WAL, replication lag, I/O, and rows deleted per minute.
- Save checkpoints so jobs can pause during traffic spikes and resume after failures.
- Avoid inconsistent node clocks/timezones; store UTC and define business dates where needed.

If policy restricts a retention job to off-peak windows, ensure the window is large enough to finish before deadlines. Otherwise, optimize via partitioning, rate limiting, and proper infrastructure.

## 24. Distributed Deletion Race Conditions

### 24.1 Stale writer recreating data

~~~text
T1 Deletion marker created
T2 Customer DB deleted
T3 In-flight old request writes customer profile again
~~~

Block new writes via lifecycle state/version, unique generations, or tombstone checks; deleting a record without fencing in-flight writers can recreate data.

### 24.2 Out-of-order events

An older `CustomerUpdated` event can arrive after `CustomerDeleted` and reindex data. Guard with monotonic versions and tombstones; enforce ordering per key rather than relying solely on node wall-clock timestamps.

### 24.3 Retry after a successful side effect

A worker deletes an S3 file successfully but times out before writing the ACK. Retries must accept "object already absent" within the right scope rather than treating it as an error requiring recovery.

### 24.4 New request arrives while an old one is running

Two distinct deletion requests for the same subject can overlap. Define policies for idempotency/business keys, status precedence, and merging or separating scopes if purposes differ. Never let an older request's result overwrite a newer request's state.

### 24.5 Retention policy changes mid-execution

A data type might have its retention extended or a new hold applied while a batch is running. Before irreversible deletion, workers should re-check eligibility and the pinned policy version per governance design.

### 24.6 Restores resurrecting data

Restoring an old backup reverts to pre-deletion state. Maintain an independent deletion ledger/tombstone store and reapply it before allowing traffic or replays that rebuild derived copies.

## 25. Data in Third-Party Systems

If data was shared with email gateways, fraud vendors, marketing platforms, analytics SaaS, or partners, internal deletion does not automatically remove their copies.

Maintain a register recording:
- Which provider/processor received which data, and for what purpose.
- Deletion method: API, dashboard, support request, batch export, or contractual process.
- Response SLA, retries, and confirmation evidence.
- Deletion handling in vendor backups, where valid information exists.
- Cases where direct deletion is impossible and escalation mechanisms.

Use dedicated adapters per vendor deletion step; when tracking ACKs, distinguish "API request accepted," "processing," and "deletion confirmed." A `202 Accepted` from an async API does not mean all data is already deleted.

For files already exported to external recipients, technical means to recall every copy may not exist. Reflect realistic limitations and contractual commitments honestly rather than claiming absolute coverage.

## 26. Observability and SLOs for Data Deletion

A dashboard should answer:
- How many deletion requests are received, running, completed, or on hold?
- Which services/assets are lagging?
- Which requests are approaching or past deadlines?
- How many derived copies remain unconfirmed?
- Are commands stuck in outboxes, brokers, DLQs, or vendor steps?
- Has any deleted data reappeared after replays/restores?
- Do retention jobs finish before policy deadlines?

Suggested metrics:

| Metric | Meaning |
|---|---|
| `deletion_requests_total` | Total requests by status/type (low cardinality) |
| `deletion_steps_pending` | Steps awaiting confirmation |
| `deletion_end_to_end_duration_seconds` | Latency distribution across full requests |
| `deletion_oldest_pending_age_seconds` | Age of the oldest waiting request |
| `retention_expired_records_count` | Eligible records not yet processed |
| `retention_backlog_age_seconds` | Delay past expiration time |
| `deletion_events_retry_total` | Retry counts by service/error class |
| `deletion_dlq_count` | Tasks routed to DLQ |
| `deletion_reconciliation_mismatch` | Copies that should be deleted yet were still found |
| `deletion_restore_replay_pending` | Markers awaiting reapplication after restore |

**Never put subject IDs, emails, or random request IDs into metric labels** due to high cardinality and leak risk. Use access-controlled logs/traces for per-request investigation while keeping sensitive content minimal.

### SLOs must define scope

Example SLO:
- 99% of valid deletion requests complete data removal **across managed active systems** within X time after eligibility is confirmed.
- 100% of requests must not close as `COMPLETED` while any required step lacks an ACK or valid exception.
- Retention backlogs stay within defined bounds.
- Deleted data does not reappear via replays/restores in system tests.

Value X, scope, and criteria must come from actual business/legal requirements. Never conflate a "delete from DB in 1 hour" SLO with a promise to "erase every copy including backups and user devices in 1 hour."

## 27. Testing Deletion Correctness

Do not test only the happy path "DELETE database returns 204." Minimum test scenarios:

| Scenario | What Must Be Proven |
|---|---|
| Standard profile deletion | Source record handled properly, workflow reports clear outcome |
| Search index retains copy | Document deleted/redacted, search API no longer returns data |
| Redis/L1 still holds data | Stale sensitive copy is never served once deletion conditions apply |
| Old `CustomerUpdated` arrives after `Deleted` | Version/tombstone prevents recreation |
| Duplicate deletion command | Consumer is idempotent with no bad side effects |
| Outbox publish fails | Command is not lost; dispatcher can resend |
| Downstream service is down | Step continues retrying and deadlines are monitored |
| Deleting versioned S3 object | Correct versions/replicas and policies handled |
| DLQ retains stale message | Cleanup policy or guard prevents replay from resurrecting data |
| Backup restored from pre-deletion point | Deletion ledger/tombstones reapplied before opening traffic |
| Active legal hold | Held asset is not deleted; status accurately reported |
| Hold released | Workflow resumes retention evaluation and deletes properly |
| User changed email/ID | Assets located via stable subject reference/lineage |
| Warehouse refresh/rebuild | Deleted data does not return to read models |
| Vendor returns 202 Processing | Never marked complete until confirmation criteria are met |
| Retention job runs concurrently with updates | Newly extended data is not mistakenly deleted |
| High-volume batch | Does not cause unacceptable lock or replication lag |
| Repeated deletion requests | Business-key idempotency preserved |

At the integration layer, use compatible databases/brokers/caches to verify transactions and idempotency. At the E2E layer, exercise a critical cross-service deletion flow: create data, spawn copies, submit deletion, poll with a deadline for completion, and query both source and derived endpoints to confirm.

Never use fixed `Thread.sleep` as proof a distributed system has synced. Assert explicit postconditions with reasonable deadlines and log which steps remained incomplete on timeout.

## 28. Incident Handling and Recovery

When a deletion workflow gets stuck:
1. Identify `request_id`, `policy_version`, deadline, and pending steps.
2. Inspect owner service, message lag, outbox, retries, and DLQs.
3. Inspect actual target state via appropriate read-only methods; never fire blind DELETEs at many records when mappings are unclear.
4. If retry commands are idempotent and business conditions remain valid, replay from saved state.
5. If mappings are missing or conflicting holds exist, transition to an investigation state while keeping minimal evidence.
6. After fixing, run reconciliation and verify data does not reappear from stale events.
7. Close the incident with impact, resolution duration, root cause, and preventive improvements.

**Never use a backup restore to "undo" a confirmed deletion** if doing so restores unauthorized data. When disaster recovery forces a restore, reapply the deletion ledger before serving traffic.

## 29. Complete Example: Closing a Customer Account

### Context

Customer Service owns personal profiles. Order Service holds transaction-necessary info. Search Service holds lookup documents. Notification Service holds contact addresses. Analytics stores events and marts. Object Storage holds avatars and export files. Redis is a shared cache.

Requirement: when an account becomes eligible for closure and deletion, the system must stop using unneeded data, handle copies, and avoid corrupting transaction history required to be retained.

### Step A — Classify scope

| Asset | Illustrative Action | Conditions |
|---|---|---|
| Customer profile | Delete profile info or record | After checking obligations/holds |
| Order customer snapshot | Strip unneeded contact fields, keep valid transaction portion | Per Order policy |
| Search customer document | Delete document or redact | Prevent reindexing from stale events |
| Notification contact | Delete subscriber/contact | Prevent new campaigns from sending |
| Redis/L1 cache | Evict/invalidate/version bump | Prevent serving stale copies |
| Avatars / export files | Delete relevant objects/versions | Account for versioning/retention |
| Analytics raw and marts | Delete/anonymize scoped parts | With lineage and backfill guards |
| Backups | Expire on schedule with restore guard | Do not claim physical erasure without proof |
| Vendor records | Submit request and track confirmation | Per contract/capability |

Concrete decisions cannot be inferred from asset names alone; they require valid policies and retention bases.

### Step B — Orchestration

~~~text
User authorized deletion request
     |
     v
Coordinator creates request + outbox
     |
     v
Account status = RESTRICTED
     |
     +--> Customer delete/redact
     +--> Order policy-specific redaction
     +--> Search delete + tombstone
     +--> Notification delete + suppress future use
     +--> Redis/cache invalidation
     +--> Object-store version cleanup
     +--> Warehouse deletion propagation
     +--> Vendor erasure request
     |
     v
Every required step ACK or documented hold
     |
     v
Reconciliation: no active copy within scope
     |
     v
Close request with explicit backup/exception status
~~~

### Step C — Measure and reconcile

Basic verifications:
- Customer API no longer returns the deleted profile.
- Search and caches no longer serve the same data.
- Order Service retains only fields permitted by retention policy.
- Business-facing warehouse queries return no scoped records.
- Files/objects and vendors have corresponding confirmations.
- Replaying old events does not recreate the profile.
- Restoring snapshots from before deletion runs the marker-reapplication step.
- Deletion requests do not close while any required step remains pending.

### Step D — Report accurately scoped results

Distinguish:
- **REQUEST_ACCEPTED:** request received and authenticated.
- **ONLINE_DELETION_COMPLETED:** active in-scope stores processed and reconciled.
- **EXCEPTIONS/RETENTION_REMAINING:** legally retained data or backups awaiting expiration, with timelines/procedures.
- **REQUEST_CLOSED:** policy-defined completion criteria satisfied with evidence.

Never replace all of these with a blanket "all data completely deleted" message when unverified copies still remain.

## 30. Common Mistakes

**Deleting only at the source service.** Caches, indexes, events, analytics, files, and vendors may retain copies. Inventory and asset-level workflows are required.

**Treating soft delete as erasure.** `deleted_at` only hides logically if every query obeys it; physical data remains readable. Design final policy-compliant actions.

**Assuming TTL is always enough.** TTL does not guarantee prompt deletion, especially upon revocation or for sensitive data. Combine invalidation, versioning, and read-path guards.

**Putting PII into deletion events and audits.** The deletion workflow inadvertently creates fresh copies of data being erased. Pass minimal references and keep minimized evidence.

**Ignoring event ordering.** A stale `CustomerUpdated` can recreate documents after deletion. Use lifecycle generations/tombstones and version checks.

**Checking only broker publish success.** Publishing does not prove consumers executed deletions. Require per-step ACKs and reconciliation.

**Overlooking DLQs and outboxes.** Failed or replayed messages can contain PII and recreate copies. Apply retention/cleanup to these stores too.

**Marking complete on vendor 202 responses.** Accepted/processing differs from confirmed completion. Track actual status or bound commitments clearly.

**Arbitrarily deleting immutable backups.** Can break recoverability or violate mandatory retention. Govern backup schedules, encryption, access, and restore guards.

**Failing to reapply deletions after restore.** Old snapshots bring deleted data back. Maintain an independent ledger/replay and verify before traffic resumes.

**Deleting millions of rows in one transaction.** Causes locks, WAL/replication lag, and downtime. Batch, partition, and rate-limit.

**Using email as the cross-service deletion key.** Emails can change, be recycled, and contain PII. Use opaque stable IDs and data lineage.

**Ignoring legal holds.** Deleting data required to be kept can cause severe consequences; keeping everything forever is also wrong. Enforce per-asset policies with approvals.

**Forgetting dev/test data and exports.** Production copies may sit in lightly controlled environments. Restrict copying and apply matching lifecycles.

**Reporting "100% erasure" without proof.** State handled scope, exceptions, and copies remaining under retention.

## 31. Design and Implementation Checklist

- [ ] Data inventory and lineage identify where sources, copies, and derived data live.
- [ ] Every data asset has an owner, purpose, retention trigger, duration, action, and policy version.
- [ ] Policies are confirmed against applicable obligations; exceptions/legal holds have scope and owners.
- [ ] Deletion requests enforce authentication and authorization.
- [ ] Deletion requests carry stable IDs, idempotency, and durable state.
- [ ] Data-owning services execute commands within their own boundaries.
- [ ] Outboxes/brokers implement retries, idempotent consumers, dead-letter handling, and reconciliation.
- [ ] State/version/tombstones prevent stale updates or replays from recreating data.
- [ ] L1 caches, Redis, gateways/CDNs, and clients meet allowed staleness constraints.
- [ ] Search indexes, read models, warehouses, and feature stores have deletion or redaction paths.
- [ ] Object storage handles versions, lifecycles, replication, and exports.
- [ ] Event payloads, logs, traces, and audits are minimized with dedicated retention.
- [ ] Backups enforce retention, access control, and restore procedures that reapply deletions.
- [ ] Third-party systems are inventoried with request/confirmation tracking and escalation.
- [ ] Batch deletion uses checkpoints, rate limits, lock handling, and resume capability.
- [ ] Each step enforces ACKs/postconditions without closing workflows prematurely.
- [ ] Metrics cover deletion lag, backlogs, retries, DLQs, holds, and violation alerts.
- [ ] Tested against races, duplicates, out-of-order events, restores, cold caches, and failures.
- [ ] Evidence is retained sufficiently for audits without storing unnecessary sensitive payloads.
- [ ] Completion notices accurately report scope, exceptions, and backup status.

## 32. Practice Exercise

A multi-tenant SaaS system includes Customer Service, Billing Service, Search Service, Notification Service, Analytics Service, PostgreSQL, Redis, Kafka, object storage, and an external email delivery service. A customer requests account closure while:
- Search index still holds the old email.
- Kafka has a delayed `CustomerUpdated` message.
- One pod's local cache/Redis holds the profile.
- Analytics warehouse built dimension tables via CDC.
- Object storage has versioning enabled and holds export files.
- Billing must retain part of transaction data under applicable policy.
- Backups exist from before the deletion request.
- The email provider only confirmed asynchronous acceptance of the deletion request.

Design:
1. Data inventory and lineage for the copies listed above.
2. Retention policies distinguishing profiles, transactions, logs, events, exports, and backups.
3. Deletion request schema with statuses and idempotency keys.
4. Outbox/command flow to service owners.
5. How Search prevents the stale `CustomerUpdated` from recreating the document.
6. How cache invalidation prevents cache loaders from rewriting the profile post-deletion.
7. Handling for object versions and the unconfirmed email provider.
8. Procedure to reapply deletions after a backup restore.
9. Reconciliation queries and evidence needed to close the request.
10. Metrics and alerts to detect deletion SLA violations.

Explain why a single SQL DELETE statement and an immediate "completed" notification right after publishing an event fail to solve cross-microservice data governance.

## Conclusion

In microservices, **data retention and deletion are responsibilities spanning the entire lifecycle and every copy**. A record deleted at its source can live on in caches, search, events, analytics, file exports, backups, or external systems. Reliable solutions start with inventories, lineage, and data-category retention policies; continue with stateful deletion workflows, clear owners, events/outboxes, idempotency, versions/tombstones, and reconciliation; and conclude with governed backups, exceptions, and execution evidence. The goal is to meet obligations and data purposes with honestly described scope and assurances, rather than merely running a DELETE command.

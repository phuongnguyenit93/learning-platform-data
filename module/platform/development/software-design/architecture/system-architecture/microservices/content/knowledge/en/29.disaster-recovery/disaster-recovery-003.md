# Backup, Recovery, and Verifying Copy Usability

> **Topic:** Software Design · System Architecture · Microservices  
> **Knowledge Area:** Disaster Recovery  
> **Objective:** Design a verifiable backup and restore strategy for multi-service systems, clearly distinguishing "a copy was created" from "business services and data were restored within committed RPO/RTO".

## 1. Why Having Backups Does Not Guarantee Recoverability

Suppose an e-commerce platform runs **Order Service**, **Payment Service**, **Inventory Service**, **Notification Service**, PostgreSQL, Kafka, object storage, and a Kubernetes cluster.

One day, the primary deployment region suffers a severe outage or an admin account is compromised. The organization sees dashboards reporting **backup_success=1** for 30 straight days, yet during recovery discovers:

- Backup files exist, but are truncated or unreadable.
- The database copy is too old; WAL/binlogs needed for point-in-time recovery were deleted.
- Backups are encrypted, but the decryption key resided in the lost region.
- A database copy exists, yet object storage holding invoices/images/attachments is missing.
- PostgreSQL restores cleanly, yet the current application is incompatible with the old schema.
- Services were restored to inconsistent points in time; Order shows paid, Payment shows unconfirmed.
- Kafka consumers reprocess already-handled events and trigger duplicate emails or business actions.
- Backups were stored under the same account/admin permissions as production, so the attacker deleted the backups too.
- Restoration succeeds technically, yet DNS, secrets, certificates, or configs are missing to serve traffic.

**Backup success only states that a copy creation step reported completion.** It does not prove the copy is intact, decryptable, supported by the current software version, business-consistent on restore, or achievable within the committed recovery time.

> **Pragmatic definition:** A backup is valuable when it can be used to rebuild an acceptable system state, within allowed time and data loss bounds, using a rehearsed process with test evidence.

## 2. Distinguishing Backup, Replication, High Availability, and Disaster Recovery

| Concept | Solves | Does not guarantee |
|---|---|---|
| **Backup** | Retains data/system definitions at one or more points in time for recovery | Automatic failover or fast restore capability |
| **Replication** | Copies changes from source to replicas, reducing data latency | Protection against accidental deletion or corrupted data replicating across |
| **High Availability (HA)** | Continues serving when a component/node/zone fails | Recovery from logic errors or full-region loss within defined RPO |
| **Disaster Recovery (DR)** | Restores business capability after broad outages or data loss | Zero data loss without consistent design |
| **Archive** | Long-term data retention for analytics/compliance | Usability for restoring live application state |
| **Snapshot** | Captures resource state at a point in time | Application consistency or ability to run in a new environment |

For example, PostgreSQL standby replication enables failover when the primary node dies. Yet if a migration accidentally deletes 10,000 orders, the delete can propagate to the standby almost instantly. **Versioned/PITR backups** are needed to roll back prior to the erroneous action.

Similarly, multiple cross-region object storage replicas improve durability, yet if replication also copies delete markers or ransomware-encrypted objects, replication alone does not provide an **independent recovery point**.

**Never equate a running replica with a backup capable of traveling back in time.**

## 3. RPO and RTO Are Recovery Contracts

Two mandatory design metrics:

- **RPO — Recovery Point Objective:** the maximum amount of data the organization accepts losing, measured as the gap between the recoverable state and the incident timestamp. A 5-minute RPO does not guarantee only 5 minutes will be lost unless the system proves its backup/replication chain.
- **RTO — Recovery Time Objective:** the target duration to restore the defined service level after an incident. A 1-hour RTO could mean "API accepts new orders" or "all historical reporting works"; criteria must be stated explicitly.

Example:

~~~text
09:00  base backup completed
09:40  last WAL shipped to standby store
09:45  primary region completely lost
10:30  database restored, application ready

Restore point:     09:40
Incident time:     09:45
Data loss window:  approx. 5 minutes (measured RPO, assuming clear timeline)
Recovery elapsed:  approx. 45 minutes (measured RTO)
~~~

**Backup start time, end time, and last durably persisted data time** are distinct timestamps. For an ongoing backup, do not treat job completion time as the recovery point unless that backup type guarantees consistency at that timestamp.

### 3.1. Business Tiering Example

| Component | Illustrative target RPO | Illustrative target RTO | Rationale |
|---|---|---|---|
| Payment ledger and reconciliation | Very low RPO per business policy | Restore critical path early | Monetary transactions cannot be easily lost |
| Order database | Few minutes, per policy | Under a few hours | Orders and statuses must be durable |
| Inventory | Aligned with reconciliation design | Aligned with order-taking capability | Can reconcile stock from other sources in some models |
| Product catalog | Can be longer if source data is rebuildable | By priority | Rebuildable from upstream source |
| Redis cache | Can have long RPO or regenerate | Typically recovered via cache warm-up | If cache-only, not the source of truth |
| Search index | Rebuildable from DB/event log | Depends on data volume | Derived data unless holding unrebuildable state |

Numbers in this table are **tiering examples only**, not universal standards. RPO/RTO must be approved by business owners alongside operations, security, and legal requirements.

### 3.2. RPO/RTO at the Dependency-Chain Level

The Payment API may become ready in 10 minutes yet still cannot process anything if database credentials, DNS, or the ledger have not recovered. **Business RTO** must cover the dependency chain required for real user journeys, not just how fast one Pod turns Running.

## 4. Inventorying "What Data Needs to Be Recovered"

Before choosing backup tools, map assets and relationships:

~~~text
Order Service
  ├── PostgreSQL (orders, order_items, outbox)
  ├── Object storage (invoice PDF, attachments)
  ├── Kafka events / offsets / schemas
  ├── Secrets & encryption keys
  ├── Config & deployment manifests
  └── External payment provider references

Payment Service
  ├── Payment DB / ledger
  ├── Provider transaction IDs
  ├── Reconciliation state
  └── Idempotency records

Shared platform
  ├── Kubernetes manifests / cluster bootstrap
  ├── DNS, certificates, IAM, NetworkPolicies
  ├── Artifact registry / immutable images
  └── Monitoring, alerting, runbooks
~~~

Not every item needs the same backup method:

- **Sources of truth** like order/payment DBs need consistent, historical, restorable backups.
- **Derived data** like search indexes can be rebuilt if sources suffice and RTO permits.
- **Secrets/keys** need outage-surviving mechanisms, access controls, and rotation.
- **Infrastructure definitions** are usually versioned in Git/IaC, yet must be bootstrappable even if Git/registry/SSO are down.
- **External dependencies** like payment gateways cannot be "backed up" on your side; retain provider transaction IDs and reconciliation processes.

**A backup of Order DB is not equivalent to backing up the entire ordering capability.**

## 5. Classifying Backup Techniques

### 5.1. Full Backup

Creates a copy of all data in the chosen scope. Straightforward during restore, yet can be costly in time, I/O, and storage.

### 5.2. Incremental Backup

Stores only changes since the latest referenced backup per tool mechanics. Less data per run, yet restoring can require multiple segments/chains. If one link breaks, recoverability is impacted.

### 5.3. Differential Backup

Stores changes relative to a baseline full backup. Restoring typically requires the full plus one appropriate differential; differential size can grow over time. Naming and semantics vary across vendors.

### 5.4. Logical Backup

Exports data at the database object/SQL/logical record level, such as **pg_dump** for PostgreSQL. Suitable for certain migrations, selective schema/table restores, and data inspection. However, on large DBs it can take a long time, omits cluster-level configs/roles/tablespaces unless planned, and **does not replace a physical PITR strategy with WAL**.

### 5.5. Physical Backup

Copies data and required structures at the storage/DB engine level, coordinated with consistency mechanisms—for example, **PostgreSQL base backup + WAL archives**. Suited for large cluster restores and configurable PITR, yet imposes strict version/engine compatibility and storage requirements.

### 5.6. Storage Snapshot

Volume/block snapshots can be fast, yet a **crash-consistent** snapshot does not automatically ensure applications flushed buffers, cross-disk transactions, or multiple databases share the same logical point. Use quiesce/backup-mode/application-aware snapshot mechanisms supported by the DBMS.

### 5.7. Continuous Backup / Log Shipping

Uses **WAL** (PostgreSQL), **binary logs** (MySQL), or suitable change logs to provide closely spaced recovery points. However, the log chain, base backup, and metadata must be **complete and compatible**; missing one segment can prevent restoring to the desired point.

**Choose by workload:** data size, RPO, RTO, restore capability, and long-term cost. Do not merely add hourly snapshots and assume a 1-minute RPO is satisfied.

## 6. Consistent Backups: A Complete File Is Not Always a Valid State

At least three levels of consistency must be distinguished:

1. **Crash-consistent:** equivalent to system state after power loss; the DB engine may need redo/recovery from logs.
2. **Application-consistent:** application/DB coordinate so the snapshot reflects a valid state per its protocol.
3. **Business-consistent:** business relationships across multiple services/data sources do not conflict or have clear reconciliation procedures.

For example, Order Service using a **transactional outbox**:

~~~text
Transaction Order DB:
  INSERT orders(id=O1001, status=CONFIRMED)
  INSERT outbox(event=OrderConfirmed, aggregate_id=O1001)
COMMIT
~~~

The Order DB backup must capture **the same transaction state**: either both records or neither. Copying data files while PostgreSQL is writing without a proper backup protocol can yield an unusable copy.

Across **Order DB vs Payment DB**, two separate sources cannot naturally share one transaction. If each DB is backed up at a different point, recovery requires reconciliation workflows, idempotent event processing, and checking payment provider status.

**Multi-service consistency is a business problem that cannot be solved merely by scheduling every database backup at the same clock hour.**

## 7. PostgreSQL: Verified Logical Backup and Restore

Illustrative example for a database **`shop_orders`**. Use a client tool compatible with the PostgreSQL server and least-privilege credentials.

~~~bash
# Custom format backup to inspect TOC and select items during restore.
pg_dump \
  --host=orders-db.internal.example \
  --username=backup_reader \
  --dbname=shop_orders \
  --format=custom \
  --file=shop_orders_2026-11-12.dump

# Inspect the table of contents / objects inside the archive.
pg_restore --list shop_orders_2026-11-12.dump
~~~

**`pg_restore --list` only proves the archive is readable up to listing its structure**; it does not prove data restores cleanly, relationships are intact, or the application can run.

Restore into a **separate test database**:

~~~bash
createdb \
  --host=restore-db.internal.example \
  --username=restore_operator \
  shop_orders_restore_test

pg_restore \
  --host=restore-db.internal.example \
  --username=restore_operator \
  --dbname=shop_orders_restore_test \
  --no-owner \
  --exit-on-error \
  shop_orders_2026-11-12.dump
~~~

**Operational notes:**

- Commands illustrate the workflow; hostnames, roles, permissions, extensions, and DB versions must match your actual environment.
- Never run restore into a live production database without an approved plan and maintenance window.
- Large datasets may require parallel restore, disk capacity, WAL space, maintenance, or other tuning.
- Back up/restore **roles, privileges, extensions, ownership, tablespaces, sequences, and cluster-level configs** when required; a single-DB `pg_dump` does not automatically include cluster-wide objects.
- Dumps read a consistent snapshot per PostgreSQL's mechanism, yet do not guarantee consistency with object storage/Kafka/Payment DB at the same business point.
- Use secure connections and never hardcode passwords in command lines or logs.

After restore, still execute **schema validation, business queries, integration tests, and row count/relationship checks**.

## 8. PostgreSQL: Physical Backup and Point-in-Time Recovery (PITR)

For large databases and low RPO, a common strategy:

~~~text
PostgreSQL primary
    |
    +--> Physical base backup (valid)
    |
    +--> WAL archiving / streaming archive
              |
              v
      Offsite protected backup store
              |
              v
Restore base backup + replay WAL to recovery target
              |
              v
Database at chosen time T
~~~

Suppose an accidental deletion happens at **10:22:15**. With a base backup and continuous WAL sufficient to replay up to before that moment, a recovery target such as **10:22:14** can be selected per engine capability and timeline precision. Do not assume events within the same second can always be separated by timestamp; real recovery requires identifying the right transaction/timeline.

Prerequisites:

- Complete base backup created via a PostgreSQL-supported procedure.
- Sufficient WAL archives with no gaps.
- Recorded system identifier, timeline, PostgreSQL version, and compatible backup metadata.
- Independent backup store with integrity, least privilege, and appropriate retention.
- Tested restore instructions/version pins; do not rely on outdated options from another PostgreSQL version.
- Disk capacity, CPU, and I/O sufficient to **restore + replay WAL** within RTO.
- After recovery completes, verify data and applications before switching traffic.

**PITR does not automatically guarantee RPO = 0:** data after the last WAL safely persisted outside the failure domain can be lost. Measure **WAL archive lag**, actual recovery-point age, and archive failure counts.

## 9. MySQL, SQL Server, and Other Engines

Each DBMS has its own mechanisms:

- **MySQL/InnoDB:** logical dumps fit certain scales; physical backups and binlogs can support PITR when properly configured. Check consistency with tables using other engines, replication, GTID, binary log retention, and version compatibility.
- **SQL Server:** full/differential/log backups and recovery models govern point-in-time recovery; a broken log chain impairs restore targets.
- **MongoDB/NoSQL:** snapshots, oplog/continuous backups, or cloud-native tools per engine, shard/replica-set specifics; ensure cluster-wide consistency via supported methods.
- **Managed databases:** offer provider-managed automated backups/PITR/snapshots, yet you must verify actual retention, off-region copies, delete permissions, restoration endpoints, and account/region limits. **Enabling managed backups does not by itself prove recoverability.**

Avoid copying file-level restore instructions from one engine to another. Backup formats, point-in-time semantics, versions, and restore paths all differ.

## 10. Object Storage and Attachments

An order might store a database row pointing to:

~~~text
orders.invoice_object_key = "invoices/2026/11/O1001.pdf"
~~~

If only the database is restored while object storage is lost, the Order API may return valid metadata yet **invoices cannot be opened**.

An object storage backup plan must specify:

- Which buckets/prefixes are sources of truth vs. derived data.
- Versioning, retention, lifecycle, and delete markers.
- Cross-region/account copies when independence from shared outages is needed.
- Object Lock/immutability/WORM as supported by the provider.
- Encryption keys and IAM permissions to read copies.
- Object metadata, content types, checksums, and ACLs/policies needed by applications.
- Inventory checks for object counts, total bytes, checksums, and missing keys.
- Recovery procedures when the database and object storage are at different timestamps.

**Object replication is not necessarily equivalent to delete-proof backup.** If deletes also replicate, version history/immutable retention or another independent mechanism is required to roll back prior to the incident.

A good test goes beyond listing objects: restore a sample set, open contents using test application credentials, and verify checksums and database links.

## 11. Kafka and Event-Driven State

Kafka stores event logs; retention and replication help, yet this does not automatically constitute a complete DR backup for the entire system.

Examine separately:

- **Topic data:** partition logs and retention/compaction policies.
- **Topic configuration:** partitions, replication factor, ACLs, retention, cleanup policies.
- **Schema contracts:** schema registry, subjects/versions, and compatibility settings if used.
- **Consumer positions:** offsets/checkpoints and business processing state.
- **External side effects:** whether payment/email/fulfillment already occurred.
- **Transactional outbox/inbox:** DB-coupled records and replay mechanisms.
- **Connectors:** separate configs and offsets if using Kafka Connect.

If Order DB restores to 10:20 while Kafka retains events up to 10:40, consumers can reprocess unmatched events. If Kafka restores to an older point than the DB, some events may be re-emitted or missing.

Measures:

1. Identify the **source of truth** for each piece of information.
2. Attach **eventId**, aggregateId, and idempotency records.
3. Run post-recovery reconciliation to find mismatched transactions/side effects.
4. Keep schema versions long enough to decode events still within retention.
5. Specify when to reset consumer offsets, backfill, or re-publish.
6. Never "replay all events" onto production without understanding side-effect consequences.

**Replayability does not replace recovery testing against business contracts.**

## 12. Redis/Cache: Distinguish Cache from Source of Truth

If Redis only caches data rebuildable from PostgreSQL, you may choose **not to back up the entire cache**, accepting cache misses and controlled warm-up. However, account for sudden load spikes hitting the database while the cache is empty.

If Redis holds **session state, rate-limit counters, delayed jobs, locks, or business data stored nowhere else**, evaluate per type whether loss is acceptable and how to recover/synchronize it.

Notes:

- Redis replication does not protect against logical deletion.
- RDB/AOF or managed backups have differing durability/consistency properties.
- Restoring session/token state can affect logins, logouts, revocation, and security.
- A lock written before the disaster may no longer be valid after restore; appropriate lease/fencing tokens are needed.

**Never treat every key-value store as "just a cache" when it actually holds unique state.**

## 13. Kubernetes: Backing Up Apps Does Not Equal Backing Up the Cluster

Kubernetes has multiple state layers:

~~~text
Git / IaC / Helm / manifests
        |
        v
Cluster control-plane objects
        |
        +--> Deployments, Services, ConfigMaps, RBAC...
        |
        +--> Secrets (protected separately)
        |
        +--> PVCs / CSI volumes
        |
        +--> External databases, buckets, brokers
~~~

**etcd backups** can help restore control-plane state in some self-managed Kubernetes setups, but do not automatically back up data inside **PersistentVolumes**, external databases, or object storage. Restoring etcd is sensitive, requires version/control-plane-specific runbooks, and can cause harm if applied to a running cluster.

Tools like **Velero** can back up Kubernetes resources and, with supported plugins/mechanisms, volumes. **Never assume "backed up the namespace" means every byte of every PVC is covered.** Verify snapshotters, CSI support, storage classes, included volumes, and out-of-scope objects.

A combined strategy may include:

- **IaC/GitOps:** rebuild cluster/networking/IAM from reviewed definitions.
- **Kubernetes manifests:** apps, services, routing, RBAC, policies, and custom resources needing recovery.
- **Persistent storage:** database-aware backups or consistent volume snapshots.
- **External services:** separate plans for DBs, brokers, buckets.
- **Secrets/keys:** provisioned from an independent recoverable source.

RTO must include **time to provision a new cluster**, configure networking/certificates, restore data, roll out applications, and verify business flows.

## 14. Secrets and Encryption Keys Are Part of DR

An encrypted backup is useful only if the right **decryption key** can be retrieved during a disaster. Yet uncontrolled key copying undermines security.

Design:

- Key ownership, policies, and identities permitted to decrypt.
- KMS/HSM or key escrow per organizational requirements, with a plan if the original account/region is lost.
- Appropriate encryption-at-rest and encryption-in-transit.
- Rotation and how to decrypt older backups after keys have rotated.
- Separating backup writer permissions from delete/disable-immutability permissions.
- Least-privilege **restore operator** permissions and approval gates when accessing sensitive data.
- Never storing decryption secrets alongside backups or in CI logs.
- Testing restores using the exact DR identity/permissions, not just super-admin.

A common mistake is **placing database backups in region B while the KMS key exists only in region A**, or the recovery account lacking permission to use the key. Catch this in restore drills, not during an incident.

## 15. Protecting Backups Against Ransomware and Admin Mistakes

A common policy is **3-2-1**, or the **3-2-1-1-0** variant:

- **3:** at least three copies of critical data, including production as defined.
- **2:** stored across at least two sufficiently independent media/storage systems.
- **1:** at least one copy outside the primary failure domain.
- **Additional 1:** one offline or immutable/air-gapped copy per the threat model.
- **0:** aiming for zero undetected errors after verification and restore testing, **not an absolute claim that errors are impossible**.

More important than counts is **true independence**. Two buckets in two regions under the same credential allowed to delete all versions share a failure mode. Likewise, snapshots in the same account or control plane can all be deleted if the account is compromised.

Measures:

1. Back up to an independent account/project where appropriate.
2. Separate **write/append** IAM permissions from **delete/alter retention**.
3. Use object immutability/WORM and retention locks where supported and configured properly.
4. Monitor policy changes, delete permissions, access history, and backup failures.
5. Protect backup catalogs, manifests, encryption keys, and runbooks.
6. Test losing production account access and restoring with the DR identity.
7. Maintain sensible retention: prevent a buggy cleanup job from deleting every copy.

**Immutability must also be tested:** can a copy inside its protection window truly not be deleted by an account holding everyday operational privileges?

## 16. Building a Reliable Backup Pipeline

Sample pipeline:

~~~text
Define dataset + RPO + policy
          |
          v
Authenticate backup workload
          |
          v
Start backup / capture consistent point
          |
          v
Stream/copy to protected destination
          |
          v
Complete required logs/WAL and metadata
          |
          v
Validate integrity, sizes, checksums, catalog
          |
          v
Record immutable manifest + recovery point
          |
          v
Apply retention safely
          |
          v
Schedule restore verification
          |
          v
Alert on lag, gaps, corruption or missing evidence
~~~

Each backup job should have an **immutable ID** and metadata linking source dataset, logical time, schema/software version, storage location, encryption key reference, size, checksum, retention, and verification outcome.

Never mark status **COMPLETED** upon initiating an upload before verifying writes actually finished, especially with multipart uploads or asynchronous snapshot APIs.

**Do not wait until backups succeed to think about restores:** restore duration, dependency count, and access permissions must be designed from the start.

## 17. Backup Manifests as Essential Evidence

Illustrative manifest example:

~~~json
{
  "backupId": "order-prod-2026-11-12T010000Z",
  "service": "order-service",
  "dataset": "orders-postgresql",
  "environment": "production",
  "region": "primary-region",
  "engine": "postgresql",
  "engineMajorVersion": 16,
  "backupType": "physical-base-plus-wal",
  "startedAt": "2026-11-12T01:00:00Z",
  "completedAt": "2026-11-12T01:18:00Z",
  "recoverableThrough": "2026-11-12T01:17:30Z",
  "storageLocation": "protected-offsite-store/example-backup-id",
  "integrityVerified": true,
  "restoreTestReference": "dr-test-2026-11-12-007",
  "encryptionKeyReference": "kms-key-alias-example"
}
~~~

**All values here are illustrative.** A manifest self-declaring **`integrityVerified=true`** proves nothing unless backed by verification tool outputs, signatures/provenance, or trusted job logs. In particular, **`recoverableThrough`** must reflect the actual recovery boundary from the backup/WAL chain, never blindly copying **`completedAt`**.

Additional useful fields:

- Object count and total bytes.
- Verified source–destination hashes/checksums.
- Backup catalog version.
- Retention expiry and immutability status.
- Restore tool/client version used.
- Dataset snapshot/transaction ID if provided by the DB.
- Results of logical checks and application smoke tests.
- Owner, ticket, runbook version, and cost.

The manifest answers **"which copy?", "where?", "what is needed?", "until what point can it recover?", and "has it been verified?"**.

## 18. Checksum Checks Are Necessary but Insufficient

Verification levels with increasing value:

| Level | Check | Detects | Does not prove |
|---|---|---|---|
| **0. Job signal** | Backup task reports success | Copy step reported no error | Data completeness/restorability |
| **1. Inventory** | Files/objects exist, reasonable size | Missing files, incomplete uploads | Whether files are readable |
| **2. Integrity** | Checksums/hashes, backup catalog, format verify | Checked corruption or mismatches | Decryption and complete restore |
| **3. Restore boot** | Spin up DB/volume from backup in isolated env | Backup reads/restores and DB engine boots | Business logic and cross-service links are right |
| **4. Data validation** | Constraints, row counts, sample checks, reconciliation | Observable data loss/corruption or broken relations | Entire API/workflows are usable |
| **5. Application validation** | Deploy compatible app version, smoke/integration | App boots, queries and key flows work | Large-scale RTO performance |
| **6. Full DR exercise** | Rehearse infra provisioning, restore, DNS, traffic switch within target window | End-to-end recoverability and measured RTO/RPO | Absolute guarantee for all future incidents |

Running only **`pg_restore --list`** is a partial archive format check; it does not replace a restore drill. Likewise, matching checksums prove the copy was not altered in transit, yet **a logically inconsistent backup still has a valid checksum**.

## 19. Restoring into an Isolated Environment: Standard Flow

A restore test should use **isolated resources** without affecting production:

~~~text
Choose backup + desired recovery time
                  |
                  v
Provision isolated restore environment
                  |
                  v
Obtain decrypt rights and backup media
                  |
                  v
Restore DB/volumes/object data/log chain
                  |
                  v
Start database, complete recovery/replay
                  |
                  v
Validate schema + constraints + row samples
                  |
                  v
Deploy compatible application version
                  |
                  v
Run synthetic business workflows
                  |
                  v
Record RPO/RTO, evidence, failures
                  |
                  v
Destroy test environment and revoke access
~~~

**Isolation means more than a new namespace in the same cluster** if the test contains sensitive production data or risks calling real external providers. A restored Payment Service accidentally connecting to the production payment gateway and re-submitting transactions is a serious incident.

Conditions:

- Restricted network egress with allowlists or fake providers.
- Explicit sandbox DNS/routes.
- Dedicated restore-test credentials without production write permissions.
- Mask/anonymize data when policy requires and technically feasible, while preserving enough data traits to verify correctness.
- Do not auto-start schedulers/consumers causing side effects prior to checks.
- TTL and clean teardown procedures after testing.
- Evidence of read/write permissions matching real DR scenarios.

## 20. Database-Level Verification

Once PostgreSQL finishes restoring, check:

1. Database engine startup and recovery logs show no critical errors.
2. Database catalog/schema matches the expected version.
3. Essential extensions, roles, permissions, and indexes exist.
4. Primary/foreign keys, unique constraints, and check constraints match design.
5. Key tables have plausible row counts and data ranges.
6. Sample records by transaction ID/timestamp are queryable.
7. Sequence/identity values, partition mappings, and time data are unskewed.
8. Key queries have acceptable execution plans/latency.
9. The application under a production-like role can access required objects.
10. No signs of missing WAL chain segments or recovery stopping at the wrong target.

Illustrative SQL invariant checks **assuming matching schemas**:

~~~sql
-- Paid orders must have a confirmation timestamp.
SELECT COUNT(*) AS inconsistent_paid_orders
FROM orders
WHERE status = 'PAID'
  AND paid_at IS NULL;

-- Successful payments must have a provider reference.
SELECT COUNT(*) AS missing_provider_reference
FROM payment_transactions
WHERE status = 'SUCCEEDED'
  AND provider_reference IS NULL;

-- Outbox events referencing orders must have a parent record.
SELECT COUNT(*) AS orphan_outbox_events
FROM outbox_events e
LEFT JOIN orders o ON e.aggregate_id = o.id
WHERE e.aggregate_type = 'ORDER'
  AND o.id IS NULL;
~~~

**This SQL is illustrative, not a migration or standard schema for all projects.** Zero counts on these invariants verify only specific properties; reconciliation with external services and source data is still needed where available.

Checking total row counts can also mislead: a restore missing 100 rows while containing 100 duplicated rows still has the same row count. Use **sample IDs, per-partition/time-range checksums, and business invariants**.

## 21. Application Smoke Test: Is the Data Actually Usable?

Do not conclude a restore succeeded merely because the DB accepts TCP connections. A smoke suite should test real yet safe flows:

- Log in/authenticate using an appropriate identity sandbox.
- Look up an order by ID and read its items/status/currency.
- Query an order with an invoice object; open the file and verify checksum.
- Compute order totals, taxes/discounts under the restored version's rules.
- Read a Payment record and provider reference; **do not initiate real payment transactions**.
- Reconcile inventory with reservations and stock.
- Read unsent events/outbox items and determine consumer resume positions.
- Send a **synthetic message** to a sandbox broker and verify idempotent handling.
- Check API permissions, row ownership, and tenant isolation.
- Check response codes, baseline latency, and absence of leaked secrets/sensitive logs.

Use pre-planted dataset/transaction markers so specific records are known to belong at the recovery point. For example, write a timestamped marker every hour, then measure from the latest recovered marker to the incident timestamp to assess RPO.

An API returning **HTTP 200** is insufficient: it might read stale cache, point at the wrong database, or lack write permissions. Verify **reads**, **controlled writes**, **rollback/cleanup**, and dependency wiring per policy.

## 22. Consistency After Restoring Multiple Microservices

In saga or event-driven flows, one business operation spans multiple sources:

~~~text
Order DB                  Payment DB                 External provider
---------                 ----------                 -----------------
Order O1001 CREATED
                          Payment P901 STARTED
                                                     Charge AUTHORIZED
Order O1001 PAID
                          Payment P901 SUCCEEDED
~~~

If Order DB restores to 10:00, Payment DB to 10:05, and the provider retains all transactions through 10:15, records can diverge. Never apply "restore every database to 10:05 so everything aligns" when timestamps/transactions across systems differ.

Controlled **reconciliation** is required:

1. Pause consumers/workers that produce unsafe side effects.
2. Determine each dataset's recovery point and data gaps.
3. List in-flight business items in the risk window by ID and timestamp.
4. Reconcile external status using **provider transaction/reference IDs**.
5. Use idempotent commands to compensate/complete missing steps.
6. Never automatically re-send Payment authorize when the prior outcome is unknown.
7. Reconcile outbox/inbox, Kafka offsets, DLQs, and duplicate suppression.
8. Audit modified data and approvers.

**Reconciliation differs from blind replay.** A lost event may need re-emission, yet the same payment or email side effect must not execute twice merely because consumer offsets rolled back.

## 23. Verifying Compatibility with Binaries, Schemas, and Configs

Restoring a year-old database under today's application version can fail because many migrations occurred since then.

Retain or trace:

- DB engine/major version and compatible restore tools.
- Schema/migration version of the backup.
- Verified application image digest matching that schema.
- Relevant API/event contract versions.
- Feature flags and required configs at the recovery point.
- **Step-by-step** schema upgrade documentation from the restore point to current release.
- Secrets/keys and certificate chains needed for that version.
- Rollback/roll-forward strategy if schema changes break compatibility.

Example:

~~~text
Backup schema: v26
Current app requires schema: v31

Restore backup v26
   |
   +--> Deploy v26-compatible app to verify data usability
   |
   +--> Apply migrations v27..v31 in test environment
   |
   +--> Validate data invariants & smoke test v31 app
~~~

Never blindly run **Flyway repair**, **drop table**, or destructive migrations just to bypass version mismatches. Every migration must be checked against real data with a halt/recovery plan on failure.

A **schema dump** or Git manifest is insufficient if binary artifacts/dependencies were purged from the registry. DR requires **the ability to retrieve signed artifacts and critical dependencies**.

## 24. Recovering a New Region/Cluster: Infrastructure Is Part of RTO

A DR runbook typically follows dependency order:

~~~text
1. Incident declaration + select recovery strategy
2. Confirm recovery target and trusted backup source
3. Provision network, IAM, DNS, cluster/capacity in DR region
4. Provision storage, DB engine, broker, object buckets
5. Restore base backup + logs + objects
6. Restore encryption keys/Secrets/configs per permissions
7. Deploy compatible app images and contracts
8. Restore/adjust event consumers/offsets
9. Validate consistency, security, business workflows
10. Controlled traffic cutover
11. Monitor + reconcile data gap
12. Record RPO/RTO, decisions, and evidence
~~~

This is an example sequence. Some steps can run in parallel if dependencies allow, yet the **critical path** governing RTO must be clear. For example, a 40-minute DB restore, 50-minute cluster provision, and 20-minute smoke test do not necessarily sum to 110 minutes if independent steps run concurrently.

Frequently forgotten dependencies:

- Ability to log into cloud/IAM when primary SSO fails.
- DNS zone delegation and client-cached TTLs.
- Certificate issuance and secret decryption.
- Container registry and Helm chart versions.
- Payment provider network routes/firewalls/allowlists.
- Kafka topic configs and consumer group offsets.
- Email/SMS/webhook endpoints that must stay **disabled** until intentionally re-enabled.
- Quotas/capacity in the DR region, especially when multiple organizations fail over simultaneously.
- Observability when the primary monitoring stack is also lost.

**Measured RTO must include these dependency steps**, not just database copy time.

## 25. Calculating Recovery Time Instead of Looking Only at Backup Size

Restoring 2 TB of data can take hours depending on network speed, storage read/write throughput, CPU, and log replay. Rough estimate:

~~~text
transfer_time ≈ data_bytes / effective_throughput_bytes_per_second

restore_time ≈ transfer
             + decrypt/decompress
             + database recovery/WAL replay
             + index/validation/application boot
             + cutover
~~~

Do not mechanically sum all steps when concurrency applies. **Effective throughput** is typically lower than nominal bandwidth and can be capped by API quotas, storage IOPS, or restore tools.

Example: 1 TB of data at 200 MB/s effective throughput:

~~~text
1,000,000 MB / 200 MB/s ≈ 5,000 seconds ≈ 83 minutes
~~~

This is only theoretical decimal byte-transfer time. It **excludes decompression, engine restore, WAL replay, validation, or cutover**; a 30-minute RTO is clearly unattainable if the procedure must pull the entire 1 TB over that link.

Consider:

- Incremental backups and PITR restore chains.
- Pre-provisioned snapshots/replicas in the DR region.
- Parallel restore when supported by engine/storage.
- Cold/archive data not needed immediately.
- Restoring **minimum viable service** before full historical reports.
- Pre-provisioning required infrastructure when RTO targets are low.

**Never silently trade data consistency for speed.** Clearly distinguish permitted degraded service from data that must be exact.

## 26. Retention Rules and Data Lifecycle

Retention must balance:

- RPO and PITR capability: keep base backups alongside matching WAL/log chains.
- Ability to roll back prior to logic errors discovered days late.
- Audit/legal requirements.
- Storage cost and restore duration.
- Risk of backups retaining personal data after source data was deleted.
- Immutability and changing retention via approved workflows.
- Backups created under old schemas/engines becoming hard to restore later.

**Illustrative** policy example:

| Type | Example retention | Purpose |
|---|---|---|
| Database base backups | Daily, retain 14–30 days | Recent fault recovery |
| Continuous WAL/binlog | Retain fully for target PITR window | Low RPO, point-in-time recovery |
| Weekly/monthly restore points | Per legal/business policy | Late-detected errors |
| Immutable offsite copies | Duration sufficient per threat model | Counter accidental deletion/ransomware |
| Audit records | Per dedicated retention policy | Auditing/forensics |

Do not apply these numbers if your organization has different obligations. **Retention must never break the backup dependency chain**: deleting a base backup while keeping WAL, or vice versa, can make a time range unrecoverable.

When personal data deletion requests apply, define how they interact with backup lifecycles and restores: data deleted in production may reappear when restoring an older backup. Have policies to re-apply deletions/tombstones and control access per applicable law/policy.

## 27. Backup Frequency Must Derive from Measured RPO

With only a full backup every 24 hours, losing all data since the last backup gives an **actual RPO approaching 24 hours**, not "RPO 0 because the database has replication".

With WAL archiving every few minutes, measure:

- WAL archive successes/failures.
- Last safely archived WAL location/time.
- Minutes between now and actual **recoverable-through** time.
- WAL archive gaps and base backup compatibility.
- Log transport delay, queue backlog, bandwidth.
- Difference between replication ack and durability at a disaster-surviving location.

**Do not only measure "did today's backup job succeed?".** RPO depends on the newest existing, usable recovery point.

A dashboard should show **recovery-point age per dataset**. Alert when crossing a fraction of the RPO budget so issues are fixed before the data-loss window breaches the threshold.

## 28. Monitoring the Backup System Itself

Useful metrics:

~~~text
backup_last_success_timestamp_seconds{dataset,environment}
backup_duration_seconds{dataset,type}
backup_bytes_written_total{dataset,type}
backup_failed_total{dataset,reason}
backup_recovery_point_age_seconds{dataset}
backup_integrity_check_failed_total{dataset}
backup_wal_archive_lag_seconds{dataset}
backup_restore_test_last_success_timestamp_seconds{dataset}
backup_restore_duration_seconds{dataset}
backup_restore_validation_failures_total{dataset,check_type}
backup_retention_expiry_risk{dataset}
~~~

These names are **instrumentation examples**, not guaranteed to exist in every backup tool.

Also track:

- Restore tests executed and pass rates.
- How many backup versions are available and their failure domains.
- Object counts/bytes, storage costs, and API operations.
- Connectivity losses to backup storage.
- Backup encryption/decryption failures.
- IAM/KMS/retention changes and any unauthorized deletion attempts.
- Measured restore-drill RPO/RTO against targets.
- Count of **untested backups** and age since the last restore drill.

Alert on **missing backups, PITR chain gaps, object checksum errors, failed restore tests, undecryptable keys, or recovery-point age exceeding thresholds**. A green upload dashboard means little if restore tests have been failing for weeks.

## 29. Scheduling Restore Drills and Evidence

A tiered testing policy might look like:

| Test tier | Illustrative cadence | Target |
|---|---|---|
| **Integrity validation** | After each backup or per job | Checksums, catalog, all segments present |
| **Automated restore smoke** | Daily/weekly per cost and risk | Restore sandbox DB, query invariants |
| **Application restore exercise** | Weekly/monthly | Boot apps and run synthetic flows |
| **Full DR rehearsal** | Quarterly/semi-annually or per criticality | Multi-service recovery, DNS/cutover, RPO/RTO |
| **Surprise drill/game day** | Per resilience program | Test on-call staff, playbooks, permissions, dependencies |

This is an **illustrative schedule**, not a mandatory frequency. Critical financial systems may test more often; non-critical systems can pick schedules based on business impact.

Each drill should output an **evidence package**:

~~~text
DR Exercise ID: dr-2026-11-12-01
Dataset / service: order-service / shop_orders
Backup ID: order-prod-...
Restore target: isolated recovery environment
Target recovery point: timestamp/LSN...
Actual recoverable point: timestamp/LSN...
Target RPO / actual data loss window: ...
Target RTO / actual elapsed time: ...
Schema, invariant, app smoke: pass/fail + evidence
Object references / event reconciliation: pass/fail
Known limitations / remediation owner / due date: ...
~~~

Never record **"PASS" just because the runbook was read or the backup archive opened**. Passing requires meeting the tier's criteria with matching evidence.

## 30. Commonly Overlooked Failure Test Scenarios

| Simulated failure | Question to answer |
|---|---|
| Full backup missing a segment | Do integrity/canary restores catch it? |
| WAL archive missing 15 minutes | Does the dashboard detect the recovery-point age/gap? |
| KMS key in primary region unavailable | Can the recovery account decrypt from an independent location? |
| Storage bucket accidentally deleted | Is there a truly independent immutable/offsite copy? |
| Ransomware deletes snapshots via primary role | Does the backup writer hold overly broad delete permissions? |
| PostgreSQL restore on wrong version | Is the runbook compatible with tools/engines? |
| DB restored but object files missing | Do app smoke tests and reference validation detect it? |
| Order/Payment at two different timestamps | Does reconciliation prevent duplicate charges? |
| Kafka offsets reverted to the past | Are consumers idempotent with a replay plan? |
| Old database credentials rotated | Do DR secrets allow the restored app to connect? |
| App binary only supports new schema | Are compatible artifacts and migration paths available? |
| DNS/Ingress/certificates not provisioned | Does RTO include cutover and external reachability? |
| Whole Kubernetes namespace backed up minus PVCs | Does the restore tool report scope gaps? |
| Object store replication copies deletes too | Are object versions/immutability independent of replication? |
| Recovery test accidentally calls real payment | Does egress isolation block it? |
| Restore too slow at production size | Were bandwidth/IOPS and replay durations measured? |
| Primary operator unavailable | Are runbook and emergency permissions usable by others? |
| API returns 200 yet data is wrong | Are business invariants and synthetic workflows checked? |

Simulate **node loss**, **region loss**, **account/credential loss**, **logical deletion**, **silent corruption**, **ransomware**, and **restoring from very old copies**; each tests a different failure domain.

## 31. Choosing DR Strategy by Disaster Type

No single approach fits every incident:

### Node/Pod Failure

Typically handled via HA/replication, orchestrator restarts, or automatic failover. Backups serve as defense only if data is also corrupted.

### Region Outage

Requires an out-of-region environment, data copies, DNS/routing, identity, quotas, and traffic-switch verification. If RTO is very low, warm standby may be needed over cold restore.

### Accidental Deletion or Bad Migration

Requires **PITR/versioned backup before the error timestamp**, then reconciling valid events occurring afterward. Never simply fail over to a replica that already received the same bad change.

### Ransomware/Account Compromise

Requires **immutable/offline backups or copies in an independent security boundary**, malware/cleanliness checks before restoration, rotated credentials, and rebuilding a trusted environment. Do not hastily restore into an environment whose compromise source remains unaddressed.

### Multi-Day Silent Corruption

Requires retention longer than detection time, checksum/business invariant checks, data lineage, and choosing a clean restore point. If every copy within retention holds corruption, a plan to rebuild/reconcile from independent sources is needed.

**Choose based on threat model and business goals**, not simply the most familiar backup tool.

## 32. Warm Standby, Cold Standby, and Cost Trade-offs

| Approach | Description | Potential RTO | Cost/complexity |
|---|---|---|---|
| **Cold recovery** | Keep only backups and IaC, build environment on demand | Long, depends on restore/provision | Lower idle cost |
| **Warm standby** | Minimal infra running, data/replicas updated, scales on incident | Usually shorter than cold | Baseline running cost, requires lag checks |
| **Hot/active-passive** | Standby fairly ready, fails over per design | Can be short | High cost and orchestration |
| **Active-active** | Multiple regions serve concurrently | Can reduce single-region outage | Conflict resolution, consistency, and distributed data are very complex |

There is no guarantee "warm standby = 5-minute RTO" if traffic cutover, cache warm-up, or data reconciliation goes untested. Likewise, active-active does not solve accidental deletes replicated across regions.

**RPO and RTO must be measured from drills matching the target incident.**

## 33. Minimum Runbook for a Recovery Incident

A practical runbook should include:

1. **Triggers and severity:** criteria for declaring DR vs. ordinary HA failover.
2. **Incident commander:** person deciding recovery point, cutover, and data-loss acceptance.
3. **Data owners:** who validates Order, Payment, Inventory, and object storage.
4. **Access:** where to obtain DR permissions, KMS, backup catalog, and isolated environment.
5. **Backup selection:** how to pick a clean backup with complete WAL/chain and right dataset.
6. **Provisioning:** script/IaC version and build order for networking, DBs, brokers, apps.
7. **Restore commands:** tested version-specific steps with checkpoints and abort controls.
8. **Isolation:** ensure no unintended external side effects during verification.
9. **Validation:** data, schema, API, security, consistency, RPO/RTO evidence.
10. **Cutover:** DNS/LB/Gateway, write freeze, old primary fencing, traffic-open criteria.
11. **Reconciliation:** handling data gaps, duplicate events, external transactions.
12. **Rollback/failback:** how to revert if the DR site fails and how to return to primary safely.
13. **Communications:** updates to business, support, partners, and customers per policy.
14. **Postmortem:** measure actuals, identify gaps, and update backup/restore strategy.

**Old primary fencing** is critical: if two sites accept writes to the same data without an active-active design, split-brain can occur. Never merely change DNS and ignore a recovering old primary.

Keep the runbook **accessible when primary internal systems are down** (an independently protected copy), without placing plaintext sensitive credentials inside the document.

## 34. Example: Database Restore Succeeds, Yet Business Data Is Unsafe

Scenario:

~~~text
09:55  Payment Provider authorizes ORDER-900
09:56  Payment DB records status=SUCCEEDED
09:57  Order DB records status=PAID
10:00  Region outage occurs

Recovery:
  Order DB:   to 09:54
  Payment DB: to 09:58
  Provider:   retains 09:55 state
~~~

After restore, Order may lack `ORDER-900` or show an old status, while Payment/provider already executed the charge. Letting the user retry checkout and create another charge would be wrong.

The right procedure relies on **business IDs, provider references, and idempotency**:

1. Identify payment records newer than Order's recovery point.
2. Query the provider by reference/idempotency key using valid permissions and rate limits.
3. Issue reconciliation commands or repair states under approved domain invariants.
4. Do not automatically resend authorizations until prior outcomes are verified.
5. Audit adjustments, timestamps, and evidence.
6. Open affected flows only once state is consistent.

This is why **"can query the database" does not equal "system is safe to accept payments"**.

## 35. Anti-Patterns to Avoid

**1. Tracking only backup job success.** Fails to measure recoverable-through, integrity, restore passes, or recovery time.

**2. Using replication instead of backup.** Accidental deletions/corruption can replicate immediately.

**3. Backing up the database while forgetting object storage, schema registry, keys, and configs.** Apps cannot boot or data is missing.

**4. Copying files of a running DB without engine consistency mechanisms.** Can produce unrecoverable backups.

**5. Only checking checksums/archive listings without restore testing.** Does not prove the DB, application, and business flows work.

**6. Testing restores only on small dev machines.** Fails to measure RTO when restoring terabytes and replaying logs.

**7. Storing backups under production account delete permissions.** One compromised account destroys both data and backups.

**8. Encrypting backups without DR key access.** Backup exists yet cannot be decrypted.

**9. Deleting backups by file age without checking dependency chains.** Can break WAL/incremental chains.

**10. Restoring directly into production before verification.** Risks overwriting good data or triggering side effects.

**11. Starting Kafka consumers right after restore without understanding offsets.** Replay creates duplicates or skips business events.

**12. Restoring Order and Payment to different points while skipping reconciliation.** Causes ledger and order mismatches.

**13. Assuming Kubernetes namespace backup backs up all PVCs.** Must verify volume/data scope.

**14. Testing only API health=200.** Fails to check permissions, reads/writes, object references, or business invariants.

**15. Failing to retain older artifacts and toolchain versions.** Data restores cleanly yet compatible binaries cannot run.

**16. Excluding DNS/IAM/cluster bootstrap from RTO.** Under-reports actual recovery time.

**17. Lacking ownership or approval for recovery points.** Data loss choices become ad-hoc engineering decisions.

**18. Running DR tests without recording evidence and remediation.** The same mistakes recur across repeated drills.

## 36. Pre-Production Design Checklist

1. **What is each service's source of truth?** Database, object store, external provider, broker, or derived data?
2. **Have business owners signed off on per-flow RPO/RTO?** Are "recovered" criteria explicit?
3. **Are backups DB-engine consistent?** Are PITR/log chains available when RPO requires them?
4. **Are all necessary components backed up?** DBs, object files, schemas, configs, secrets, keys, artifact registries.
5. **Are copies independent from the primary failure/security domain?**
6. **Are immutability/offsite copies and separated delete permissions enforced?**
7. **Are checksums, completeness, and backup catalogs checked after each job?**
8. **Is actual recovery-point age measured, not just backup completion?**
9. **Are versioned restore runbooks, emergency permissions, and key availability in place?**
10. **Are automated periodic restores running in a safe environment?**
11. **Do restore tests verify data, schemas, apps, and business invariants?**
12. **Is cross-service data reconciled after PITR?**
13. **Are Kafka offsets/events, retries, and side effects safe under replay?**
14. **Is there a compatibility/migration plan when backups are older than running binaries?**
15. **Has restore duration been measured at near-production data volume?**
16. **Are old primary fencing, DNS/LB cutover, and split-brain risks addressed?**
17. **Are monitoring and alerts active when backup/restore tests fail?**
18. **Is retention long enough for late-detected corruption and legal obligations?**
19. **Can restores execute when the primary region/account/SSO is down?**
20. **Do drill results have owners, evidence, remediation, and due dates?**

## 37. Summary

**Backup is one step toward recoverability, not proof of recoverability.**

A reliable DR architecture needs simultaneously:

- **Complete and consistent backups:** exact knowledge of data sources, backup types, recovery points, and dependencies.
- **Copy protection:** separated failure domains, access separation, encryption, immutability, and accessibility when the primary is lost.
- **Repeatable restores:** prepared runbooks, tools, compatible binaries/schemas, keys, and infrastructure.
- **Multi-layer validation:** integrity → database restore → data/business checks → application → full DR drill.
- **RPO/RTO verification:** measured data-loss windows and recovery durations in meaningful scenarios.
- **Cross-service reconciliation:** handling timestamp skew, duplicate events, and external side effects.
- **Learning from drills:** monitoring, evidence, ownership, and closing discovered gaps.

**Core question:** *If the entire primary region goes down while payment transactions are in flight, which copies will the team restore Order, Payment, Kafka, and invoice files from, how will they prove no data was lost or double-recorded, and will it complete within committed RTO/RPO?*

Only with **a verified successful recovery using representative data and environments** does an organization have stronger evidence than claiming "our backups run every day".

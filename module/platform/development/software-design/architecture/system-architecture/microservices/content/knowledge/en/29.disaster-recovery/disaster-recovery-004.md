# Recovering Databases, Brokers, and Service Configurations

In a microservices architecture, disaster recovery does not end with restarting containers or bringing one database back from a backup. A single business journey may rely on **databases**, **message brokers**, **schema registries**, **configurations**, **secrets**, **workload identities**, **application artifacts**, and multiple external systems. Restoring each component independently may leave them all running yet **disagreeing on the business state**: orders recorded in the database are missing from the broker; the broker replays processed messages and deducts inventory twice; a service starts with configurations or encryption keys incompatible with the restored data.

This lesson explains how to design and rehearse synchronized recovery across **databases, brokers, and service configurations**. The goal is not merely "Up" components, but ensuring **RPO/RTO are properly understood**, data is not lost or duplicated beyond acceptable limits, business invariants hold, and the system resumes accepting traffic in a controlled manner.

Examples use an e-commerce system comprising Order, Payment, Inventory, and Notification; a PostgreSQL-style relational database, a Kafka-style partitioned-log broker, and configurations managed via GitOps/secret managers. These examples serve as a learning model: real-world tools, backup commands, storage, and failover procedures must match your actual software versions, managed services, topology, and organizational policies.

## 1. Learning Outcomes

After this lesson, learners can:

- Distinguish **backup**, **replication**, **high availability**, **failover**, **disaster recovery**, and **business continuity**.
- Define and measure **Recovery Point Objective (RPO)** and **Recovery Time Objective (RTO)** for an entire business journey, not just individual servers.
- Design database backups, restores, and point-in-time recovery (PITR), verifying data and application readiness on restored data.
- Identify components that must be preserved when recovering a broker: topic data, partitions, offsets, metadata, ACLs, schemas/serializers, consumer groups, and processing state.
- Recover configurations, secret references, encryption keys, workload identities, and image versions compatible with the restored data state.
- Build a dependency-graph recovery order, controlling **split-brain**, replay/duplicates, and writes committed after the restore point.
- Design reconciliation, idempotency, transactional outbox/inbox, and decide when traffic can reopen.
- Write runbooks and run game days that genuinely measure recovery time and data loss.

## 2. First: Identify What Needs to Be Recovered

A multi-service application may have this architecture:

~~~text
                 Users / API Gateway
                          |
                          v
                   Checkout Service
                     /          \
                    v            v
              Order Service   Payment Service
                    |            |
                    v            v
                Order DB     Payment DB
                    |            |
                 Outbox        Outbox
                    \            /
                     v          v
                  Message Broker
                  /            \
                 v              v
        Inventory Consumer   Notification Consumer
                 |              |
                 v              v
            Inventory DB    Delivery ledger

Supporting components:
  Container registry, deployment manifests,
  config repository, secret manager, KMS,
  workload identities, DNS, certificates,
  schema registry, monitoring and external providers
~~~

Suppose the primary region infrastructure becomes unavailable. Successfully restoring Order DB **is not enough** if:

- Payment DB holds data from a later timestamp and the two disagree on payment state.
- The `OrderCreated` topic is lost, so Inventory never receives reserve commands.
- Consumer offsets are restored later than business data, skipping unprocessed messages.
- Secret manager lacks the decryption key for DB values or its access policy was reset.
- Deployment mistakenly boots a new image incompatible with the restored database schema.
- DNS still points to the old primary, allowing two regions to accept writes simultaneously.

**The true recovery target is the ability to execute the business journey with consistent data**, not the number of running pods or clusters.

## 3. Distinguishing Backup, Replication, HA, and DR

| Concept | Primarily solves | Does not automatically guarantee |
|---|---|---|
| Backup | Retains data copies to recover after loss/deletion/corruption | Continuous serving or low RTO |
| Point-in-time recovery | Restores a database to a supported point in time | Other systems sharing the same business state |
| Replication | Maintains copies relatively close to source data | Protection against accidental delete, logical corruption, or ransomware if propagated to replicas |
| High availability | Reduces downtime when an instance/node fails | Surviving full-region loss or multi-layer dependency outages |
| Failover | Shifts workloads to a working location | Correctness when two primaries operate simultaneously |
| Disaster recovery | Restores services and data after major incidents | Automatically ensuring all app data is valid without rehearsal |
| Business continuity | Sustains business operations per chosen plan | May require manual processes, not just IT systems |

**Replication is not backup.** If an erroneous `DELETE` replicates immediately, copies lose data too. **Unverified backups are not proven DR** without the ability to restore and run the application on that data.

Similarly, having three Kafka replicas does not ensure topics retain data after accidental deletion, overly short retention, or simultaneous cluster metadata destruction. Separate failure domains and recovery targets must be defined.

## 4. Incident Scope and Failure Domains

A good runbook distinguishes incident tiers:

1. **Process/pod failure:** application crashes or health probes fail; usually handled automatically by orchestration.
2. **Node/zone failure:** a group of hosts is lost; usually requires intra-region replication/failover.
3. **Service dependency failure:** primary database or broker cluster fails; requires role transition and sync verification.
4. **Full-region outage:** network, storage, control plane, or multiple dependencies go down together.
5. **Logical corruption:** bugs write bad data, faulty migrations deploy, data is accidentally deleted; replicas may already have received the fault.
6. **Security incident:** ransomware, credential compromise, unauthorized config change; backups or restored instances may be infected.
7. **Control plane loss:** Git repository, secret manager, KMS, artifact registry, or DNS fails; the data plane may still run for a while.

Each tier demands a different recovery path. Never trigger full DR to a secondary region just because a pod restarted. Conversely, when a regional dependency is unavailable, scaling more pods in the primary region will not help.

### Assessment-Stage Questions

- Is the incident ongoing and capable of spreading to the recovery site?
- Which location holds the data **designated as authoritative**?
- Is there risk of two systems accepting writes concurrently?
- What timestamp is considered "last known good"?
- Do data copies/backups have integrity verification evidence and accessible permissions?
- Does automated recovery meet RTO, or must logical corruption be investigated first?

## 5. Defining RPO, RTO, and Business Objectives

**RPO (Recovery Point Objective)** is the maximum acceptable data loss, typically expressed as the time interval between the recovered data point and the incident timestamp. A 5-minute RPO is a **target**, not a guarantee that backing up every 5 minutes automatically bounds every database and broker to at most 5 minutes of loss.

**RTO (Recovery Time Objective)** is the maximum target time to restore a function to a defined level after disruption. RTO must tie to explicit "service recovered" criteria, not stopping at a database process listening on a TCP port.

You may also consider **Maximum Tolerable Period of Disruption (MTPD/MAO)** in business continuity analysis: the longest disruption before consequences become unacceptable; RTO must sit within allowed business limits.

Illustrative target table:

| Capability | Target RPO | Target RTO | Recovered criteria |
|---|---|---|---|
| Checkout/Order | <= 5 minutes | <= 45 minutes | Valid new orders created, old orders not duplicated |
| Payment ledger | Near 0 per analyzed commitment | <= 60 minutes | Payment attempts reconciled and zero duplicate charges |
| Catalog | <= 30 minutes | <= 30 minutes | Products/prices read within freshness bounds |
| Notification | <= 30 minutes | <= 120 minutes | Outbound backlog drained, zero lost events |
| Analytics | <= 4 hours | <= 8 hours | Pipeline reprocesses from retained sources |
| Config/secrets | Approved version recoverable | Before opening services | Identity, secrets, and policies take effect properly |

All figures are design exercises. Payment may require strict invariants and special reconciliation; never interpret "RPO 0" as a promise of zero loss unless the topology proves it.

### RPO and RTO of the Dependency Chain

If Order recovers in 15 minutes while Payment and the broker need another 50 minutes, **checkout RTO cannot be claimed as 15 minutes**. Account for the critical path and end-to-end verification steps.

Likewise, if Order DB recovers at 10:00, Payment DB at 10:08, and the broker at 09:56, **journey RPO** is not simply the best RPO among the three. Sync, replay, and reconciliation strategies are required to bring all components to an acceptable business state.

## 6. Asset Inventory and Dependency Graph for Recovery

When DR begins, the team must know exactly what to rebuild. An asset inventory:

| Component | Critical data/metadata | Protection mechanism |
|---|---|---|
| Order DB | Tables, indexes, sequences, WAL, roles, migrations | Backup + WAL/PITR + restore test |
| Payment DB | Ledger, payment attempts, idempotency keys | Backup/PITR + reconciliation with provider |
| Inventory DB | Reservations, available stock, allocations | Backup + invariant checking |
| Message broker | Topic data, partitions, offsets, configs, ACLs | Suitable replication + backup/replication |
| Schema registry | Schema IDs/versions/compatibility settings | Controlled metadata backup/export |
| Secret manager/KMS | Secrets, versions, key references, policies | Independent recovery and access permissions |
| Config source | Deployment manifests, feature flags, runtime configs | Git/versioned configs + protected backup |
| Artifact registry | Image/JAR digests, signatures, SBOM | Immutable artifacts + multi-region/redundant storage |
| DNS/network | Endpoints, TLS, load balancers, private routes | Controlled IaC/runbook failover |
| Observability | SLO dashboards, logs/traces, alert rules | Early telemetry recovery to monitor recovery |
| External providers | Payment status, email delivery status | Reconciliation APIs, operation IDs, and request logs |

The dependency graph is not necessarily a linear chain. Many components can recover in parallel, yet you must know **which components must exist before allowing new writes**.

## 7. Recovery Documentation Cannot Just Say "Run Nightly Backup"

A complete plan needs:

- **Owners and authorized decision-makers** for every dataset, service, and failover step.
- Where backups are created, in what mode, retention length, and encryption key used.
- Backup identifiers, checksums, timestamps, WAL/archive or log sequences, and supported recovery points.
- Recovery location and permissions in an isolated region/tenant/account.
- Procedures to provision a clean environment and restore IAM, networking, KMS, DNS.
- Mapping between database schema, application image version, and message schemas.
- Bounds on potential data loss and how business correctness is verified.
- Procedures to fence the old primary and open new traffic.
- How to roll back or halt if a restore proves untrustworthy.
- Post-recovery checklists and emergency communication channels.

If recovery documentation points to a single registry or secret manager located inside the lost region, that is a **circular dependency**. An independent bootstrap path sufficient to rebuild the system is mandatory.

## 8. Databases: Protection Strategies and PITR Capability

A relational database typically supports several mechanisms:

1. **Logical backup**: exports schema/data in tool format, convenient for migrations and inspection in certain cases.
2. **Physical/base backup**: captures a consistent physical dataset per database tooling.
3. **Transaction log archival**: retains WAL/binlog/redo or equivalent to recover to a specific point.
4. **Replication/failover**: maintains standby/read replicas for fast infrastructure recovery.
5. **Storage-level snapshots**: safe only when coordinated per database consistency rules or offering appropriate consistency.

No single mechanism fits all cases. With PostgreSQL, **PITR** typically relies on base backups and continuous WAL archiving. Keeping only base backups without the needed WAL chain prevents recovering arbitrarily close to the incident.

### 8.1. Backups Must Have a Complete Dependency Chain

Example:

~~~text
T0  Base backup completed
T1  WAL segment archived
T2  Next WAL segment archived
T3  Bug writes bad data
T4  Disaster or error detected

PITR goal: recover prior to T3 if sufficient WAL exists,
then assess impact on already-emitted events.
~~~

Restore points must be specified using database-supported mechanisms and timestamps/log sequences; never simply pick an hour on a dashboard. For logical corruption, "recover as recent as possible" can reintroduce corrupted data.

### 8.2. Designing Backup Schedules

Backup frequency depends on data size, write rate, retained log length, bandwidth, cost, and RPO. For example, taking daily base backups paired with continuous WAL archiving enables PITR between base backups provided the WAL chain is intact and tool policies are sound.

Verify:

- Backup jobs **actually completed**, not merely scheduled.
- Backups can be decrypted and read, with compatible metadata/tools.
- WAL/archive lag does not exceed risk thresholds.
- Backups reside in an appropriate failure domain, immune to simultaneous deletion with the primary.
- Retention allows rolling back **before** corruption detection, not merely before an outage.
- Periodic restore verification into an isolated environment occurs.

## 9. Backup Integrity and Security

A backup holds customer data and can be an attack target. It should have:

- Encryption at rest/in transit, separating backup read permissions from production admin privileges where appropriate.
- Immutable/WORM/object-lock snapshots or backups for a chosen window to restrict unauthorized deletion/modification.
- Least-privilege IAM, auditing every restore, download, delete, and rotation operation.
- Key management and **encryption key recovery** when primary KMS is down.
- Checksum/manifest checks and tool-level readability tests.
- Copies in an independent region or account per the threat model.
- Restore drills conducted on privacy-protected data and scoped permissions.
- Procedures for legal retention, policy-driven deletion, and sensitive data handling.

**Encrypting backups while losing decryption keys yields zero recoverability.** DR plans must define who holds key usage rights, bootstrap paths, and when keys or key material can be recovered per the chosen technology. Never paste plaintext secrets into DR documents as a fallback.

## 10. Safe Database Restore Procedure

Conceptual workflow:

~~~text
(1) Block writes / fence failed primary
(2) Identify trusted recovery data point
(3) Provision isolated database restore target
(4) Load valid base backup or snapshot
(5) Replay transaction logs to chosen target
(6) Verify consistency, schema, indexes, roles
(7) Run business invariants and reconciliation
(8) Select compatible image/config
(9) Open read-only tests, then open writes
(10) Record recovery point and monitor RPO/RTO
~~~

This is not a universal SQL script applicable to all databases. For managed databases, restore/PITR typically runs via provider APIs. For self-managed databases, follow documentation matching your exact DB/backup tool version while respecting isolation, ownership, and permissions.

### 10.1. Do Not Overwrite Production Before Finding a Good Point

If an application bug is suspected of writing bad data since 09:30, restoring a 10:05 copy reintroduces the corruption. Restore into an isolated environment, inspect timestamps and blast radius, choose the proper recovery point, and only then decide on cutover.

If bad data affects only a few records, **logical repair/reconciliation** may be preferable to rolling back the entire database and losing many valid transactions. Decide based on corruption scope and RPO targets.

### 10.2. Restoring Schemas and Roles

A database holds more than tables:

- Schema migrations, indexes, constraints, extensions, stored procedures.
- Roles/privileges, row-level security policies, database settings.
- Sequences/identity values post-restore to prevent ID collisions.
- Connection endpoints, TLS CAs/certificates, server parameters.
- Collations/encodings/timezones tied to application behavior.
- Engine and extension version compatibility.

A database restored with data yet missing an extension or role can crash the application at boot or bypass access controls. Never grant admin privileges to every service just to "get it running faster".

## 11. Restoring Multiple Databases: There Is No Global Transaction

Microservices typically own separate databases. Suppose:

~~~text
T0  Order O-42 created -> Order DB commit
T1  OrderCreated event emitted
T2  Payment processed -> Provider charge
T3  Payment DB stores PAID
T4  PaymentCompleted event emitted
T5  Order DB updates status PAID
~~~

If Order DB restores to T1, Payment DB to T3, and the broker to T2, the resulting state can be:

~~~text
Order: PENDING
Payment: PAID
Broker: missing PaymentCompleted or unclear offset
Provider: charged
~~~

You cannot simply let Order retry a new payment with a different idempotency key; that risks double charging. Identify the **authoritative source** for each kind of truth and reconcile by business ID.

### Handling Strategy

- Payment Provider/ledger is the authority for checking real charge status.
- Order DB is the authority for orders/sales contracts within owner scope.
- Transactional outbox/inbox allows safe event re-emission.
- Stable idempotency keys ensure repeated operations do not act twice.
- Reconciliation jobs compare Order/Payment/Inventory against providers, detecting states needing repair.
- Some items may temporarily enter `PENDING_RECONCILIATION` rather than returning a false conclusion.

**Post-DR consistency must be proven via invariants**, not by picking identical clock timestamps across machines whose clocks differ.

## 12. Transactional Outbox Helps Recover Committed Events

Common problem:

~~~text
Order DB COMMIT succeeds
       |
Process crashes
       |
Event never published -> other services unaware of new Order
~~~

If the business update and outbox record are written **in the same database transaction**, an independent publisher can re-read the outbox after restore and publish:

~~~text
BEGIN TRANSACTION
  INSERT/UPDATE business row
  INSERT INTO outbox(event_id, aggregate_id, payload, status)
COMMIT
~~~

After an incident:

- Uncommitted transactions leave neither the business row nor the outbox row.
- Committed transactions preserve the outbox record at the database's recovery point.
- The publisher can resend unacknowledged events; consumers must deduplicate.
- If restore drops transactions after the recovery point, assess events already emitted before DR whose business rows no longer exist in the restored DB.

**Outbox does not remove timeline skew** when the broker retains events newer than a rolled-back database. Reconcile data sources and plan how to handle messages arriving past the recovery point.

## 13. Inbox/Idempotency Prevents Replay from Duplicating Side Effects

When the broker replays messages after restore or consumer crash, duplicate processing must be prevented.

Illustrative schema:

~~~sql
CREATE TABLE processed_message (
    consumer_name VARCHAR(120) NOT NULL,
    event_id VARCHAR(200) NOT NULL,
    processed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Within the same transaction as the business update:

~~~text
BEGIN
  INSERT processed_message (consumer_name, event_id)
  If already exists:
      do not execute business effect again
  If does not exist:
      check version/business key
      update database
      write next outbox if needed
COMMIT
ACK broker after COMMIT
~~~

If the business effect calls an external provider, the database transaction does not span the provider; **provider-understood idempotency keys**, lookup queries, or reconciliation are needed when outcomes are uncertain.

A restore hazard: the `processed_message` ledger may roll back to **before** a message that already executed a side effect. When replaying that event, deduplicating solely via the restored ledger may fail. Check business records and external operation keys to protect side effects across recovery boundaries.

## 14. What Must Be Recovered on a Message Broker?

With a distributed broker like Kafka, recovery covers more than "a topic's contents":

| Object | Meaning | Risk if lost/wrong |
|---|---|---|
| Topic records | Published events/commands | Lost workflows or analytics data |
| Partition count and key mapping | Determines event distribution path | Changing mapping can break per-aggregate ordering |
| Topic configuration | Retention, compaction, cleanup, replication, min ISR | Premature data deletion or altered durability |
| Consumer group offsets | Position where apps expect to resume reading | Skipping unprocessed messages or excessive replay |
| Transactional/producer metadata | Producer fencing and broker-scoped transactions | Risk of duplicates, conflicts, or scrambled workflows |
| ACLs and identities | Who can publish/subscribe/admin | Service failures or overly broad permissions |
| Schema registry | Schema IDs/versions/compatibility | Consumer decoding errors despite intact records |
| Connectors/source/sink state | Separate offsets and sync state with sources/sinks | Duplicates or missed data in external systems |
| DLQ/retry topics | Events awaiting retry | Loss of recovery for transient failures |

Exact metadata and recovery behavior vary by broker and deployment mode; concrete procedures must follow documentation for your exact Kafka version and quorum/controller architecture. Never copy raw data directories between clusters with different identities and expect them to work.

### Internal Replication Does Not Protect Against All Disasters

A topic with replication factor 3 protects against some broker/node failures when replicas sit in proper failure domains. Yet if an entire region goes down, an admin deletes the topic, retention expires data, or credentials are compromised, replicas in the same cluster may not recover lost data.

For DR, consider cross-region replication, backups/exports, durable source logs, or re-emitting events from database outboxes. Each option differs in RPO, RTO, cost, and correctness.

## 15. Broker Recovery Is Not Simply "Resume Old Offsets"

Suppose group `inventory-consumer` processed up to offset 5,000 on the primary. The secondary broker only holds data up to corresponding offset 4,800 per replication lag. Copying group metadata or setting offsets blindly without checking database state can:

- **Skip** 200 messages never processed on the secondary.
- **Replay** messages already applied to the database.
- **Read the wrong position** because offsets across two clusters do not share identical mapping rules.
- **Miss messages past retention** if offsets point to purged data.
- **Break per-key ordering** if partition mapping changed.

An offset is a position within a specific log, **not a global business sequence**, and is not automatically equivalent across two clusters.

### 15.1. Selecting Recovery Positions from Authoritative Sources

Procedure:

1. Identify the target broker/log, topic/partition mapping, and replication lag.
2. Determine each consumer's restored database state.
3. Choose a replay point early enough not to miss needed messages, within remaining retention.
4. Ensure consumers have idempotency/inbox and version handling.
5. Pause sensitive outbound side effects or switch to reconciliation mode when outcomes are uncertain.
6. Start consumers under controlled mode, monitoring lag, duplicates, DLQs, and business impact.
7. Return to normal processing only after state is verified.

If using broker tools for offset translation or replication metadata, verify exact mechanics; never assume offset N on source equals offset N on target.

## 16. Broker Recovery: Three Common Strategies

### 16.1. Restoring a Cluster from Properly Formatted Backups

Use broker- or platform-supported backup/restore alongside required metadata; preserve record ordering, configs, identities, and permissions. Suitable when backups can genuinely restore matching versions/topologies. Test in an isolated environment.

### 16.2. Failing Over to a Replicated Secondary Cluster

When cross-region replication is designed, producers/consumers can switch to the secondary after assessing replication lag and fencing the primary. Designate the new primary explicitly, and check schema registry, client auth, and offset mapping.

**Never let two producers/clusters concurrently accept business commands from the same external systems** without a split-brain resolution strategy. Two primaries could process the same orders or payments.

### 16.3. Regenerating Events from Durable Sources

If the broker loses records, projections can sometimes rebuild from event stores/outboxes/business databases. However, not all events can be regenerated: commands already sent to external providers, incoming partner webhooks, or broker-only logs may be permanently gone.

Classify **regenerable events** vs. **non-regenerable events** before relying solely on replay for DR.

## 17. Concrete Example: `OrderCreated` and `PaymentCompleted` Out of Sync

Suppose before the disaster:

~~~text
Order DB: O42 = PAID
Payment DB: P42 = CAPTURED
Broker: published PaymentCompleted(E42)
Inventory DB: reserved stock for O42
Notification DB: email not yet sent
~~~

After DR:

~~~text
Order DB restore: O42 = CREATED
Payment DB restore: P42 = CAPTURED
Broker secondary: E42 not seen yet
Inventory DB: reserved
Notification DB: no record
~~~

Treating Order DB as the sole truth and firing a new `ChargePayment` risks charging twice. Taking only Payment DB state while ignoring Order can leave the user unable to see their paid order.

**Recommended procedure:**

1. Pause mutations/checkout or switch to maintenance mode.
2. Correlate records via `orderId`, `paymentAttemptId`, `providerChargeId`, and event IDs.
3. Query the provider/ledger for executed charges, prioritizing the authoritative source.
4. Correct Order state through controlled business reconciliation, avoiding ad-hoc SQL updates where domain invariants apply.
5. Replay `PaymentCompleted` with a stable event identity/business key when contract allows; consumers deduplicate.
6. Verify inventory and notifications before opening traffic.
7. Record recovery audit trail, adjusted operation counts, and unresolved cases requiring manual decision.

A `PAID` status in one table is only evidence within that system; it does not prove the provider captured funds. Conversely, an Order timeout does not prove the provider did not charge.

## 18. Service Configuration Is Also Part of Recoverable Data

Configs often live in multiple places:

- Git repositories holding Kubernetes manifests, Helm values, or Kustomize overlays.
- Infrastructure as Code (IaC) for networks, namespaces, roles, and storage.
- Config servers, feature-flag services, parameter stores, or environment variables.
- Secret managers/KMS storing secret versions, key material, or references.
- Container registries with approved image digests.
- Admission policies, certificates, DNS, and external endpoints.

Restoring the **right image** with the **wrong config** can be worse than a service failing to start: the app might connect to the old production database, publish to the wrong broker, or enable untested features.

### Example Config Components Table

| Component | Verify during DR |
|---|---|
| Image digest | Binary matches restored schema and is approved |
| DB endpoint | Points to new primary, not failed region |
| Broker bootstrap addresses | Correct cluster, TLS, and producer/consumer ACLs |
| Feature flags | Do not enable write commands while reconciliation is incomplete |
| Retry policy | Do not create retry storms while dependencies are unready |
| Secret references | Right version/alias and per-service read permissions |
| TLS truststore/CA | Trusts the DR endpoint's certificate |
| Clock/timezone | Matches timestamp, token expiry, audit rules |
| Object storage bucket | DR does not mistakenly write to failed bucket |
| External provider credentials | Sandbox/production strictly separated |
| DNS/Ingress | Traffic routes only to verified region |

## 19. GitOps and Recovering Approved State

A configuration repository might look like:

~~~text
infra/
  regions/
    primary/
    disaster-recovery/
  databases/
  broker/
applications/
  order/
    base/
    overlays/
      staging/
      production/
      dr/
  payment/
  inventory/
policies/
  network/
  admission/
  identity/
~~~

This structure is illustrative. What matters is not folder names, but **versioned, reviewable configs with clear ownership and rebuildability in another environment**.

During DR:

1. Select a known-good configuration commit/tag.
2. Confirm matching image digests, never relying solely on `latest`.
3. Apply IaC/network/IAM and storage dependencies in order.
4. Point configs at target DB/broker without immediately opening user writes.
5. Diff desired vs. live state.
6. Only once data/secret conditions pass, re-enable automated reconciliation and autoscaling per policy.

**GitOps cannot replace database backups.** Git holds configs and desired state, not live transaction records. Conversely, restoring a database does not recreate namespaces, TLS, and workload identities if those are unmanaged.

## 20. Secret Manager, KMS, and Encryption Keys in DR

A service may store data encrypted by a KMS key. Restoring the database yet losing access to the original key leaves the application **unable to decrypt**. Design key availability/backup/replication per your chosen KMS capabilities.

Distinguish:

- **Secret value:** password/token/credential needed by a service.
- **Secret reference:** path/name/version pointing to the value, storable in config.
- **KMS key:** key encrypting or wrapping data keys; protection and export vary by provider.
- **Workload identity/IAM policy:** which identity may read a secret or use a KMS key.
- **Certificate/CA:** verifies TLS, signs requests, or enforces mTLS across services.
- **Rotation state:** old/new secrets may both be needed during transition windows.

Recovery checklist:

1. Is the secret manager reachable from the DR region?
2. Do config references point to the right secret and version?
3. Does the restored workload identity hold least-privilege access?
4. Is the KMS key for historical data still available and authorized?
5. Do certificates/trust chains match the new hostname/region?
6. Have compromised old tokens been revoked?
7. Is credential rotation planned post-incident based on risk?
8. Does auditing record who accessed or recovered secrets?

**Never place plaintext secrets in Git, images, logs, tickets, or READMEs** to simplify DR. Design policy-compliant bootstrap/escrow and protect access rights.

## 21. Recovering Kubernetes and Runtime Environments

Even with databases and brokers ready, the runtime must be recreated:

- Cluster/network, ingress/load balancer, DNS, private routing.
- Namespaces, service accounts, RBAC/IAM, NetworkPolicy.
- CRDs/controllers/operators if services depend on them.
- StorageClasses, PVCs/volumes, and CSI drivers.
- HPA/autoscalers, resource quotas/limits, priority classes.
- Deployments/StatefulSets/Jobs/CronJobs and image pull secrets.
- ConfigMaps, Secret references, admission policies, pod security.
- Observability agents, alert routing, and backup operators.

**Snapshotting every Kubernetes object verbatim is not always necessary.** Declarative desired state managed via GitOps/IaC can be rebuilt from source. However, stateful workloads, PVCs, custom-resource state, and orchestration metadata require dedicated protection plans. Separate regenerable resources from data requiring restore.

### Do Not Unpause Deployments Too Early

If all services start simultaneously the instant the database opens TCP, consumers may:

- Commit offsets before the schema registry is ready.
- Retry and hammer an unstable provider.
- Emit wrong events while the database still needs reconciliation.
- Run out-of-order migrations, breaking the restored schema.
- Trigger billing/settlement CronJobs and duplicate monetary actions.

Scale consumers/write-capable components to 0 or enable **maintenance/read-only mode** during verification, per application design and capabilities.

## 22. Dependency-Graph Recovery Sequence

Typical sequence for a major incident:

~~~text
0. Incident command / DR decision / freeze changes
                     |
                     v
1. Fence old primary + confirm authoritative region
                     |
                     v
2. Bootstrap IAM / network / KMS / secrets / registry
                     |
                     v
3. Restore DB + broker + schema registry (parallelizable)
                     |
                     v
4. Verify recovery points, schemas, metadata, permissions
                     |
                     v
5. Reconcile data, outbox/inbox, offsets, and providers
                     |
                     v
6. Start internal services in maintenance mode
                     |
                     v
7. Canary reads, controlled writes, synthetic journeys
                     |
                     v
8. Shift DNS/traffic and gradually reopen production
                     |
                     v
9. Monitor, post-DR reconcile, close incident
~~~

Exact order varies by architecture. For example, a config server depending on a database creates a circular dependency; design a bootstrap mode or pre-seeded config. Databases and brokers can often restore in parallel, yet **enabling consumers** must obey data/offset rules.

## 23. Fencing and Split-Brain Prevention

**Split-brain** occurs when two environments both believe they are primary and accept independent writes. In e-commerce, two regions processing the same order or both issuing payment requests can leave irreconcilable damage.

Before cutover:

- Define who has authority to designate the primary.
- Block the old primary from accepting writes or revoke credentials/network routes as needed.
- Use platform-supported leader election/fencing/quorum rather than merely "switching DNS".
- Ensure new producers do not emit events from two sources for the same business key uncontrollably.
- Verify database primary election and correct write endpoint.
- Assess the risk of the old primary recovering late and resuming commands.
- Maintain a procedure to rejoin the old primary as a standby via resynchronization, never letting it accept ad-hoc writes.

**DNS TTL is not an absolute safety barrier.** Clients hold caches, connection pools, or pinned IPs; a switched DNS record does not guarantee all writers have stopped hitting the old region.

## 24. Consistent Recovery Points Across Database and Broker

A system may store `orderId=O42` in the DB and emit event `E42` to the broker. In DR, if:

~~~text
DB restored to:    T=10:01
Broker restored to T=10:05
~~~

the broker may hold events describing orders absent from the DB. Conversely, if:

~~~text
DB restored to:    T=10:05
Broker restored to T=10:01
~~~

the DB may hold outbox records for events unseen in the restored broker, requiring the publisher to re-emit them.

Not every scenario can be solved by "restore to the same timestamp". Systems use independent clocks and logs and may not provide distributed consistent snapshots. Instead:

1. **Persist business/event identities durably** in the same transaction where possible.
2. Retain outbox/inbox and per-aggregate versions/sequences.
3. Designate authoritative data sources per business domain.
4. Classify `DB ahead` vs. `broker ahead` cases.
5. Replay eligible events using idempotency.
6. Reconcile uncertain events against records and external providers.
7. Hold off opening traffic if unexplained discrepancies arise in critical transactions.

### An Illustrative Reconciliation Table

| Order DB | Broker/outbox | Payment provider | Action |
|---|---|---|---|
| Order present, event unsent | Outbox record present | Not charged | Publish event with same eventId, continue checking |
| Order present, event replayed | Previously emitted | Unrelated | Consumer deduplicates, no duplicate order/stock effect |
| Order lost via DB rollback | Event still exists | Not charged | Quarantine/rebuild from authoritative source; avoid blind creation |
| Order PENDING | Missing PaymentCompleted | Charged | Reconcile with provider, update to right state, emit event safely |
| Order PAID | Broker missing downstream event | Charged | Reconstruct from ledger/outbox if contract permits |
| Order CANCELLED | Broker holds stale OrderCreated | May have side effects | Use versions/state machine; never regress state |

This is a design matrix, not a license to run direct `UPDATE` statements in production. Every state correction needs an audit trail and business compliance.

## 25. Consumer Offsets and Database Checkpoints: A Pair to Reconcile

A consumer processes events in sequence:

~~~text
A. Poll event E
B. Start DB transaction
C. Write inbox + business state
D. Commit DB
E. Commit/ACK offset at broker
~~~

Failures between D and E cause redelivery; idempotency handles this when checkpoints and state coexist as designed. However, DR can restore the broker and database to **two different timestamps**. Therefore reconcile:

- Offsets committed in the broker.
- Message IDs/sequences processed in the DB.
- Business data actually committed.
- Whether log retention still suffices for replay.
- Retry topics, DLQs, and pending message states.

If broker offsets sit **ahead** of restored DB state, consumers can skip work no longer in the DB. Controlled offset rewinding may be needed; never rewind blindly, as replay can trigger external side effects. If the DB is ahead of the broker, events may need regeneration from the outbox or gap handling.

**Never treat `consumer lag = 0` as consistent data.** Lag = 0 only reflects consumption relative to currently available log records under a specific metric, not whether messages lost to retention or cross-cluster replication have been recovered.

## 26. Managing Retention, DLQs, and Replay Windows

A system can replay only events that are still retained or regenerable. If the broker keeps messages for 24 hours while detecting logical corruption takes 3 days, the broker alone cannot supply logs for 3 days prior.

Policies to review:

- Retention per topic class (command, event, analytics, retry, DLQ).
- Ability to regenerate events from database outbox or event store.
- Log backups/exports if longer protection windows are needed.
- Storage footprint and rising costs with extended retention.
- Compacted topics are not complete archives of all historical events.
- Dead-letter queues and parking topics require dedicated backup/recovery policies.
- Schemas needed to decode old events must remain accessible.
- Newer consumer versions must remain capable of reading historical event formats.

**Never extend retention indefinitely** as your sole DR measure. Design data governance, security, deletion policies, replay throughput, and test how long reprocessing actually takes.

## 27. Disasters Caused by Misconfiguration or Bad Deployments

Not all DR begins with lost infrastructure. A config change can point dozens of services to the wrong broker or revoke credentials fleet-wide.

Example:

~~~text
T0  Config commit changes broker URL
T1  GitOps applies new manifest
T2  Consumers fail authentication and stall
T3  Queue lag climbs
T4  On-call team detects issue
~~~

Here, **rolling back config** can be far faster than restoring the broker from backup; avoid unnecessary data restores.

However, if the bad config caused services to write into the wrong region's database or send side effects to providers, reverting the Git commit will not fix mutated data. Assess:

- Which config/version was active at the time?
- Which services actually pulled and applied the config?
- Was the data plane impacted?
- Were new secrets/credentials exposed or wrongly revoked?
- Is data restoration, reconciliation, or only config rollback needed?

A crucial operational capability is **deployment audit**: trace every running service back to its exact image digest, config revision, secret version, and database/broker endpoints.

## 28. Secret Recovery After a Security Incident

If the primary is compromised, **never automatically copy all potentially exposed credentials verbatim** to the secondary and open traffic. Have a plan to:

1. Identify which credentials may have been compromised.
2. Mint new identities/credentials in a clean environment.
3. Revoke old tokens, API keys, or certificates per dependency capabilities.
4. Recover data encryption keys needed to read historical data securely, separate from continuing to use compromised user passwords.
5. Update secret references, RBAC, and service permissions.
6. Verify services no longer hold old credentials in caches or environment variables.
7. Monitor audit logs and anomalous access post-DR.

Not all KMS key types can be exported or copied across regions/accounts. DR designs must understand key service constraints and provide access paths aligned with security policies.

## 29. Pre-Traffic Recovery Checks

A data verification checklist:

| Item | Minimum check |
|---|---|
| Database accessible | Reachable via proper identity, without overly broad admin access |
| Schema compatibility | Schema version matches the image intended to run |
| Data integrity | Row counts, constraints, checksums/samples, or suitable consistency checks |
| Business invariant | Order/payment/stock ledgers have no severe contradictions |
| Broker | Topics/partitions/configs/ACLs/schema registry intact |
| Consumer | Offset mapping and replay policy under control |
| Outbox/inbox | Pending records can resume; duplicates cause no new effects |
| Config | Endpoints, feature flags, TLS, secrets match DR environment |
| Artifact | Approved image digest still present in registry |
| Runtime | Readiness, CPU/memory, shutdown, autoscaling operational |
| Network | DNS, routing, firewalls, and external callbacks match region |
| Observability | Logs/metrics/traces/alerts actually reach monitoring sinks |
| Security | IAM, encryption, and auditing enabled per policy |

### Synthetic User Journeys

Before opening broad traffic, run scenarios using test accounts and provider sandboxes:

- Authenticate or use a valid test session.
- Browse products and verify accurate prices.
- Place a single test order, confirming no duplicate orders occur.
- Reserve inventory and verify correct stock delta.
- Pay via sandbox with the same idempotency key.
- Verify Order ends in a valid state.
- Replay the test event to confirm consumer deduplication.
- Check notifications, order visibility, and reconciliation.
- Stop/restart a consumer to verify uninterrupted recovery.

**Never test directly with real payment transactions** without an authorized sandbox process. Every test must support cleanup and avoid impacting real customers.

## 30. Phased Traffic Reopening Plan

Do not necessarily route 100% of users immediately upon green smoke tests.

A safer approach:

~~~text
Phase 0: Isolated DR environment, no public traffic
Phase 1: Read-only and internal synthetic tests
Phase 2: Controlled limited write tests and reconciliation
Phase 3: Canary subset of traffic or defined cohort
Phase 4: Gradual ramp-up as SLI/ledger/lag stabilize
Phase 5: Full traffic + post-DR monitoring
~~~

Define promotion gates at each phase:

- Are user-journey success rates and latencies meeting targets?
- Do payment/stock invariants hold?
- Is broker lag shrinking without unusual DLQ spikes?
- Are database locks, connection pools, and WAL/archiving stable?
- Are any secret auth errors, certificate issues, or DNS errors appearing?
- Are replayed old messages producing duplicate effects?
- Is a halt/rollback plan ready if gates fail?

If the system recovers only read-only within RTO without accepting critical writes, explicitly report the **recovered service level**. Never claim checkout RTO is met merely because the product page loads.

## 31. Recovering the Old Primary Environment Post-Failover

After the secondary becomes the new primary, the old primary may come back online. This is a dangerous moment.

**Do not** simply power the old primary back on and let services reconnect to stale data:

- DR may hold committed transactions missing from the old primary.
- Broker logs have diverged or offset mappings differ.
- Secrets and roles may have rotated.
- DNS/client caches may still point across both regions.
- Scheduled jobs could run twice.

Procedure:

1. Keep the old primary blocked from accepting writes.
2. Check whether storage/clusters are suitable for resyncing from the new authoritative source.
3. Use database/broker-supported standby/replication rebuild mechanisms.
4. Never merge two diverged write histories without a genuine conflict-resolution plan.
5. Run consistency checks, and transition configs and identities under control.
6. Update topology/runbooks; decide whether to **fail back** or keep the DR region as primary.
7. Rehearse failback separately; never assume failback is always safe or mandatory.

## 32. Observing Actual RPO/RTO in Practice

When an incident happens, record a timeline:

~~~text
10:00  Incident starts impacting checkout
10:04  Alert detects issue
10:10  Incident command activates DR
10:15  Primary fenced
10:25  Database restore target ready
10:32  Broker/schema registry recovered
10:40  Reconciliation and smoke tests pass
10:47  Canary writes succeed
10:55  Appropriate production traffic reopened
~~~

In this example, **actual recovery duration** from 10:00 to 10:55 is 55 minutes, if RTO ends at "checkout recovered and properly serving traffic". Against a 45-minute RTO target, it **missed**, even though every component eventually came up.

Measure RPO separately:

- To what recovery point is the last confirmed data valid?
- Which business operations might be missing?
- How many operations were recovered via logs, outbox, or providers?
- How many operations remain unreconciled?
- How do data lag/loss compare between the broker and each database?
- Who verified the figures, and from which sources?

**"RPO 0" has a strict meaning**, beyond seeing database replication enabled. It must be proven via commit mechanics, network failure models, and signed targets; in some architectures, near-0 RPO trades off latency or availability.

## 33. Operational Metrics to Track During and After DR

| Metric | Purpose |
|---|---|
| Time to detect | Duration from initial impact to detection |
| Time to declare DR | Duration to decide strategy switch |
| Time to restore data | Duration until databases/brokers have accessible data |
| Time to recover user journey | Actual RTO for checkout/payment |
| Data loss window/operations | Measured RPO across recovered data |
| WAL archive lag / backup age | Database recoverability readiness |
| Broker replication lag | Data divergence between primary and secondary |
| Consumer lag/backlog age | Time for downstream to catch up |
| Replayed/duplicate events | Scale and effectiveness of dedupe during recovery |
| Reconciliation exceptions | Unexplained operations |
| Payment charge mismatches | Critical errors needing priority handling |
| Inventory discrepancy | Oversell or incorrect reservation risks |
| Secret/auth failures | Misconfigured DR configs/identities |
| SLI success/latency | User experience post-cutover |
| Backup restore drill success | Recoverability verified prior to incident |

An infrastructure metric reading "CPU 20%" does not prove checkout recovered. Track **end-to-end SLIs**, ledger correctness, and critical data indicators.

## 34. Recovery Testing: Rehearse Before a Real Disaster

A backup is trustworthy only when backed by restore tests. Drills should validate **time**, **procedures**, **access rights**, and **data**.

### 34.1. Four Drill Tiers

1. **Backup integrity check:** verify files/manifests/signatures/checksums and job status.
2. **Isolated component restore:** restore one DB, topic, or secret reference into a separate test environment.
3. **Application recovery test:** run real services against restored data; test APIs, schemas, and IAM.
4. **Full disaster recovery game day:** simulate losing a failure domain, cut over to the DR environment, run synthetic user journeys, measure RTO/RPO, and test failback plans.

Tier 1 cannot replace Tier 4. A clean checksum only indicates the artifact was uncorrupted under that check; it does not prove schemas and applications will run.

### 34.2. Fault Injection Matrix

| Case | Simulated incident | Evidence to collect |
|---|---|---|
| D01 | Accidental deletion of test records | PITR/repair restores accurately and is auditable |
| D02 | Loss of primary DB node | Standby promotion and write fencing work properly |
| D03 | Loss of entire primary region | DR region processes synthetic checkout |
| D04 | Broker primary loses records due to replication lag | Gaps identified, replayed, or loss clearly marked |
| D05 | Consumer offsets restored ahead of DB | Uncommitted business effects are not skipped |
| D06 | Consumer DB ahead of broker log | Reconciliation/outbox fills missing events |
| D07 | Schema registry cannot be recovered | Consumers do not silently decode incorrectly |
| D08 | Secret reference points to nonexistent version | Service fails startup cleanly; secret restores properly |
| D09 | KMS key unreachable | Detected early; traffic not opened on unreadable data |
| D10 | Old primary recovers while DR accepts writes | Fencing prevents split-brain |
| D11 | Duplicate messages after consumer restart | Inbox/idempotency blocks duplicate effects |
| D12 | Payment provider charged yet DB restored to PENDING | Reconciliation avoids charging again |
| D13 | Artifact registry in primary unavailable | Approved digests pulled from DR source |
| D14 | Backlog overload post-cutover | Controlled replay/backpressure preserves SLIs |
| D15 | Restoring from backup containing logical corruption | Detected; clean recovery point or logical repair chosen |
| D16 | Failback to old primary | Data resynced from new authority without divergence |

## 35. Hands-On Exercise: Rehearsing Order–Payment–Inventory Recovery

Prompt: the system has Order DB, Payment DB, Inventory DB, a broker, a schema registry, GitOps, and a secret manager. An incident occurs at 14:20 rendering the primary region unusable. Backups/PITR for the databases and broker replication have differing recovery points. The external payment provider remains operational.

### Step 1 — Define Targets

Example choices:

~~~text
Checkout RTO: 60 minutes
Order DB RPO: <= 5 minutes
Broker RPO: <= 10 minutes
Payment correctness: zero duplicate charges
Inventory correctness: zero overselling
~~~

These are illustrative targets; declare exceptions and cross-system dependency boundaries explicitly.

### Step 2 — Prepare Evidence

Create a test dataset containing:

- An unpaid order.
- A paid order with emitted event.
- A provider charge that succeeded while the response was lost.
- A committed reservation whose consumer ACK was not recorded.
- An event sitting in the DLQ.
- A recently approved configuration update.
- A recently rotated secret where older data still uses the previous encryption key.

Record IDs/sequences to reconcile; never use real customer data without proper authorization and safeguards.

### Step 3 — Inject Incident

Simulate primary region unreachable. Ensure faults are clear and reversible without accidentally impacting production. Halt writes at the old source; verify fencing.

### Step 4 — Restore Infrastructure/Config

Provision network/IAM, KMS/secret references, registry artifacts, target databases, broker/schema registry, and service identities per the dependency graph.

### Step 5 — Restore Data

Select valid DB recovery points from backups/WAL; recover the broker from replication/backup. Record each exact restore point and potential data-loss window.

### Step 6 — Reconcile

Compare Order, Payment, Inventory, and provider. For unknown outcomes, use stable operation IDs; never issue new payment commands before checking prior charges. Inspect replay duplicates and event gaps.

### Step 7 — Functional Verification

Run synthetic checkout, payment sandbox, and inventory flows. Check readiness, schemas, secret access, and end-to-end state. Enable consumers under control, tracking offsets/lag and DLQs.

### Step 8 — Open Traffic and Measure RTO/RPO

Mark when user journeys recover, measure actual recovery duration and lost or unexplained operations—not just "pods ready". Compare against targets.

### Step 9 — Failback or Retain DR

Decide the new authority. If failing back, resync the old primary from whichever side accepted writes and rehearse reversing direction. Never allow two regions to write concurrently without conflict resolution.

### Step 10 — Retrospective

Archive the timeline, data-loss points, slow manual steps, missing credentials, consumer replay bugs, and runbook edits. Create action items so the next drill measures improvement.

## 36. Minimum Handover-Ready Runbook

Skeleton template:

~~~markdown
# Disaster Recovery Runbook — Order/Payment/Inventory

## Triggers and Decisions
- Activation criteria:
- Incident commander:
- Data authority:
- Required service recovery level:
- RTO/RPO and time window:

## Pre-Operation Safety
- Primary fencing:
- Pause scheduled jobs:
- Credential scope to lock/rotate:
- Captured evidence and timeline:

## Recovery Inputs
- Database backup ID / WAL range:
- Broker cluster/topic recovery source:
- Schema registry snapshot:
- GitOps commit / image digests:
- KMS/secret manager path:
- DNS/network/IAM config revision:

## Execution
- Infrastructure bootstrap:
- Database restore and consistency checks:
- Broker/topic/offset restore:
- Configuration, identity, secret checks:
- Service startup and write restrictions:

## Reconciliation and Acceptance
- Order/Payment/Inventory invariants:
- Replay, duplicates, and DLQ:
- Synthetic user journey:
- SLI, lag, auth, and latency:
- Sign-off to open traffic:

## Post-Cutover
- Actual RTO/RPO:
- Unreconciled data remaining:
- 24h monitoring per policy:
- Failback plan:
- Owners and action items:
~~~

This template only outlines fields to populate, not an auto-executable script. In a real incident, the runbook must link to platform-version-specific actions, approved commands, on-call staff, and backup communication channels.

## 37. Common Mistakes

**Assuming replicas = backup.** Logical corruption, accidental deletes, or intrusions can propagate to replicas. Failure-domain-isolated backups and restore tests are required.

**Measuring only DB startup time.** Checkout can still be down due to broker, secret, DNS, or provider reconciliation. RTO must bind to user journeys.

**Restoring each component to different timestamps and assuming consistency.** Check outbox/inbox, event gaps, business ledgers, and external providers.

**Copying consumer offsets without reconciling the database.** Can skip unapplied messages or replay duplicate side effects.

**Extending broker retention and calling it DR.** Retention does not protect all cluster metadata, ACLs, schema registries, or disaster scenarios.

**Turning on all consumers/CronJobs at once.** Can trigger retry storms, duplicate billing, or conflicting data publishes.

**Restoring Git configs without secrets/KMS.** Images may boot yet fail to decrypt data or authenticate to dependencies.

**Using the `latest` image during DR.** Unclear whether the binary matches restored DB schemas and message formats. Pin vetted digests.

**Failing to fence the old primary region.** If the primary recovers and resumes writes, two conflicting business histories emerge.

**Checking only HTTP 200.** An endpoint can return 200 while order/payment ledgers are broken. End-to-end invariants and synthetic flows are required.

**Keeping backups under the same account/region/credentials as production.** If that failure domain or account is compromised, backups can be lost alongside it.

**Never testing encryption key recovery.** Backup data exists yet cannot be decrypted when KMS/keys are unavailable.

**Treating a rolled-back idempotency ledger as absolute proof.** External side effects may have occurred past the recovery point; reconciliation and business operation keys are needed.

**Ignoring data in DLQs, retry topics, schema registries, and config services.** The system may lose pending workflows or fail to decode events.

**Never rehearsing failback.** Bringing the old primary back can trigger split-brain or overwrite newer DR data.

**Measuring RPO from vendor promises instead of checking real data.** End-to-end RPO must factor in lag, backup integrity, replayability, and consistency.

## 38. Design Checklist Before Approving a DR Plan

1. Which user journeys must recover, and to what functional level?
2. Have business owners approved RPO, RTO, MTPD, and acceptance criteria?
3. Does every database have tested backups/PITR and independent restore permissions?
4. Are backups retained prior to when logical corruption might be detected?
5. Are backups, WAL, configs, and KMS placed outside the same failure domain?
6. Does the broker have a DR strategy for topic data, configs, ACLs, offsets, and retry/DLQs?
7. Can the schema registry recover to decode historical events?
8. Are source-cluster and target-cluster offsets distinguished instead of copied blindly?
9. Are outbox, inbox, idempotency, and business keys sufficient for safe replay?
10. When database and broker recovery points diverge, is there a reconciliation matrix?
11. Can external payment/provider statuses be queried and reconciled?
12. Are identities, secret versions, KMS keys, and TLS certificates recovered securely?
13. Are GitOps configs, IaC, and image digests accessible from the DR region?
14. Is there a known way to stop/disable scheduled jobs and consumers during recovery?
15. Is fencing in place to prevent two regions from accepting writes concurrently?
16. Are synthetic user journeys and correctness checks run prior to cutover?
17. Are dashboards available for actual RTO/RPO, lag, bad events, and reconciliation exceptions?
18. Are rollback/canary and load-limiting controls ready when opening traffic?
19. Are failback runbooks and old-primary resync plans prepared?
20. Has the plan been rehearsed in a production-like isolated environment with tracked improvements?

## 39. Self-Study Exercises

### Exercise A — Unsynchronized Recovery Points

Order DB restores to 10:05, Payment DB to 10:08, secondary broker to 10:02. A `PaymentCompleted` event at 10:06 recorded a successful charge. Build a table of possible states, pick verification sources, and design reconciliation to prevent double charging.

### Exercise B — Offsets Ahead of DB

A consumer committed offset 6,000, yet the database restored to when only messages up to 5,800 had been applied. Describe the risks, how to choose the replay range, idempotency conditions, and how to handle already-executed external side effects.

### Exercise C — Restoring Database from Backup and WAL

Base backup at 00:00, valid WAL archive up to 09:58; the application began writing bad data at 09:55, detected at 10:10. Identify restore/repair options, impact on valid data loss, and why 09:58 is not the default restore target.

### Exercise D — Schema Registry Missing from Backup

The broker retained records, yet the new consumer fails decoding older event versions. Design the metadata list needing recovery, smoke tests, and policies prohibiting deletion of schemas still referenced by historical events.

### Exercise E — Loss of Secret Manager and KMS

Database backups are intact, yet workloads cannot access secrets and decryption keys. Distinguish secrets, secret references, key material, and IAM; propose bootstrap order, verification steps, and how to avoid plaintext secrets in Git/runbooks.

### Exercise F — Post-Failover Split-Brain

The primary region temporarily lost networking and then came back while the DR region had accepted new orders. Design fencing, authoritative source designation, resync mechanics, and conditions permitting failback.

### Exercise G — Checking Actual RTO

An incident disrupts checkout at 14:00; detected at 14:05; database recovers at 14:22; broker at 14:30; consumer/reconciliation at 14:50; users successfully check out again at 15:03. Against a 60-minute RTO target, determine the end timestamp and why 14:22 does not count as full recovery.

### Exercise H — Classifying Broker Data

Some topics carry outbox-regenerable events, some receive partner webhooks, and some are reprocessable analytics streams. Choose backup/replay policies based on non-regenerability and propose how to verify RPO.

### Exercise I — Security Incident

CI and registry credentials are compromised, and image tags are suspected of having been overwritten. Specify how to use digests/signatures/provenance, sanitize runtime, rotate credentials, and select trusted artifacts before restoring production.

### Exercise J — Executive DR Metrics

Design a dashboard displaying actual RTO, actual RPO, recovering user journeys, unreconciled transactions, affected data, and accountable owners. Distinguish confirmed figures from estimates during an active incident.

## 40. Summary

Disaster recovery in microservices is the problem of **recovering a system with distributed state**, not merely restarting a few processes. Databases require backups/PITR and data validation; brokers require strategies protecting records, offsets, metadata, and schemas; configurations require appropriate GitOps, image digests, secret managers, KMS, IAM, and networking. Because these components may recover at **different timestamps**, the system requires idempotency, transactional outbox/inbox, reconciliation, and an authoritative data source per domain.

A trustworthy DR plan must answer four questions: **Which data remains? Which data is lost or unknown? Can new business work proceed without introducing further inconsistency? Are users actually receiving service at the committed level?** Only with evidence of correctness, RPO/RTO compliance, and end-to-end observability can recovery be considered business-complete.

# Persistent Storage and Operational Ownership of Stateful Components

> **Topic:** Software Design Architecture -> System Architecture -> Microservices -> Containers and Orchestration.  
> **Objective:** Understand container and Pod lifecycle limits, design appropriate persistent storage, distinguish guarantees provided by Kubernetes from those that databases or distributed systems must uphold themselves, and clearly assign operational ownership for stateful components.

## 1. The Problem: Containers Come and Go, Business Data Does Not

In microservices, Order Service can run across multiple identical containers. If a Pod crashes or a node fails, the orchestrator creates a replacement Pod; as long as code and configuration remain valid, the service keeps running.

By contrast, the **Order Database**, **message broker**, and **object storage** hold state that must outlive process restarts, node replacements, and application upgrades. Writing critical data to a container's writable filesystem risks losing that data whenever a container or Pod is recreated.

For example, suppose Order Service writes `/app/orders.db` inside its container. Initially the API works fine. When a new image rolls out, the old Pod is deleted and replaced. The data disappears because the container's writable layer is bound to container lifecycle, not business lifecycle.

Consider another case: PostgreSQL runs in a Pod mounting a PersistentVolume. When the Pod is recreated and reattaches the old volume, the database still reads its data. Yet if the storage backend corrupts, an operator deletes the wrong volume, transaction logs go unprotected, or backups fail to restore, **a PersistentVolume will not save the data on its own**.

Distinguish three distinct goals:

1. **Persistence:** Data survives container or Pod replacement.
2. **Availability:** Service continues or recovers promptly when a node, process, or zone fails.
3. **Durability and recoverability:** Committed data is not lost beyond acceptable limits and can be restored after hardware faults, human error, or full cluster loss.

These goals relate closely but are not equivalent. Having a PVC does not imply HA or working backups.

## 2. Stateless vs. Stateful Workloads

| Aspect | Stateless Service | Stateful Component |
|---|---|---|
| Primary data | Stored externally | Owns persistent data or durable state locally |
| Replicas | Pods are easily interchangeable | Often requires node identity, replication, leader/follower roles |
| Restarts | No critical local runtime state to preserve | Must recover WAL, indexes, offsets, membership, or data |
| Scaling | Typically add replicas and load balance | Governed by sharding, quorum, consistency, and storage limits |
| Storage | Ephemeral cache, config, `/tmp` | PVCs, database volumes, object stores, or managed storage services |
| Node failure | Scheduling a new Pod generally suffices for compute | Must handle volume attach, fencing, replica health, and recovery |
| Releases | Rolling updates are relatively straightforward | Must coordinate schemas, protocols, quorum, and upgrade order |

**Stateless does not mean "uses no data."** Order API still reads and writes a database, yet individual Order Pods retain no internal database copy to function. Conversely, PostgreSQL, persisted Redis, Kafka brokers, Elasticsearch nodes, or a self-managed ledger service are stateful components.

**A single service may mix both kinds of state:** Inventory Service uses an external database while keeping a rebuildable local cache. Do not force the entire Pod into a stateful model just for a cache; only data that must survive Pod lifecycles needs durable storage.

## 3. Classify Data Before Choosing Storage

| Data Category | Examples | Recommended Handling |
|---|---|---|
| **Ephemeral, expendable** | Temp files, reloadable caches, scratch space | `emptyDir`, memory, or bounded ephemeral volumes |
| **Committed application state** | Orders, payment ledgers, inventory reservations | Durable database with backups/restore and integrity constraints |
| **Shared files** | Uploaded images, documents, media assets | Object storage or shared filesystem suited to the workload |
| **Transaction logs** | PostgreSQL WAL, database redo logs | Low-latency, durable storage protecting PITR |
| **Message logs / offsets** | Kafka logs, consumer state | Broker with explicit replication, storage, and retention |
| **Configuration** | Endpoints, timeouts, feature flag snapshots | Config repository / control plane rather than ad-hoc app DB tables |
| **Secrets** | DB passwords, signing keys, credentials | Secret manager or Kubernetes Secret per threat model, with access controls and encryption |
| **Artifacts / backups** | DB snapshots, logical dumps, WAL archives | Backup store in a separate failure domain with retention policies |

Design every dataset around **RPO**, **RTO**, security, capacity, read/write throughput, latency, and retention. Never put everything on PersistentVolumes simply because Kubernetes supports them.

Start by asking:

- Does losing this data impact finance, fulfillment, or compliance?
- Can it be reconstructed from another authoritative source?
- What IOPS, throughput, p95/p99 latency, and capacity are required?
- Does it need a single writer or multiple writers?
- Must the volume reattach across nodes or availability zones after failure?
- Which legal jurisdiction governs residency and encryption?
- How long are backups retained, and who last tested a restore?

## 4. Container, Pod, Node, and Volume Lifecycles

Several boundaries are frequently misunderstood:

- **Container filesystem:** The container writable layer is unreliable for business data across recreations.
- **`emptyDir`:** Bound to the Pod lifecycle and shareable across containers in that Pod. Data vanishes when the Pod is removed from its node, though single-container restarts within the same Pod normally preserve it.
- **`hostPath`:** Accesses a node host path directly; ties data to one node, widens security risks, and is non-portable across nodes. Avoid as a default persistence solution for distributed apps.
- **`PersistentVolume` (PV):** Cluster storage resource with a lifecycle independent of Pods.
- **`PersistentVolumeClaim` (PVC):** Request for storage specifying capacity, access modes, and attributes.
- **`StorageClass`:** Policy/provisioner definition for dynamic storage allocation, usually backed by a CSI driver.
- **`CSI driver`:** Storage platform integration component supporting provisioning, attaching, mounting, expansion, or snapshots depending on driver and environment.

Not every PV is a raw block disk; backends may be network block storage, distributed storage, or network filesystems. **Access modes and topology** depend on the driver. Kubernetes orchestrates volume attachment per APIs and infrastructure support, without guaranteeing database-level consistency.

~~~mermaid
flowchart LR
    P[Stateful Pod] --> V[PersistentVolumeClaim]
    V --> PV[PersistentVolume]
    SC[StorageClass] -->|Dynamic provisioning| PV
    PV --> CSI[CSI driver]
    CSI --> DISK[Storage backend]
    B[Backup process] --> OBJ[Backup storage / object store]
    P -.-> B
~~~

This diagram shows dependency paths—it does not imply backups happen automatically when a PVC is provisioned.

## 5. PV, PVC, and `StorageClass`: Provisioning Model

### 5.1. `PersistentVolume` (PV)

A PV represents a storage resource provisioned statically or dynamically. It specifies capacity, access modes, reclaim policy, `storageClassName`, volume mode, and backend metadata.

**A PV is not a business backup contract.** Volume lifetime, backend durability, replication, and restore workflows must be engineered separately.

### 5.2. `PersistentVolumeClaim` (PVC)

Applications request storage through a PVC:

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: orders-data
  namespace: commerce
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: fast-rwo
  resources:
    requests:
      storage: 20Gi
~~~

`fast-rwo` is an illustrative `StorageClass` name; your cluster must provide a matching class. This PVC requests 20 GiB with `ReadWriteOnce`; provisioning and mounting depend on the `StorageClass`, CSI driver, quotas, and topology.

If multiple Pods ever mount the same PVC, verify access modes and concurrent write protections; never treat a PVC as a distributed lock.

### 5.3. `StorageClass`

A `StorageClass` defines the provisioner, parameters, `reclaimPolicy`, `volumeBindingMode`, and `allowVolumeExpansion`:

~~~yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: fast-rwo
provisioner: example.csi.storage.provider
reclaimPolicy: Retain
volumeBindingMode: WaitForFirstConsumer
allowVolumeExpansion: true
parameters:
  tier: fast
~~~

**This is a structural example and cannot be applied verbatim.** Replace `provisioner` and `parameters` with values from a real CSI driver; no generic `example.csi.storage.provider` exists. Only cluster administrators or platform teams should create and manage `StorageClass` definitions.

**`WaitForFirstConsumer`** defers volume binding/provisioning until the scheduler chooses the Pod's node, helping match storage topology. It does not solve every zone-locked or node-locked volume issue; reattachment rules still depend on the backend.

## 6. Access Modes and the Multi-Writer Problem

Common access modes:

| Access Mode | Kubernetes-Level Meaning | Caveats |
|---|---|---|
| **`ReadWriteOnce` (RWO)** | Mountable read/write by a single node | Multiple Pods on that same node may still share access depending on backend; does not enforce single-Pod exclusivity |
| **`ReadOnlyMany` (ROX)** | Mountable read-only across multiple nodes if supported | Suitable for shared read-only datasets |
| **`ReadWriteMany` (RWX)** | Mountable read/write across multiple nodes if supported | Does not provide application locking, transactions, or consistency |
| **`ReadWriteOncePod` (RWOP)** | PVC mountable read/write by strictly one Pod when supported | Reduces risk of concurrent Pods writing to one PVC |

RWO does not enforce per-Pod exclusivity. RWOP requires compatible Kubernetes and CSI driver support—check versions before relying on it.

Never "scale" a single-instance database by mounting the same data directory over RWX into two Pods and letting both write concurrently. That corrupts data. Multi-replica databases require native **replication protocols, leader election, consensus, or cluster managers**.

Likewise, an **RWX filesystem** never provides exactly-once processing or safe distributed locking on its own.

## 7. Reclaim Policies and Data Lifecycle

When a PVC is deleted, what happens to the backing storage depends on the PV's reclaim policy:

- **`Delete`:** Backend storage may be deleted automatically once the claim is released, per driver/controller behavior.
- **`Retain`:** The PV and backend volume are preserved for manual operator review, recovery, or cleanup.
- **`Recycle`:** Deprecated legacy mechanism unsuitable for modern workflows.

A reclaim policy is not a **backup strategy**. `Retain` prevents immediate deletion when a claim disappears, yet offers zero protection against corruption, ransomware, regional storage loss, or direct deletion in the storage provider.

With StatefulSets using `volumeClaimTemplates`, PVCs are normally retained across StatefulSet deletion or scale-down depending on retention policy configuration; always verify active settings, as newer policies can enable automatic PVC deletion.

Before deleting any stateful component, clarify:

1. Must the data be retained for recovery?
2. Which PVCs, PVs, and backend volumes belong to the service?
3. Is the latest verified backup restorable?
4. Are legal holds or compliance retention rules active?
5. Do any consumers, replicas, or jobs still reference that storage?
6. Who holds authority to approve physical data deletion?

Never lump **deleting a Deployment**, **deleting a PVC**, and **deleting a backend disk** into one indiscriminate cleanup step.

## 8. What Guarantees Does `StatefulSet` Provide?

**`StatefulSet`** is a workload controller suited for Pods needing stable identity or per-replica storage. It provides:

- **Predictable Pod names** with ordinal indexes (`postgres-0`, `postgres-1`).
- **Stable network identity** via a headless Service and DNS when configured properly.
- **`volumeClaimTemplates`** creating a dedicated PVC per replica (`data-postgres-0`, `data-postgres-1`).
- Ordered Pod creation, deletion, and rolling update policies.
- Reattaching the matching ordinal's PVC when replacing a Pod, subject to storage driver and scheduler constraints.

`StatefulSet` **does not** automatically:

- Replicate database data from Pod 0 to Pod 1.
- Implement leader election, quorum, or fencing.
- Perform backups or PITR.
- Keep a database available when an entire zone goes down.
- Coordinate safe schema or protocol upgrades.
- Repair corrupted data.
- Guarantee acknowledged writes meet business RPO durability.

Setting `replicas: 3` on a `StatefulSet` running a standalone PostgreSQL image does not create an HA PostgreSQL cluster. Each Pod initializes an independent database on its own PVC, and sending writes across Pods creates divergent data. Use an operator or official clustered replication architecture.

## 9. Kubernetes Example: Single-Replica PostgreSQL to Study Persistence

This manifest demonstrates **headless Service + StatefulSet + `volumeClaimTemplates`** for studying storage lifecycles in lab/test environments. **It is not a production HA PostgreSQL setup:** it runs a single instance with no backups, TLS, network policies, monitoring, production sizing, PDB, or upgrade automation.

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: postgres-headless
  namespace: commerce
spec:
  clusterIP: None
  selector:
    app: orders-postgres
  ports:
    - name: postgres
      port: 5432
      targetPort: 5432
---
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: orders-postgres
  namespace: commerce
spec:
  serviceName: postgres-headless
  replicas: 1
  selector:
    matchLabels:
      app: orders-postgres
  template:
    metadata:
      labels:
        app: orders-postgres
    spec:
      containers:
        - name: postgres
          image: postgres:16
          ports:
            - name: postgres
              containerPort: 5432
          env:
            - name: POSTGRES_DB
              value: orders
            - name: POSTGRES_USER
              value: appuser
            - name: POSTGRES_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: orders-db-credentials
                  key: password
            - name: PGDATA
              value: /var/lib/postgresql/data/pgdata
          volumeMounts:
            - name: data
              mountPath: /var/lib/postgresql/data
          resources:
            requests:
              cpu: "250m"
              memory: 512Mi
            limits:
              memory: 1Gi
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes:
          - ReadWriteOnce
        storageClassName: fast-rwo
        resources:
          requests:
            storage: 20Gi
~~~

Prerequisites to test:

- Namespace `commerce` exists.
- Secret `orders-db-credentials` is provisioned securely with key `password`. Never commit plaintext passwords to Git.
- `StorageClass` `fast-rwo` exists and supports the target node/zone.
- Platform permits pulling the image; production should pin an immutable **digest** with image scanning and mirroring.
- A client or service verifies database reads/writes; a running Pod alone proves nothing about durability.
- For stable client access, pair with dedicated Services for writer/read-only endpoints per topology; the headless Service primarily supports Pod identity.

In this StatefulSet, the PVC will be named `data-orders-postgres-0`. When `orders-postgres-0` is recreated, it reattaches the same PVC as long as the backend volume remains intact and attachable from the scheduled node/zone. Do not delete the PVC when testing Pod recreation.

Using `postgres:16` simplifies the example; production deployments must manage supported patch versions, container user permissions, storage IOPS, startup/readiness/liveness probes, TLS, secret rotation, update strategies, and backups/restore. Ensure liveness probes never restart a recovering DB aggressively.

## 10. Verifying Persistence Without Confusing It with Durability

A minimal persistence test:

1. Create the Pod/PVC and wait for the database to start.
2. Create a table and insert a test record.
3. Confirm the PVC bound to a matching PV.
4. Delete **only the Pod** so StatefulSet recreates the same ordinal.
5. Read the record back from the new Pod.
6. Confirm the original PVC/PV remained attached.

If the record survives, the test demonstrates survival across **Pod recreation** under those conditions. It **does not prove**:

- The backend survives losing an entire storage zone.
- Data survives power loss mid-`fsync`.
- Backups can actually restore.
- Accidental PVC deletion can be recovered.
- Another replica can safely assume writer leadership.
- Production RPO/RTO targets are met.

Proving durability and recoverability requires fault injection across real failure domains and scheduled restore drills on realistic datasets.

## 11. Managed Database vs. Operator vs. Self-Managed

| Option | Advantages | Remaining Responsibilities |
|---|---|---|
| **Managed database** | Provider manages portions of infra, backups, patching/replication per SLA | Schemas, data integrity, permissions, connection pools, SLOs, restore validation, cost, recovery drills |
| **Database operator on Kubernetes** | Automates cluster lifecycle, failovers, and backups where supported | Operating operator/CSI/storage, validating automation, controlling upgrades |
| **Manual self-managed StatefulSet** | Maximum flexibility, deep internals learning | Full ownership of HA, failover, backups, fencing, upgrades, monitoring, recovery |
| **Stateless services + external managed storage** | Easy horizontal scaling and rollouts for app Pods | Network dependency, latency, quotas, security, storage SLA contracts |

**There is no universal dogma like "every database must run in Kubernetes" or "no database belongs in Kubernetes."** Weigh operational expertise, RPO/RTO, failure domains, cost, data residency, latency, and vendor support.

For teams lacking hands-on database cluster recovery experience, managed databases sharply reduce infrastructure risk. Still, never assume a managed service absolves app teams from testing restores, validating migrations, auditing access, or verifying business recovery.

If adopting an operator, study the **specific operator's contract**: replica topology, sync vs. async replication, failover mechanics, fencing, backup/restore, version upgrades, split-brain prevention, and storage requirements. Never assume all operators offer equal guarantees.

## 12. Replication, High Availability, and Backups Are Three Separate Mechanisms

### 12.1. Replication

Copies state across replicas to improve availability and/or durability depending on mode—synchronous or asynchronous.

**Replication is not a backup:** if an accidental `DELETE` runs or corruption writes to primary, replication faithfully propagates that deletion or corruption to every replica.

### 12.2. High Availability

The ability to keep serving or recover quickly when a component fails. For databases, true HA often requires:

- Clear leader/follower roles.
- Health and membership checks resistant to false positives.
- Sufficient replication state to promote safely.
- Fencing old writers before a new writer accepts traffic.
- Quorum/consensus per the database or cluster manager design.
- Client routing pointing cleanly to the current writer.
- Safe recovery after network partitions.

Increasing `replicas` alone never creates HA.

### 12.3. Backup / Restore

Preserving historical, restorable copies outside the primary runtime. Requires retention schedules, security, integrity checks, PITR logs where needed, and regular restore drills.

### 12.4. RPO and RTO

- **RPO — Recovery Point Objective:** Maximum acceptable data loss window (e.g., 5 minutes).
- **RTO — Recovery Time Objective:** Target time to restore service after an outage (e.g., 30 minutes).

Both are **requirements**; having volumes or three replicas does not prove compliance. Validate them through fault and restore drills with measured timings.

An asynchronously replicated database may fail over quickly yet lose the most recent writes not yet shipped to replicas. Synchronous replication narrows the data-loss window at the expense of write latency and availability during network partitions. Policy must reflect business priorities.

## 13. Special Care with Quorum, Split-Brain, and Fencing

In distributed stateful systems, a network partition can leave two nodes both believing they are the active leader if safeguards fail.

**Split-brain** occurs dangerously when two writers simultaneously accept updates to the same logical dataset or shared storage, causing divergent state or corruption.

Distinguish clearly:

- **Pod readiness:** Is the Pod advertising readiness for traffic?
- **Leader election:** Which node holds authority to accept writes?
- **Quorum:** Does a majority agree on cluster membership and state?
- **Fencing / STONITH equivalents:** What prevents a deposed writer from continuing to write?
- **Storage attachment fencing:** Does the backend block two nodes from dangerously writing to one volume during ownership handoff?

StatefulSets and PVCs do not implement these mechanisms on their own. When running HA PostgreSQL, Kafka, etcd, or Elasticsearch, rely on their purpose-built cluster managers and understand their consistency guarantees.

An isolated database leader whose Pod still reports `Running` is not safe to accept writes. Endpoint routing and liveness checks must respect leader/follower roles without routing split writes or triggering restart loops during cluster recovery.

## 14. Storage Topology: Node, Zone, Region, and Scheduler

A volume may be locked to a single **availability zone**. If a Pod moves from zone A to a node in zone B:

- The scheduler may find no eligible node matching volume affinity.
- The PVC is already bound to a PV in zone A.
- The storage backend cannot attach across zones.
- The Pod remains **`Pending`** even though the cluster has plenty of CPU and RAM.

**`WaitForFirstConsumer`** aligns initial volume creation with the Pod's scheduled node, yet it cannot turn a zonal disk into multi-zone storage.

Topology guidelines:

1. Map which nodes, zones, and regions your storage backend spans.
2. Align node affinity, anti-affinity, and topology spread with actual database cluster topology.
3. For multi-zone replicas, provision separate per-replica storage and application-level replication.
4. Place backups in a separate failure domain: same-zone backups do not survive zone loss.
5. Account for cross-zone replication latency and data-transfer cost.
6. Maintain runbooks for `Pending` Pods caused by volume attachment or zone outages.

**`PodDisruptionBudget` (PDB)** restricts voluntary disruptions such as node drains, yet cannot stop node crashes, disk corruption, or involuntary outages—nor does it replace database cluster failover managers.

## 15. Operating Backups, Snapshots, and PITR

### 15.1. Storage Snapshots Are Not Always Database-Consistent Backups

A CSI **`VolumeSnapshot`** captures volume state as supported by the storage driver. Storage-layer snapshots capture a point-in-time block view, **without automatically guaranteeing application consistency** while writes are active.

Databases maintain dirty memory buffers, transaction logs, multiple volumes, and flush ordering. Snapshotting a live database may yield only a **crash-consistent** image requiring careful understanding of DB recovery rules.

Safer approaches use official database backup tools or coordinate quiesce/checkpoint steps with snapshots per vendor documentation. Never run `fsfreeze` or pause production writes without fully understanding availability impact.

### 15.2. Logical Backups

For example, PostgreSQL `pg_dump` exports logical SQL/archive dumps. Useful for selective restores, migrations, and smaller backups; speed, consistency, and RPO suitability depend on data size and frequency.

Logical dumps alone cannot replace WAL-based PITR when near-zero data loss or fine-grained point-in-time recovery is required.

### 15.3. Physical Backups and WAL Archiving

For PostgreSQL, combine physical base backups with **WAL archiving** to replay up to an exact point in time within the retention window. Continuous WAL segments are critical: missing a single WAL file breaks replay past that gap.

Operational controls:

- Verify scheduled backup completion and checksum integrity.
- Store backups outside the primary database's failure domain.
- Retain WAL/archive logs long enough to cover target recovery points.
- Enforce encryption, key management, and restore access controls.
- Measure restore transfer speeds against disaster-recovery windows.
- Validate restorability across database version upgrades.
- Rehearse restores and run queries checking data and domain invariants.

### 15.4. Never Couple Backups to the Same Cluster

If the database, backup jobs, backup catalogs, and object storage endpoints all reside inside the same cluster or unprotected account, a cluster-wide outage or compromised credential can wipe out both live data and backups.

Enforce **failure-domain separation**, deletion protection, backup immutability/retention locks where required, and out-of-band credential recovery.

### 15.5. Restore Drills

A realistic restore drill should:

1. Pick a specific recovery point and simulated failure scenario.
2. Provision an isolated recovery environment.
3. Restore the backup, snapshot, and WAL per database documentation.
4. Verify the database boots cleanly and finishes transaction log recovery.
5. Audit data integrity using checksums, row counts, and business invariants.
6. Verify permissions, migration state, schemas, and application compatibility.
7. Measure actual RTO and achieved RPO.
8. Log runbook gaps and fix procedures.

**A green backup job proves only that the job exited zero.** Trust comes only from proving you can restore and use the resulting data.

## 16. Failure Matrix: Which Layer Actually Saves Data?

| Incident | PVC / PV | Replication / HA | Backup / Restore |
|---|---|---|---|
| Container crash | Data normally survives on attached volume | Replicas can serve during restart | Usually not needed |
| Pod deleted | PVC can reattach to replacement Pod | Traffic shifts to healthy replicas | Usually not needed |
| Temporary node loss | Depends on backend attach/mount rules | Replicas on other nodes take over | Used if volume cannot recover |
| Zone loss | Volumes in that zone may be unreachable | Multi-zone replication can sustain service | Needed if data is lost or no valid replica exists |
| Accidental PVC/volume deletion | Data may be lost | Replication may not shield against storage deletion | Backup / PITR likely required |
| App bug `DELETE`s data | PV stays healthy yet holds bad data | Bad writes replicate to all replicas | PITR / repair / reconciliation |
| Database corruption | Does not self-heal | Corruption can propagate | Clean backup + integrity checks |
| Ransomware / leaked credentials | Requires IAM and isolation | Replicas may be encrypted/wiped too | Protected immutable backups + recovery runbook |
| Total cluster loss | Cluster PVCs/PVs may be inaccessible | Off-cluster DR if provisioned | Restore into a new environment |
| Broken DB upgrade | Storage intact yet schema/data incompatible | Replicas may upgrade together | Roll forward / restore / repair per state |

No single layer covers every row. Resilient systems combine **isolation, replication, backups, and rehearsed recovery**.

## 17. Stateful Component Considerations by Type

### 17.1. Relational Databases

PostgreSQL and MySQL manage transactions, indexes, WAL/redo logs, replication state, and schemas. Enforce transaction durability, recovery, backups, connection budgets, and migrations.

Never let multiple independent PostgreSQL Pods write to the same `PGDATA` merely because RWX storage allows mounting it. Use supported replication/clustering and a clear writer endpoint.

### 17.2. Redis and Caches

Redis may act as a **rebuildable cache** or a data store holding locks, sessions, or workflow state. Durability expectations differ sharply:

- **Pure cache:** Losing cache is tolerable, provided backends are shielded against cache stampedes.
- **Session store:** Losing state logs users out; align with SLAs.
- **System-of-record data:** Evaluate Redis persistence and replication as a full stateful system.

Never use volatile Redis as the sole source of truth for payments or inventory without explicit durability and recovery design.

### 17.3. Kafka or Message Brokers

Brokers manage logs, queues, retention, partitions, replica placement, and cluster membership. Per-broker PVCs preserve local logs, yet **message durability** depends on replication factor, in-sync replicas (`ISR`), producer `acks`, idempotence, retention, and cluster health.

When replacing broker Pods, preserve broker identities, storage, and quorum controllers per broker architecture. Never mount multiple partition replicas onto one shared directory to "share data."

### 17.4. Search Indexes

Elasticsearch/OpenSearch maintains indexes, replicas, and snapshots. Indexes can be rebuilt from primary databases or event streams if full history exists—measure rebuild times! If an index holds non-reconstructible data, protect it as a primary source of truth.

### 17.5. Object Storage

Object stores manage blobs and metadata via dedicated APIs. Never save important user uploads to local disks of API Pods. Define lifecycle/retention rules, object versioning where helpful, encryption, access policies, and cross-domain replication/backups.

### 17.6. Work Queues and Schedulers

Workers may need no local volume, yet **job state** must stay durable: queues, checkpoints, retries, idempotency, and duplicate handling. Using a Pod's local temp filesystem as the sole queue loses pending jobs whenever the Pod is replaced.

## 18. Data Consistency Across Microservices

Database-per-service means there is no single global ACID transaction spanning all services.

Suppose Order and Payment maintain separate databases:

- Order marks `PAYMENT_PENDING`.
- Payment charges the card and commits.
- Network times out before the response reaches Order.
- Order does not know whether the charge succeeded.

Even with rock-solid PVs on both databases, cross-service state diverges briefly. Protect correctness using:

- **Idempotency keys** on side-effecting calls.
- **Transactional outbox/inbox** or reliable event delivery to prevent lost state transitions.
- **Sagas and compensating actions** for multi-step workflows.
- **Reconciliation jobs** to detect and repair drift.
- **Explicit state machines** separating pending, unknown, failed, and succeeded states.
- **Event versioning and schema compatibility** so older consumers handle backlog safely.

This **data correctness** layer sits above storage durability. A PV cannot create atomic transactions across Order and Payment.

## 19. Upgrades, Migrations, and Compatibility Windows

Upgrading stateful components is far trickier than bumping stateless API images. Before upgrading:

1. Verify compatibility of data formats, on-disk storage formats, cluster protocols, and plugins.
2. Check supported upgrade paths; intermediate versions may be mandatory.
3. Verify fresh backups and restore points before destructive steps.
4. Understand how rolling restarts affect leaders and quorum.
5. For schema migrations, apply **expand–migrate–contract** while old and new app versions overlap.
6. Retain older read/compatibility paths long enough to cover app rollbacks.
7. Watch replication lag, backlogs, latency, and disk consumption.
8. Validate real data queries and business checks post-upgrade—not just Pod `Ready` status.

**Rolling back a container image does not roll back on-disk database formats.** Many storage engines upgrade disk formats irreversibly; older binaries may refuse to start. Always verify version compatibility before counting on image rollbacks.

### 19.1. Destructive Migrations

Dropping columns, changing column semantics, re-encoding values, or purging historical rows can be irreversible. A "down migration" can restore a column name without restoring lost values. Back up or plan roll-forward repairs beforehand.

### 19.2. Rolling Upgrades and Quorum

In multi-replica clusters, upgrade Pods in deliberate order, preserving quorum, protecting leaders, and bounding simultaneous unavailability. **`PodDisruptionBudget`** limits voluntary evictions, yet does not replace database or operator upgrade procedures.

## 20. Operational Ownership Governance

The hardest part of stateful microservices is rarely the YAML—it is knowing **who owns each class of risk**.

Example division of responsibilities:

| Responsibility | Application / Service Team | Platform / SRE Team | DBA or Managed Provider |
|---|---|---|---|
| Data invariants and business rules | **Primary owner** | Supports | Supports |
| Schema migrations, queries, indexes | **Co-owns with DBA** | CI/CD pipelines | **Database expertise** |
| `StorageClass` / CSI / PV backend | Defines IOPS, durability, topology needs | **Owns K8s/storage infra** | Provider manages SLA contract |
| DB cluster replication / failover | Understands business risk | Varies by operating model | **Owns DB cluster ops** |
| Backup policy / RPO / RTO | **Sets business targets, validates results** | Runs operational automation | Tooling and restore execution |
| Restore drills and data reconciliation | **Verifies business data integrity** | Coordinates infra recovery | Restores database engine |
| Security and data access | API auth, tenant rules, service accounts | RBAC, network, storage IAM | DB roles, encryption, tooling |
| Capacity, latency, and availability | Service SLOs, connection pools | Nodes, disks, networking | DB/storage engine tuning |
| Incident response | **Service on-call; assesses business impact** | **Platform on-call; restores infra** | DB specialist or vendor support |
| Data deletion / retention | **Data owner approves** | Executes infra cleanup per process | Snapshot/backup lifecycle |

This matrix is an **illustrative split**; organizations allocate roles differently. What matters is leaving **zero unowned gaps**. A managed database may handle engine patching and automated snapshots, yet the application team still owns knowing which data is authoritative, defining recovery targets, and verifying restored business state.

### 20.1. Minimal RACI

For high-risk actions like "deleting a production PVC," clearly establish:

- **Responsible:** Who executes the operation?
- **Accountable:** Who approves data retention or deletion?
- **Consulted:** Who verifies backups and downstream consumers?
- **Informed:** Who needs notice of downtime or impact?

Do not bury routine Pod restarts under heavy approval gates, yet enforce strict ownership, auditing, and safeguards on operations that can delete data or alter replication topology.

## 21. Essential Observability Metrics

### 21.1. Storage-Level Metrics

- PVC/PV capacity and filesystem **used bytes / available bytes**.
- Remaining **inodes** on inode-constrained filesystems.
- Read/write IOPS, throughput, latency, and **`fsync` latency** where exposed.
- Disk queue depth, saturation, and I/O throttling.
- Storage errors, attach/mount failures, and volume provisioning errors.
- Snapshot/backup sizes, durations, failures, and age of last verified backup.

### 21.2. Database / Cluster-Level Metrics

- Database availability, readiness, and error rates.
- Query p50/p95/p99 latency, long-running transactions, and lock waits.
- Connection counts, pool exhaustion, and wait timeouts.
- Replication lag, WAL/archive lag, and sync state.
- Leader/quorum status, failover counts, and failover durations.
- Transaction commit/rollback rates.
- WAL size, table/index bloat, and vacuum/compaction times.
- Slow queries, deadlocks, and integrity alerts.

### 21.3. Business-Level Metrics

- Orders stuck in invalid or prolonged pending states.
- Duplicate payments or records needing reconciliation.
- Lingering inventory reservations after order cancellations.
- Consumer backlogs, DLQ counts, and per-topic/partition lag.
- Read-model or search-index projection lag.
- Unreconciled records following an incident.

### 21.4. Recovery Metrics

- **Achieved RPO** during drills or real incidents.
- **Actual RTO** broken down by failure type.
- Backup success rates and count of verified restorable backups.
- Timestamp of last restore drill and open findings.
- Failover counts, outcomes, and write unavailability impact.

Never rely solely on a "disk 90% full" alert. A database with 30% free disk can still fail SLOs due to spiking `fsync` latency, transaction timeouts, or runaway replication lag.

## 22. Capacity Planning for Storage

### 22.1. Capacity Is More Than Current Table Size

Estimate total need as:

**Required capacity = current data + projected growth + indexes + WAL/logs + maintenance headroom + incident buffer.**

For example, a database with 200 GiB data, 80 GiB indexes, growing 10 GiB/day over a 30-day runway without resizing:

- Current data + indexes: 280 GiB.
- 30-day growth: 300 GiB.
- Subtotal before WAL, bloat, and maintenance buffer: ~580 GiB.

These numbers are illustrative; retention, compaction, index rebuilds, and backend snapshots can push real demand higher. Never size production tightly to bare subtotals.

### 22.2. Storage Expansion

When a `StorageClass` sets `allowVolumeExpansion: true`, PVCs can request larger capacity per driver workflows. Keep in mind:

- Not all backends support volume expansion.
- Filesystem resizing may require online or offline steps depending on driver and filesystem.
- Almost no storage backend supports **shrinking** volumes.
- The database itself may require configuration or operational steps.
- Larger disks do not automatically fix IOPS bottlenecks or hot partitions.

### 22.3. Cost vs. Performance

"Fast" storage often bills for provisioned IOPS, throughput, capacity, snapshots, and cross-zone traffic. Match tiers to workload needs:

- Transactional OLTP is highly sensitive to `fsync` latency.
- Analytics and search demand sustained throughput.
- Brokers need continuous sequential write capacity and retention space.
- Backups need sufficient bandwidth to finish inside RTO/RPO windows.

A cheap, slow `StorageClass` can leave Pods `Ready` while the database consistently misses SLOs.

## 23. Securing Stateful Components

### 23.1. Access Control and Isolation

- Enforce **least privilege** across namespaces, ServiceAccounts, and Kubernetes RBAC.
- Standard app workloads rarely need permission to create/delete PVCs or alter StorageClasses.
- Restrict DB paths with `NetworkPolicy`, verifying actual CNI enforcement.
- Scope database accounts by function, separating migration/admin roles from runtime app accounts.
- Never mount a sensitive PVC into unauthorized Pods.
- Restrict access to Secrets, snapshots, and backups.

### 23.2. Encryption

- Enforce TLS/mTLS for network transport per threat model.
- Enable encryption at rest on storage backends and clarify key ownership.
- Encrypt and protect all backups and snapshots.
- Never store encryption keys solely alongside the encrypted data they protect.
- Maintain key rotation and disaster-recovery key restoration procedures.

### 23.3. File Permissions and Container Users

Volumes carry POSIX owners/groups, file modes, and CSI/backend protections. `securityContext`, `runAsUser`, and `fsGroup` help align access depending on image and driver—test against your specific database image and platform policy instead of copying snippets blindly.

Never fix permission errors by running database Pods privileged or setting `0777` on production data. Resolve mount options and process UIDs cleanly.

### 23.4. Guarding Against Accidental Deletion and Leaks

- Enable audit logging for deletes, attaches, snapshots, and restores.
- Restrict backend disk and backup object deletion rights.
- Enforce backup retention locks / immutability for critical data.
- Keep plaintext passwords, secret-bearing connection strings, and sensitive rows out of logs.
- Alert on unexpected PVC/PV deletions, missing snapshots, key edits, or IAM policy changes.

## 24. Cross-Service Incident Recovery

Suppose Order Database is restored to 10:00, while Payment Database still contains successful charges committed at 10:05.

At that point:

- Order lacks records from 10:00–10:05.
- Payment records money collected.
- Inventory still holds reservations.
- Brokers still retain events published after 10:00.
- Notifications already sent confirmation emails.

**Restoring Order Database alone does not rewind the outside world.**

Recovery requires:

1. Determining the recovery point of every affected data store.
2. Identifying the window of missing or diverged transactions.
3. Reconciling Order against Payment ledgers, Inventory reservations, and event logs.
4. Using idempotency keys, transaction IDs, and event IDs to prevent duplicate side effects.
5. Applying verified business repair or compensation workflows.
6. Rebuilding read models, caches, or search indexes where needed.
7. Recording audit trails and verifying zero remaining business invariant violations.

**Never blindly replay all messages.** Consumers may have already processed events prior to the DB restore; un-deduplicated replay can double-charge cards, resend emails, or corrupt records.

## 25. Day-2 Operations for StatefulSets and Databases

Every "day-2" task needs an owner, schedule, and runbook:

| Operation | What to Verify |
|---|---|
| Pod restart | Data persistence location, downtime impact, volume reattach duration |
| Node drain | PDBs, replication/quorum state, leadership, storage topology |
| Image upgrade | On-disk data compatibility, fresh backups, rollback testing |
| Storage expansion | CSI expansion support, filesystem and DB resize steps |
| Scale-down | Which Pods/PVCs remain, safe member removal from cluster |
| Changing `StorageClass` | Changing a PVC field does not migrate data; plan explicit data migration |
| Zone / region migration | Replicas/backups, network latency, data residency, failover |
| Secret rotation | Dual-credential overlap, connection refresh, zero reuse of leaked keys |
| Schema migrations | Backward/forward compatibility, backfills, checkpoints, roll-forward/back |
| Restore | Recovery point, isolated rehearsal, data reconciliation, RPO/RTO |
| Service decommissioning | Retention rules, PV reclaim policy, backup archival, deletion sign-off |

**GitOps** manages declarative StatefulSet, Service, and StorageClass manifests, yet external operational state still needs dedicated management: schemas, DB users, replication membership, backups, secrets, and business data.

If GitOps continuously reapplies desired state, manual emergency fixes on the cluster can be overwritten—runbooks must specify how to update the source of truth cleanly.

## 26. Practical Architecture for Order / Inventory / Payment

A clean separation of responsibilities:

~~~mermaid
flowchart TB
    C[Client] --> GW[API Gateway]
    GW --> O[Order API replicas]
    GW --> I[Inventory API replicas]
    O --> ODB[(Order DB)]
    I --> IDB[(Inventory DB)]
    O --> P[Payment API replicas]
    P --> PDB[(Payment DB)]
    O --> OB[Transactional outbox]
    OB --> BR[Message broker]
    BR --> N[Notification consumer]
    DBBACK[Backup / PITR storage] -.-> ODB
    DBBACK -.-> IDB
    DBBACK -.-> PDB
~~~

Design assumptions:

- Order API, Inventory API, and Payment API run as **stateless Pods** scaling independently.
- Each service owns its own database/schema aligned to business boundaries.
- Databases run as managed services or dedicated stateful clusters with clear operational owners.
- The message broker is stateful with dedicated replication, retention, and monitoring.
- Outbox coordinates DB commits with event publishing intent.
- Backups live in an independent failure domain and undergo regular restore drills.
- Payment and inventory workflows enforce idempotency and reconciliation.

Good design does not pretend databases are stateless. It draws **clear state boundaries** so stateless app Pods can be replaced freely while every stateful component receives dedicated operational rigor.

## 27. Hands-On Labs: Observing `emptyDir` vs. PVC

**Lab A — Ephemeral data**

1. Create a Pod with an `emptyDir` volume and write a test file.
2. Restart the container inside the same Pod; observe the file typically persists.
3. Delete the Pod and create a new one; observe data from the old `emptyDir` is gone.

**Lab B — Data surviving Pod recreation**

1. Provision a PVC via an appropriate `StorageClass` and mount it in a single-replica StatefulSet.
2. Insert a record into the test database.
3. Identify the active Pod, PVC, and PV.
4. Delete the Pod so StatefulSet recreates the same ordinal.
5. Query the record to confirm persistence.
6. Inspect events during volume detach and attach.

**Lab C — Simulating a storage outage**

1. In an isolated lab, simulate the storage backend becoming temporarily unmountable.
2. Observe `Pending`/`ContainerCreating` states and volume attachment errors.
3. Restore backend connectivity or move back to a supported topology.
4. Never delete PVCs/PVs as a "quick fix" when data must be preserved.
5. Record observed RTO.

**Lab D — Restoring from backup**

1. Populate a test database with verifiable records.
2. Take a backup using supported database tooling.
3. Restore into an isolated instance/namespace.
4. Verify checksums and domain invariants.
5. Record restore duration, accessibility, and data loss relative to targets.

Never delete disks, overwrite data via restores, or inject faults in production merely for practice.

## 28. Knowledge Check Questions

**1. If a Pod is deleted and recreated, does data in `emptyDir` survive?**  
No. `emptyDir` is tied to the Pod lifecycle; container restarts inside the same Pod can preserve it, but a newly created Pod gets a fresh empty volume.

**2. Does having a PVC mean you have backups?**  
No. A PVC provisions and attaches storage; backups and restores must be engineered and operated separately.

**3. Does a 3-replica PostgreSQL StatefulSet automatically create an HA cluster?**  
No. StatefulSet manages ordinal identity, lifecycle, and per-ordinal PVCs, whereas replication, leadership, quorum, failover, and fencing require database or operator mechanisms.

**4. Does RWO guarantee only one Pod can ever write to a PVC?**  
Not strictly. RWO restricts mounting to one node; multiple Pods on the same node can share access under certain conditions. Use RWOP with CSI support where single-Pod mount enforcement is needed, alongside app-level safeguards.

**5. Does RWX allow multiple database processes to write to the same data directory?**  
No. RWX governs multi-node mounting, not database locking or transactional consistency.

**6. Why does replication not replace backups?**  
Accidental deletions or corruption replicate across every replica. Backups preserve historical recovery points.

**7. Are storage snapshots always database-consistent?**  
No. Storage snapshots may only be crash-consistent; coordinate with database backup/checkpoint mechanics and validate restores.

**8. If a zone fails, can a Pod automatically attach the same volume in another zone?**  
Depends on storage backend, topology, and volume affinity. Zonal volumes typically cannot attach across zones unless backed by multi-zone replication.

**9. What do RPO = 5 minutes and RTO = 30 minutes mean?**  
The business tolerates at most ~5 minutes of data loss and targets restoring service within 30 minutes. Both must be verified by drills, not just written down.

**10. Who is responsible for verifying data after a managed database restore?**  
The business/data-owning application team must validate business invariants and reconciliation; the provider or DBA executes engine/infrastructure recovery.

**11. Can you always roll back a database image after an on-disk format upgrade?**  
Never assume so. Verify backward compatibility of storage/data formats; rolling forward or restoring from backup may be required.

**12. After restoring Order DB to an earlier timestamp, why must you reconcile with Payment?**  
Payment may have committed charges during the lost window, leaving cross-service state inconsistent and risking duplicate transactions on retries.

## 29. Pre-Production Checklist for Stateful Components

### Storage and Topology

- [ ] Classify which data is source-of-truth vs. rebuildable.
- [ ] Verify PVC/PV, `StorageClass`, CSI driver, and access modes match requirements.
- [ ] Confirm zone affinity, attach/mount behavior, and capacity limits.
- [ ] Understand reclaim policy and PVC retention settings.
- [ ] Ensure no unsupported multi-writer setup writes to a shared database directory.
- [ ] Size IOPS, throughput, and capacity headroom for workload peaks.

### Availability and Recovery

- [ ] Define replication topology, leader/quorum behavior, and fencing where needed.
- [ ] Establish clear RPO and RTO per business dataset.
- [ ] Isolate backups in a separate failure domain with proper retention and encryption.
- [ ] Perform restore drills with integrity verification evidence.
- [ ] Test Pod, node, zone, and storage-backend failure scenarios.
- [ ] Maintain runbooks for failover, rollback/roll-forward, and data reconciliation.

### Security and Operations

- [ ] Enforce least privilege across RBAC, ServiceAccounts, DB roles, and IAM.
- [ ] Assign owners and rotation for secrets/credentials; keep them out of code.
- [ ] Apply network/TLS/encryption-at-rest per threat model.
- [ ] Monitor disk/IOPS/latency, replication lag, backup age, and business invariants.
- [ ] Assign clear owners for migrations, backups, restores, patching, deletion, and incidents.
- [ ] Enforce deletion approval and data retention policies.
- [ ] Verify mixed-version compatibility across rolling upgrades.

## 30. References

- Kubernetes — Persistent Volumes: https://kubernetes.io/docs/concepts/storage/persistent-volumes/
- Kubernetes — PersistentVolumeClaims: https://kubernetes.io/docs/concepts/storage/persistent-volumes/#persistentvolumeclaims
- Kubernetes — Storage Classes: https://kubernetes.io/docs/concepts/storage/storage-classes/
- Kubernetes — StatefulSets: https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/
- Kubernetes — Ephemeral Volumes: https://kubernetes.io/docs/concepts/storage/ephemeral-volumes/
- Kubernetes — Volume Snapshots: https://kubernetes.io/docs/concepts/storage/volume-snapshots/
- Kubernetes — Pod Disruption Budgets: https://kubernetes.io/docs/tasks/run-application/configure-pdb/
- Kubernetes — CSI drivers: https://kubernetes-csi.github.io/docs/
- PostgreSQL — Backup and Restore: https://www.postgresql.org/docs/current/backup.html
- PostgreSQL — Continuous Archiving and Point-in-Time Recovery: https://www.postgresql.org/docs/current/continuous-archiving.html
- PostgreSQL — High Availability, Load Balancing, and Replication: https://www.postgresql.org/docs/current/high-availability.html
- AWS Well-Architected — Reliability Pillar: https://docs.aws.amazon.com/wellarchitected/latest/reliability-pillar/welcome.html

**Takeaway:** Kubernetes can provision storage and preserve identities and PVC bindings across stateful Pod recreations. **Data survival across faults, consistency, failover, and recovery** still depend on backend capabilities, database/broker internals, backups, architectural choices, and explicitly assigned operational ownership.

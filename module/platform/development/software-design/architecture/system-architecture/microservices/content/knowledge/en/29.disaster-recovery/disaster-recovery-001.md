# Distinguishing High Availability from Disaster Recovery in Microservices

## 1. Context and Goals

A microservices system can run 30 replicas across multiple servers and automatically restart when a pod fails, yet still stop operating completely if the deployment region is lost, the database is deleted, or an administrator account is compromised. Conversely, a system with backups in another region might be recoverable after a day, but fail to meet users' requirements for continuous service.

Two goals are often confused:

- **High Availability (HA):** minimizing disruption during expected failures, typically through redundancy, failure detection, and load shifting or automatic recovery within design boundaries.
- **Disaster Recovery (DR):** preparing a plan to restore services, data, and operational capability when a major incident disables or renders untrustworthy the components, regions, or systems normally used to sustain the service.

HA focuses on **continuing to serve when components fail**. DR focuses on **restoring serving capacity after an event that exceeds normal fault-tolerance scope**, while meeting acceptable limits on downtime and data loss.

The two strategies are related, not interchangeable. Multiple replicas protect an application against some node failures, but do not protect data against accidental deletion replicated to every copy. Verified backups allow deleted data to be restored, but if recovery takes six hours, that does not meet the needs of systems requiring failover within minutes.

This lesson aims to build the ability to:
1. Accurately explain HA, DR, fault tolerance, resilience, backup, and business continuity.
2. Distinguish availability SLO, RTO, RPO, and failure domain.
3. Identify incidents that HA can handle and incidents that require triggering DR.
4. Design infrastructure, data, and failover/failback processes for microservices.
5. Analyze trade-offs among active-active, active-passive, warm standby, pilot light, and backup/restore.
6. Establish runbooks, recovery testing, and evidence of meeting operational objectives.

## 2. How Do HA and DR Differ?

| Perspective | High Availability | Disaster Recovery |
| --- | --- | --- |
| Purpose | Reduce frequency/duration of disruption to an operating service | Recover after a severe event or loss of an operational domain |
| Typical failure types | Process/pod crash, node failure, loss of a DB instance, loss of an AZ if designed for | Region unavailable, widespread data loss, destructive malware, region-wide corrupted configuration |
| Primary measures | Health checks, load balancing, replication, quorum, failover, redundancy | Backup/restore, off-region replication, standby environments, disaster declaration and region-switch procedures |
| Response time | Usually automatic, measured in seconds or minutes depending on design | From minutes to hours/days depending on strategy and RTO |
| Data focus | Ability to continue reading/writing with appropriate consistency | Availability of correct, safe data recoverable to an acceptable point |
| Process | Routine self-healing, monitoring, and on-call | Crisis planning/coordination, activation decision, recovery, and failback |
| Evidence | Availability SLI/SLO, failover duration, errors when components are removed | Measured RTO/RPO, backup integrity, successfully completed drills |
| Limitations | Insufficient against loss of an entire domain or propagating logic errors | Does not by itself maintain continuous service across every minor failure |

**Example 1 — HA:** a `catalog-service` pod is OOMKilled; Kubernetes creates another pod, the service mesh/load balancer drops the unhealthy endpoint, and other replicas handle traffic. If users experience virtually no disruption, that is HA working effectively.

**Example 2 — Conditional HA:** the primary database fails; the system elects a new replica. There may be a few seconds of write errors and risk of losing some unreplicated transactions, depending on commit and replication mechanisms. HA does not automatically mean RPO equals 0.

**Example 3 — DR:** the entire region hosting the database and cluster becomes unreachable. The team activates the environment in the standby region, decides the data recovery point, and switches DNS/traffic. This is disaster recovery, even though technically it may also use load balancers and replication.

**Example 4 — Logical DR:** a migration or compromised account deletes data, and the delete propagates to replicas. All nodes are still alive and CPU dashboards look normal, yet the data cannot be trusted. HA does not solve this problem; recovery from an unaffected copy and data verification are required.

## 3. Related Concepts

**Availability:** the proportion of time or proportion of requests meeting success conditions as defined by the service. Availability must be viewed from the user and business-flow perspective, not just process status.

**Reliability:** the ability to perform functions correctly over a period of time and under specified conditions; an HTTP 200 returning an incorrect business result cannot be considered successful just because the server is still running.

**Fault tolerance:** the ability of a system to continue operating when some components fail, with a defined level of degradation.

**Resilience:** the ability to withstand, adapt, recover, and improve after failures; encompassing prevention, detection, isolation, recovery, and learning.

**Business continuity:** ensuring critical business operations continue during a crisis, which may involve manual procedures, people, customer support, legal, and non-technical partners. DR is one part of this picture.

**Backup:** a copy of data/metadata for recovery; it can be a snapshot, logical dump, archive, or continuous backup with transaction logs. Replication is not backup if it also propagates deletes or corruption.

**Failover:** shifting processing to a standby component, instance, or environment when the primary component fails to respond.

**Failback:** transitioning the system back to the primary environment or a new target state after recovery and verification. Failback is often more complex than initially thought because data may continue changing in the standby environment.

**Failure domain:** a set of components that can be affected together by a single incident, such as a process, host, rack, availability zone, region, cloud provider, IAM system, or operations team.

The key point is to measure system durability **against the chosen failure domains**, rather than claiming "we have HA" in absolute terms.

## 4. From Pod to Region: Different Failure Layers

~~~text
Service request
  ├── Process / thread / container
  ├── Pod / VM / node
  ├── Rack / network segment
  ├── Availability zone (AZ)
  ├── Region / data center
  ├── Identity / DNS / cloud control plane
  ├── Data integrity / encryption keys
  └── Broad impact: misconfiguration, intrusion, operations, provider
~~~

Designing multiple replicas on the same node provides very little protection. Placing replicas across multiple nodes in the same AZ mitigates node failure, but does not guarantee AZ fault tolerance. Using multiple AZs is still insufficient against losing an entire region, shared IAM failure, or destructive configuration changes applied system-wide.

When defining a strategy, build a **dependency map**:
- API gateway, DNS, certificates, WAF, CDN.
- Service discovery, cluster control plane, and worker nodes.
- Primary datastore, read replicas, cache, search index, broker.
- Secret manager, IAM, key management, container registry.
- External payment, email, identity providers, logistics.
- Observability, CI/CD, artifact store, source repository.
- Operators, network access paths, runbook documentation.

A standby region with a ready cluster that cannot pull certificates or container images may still fail to serve. DR targets are only trustworthy when the **end-to-end execution path** is verified.

## 5. Availability SLO Differs from RTO and RPO

### 5.1. Availability SLO

An availability SLO describes how well the service meets user expectations over a time window.

For example: an availability target of 99.9% over 30 days. Assuming 30 continuous days in a month, the theoretical unavailability budget is approximately:

`30 days × 24 hours × 60 minutes × (1 − 0.999) = 43.2 minutes`.

This calculation only illustrates **time-based availability**. If an organization's SLI is measured by successful request ratio, the budget is calculated in requests and cannot be equated completely to minutes of downtime.

A service meeting its monthly SLO does not mean every incident can be resolved within 43.2 minutes: incident timing, consumed error budget, and request distribution also matter.

### 5.2. RTO — Recovery Time Objective

**RTO** is the maximum target time to restore a function or process after an organization-defined incident/activation point. RTO typically includes detection, disaster declaration, failover decision, provisioning, restoration, traffic cutover, and business verification.

For example: a checkout RTO of 30 minutes means having a plan and drills proving checkout can be restored to the agreed service definition within 30 minutes from the agreed RTO start point. Simply "pod is Running" should not be considered RTO completion if the order placement flow still fails.

### 5.3. RPO — Recovery Point Objective

**RPO** is the limit on acceptable data loss, typically expressed as the time interval from the recovered state back to the incident point. An RPO of 5 minutes indicates the design permits losing committed updates within at most 5 minutes before the disaster, according to the defined measurement method and scope.

RPO does not assert that "a backup is taken every 5 minutes". If backups run every 5 minutes but transfer, verification, decryption, or cataloging is slow, the actual recoverable point may be older than the target. Nor does RPO by itself prove transaction data across multiple databases is consistent.

### 5.4. RTO and RPO Are Two Independent Axes

| Scenario | RTO | RPO | Meaning |
| --- | --- | --- | --- |
| Secondary cluster fails, automatic switch to another node | Seconds/minutes | May be 0 or non-zero | Depends on replication and commit semantics |
| Restore yesterday's snapshot | Potentially many hours | Potentially nearly 24 hours | Recoverable, but loses substantial data |
| Multi-region warm standby | Minutes to hours | Depends on replication lag/recovery method | Requires maintaining standby infrastructure and data |
| Multi-region active-active | Can be short | Not automatically 0 | Must solve consistency and conflicts |
| Immutable/isolated backup to counter malicious deletion | Depends on restoration | Based on last clean recovery point | Crucial when replicas have been infected/corrupted |

The figures in the table are directional trends only; RTO/RPO must be defined and empirically proven per business capability.

## 6. Service Criticality Tiering

Not all microservices should require the same RTO/RPO. For example, in a retail system:

| Capability | Disruption impact | Illustrative RTO | Illustrative RPO |
| --- | --- | --- | --- |
| Checkout and payment | Cannot finalize orders or transaction risk | 15 minutes | Near 0, depending on commitments and design |
| Order management | Customers cannot view/update status | 30 minutes | 1 minute |
| Catalog display | Users struggle to browse products | 60 minutes | 15 minutes if rebuildable |
| Recommendation | Degraded recommendation experience | 4 hours | 1 hour or rebuild |
| Batch analytics | Delayed report updates | 24 hours | Per historical batch and SLA |
| Notification | Delayed email/SMS | 2 hours | Depends on event replay capability |

These are **hypothetical targets for this lesson**, not mandatory standards. Business owners must confirm financial, safety, reputational, legal, and interdependency impacts.

Evaluate **business processes** rather than individual services alone. If checkout has a 15-minute RTO but depends on `identity-service` with a 4-hour RTO, checkout's target is unlikely to be met. Similarly, the gateway may reopen, yet orders still cannot be created if the inventory database has not recovered.

## 7. HA in Practice: Core Mechanisms

### 7.1. Instance Redundancy and Fault Distribution

For stateless APIs, multiple replicas are typically run across multiple nodes/AZs, load balancers send traffic only to eligible instances, and the scheduler recreates failed instances.

Requirements:
- Readiness probes measuring ability to serve traffic, not merely process existence.
- Conservative liveness probes, avoiding restarting services when a dependency is temporarily slow.
- Pod anti-affinity/topology spread or placement policies matching failure domains.
- Sufficient headroom for remaining instances to absorb load during partial loss.
- Graceful shutdown, connection draining, and sensible retries/budgets.
- Autoscaling to track demand, without treating the autoscaler as a substitute for standby capacity at the moment of failover.

### 7.2. Dependency HA

A healthy application is insufficient if all replicas call a single primary database, a single broker, or an unreliable DNS.

Database HA may have primary/standby and failover; cache clusters have replication and sharding; brokers have quorum/replicas. You need to understand the **quorum, consistency, replication lag, failover policy, and client reconnect** behavior of each technology.

Terms like "managed database", "cluster", or "multi-node" do not guarantee all failure modes are handled. For example, three database replicas sharing the same physical volume or the same encryption key have a common point of failure.

### 7.3. Graceful Degradation

When `recommendation-service` fails, checkout can keep serving by hiding recommendations. When `notification-service` is paused, events can be queued and processed later. This is HA from a **business capability** perspective, as the system continues serving core flows while secondary features degrade.

Classify mandatory versus optional dependencies and clearly define fallback behavior. Do not "degrade" by skipping payment verification or using stale, unverified access-control data.

### 7.4. Backpressure, Timeouts, and Bulkheads

During an incident, uncontrolled retries can amplify load on an already weakened dependency. Use:
- Timeouts and deadlines across the call chain.
- Retries with backoff and jitter for operations safe to retry.
- Circuit breakers to limit calls to failing dependencies.
- Bulkheads/queue limits to isolate business flows.
- Rate limiting/admission control when remaining capacity is insufficient.

These mechanisms improve fault tolerance but do not replace a data or deployment-region recovery plan.

## 8. When Is HA Insufficient?

Several scenarios exceed ordinary HA designs:

1. **Entire region outage:** all nodes in the region are unreachable; multi-AZ within the same region cannot help.
2. **Deleted/corrupted data with replicated propagation:** all replicas are healthy, yet all contain bad data.
3. **Lost/revoked credentials or encryption keys:** replicas and backups may be unreadable.
4. **Destructive configuration or migration deployed fleet-wide:** automated deployment pushes the same defect to every AZ.
5. **Intrusion/ransomware:** attackers delete snapshots, lock systems, or poison artifacts.
6. **Provider/control plane outage:** services still run, but cannot scale, rotate secrets, or update routing.
7. **Business-level logic bugs:** the system processes fast, yet transactions are duplicated or cannot be reconciled.
8. **Critical out-of-region dependency:** the standby region still depends on an API/identity/DNS experiencing a broad outage.

Some of these can be addressed with very broad HA designs, such as active-active multi-region. The distinction is not rigidly "region loss is DR" and "node loss is HA": **HA is the mechanism for continuous serving, while DR is the capability and process to recover from severe situations with explicit RTO/RPO targets**. A multi-region architecture can support both simultaneously.

## 9. Typical DR Strategies

### 9.1. Backup and Restore

Retain backups and infrastructure definitions to rebuild the environment when needed. Suitable for services not requiring immediate recovery and with constrained budgets.

Pros: low standby compute cost. Cons: RTO is typically long; recovery depends on bandwidth, data size, keys, images, automation, and runbook quality.

### 9.2. Pilot Light

Keep minimal components always ready in the standby location, typically data or a core infrastructure slice, while the application tier is scaled/spun up upon activation.

Pros: better RTO than building from scratch if the slowest components are already prepared. Cons: depends on rapid scaling capability and data still being usable.

### 9.3. Warm Standby

Run a standby environment that already includes most core components at lower capacity than production. During an incident, scale capacity up and shift traffic.

Pros: reduces startup time. Cons: ongoing maintenance cost and requires testing real capacity during failover.

### 9.4. Active-Passive with Near-Full Standby

The primary region handles most traffic; the standby region is always ready with data synchronized as designed. Failover can be automatic or approval-gated.

Pros: clear primary write path, simpler operations than multi-writer active-active. Cons: still incurs cutover downtime, replication lag, and the challenge of preventing both regions from accepting writes.

### 9.5. Multi-Region Active-Active

Multiple regions serve traffic concurrently; there may be regional data partitioning, a global single-writer, or multi-writer with conflict resolution. Most complex in consistency, routing, rate limiting, sessions, idempotency, and observability.

Pros: can minimize disruption when one region is lost if design and capacity suffice. Cons: high cost and complexity, prone to split-brain or write conflicts.

### 9.6. Trade-off Comparison Table

| Strategy | Standing standby infrastructure | Potential RTO | Potential RPO | Complexity |
| --- | --- | --- | --- | --- |
| Backup/restore | Low | Long | Depends on backup/logs | Moderate, requires restore drills |
| Pilot light | Low–moderate | Moderate | Depends on data sync | Moderate |
| Warm standby | Moderate | Shorter | Depends on replication lag | Moderate–high |
| Near-full active-passive | High | Short | Depends on replication/commit | High |
| Active-active | High | Can be very short | Depends on write model | Very high |

Do not infer exact minute figures for RTO/RPO from strategy names alone. Many "active-active" systems still suffer long RTO because traffic routing or data cannot fail over automatically. Conversely, automated and verified backup/restore can comfortably meet targets for a lower-criticality service.

## 10. Two-Tier Diagram: Intra-Region HA, Cross-Region DR

~~~mermaid
flowchart TD
    U[Users] --> G[Global routing / DNS]
    G --> A[Region A - primary]
    A --> A1[AZ 1: API replicas]
    A --> A2[AZ 2: API replicas]
    A1 --> DA[Primary data tier]
    A2 --> DA
    DA --> R[Replication / backups / recovery log]
    R --> DB[Region B: standby data]
    G -. Disaster cutover .-> B[Region B - standby]
    B --> B1[Standby API replicas]
    B1 --> DB
~~~

Within Region A, HA resolves failures of a pod, node, AZ, or database instance within architectural bounds. When Region A becomes unusable or untrustworthy, the DR plan uses Region B's resources and data.

The diagram omits many elements: secret manager, IAM, container registry, certificates, message broker, outbound providers, and observability. In a real system, all of these must appear in the recovery dependency map so the application does not start up unable to process business workflows.

## 11. RPO Depends on Data Correctness, Not Just Replication Speed

### 11.1. Synchronous and Asynchronous Replication

**Synchronous replication:** some designs confirm a commit only after meeting write conditions to a replica/quorum, reducing the risk of losing acknowledged data; in exchange, write latency and availability may suffer when network links or quorum fail to respond.

**Asynchronous replication:** the primary confirms the commit first and pushes changes to secondaries afterward. When the primary is lost, commits that have not reached the standby can be lost. Actual RPO depends on replication lag and failure timing.

The word "synchronous" does not by itself prove the whole system has RPO 0. You must read the exact **write acknowledgment semantics**, which components belong to the quorum, durability levels, and network partition behavior.

### 11.2. Replication Is Not Backup

If an erroneous command deletes the products table and the replica syncs immediately, both sides end up in the deleted state. A database cluster remains HA, yet no longer holds the needed data.

Good backups for DR typically require:
- Historical point-in-time copies or point-in-time recovery.
- Storage in a separate failure domain; access permissions and encryption keys with recovery plans.
- Protection against unauthorized deletion/modification, such as immutable retention or an independent account where appropriate.
- Checksum verification, integrity checks, and actual restoration capability.
- Policies covering retention, size, cost, and ability to restore from a clean point prior to corruption.

A "successful" backup on a dashboard does not prove restoration succeeds. You must test restoring and verify business data.

### 11.3. Cross-Service Consistency

In microservices, each service typically owns its own data. Restoring `order-service` to 10:00 while `payment-service` is at 10:03 can leave the system with a captured payment whose order is not recorded. A low per-database RPO still does not guarantee **business consistency**.

You must define:
- Business aggregates requiring reconciliation.
- Transaction IDs and idempotency keys.
- Outbox/event logs and point-based replay capability.
- Saga relationships and compensation steps.
- Reconciliation procedures with external systems, especially payment.
- Restoration order across datastores, queues, and consumers.

Do not arbitrarily restore all databases to snapshots from different timestamps and immediately open traffic. Appropriate **consistency checks and reconciliation** are mandatory.

## 12. Data HA Does Not Mean Safe Write Failover

Automatic primary election carries the risk of **split-brain**: two nodes or regions both believe they are allowed to write. If network traffic is partitioned and each side continues accepting writes, reconnecting can create hard-to-resolve conflicts.

Measures:
- Quorum and leases/fencing so only one valid writer exists in a single-writer model.
- Increasing epoch/term/token on primary changes, rejecting old writers.
- Client routing policies targeting the currently authorized writer.
- Understanding behavior upon quorum loss: writes may have to be rejected to preserve safety.
- Checking databases, caches, brokers, and external side effects alike.

When activating DR, do not simply change DNS and let the standby write if the primary could still accept writes across part of the network. Failover procedures must **fence the old environment** or prove it cannot continue issuing writes along remaining paths.

In multi-writer active-active, a concrete conflict-resolution model is required (partitioning, CRDTs, application-level merge, optimistic concurrency, or a single authority per aggregate). Do not default to timestamp-based last-write-wins for money or inventory.

## 13. Stateless and Stateful Services in Recovery Strategy

### 13.1. Stateless APIs

For services holding no durable business state in memory:
- Images/artifacts must exist in a registry accessible from the standby region.
- Manifests, configs, policies, and secret references must be versioned and applicable.
- Load balancers, DNS, certificates, and service discovery must be ready.
- Cache warm-up and connection pools must be factored into recovery time.
- Sessions stored in local memory may be lost; a re-login policy or reliable session store is needed.

Stateless design simplifies HA and DR, but **does not eliminate dependencies on data, IAM, and networking**.

### 13.2. Stateful Services

Databases, brokers, object stores, and search indexes have distinct replication/recovery mechanisms. For example:
- **Database:** snapshots, WAL/transaction logs, replication, point-in-time restore.
- **Kafka/broker:** topic replication, offsets, producer idempotency, replay, ordering, retention.
- **Object storage:** versioning, replication, backups, lifecycle, delete permissions, and encryption keys.
- **Search index:** can be rebuilt from source or must retain snapshots if rebuilding takes too long.
- **Cache:** can be treated as disposable if it holds no unique state; estimate cold-start load after failover.
- **Session:** specify what is restored and what forces users to re-authenticate.

If the cache is reinitialized and millions of requests simultaneously miss and hit the database right after DR, the system may miss RTO even though every service is Running. Capacity for warm-up, throttling, and gradual ramp-up is needed.

## 14. Hidden Dependencies Can Defeat DR Objectives

A standby site that works on paper may not work during an incident. Common gaps:
- Container image registry exists only in the primary region.
- Certificates/keys stored in a key management service become unreachable.
- Secret manager or IAM roles are not provisioned for the standby region.
- DNS relies on a failing provider; TTL does not mean clients switch endpoints immediately.
- CDN/WAF rules or gateway configs are out of sync.
- Database restore requires an engine/plugin version missing in the standby region.
- Job schedulers run in two places and trigger duplicate payments.
- External payment callbacks point only to the old region.
- SRE teams lack break-glass permissions or access paths when provider IAM fails.
- Dashboards and logs exist only in the lost infrastructure, making DR hard to observe.
- Broker topics and consumer offsets cannot be migrated cleanly.
- Data residency/compliance prohibits moving data into the new region.

Every dependency must have one of three plans: **recover**, **replace**, or **temporarily drop via business-approved degraded mode**. Do not let an unrecovered secondary service block all business flows if the design can isolate it.

## 15. Incident Handling Flow: HA First, DR When Thresholds Are Exceeded

A decision to activate DR must be grounded in severity, failure domain, projected recovery time, and data impact. Not every 500 error warrants regional failover; hasty failover can cause data loss or split-brain.

~~~mermaid
flowchart TD
    A[Detect disruption] --> B{Fault within HA scope?}
    B -- Yes --> C[Attempt normal self-healing/failover]
    C --> D{Service SLO restored?}
    D -- Yes --> E[Monitor, log incident, remediate root cause]
    D -- No --> F[Assess severity, RTO, RPO, integrity]
    B -- No --> F
    F --> G{DR triggered?}
    G -- Not yet --> H[Shed load/degrade, time-boxed remediation]
    H --> F
    G -- Yes --> I[Fence old write source, select recovery point]
    I --> J[Restore data and dependencies]
    J --> K[Switch traffic, smoke test, reconcile]
    K --> L{Business criteria met?}
    L -- No --> M[Remediate/adjust within incident]
    M --> K
    L -- Yes --> N[Announce recovery, monitor, plan failback]
~~~

This diagram is a conceptual decision flow. The organization must define activation criteria and authorized decision-makers. In data-corruption or attack scenarios, preserve evidence, isolate the actor, and choose a clean recovery point rather than merely shifting traffic to a replica holding the same corrupted data.

## 16. Designing an Executable DR Runbook

A runbook should not merely say "switch to region B". It needs enough detail so someone who did not build the system can execute authorized steps.

**Runbook template:**

| Section | Content to prepare |
| --- | --- |
| Scope | Business processes and services to recover; exclusion criteria |
| Objectives | RTO, RPO, acceptable degraded mode |
| Activation | Incident definition; decision-maker; escalation path |
| Contacts | Incident commander, service owners, security, DBA, partners |
| Write control | Fencing/procedure to halt old writers, preventing split-brain |
| Recovery point | Selected backup/replica, timestamp/version, and integrity evidence |
| Dependencies | Recovery order for IAM, network, keys, data, broker, API |
| Operations | Automation commands/diagrams, preconditions, where to fetch artifacts/configs |
| Validation | Smoke tests, reconciliation, business probes, dashboards |
| Rollback decision | When to halt cutover, when to revert, data risks |
| Communications | Internal/customer updates, cadence, and status |
| Evidence | Timestamps, decisions, actual data loss, changes |
| Failback | Reverse synchronization, data checks, cutover to desired location |

Documentation must be stored somewhere accessible **when the primary region or primary SSO is down**. Break-glass paths, contact trees, and execution permissions must be tested periodically while stored securely so credentials are not exposed.

### 16.1. Timestamps to Record

`T_detect`: anomaly detected.

`T_declare`: decision made to activate DR.

`T_fence`: old write source disabled per policy.

`T_restore_start`: restoration begins.

`T_traffic`: traffic shifted to standby environment.

`T_business_ok`: core business processes operating within criteria.

`T_last_durable`: last data point provably durable/consistent.

To compute actual RTO, agree on the start milestone (usually when business-impacting disruption starts or the BIA event occurs) and the end milestone `T_business_ok`, rather than timing only a restore script. Actual RPO is based on the gap between the incident time and the usable `T_last_durable`, adjusted for logic/corruption restore cases.

## 17. Failover and Failback Are Asymmetric

**Failover** is usually optimized for speed: isolate the primary, select a valid replica/backup, bring up standby services, and route traffic.

**Failback** can take longer because while the standby was serving, new data was written there. You cannot simply "turn the primary back on" if its state is stale.

A safe failback procedure:
1. Confirm the primary environment is stable and the disaster root cause has been remediated.
2. Assess where the authority for data and writes currently resides.
3. Synchronize data in the right direction, checking conflicts and consistency.
4. Restore replication/backups/monitoring in the desired state.
5. Test read-only or controlled small traffic.
6. Perform fencing/cutover so two writers do not exist simultaneously.
7. Run smoke tests, business reconciliation, and post-cutover monitoring.
8. Update documentation, ownership, and on-call status.

In some cases, failing back immediately to the old region is unnecessary: the standby region becomes the new primary. Decisions should be driven by risk, cost, data location, and long-term operations, not technical habit.

## 18. DR for Event-Driven Microservices

Event-driven architectures can support recovery via event logs, but only with appropriate retention, durability, offsets, and idempotency.

Core questions:
- Does the broker replicate to an independent domain; which messages can be lost within RPO?
- How are consumer offsets restored; will events be processed twice after failover?
- Within what partition/key scope is event ordering guaranteed?
- What side effects did external partner systems already receive before the disaster?
- Is the outbox still consistent with the restored database?
- Does the DLQ hold messages needing reprocessing?
- Are schema/version checks in place when new consumers start?

For example, an `OrderPaid` event already sent an email, yet the order database is restored to a point prior to the event. Replaying events without idempotency can send duplicate emails or duplicate business actions. Use business IDs, deduplication stores, idempotency keys, and reconciliation with payment sources; do not rely on an "exactly once" assumption across service boundaries.

When recovering the broker, determine whether consumers should replay from a snapshot offset or from a timestamp, and the consequences when an event exists while database state is inconsistent. Runbooks must specify how to enter a safe serving state before opening traffic and draining backlogs.

## 19. DR for Databases: Restore Is Not Just a Restart

Example of a system storing orders in PostgreSQL:
- Periodic snapshots and WAL archiving supporting point-in-time recovery (PITR).
- Data copies and WAL in a standby region meeting protection requirements.
- Decryption keys and restore permissions under control.
- Restore script creates the database in an isolated state, blocking application writes prior to verification.
- DBA/application owner selects a recovery target before or after the erroneous operation depending on intent.
- Services verify schemas, extensions, migrations, data, and connectivity.
- Only after confirmation does the gateway open traffic.

PITR does not automatically guarantee business consistency across separate databases. For instance, a payment record in service A and order state in service B may reflect different timestamps. Reconciliation by transaction IDs, event sequences, and audit logs is required.

**Never test restoring a production backup directly into an environment where real users are writing**, unless it is a controlled, authorized recovery procedure. Drills should use isolated environments and protected data.

## 20. Backups Protect Against Malware and Operational Mistakes

DR is not only for natural disasters or cloud outages. Many disasters stem from accidental deletion, bad deployments, and targeted attacks.

A reliable backup strategy should include:
1. **Multiple copies across multiple failure domains:** avoid placing all backups under the same account/region/delete permissions.
2. **Immutability or delete protection:** appropriate retention policies and separated write/delete permissions.
3. **Versioning/PITR:** multiple recovery points to avoid copies holding only corrupted state.
4. **Encryption and recovery keys:** store keys securely and verify decryption after an incident.
5. **Network and IAM isolation:** restrict paths so a compromised production account cannot also delete backups.
6. **Integrity verification:** checksum/restore verification and business data checks.
7. **Periodic restore drills:** measure real durations and record evidence.
8. **Compliant retention/recovery policies:** do not arbitrarily copy data to unauthorized locations.

If an attacker can modify or delete backups as well, "having backups" is not a recovery plan. Tamper-resistant copies, independent accounts, and restore testing reduce risk, but must cover both encryption keys and access permissions.

## 21. Kubernetes: HA and DR at Different Levels

Kubernetes provides workload self-healing and some distribution mechanisms, but does not by default provide complete DR for all resources.

**Cluster-level HA:**
- Deployments with multiple replicas.
- Appropriate readiness/liveness/startup probes.
- Topology spread across nodes/AZs.
- PodDisruptionBudget for voluntary maintenance, not a guarantee against all failures.
- Autoscaling and resource headroom.
- HA control plane and storage controller suited to the platform.
- Stateful databases/brokers have their own HA mechanisms.

**DR:**
- Cluster infrastructure in the standby region via IaC.
- Container images, Helm charts/manifests, policies, CRDs, and configs stored in accessible sources.
- Backup/restore of persistent data and necessary Kubernetes resources.
- IAM, secrets, and encryption keys with recovery plans.
- Ingress/DNS/traffic cutover and cross-region monitoring.
- Data consistency procedures, preventing double-writers, and tested runbooks.

A Kubernetes Deployment with `replicas: 3` does not guarantee the 3 replicas sit in three AZs. A StatefulSet with multiple pods does not by itself guarantee consistent data or a restore point. PersistentVolume replication can also propagate accidental deletions.

### 21.1. Illustrative HA Manifest

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-service
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog-service
  template:
    metadata:
      labels:
        app: catalog-service
    spec:
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: DoNotSchedule
          labelSelector:
            matchLabels:
              app: catalog-service
      containers:
        - name: catalog
          image: registry.example/catalog-service@sha256:<approved-digest>
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            periodSeconds: 5
~~~

This YAML snippet is a conceptual example, not a complete production configuration. The digest is a placeholder to replace with a real value; requests/limits, security policies, termination handling, service account, deployment strategy, and many other controls are omitted. If the cluster lacks sufficient matching AZs/nodes, `DoNotSchedule` can leave pods Pending. Consider the trade-off between topology spread and schedulability.

## 22. Java/Spring Boot: Readiness, State, and Shutdown

For Java services, liveness should not be coupled so tightly to shared dependencies that when the database slows down, all pods restart simultaneously and trigger a retry storm. Readiness should reflect the ability to safely accept traffic per the service contract. A service reading catalog data from cache can remain ready when `recommendation-service` fails, whereas checkout may become unready if payment authorization is down and no valid degraded mode exists.

Conceptual Spring Boot configuration example:

~~~yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
  endpoints:
    web:
      exposure:
        include: health,info
server:
  shutdown: graceful
spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s
~~~

Property names and behavior must match the framework version. Shutdown configuration does not replace grace periods, connection draining, and long-running request handling in Kubernetes. Do not expose sensitive health details to the internet.

During failover, the Java runtime may spend time on JIT warm-up, building connection pools, and loading caches. These steps must be accounted for in RTO and readiness, especially with low-resource warm standbys. If the application keeps sessions or business state in process memory, pod recovery does not recover those sessions/transactions.

## 23. DNS, Traffic Routing, and Limits of Automatic Failover

Updating DNS records is part of cutover, but does not guarantee every client switches immediately because:
- Resolvers cache records, and actual lifetimes may not match ideal expectations.
- Keep-alive connections and connection pools retain old endpoints.
- Mobile/desktop clients have their own retry/backoff behavior.
- CDNs, edge routing, session pinning, and proxies follow their own policies.
- Global routing may be unaware of data consistency.

A global load balancer or traffic manager can check regional health and shift traffic faster by design, but must be tied to **data readiness and safe write authority**. Automatically shifting traffic to a standby before the database replica is fresh enough or the old writer is fenced can violate RPO or cause split-brain.

Measure **traffic convergence time** and execute synthetic requests from multiple locations rather than only confirming a DNS record was updated.

## 24. Experience Distinguishing Through Four Scenarios

### Scenario A: One Pod Fails

- **Symptom:** one `order-service` replica stops responding; other replicas remain healthy.
- **Response:** readiness drops the endpoint; Deployment creates a new pod.
- **Classification:** HA.
- **Metrics:** error rate, p95 latency, recovery time, remaining capacity.
- **DR:** should not be triggered if HA is meeting the SLO.

### Scenario B: One AZ Is Lost

- **Symptom:** nodes and volumes in one AZ become unavailable.
- **Response:** replicas spread across multiple AZs, storage/database HA, load balancer drops the failed AZ.
- **Classification:** HA if the architecture is designed for AZ fault tolerance; may require recovery escalation if data depended on that AZ.
- **Metrics:** failed request rate during failover, remaining AZs' ability to carry traffic, quorum status.

### Scenario C: Entire Region Is Lost

- **Symptom:** gateway and database in the same region are unreachable.
- **Response:** activate DR runbook, confirm region B state and data point, fence old writer, shift traffic, reconcile.
- **Classification:** DR; multi-region architecture can reduce cutover downtime using cross-region HA mechanisms.
- **Metrics:** actual RTO/RPO, business success, data consistency, time-to-traffic.

### Scenario D: Accidental Data Deletion Propagated to Replicas

- **Symptom:** all replicas are healthy, yet the `orders` table is deleted.
- **Response:** isolate writes, identify a clean point, PITR/restore, check events/outbox, and run business reconciliation.
- **Classification:** Data DR.
- **Metrics:** usable recovery point, orders requiring compensation, actual data loss, time to restore service.
- **HA:** replication cannot save you if the delete itself was replicated.

## 25. Decision Matrix by Target and Failure Domain

| Incident to withstand | Solution combination | Verification question |
| --- | --- | --- |
| Process crash | Multiple replicas + probes | What is the error rate when killing one pod? |
| Node outage | Replicas across multiple nodes + spare capacity | Does losing a node extend queues or timeouts? |
| AZ outage | Multi-AZ compute, DB, and networking | Does losing an AZ preserve quorum and throughput? |
| Region outage | Cross-region standby/multi-region + cutover | Are RTO/RPO met when the primary region is unreachable? |
| Corrupt data | Point-in-time backups, immutable recovery points | Can a clean copy be identified and restored? |
| Ransomware/compromise | Isolated backups, least privilege, forensics | Could a compromised account delete backups/keys too? |
| Widespread bad deployment | Canary/rollback + isolated copies/configs | Is code rollback enough if schema was dropped? |
| External dependency outage | Bulkhead, graceful degradation, fallback | Which flows still serve business-correctly? |
| Data center/region failback | Reverse replication, fencing, reconciliation | Are dual writers avoided and new updates preserved? |

The matrix does not mean picking a single cell makes the system "ready". You must measure end-to-end and inspect failure domains of shared components such as IAM, DNS, and the management plane.

## 26. Verifying HA via Controlled Fault Injection

Measuring HA is not just checking pod replica counts. A test program can:
1. Establish baselines for throughput, p95/p99, error rate, and remaining capacity.
2. Delete a pod, stop a test node, or inject controlled network latency.
3. Observe load balancers, readiness, retries, circuit breakers, and load shifting.
4. Check whether in-flight requests fail or execute twice.
5. Record time from fault to SLI returning to normal.
6. Evaluate remaining resources under simulated peak hours.
7. Ensure the system automatically returns to a balanced operating state.

For database failover, measure not only when election finishes, but also **when the application reconnects and successfully writes business transactions**. A client holding stale DNS/connection pools can keep failing even after a new primary database is up.

Fault injection tests should run in appropriate environments with authorization and blast-radius limits; avoid breaking production without an approved plan.

## 27. Verifying DR via Game Days and Recovery Drills

Unlike HA tests, DR drills must confirm that **coordination processes and people** can execute the plan when normal conditions no longer hold.

A complete drill:
1. Select a scenario (region loss, database corruption, lost backup key, lost broker...).
2. Lock in RTO/RPO, success criteria, decision-makers, and test boundaries.
3. Set up the situation in a safe environment or isolated recovery region.
4. Start the clock at the agreed milestone.
5. Assess and declare DR; perform fencing if writers exist.
6. Restore IAM/keys, networking, databases, brokers, and applications in dependency order.
7. Route synthetic/test traffic, run smoke tests, and run business reconciliation.
8. Record `T_business_ok`, last recovered data point, and any discrepancies.
9. Test failback or keep the standby as primary depending on drill scope.
10. Hold a retrospective and update runbooks, automation, owners, and dependency lists.

**Do not mark complete just because the restore script exited with code 0.** Sample business transactions must succeed, data reads/writes must be accurate, and events, secrets, auth, and observability must be verified.

### 27.1. Drill Variables to Rotate Periodically

- Different operators running the runbook; not just the script author.
- No access to primary servers or primary SSO.
- Most recent backup is corrupted; an earlier recovery point must be chosen.
- Replication lag higher than usual.
- Standby lacks capacity and must scale.
- An out-of-region dependency is unavailable.
- Event replay produces duplicates; idempotency must handle them.
- Slow DNS cutover with clients holding old connections.
- Already failed over, then needing failback with new data.

An unrehearsed DR plan is an architectural assumption, not a proven capability.

## 28. Measuring and Monitoring HA/DR

### 28.1. HA Metrics

- Successful request ratio, error rate, p95/p99 latency.
- Ready/desired replica counts, available nodes, serving AZ count.
- Database failover duration, primary switch count, replication lag.
- Queue depth/consumer lag after a failover.
- Request retries, timeouts, circuit breaker events.
- Capacity headroom and saturation after losing part of infrastructure.
- Business transaction completion rate, not just HTTP status.

### 28.2. DR Metrics

- Detection, declaration, restore, traffic cutover, and business recovery times.
- Measured RTO per business process.
- Measured RPO per usable recovery point and data consistency.
- Age of latest backup, backup success, and restore test success.
- Regional replication lag and snapshot/WAL status.
- Number of recovered services/dependencies against the mandatory list.
- Data/work requiring replay, reconciliation, or manual handling.
- Failback duration and incidents occurring during failback.
- Runbook age, last drill date, and unresolved blockers.

**Continuous availability tracking does not replace DR drills.** A system with zero downtime for six months may still lack restore capability if data is deleted. Conversely, a successful restore test does not prove everyday fault tolerance under high load.

## 29. Relationship Between HA, DR, and Cost

Good design selects **protection levels matching business criticality**:

- Increasing replicas from 1 to 3 mitigates many single-point failures, but raises compute cost and does not fix shared data errors.
- Multi-AZ improves durability against AZ loss, potentially increasing network/storage costs and requiring quorum.
- Cross-region replication adds data transfer, storage, and operational complexity costs.
- Warm standby keeps capacity ready, trading off daily maintenance expense.
- Active-active can reduce disruption, but complicates consistency, data locality, and conflict resolution.
- Deep and immutable backups increase storage costs, yet are essential for recovering from corruption/attacks.

The goal is not "always pick the most expensive strategy". A notification service may only need a durable queue and replay over a few hours, whereas payment needs strict data controls with low RPO and solid reconciliation. Investment should be driven by Business Impact Analysis (BIA), risk, and evidence from drills.

## 30. Case Study: Multi-Service Ordering System

Suppose a system has:
- `catalog-service`: product information, cacheable.
- `inventory-service`: inventory reservation, transactional data.
- `order-service`: creates and updates orders.
- `payment-service`: calls external payment partner.
- `notification-service`: sends email/SMS via events.
- Per-service PostgreSQL, Kafka for events, Redis for caching.

### 30.1. HA When an `order-service` Pod Fails

Remaining `order-service` replicas keep serving requests. Readiness and the load balancer drop the failed instance, while HPA/scheduler restores capacity. In-flight requests must use an idempotency key on create-order so retries do not create duplicate orders.

Questions to measure: how many requests failed? Time to return to normal p95? Did the database pool saturate from retries? Were notifications duplicated?

### 30.2. HA When the Primary Database Fails

The database automatically fails over to standby per policy. `order-service` reconnects and handles idempotent retries. The team checks whether acknowledged writes were lost and whether transactions remain consistent after primary election. If the database's actual RPO fails commitments, adjust replication/commit semantics rather than merely adding application replicas.

### 30.3. DR When the Entire Primary Region Is Lost

The standby region has compute, networking, IAM, images, secrets, database recovery, and a Kafka strategy. The incident commander activates the runbook:
1. Isolate the old writer or confirm fencing conditions.
2. Select usable recovery points for the databases.
3. Restore order/inventory/payment along with required metadata.
4. Check outbox/Kafka offsets, duplicate events, and partner transactions.
5. Start services in dependency order.
6. Verify ordering/reservation/payment via synthetic scenarios and reconciliation.
7. Shift real traffic per policy and monitor SLIs.
8. Record RTO, RPO, and transactions requiring compensation or manual handling.

Catalog can reopen from a somewhat stale cache/read model within clear limits, but checkout must not accept payments based solely on expired price or inventory data.

### 30.4. DR When Data Is Accidentally Deleted

A migration accidentally drops the `orders` table, and replicas receive the command too. The team isolates writes, identifies a pre-migration point, uses PITR to restore the order DB in a safe environment, and reconciles with payment/inventory and event logs. Transactions occurring after the recovery point may need handling.

This cannot be solved by merely "switching to a replica", because the replica may hold the same deleted state. This is a clear example of **replication helping HA without replacing backup/DR**.

## 31. Common Misconceptions

### "We have three replicas so we don't need DR"

Three replicas in one cluster can all be lost together due to a region outage, misconfiguration, revoked credentials, or DB corruption. Look at failure domains and data.

### "We have backups so the system is HA"

Backups enable future recovery; they do not automatically shift traffic when a pod/node fails. Restore times can exceed the availability SLO.

### "Multi-AZ means multi-region"

AZs and regions are different failure domains. Multi-AZ reduces one layer of risk, but does not by itself protect against region loss.

### "Synchronous replication always guarantees RPO = 0"

You must understand exactly where commits are acknowledged, durability, and quorum. Multi-database backup/restore and external side effects can still lose consistency.

### "We have replication so we don't need backups"

Deletes, corruption, or malicious encryption can be replicated. You need a recovery copy at a clean point in time with secure permissions/retention.

### "Active-active automatically provides complete HA and DR"

Active-active requires conflict resolution, routing, capacity, consistency, security, and recovery from logic corruption. If both regions share control infrastructure or the same code defect, both can still go down.

### "RTO is pod startup time"

RTO must be measured until the business process meets defined criteria, including data, networking, identity, routing, warm-up, and verification.

### "Successful backup restore means the data is right"

Business validation, referential consistency, event/payment reconciliation, and recovery-point verification are required.

### "Switching DNS once finishes the job"

Client caches, connection pools, replication, and writer fencing can prolong or break cutover.

### "When primary comes back, just switch traffic back"

Failback requires syncing new state, preventing two writers, and verifying business flows. It can be harder than failover.

## 32. Design Checklist for a Microservice

Before declaring a service sufficiently HA or DR-ready, the team should answer:

1. Which business processes does the service handle, who owns it, and how are users affected?
2. How and where are availability SLOs/SLIs defined and measured?
3. What are the business process's RTO/RPO, and who approved them?
4. Which failure domains does HA cover: process, node, AZ, database instance?
5. Are replicas genuinely placed across distinct failure domains?
6. Do remaining resources have capacity to carry load if an AZ or instance disappears?
7. Does the data tier have proper quorum, failover, and fencing mechanisms?
8. Are backups stored isolated, delete-protected, and regularly restore-tested?
9. Is actual RPO measured from a usable recovery point rather than just the backup schedule?
10. Does the DR region have complete registry, IAM, secrets, keys, DNS, and networking?
11. Is there a plan when third-party dependencies are unavailable?
12. Is there a recovery order map across databases, brokers, services, and gateways?
13. Does event replay have idempotency and reconciliation capability?
14. Who triggers DR, who stops old writers, and who approves opening traffic?
15. Is there a runbook usable when primary SSO or the primary region is down?
16. Did the latest DR drill meet RTO/RPO and pass business smoke tests?
17. Is there a safe failback plan preventing split-brain and loss of new data?
18. Are post-drill findings tracked through to remediation?

This checklist is a starting point for alignment across service teams, platform, SRE, DBA, security, and business stakeholders—not a compliance certification.

## 33. Practice Exercises

### Exercise 1 — Incident Classification

For each situation, choose HA, DR, or a combination of both, and explain the failure domain and metrics to observe:

1. A Java pod runs out of memory and automatically restarts.
2. One AZ is lost, while the cluster and database span three AZs.
3. Primary database fails; standby has a few seconds of lag.
4. Primary region loses all connectivity.
5. An admin runs a script deleting data, and the command replicates.
6. The application deploys a bug to both active-active regions.
7. The payment provider stops accepting requests for two hours.
8. Decryption keys for production data and backups become inaccessible.

Do not just write a label; specify **when HA mechanisms fail**, **which resources need recovery**, and **data consequences**.

### Exercise 2 — RTO/RPO Design

A checkout system has a request-based availability SLO of 99.95% over 30 days. The business requires reopening order intake within 30 minutes after losing a region, and losing at most 60 seconds of acknowledged data.

Tasks:
1. Distinguish availability SLO, RTO, and RPO as separate quantities.
2. Design the standby region under at least two strategies and state trade-offs.
3. Explain how a 60-second RPO can be met with replication/backups and how to verify it.
4. Define the `business_ok` condition to stop the RTO clock.
5. Choose how to protect acknowledged payments against duplication or lost reconciliation.
6. Describe the recovery order for IAM, database, broker, services, and gateway.
7. Identify fencing conditions required before the standby writer activates.

### Exercise 3 — Analyzing Drill Metrics

A hypothetical drill has this timeline:
- 09:00: production traffic starts failing because the primary region is unavailable.
- 09:04: the system detects sufficient evidence.
- 09:10: the incident commander activates DR.
- 09:14: the old write source is fenced via a verified mechanism.
- 09:18: restoration starts.
- 09:34: database, broker, and services are up.
- 09:40: traffic shifts to the standby region.
- 09:46: sample business transactions and key SLIs meet criteria.
- The last consistently recoverable data point is 08:58:45.

From the 09:00 incident timestamp, **elapsed time from disruption to `business_ok` is 46 minutes**. The recovery point lags **75 seconds** behind 09:00. With a 30-minute RTO target and a 60-second RPO target, this drill missed both targets. Analyze each phase and root causes of delay, rather than masking detect/declare time by reporting only "restore took 16 minutes".

These numbers are hypothetical for the exercise; in a real system, determine the last data-loss point from actual logs/transactions and verify restored data accurately.

### Exercise 4 — Difference Between HA and DR for PostgreSQL

Suppose the primary is in AZ A, standby in AZ B, with daily backup snapshots in the same cloud account and no standby region.

Tasks:
- List protected failures and unprotected failures.
- Propose backup changes to reduce the risk of propagating deletion/corruption.
- Estimate factors governing RTO when recovering to a new region.
- Explain situations where replication lag makes RPO non-zero.
- Propose ways to measure data consistency after restore.
- Design a drill that does not affect real data.

### Exercise 5 — Multi-Region Plan for `order-service`

Design a diagram for `order-service` combined with inventory, payment, and a message broker:
- HA within each region/cluster.
- Primary/standby regions or active-active with an explicit writer model.
- Immutable backups separated from replication.
- Event outbox and idempotency.
- Failover routing, fencing method, business verification.
- Failback and reconciliation procedures.
- HA dashboard and DR drill results.

The deliverable must describe **region outage**, **data deletion**, and **recovery with in-flight transactions**, rather than merely drawing replica counts.

## 34. Self-Check Questions

1. Why does a well-architected HA system still need a DR plan?
2. What purpose does backup serve differently from replication?
3. Up to what point is RTO measured: process up, API 200, or business actually usable?
4. Does a 5-minute RPO mean scheduling a cron backup every 5 minutes?
5. Under what conditions can an active-active environment lose data or create double-writers?
6. How do AZ, region, IAM, and data integrity differ as failure domains?
7. Why can graceful degradation improve availability without solving DR?
8. Where lies the most important difference between failover and failback?
9. In microservices, how can restoring databases independently cause business inconsistency?
10. How can event replay after a disaster risk duplicating side effects?
11. When should warm standby be preferred over active-active?
12. Why must artifact registry, KMS, and DNS be tested during a DR drill?
13. If customers see errors while pods are Ready, how should the availability SLI be measured?
14. Why should DR not be triggered immediately for every 500 error?
15. What evidence proves a runbook actually meets RTO/RPO?

## 35. Summary

**HA and DR serve two distinct layers of objectives.** HA helps maintain operations when redundant components fail and reduces the impact of everyday incidents. DR prepares for situations where a large part of the system or data becomes unavailable or untrustworthy, focusing on restoring **the right functionality, right data, within the required deadline**.

In microservices, HA begins with replica distribution, health checks, capacity headroom, database quorum, and designs that reduce cascading dependencies. DR requires business impact analysis, RTO/RPO, restorable backups, independent failure domains, data consistency, region-switch planning, writer control, event replay, runbooks, and drills.

Uptime numbers cannot replace RTO/RPO, and backups cannot replace HA. A reliable architecture combines both, clearly defining which faults are tolerated automatically, which require coordinated recovery, and how to **verify end-to-end with real business transactions in a safe drill environment**.

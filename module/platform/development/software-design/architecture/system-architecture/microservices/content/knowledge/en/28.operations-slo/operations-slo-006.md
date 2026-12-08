# Limiting Blast Radius via Partitioning or Cell-Based Models in Microservices

A microservices system can run hundreds of instances and multiple database replicas yet still suffer a global outage when one tenant fires excessive queries, a shared dependency saturates, or a buggy release rolls out everywhere at once. Operational goals therefore extend beyond **recovering quickly after failures** to **bounding how many customers, requests, and business flows are affected** when a failure occurs.

Two common families of techniques are **partitioning/sharding** and **cell-based architecture**. Partitioning splits data or work by a deterministic key. A cell model organizes a group of services and resources into a relatively self-contained serving unit. They are not synonymous and do not automatically confer fault tolerance: boundaries only hold when resources, call paths, and operational processes align.

This article belongs to the **Operations and SLO** topic in Microservices system architecture, focusing on blast radius design, fault isolation, partition key selection, cell routing, SLO metrics, and tests verifying independence.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain blast radius, failure domains, fault isolation, and their ties to SLOs/error budgets.
- Distinguish logical partitions, physical shards, tenant isolation, availability zones, and cells.
- Read a dependency graph to spot shared choke points where failures can spread.
- Select partition keys, design routing, and detect hot partitions/noisy neighbors.
- Organize services, databases, caches, workers, queues, and quotas into cells with clear boundaries.
- Propose controlled rollout, failover, resharding, and tenant-migration procedures.
- Combine bulkheads, rate limits, timeouts, circuit breakers, and backpressure.
- Define global SLOs and per-cell SLOs, and quantify the true impact of a cell outage.
- Test blast radius via fault injection, canaries, and incident drills.
- Balance cost, complexity, and required independence.

## 2. Blast Radius and Failure Domains

**Blast radius** is the scope of damage when a component, software change, or traffic flow fails. It can be measured by failed requests, affected tenants, transactions, services, or geographic regions.

Suppose a SaaS platform serves 100 tenants. If all share one application cluster and database writer, a database failure can stop all 100 tenants from placing orders. If tenants are split across four cells with independent databases and workers, a fault confined to one cell of 25 tenants may impact only those 25 tenants. That figure assumes uniform distribution; if that cell carries 70% of traffic, request-level impact remains huge.

A **failure domain** is a group of components that can fail from a single root cause. Examples:

- Processes/Pods failing together when a container crashes.
- Multiple Pods on the same node failing when that node goes down.
- Nodes in an availability zone affected together by a zone outage.
- Services sharing a database primary stalling together when the primary saturates.
- Multiple cells sharing one control plane/config service failing together on bad config.
- Tenants sharing a connection pool impacted by one long-running query holding connections.

**Fault isolation** aims to keep consequences inside a defined domain. **Fault containment** provides concrete mechanisms such as concurrency caps, bounded queues, quotas, timeouts, partition ownership, or dedicated resources.

Merely naming several clusters "cells" does not bound blast radius. Identify what remains truly shared and prove groups cannot drag each other into failure.

## 3. How Partitions, Shards, and Cells Differ

### 3.1. Logical Partition

**Partitioning** divides a dataset or workload by a key or rule:

- Orders partitioned by `tenantId`.
- Historical records partitioned by month.
- Kafka events partitioned by `orderId`.
- Queue workers partitioned by region.
- Cache keys namespaced by tenant.

One logical partition can still live on the same database host or broker cluster as others. Thus, logical partitioning alone does not isolate CPU, disk, or network failures on shared resources.

### 3.2. Physical Sharding

**Sharding** usually refers to distributing datasets across multiple shards or database instances/clusters. Each shard holds a subset of data and can operate independently.

~~~text
Tenant 001, 004, 007 ---> Shard A ---> Database Cluster A
Tenant 002, 005, 008 ---> Shard B ---> Database Cluster B
Tenant 003, 006, 009 ---> Shard C ---> Database Cluster C
~~~

If database cluster A saturates, shards B and C have a chance to keep running—provided they do not share a choked router, backup system, network, or connection pool.

### 3.3. Cell-Based Architecture

A **cell** is a self-contained serving unit for an assigned set of tenants/workloads, typically bundling application instances, workers, caches, and persistence.

~~~text
                    +-----------------------+
Client ------------>| Global routing/gateway|
                    +-----------+-----------+
                                |
           +--------------------+------------------+
           |                    |                  |
           v                    v                  v
    +-------------+      +-------------+    +-------------+
    |   Cell A    |      |   Cell B    |    |   Cell C    |
    | API + Worker|      | API + Worker|    | API + Worker|
    | DB + Cache  |      | DB + Cache  |    | DB + Cache  |
    +-------------+      +-------------+    +-------------+
       Tenant 1-30          Tenant 31-60       Tenant 61-90
~~~

A cell may contain multiple partitions. A shard may be just the data layer inside a cell. Cells emphasize **operational and fault boundaries**, whereas partitions mainly describe **how data or work volume is divided**.

| Criterion | Partition/Sharding | Cell |
|---|---|---|
| Unit of division | Data or work items | Bundle of services and serving resources |
| Goal | Distribute storage, workload, parallelism | Isolate faults, deployments, and capacity by domain |
| Routing | Key → partition/shard | Tenant/request → cell |
| Fault boundary | Clear only when infra is sufficiently independent | Explicit design objective |
| Services | Often a single shared deployment | Can deploy independently per cell |
| Data | Partitions in one DB or shards across DBs | Cell owns data within its boundary |
| Trade-offs | Cross-shard queries, hot keys, resharding | Directory management, multi-instance ops, baseline cost |

Partitioning and cells can be combined. Choose a strategy based on the failure scope you need to contain, not the label.

## 4. Mapping the Dependency Graph and Identifying Shared Points

Before splitting into cells, trace what a request touches:

~~~text
User
 |
 v
DNS / Gateway / Authentication
 |
 v
Order Service
 |----> Order Database
 |----> Inventory Service
 |----> Payment provider
 |----> Redis
 |----> Message broker ---> Notification worker
~~~

For every edge, ask:

1. If this component fails, how many tenants are affected?
2. When this dependency slows down, will callers' threads, connections, queues, or retries exhaust?
3. Are explicit timeouts and concurrency limits enforced?
4. Are secrets, DNS, auth, config, or control planes shared globally?
5. Can tenant A's load starve tenant B of resources?
6. During a rolling deploy, can a bad release hit every cell simultaneously?
7. If failover is needed, is data present and consistent at the new target?

A clear map reveals which shared components must be HA, which need quotas, and which should be split completely.

### 4.1. Example of False Isolation

A system runs 12 Order Service Pods split across three Kubernetes namespaces (four Pods each), yet all write to one PostgreSQL primary. If a slow query exhausts DB connections, all three namespaces fail together. Having three namespaces does not turn one database into three failure domains.

Conversely, having three independent database clusters while every request synchronously calls a single uncached directory service without fallback means losing the directory stops all three cells from accepting requests. Both data plane and control plane must be analyzed.

## 5. Applicable Isolation Levels

### 5.1. Logical Isolation

One database with `tenant_id` on tables; APIs always scope queries by tenant, and caches use key prefixes. Cheap and simple to operate, though physical resources remain shared. Enforce authorization, data scoping, and quotas to contain logical blast radius.

### 5.2. Resource Isolation

Tenants/workloads receive separate connection pools, worker queues, cache namespaces, or database shards. Prevents noisy neighbors from monopolizing resources, though shared dependencies remain.

### 5.3. Cell Isolation

Each tenant group gets dedicated applications, workers, persistence, and independent deployability behind explicit routing. Higher isolation comes at the cost of managing multiple cells, backups, migrations, monitoring, and capacity.

The right level depends on SLOs, scale, and cost. Smaller platforms often start with bulkheads/quotas and logical partitions; large high-reliability systems graduate to cells.

## 6. Choosing a Partition Key

The partition key determines where data/work lives. A good key is immutable/stable, routable before processing, balances load reasonably, and respects business boundaries.

| Partition Key | Suitable For | Risks |
|---|---|---|
| `tenantId` | Multi-tenant SaaS | Large tenants become hot partitions |
| `customerId` | Customer-scoped data | Cross-customer aggregate queries are hard |
| `orderId` | Per-order workflows | Tenant-wide aggregate queries may fan out |
| `region` | Latency and data residency | Uneven regional load; cross-region migrations |
| `time range` | Historical storage, logs/analytics | Latest partition is always hot |
| hash of key | Even key distribution | Loses business locality; key moves are hard |
| workload type | Checkout, reporting, background batch | Requires coordination and data permissions |

### 6.1. Hot Partitions and Skewed Load

Suppose four partitions hold equal tenant counts, yet Tenant X generates 55% of system RPS. If X sits in Partition A, A saturates while B/C/D sit idle. Dividing **tenants evenly** does not divide CPU, IOPS, or requests evenly.

Mitigations:

- Move large tenants to dedicated shards/cells.
- Use weighted placement based on peak traffic, data size, and CPU.
- Separate batch/reporting jobs off transactional paths.
- Enforce per-tenant concurrency, rate, or resource-cost budgets.
- Add caching and query optimization appropriately.
- Sub-partition by a secondary key where the domain supports it.

Never split data requiring strong cross-shard transactions arbitrarily, as coordination and distributed consistency costs can be high.

## 7. Routing Tenants to Cells

A common design uses a **Cell Directory** storing durable mappings:

~~~text
tenant-101 -> cell-a
tenant-102 -> cell-b
tenant-103 -> cell-a
tenant-900 -> dedicated-cell-1
~~~

Request path:

~~~text
Client
  |
  v
Authenticate + authorize tenant membership
  |
  v
Trusted tenantId
  |
  v
Cell directory / cached placement
  |
  v
Cell gateway / service discovery
  |
  v
Cell's application + persistence
~~~

Principles:

- Extract `tenantId` from authenticated/authorized context; never trust an arbitrary client-supplied header.
- Resolve cell URIs/endpoints from trusted config, never constructing URLs directly from user input.
- Directories need versioning, ownership, caching rules, and invalidation policies.
- Missing mappings must fail cleanly; **never route randomly to another cell**.
- Requests within the same workflow must route consistently throughout execution.
- Attach `cellId`, `placementVersion`, and `correlationId` to traces/logs.
- Mappings must obey data residency and tenant placement policies.

### 7.1. Modulo Hashing and Its Limits

~~~text
cellIndex = hash(tenantId) mod N
~~~

Simple math, yet dangerous once stateful data is persisted per cell. Changing `N` from 4 to 5 remaps many tenants. If routers switch hashes before data migrates, clients read from the wrong cell.

Consistent hashing reduces key movement when adding/removing nodes, yet **does not migrate data, prevent split-brain, or guarantee transactions**. For stateful storage, use managed placement and safe migration workflows.

### 7.2. Illustrative Java Router

~~~java
record CellTarget(String cellId, URI baseUri, long placementVersion) {}

interface CellDirectory {
    Optional<CellTarget> findActiveCell(String authorizedTenantId);
}

final class TenantCellRouter {
    private final CellDirectory directory;

    TenantCellRouter(CellDirectory directory) {
        this.directory = directory;
    }

    CellTarget resolve(String authorizedTenantId) {
        return directory.findActiveCell(authorizedTenantId)
            .orElseThrow(() ->
                new IllegalStateException("No active tenant placement"));
    }
}
~~~

This snippet illustrates mapping only. The gateway must enforce tenant authorization and error handling. Base URIs must originate from trusted directory/config sources to prevent SSRF. During migrations, mapping state transitions must be coordinated by a state machine so two independent writers never claim authority simultaneously.

## 8. Anatomy of a Cell

A cell can contain:

~~~text
+------------------ CELL A -------------------+
|                                              |
| Ingress A --> Order API A --> Order DB A     |
|                  |                           |
|                  +--> Inventory Worker A     |
|                  |       |                   |
|                  |       +--> Queue A        |
|                  +--> Redis Cache A          |
|                                              |
| Quotas / Alerts / Rollout Policy A           |
+----------------------------------------------+

+------------------ CELL B -------------------+
| Ingress B --> Order API B --> Order DB B     |
|                  +--> Worker B / Queue B     |
|                  +--> Redis Cache B          |
| Quotas / Alerts / Rollout Policy B           |
+----------------------------------------------+
~~~

This is a suggested layout, not a rule that every service must be duplicated everywhere. If a shared service is sufficiently HA and its failures do not cascade onto the primary serving path, sharing can be weighed. Analyze dependency impact rather than assuming.

### 8.1. Resources Commonly Split or Quota-Bounded

- API/worker instances, autoscaling, and per-cell rollouts.
- Databases/shards, or at minimum explicit workload quotas and isolation.
- Caches, connection pools, queue capacity, and message consumers.
- CPU/RAM, Pod/node counts, IOPS, and bandwidth when sharing underlying infra.
- Access permissions, secrets, and storage scoped per failure domain.
- `cellId` telemetry, alerts, and runbooks scoped for localized recovery.

### 8.2. Shared Components That Can Break Isolation

Common remaining shared components include DNS, gateways, auth, feature flags, KMS, broker clusters, CI/CD, config services, schema registries, control planes, and third-party APIs. Failing any of these can cause a correlated outage.

Verify:

1. Is the shared component HA with enough capacity?
2. Do clients enforce timeouts and bounded retries when calling it?
3. Is there safe caching so cells keep serving during brief outages?
4. Do local quotas/bulkheads prevent one cell from exhausting it?
5. Are config changes at the shared layer canaried?
6. If it goes down, can cells continue serving known-mapping traffic for a bounded period?

Even an HA control plane can push bad configuration to every cell at once. Enforce quality gates, wave rollouts, and config rollback paths.

## 9. Bulkheads: Isolating Resources Inside a Service

The **Bulkhead pattern** partitions resources by workload class so one slow or failing flow leaves capacity for others.

Example:

~~~text
               Order Service
                     |
             +-------+-------+
             |               |
        Checkout Pool     Report Pool
        max active: 80    max active: 10
        queue bounded     queue bounded
             |               |
             +-------+-------+
                     |
                Database
~~~

If a long report query fills Report Pool, report requests are rejected or boundedly queued while checkout retains dedicated threads/connections. Numbers are illustrative and must be measured against real workloads.

| Mechanism | Scope Bounded | Effect |
|---|---|---|
| Concurrency semaphore | In-flight executions | Keeps threads/connections from total exhaustion |
| Bounded queue | Waiting items | Prevents unbounded memory growth |
| Rate limiter | Requests/cost units per interval | Contains noisy neighbors |
| Separate connection pools | Connections to DB/APIs | Reduces contention |
| Circuit breaker | Calls to failing dependencies | Stops cascading errors and retry storms |
| Timeout/deadline | Resource hold duration | Prevents infinite waits |
| CPU/memory quotas | Allocated compute | Curbs cross-workload starvation |
| Tenant quotas | Per-tenant budget | Stops one customer from overloading peers |

### 9.1. Noisy Neighbors

One tenant sending 50 requests/second can consume far more CPU than another sending 500 requests/second if each request runs a massive query. RPS-based quotas alone are insufficient. Measure request cost, DB time, CPU, message bytes, storage I/O, and active jobs, and apply matching limits.

## 10. Data Isolation

### 10.1. Logical Isolation in Databases

A common schema includes `tenant_id`:

~~~sql
CREATE TABLE orders (
    tenant_id text NOT NULL,
    order_id text NOT NULL,
    status text NOT NULL,
    PRIMARY KEY (tenant_id, order_id)
);
~~~

Every operation must enforce authenticated tenant context and scoped predicates. Row-Level Security can add defense-in-depth against cross-tenant access. Still, all tenants share CPU, WAL, storage I/O, and connection limits on that database server.

### 10.2. Dedicated Databases per Cell

~~~text
Cell A --> DB cluster A
Cell B --> DB cluster B
Cell C --> DB cluster C
~~~

Physical isolation strengthens blast-radius containment while multiplying backups, migrations, credentials, monitoring, and DR workflows. If all DB clusters share one buggy control plane, that shared layer remains a failure domain.

### 10.3. Cross-Cell Queries

Dashboards aggregating across all tenants may have to fan out to every cell. If one cell stalls, the whole request waits. Solutions:

- Replicate summary data asynchronously to an analytics store for global reads.
- Allow partial results with explicit freshness and scope indicators if business rules accept it.
- Enforce strict deadlines, fan-out concurrency caps, and bounded retries.
- Cache global aggregates to prevent hot queries blasting hundreds of cross-cell calls.
- Enforce strict access controls and data residency rules on aggregated data.

Cell architecture thrives when a tenant's critical path rarely needs synchronous calls to other cells.

## 11. Message Brokers and Partitions

Kafka partitions distribute events by key and enforce ordering within each partition. Yet many partitions share one broker cluster, sharing disks, networks, and quotas. **A Kafka partition is not equivalent to a failure-isolated cell.**

Risks:

- Losing the broker cluster halts multiple partitions at once.
- A consumer process handling many partitions OOMing triggers group rebalances.
- Poison messages build lag; infinite retries starve entire workers.
- One producer flooding oversized payloads spikes broker network/storage load.
- Consumers processing messages from the wrong tenant/cell corrupt state.

Mitigations:

1. Pick message keys matching ordering/ownership, e.g., `orderId` or `tenantId`.
2. Enforce producer/consumer quotas where the broker supports them.
3. Bound message sizes, batch sizes, and retries; use DLQs and intentional backoff.
4. Consider per-cell topics or broker clusters when SLOs require strong isolation.
5. Track consumer lag, oldest message age, throughput, and errors per partition/cell.
6. Verify consumers mutate only data they legitimately own.

When events trigger side effects, idempotency must tolerate duplicate deliveries and retries across the same or different workers.

## 12. Kubernetes Namespaces and Availability Zones

Namespaces organize objects and apply policies/quotas. They **do not automatically isolate nodes, networks, CNIs, control planes, or storage**.

Example ResourceQuota:

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: cell-a-compute
  namespace: cell-a
spec:
  hard:
    requests.cpu: "16"
    requests.memory: "32Gi"
    limits.cpu: "24"
    limits.memory: "48Gi"
    pods: "80"
~~~

Quotas cap declared resource requests per namespace; they do not guarantee actual CPU/RAM is free when cluster nodes fill up. Pair with scheduling, node capacity, anti-affinity/topology spread, `NetworkPolicy`, access controls, and observability.

### 12.1. Multi-Node and Multi-AZ

- Multiple Pods on one node share that node's failure domain.
- Multiple Pods across nodes in one AZ survive node loss, not zone outages.
- Pods across multiple AZs survive AZ outages only if databases, networks, and dependencies also span AZs properly.
- A cell can span multiple AZs; a cell does not have to equal one AZ.
- Cells sharing one cluster can still suffer together from cluster control-plane outages or misconfigurations.

Separation must match risk targets and budget, not merely replica counts.

## 13. Cell Models by Business Boundary

### 13.1. Tenant Cells

Assign groups of tenants to cells. Fits SaaS well, simplifies per-customer impact sizing and isolating large tenants. Requires weighted placement and tenant migration tooling.

### 13.2. Geographic Cells

Place requests/data by region to cut latency and meet data residency rules. Cross-region failover requires verifying replication, legal storage permissions, and recovery procedures.

### 13.3. Workload Cells

Separate real-time checkout, reporting, batch imports, or inference so differing load profiles do not interfere. May share a DB with strict workload quotas; physical isolation depends on topology.

### 13.4. Dedicated Customer Cells

Large tenants or customers with strict operational commitments receive dedicated cells. Simplifies quotas and blast-radius guarantees, at higher resource and automation cost.

Architectures can combine dimensions:

~~~text
Region 1:
  Cell A1: small tenants
  Cell A2: medium tenants
  Cell A3: dedicated large tenant

Region 2:
  Cell B1: small tenants
  Cell B2: regulated tenants
~~~

## 14. Cell Sizing and Capacity Planning

Suppose load tests show each cell handles 600 requests/second stably while meeting SLOs. The team targets 75% utilization for headroom:

~~~text
Planning capacity per cell
= 600 × 0.75
= 450 requests/second
~~~

If projected peak traffic is 1,600 RPS:

~~~text
Estimated cell count = ceil(1600 / 450) = 4
~~~

This is a rough estimate, not proof four cells suffice. Factor in traffic skew, varying request costs, database throughput, hot tenants, single-Pod or AZ loss, and shared gateway/identity capacity.

**Key insight:** avoiding overload depends on more than tenant counts. A cell holding few tenants including one massive customer can run far hotter than a cell holding hundreds of tiny tenants.

### 14.1. Redundancy When a Cell Fails

Two distinct strategies:

- **Isolate and recover in place:** only tenants in the failed cell experience errors; other cells keep running.
- **Fail over to another cell:** requires data replication, write authority, and spare headroom at the target.

Never blindly fail over stateful workloads to an empty cell. If Cell B lacks Cell A's tenant data, flipping routes serves empty reads or creates split-brain datasets.

## 15. Resharding and Safe Tenant Migration

When a cell runs hot or needs scaling, moving tenants is a data and routing problem, not a config flip.

Illustrative workflow:

~~~text
ACTIVE_ON_A
    |
    v
PREPARE_B
    |
    v
SNAPSHOT / BACKFILL A -> B
    |
    v
CATCH_UP NEW CHANGES
    |
    v
QUIESCE OR COORDINATE WRITES
    |
    v
CUTOVER PLACEMENT VERSION
    |
    v
VERIFY DATA AND TRAFFIC ON B
    |
    v
RETIRE OLD COPY WHEN SAFE
~~~

Questions to settle:

- Where does official write authority reside during each stage?
- Do in-flight requests started before cutover keep writing to A?
- Are late-arriving events routed to the right owner cell?
- Can backfill and live writes diverge between the two sides?
- If cutover fails, would rolling back mappings lose new writes made on B?
- When may copy A be deleted per data retention policies?
- Is there trace/audit lineage proving how a tenant migrated?

Use `placementVersion` and fencing to stop the old writer from accepting writes after ownership transfers. Copying data once and swapping a hash leaves race conditions wide open.

## 16. Cell-Based Architecture and SLOs

An **SLO** sets quantitative targets for user experience, such as success ratio, latency, or data freshness. Cells shrink how many users fail during localized outages, though they do not automatically guarantee SLO attainment.

### 16.1. Calculating the Impact of One Cell Outage

Suppose traffic splits evenly across four cells. One cell serves 25% of requests and suffers a complete 10-minute outage in a 1,440-minute day. Assuming steady traffic and zero other errors:

~~~text
Global request error fraction
= 25% × (10 / 1440)
≈ 0.1736%

Global request success fraction
≈ 99.8264%
~~~

If a shared dependency knocks out **all four cells** for 10 minutes:

~~~text
Global request error fraction
= 100% × (10 / 1440)
≈ 0.6944%

Global request success fraction
≈ 99.3056%
~~~

Isolation cuts overall impact roughly fourfold here. Yet 99.8264% still misses a 99.9% SLO if evaluated over that window. When load is uneven across cells, weight by actual request counts rather than averaging cell counts.

### 16.2. Global SLOs vs. Per-Cell SLOs

Monitor simultaneously:

- **Global SLO:** overall product experience.
- **Per-cell SLO:** prevents one customer cohort's outage from hiding in the global mean.
- **Per-tenant/per-tier SLO:** when contractual commitments differ.
- **Dependency SLIs:** database latency, queue lag, auth errors, routing errors per cell.
- **Control-plane SLIs:** availability/latency of directory, config, gateway, and shared services.

For instance, Cell A hits 99% success while B/C/D hit 100%. If A carries only 1% of traffic, global success stays near 99.99% while Cell A customers suffer terribly. Set per-cell/cohort alerts with appropriate thresholds.

### 16.3. Error Budgets and Release Policies

With a 99.9% request-based SLO, the error budget is 0.1% of eligible requests in the window. Never convert that mechanically into fixed downtime minutes when traffic varies by hour. One peak minute impacts far more requests than one overnight minute.

When a cell burns budget fast:

1. Halt rollouts on that cell and pending waves.
2. Determine whether the fault is localized or a shared dependency.
3. Prevent retry storms from spilling into other cells/dependencies.
4. Prioritize restoring user experience and data correctness.
5. Update risk/release policies using root-cause and test evidence.

## 17. Per-Cell Observability

If dashboards carry only `service_name=order-service`, one broken cell hides behind a healthy global average. Add bounded dimensions like `cell_id`, `region`, `deployment_version`, `workload_class`, and `contract_version`.

~~~text
service_name = order-service
cell_id = cell-a
region = region-1
deployment_version = 2.7.3
workload_class = checkout
~~~

Never put millions of `tenantId` or `orderId` values into every Prometheus label, as cardinality will explode. Specific IDs belong in controlled logs/traces or dedicated query systems.

| Metric Group | Suggested Per-Cell Measurements |
|---|---|
| Traffic | RPS, request bytes, concurrent requests |
| User experience | Success rate, p50/p95/p99 latency |
| App | Timeouts, retries, circuit breaker state |
| Database | Query latency, connection pool waits, locks, IOPS |
| Messaging | Queue depth, oldest message age, consumer lag, DLQ |
| Capacity | CPU, memory, throttling, quota usage, pending Pods |
| Routing | Missing placements, stale mappings, misrouted requests |
| Release | Image digests, config versions, rollout waves |
| Cross-cell | Fan-out requests, partial failures, shared dependency errors |

Distributed traces should carry `cellId`/`correlationId` to show which cells a request touched and why. Persistent cross-cell hops often indicate flawed data boundaries. Scrub sensitive data from logs/traces per policy.

## 18. Progressive Delivery by Cell

A key benefit of cells is wave-based rollouts:

~~~text
Build candidate image
        |
        v
Deploy Cell A canary
        |
        v
Observe SLO + logs + data integrity
        |
        +--> FAIL: stop rollout / rollback A
        |
        v
Deploy Cell B
        |
        v
Deploy Cell C, D
~~~

This limits blast radius when a release is buggy. Still, watch out for synchronous/global failure modes:

- Destructive schema migrations on a shared database hitting every cell.
- Global configs pushed system-wide prior to the canary.
- New producers emitting incompatible events to old consumers in other cells.
- Shared libraries, TLS, or secret rotations breaking all cells together.
- Canary cells having atypical workloads that miss rare business paths.

Waves need halt conditions based on both per-cell and global metrics. Never roll out simultaneously to all cells on CI green alone.

## 19. Failover Requires Data and Ownership Design

When Cell A goes down, you can keep Cell A tenants degraded and recover in place, or move them to a prepared Cell B. Each carries distinct risks.

Stateful failover requires:

- **RTO:** target recovery time.
- **RPO:** maximum acceptable data loss.
- **Replication:** whether data already exists at the target.
- **Consistency:** whether target state is fresh enough to serve safely.
- **Fencing:** whether the old source is blocked from writing after handover.
- **Capacity:** whether the target handles extra load without hurting existing tenants.
- **Residency:** whether cross-region transfer complies with data laws.
- **Rollback/roll-forward:** how state syncs/recovers if failover fails.

For stateless workers, failover can be simpler if jobs sit in a durable queue and authorized workers can consume them. For stateful databases, flipping routes without replication is never safe failover.

## 20. Shared Dependencies and Correlated Outage Risk

Even with per-cell apps/databases, several components often stay shared:

1. DNS, CDN, or global gateways.
2. Identity providers, token verification, shared secrets/KMS.
3. Cell directories, service discovery, and config services.
4. CI/CD pipelines, schema migrations, and release automation.
5. Kafka/broker clusters, object storage, or payment providers.
6. Logging/metrics/tracing systems if telemetry paths block main execution.
7. External rate limits or license quotas.

Global outages frequently trace back to shared resources. Countermeasures include HA, versioned configs, policy-bounded caching, bounded retries, per-cell quotas, circuit breakers, async logging, and staged rollouts. Do not assume all shared dependencies must be duplicated everywhere; prioritize which single points of failure to eliminate based on SLOs.

### 20.1. Control Plane vs. Data Plane

The control plane manages placement, config, and cell provisioning. The data plane serves tenant requests and writes. In resilient designs, the data plane keeps serving known-route requests for a bounded period even if the control plane goes down temporarily, provided stale routing does not risk split-brain.

Practical check: if the directory is down for 10 minutes, does the gateway cache placements, what is the TTL, and if a tenant is mid-migration can requests safely keep hitting the old cell? Test this rather than assuming.

## 21. Runbook for a Single-Cell Incident

Suppose Cell B's p99 jumps from 150 ms to 2 seconds while Cells A and C look normal.

1. Pinpoint onset time, request types, tenant groups, and impacted SLIs in B.
2. Inspect B's latest rollouts/configs/migrations.
3. Check CPU/thread/DB pool saturation, queue lag, locks, and third-party errors.
4. Compare against other cells to separate local faults from shared dependencies.
5. Pause unfinished rollouts; isolate batch jobs or noisy tenants if warranted.
6. Enforce timeouts, circuit breakers, and bounded retries to contain spread.
7. Roll back deployments or repair the failing component; never move data/tenants ad hoc.
8. Re-verify p99, error rates, backlogs, and data accuracy.
9. Record impacted tenants/requests, error-budget burn, and root cause.
10. Update capacity plans, quotas, tests, or canary policies.

If multiple cells fail simultaneously with identical stack traces, check shared configs, libraries, or dependencies first rather than assuming independent cell failures.

## 22. Testing Blast Radius and Fault Isolation

A multi-cell diagram alone proves nothing; run controlled tests.

### 22.1. Per-Cell Fault Injection

In test or authorized drill environments:

- Terminate a Pod in Cell A and verify readiness/draining.
- Slow or drop Cell A's database connectivity for a bounded duration.
- Induce backlog or poison messages in Cell A's queue.
- Generate abnormal traffic from one tenant in Cell A.
- Briefly break or slow Cell A's cache.
- Canary an intentionally buggy app release in Cell A, then roll back.
- Simulate temporary directory loss while the gateway holds cached placements.

**Expected results:** A degrades strictly within tested bounds while B/C hold SLOs; no retry storms hit shared dependencies; data never misroutes to another cell.

### 22.2. Verification Criteria

Record:

- Error ratios and p95/p99 per cell.
- Number of impacted tenants and business flows.
- Saturation on shared gateways, brokers, auth, and databases if any.
- Any misrouted requests or cross-cell writes.
- Detection time, recovery time, and error-budget consumption.
- Backlog recovery, reconnection, and retry behavior.
- Ability to halt rollout cleanly at the failing cell.

If only one cell degrades while global p95 barely moves, test assertions must still flag that **the impacted cell failed**, rather than watching global numbers alone.

### 22.3. Testing Shared Dependencies

Beyond local faults, test shared failure domains like directory, auth, gateway, or broker to uncover hidden propagation paths. Never inject faults into live customer-facing environments without authorization and strict impact bounds.

## 23. Automation at Multi-Cell Scale

As cell counts grow, manual operations invite drift:

- Cell A runs a different version unnoticed.
- A database migration is skipped in one cell.
- Quotas/rate limits diverge.
- Secret rotation succeeds in most cells yet silently fails in one group.
- Rollout pipelines lack halt gates.
- Monitoring omits `cell_id` and obscures ownership.

Use IaC and templated per-cell configs, deployed in gated waves. Maintain an inventory tracking `cellId`, region, owner, tenant placement, app version/digest, DB schema, rollout status, quotas, and health. Automation drives consistency—yet without canaries it can also replicate broken configs everywhere instantly.

## 24. Cost and Complexity Trade-Offs

Smaller cells bound blast radius better while raising baseline costs because every cell needs replicas, caches, databases, observability, and headroom. Larger cells cut overhead while exposing more tenants to a single outage.

| Criterion | Fewer, Larger Cells | More, Smaller Cells |
|---|---|---|
| Baseline cost | Typically lower | Typically higher |
| Blast radius per cell | Wide | Narrow |
| Resource efficiency | Easier to leverage large pools | Low-load cells may carry idle capacity |
| Tenant placement | Fewer locations to manage | Easy to isolate special tenants, higher management overhead |
| Rollouts | Fewer deployment units | Can canary across many waves |
| Migrations | Fewer shards/DBs | More migration streams and schemas |
| Monitoring | Simpler | More dimensions, alerts, and runbooks |
| Recovery | Fewer operations, wider impact | Can focus tightly on a single cell |

Optimization aims beyond lowest infra spend. Weigh outage losses, committed SLOs, operational toil, tenant mobility, and real traffic distribution.

## 25. Practice Scenario: SaaS with Large Tenants

**Context:** a platform has 240 tenants. Twenty large tenants drive 60% of traffic; 220 small tenants drive 40%. All share one app cluster and DB primary. One large tenant runs a batch import that slows checkout for everyone.

**Solution direction:**

1. Measure CPU, DB query time, IOPS, pool waits, and peaks per tenant.
2. Optimize locking queries/transactions and paginate batch imports.
3. Isolate batch imports onto separate worker pools and DB connection budgets.
4. Enforce cost-based per-tenant quotas, not just request counts.
5. Select `tenantId` as the placement key and build a versioned cell directory.
6. Group small tenants into cells via weighted load, granting large tenants dedicated cells as needed.
7. Keep cell apps, caches, workers, and DBs/shards aligned to isolation boundaries.
8. Build tenant-migration workflows and test ownership/fencing.
9. Deploy cells incrementally and run fault injection in one cell.
10. Track per-cell SLOs, global SLOs, and shared-dependency usage.

**Discussion questions:**

- If cells have separate DBs yet share a payment provider capped at 1,000 RPS, where can noisy neighbors still spill over?
- If the directory goes down while mappings remain cached, under what conditions is continuing to serve safe?
- Why shouldn't you blindly reroute tenants from failed Cell A to Cell B when B lacks their data?
- Why might 60 tenants per cell be less balanced than 40 in one cell and 80 in another?
- If a bad config pushes to all cells simultaneously, does cell architecture protect against release failures?
- When cutting over a tenant to B, how do you stop legacy jobs from writing to A?

## 26. Pre-Operations Checklist

### Boundaries and Routing

- [ ] Dependency graph and list of shared failure domains exist.
- [ ] Target blast radius defined by tenant, request, and business flow.
- [ ] Partition key fits locality, load balance, and data ownership.
- [ ] Mitigations in place for hot partitions and large tenants.
- [ ] Directory/placement has versioning, ownership, update controls, and cache policies.
- [ ] Tenant identity authenticated prior to routing; no cross-cell reads/writes.
- [ ] State machine and fencing exist for tenant migrations.
- [ ] Cross-cell queries/fan-outs bounded without unnecessary synchronous coupling.

### Resources and Fault Tolerance

- [ ] Each cell has measured capacity, headroom, and quotas.
- [ ] Workers, queues, DB pools, and caches isolated to match SLOs.
- [ ] Timeouts, circuit breakers, bounded retries, and backpressure configured.
- [ ] Pod/node/zone placement aligns with HA goals.
- [ ] Shared gateways, DNS, auth, KMS, brokers, and control planes analyzed.
- [ ] Stateful failover covers replication, RTO/RPO, fencing, and target headroom.
- [ ] Per-cell backup, restore, and migration procedures exist.

### SLOs, Testing, Deployment

- [ ] Global SLOs and per-cell/cohort SLOs defined where monitoring is needed.
- [ ] Per-`cellId` metrics track throughput, errors, p95/p99, and saturation.
- [ ] Alerts and runbooks handle both local and correlated outages.
- [ ] Canaries and rollouts use waves, halt gates, and rollbacks.
- [ ] Tested failures of Pods, DBs, brokers, directory, and key shared dependencies.
- [ ] Tests verify uninjected cells maintain required service levels.
- [ ] Inventory tracks app versions/digests, schemas, and tenant placements.
- [ ] Added cell cost weighed against blast radius and SLO benefits.
- [ ] Drill findings and postmortems feed back into boundary improvements.

## 27. Conclusion

**Partitioning** defines how data or work is split and routed. **Cell-based architecture** packages required resources into relatively independent serving units, limiting how many customers suffer when a group fails. In Microservices, their effectiveness depends on **actual** boundaries across databases, brokers, caches, routing, shared dependencies, and operational practices.

Even a multi-cell system can suffer a global outage if a shared gateway fails, bad configs roll out everywhere simultaneously, or stateful failover corrupts data. Measure blast radius, pick well-grounded partition keys, manage placements, enforce bulkheads/quotas, deploy in waves, and verify via fault injection.

The durable approach is **map failure boundaries → measure load and SLOs → partition/cell thoughtfully → govern shared resources → test failures and recovery → refine from operational evidence**. Only then do cells and partitions contain local failures without bringing down the whole platform.

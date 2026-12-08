# Minimum Infrastructure Cost with Many Services

**Knowledge Group:** Costs and Trade-offs in Software Design, System Architecture, and Microservices.

A system with many microservices does not pay only for the CPU used to process requests. Even when traffic is near zero, each service may still need one or more always-ready instances, runtime memory, health checks, database connections, network routing, logs, metrics, traces, secrets, standby replicas, and deployment pipelines. The sum of what must be maintained for the system to exist and meet its committed service level forms the **minimum infrastructure cost (infrastructure cost floor)**.

When splitting an application into multiple services, an organization buys valuable capabilities: per-domain releases, independent scaling, smaller fault blast radius, separated data ownership, and team autonomy across multiple teams. However, every new process and operational boundary carries a cost. If 30 services must each run two Spring Boot replicas despite receiving only a few requests per minute, the baseline overhead can exceed the business processing workload. Conversely, in a system with heavily skewed load across domains, splitting services to scale only where needed can reduce total cost.

This lesson helps quantify **fixed cost, usage-based cost, shared platform cost, and operational TCO**; model capacity; evaluate the cost of VMs, Kubernetes, managed containers, and serverless; calculate Java/JVM resources; design HA; optimize non-production environments; and decide when microservices truly deliver commensurate value.

## 1. What is a cost floor?

A **cost floor** is the near-minimum spend required for an architecture to reach its defined ready state, before adding user load. It is not necessarily an absolute fixed fee: parts of it grow with the number of services, parts grow in capacity steps, and parts arise when enabling HA or a security policy.

~~~text
Total cost / month
    |
    +-- COST FLOOR
    |     +-- Minimum compute, min replicas, warm instances
    |     +-- Control plane, gateway, load balancer, NAT
    |     +-- Database, broker, cache, backup
    |     +-- Telemetry, secrets, registry, foundational systems
    |     +-- Testing environments and operational capacity
    |
    +-- VARIABLE COST
          +-- Requests, CPU/GB-duration, invocations, I/O
          +-- Network egress, inter-zone/cross-region traffic
          +-- Log, trace, event, and storage volume by load
          +-- Autoscaling above the minimum level
~~~

**The baseline cost of a service is not just the Pod running that service.** A small Pod may require an HA database, broker, router, log pipeline, and support staff. Omitting these components makes a multi-service architecture look cheaper than it actually is.

It is also necessary to distinguish:
- **Workload-level cost floor:** resources required for a service when idle.
- **Platform-level cost floor:** cluster, control plane, ingress, observability, pipelines, and shared tooling.
- **Business-level cost floor:** all minimum components needed to complete a critical journey—for example, Checkout requires Orders, Payment, Inventory, and the data tier to be operational.
- **Cost per successful transaction:** allocating cost by business outcome rather than only by technical requests.

An architecture with a high floor can be justified if it buys sufficiently high reliability, compliance, or growth capacity.

## 2. Why does a large number of services raise the baseline?

A monolith can house multiple modules within the same process:

~~~text
Client -> Load Balancer -> Java application
                          +-- Catalog
                          +-- Checkout
                          +-- Inventory
                          +-- Notification
                                 |
                                 +-- Database
~~~

When split into microservices:

~~~mermaid
flowchart TB
    U["Client"] --> GW["Gateway"]
    GW --> C["Catalog Service"]
    GW --> O["Checkout Service"]
    O --> P["Payment Service"]
    O --> I["Inventory Service"]
    O --> MQ[("Broker")]
    MQ --> N["Notification Worker"]
    C --> DB1[("Catalog DB")]
    O --> DB2[("Orders DB")]
    P --> DB3[("Payment DB")]
    I --> DB4[("Inventory DB")]
~~~

Overheads that can appear **per service**:
1. Separate process/container with baseline memory.
2. Minimum replicas for HA and rolling deployment.
3. Service discovery, ingress/routing, network policies.
4. CPU/heap of the HTTP server, framework, and dependencies.
5. Database/cache/broker connection pools.
6. Runtime identity, secrets, certificates, and audit.
7. Logs, metrics, traces, health endpoints.
8. Build, image, registry, deployment, and runtime config.
9. Owner, on-call, runbooks, incidents, patching, and upgrades.
10. Inter-service contracts along with compatibility testing.

Not all of the items above multiply strictly by the number of services. For example, a gateway or cluster can be shared, and new nodes are only added when requests exceed capacity. Still, **independence has a price**, and it should be bought for concrete needs.

## 3. Categorize costs before calculating

| Category | Examples | Characteristics |
|---|---|---|
| Per-service | Min replicas, sidecars, resource requests | Typically grows with always-on workloads |
| Per-cluster/environment | Control plane, node pool, ingress | Shared and grows in step increments |
| Per-data | Managed DB, search, cache, broker, backup | Can be the largest share of the floor |
| Per-network | LB, NAT, public IP, egress, private endpoint | Has both baseline and traffic-based components |
| Per-telemetry | Log ingestion, metric cardinality, trace retention | Grows with services and activity |
| Per-release | Build runners, artifact registry, scans | Grows with repos/builds and retention |
| Per-security | Secrets, KMS, certificates, audit | Partly direct spend, partly human effort |
| Per-environment | Staging, dev, preprod, preview | Can multiply capacity several times |
| Per-operations | On-call, recovery, patching, integration | Does not always appear on the cloud bill |
| Per-risk | Multi-zone, DR, spare capacity | Cost of buying fault tolerance |

A system should have **a resource catalog with owners** and a clear allocation rule. Do not lump everything into a single "Kubernetes cost" line item and assume every service has identical cost.

## 4. Total Cost of Ownership model

A preliminary model:

\[
C_{\text{total}}=C_{\text{compute}}+C_{\text{network}}+C_{\text{data}}+C_{\text{platform}}+C_{\text{telemetry}}+C_{\text{storage}}+C_{\text{nonprod}}+C_{\text{operations}}
\]

Where:
- **Compute:** nodes, VMs, min instances, autoscale capacity.
- **Network:** LB, NAT, egress, cross-zone, VPN/private connectivity.
- **Data:** DB, broker, cache, search, replication.
- **Platform:** control plane, registry, CI/CD, secrets, and tooling if not counted in another category.
- **Telemetry:** logs/metrics/traces, collectors, alerting.
- **Storage:** disks, snapshots, backups, retention.
- **Nonprod:** staging, performance testing, preview, and dev environments.
- **Operations:** operational effort, incidents, patching, drills, compliance.

This model is a thinking framework, **not a price sheet**. Avoid double-counting—for example, count node fees once rather than adding hypothetical per-Pod CPU pricing on top as a real charge. A PaaS may already include the control plane and part of networking in its unit price.

For service \(i\), suppose \(r_i\) replicas must run for \(H\) hours at an equivalent hourly compute rate \(c_i\):

\[
C_{\text{compute floor},i}\approx H\times r_i\times c_i
\]

When using shared cluster nodes, \(c_i\) is an **allocated** rate rather than necessarily a direct line-item price on the invoice. Node-based pricing increases in steps when additional machines must be provisioned.

## 5. Minimum replicas create unavoidable baseline cost

A production API sometimes needs at least two instances to continue serving when one process restarts or during a rolling deployment. Some systems also require replicas spread across independent zones.

| Workload | Baseline level to consider | Risks / items to verify |
|---|---|---|
| Personal sandbox | 0 or 1 replica when in use | Cold start/downtime acceptable |
| Low-criticality internal tool | 1 instance | Single point of failure |
| Production API with SLO | Multiple replicas + LB | Fault isolation and startup |
| Payment/critical journey | Multi-zone, capacity and data HA | RTO/RPO, data correctness |
| Scheduled job | 0 workers when idle if platform supports it | Deadlines, triggers, retries |
| Continuous consumer | One or more continuous consumers | Broker lifecycle, partitions, lag |

There is no rule that "every service must have two replicas." The decision depends on outage impact, traffic, startup time, RTO, and HA requirements.

### 5.1. Example: 12 services running a minimum of two replicas

Each replica requests 0.25 vCPU and 512 MiB:

~~~text
Services:                12
Min replicas / service:   2
Application Pods:        24
Total requested CPU:     12 × 2 × 0.25 = 6 vCPU
Total requested memory:  12 × 2 × 512 MiB = 12 GiB
~~~

These are **scheduler resource requests**, not monetary prices, and they do not yet include DNS, DaemonSets, CNI, telemetry, ingress, rolling surge, backups, or headroom. When choosing node count, you must consider CPU/RAM, topology, failure modes, and Pod density.

If the system has 40 similar services, floor requests rise to 20 vCPU and 40 GiB before considering that some services may not even receive traffic. Those numbers illustrate why overly granular service decomposition drives up the baseline.

## 6. JVM and Spring Boot carry per-process overhead

A Java service incurs baseline memory/CPU cost from:
- Initial heap and class/object graphs.
- Class metadata, metaspace, JIT code.
- Thread stacks, direct buffers, and native memory.
- HTTP server, thread pools, and connection pools.
- Spring context, security filters, serializers.
- Logging, metrics, and health probes.
- Local caches and integrated libraries.

When splitting 1 process into 20 processes, several overheads are **initialized 20 times**. That does not mean every service consumes the same amount of RAM; real RSS must be measured.

Illustrative example: each idle replica uses 300 MiB RSS, with 20 services × 2 replicas:

~~~text
20 × 2 × 300 MiB = 12,000 MiB ≈ 11.72 GiB idle RSS
~~~

The 300 MiB figure **is only an assumption**, not a Spring Boot specification. An application running a native image, fewer beans, or a different load profile can have a significantly different footprint.

**Xmx does not equal RSS.** If the memory limit is 512 MiB and max heap is close to 512 MiB, native memory/metaspace/threads can cause the container to OOM. Rightsizing must be based on working set/RSS and peak usage, not just heap used.

### 6.1. JVM metrics to measure

- Idle CPU and peak CPU.
- RSS, heap used/committed/max, native memory.
- Metaspace, thread count, direct buffers.
- GC pauses and allocation rate.
- Startup-to-readiness, cold start.
- DB pool active/idle/wait.
- p95/p99 latency and OOMKilled/CPU throttling.

An application at 2% idle CPU may still need CPU headroom to survive peaks or start up fast enough when scaling.

## 7. Kubernetes: node cost, packing, and fragmentation

With Kubernetes on VM nodes, cloud providers typically bill for **running nodes** along with supporting services. Pod requests are scheduling inputs and do not necessarily generate a separate invoice line item per Pod.

~~~text
3 nodes:
A: 3.5 vCPU / 12 GiB allocatable
B: 3.5 vCPU / 12 GiB allocatable
C: 3.5 vCPU / 12 GiB allocatable

Total allocatable: 10.5 vCPU / 36 GiB
Application requests: 6 vCPU / 12 GiB
~~~

You cannot conclude that 3 nodes are sufficient for HA solely from total requests. You must also account for Pod distribution across zones, anti-affinity, PDBs, rolling surge, DaemonSets, and capacity when a node is lost.

### 7.1. Fragmentation

~~~text
Node A has 0.4 CPU, 5 GiB RAM free
Node B has 1.8 CPU, 0.5 GiB RAM free
Node C has 0.6 CPU, 2 GiB RAM free

New Pod needs 1 CPU, 2 GiB RAM
=> No single node satisfies both constraints.
~~~

Even though aggregate resources remain free, the Pod still cannot be scheduled. The cluster may have to add a whole new node. This is a **step-function** cost, not linear per millicore.

### 7.2. Bin packing and headroom

Contributing factors:
- Resource requests exceeding actual usage.
- Node pools split by team/region/architecture.
- CPU-heavy and memory-heavy workloads not packing well together.
- DaemonSets/sidecars consuming resources.
- Pod anti-affinity and topology spread.
- Zone-specific data/volume requirements.
- HPA and rolling deployments requiring extra Pods.
- Node loss requiring rescheduling.

Do not target 100% node utilization if production requires fast recovery. **Headroom is an intentional spend to buy fault tolerance and reduce scale wait time.**

## 8. HA and multi-zone carry their own floor

Two replicas on the same node can fail together if the node goes down. To survive a zone failure, an application may need:

~~~text
Zone A                      Zone B
 Checkout replica 1          Checkout replica 2
 Payment replica 1           Payment replica 2
 Catalog replica 1           Catalog replica 2
         \                       /
          ---- Load Balancer -----
~~~

Beyond application replicas, you must also examine:
- Does the database have failover/replication?
- Does the broker have quorum/replication across failure domains?
- Do the gateway/LB keep working when a zone fails?
- Can the remaining capacity handle full traffic?
- Do DNS, secrets, and the control plane have any single-point-of-failure dependencies?
- Have backups been tested with a restore?
- Do RTO/RPO align with the business SLO?

A cluster paying extra to keep 30 services at 2 replicas each while backed by a non-HA database may still fail its availability target. **HA must be calculated across the critical path**, not just Pod count.

### 8.1. Capacity during rollout and node failure

For example, 10 replicas may barely handle peak load, while a rolling update wants to create 2 extra Pods. If nodes are full, the rollout can get stuck in Pending. If a zone dies, the remaining replicas lack sufficient capacity.

Planning needs to account for `maxSurge`, `maxUnavailable`, PDBs, scale-up lag, the node autoscaler, and JVM startup time. The cost floor may require higher-than-normal headroom; that is a decision tied to service level rather than default waste.

## 9. Dedicated clusters or shared cluster?

An organization has 10 teams, and each team creates a dedicated cluster for a few small services. Each cluster carries:
- Control plane and node pools.
- Ingress, DNS, and policies.
- Registry/CI integration.
- Monitoring/log pipelines.
- Patch/upgrade and access management.
- Spare capacity for node failures.

Total idle capacity can become very high. Sharing a multi-tenant cluster via namespaces, RBAC, NetworkPolicy, and quotas can utilize capacity better.

However, **a namespace is not an isolated host/kernel boundary**. If tenants run untrusted code, sensitive data, or compliance requires physical isolation, separate node pools, sandboxes, or dedicated clusters may still be necessary.

A middle ground is grouping clusters by **trust level and failure domain**, rather than strictly by team count. The decision must balance cost, security, blast radius, and platform team capacity.

## 10. Load balancers and gateways can multiply fixed fees

A model where every public service gets its own LB can create per-LB and capacity charges. Multiple routes can be consolidated into a shared gateway:

~~~text
Internet
  |
Shared LB / API Gateway
  |
  +-- /catalog -> Catalog
  +-- /orders  -> Orders
  +-- /pay     -> Payments
~~~

A **shared gateway** usually fits when services share compatible network policies, need a unified API publishing point, and have HA and clear ownership. A **dedicated LB** can make sense for sensitive data groups, private endpoints, partner/load limits, or fault isolation.

Assume a purely illustrative price of $25/month per LB:
- 1 shared LB: $25.
- 12 dedicated LBs: $300.
- Difference: $275/month.

Do not treat this number as an actual price quote. Providers may charge by requests, bytes, rules, and capacity, so substitute current product pricing.

Do not remove a security gateway or funnel all traffic through a single point of failure lacking HA just to save a few fees.

## 11. East–west networking and NAT

In a monolith, an internal method call typically does not create an RPC over the network. With many services:

~~~text
Checkout -> Inventory -> Pricing -> Promotion -> Customer
~~~

Each hop adds serialization/deserialization, routing, connections, TLS/mTLS, logging, tracing, and timeout/retry risk. One external request can generate 10 internal RPCs.

Associated costs:
- CPU for proxies/TLS/serialization.
- Network bytes within a zone, between zones, or across regions.
- NAT gateways, private networking, and egress.
- Cross-region replication.
- Per-route load balancers/egress proxies.

Not all internal traffic carries a separate billing line item, but **CPU, bandwidth, and latency are still consumed**. If a service makes N calls per item, eliminating N+1 via batching or a read model can reduce both latency and cost.

### 11.1. NAT gateways can become a surprise baseline item

NAT often charges by active hours and data processed depending on the service. A small container needing Internet egress through NAT can incur costs exceeding its own compute, especially when an architecture has many environments and separate NATs.

Consider private endpoints, VPC routing, shared egress, and reducing data transfer, **without weakening network isolation**. Every change must be verified against compliance, IAM, firewalls, and monitoring paths.

## 12. Database-per-service: ownership separation does not always require separate physical instances

In microservices, a service should **own its data and schema**. However, logical ownership does not force every service to pay for an independent physical database server in every circumstance.

| Model | Advantages | Risks |
|---|---|---|
| One DB instance, multiple logical schemas/DBs | Low baseline cost, centralized management | Shared capacity and blast radius |
| Managed instance per bounded context | Reasonable separation of load/permissions/backups | Higher cost per domain |
| Dedicated cluster per service | High isolation | Higher HA/ops/backup floor |
| Managed serverless DB | Can fit variable load | Min capacity/cold start/product pricing |

When sharing an instance:
- Each service has its own DB user/role and permissions.
- Do not allow other services to directly read/write schemas outside their ownership.
- Enforce connection and query latency quotas.
- Check the impact of migrations/locks on other tenants.
- Backups and recovery must meet RPO/RTO.
- Have a split path ready when SLOs or capacity require it.

**Low cost does not offset a payment outage caused by a low-criticality service's schema migration.** Data isolation is a risk decision, not purely a billing decision.

## 13. Connection pools grow with replica count

Suppose 15 services each have 2 replicas, and each replica opens up to 20 DB connections:

~~~text
15 × 2 × 20 = 600 potential connections
~~~

This is not necessarily the active connection count, but the DB must plan for spikes during autoscaling. As service count grows, many idle pools can consume capacity and force a database tier upgrade even at modest traffic.

Solutions:
- Right-size each service's pool.
- Control total `maxReplicas × connections/replica`.
- Use a connection proxy/pooler when appropriate.
- Avoid creating unnecessary pools in low-load applications.
- Monitor DB active/idle/wait connections, CPU, locks, and latency.
- Apply backpressure and rate limits to protect the DB.

Adding replicas to fix API latency when the true bottleneck is the DB can make matters worse. **Compute scaling cannot substitute for backend capacity planning.**

## 14. Brokers, Redis, and search clusters create a stateful baseline

When using event-driven architecture to decouple domains, you may need Kafka/RabbitMQ/managed queues, a schema registry, DLQs, and log retention. Brokers may require replication and spare disk capacity.

A cache like Redis may require:
- Minimum instances/cluster.
- Replicas/failover.
- Network, memory, key eviction.
- Backups if data has persistence value.
- A plan for mass cache misses.

Search clusters may require multiple nodes and index replication, creating a notable baseline even at low search volume.

Do not add brokers/caches/search just to check off a microservices technology list. Every component increases operational risk and baseline cost; justify it by proving it solves a sufficiently important performance, consistency, decoupling, or search need.

## 15. Observability scales with services, replicas, and traffic

Observability costs include:
- Log ingestion and retention.
- Trace span count, sample rate, and storage.
- Metric time-series cardinality and scrape/query load.
- Agent/collector CPU, RAM, and network.
- Dashboards, alert rules, paging, and investigation staff time.

For example, 20 services with 2 replicas each, averaging 0.5 GiB of logs/day per replica:

~~~text
20 × 2 × 0.5 GiB = 20 GiB/day
30 days ≈ 600 GiB log ingest
~~~

The example is hypothetical. Actual log rates also depend on log level, sampling, requests, and errors. When a retry storm occurs, stack trace volume can surge right when the system is failing.

Recommended practices:
- Structured logs at appropriate levels.
- Tiered retention matching operational/audit needs.
- Intentional trace sampling.
- Limits on high-cardinality metric labels.
- Alerts on abnormal log ingestion.
- Protecting PII and secrets in telemetry.

Do not disable all logging to cut the bill. Missing traces/logs can raise MTTR and push business-impact costs higher than the savings.

## 16. Sidecar/service mesh incurs per-replica cost

If a mesh uses a sidecar per Pod, 24 application Pods can bring 24 proxy containers plus control-plane/telemetry overhead.

~~~text
12 services × 2 replicas = 24 application Pods
24 app containers + 24 sidecars (if configured with one sidecar/Pod)
~~~

Sidecars consume CPU/RAM, add network/TLS hops, and increase metric/trace volume. However, they can provide valuable mTLS, traffic routing, identity, and policy enforcement. Measure:
- Proxy CPU/RSS under traffic.
- Startup and readiness.
- Control plane cost.
- Mesh logs/traces.
- p95/p99 latency.
- Policy operations/upgrades.

Other mesh models exist that do not use a per-Pod sidecar; do not assume one mesh model's cost applies to all products.

## 17. CI/CD, artifacts, and security overhead

As the number of services grows, so do images, builds, pipelines, and dependencies. Cost items include:
- Build/test runner minutes.
- Registry storage and image distribution.
- Vulnerability scanning, SBOM, provenance.
- Integration/contract tests.
- Per-environment secrets and service accounts.
- Deploy revisions and rollback history.
- Artifact retention and backups.
- Time spent upgrading base images/JDKs.

To reduce duplication:
- Golden paths/pipeline templates.
- Build caches and versioned artifacts.
- A test pyramid with contract tests.
- Purging expired images/previews per retention policy.
- Not spinning up all microservices for a unit test.
- Letting services deploy independently when contracts have not changed.

**Do not disable vulnerability scanning or consolidate admin credentials just to save money.** Optimization means automating security with guardrails and low-manual-effort workflows.

## 18. Staging/dev/preview environments can multiply the floor

If production runs 20 always-on services, staging and preprod replicating the same HA configuration will increase the compute baseline substantially. Adding per-PR ephemeral environments can quickly multiply temporary namespaces/nodes/DBs.

| Environment | Typical requirements | Ways to lower the floor |
|---|---|---|
| Production | HA, SLO, data security | Never cut regardless of risk |
| Staging | Contract/integration/release rehearsal | Lower capacity if still representative |
| Performance test | Load and scaling behavior | Run on schedule, with test data |
| Shared dev | Daily collaboration | Quotas and autoscale limits |
| PR preview | Isolated change review | TTL, auto-cleanup on PR close |
| Personal sandbox | Experimentation | Scheduled shutdown/scale-to-zero |

Distinguish environments used for **checking semantics** from environments used for **proving HA/peak capacity**. A single-replica staging environment can suffice for API integration but does not prove multi-zone rolling deploys; run a rehearsal in an appropriate environment.

Cost-saving actions:
1. Shut down nonprod outside working hours if it does not disrupt scheduled work.
2. Clean up previews when PRs close.
3. Set CPU/RAM/storage quotas per environment.
4. Do not provision production-sized managed DBs for every branch.
5. Keep fixtures and test data bounded by retention.
6. Track ownerless resources.
7. Measure environment cost per PR/test run.

## 19. VMs, Kubernetes, PaaS, and serverless have different floor structures

| Model | Typical baseline components | When worth trying |
|---|---|---|
| VM | Always-on machines, disks, LB, OS patching, HA | Steady workloads, specialized dependencies |
| Containers on VM | Host/nodes + registry/monitoring | Want immutable artifacts and moderate orchestration |
| Managed Kubernetes | Nodes, control plane (service-dependent), networking, telemetry | Many workloads needing orchestration/policy |
| PaaS/managed containers | Min instances, allocated compute, networking | Teams wanting minimal host operations |
| Serverless containers | Requests/duration, warm instances if configured, egress | Stateless HTTP with variable load |
| FaaS | Invocations, memory/CPU-duration, triggers, networking | Short event-driven handlers |
| Managed batch/jobs | Job duration and supporting services | Short or scheduled work |

Never conclude "Kubernetes is always more expensive" or "serverless is always cheaper." Some platforms offer scale-to-zero, while others charge for min instances/CPU allocation while idle; control planes may carry fees or conditional free/discount tiers. Check **current pricing by product, region, and actual configuration** before budgeting.

## 20. Scale-to-zero reduces the compute floor, not the system floor

A function/serverless container may not keep a process running while idle. However:
- The DB still has minimum capacity/storage.
- Gateways/NAT may still incur charges.
- Brokers retain messages/backlogs.
- Registries store images.
- Logs/metrics have retention.
- Secrets/KMS have their own pricing policies.
- Initial requests incur cold starts.
- Scaling up can trigger DB connection storms.

For applications requiring tight p99 latency, you may have to keep warm instances, which brings the compute floor back.

**Decision rule:** If a workload has very low traffic and tolerates cold starts, scale-to-zero is worth trying. If multiple instances must stay warm 24/7, compare TCO against managed containers or VMs/nodes using real measurements.

### 20.1. Java cold start

Spring Boot can spend time initializing the runtime, beans, security, clients, and DB pools. Measure startup-to-ready, and evaluate reducing unused beans, class-data sharing, or native images where appropriate. Native images carry trade-offs in build times, reflection compatibility, and debugging. Do not assume one option is always better without benchmarking.

## 21. Continuous workers vs. event-driven jobs

A system has 30 worker types, each processing only a few minutes per day: keeping 2 workers running 24/7 per type can be a major source of floor cost.

Approaches:
- Managed jobs/scheduled containers for finite tasks.
- Queue-triggered functions if timeouts/memory/triggers fit.
- Scaling on queue depth and oldest message age.
- Grouping handlers sharing the same trust level/lifecycle without breaking boundaries.
- Separating HTTP services from workers to scale independently.
- Tracking idempotency, retries, DLQs, and checkpoints.

Do not scale Kafka consumers to zero if processing-time contracts, heartbeats/rebalances, or event sources do not behave as expected. When workers start slowly, backlogs can miss deadlines. Scale-to-zero is only useful when **total cost + processing SLO** are acceptable.

## 22. Human TCO: operational work absent from the cloud bill

Microservices can generate work for:
- Upgrading JDKs/base images across many repos.
- Tracking per-service SLOs and incidents.
- Investigating traces across multiple tiers.
- Migrating API/event schemas.
- Optimizing CI/CD and staging.
- Managing secrets, mTLS, and network policies.
- Practicing backups, replays, and rollbacks.
- Resolving version mismatches and release coordination.

A system with a $1,000 cloud bill requiring dozens of operational hours per week can cost more than a $1,500/month system that is nearly self-service, depending on staffing structure and risk.

Additional metrics:
- On-call toil hours.
- Incident count and time to restore.
- Manual tickets per deployment.
- Lead time for a normal change.
- Number of services that must release together.
- Time spent patching/updating runtimes.
- Change failure rate and error budget.

Do not arbitrarily assign all staffing costs to a single service; establish clear allocation rules and measurement goals.

## 23. Cost per business outcome

A useful metric:

\[
\mathrm{Cost\ per\ successful\ outcome} =
\frac{\mathrm{Allocated\ infrastructure\ cost}}
{\mathrm{Number\ of\ successful\ business\ outcomes}}
\]

For example, if cost allocated to Checkout is **$4,000/month**:
- 100,000 successful checkouts: **$0.04/checkout**.
- 40,000 successful checkouts: **$0.10/checkout**.

These are hypothetical numbers, not price quotes. They show how fixed costs weigh heavily when volume is low.

When calculating:
- Use successful transactions; do not count technical retries as new outcomes.
- Document how shared infrastructure is allocated.
- Verify the product meets SLOs and data correctness.
- Do not omit peak capacity costs.
- Distinguish currencies and billing periods.

A low unit cost alongside high payment error rates or outages is not a business win.

## 24. Purely illustrative budget example

Suppose a system has 12 API/worker services, two replicas each, using a shared cluster and several managed services. These numbers are **hypothetical for learning budgeting**, not cloud price quotes.

| Line item | Assumption | Monthly cost |
|---|---|---:|
| Application nodes | 3 nodes × $100 | $300 |
| Shared LB | 1 × $25 | $25 |
| Basic network/NAT | Illustrative estimate | $40 |
| Managed database | One shared tier with isolation | $120 |
| Backups and storage | Hypothetical | $20 |
| Logs/metrics/traces | Hypothetical | $60 |
| Registry/CI | Hypothetical | $10 |
| DNS, secrets, other baseline | Hypothetical | $40 |
| **Total simulated cost floor** | **Excludes staff/usage growth** | **$615** |

Check: 300 + 25 + 40 + 120 + 20 + 60 + 10 + 40 = 615.

Three nodes may or may not be enough for the workload depending on allocatable capacity, Pod requests, zone placement, and headroom. The table only illustrates cost arithmetic, not capacity validation.

### 24.1. If each service had its own LB

12 LBs at a hypothetical $25/LB instead of one LB:
- New LBs: $300.
- Old LB: $25.
- Increase: **$275/month**.
- Simulated floor: **$890/month**.

Actual impact depends on the pricing model and shared gateway risk.

### 24.2. If each service had its own database instance

12 DB instances at a hypothetical $120 instead of one $120 DB:
- New DB cost: $1,440.
- Increase: **$1,320**.
- Simulated floor: **$1,935/month**.

In return, you gain better per-service permissions and isolated capacity. If Payments needs strict isolation, it may still require a dedicated DB despite higher cost. Never consolidate databases at all costs if doing so creates data risk.

## 25. Calculating the break-even point between two models

A simple linear model:

~~~text
Cost_A = Fixed_A + UnitCost_A × Transactions
Cost_B = Fixed_B + UnitCost_B × Transactions
~~~

Assume:
- A: $500/month fixed, $0.02/transaction variable.
- B: $1,500/month fixed, $0.005/transaction variable.

Break-even point:

\[
N^* = \frac{1500-500}{0.02-0.005}
\]

The result is roughly **66,667 transactions/month**. Below this threshold, A may be cheaper; above it, B may be cheaper under these assumptions.

In reality:
- Node capacity moves in steps.
- DB tiers jump at thresholds.
- Networking/observability are not always linear.
- Discounts, free tiers, and commitments differ.
- Peak RPS may demand large capacity even when total transactions are low.
- Availability/compliance may rule out the cheaper option.
- On-call effort and outage risk are absent from the formula.

Use break-even analysis to **form hypotheses** and then benchmark workloads, not to replace architectural judgment.

## 26. Resource requests and rightsizing

Kubernetes scheduling uses requests, while limits govern CPU/memory throttling/enforcement. If a Pod requests 2 vCPU but typically uses only 0.1 vCPU, the cluster may keep more nodes running than necessary.

However, dropping the request to 0.1 vCPU immediately can cause slowdowns during traffic bursts. Procedure:
1. Collect CPU/RSS/GC over multiple days, including peaks and startups.
2. Compare requests against usage and SLOs.
3. Analyze CPU throttling, memory OOMs, and pool saturation.
4. Account for headroom during autoscaling lag and node loss.
5. Adjust gradually via canary.
6. Load-test and run a node-failure drill.
7. Measure node count/hours and total bill after the change.
8. Revert configuration if error budget degrades.

**Lowering requests does not mean the bill drops immediately**: if nodes are not freed or packing is fragmented, node count and spend may stay unchanged.

## 27. Autoscaling and the non-shrinking node trap

HPA may scale down from 10 to 2 replicas. Yet the cluster autoscaler might still fail to remove a node because:
- Another Pod has anti-affinity or a PDB.
- Remaining workloads are scattered and cannot be consolidated.
- The node holds DaemonSets/system Pods or local storage constraints.
- High requests leave no other node able to fit a displaced Pod.
- Cooldowns and autoscaler configuration.
- Node pool minimum size.
- Pods have topology/zone constraints.

Therefore, dashboards should measure **node hours, allocatable, requested/used, unschedulable Pods, and capacity waste**, not just replica counts.

Do not try to shrink minimum node counts when production needs single-zone fault tolerance. Optimization must preserve committed failure scenarios.

## 28. Shared service costs and allocation methods

A shared cluster may be used by Checkout, Catalog, and Payments. Costs can be allocated by:
- Weighted CPU/RAM requests.
- Real-time node usage.
- Log ingest bytes/retention.
- Egress bytes or traffic.
- DB capacity/queries/connections.
- Build count or CI duration.
- A fixed share of platform overhead.

However, idle capacity reserved for HA should be tracked separately or allocated under consistent rules. Not every resource needs to be traced precisely to an individual request.

**Showback** lets teams see their attributed costs; **chargeback** actually bills budgets. In organizations starting FinOps, showback builds habits before enforcing strict chargeback.

Illustrative metadata:

~~~yaml
costAllocation:
  team: commerce
  service: checkout-api
  environment: production
  product: checkout
  costCenter: commerce-core
~~~

This is a logical example, not a valid Kubernetes manifest. In practice, apply tags/labels matching the resource type and billing export.

## 29. Dashboards should show cost and reliability together

| View | Metrics |
|---|---|
| Spend | Monthly cost, forecast, budget variance |
| Floor | Cost when idle / low traffic |
| Compute | Node hours, CPU/RAM requests vs. usage |
| Density | Node packing, unallocated capacity |
| HA | Min replicas, zones, headroom |
| Network | NAT, LB, inter-zone/egress bytes |
| Data | DB tier, IOPS, connection saturation, backups |
| Telemetry | Log GB, metric series, trace sampling |
| Nonprod | Idle hours, undeleted preview resources |
| Unit economics | Cost per successful transaction |
| Reliability | SLO burn, p95/p99, recovery time |
| Operations | Toil hours, patching, manual tickets |

If optimization cuts the cloud bill by 15% while checkout errors spike, that saving is rarely a success. **Cost and quality must act as guardrails for each other.**

## 30. Budget alerts and sources of cost spikes

Common sources of cost spikes:
- Autoscaler stuck at max replicas for long periods.
- Retry storms inflating requests, logs, and downstream traffic.
- Dev environments failing to auto-clean.
- A service creating new LBs/DBs without an owner.
- Image registry retaining old builds indefinitely.
- Cross-region replication enabled by mistake.
- 100% request tracing on high-fan-out APIs.
- Repeated error logging during dependency outages.
- Heavy load tests running off-schedule.
- Unexpected egress through NAT or gateways.

Controls:
- Budgets by team/environment.
- Resource ownership and preview TTLs.
- CPU/RAM/storage quotas and resource creation policies.
- Forecast and anomaly alerts.
- Caps on `maxReplicas`/concurrency.
- Sensible log sampling/retention.
- Auditing unused LBs, IPs, disks, backups, and databases.
- Evaluating security/SLO impact before deleting resources.

Never automatically shut down resources being used for recovery, backup, or incident investigation solely because a cost spike was detected.

## 31. FinOps spreadsheet formula example

A sheet has these columns:

| Column | Field |
|---|---|
| A | Service |
| B | Min replicas |
| C | CPU request / replica (vCPU) |
| D | RAM request / replica (GiB) |
| E | Hours/month |
| F | Effective CPU-unit price |
| G | Effective memory-unit price |
| H | Modeled compute floor |
| I | Fixed allocated overhead |
| J | Modeled total floor |

Formulas for row 2:

~~~text
H2 = B2 * E2 * (C2 * F2 + D2 * G2)
J2 = H2 + I2
~~~

This is a logical cost-allocation model. With VM nodes, the actual bill depends on node count/hours. Do not **add both node billing and CPU-equivalent cost** if they represent the same underlying spend.

For node floor, a rough lower bound:

~~~text
minNodesByCPU = ceil(totalCpuRequests / allocatableCpuPerNode)
minNodesByRAM = ceil(totalRamRequests / allocatableRamPerNode)
minNodeLowerBound = max(minNodesByCPU, minNodesByRAM)
~~~

This lower bound does not yet account for zones, HA, Pod density, sidecars, node restrictions, bursts, and rolling deployments.

## 32. Java 21 code to estimate CPU/RAM floor

~~~java
import java.util.List;

record WorkloadBaseline(
    String service,
    int replicas,
    double cpuVcpu,
    double memoryGiB
) {
    WorkloadBaseline {
        if (replicas < 0 || cpuVcpu < 0 || memoryGiB < 0) {
            throw new IllegalArgumentException("Negative baseline resource");
        }
    }
}

record FloorEstimate(
    int replicas,
    double requestedVcpu,
    double requestedGiB,
    int minNodesLowerBound
) {}

final class ClusterFloorCalculator {
    static FloorEstimate estimate(
        List<WorkloadBaseline> services,
        double nodeAllocatableVcpu,
        double nodeAllocatableGiB
    ) {
        if (nodeAllocatableVcpu <= 0 || nodeAllocatableGiB <= 0) {
            throw new IllegalArgumentException("Invalid node capacity");
        }

        int count = services.stream()
            .mapToInt(WorkloadBaseline::replicas).sum();
        double cpu = services.stream()
            .mapToDouble(s -> s.replicas() * s.cpuVcpu()).sum();
        double memory = services.stream()
            .mapToDouble(s -> s.replicas() * s.memoryGiB()).sum();

        int cpuNodes = (int)Math.ceil(cpu / nodeAllocatableVcpu);
        int memNodes = (int)Math.ceil(memory / nodeAllocatableGiB);

        return new FloorEstimate(
            count, cpu, memory, Math.max(cpuNodes, memNodes));
    }
}
~~~

Usage example:

~~~java
import java.util.stream.IntStream;

var services = IntStream.range(0, 12)
    .mapToObj(i -> new WorkloadBaseline("s" + i, 2, 0.25, 0.5))
    .toList();

var estimate = ClusterFloorCalculator.estimate(services, 3.5, 12);

System.out.println(estimate.replicas());           // 24
System.out.println(estimate.requestedVcpu());      // 6.0
System.out.println(estimate.requestedGiB());       // 12.0
System.out.println(estimate.minNodesLowerBound()); // 2
~~~

A lower bound of 2 nodes **does not guarantee** production HA or sufficient capacity when a node fails. You must also account for failure zones, DaemonSets, Pod security, surge, quotas, and load tests.

### 32.1. Unit test

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class ClusterFloorCalculatorTest {
    @Test
    void twelveServicesTwoReplicas() {
        var services = java.util.stream.IntStream.range(0, 12)
            .mapToObj(i -> new WorkloadBaseline("s" + i, 2, 0.25, 0.5))
            .toList();

        FloorEstimate result =
            ClusterFloorCalculator.estimate(services, 3.5, 12);

        assertEquals(24, result.replicas());
        assertEquals(6.0, result.requestedVcpu(), 0.0001);
        assertEquals(12.0, result.requestedGiB(), 0.0001);
        assertEquals(2, result.minNodesLowerBound());
    }

    @Test
    void invalidNodeCapacityIsRejected() {
        assertThrows(IllegalArgumentException.class,
            () -> ClusterFloorCalculator.estimate(
                java.util.List.of(), 0, 12));
    }
}
~~~

This tests logical arithmetic; it is **not** a Kubernetes scheduler test or cloud pricing verification.

## 33. Case study: a startup with too many services

**Context:** 6 engineers operate 18 Spring Boot microservices, each with two replicas by default. Traffic is low, and many features require changing 4–5 services simultaneously.

Problems:
- Repeated memory/JVM floors.
- High idle DB connections.
- Many pipelines, logs, and alerts.
- Difficult cross-service debugging.
- The team still lacks true independent deployability due to version coupling.

Options to evaluate:
1. Measure CPU/RSS, requests, and cost per service.
2. List domains with high change coupling.
3. Consider a modular monolith or consolidating several services within the same bounded context.
4. Move low-load jobs to scheduled/managed jobs where appropriate.
5. Evaluate shared physical DB infrastructure with logical isolation.
6. Right-size requests and prune ownerless resources.
7. Keep Payment/critical components as independent services if SLO/security require it.
8. Pilot via canary, evaluate the bill and SLOs.

**Do not merge recklessly without considering risk.** The goal is to pay independence overhead only where ownership, fault isolation, and separate scaling deliver real benefits.

## 34. Case study: Catalog has much higher load than other domains

A monolith houses Catalog, Checkout, and Admin. Catalog drives most of the peak CPU, so when scaling monolith instances, Checkout and Admin are replicated as well.

Splitting out Catalog can deliver:
- Independent scaling for CPU-heavy search traffic.
- Domain-tailored cache/DB/index choices.
- Keeping Admin at a low instance count.
- Protecting Checkout's SLO from Catalog spikes.
- Releasing Catalog features without restarting Checkout.

Additional costs:
- Service containers, endpoints, IAM, telemetry.
- Network calls if Checkout needs Catalog.
- API contracts and versioning.
- Cache/search cluster.
- Incident ownership.

If peak scaling savings and outage reduction are large enough, **having more services can be cheaper overall** despite a higher initial floor. Benchmark with real workloads.

## 35. Case study: 30 workers running only a few minutes a day

Each job type runs two processes 24/7. Alternative approach:
- Move short jobs to managed batch or functions.
- Queue triggers with bounded max concurrency.
- Checkpoints and idempotency for retries.
- DLQ and reprocessing.
- Maintain backing broker/database per SLO.
- Monitor startup time, queue age, and completion deadlines.

If a workload requires persistent Kafka connections, runs very long, or needs specialized GPUs, standard serverless functions may not fit. Evaluate by lifecycle, timeouts, quotas, and cost per completed job—not just idle CPU.

## 36. Case study: one Kubernetes cluster per team

12 teams ask for one cluster per team. This can multiply control planes, node floors, ingress, observability, and upgrade work.

Options:
1. Dedicated cluster per team when genuine isolation is required.
2. Shared multi-namespace cluster with RBAC/NetworkPolicy/quotas.
3. Separate clusters grouped by trust level or compliance.
4. PaaS for simple applications that do not need direct Kubernetes.

Choose based on threat model, fault isolation, cost allocation, and operational cognitive load. **Namespaces do not fully isolate the kernel**, so do not put untrusted code into a shared cluster just to save money.

## 37. Modular monolith as a valid baseline for comparison

A modular monolith has clear module boundaries and fewer deployment processes:
- Fewer JVMs/processes and pipelines.
- Fewer internal network APIs.
- Simpler transactions and debugging.
- Can save baseline cost at low load.

Trade-offs:
- Scales as the whole application.
- One process crash affects multiple modules.
- Shared deployments reduce release independence.
- Requires module-boundary discipline to prevent coupling.

Do not pick a modular monolith by default for every system; nor pick microservices just because they feel modern. **Bounded context, team ownership, change coupling, SLOs, and traffic** are the deciding factors.

## 38. Roadmap to optimize the cost floor

### Phase 1: Establish a baseline

- Collect billing exports and an owner/resource table.
- Classify fixed, shared, and usage-based costs.
- Measure min replicas, CPU/RAM requests, and usage.
- Gather DB/connection/network/telemetry costs.
- Inventory nonprod and ownerless resources.
- Document non-negotiable SLOs, RTO/RPO, and security requirements.

### Phase 2: Eliminate reversible waste

- Clean up previews and unused disks.
- Adjust CPU/RAM requests with canary rollouts.
- Optimize node packing with intentional HA headroom.
- Shut down nonprod off-hours per policy.
- Tune log sampling/retention.
- Standardize gateways and CI templates where suitable.
- Trim idle connection pools.
- Track bill and SLOs before/after.

### Phase 3: Evaluate architectural changes

- Pilot scale-to-zero for suitable jobs.
- Review overly granular service boundaries.
- Evaluate physical consolidation for some DB instances.
- Compare PaaS against managed Kubernetes/VMs.
- Optimize east–west traffic and read models.
- Write ADRs, run load tests, and practice recovery drills.
- Decide based on total cost and business outcomes.

Do not make one massive cut and hope SLOs survive. Each change should have an owner, guardrails, a rollback plan, and a representative measurement window.

## 39. Sample ADR for a service-split decision

~~~markdown
# ADR: Should Catalog Search be split into a separate service?

## Context
- Catalog absorbs the majority of peak traffic
- The application currently has to scale monolithically
- Checkout has a strict SLO

## Options
1. Keep modular monolith and optimize caching
2. Split Catalog Search into a separate service
3. Use a managed search/index service

## Baseline
- Fixed infrastructure cost
- Peak compute, DB/network/telemetry cost
- CPU/RSS and p95/p99
- On-call, incidents, deployment frequency

## Trade-offs
- Higher cost floor when splitting
- Peak compute may drop via independent scaling
- API/data contracts and eventual consistency
- Clearer fault isolation and ownership

## Decision
- Complete after load testing and SLO/security review

## Verification
- Load test at baseline and peak
- Canary/rollback, node failure drill
- Invoice and cost/transaction
- No degradation to critical journey SLOs
~~~

An ADR should record why an option was chosen and why others were rejected, rather than just naming technologies. Review triggers should be explicit: traffic shifts, team growth, new SLOs, or cost floor exceeding budget.

## 40. Common misconceptions

1. **"Containers are small, so many containers are free."** Every process has overhead and nodes still cost money.
2. **"Kubernetes shares nodes, so there is no per-service floor."** Replicas, requests, sidecars, and telemetry still consume resources.
3. **"Serverless = pay nothing when there are no requests."** DBs, networking, storage, registries, and warm instances can still carry charges.
4. **"Every service requires its own DB server."** Data ownership can be logically separated; physical isolation depends on risk.
5. **"Two replicas equal HA."** Same zone or a single-point-of-failure DB is not sufficient.
6. **"Lowering CPU requests cuts the bill immediately."** The cluster may still run the same number of nodes.
7. **"100% utilization is optimal."** Zero headroom can prolong incidents and rollouts.
8. **"Measuring only the cloud bill is enough."** On-call, outages, and lead time are costs too.
9. **"Turning off logs to save money is harmless."** You lose investigation and audit capability.
10. **"Microservices are always more expensive than a monolith."** Independent peak scaling and fault isolation can yield major savings.
11. **"Microservices always enable independent deployment."** Shared DBs/schemas can cause lockstep releases.
12. **"More services mean better architecture."** Boundaries should follow domains, not individual tables.
13. **"Lower cost means successful optimization."** Must check SLOs, security, and user impact.
14. **"Peak RPS is enough to size capacity."** Need concurrency, CPU/memory, data tier, and latency.
15. **"Minimum nodes from CPU is the number of nodes to buy."** RAM, topology, HA, and rollouts can increase it.
16. **"Consolidate all infrastructure to save money."** Certain components must remain separate for compliance or blast radius.

## 41. Practice exercises

**Exercise A — baseline calculation:** 18 Spring Boot services, 2 replicas per service, 0.3 vCPU/768 MiB per replica. Calculate Pods, CPU, and RAM requests. With nodes offering 3.5 vCPU/12 GiB allocatable, calculate lower bounds by CPU and RAM, and explain why this is not yet enough for production HA.

**Exercise B — shared ingress:** 15 services have dedicated LBs. At a hypothetical $20/LB/month, calculate the difference if using 1 shared LB. State when separate LBs remain necessary.

**Exercise C — database:** 12 services have separate schemas and separate DB instances. Design an approach using a shared physical DB while preserving logical permissions, quotas, migrations, and a re-split plan when overloaded.

**Exercise D — logs:** 25 services, 2 replicas/service, 0.7 GiB logs/day/replica. Calculate 30-day ingest; propose a sampling/retention policy that preserves incident evidence.

**Exercise E — JVM:** An idle process uses RSS=350 MiB, 30 services × 2 replicas. Calculate baseline RAM and propose metrics to measure before changing memory limits or trying native images.

**Exercise F — autoscaling:** HPA scales from 10 down to 2 replicas, yet node count does not drop. List causes involving fragmentation, min nodes, Pod constraints, PDBs, requests, and how to inspect them.

**Exercise G — unit economics:** Floor $5,000/month, variable cost $0.01/transaction, 50,000 successful transactions. Calculate unit cost. If transactions rise to 200,000 and the DB must be upgraded by $2,000, evaluate economies of scale.

**Exercise H — fault tolerance:** Reducing a service from 2 to 1 replica saves some compute. Determine how SLO/RTO, node failure, rollouts, and p99 might change; propose canary and rollback steps.

**Exercise I — shared cluster:** 12 teams want separate clusters. Compare a shared cluster with namespaces/RBAC/quotas against separate clusters by trust level. Balance security, blast radius, operations, and cost floor.

**Exercise J — service boundaries:** An app has 25 services, yet 80% of changes require releasing 7 services together. Propose how to evaluate bounded contexts and change coupling; when should some be merged into a modular monolith?

**Exercise K — capacity calculator:** Extend the Java class to include 30% headroom, DaemonSet overhead, and minimum zones. Write tests confirming lower-bound is not confused with actual scheduling.

**Exercise L — ADR:** Choose a capability such as Catalog, Payment, or Notification; write an ADR comparing monolith module, managed container, Kubernetes, VM, and FaaS across cost floor, peak traffic, SLOs, data, and TCO.

## 42. Decision checklist

1. **Describe the workload:** baseline, peak, burst, latency, job duration.
2. **State SLO/RTO/RPO** and mandatory isolation levels.
3. **Calculate min replicas** from serving requirements, not default templates.
4. **Measure JVM/sidecar overhead** and startup times.
5. **Calculate node requests/packing** with headroom, zones, and rollouts.
6. **Record fixed networking:** LB, NAT, IPs, private endpoints.
7. **Account for east–west traffic** and cross-zone/egress costs.
8. **List DB/broker/cache/search** along with backups/replication.
9. **Calculate log/metric/trace volume** and retention.
10. **Account for security/CI/CD** and management effort.
11. **Separate production/nonprod**, with TTLs for previews.
12. **Compare VM/Kubernetes/PaaS/serverless** against real workloads.
13. **Measure cost per successful outcome**, not just requests.
14. **Allocate shared infrastructure transparently** and avoid double-counting.
15. **Consider a modular monolith** as a control baseline.
16. **Check team ownership/change coupling** before adding a service.
17. **Preserve HA/privacy/backup guardrails**; never cut blindly.
18. **Write an ADR and PoC** covering cost, latency, error budget, and recovery drills.
19. **Configure cost anomaly alerts** and resource owners.
20. **Review architecture periodically** as volume or risk changes.

## 43. Key takeaways

- **Cost floor** is the minimum spend to keep an architecture operational, not just one container's CPU.
- **Many services duplicate overhead** across JVMs, HA replicas, networking, connection pools, telemetry, CI/CD, and on-call.
- **Kubernetes helps share nodes**, but bin packing, headroom, and topology determine actual node hours.
- **HA must be designed end-to-end across the critical journey**, covering apps, DBs, brokers, and networking.
- **Data ownership does not automatically mean a separate DB server**, but permissions, schemas, and isolation must still meet SLOs.
- **Serverless can lower the compute floor**, yet does not eliminate DB, networking, logging baselines, or cold-start trade-offs.
- **A modular monolith is a valid option** when service-splitting costs exceed independent release/scaling benefits.
- **Microservices can pay off at large scale** when domain-level scaling, fault isolation, and clear ownership are needed.
- **FinOps must be measured alongside reliability**: lower cost with degraded SLOs or recoverability is not a good optimization.
- **Rely on evidence rather than slogans:** measure workloads, build capacity models, compare TCO, and validate with load tests.

The minimum infrastructure cost is **the price of the independence and availability levels an architecture chooses**. A well-designed system pays that price only at boundaries that genuinely create product value, and backs its decisions with data on cost, performance, security, and stability during incidents.

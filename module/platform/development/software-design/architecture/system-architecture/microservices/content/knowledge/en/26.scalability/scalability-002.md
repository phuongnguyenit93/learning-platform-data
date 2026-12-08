# Scaling Services Independently by Load Demand in Microservices

## Learning Objectives

After this lesson, learners can explain why microservices allow each service to scale independently; distinguish adding resources to one instance from replicating multiple instances; identify scaling needs based on traffic, latency, resource utilization, and queues; apply conditions regarding statelessness, load balancing, databases, and concurrency; design autoscaling using Kubernetes HPA or event-driven mechanisms; and verify that adding replicas truly improves serving capacity, reliability, and cost.

This lesson focuses on **independent horizontal scaling** of each service based on its own load demand. The goal is not to increase pod count as high as possible, but to allocate capacity to the exact bottleneck along the overall business path.

## 1. Why Do Load Demands Differ Across Microservices?

An e-commerce system might consist of:

~~~text
                         Client / Mobile / Web
                                   |
                            API Gateway
                                   |
                 +-----------------+----------------+
                 |                 |                |
                 v                 v                v
          Catalog Service     Cart Service     Order Service
                 |                 |                |
                 v                 v                v
            Search DB          Cart Store      Order Database
                                   |                |
                                   |                +----> Event Broker
                                   |                         |
                                   |                   +-----+-----+
                                   |                   |           |
                                   |                   v           v
                                   |             Payment Service  Inventory Service
                                   |                   |           |
                                   +-------------------+-----------+
~~~

During peak hours, users browse product listings thousands of times per second, while only a small fraction proceed to place orders. Catalog/Search load is predominantly reads, Cart load involves short session operations, Order load involves validation and transactions, and Payment is constrained by external provider response times and quotas.

If all components lived inside a single monolith process, replicating the entire application could simultaneously scale parts that need no extra capacity. With independently deployed microservices, you can increase Catalog instances while keeping Payment instances unchanged. However, balance the number of operational components against real benefits: splitting services into many units only makes sense when business boundaries and data ownership are sufficiently clear.

### Capacity Allocation Examples

| Service | Load Characteristics | Stress Signals | Illustrative Decision |
| --- | --- | --- | --- |
| Catalog API | Heavy read queries, cacheable | Rising p95, high CPU, cache misses | Scale from 3 to 9 replicas, evaluate caching |
| Order API | Fewer requests but critical transactions | Connection waits, DB locks, timeouts | Only scale from 3 to 4 if DB has headroom |
| Payment adapter | Heavy wait time on external API | Rate limits/429, provider latency | Limit concurrency, queue, do not scale pods unboundedly |
| Inventory consumer | Asynchronous event processing | Rising consumer lag | Scale workers up to partition limit |
| Reporting worker | Hourly/daily batch | Large backlog in a time window | Scale by queue length or schedule |

These numbers are hypothetical examples to illustrate decision-making, not default recommended configurations. Each team must measure the load and capacity of its own service.

## 2. Distinguishing Vertical and Horizontal Scaling

**Vertical scaling (scale up)** increases CPU/RAM/I/O for a single instance. For example, raising one pod's resources from 500m CPU and 512 MiB RAM to 2 CPU and 2 GiB RAM. This is simple for applications that do not support multiple instances, but remains bounded by node size, single-process fault tolerance, and large-instance cost.

**Horizontal scaling (scale out)** creates additional instances of the same kind and distributes requests/work among them. For example, scaling Order API from 2 replicas to 6 replicas, each with equivalent resource configuration.

~~~text
Before:
                   Load Balancer
                         |
                     Order #1
                         |
                     Order DB

After:
                   Load Balancer
                  /      |      \
            Order #1  Order #2  Order #3
                  \      |      /
                       Order DB
~~~

Horizontal scaling brings flexibility and instance fault tolerance, but only works effectively when:
- Instances can serve equivalent work and do not depend on another instance's local memory.
- A mechanism exists to route requests or partition work.
- Downstream services (databases, caches, brokers, other APIs) still have sufficient capacity.
- Data and business side effects remain correct when multiple instances run concurrently.
- Adding/removing instances does not drop in-flight requests or work items.

**Independent scaling** means each service has its own replica policy, resource requests/limits, autoscaling signals, and budget. It does not mean services are completely independent in performance: they still generate load via calls and shared resources.

## 3. Identify the Bottleneck Before Replicating

Adding replicas only improves work that can execute in parallel. Distinguish at least four bottleneck types:

1. **CPU-bound:** Data compression, serialization, encryption, computation; CPU saturates and requests queue inside the process. Adding replicas can raise throughput if the cluster has CPU.
2. **Memory-bound:** Retaining too many objects, cache memory, heap, or large tasks; OOM errors, GC pauses, and high p99. Memory optimization and instance sizing are needed before or alongside scaling.
3. **I/O-bound:** Waiting on databases, Redis, object storage, or external APIs. CPU is low yet requests remain slow. Adding replicas can worsen downstream congestion.
4. **Contention/serialization-bound:** Locks, transactions, queue partitions, business keys, or resources only one worker can hold. Adding instances cannot bypass this sequential limit.

For example, Order API scales from 4 to 16 pods, yet all requests contend on a single write lock in the database. Total throughput may barely increase while connection counts and lock contention surge.

**Do not judge health by CPU alone.** A service constantly waiting on Payment API may have low CPU, high request p99, and an exhausted thread pool; CPU-based autoscaling will react poorly. Conversely, high CPU from low-priority batch work is not necessarily a reason to add replicas for a low-traffic API.

First question before scaling: *which part is hitting its limit, can that limit be parallelized, and where will pressure shift when replicas increase?*

## 4. Understanding Load, Throughput, Concurrency, and Latency

Key concepts to distinguish:

- **Arrival rate (λ):** requests or work items arriving per second.
- **Throughput:** requests/work items completed per second.
- **Latency:** time to complete a request, typically measured at p50, p95, and p99.
- **Concurrency:** requests/work items being processed simultaneously.
- **Utilization:** usage ratio of resources such as CPU, connection pools, worker threads.
- **Backlog:** work items that have arrived but not yet been processed.

By Little's Law, in a relatively stable system: **L = λ × W**, where L is the average number of work items in the system, λ is the arrival rate, and W is the time spent in the system.

For example, at 200 requests/second, if average response time is 0.2 seconds, there are on average about 40 requests in the system. If a DB bottleneck pushes response time to 2 seconds, concurrent requests can reach around 400 even with unchanged incoming traffic. This puts pressure on threads, connections, and memory.

### Initial Replica Estimate

Suppose load testing shows one Catalog replica steadily handles 40 requests/second **while still meeting latency and error SLOs**. Predicted peak is 200 requests/second. Minimum estimate:

~~~text
N = ceil(peak_requests_per_second / sustainable_rps_per_replica)
  = ceil(200 / 40)
  = 5 replicas
~~~

Five replicas is a starting calculation, excluding headroom for node failures, imbalance, bursts, rolling deploys, cache misses, or pod startup time. Higher headroom can be planned after measurement and testing.

Avoid applying linear scaling ratios mechanically. As resources or dependencies approach saturation, tail latency often rises rapidly, so SLO-compliant throughput can be significantly lower than maximum throughput measured at all costs.

## 5. Stateless Applications: A Key Condition for Horizontal Scaling

A stateless API does not require subsequent requests from the same user to return to the exact same pod as before. State must be stored where all instances can access it, such as a database, distributed cache, or tokens with proper security rules.

**Things that easily make an application instance-dependent:**
- HTTP sessions stored only in local RAM.
- Uploaded files stored on a single pod's local disk.
- A "processed requests" table kept in a local map.
- Jobs held in a non-durable in-memory queue.
- WebSocket connections tightly bound to an instance without proper routing/presence mechanisms.
- Local caches treated as the authoritative data source without invalidation mechanisms.

### Stateless Model for APIs

~~~text
                       Ingress / Service LB
                        /       |        \
                     Pod A    Pod B      Pod C
                        \       |        /
                       Shared DB / Redis / Object Store
~~~

Any pod can receive any valid request. With JWTs, check signatures, expiration, permissions, and revocation/key rotation mechanisms according to policy; do not assume JWTs automatically solve every session problem. Local caches can still serve as an optimization layer, but eventual consistency must be accepted or a synchronization/invalidation strategy must exist.

If an application requires sticky sessions, horizontal scaling can still work in some cases, though load balancing, failover, and scale-down become more complex. Identify such dependencies proactively.

## 6. Traffic Distribution and Readiness When Adding Replicas

When scaling Order API from 2 to 8 replicas, a load balancer or Kubernetes Service must distribute requests to healthy endpoints. However, **Pod Running does not mean ready to serve**.

Essential points:
1. **Readiness probe:** only add a pod to the traffic-receiving endpoints after the app has initialized and can perform core functions.
2. **Startup probe (when appropriate):** give slow-starting apps a chance to finish booting without liveness treating them as hung pods.
3. **Liveness probe:** detect processes needing restart; do not check a transiently failing dependency in a way that causes all pods to restart together.
4. **Graceful shutdown:** during scale-down, stop accepting new requests, finish in-flight requests within a bounded time, close resources, and release background work safely.
5. **Connection draining:** coordinate ingress/load balancer, termination grace period, and application logic to minimize severed requests.

Readiness should not require every external system to be healthy at all times; if a shared dependency suffers an incident and all replicas turn NotReady simultaneously, a larger outage can result. Probes must reflect whether the app itself can actually serve by design.

A new instance also needs **warm-up** time: creating connection pools, warming JIT/caches, loading schemas or secrets. Reactive scaling that triggers too late may still fail to handle short bursts.

## 7. Kubernetes Deployment and Resource Requests/Limits

Example Deployment definition for Catalog API:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: catalog
          image: registry.example.com/catalog-api:1.0.0
          ports:
            - containerPort: 8080
          resources:
            requests:
              cpu: "300m"
              memory: "512Mi"
            limits:
              cpu: "1000m"
              memory: "1Gi"
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            initialDelaySeconds: 5
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: 8080
            initialDelaySeconds: 20
            periodSeconds: 10
~~~

This YAML is illustrative only; readiness/liveness endpoints must be exposed by Spring Boot Actuator or the app per actual configuration. Avoid pointing to an unimplemented health URI.

**requests.cpu/memory** express resource requirements for the scheduler to place pods onto nodes. **limits.cpu** can cause container throttling when reaching the threshold, increasing latency even as demand grows. **limits.memory** can cause OOM kills if the process exceeds it. Choose values based on measurement, especially for JVM heap/off-heap usage.

When HPA manages replica count, do not rely on a manually declared replicas field that continuously overrides HPA decisions across apply/deploy cycles. Define which component owns the scale field in the GitOps/deployment workflow.

## 8. CPU-Based Horizontal Pod Autoscaler (HPA)

HPA is a controller that adjusts a workload's replica count based on metrics. An illustrative configuration:

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: catalog-api
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: catalog-api
  minReplicas: 3
  maxReplicas: 15
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 70
  behavior:
    scaleUp:
      stabilizationWindowSeconds: 0
      policies:
        - type: Pods
          value: 4
          periodSeconds: 60
        - type: Percent
          value: 100
          periodSeconds: 60
      selectPolicy: Max
    scaleDown:
      stabilizationWindowSeconds: 300
      policies:
        - type: Percent
          value: 20
          periodSeconds: 60
~~~

Here HPA aims to maintain **average CPU around 70% of the container's CPU request**, not 70% of CPU limit or 70% of total node CPU. For example, with a 300m CPU request, the target threshold corresponds to roughly 210m average CPU usage per pod under this measurement method.

HPA estimates desired replicas proportionally from current metric versus target metric, accounting for tolerance, pod states, missing metrics, and stabilization policies. Under a simplified assumption:

~~~text
desired_replicas ≈ ceil(current_replicas × current_metric / target_metric)
~~~

If there are 4 replicas, average CPU is 84% of request, and target is 70%, the ideal formula gives ceil(4 × 84/70) = 5 replicas. Actual controller output also depends on metric collection intervals, readiness, policies, min/max bounds, and workload state.

### Conditions for CPU HPA to Work Meaningfully

- Set sensible CPU requests on containers; CPU utilization metrics are based on requests.
- Have a metrics pipeline, such as metrics-server for Kubernetes resource metrics.
- Suppress continuous up/down oscillation with stabilization windows and scaling policies.
- Do not set maxReplicas beyond the actual capacity of databases and dependencies.
- Test under realistic load to confirm whether CPU correlates with the SLOs you need to protect.
- Have sufficient node capacity or Cluster Autoscaler/node provisioning; otherwise, new pods stay Pending.

CPU HPA suits many CPU-bound APIs, but is not suitable as the sole signal for all workloads.

## 9. Choosing Service-Specific Metrics

Independent scaling should match **the nature of the work**.

| Service | Candidate Metrics | Reason |
| --- | --- | --- |
| Catalog API | CPU, request rate per replica, p95 latency | Read-heavy requests; need to detect pressure during cache misses |
| Image processing | Pending tasks, CPU, time per task | CPU-intensive or batch processing work |
| Checkout/Order API | RPS, in-flight requests, p95 latency, DB wait | Low CPU does not rule out connection/transaction bottlenecks |
| Kafka consumer | Consumer lag, processing rate, message age | Load appears at the broker, not HTTP RPS |
| Email/notification worker | Queue length, message age, provider quota | Must drain backlog while staying within external limits |
| Payment adapter | In-flight calls, timeouts/429, and quota | Avoid increasing traffic when provider is already at its limit |

**p95 latency** is an important quality signal, but using it directly as a scaling trigger requires care: if latency rises due to databases, locks, or providers, adding replicas can make things worse. Combine latency with metrics showing that replicas are the scarce resource (CPU, concurrency, request queues).

For custom or external metrics, HPA needs an adapter exposing metrics with the right namespace/labels and metadata for the controller. A service cannot scale safely if metrics update slowly or lag significantly relative to instance startup time.

### Example of Concurrency-Based Targeting

Suppose one instance can steadily handle up to 50 concurrent requests while meeting p95 latency. If the entire service has 250 concurrent requests:

~~~text
desired_replicas ≈ ceil(250 / 50) = 5
~~~

However, 50 is not a number you can simply copy from `maxThreads`. It must be validated via load tests tracking actual CPU, heap, DB connections, timeouts, and error rates. If requests are stuck on an external system, adding replicas only increases waiting calls.

## 10. Scaling on Queues and Events

A message-consuming microservice must scale by arrival rate and processing rate, not CPU alone.

~~~text
Order Service
      |
      v
 Message Broker --------- backlog = 18,000 events
      |
  +---+----+---------+
  |        |         |
Worker A Worker B  Worker C
      |
Inventory Database
~~~

If the broker receives 1,000 events/second while total workers only process 700 events/second, the backlog grows by 300 events/second. In 10 minutes, another 180,000 events can accumulate. Adding workers only helps when the broker allows work distribution and the database can handle the new update rate.

**Metrics to consider together:**
- Queue depth and oldest message age.
- Arrival rate and processing/ack rate.
- Consumer lag per partition and consumer group.
- Retry/dead-letter rates.
- Per-message processing latency, resource utilization, and database health.

KEDA can integrate with Kubernetes to scale workloads on queue length, Kafka lag, or other event-driven triggers. Configure appropriate scalers, authentication, thresholds, and min/max bounds. For high-availability workloads, consider `minReplicaCount` greater than 0 to avoid cold starts; scale-to-zero must fit the job type and trigger mechanism.

### Partition Limits

Kafka distributes partitions within a consumer group. If a topic has 8 partitions, 20 consumers in the same group do not mean 20 consumers process data in parallel: at most 8 consumers can be assigned active partitions at one time for that topic, depending on assignment and subscription patterns.

To increase throughput, you may need more partitions, per-message optimization, or less synchronous work inside the consumer. However, adding partitions can alter key-based ordering properties, data distribution, and consumer behavior, so business contracts must be evaluated.

### Backlog Autoscaling Requires Target Deadlines

Suppose 60,000 extra messages must be cleared in 5 minutes, one worker safely processes 50 messages/second, and new incoming traffic is temporarily ignored:

~~~text
Extra processing rate needed = 60,000 / 300 = 200 messages/second
Theoretical workers          = ceil(200 / 50) = 4
~~~

If another 100 new messages/second arrive concurrently, total required capacity must include new traffic. The formula above also omits rebalancing, startup time, retries, and downstream limits; add headroom during testing.

## 11. Databases Can Become the Limit When Scaling APIs

Databases are often the bottleneck preventing API replication from yielding more throughput.

Suppose each Order pod holds up to 20 PostgreSQL connections, and scales from 4 to 20 pods:

~~~text
4 pods  × 20 connections = 80 potential connections
20 pods × 20 connections = 400 potential connections
~~~

If the database only has enough resources to handle a few dozen to a hundred active connections effectively, 400 connections do not speed things up; they can increase context switching, memory usage, lock contention, and timeouts.

Solutions depend on root cause:
- Measure connection pool waits, active connections, query latency, lock waits, and database CPU/IO.
- Calculate total max connections across replicas and services sharing the DB.
- Optimize queries, indexes, transactions, and pagination before adding pods.
- Use connection pooling/proxies like PgBouncer when compatible with transaction/session semantics.
- For read-heavy flows, consider caching, read replicas, or CQRS/read models if the problem permits the corresponding consistency.
- For heavy writes, consider batching, partitioning, or proper business data boundaries; do not promise that adding read replicas improves write throughput.
- When the DB hits its limit, throttle request intake or cap concurrent tasks instead of continuing to add workers.

**Database per service** is a data-ownership principle, not a guarantee that every service gets an infinitely capable database. Infrastructure may be shared, but physical limits and separate quotas must be measured.

## 12. Cascading Effects Across Call Chains

Suppose every Checkout request calls Pricing once, Inventory once, and Payment once. Scaling Checkout 10x without considering downstream services can suddenly spike total requests hitting them.

~~~text
Checkout (2 -> 12 replicas)
          |
     +----+-----+
     |          |
     v          v
Inventory     Payment provider
(stays 2 pods) (quota 100 req/s)
~~~

If Checkout throughput actually rises, load on dependencies increases as well. The system may shift from a Checkout CPU bottleneck to an Inventory DB bottleneck or Payment rate limit; end-to-end p99 does not improve.

Include:
1. **Bounded timeouts** aligned with the end-to-end request latency budget.
2. **Bounded concurrency/bulkheads** to limit simultaneous calls to dependencies.
3. **Backpressure/bounded queues** so the system responds predictably when incoming load exceeds processing capacity.
4. **Rate limiting** by tenant, caller, or actual provider limits.
5. **Retries with backoff, jitter, and caps**, especially on HTTP 429/503; avoid retry storms.
6. **Circuit breakers/fallbacks** when business-appropriate, not to mask data bugs that need fixing.
7. **Idempotency** for write/payment operations since timeouts and retries can cause a request to be reprocessed.

Autoscaling and dependency protection complement each other. A system cannot be made safe merely by increasing `maxReplicas`.

## 13. Choose Scaling Per Service, Not One Global Formula

Policies can be defined per deployment:

| Workload | minReplicas | maxReplicas | Primary Trigger | Constraints |
| --- | ---: | ---: | --- | --- |
| Catalog API | 3 | 15 | CPU/RPS | Cache and search backend capacity remaining |
| Order API | 3 | 8 | Calibrated concurrency or CPU | Connection pool and transactions |
| Payment adapter | 2 | 4 | Queue lag combined with quota | Provider enforces fixed rate limit |
| Inventory worker | 2 | 12 | Kafka lag | Partition count, DB write capacity |
| Reporting worker | 0 or 1 | 10 | Pending work/queue depth | Idempotent tasks and cold start time |

This table is illustrative, not proven operational values. Sometimes `minReplicas=1` suffices for experimental apps; for services requiring high availability, `minReplicas≥2` or higher depends on failure domains, pod distribution, and SLOs.

For each service, operational documentation should state:
- SLOs for latency, success rate, processing capacity, or backlog completion time.
- Scale-up/down conditions, min/max, and resource requests/limits.
- Limits on connections, worker threads, in-flight requests, and dependency rates.
- Startup/cold start time and expected burst response.
- Who owns alerts and can intervene manually.
- Cost and consequences when scaled to maximum.

A good policy must be evaluated by its business impact, not just whether HPA creates more pods.

## 14. Autoscaling Up and Down Must Avoid Oscillation

If metrics fluctuate around thresholds, the autoscaler may continuously create and delete pods (**thrashing**). This wastes resources and increases connection churn, cache warm-ups, and GC/JIT overhead.

Mitigations:
- Measure metrics over suitable windows to filter transient noise while still catching meaningful bursts.
- Use a stabilization window for scale-down to avoid dropping replicas immediately after a few seconds of lower load.
- Allow faster scale-up than scale-down in systems needing quick responses to load surges.
- Choose reasonable step sizes to avoid spawning excessive pods in one cycle.
- Reserve `minReplicas` at an acceptable baseline load level.
- Combine predictive/scheduled scaling when periodic peaks are known, then adjust using live metrics.

**Reaction delay** is inherent to autoscaling: metrics must be collected, the controller decides, the scheduler places pods, images pull, the JVM boots, and readiness passes. Thus, a 10-second spike may end before new pods become Ready. Mitigate risk with headroom, caching, queues/buffers, rate limiting, or controlled pre-scaling.

## 15. Horizontal Scaling and Availability

Adding replicas reduces reliance on a single instance, but only when they do not share a single failure domain.

For example, 6 replicas on the same node do not protect against node failure. For critical applications, consider pod anti-affinity or topology spread constraints to distribute across nodes/zones, paired with spare capacity for recovery.

**PodDisruptionBudget (PDB)** can limit voluntary simultaneous replica disruptions during eviction-supported operations such as node maintenance. PDB does not prevent all outages: sudden node failures, shared application bugs, DB failures, misconfigurations, or resource-starved pods can still cause downtime.

Also consider:
- Replicas may all depend on a single database or Redis instance; replicating the API does not create HA for those dependencies.
- Misconfigured liveness/readiness probes can remove all replicas from the load balancer.
- Rolling updates must maintain minimum capacity; `maxSurge`/`maxUnavailable` must balance load-handling capacity and cluster resources.
- Scale-down must respect in-flight requests, consumer partition rebalances, and uncommitted tasks.
- A stateless API can scale down safely, but event-processing workers must finish or hand off work in a controlled manner.

Independent scaling provides operational leverage; reliability requires designing corresponding failure domains and dependencies.

## 16. Scaling Workers Without Duplicating Business Side Effects

For stateless HTTP GETs, adding replicas is relatively straightforward. For event workers, cron jobs, payments, or data writes, adding instances requires concurrency and idempotency controls.

For example, Inventory Service has 8 workers receiving `OrderCreated` events. The broker may redeliver the same message after errors or retries. If each worker only checks "already processed?" via SELECT, two workers can still pass the check simultaneously before writing.

Use an event/operation identifier and a unique constraint:

~~~sql
CREATE TABLE processed_event (
    event_id UUID PRIMARY KEY,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
~~~

Within **the same transaction** as the inventory update, the worker attempts to insert `event_id`; if the UNIQUE constraint indicates the event was already processed, do not apply a second side effect. The concrete implementation must ensure the `processed_event` insert and inventory change share an atomic transaction boundary; if calling an external system, corresponding idempotency is needed at the receiving end.

With cron jobs embedded inside every API pod, scaling from 2 to 10 replicas can trigger the same schedule 10 times. Move schedulers to a separate deployment, use a distributed lock/job store, or use orchestration like Kubernetes CronJob/Quartz as needed. Even with locks, design retries/leases and idempotency because processes can crash or locks can expire.

A business-processing service can scale replicas independently of partition counts or concurrent processing keys, but every conflicting data unit must have clear serialization rules or contention controls.

## 17. Scaling Data and Caches

When a service is replicated, changes in caching and data access paths can easily create unexpected effects.

### Local Cache per Pod

If Catalog has 3 pods with local caches, each pod holds a portion of hot data. Scaling to 15 pods increases the number of caches needing warm-up; initial requests can hit the database simultaneously (**cache stampede**). Control TTLs, selectively pre-warm caches, apply request coalescing, and limit fallback queries.

### Distributed Cache

Shared Redis/cache reduces data duplication across instances, but becomes a shared dependency. Measure hit ratios, memory evictions, latency, network usage, and connection limits. Caches do not replace authoritative databases for operations requiring strong transactional guarantees.

### Read Replicas and Partitioning

For read-heavy services, read replicas can distribute queries, though they typically have replication lag. A request reading from a replica immediately after writing may see stale values; choose an appropriate consistency level. Partitioning/sharding splits data by key, but increases query complexity and cross-shard transactions.

### Do Not Scale Past Data Limits

Each replica can add threads and connection pools; a successful application-tier scaling strategy still fails if storage, indexes, I/O, or transaction serialization saturate. Monitor metrics across tiers to see where new bottlenecks appear.

## 18. Real-World Scenario: A Promotion Causes a Catalog Traffic Spike

Suppose during a flash sale:
- Catalog receives 1,200 requests/second, 4x normal.
- Cart receives 250 requests/second, 2x normal.
- Order receives 80 requests/second, 1.5x normal.
- Payment is capped at 100 transactions/second at the provider.
- Inventory receives events that may spike and create a backlog.

**Step 1 — Measure current limits.** Load tests show one Catalog replica steadily serves 100 requests/second at target p95 with a warm cache. 1,200 requests/second needs at least 12 replicas under ideal math, and likely greater headroom depending on bursts. Re-measure with cold caches.

**Step 2 — Scale Catalog independently.** Configure HPA using calibrated CPU/RPS, raising `maxReplicas` within what nodes and the search backend can sustain. Ensure pods have readiness, warm-up, and traffic distribution.

**Step 3 — Keep Cart and Order appropriately sized.** Do not scale them by Catalog's multiplier since actual load differs. If Order hits a connection pool bottleneck, optimize transactions and pooling before adding pods. Track p95 and error rates per service.

**Step 4 — Protect Payment.** Instead of trying to scale Payment past external quotas, use concurrency limits, controlled retries, idempotency keys, and suitable queues. If the business allows async handling, report payment-processing status rather than holding requests indefinitely.

**Step 5 — Scale Inventory by lag.** Add workers as backlog grows, bounded by Kafka partition count and database write capacity; simultaneously verify duplicate events do not deduct inventory twice.

**Step 6 — Observe end-to-end.** Scaling Catalog replicas may reduce Catalog p95 while checkout remains slow due to Inventory/Payment. End-to-end SLOs determine whether the overall outcome is good.

### Illustrative Operational Plan Table

| Service | Initial State | During Flash Sale | Scale-Stop Condition |
| --- | --- | --- | --- |
| Catalog | 4 replicas | 12–16 replicas | Search DB/cache out of headroom |
| Cart | 3 replicas | 5–6 replicas | Redis/DB latency or CPU |
| Order | 3 replicas | 4–5 replicas | Lock/connection saturation |
| Payment | 2 replicas | 2–4 replicas | Provider rate limit |
| Inventory worker | 3 workers | 6–8 workers | Kafka partitions and DB write throughput |

This illustrates planning methodology, not an exact prediction of outcomes. Actual values must be derived from load tests, production observations, and SLOs.

## 19. Load Testing to Prove Scaling Actually Helps

Before concluding a service can scale horizontally, run load tests across several load profiles:

1. **Baseline:** normal load over sufficient duration, recording throughput, p95/p99, CPU, memory, and dependency latency.
2. **Step load:** increase load in steps to see if throughput scales linearly or plateaus into saturation.
3. **Ramp:** increase gradually to observe autoscaler behavior.
4. **Spike:** surge abruptly to evaluate headroom, cold starts, and rate limiting.
5. **Soak:** sustained high load to expose memory leaks, connection leaks, and accumulating backlogs.
6. **Failure test:** lose a node/pod or slow a dependency to see whether SLOs and data remain protected.
7. **Scale-down:** drop load; observe pod termination, in-flight requests, and worker states.

Use a load generator with controlled arrival rates and track **successful** requests; total sent requests or running pod counts alone do not reflect actual capacity.

Compare configurations of N=2, 4, 8, 12 replicas with identical workloads and dependency capacities. If throughput does not rise proportionally, locate bottlenecks in databases, brokers, networks, locks, CPU throttling, or the load generator before adding more replicas.

### Verification Metrics

- **Successful throughput:** requests/second or messages/second completed correctly.
- **Latency p50/p95/p99:** slow tails typically reflect saturation and queueing.
- **Error rate:** HTTP 5xx, timeouts, 429s, retry exhaustion.
- **CPU/memory/GC:** per pod and service total.
- **Saturation:** thread/connection pools, executor queues, DB locks, and I/O.
- **Queue lag:** backlog and completion time.
- **Autoscaler behavior:** desired/current/ready replicas, pending pods, scaling events, and time to Ready.
- **Cost:** reserved CPU/RAM, node-hours, cache/DB/egress, and cost per successful request.

A test showing 12 replicas handle more requests than 4 replicas under ideal conditions is not enough to declare the whole system safe. Also inspect errors and correctness across retries, deployments, and scale-down.

## 20. Operating Autoscaling via CI/CD

Each service should have its own configuration and release pipeline, while still managing shared constraints.

- **Capacity budget:** define min/max replicas within node, database, and quota limits.
- **SLO guardrails:** evaluate latency, errors, and backlog before/after adjusting HPA.
- **Canary/rolling deployments:** a new version may use different CPU/RAM than the old one; old metrics do not guarantee scaling thresholds remain appropriate.
- **Resource requests:** keep accurate enough for scheduler placement; avoid oversized requests leaving pods Pending.
- **Cluster capacity:** if pod demand exceeds node capacity, plan node scaling or load limiting/shedding.
- **Emergency manual overrides:** record who adjusted replicas or HPA, why, and when to revert to normal policy.
- **Cost visibility:** track costs by service and feature group to avoid autoscaling driving up cost without improving SLOs.
- **Change tracking:** record Deployment, HPA, config, and rollout versions to investigate latency shifts.

A release that lowers CPU per request may allow running fewer replicas. Conversely, a change increasing cache misses may trigger unusual autoscaling. Correlate metrics with release versions to find causes.

## 21. Common Mistakes

**Scaling every service to the same replica count.** Each component has its own traffic and bottlenecks; uniform scaling wastes resources and may not resolve the bottleneck.

**Looking only at CPU.** I/O-bound services can have low CPU while p99 spikes and pools exhaust. Choose metrics based on actual work.

**Adding pods when the DB is congested.** More replicas generate more queries/connections, potentially making the DB slower. Optimize or throttle load sources instead.

**Setting huge HPA maxReplicas just in case.** Without matching nodes, databases, or quotas, a high limit just shifts failures to another tier.

**Storing sessions or authoritative data in one pod's RAM.** Load balancing and scale-down break continuity. Design shared state stores or appropriate session models.

**Assuming timed-out requests never executed.** Retries in distributed systems can duplicate effects. Use idempotency for write operations.

**Scaling Kafka workers past partition count and expecting throughput to keep rising.** Effective concurrency depends on partitions, message keys, and downstream services.

**No readiness/cold-start plan.** Newly created pods receive traffic too early, or by the time they warm up, the burst is already over.

**Scale-down cutting off work mid-flight.** Require graceful shutdown, checkpointing, and message handoff/requeue policies.

**Evaluating solely by replica count.** True KPIs are successful throughput, latency, error rate, backlog, data correctness, and cost.

**Uncontrolled concurrency growth.** Even with more replicas, total concurrency can exceed DB or provider limits; bound it appropriately.

## 22. Implementation Checklist

- [ ] Service has clear deployment boundaries and processing responsibilities.
- [ ] Primary workload type identified: CPU, I/O, memory, queue, or contention.
- [ ] Service-level SLOs and cross-service business SLOs defined.
- [ ] Sustainable throughput per replica known under controlled load.
- [ ] Replicas can serve requests independently; sessions and authoritative data are not locked to a single pod.
- [ ] Readiness, startup/graceful shutdown, and in-flight request handling in place.
- [ ] Requests/limits measured, with monitoring for CPU throttling and OOMs.
- [ ] Min/max replicas match baseline load, bursts, and node provisioning capacity.
- [ ] Autoscaling metrics correlate with real limits, with scale-down stabilization.
- [ ] Budgets calculated for database connections, broker partitions, caches, and external API quotas.
- [ ] Timeouts, rate limiting, backpressure, and bounded concurrency around sensitive dependencies.
- [ ] Workers/jobs guarantee safe retries and deduplication when scaled horizontally.
- [ ] Tested baseline, ramp, spike, soak, scale-down, and instance/node failures.
- [ ] Dashboards/alerts cover latency, errors, saturation, backlog, replicas, and cost.
- [ ] Scaling outcomes judged by SLOs and successful throughput, not pod count alone.

## 23. Practical Exercise

Consider a system with Gateway, Catalog, Cart, Order, Payment, Inventory Consumer, and PostgreSQL. Normally Catalog receives 150 requests/second, Order 40 requests/second, and Inventory processes 200 events/second. During a flash sale, Catalog hits 900 requests/second, Order 90 requests/second, Inventory has a 40,000-event backlog, and Payment Provider limits throughput to 100 transactions/second.

One Catalog replica sustainably serves 75 requests/second under SLO. An Inventory worker processes 40 events/second and the topic has 8 partitions. Order's database experiences rising lock wait when active connections exceed an observed threshold.

Design:
1. Minimum Catalog replicas based on ideal throughput and headroom requiring testing.
2. Suitable HPA metrics for Catalog; min/max and behavior to prevent thrashing.
3. Inventory scaling limits, and how to compute backlog drain time with ongoing new traffic.
4. Why Payment cannot scale infinitely even with more replicas.
5. How to keep Order stable when PostgreSQL is the bottleneck.
6. Metrics and load tests proving changes actually improve p95 and successful throughput.

Also explain what happens if nodes lack CPU to schedule new pods, if 8 Kafka consumers already occupy all partitions, and if the gateway still routes requests to unready pods. These scenarios help distinguish *wanting* to scale from effective scalability in real deployment environments.

## Conclusion

Replicating services independently based on load demand is a major operational advantage of microservices: whichever part bears heavy load can receive added capacity without forcing other services to scale at the same ratio. To realize this benefit, you must know the real bottleneck, keep applications sufficiently stateless, distribute traffic safely, choose autoscaling metrics and limits tailored to each workload, and account for databases, brokers, external APIs, and duplicate handling. Only when successful throughput and SLOs improve at an acceptable cost does adding replicas deliver real value.

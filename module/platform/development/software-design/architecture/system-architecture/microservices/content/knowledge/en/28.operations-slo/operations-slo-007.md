# Capacity Planning and Resource Demand Forecasting in Microservices

## Learning Objectives

After this lesson, learners can explain **capacity planning** and **demand forecasting** in microservices systems; translate business requirements and SLOs into CPU, RAM, I/O, connection, replica, and queue-processing capacity; identify bottlenecks in services and dependencies; forecast across peak hours, growth, special events, and failure scenarios; design appropriate headroom and autoscaling; execute load tests, track forecast error, and adjust resource budgets.

The central idea is: **system capacity must be proven by successful throughput at acceptable SLOs, rather than pod counts or idle CPU percentages alone**. Capacity management also covers surviving the loss of a node, zone, or degraded dependency.

## 1. What Is Capacity Planning?

**Capacity** is the volume of work a system can handle within specific constraints: latency, error rate, correctness, cost, and redundancy. Capacity planning is the process of measuring current state, forecasting load, identifying limits, and provisioning enough resources to meet that load.

**Demand** is the workload arriving at the system: requests, transactions, events, jobs, concurrent users, bytes stored, or compute tasks. Demand forecasting estimates demand over time and across scenarios rather than relying on a single average.

For example, an e-commerce site carries vastly different load shapes:

~~~text
                         Users
                           |
                      API Gateway
                           |
           +---------------+------------------+
           |               |                  |
           v               v                  v
     Catalog API       Order API        Account API
    read products     create orders    auth / profiles
           |               |
           v               +----------> Payment Provider
      Search / DB           |
                           v
                     Order Database
                           |
                           v
                        Message Broker
                        /            \
                       v              v
                Inventory Worker   Email Worker
~~~

A flash sale might spike Catalog 10× while Order volume grows only 3×. Scaling every service by the same factor wastes resources without necessarily curing bottlenecks. Microservices allow planning **each service to its own workload profile**, while still tracking the capacity of shared dependencies.

### Three Mandatory Questions

1. **When will demand arrive and in what shape?** Steady monthly growth, diurnal peaks, multi-second bursts, nightly batches, or scheduled promotions?
2. **Where are current capacity and real bottlenecks?** Pod CPU, connection pools, database IOPS, locks, Kafka partitions, Redis memory, networking, external rate limits?
3. **If one component fails, does the rest still hold enough capacity?** Losing a zone, an ongoing rolling deploy, cold caches, or mass retries can drastically alter capacity needs.

A plan stating only "10 replicas" without SLOs, load profiles, and supporting tests is incomplete.

## 2. Distinguishing Capacity, Utilization, Saturation, and Demand

| Term | Meaning | Example |
| --- | --- | --- |
| Demand | Work sent to the system | 1,200 HTTP requests/second |
| Throughput | Work actually completed | 1,000 successful requests/second |
| Capacity | Sustainable throughput within SLO constraints | 1,100 requests/second with p95 under 200 ms |
| Utilization | Share of resource consumed | Average CPU 68% of allocated requests |
| Saturation | Signs of queueing and resource contention | Rising DB pool waits, growing thread queues |
| Headroom | Unused capacity reserved for bursts/failures | Ability to handle 25% above forecast load |
| Backlog | Work still waiting | 40,000 messages in queue |
| Latency | Time to complete | p95 HTTP = 180 ms |
| Error rate | Fraction of requests failing to complete properly | 0.2% failed requests |

**Low utilization does not prove abundant capacity.** A Payment Service at 15% CPU waiting on a payment provider capped at 100 transactions/second may already be at its business ceiling. An Order Service at 40% CPU with hundreds of milliseconds of database connection-pool waits can also miss its SLO.

Conversely, 85% average CPU is not automatically a failure. If a workload is CPU-bound, stable, and latency/errors stay inside SLOs, high utilization may be acceptable; just evaluate burst responsiveness and replica-loss impact.

### Capacity Always Carries Measurement Conditions

Saying "one pod handles 300 RPS" lacks meaning without stating request mix, payload size, cache hit rate, DB connections, error rate, app version, hardware, and latency target. A benchmark statement should read:

> Under workload W, release V, config C, and dependencies D, one replica sustainably serves X requests/second for T minutes with p95 below limit L, error rate below E, and zero accumulating backlog.

Only when test conditions resemble production are those numbers useful for capacity planning.

## 3. Start from SLOs and Business Journeys

A **Service Level Indicator (SLI)** measures user experience or service output, such as HTTP success ratio, p95/p99 latency, accurately created orders, or batch completion time.

A **Service Level Objective (SLO)** sets the desired threshold for an SLI over a time window. Examples:
- 99.9% of valid Catalog read requests succeed over a 30-day window.
- Peak-hour product-query p95 stays below 200 ms under an agreed measurement definition.
- 99% of eligible payment events complete within 60 seconds.
- Day D's reconciliation report finishes before 05:00 on Day D+1.

These examples illustrate targets; each product must lock in real targets from business expectations.

Capacity planning must protect **critical journey SLOs**, not only isolated service SLOs. If Checkout traverses Inventory, Payment, and Order, spare CPU on Order will not save customers when Payment is overloaded.

~~~text
Checkout SLO
    |
    +--> Gateway latency
    +--> Order API latency
    +--> Inventory reservation latency
    +--> Payment latency / quota
    +--> DB commit / consistency
~~~

Depending on the flow, a request fails if any mandatory component fails. Allocate latency budgets per hop, set timeouts aligned with the end-to-end budget, and reserve capacity on key dependencies.

An **error budget** is the allowable failure to meet an SLO over a window. It guides operational risk and reliability priorities, not an excuse to run systems right against saturation cliffs. Insufficient capacity causes sudden error spikes, retry storms, and nonlinear degradation.

## 4. Measure Baseline Load Before Forecasting

Good forecasts start from existing telemetry. Collect metrics sliced by time, deployment version, tenant, region, and endpoint or job class; never rely solely on aggregate traffic.

**For HTTP/APIs:**
- Request rate by route/route group, method, and outcome code.
- p50, p95, p99 latency; timeout and HTTP 429/5xx ratios.
- In-flight requests, executor queue depth, busy thread counts.
- Request/response sizes, payload types, cache hit/miss ratios.
- CPU usage, CPU throttling, memory working set, heap, and GC pauses.
- Connection pool active/idle/pending counts and DB query latency.
- Retry ratios and downstream calls per business transaction.

**For workers, brokers, and jobs:**
- Messages/second arriving, succeeded, retried, and dead-lettered.
- Consumer lag, oldest message age, queue depth.
- Processing time per message and safe concurrency.
- Partition counts, active consumers, and rebalance frequency.
- Job runtimes, success rates, missed schedules, and per-period volumes.

**For storage and dependencies:**
- Query/transaction rates, DB CPU/I/O, lock waits, WAL, and replication lag.
- Total connections summed across all pods versus active processing connections.
- Redis hit ratio, memory, evictions, and network.
- Data volume, index growth, backup sizes, and restore speed.
- External API limits: requests/second, concurrency, daily quotas, rate limits.

Telemetry must span weekdays, weekends, month-ends, accounting closes, campaigns, peak hours, and past incidents. A low daily average can hide a 5-minute spike that triggers an outage.

### Choosing Meaningful Time Windows

Suppose daily traffic totals 8.64 million requests:

~~~text
Daily average = 8,640,000 / 86,400 = 100 RPS
~~~

Yet between 20:00 and 20:15 load may reach 1,200 RPS. Sizing for the 100 RPS mean under-provisions critical peaks by over tenfold. Examine both:
- Short-window peaks, e.g., 1-minute/5-minute, to size for bursts.
- Sustained peaks over 15–60 minutes, to size sustainable capacity.
- Request distribution across heavy and light endpoints.
- Whether peaks across different services coincide.
- Early batch hours after a scheduler disruption.

Never extrapolate accurately from p99 on sparse samples; inspect sample counts, windows, and how histograms/metrics aggregate.

## 5. Translating Business Load into Technical Load

One user transaction rarely equals one internal request.

Suppose a normal checkout generates:
- 1 request to Gateway.
- 1 request to Order API.
- 2 synchronous calls to Inventory/Pricing.
- 1 call to Payment.
- 1 DB transaction write and 3 events for downstream consumers.

At 200 checkouts/second, downstream workload reaches hundreds or thousands of operations/second—before counting cache misses, retries, DLQs, or auxiliary tasks.

Use a **fan-out factor** to describe work spawned by one transaction:

~~~text
External checkout rate        = 200 transactions/s
Calls to inventory / checkout = 1
Inventory request demand      = 200 requests/s
Events per checkout           = 3
Event production              = 600 events/s
~~~

If 5% of transactions time out and trigger one retry, load grows beyond raw input. Never apply a blanket retry multiplier across every service since policies and attempt caps vary; measure attempt rates at each boundary.

### Little's Law and Concurrency

In a relatively stable system, Little's Law states:

~~~text
L = λ × W

L = average number of concurrent items in the system
λ = average arrival / departure throughput in steady state
W = average time an item spends in the system
~~~

For example, an API serving 500 requests/second with an average 0.2-second duration holds roughly 100 in-flight requests. If a slow dependency pushes duration to 2 seconds while arrivals continue, concurrency climbs toward 1,000, straining threads, pools, and memory.

This formula connects rate to concurrency. It does **not** mean enlarging a thread pool to 1,000 cures a bottleneck: if the DB only processes 300 transactions/second, waiting requests simply pile up.

## 6. Find Bottlenecks Before Adding Replicas

A processing pipeline can only scale up to what its mandatory resources allow.

~~~text
Client -> Gateway -> Order API -> Database
                              -> Payment Provider
                              -> Broker / Consumer
~~~

Adding pods can simply shift the bottleneck from Order API CPU to the DB or Payment. Analyze per layer:

| Layer | Common Bottleneck | Symptoms | Remediation Direction |
| --- | --- | --- | --- |
| Gateway | Connections, rate limits, network | Timeouts, edge 429/5xx | Optimize routing, connections, quotas, edge capacity |
| CPU-bound service | CPU / GC | High CPU, growing request queues | Profiling, code optimization, add replicas if CPU headroom exists |
| I/O-bound service | Waiting on DB/external APIs | Low CPU, high p95, pool waits | Optimize dependencies, timeouts, bounded concurrency |
| PostgreSQL/MySQL | Queries, locks, IOPS, connections | Lock waits, slow queries, replica lag | Indexes, query plans, transactions, pooling, data scaling |
| Redis/cache | Evictions / hot keys / network | Falling hit ratio, rising latency | Tune TTLs, keys, memory, fallback |
| Kafka consumer | Partitions and processing | Growing lag, some idle consumers | Optimize handlers, add partitions/workers checking ordering |
| Object storage/network | Bandwidth, request quotas | Throughput plateaus, timeouts | Batching, CDN, quota-bounded parallelism |
| Payment provider | Partner rate limits | 429s, rejected requests | Queueing, throttling, contractual quota bump, idempotency |

**Bottleneck principle:** end-to-end capacity is capped by the slowest mandatory component and its effective throughput. With parallel branches, math gets subtler, yet scaling a non-bottleneck component rarely raises end-to-end throughput.

### Database Connection Example

One Order pod has a max pool of 20 connections. Scaling from 5 to 20 pods yields:

~~~text
5 × 20  = 100 potential connections
20 × 20 = 400 potential connections
~~~

If the DB handles around 150 connections comfortably under real load, scaling to 20 pods adds memory overhead, lock contention, and context switching. When sizing replicas, sum pool caps across **every service and job** sharing the DB, including rolling deployments where pod counts temporarily surge.

## 7. Sizing Replicas via Sustainable Load Tests

Linear math is a starting point, not a final guarantee. Suppose load tests on Catalog API show one replica sustainably serves 150 requests/second with p95 under 180 ms, errors within target, and unchoked dependencies.

For a forecast peak of 1,200 requests/second:

~~~text
N_base = ceil(1,200 / 150) = 8 replicas
~~~

To hold ~25% spare capacity above forecast peak:

~~~text
N_with_headroom = ceil((1,200 × 1.25) / 150) = 10 replicas
~~~

The count 10 depends entirely on load-test conditions and headroom assumptions. You cannot blindly multiply 1 pod's CPU by N if cache misses, connection pools, or DB contention change at scale.

### Redundancy for Losing One Zone

Suppose 10 replicas handle peak with 25% headroom, spread evenly across three availability zones. To retain equivalent capacity after losing one zone, total pods may need roughly:

~~~text
N_3zones = ceil(10 × 3 / 2) = 15 replicas
~~~

The aim is leaving ~10 replicas after losing one-third. This works only if traffic shifts cleanly to surviving zones, dependencies also hold spare capacity, nodes have room, and topology spread distributes pods as intended. If preserving full headroom during zone loss is unnecessary, the target formula changes.

**N+1** or sparing a single replica does not automatically survive losing a zone. Explicitly state the protected failure domain: pod, node, zone, or region.

## 8. CPU Planning: Usage, Requests, Limits, and Throttling

Kubernetes distinguishes:
- **CPU usage:** actual CPU cores consumed; e.g., `500m` equals 0.5 core.
- **CPU request:** CPU reserved for scheduler placement and used by HPA to calculate resource utilization.
- **CPU limit:** ceiling above which CPU gets throttled; not a natural HPA scaling target.
- **Node allocatable:** node resources available for pods after Kubernetes/system reservations.

Example configuration:

~~~yaml
resources:
  requests:
    cpu: "500m"
    memory: "512Mi"
  limits:
    cpu: "1500m"
    memory: "1Gi"
~~~

Across 15 replicas, total CPU requests for this service are 7.5 cores; total memory requests are 7.5 GiB. That covers only one workload, excluding `kube-system`, sidecars, logging agents, daemonsets, other namespaces, rolling surges, and spare buffer.

**Never sum CPU limits to see which node fits pods.** The scheduler places pods by requests. Still, limits affect latency via throttling; bursty JVM apps must be measured in production-like environments.

### CPU Cost per Request

For CPU-bound workloads, another estimate is CPU-seconds per request:

~~~text
CPU_seconds_per_request = CPU_cores_used / successful_RPS
Required_cores ≈ predicted_RPS × CPU_seconds_per_request
~~~

For example, 2 cores used at 400 RPS corresponds to ~0.005 CPU-seconds/request. 1,000 RPS of the same workload needs roughly 5 active CPU cores before headroom. Changes to cache hit rates, payloads, endpoint mixes, or JVM versions change CPU/request.

CPU modeling cross-checks load-test results; it **never** replaces checking memory, I/O, and latency.

## 9. Memory Planning: More Than Counting Heap

For Java/Spring Boot, RSS or memory working set typically includes:
- JVM heap for live objects.
- Metaspace, code cache, and thread stacks.
- Direct/off-heap buffers, native libraries, TLS/network buffers.
- In-process caches, batch buffers, and deserialization objects.
- Agent/sidecar overhead and deploy-time config changes.

If a pod's memory limit is 1 GiB, assuming a 1 GiB heap is safe is wrong; the JVM needs non-heap memory. Measure memory during steady state, spikes, GC, leaks, and large batches. Account for how your JDK version detects container limits and configures `MaxRAMPercentage` or heap flags per project policy.

**Adding replicas does not shrink total memory linearly.** Every new pod carries baseline JVM, local cache, and connection pool overhead. Scaling from 4 to 16 replicas roughly quadruples baseline memory even if workload stays flat. Track *memory per replica* alongside total cluster memory.

For services keeping large datasets in RAM, adding replicas duplicates caches across pods. Offloading some data to a shared cache or tuning admission policies helps, though it introduces a new network dependency.

### Storage Capacity Forecasting

Capacity planning goes beyond CPU/RAM:

~~~text
Projected_storage =
  current_storage
  + daily_ingestion × days × retention_factor
  + index / replication / backup overhead
~~~

For instance, 20 GiB of new data daily over 180 days generates 3,600 GiB of raw data before compression, indexes, replication, fragmentation, and backups. Measure actual DB expansion factors and retention policies. Retention, partitioning, archiving, and cleanup must be planned up front—never wait until disks fill up.

For Kafka, storage capacity depends on ingress bytes/second, retention, replication factor, compression, and auxiliary topics. For object storage, plan bandwidth, API request rates, and restore duration alongside raw capacity.

## 10. Queue Capacity and Backlog Drain Time

With message-driven microservices, queues temporarily absorb arrival rates faster than processing rates, yet backlogs cannot grow forever.

Let:
- λ = average arriving messages per second.
- μ = messages successfully processed per second per worker within SLO.
- N = active effective workers.

Under a simple model, total service rate is roughly `N × μ`. Backlogs grow when `λ > N × μ`.

~~~text
Backlog_growth_per_second ≈ max(0, λ - N × μ)
Drain_rate_when_overprovisioned ≈ N × μ - λ
Drain_time_seconds ≈ current_backlog / drain_rate
~~~

Suppose Inventory receives 500 events/second, each worker sustainably handles 100 events/second, and 4 workers run:

~~~text
Processing capacity = 4 × 100 = 400 event/s
Backlog growth       = 500 - 400 = 100 event/s
After 10 minutes     ≈ 60,000 queued events
~~~

Scaling up to 8 workers while λ stays 500 events/second:

~~~text
Drain rate = 8 × 100 - 500 = 300 event/s
Drain time ≈ 60,000 / 300 = 200 seconds
~~~

This estimate ignores retries, rebalances, cold starts, partition skew, and DB limits. In Kafka, 8 workers execute in parallel only with sufficient partitions and balanced assignment. On a 4-partition topic with 4 active consumers, scaling to 8 leaves 4 workers idle.

**Age of oldest message** is often a far better SLI than queue depth alone. A queue of 10,000 messages drained in seconds may be healthy; a queue of 100 messages waiting 30 minutes can violate business commitments.

## 11. Demand Forecasting: Baseline, Growth, Seasonality, and Events

A forecast should separate at least four components:

1. **Baseline:** typical hourly/daily load, including weekday versus weekend patterns.
2. **Growth:** expanding user counts, transactions, data sizes, or requests per user.
3. **Seasonality:** peak hours, paydays, month-ends, holidays, or batch cycles.
4. **Events/changes:** marketing campaigns, product launches, API restructurings, tenant migrations, dependency outages, and retries.

Simple scenario model:

~~~text
Expected_peak =
    observed_reference_peak
    × user_growth_factor
    × usage_per_user_factor
    × event_factor
    × request_amplification_factor
~~~

Suppose observed peak is 700 RPS; forecast user growth is +20%, requests/user +10%, and a campaign adds a temporary 1.5× boost:

~~~text
Expected_peak = 700 × 1.20 × 1.10 × 1.50
              = 1,386 RPS
~~~

Factor in new fan-out or retries on affected services. These factors are not guaranteed independent; treat this as an illustrative scenario calculation validated against telemetry and product input.

### Multi-Scenario Forecasting

| Scenario | Situation | Data to Confirm |
| --- | --- | --- |
| Base | Normal growth | Baseline, MAU/DAU forecast, RPS/active user |
| High | Rapid growth, major campaign | Event peaks, marketing reach, conversion rate |
| Stress | Bursts, retries, or high cache misses | Request amplification, cold cache, dependency latency |
| Degraded | Lost node/zone or reduced DB capacity | Remaining capacity, failover time, headroom |
| Recovery | System catching up after downtime | Queue backlog, drain speed, downstream quotas |

What matters is making scenarios actionable: which ones must pass fully, which permit graceful degradation, and which require extra budget approval or traffic shaping.

### Mean vs. Peak Distortion

Never divide MAU by seconds in a month to guess peak load. One million monthly users does not tell you how many hit checkout simultaneously during a drop. Observe session concurrency, conversion funnels, hourly request shares, and campaign schedules.

For new systems lacking history, start from business-plan assumptions and run multi-level load tests, flagging uncertainty clearly. Once live telemetry arrives, update the model rather than keeping a "once-a-year" static forecast.

## 12. Time-Based Forecasting and Managing Uncertainty

Forecasts can use moving averages, hour-of-week baselines, trend lines, or more complex time-series models where data supports them. Do not reach for machine learning if a simple seasonal model already explains load and guides decisions.

Practical steps:
1. Collect request/event time series by service, route, tenant, and region.
2. Filter or label monitoring outages, test deploys, load tests, and incidents; never silently erase real business spikes.
3. Build hourly-by-weekday baselines and extract growth trends.
4. Layer upcoming event calendars from product, marketing, and ops.
5. Produce base/high/stress scenarios with explicit assumptions.
6. Compare forecasts against weekly actuals; recalibrate when usage profiles shift.

Avoid outputting falsely precise figures like "1,387.42 RPS at 20:05." Present prediction intervals or multiple scenarios; pick provisioning targets with conservatism matched to outage cost and scaling speed.

**Forecast horizon** shapes the response:
- Minutes: autoscaling, rate limits, queues, caches, and headroom.
- Days/weeks: pre-provisioning nodes/quotas, campaign capacity schedules.
- Months: DB/storage upgrades, data partitioning, vendor quota contracts, architectural changes.
- Years: data strategy, partitioning/sharding, storage lifecycle, long-term cost.

Autoscaling spins up pods in tens of seconds or minutes, whereas raising vendor rate limits, changing partition keys, or tuning a saturated database can take weeks. Forecasts must trigger action according to each resource's **lead time**.

## 13. Headroom and Reserve Capacity

Headroom is spare capacity reserved to absorb bursts, demand variance, deployments, and failures. It can be expressed as:

~~~text
Headroom_fraction = (Sustainable_capacity - Expected_demand)
                    / Sustainable_capacity
~~~

Or via a provisioning multiplier:

~~~text
Provisioned_capacity = Expected_demand × reserve_factor
~~~

These two forms are not identical. Provisioning 1,250 RPS for 1,000 RPS demand represents 20% headroom of capacity, yet corresponds to 25% reserve above demand. State formulas explicitly in reports so the same "25% headroom" phrase is never mixed across definitions.

Headroom should reflect:
- Forecast uncertainty and traffic volatility.
- Time to scale: lag from metric spike to Ready pods.
- Rolling deployments temporarily adding or draining instances.
- Failover load from lost pods/nodes/zones.
- Cold caches, retry amplification, and sudden batches.
- How long SLOs must hold during an incident.

Do not reserve the same flat percentage across every tier. Databases, caches, brokers, storage, and external vendors scale at different speeds. Size headroom to each component's detection, provisioning, and recovery times.

## 14. Kubernetes HPA: Scaling on the Right Signals

Kubernetes Horizontal Pod Autoscaler (HPA) adjusts replica counts from metrics. Example `autoscaling/v2` for Catalog API on CPU:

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
  minReplicas: 4
  maxReplicas: 20
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 65
  behavior:
    scaleUp:
      stabilizationWindowSeconds: 0
      policies:
        - type: Percent
          value: 100
          periodSeconds: 60
    scaleDown:
      stabilizationWindowSeconds: 300
      policies:
        - type: Percent
          value: 20
          periodSeconds: 60
~~~

**65% CPU utilization** is measured relative to pod/container CPU *requests* per HPA resource-metric rules, not CPU limits or whole nodes. If CPU requests are misconfigured too low or too high, HPA scaling diverges from true load.

Idealized approximation:

~~~text
desiredReplicas ≈ ceil(currentReplicas × observedMetric / targetMetric)
~~~

With 5 replicas, average CPU at 91% of request, and a 65% target, the simple formula yields `ceil(5 × 91/65) = 7`. Actual HPA also factors in tolerance, unready pods, missing metrics, and scaling policies.

**HPA works well when the metric correlates causally with the needed resource.** CPU suits CPU-bound APIs. Queue lag or message age suits queue workers. For services blocked on DB or external providers, CPU-based scaling may not react at all, while unbounded latency-based scaling can overwhelm the dependency further.

### Operational Requirements

- Metrics pipelines must deliver timely data; resource metrics commonly rely on `metrics-server`.
- Set `minReplicas` for baseline traffic and cold-start SLO compliance.
- Cap `maxReplicas` against node, database, broker, and external capacities.
- Use scale-down stabilization windows to prevent thrashing.
- Clarify ownership of the `replicas` field across HPA, manifests, and GitOps.
- When nodes are full, HPA requests more pods that remain Pending.
- Monitor desired/current/available replicas, startup time, and scale events—not just CPU.

Never use HPA as a substitute for fixing memory leaks, slow SQL queries, or unbounded blocking calls.

## 15. Queue-Based Scaling with KEDA or Equivalents

KEDA enables scaling workloads on Kafka lag, queue length, and event triggers. Ideal for async workers where CPU does not reflect queued work.

Conceptual flow:

~~~text
Inventory queue lag > target
          |
          v
Autoscaler scales up Inventory Worker
          |
          v
Consumer group processes faster
          |
          v
Lag drops, if downstream has capacity
~~~

Verify:
- Partition count or work-item sharding limits maximum parallelism.
- How many events/second each worker handles safely under real load.
- Whether scale-to-zero is safe or minimum workers must stay warm to curb cold starts.
- Whether scale-down handles rebalances, acks, and in-flight messages cleanly.
- Whether retries and duplicate deliveries trigger duplicate business effects.
- Whether downstream APIs/DBs enforce their own quotas and concurrency budgets.

An autoscaler watching queue length alone can spin up massive pod counts right when a database slows down. Enforce max replicas, rate limits, backpressure, and bottleneck alerts.

## 16. Cluster Capacity and Node Autoscaling

Pods do not run on an "infinite cluster." The Kubernetes scheduler must find nodes satisfying CPU/memory requests, topology, affinity, and constraints.

Example:
- 15 Catalog replicas, each requesting 500m CPU and 512 MiB.
- Catalog requests alone total 7.5 cores and 7.5 GiB.
- Add Ingress, other APIs, logging, metrics, sidecars, and system daemons.
- Rolling deployments temporarily need extra pods per `maxSurge`.
- Spread across three zones, each zone needs enough room for its share of replicas.

Separate:
1. **Pod scaling:** HPA adjusting replica counts.
2. **Node scaling:** Cluster Autoscaler or node provisioners adding nodes for Pending pods where permitted.
3. **Storage/database scaling:** resizing backing services, usually with longer lead times and limits.
4. **Quotas/budgets:** namespace quotas, cloud quotas, instance-type availability, and financial budgets.

HPA targeting 20 replicas does not guarantee 20 pods can run. If cloud quotas hit limits or provisioners lack matching nodes, `desiredReplicas` rises while Ready replicas stall and backlogs mount.

### Pod Distribution and Failure Domains

If every replica of a critical service lands on one node, scaling out fails to protect against node failure. Topology spread constraints or anti-affinity distribute pods across nodes/zones. `PodDisruptionBudget` protects against voluntary evictions, though not sudden crashes.

Capacity plans must verify that after losing one zone, surviving zones retain enough CPU/RAM, ingress capacity, and database power to sustain minimum SLOs. App-layer redundancy is pointless if the whole service depends on a single-point-of-failure database.

## 17. Vertical Scaling and When Not to Scale Horizontally

Some workloads demand heavy CPU/RAM for a single job or cannot parallelize structurally. Bigger instances can outperform adding replicas.

Examples:
- A large file-processing job needing substantial RAM at once.
- A strictly sequential computation inside one worker.
- A DB writer bottlenecked on locks or data model constraints.
- A consumer group already matching its topic's partition count.
- A process holding a huge in-memory index where replicating multiplies RAM cost.

Vertical Pod Autoscaler (VPA) can recommend or adjust resource requests depending on configuration and mode, though resizing may recreate pods depending on setup. Never run HPA and VPA concurrently on the same resource signal without understanding controller conflicts. Separate right-sizing pod dimensions from scaling replica counts under a tested strategy.

Do not treat horizontal scaling as mandatory for every microservice. Scaling strategy must follow bottlenecks and data ownership.

## 18. Forecasting Cache Impact and Release Changes

A small cache shift can invalidate a capacity plan overnight.

Suppose Catalog handles 1,000 requests/second at a 90% cache hit rate. Backend DB receives ~100 queries/second assuming one DB call per miss. If hit rate drops to 50%, DB load leaps to ~500 queries/second—a fivefold jump with zero change in user traffic.

~~~text
DB demand ≈ incoming_requests × miss_ratio × DB_calls_per_miss
~~~

Account for both **warm cache** and **cold cache** in capacity sizing. Rolling deployments wipe local in-pod caches; Redis evictions or mass invalidations trigger miss storms. Normal steady-state capacity will fail if a cache outage sends a surge exceeding DB limits.

Similarly, a new app release can alter capacity:
- Higher CPU/request from serialization/logging.
- Higher baseline memory from JVM/cache structure changes.
- Extra downstream calls per request.
- A new unindexed query spiking DB latency.
- Altered retry policies amplifying traffic.

Tie capacity plans to **versions and configs**; never treat old benchmarks as permanent guarantees.

## 19. Managing External System Capacity

Payment APIs, email/SMS providers, search SaaS, cloud APIs, DNS, and object storage impose limits outside your direct control.

Limits include:
- Requests/second or transactions/minute.
- Concurrent connections.
- Daily/monthly total quotas.
- Bandwidth and max payload sizes.
- Burst allowances.
- Per-account/tenant or per-region rate limits.

If a provider caps at 100 transactions/second, scaling Payment Adapter from 2 to 20 pods will not raise provider capacity. Worse, concurrent retries will trigger even more 429s.

Actions:
1. Forecast provider call volumes from business transactions, including retries.
2. Negotiate higher quotas ahead of high-demand events.
3. Enforce bounded concurrency, token buckets, or queueing/backpressure.
4. Use idempotency keys for retryable side effects.
5. Define clear load-shedding/pending policies when providers saturate.
6. Monitor rate limits, response times, and provider-bound backlogs.

**A good capacity plan covers the entire dependency chain**, not just an internal replica table.

## 20. Load Testing to Validate Forecasts

Forecasts are hypotheses. Load tests and production observations verify real capacity.

Test types to consider:

| Test Type | Load Pattern | Goal |
| --- | --- | --- |
| Baseline | Steady typical load | Measure latency, errors, CPU, and dependencies |
| Step load | Stepped increases | Find throughput plateaus and latency knees |
| Ramp | Scheduled gradual rise | Observe autoscalers and cold starts |
| Spike | Sharp burst over seconds/minutes | Evaluate headroom, rate limits, burst handling |
| Soak | High load for hours | Catch leaks, GC, connections, queue drift |
| Failover | Controlled pod/node/zone loss | Verify SLOs under degraded capacity |
| Recovery | Pause consumers then resume | Measure backlog drain speed |
| Cold-cache | Planned cache flush | Measure DB surge and stampede protection |

**Load generators also need sufficient capacity.** If the generator hits 100% CPU or runs out of sockets, "backend maxes out at 2,000 RPS" may really reflect the generator's ceiling.

Test reports must record requests sent **and requests succeeded**, duration, endpoint mix, payloads, cache hit rates, app version, and dependency states. High throughput achieved by returning fast HTTP 500s is never real capacity.

### Does the Load Test Reflect Real Business Traffic?

If production sees 70% product GETs, 20% searches, 8% add-to-cart, and 2% checkout, benchmarking 100% product GETs misrepresents CPU, DB, and fan-out. Use realistic workload mixes alongside targeted stress tests on heavy endpoints.

Test data matters too: repeating 1,000 products inflates cache hits; production with one million products and diverse queries behaves very differently. Use test data with realistic cardinality and hot-key distributions.

## 21. Recurring Capacity Reviews and Ownership

Capacity planning is not a one-off spreadsheet. Match review cadence to product pace—weekly during rapid growth and before every major campaign.

A per-service tracking table can include:

| Field | Meaning |
| --- | --- |
| Service / owner | Who is accountable and authorized to adjust |
| Critical SLOs | Latency, availability, queue age, or batch deadlines |
| Current demand | Windowed p95/p99, 5-minute peaks, transaction counts |
| Sustainable capacity | Benchmark results under SLO |
| Current replicas/requests | Allocated resources and HPA policies |
| Headroom | Gap between capacity and demand, and formula |
| Hard constraints | DB, broker, quotas, partitions, nodes |
| High/stress forecasts | Projected load by scenario and event dates |
| Lead time | Time needed to provision resources/raise quotas |
| Trigger/action | When to add capacity, optimize, or shed load |

Architectural, feature, retention, cache, or runtime changes must enter the review loop. External quota increases usually have much longer lead times than HPA, so start them well before event dates.

## 22. Tracking Forecast Accuracy

To evaluate forecasts, compare predicted demand against actual demand for the same service, timestamp, window, and metric definition.

Useful metrics:
- **Forecast error:** actual minus forecast at each point.
- **Absolute percentage error:** absolute deviation divided by actual when actual is non-zero; avoid blindly on zero-heavy series.
- **Peak coverage:** did the high scenario cover real peaks?
- **Capacity utilization under SLO:** what fraction of capacity was used while meeting SLOs?
- **Time to scale:** lag from demand jump to Ready replicas.
- **Cost per successful request/transaction:** cost of accurate outcomes rather than raw pod counts.

A forecast with a great monthly mean that repeatedly under-predicts critical 10-minute peaks still causes outages. Score accuracy by **capacity decisions**: did forecasts secure enough resources on time, hold SLOs, and control costs?

Do not overfit models to past data while ignoring new product events. When a feature launch alters traffic patterns, historical curves no longer represent the future directly.

## 23. Balancing Reliability and Cost

Overprovisioning buys headroom at higher spend. Underprovisioning trims short-term bills while risking outages, lost transactions, and eroded customer trust.

Decisions typically weigh:
- Pod and node CPU/RAM costs.
- DB tiers, IOPS, storage, replication, backups.
- Redis, message brokers, network egress.
- Third-party service fees.
- Redundant environments and multi-AZ setups.
- Operational toil from chronically overloaded systems.
- Revenue and SLO impact of outages.

The goal is neither minimizing replicas regardless of risk nor running everything nearly idle. Tier priorities:
1. Revenue-critical and data-integrity paths need clear headroom and failover plans.
2. Less urgent batch workloads can run off-peak, pause/resume, and use spare capacity.
3. Non-production environments can scale down or shut off on schedules under policy.
4. Optimize code, SQL, caching, and networking before throwing hardware at solvable engineering bottlenecks.

When scaling down to save money, preserve burst handling, prevent thrashing, and ensure running tasks drain gracefully.

## 24. End-to-End Example: Preparing an E-Commerce Flash Sale

Suppose a flash sale starts at 20:00 for 30 minutes. Load tests exist for the deployed version.

### Illustrative Data

| Component | Measured Capacity | Forecast Peak Demand | Other Constraints |
| --- | --- | --- | --- |
| Catalog API | 150 GET/s/replica under SLO | 1,200 GET/s | Search DB and cache |
| Order API | 40 checkouts/s/replica under SLO | 120 checkouts/s | Order DB transactions |
| Inventory worker | 80 events/s/worker | 360 events/s | Kafka has 8 partitions |
| Payment provider | 100 payments/s quota | Potentially 120 payments/s | External contract, does not scale with pods |
| Order PostgreSQL | Measured query/lock limits separately | 120 checkouts/s × DB fan-out | Connections and locks |

### Step 1 — Catalog

1,200 GET/s ÷ 150 GET/s/replica requires at least 8 replicas under benchmark conditions. Adding 25% reserve above peak needs 10 replicas. Keeping that capacity after losing one of three balanced zones requires roughly 15 replicas plus matching node and backend capacity.

Actual needs shift if new products lower cache hits or hot keys skew load. Load-test both warm and cold caches and verify Search DB.

### Step 2 — Order

120 checkouts/s ÷ 40 checkouts/s/replica indicates at least 3 replicas at the service layer. Still, do not scale to 10 pods if DB lock waits or pool waits are high. Measure transactions per checkout, total connections post-scale, p95/p99 latency, and successful throughput. If the DB hits its ceiling, tune transactions, indexes, or admission limits before adding replicas.

### Step 3 — Inventory Worker

360 events/s ÷ 80 events/s/worker suggests at least 5 workers to avoid backlog growth ideally. With 8 Kafka partitions, you can scale up to 8 active consumers if partitions distribute evenly and DB capacity holds. Scaling to 20 workers in the same consumer group for that topic will not increase parallelism beyond 8 partitions.

Monitor event age, backlogs, duplicate processing, retries, rebalances, and DB latency during scaling.

### Step 4 — Payment

If every checkout needs one payment and demand hits 120 payments/s, the 100 payments/s provider quota is a hard bottleneck. Two paths:
- Negotiate a higher quota before the event.
- If business rules permit, place payments into a controlled queue returning pending status; pace outbound calls below quota while protecting idempotency and deadlines.

Adding Payment Adapter replicas alone cannot bypass a 100 payments/s limit.

### Step 5 — Cluster and Rollout Readiness

Confirm enough allocatable nodes for min/max replicas, DB/Redis headroom, rolling `maxSurge`, cross-zone spread, and pod startup time. If JVM startup + image pull + readiness takes several minutes, **pre-scale** ahead of 20:00 instead of waiting for HPA metrics to climb at the exact start minute.

### Step 6 — Guardrails and Response Plan

- Alert if Checkout p95 breaches SLO, errors rise, or payment queue age exceeds limits.
- Protect DB via bounded concurrency and connection pool caps.
- Protect provider via rate limiters and idempotency keys.
- Shed lower-priority traffic if a dependency saturates.
- Watch autoscaler desired/ready replicas, Pending pods, and node scaling.
- Designate who has authority to pause the campaign, degrade features, or alter quotas.

### Step 7 — Post-Event Review

Compare forecasts against actual peaks, HPA reaction times, costs, errors, queue drains, and DB saturation. If Catalog scaled pods while Search DB choked, next cycle's action is tuning queries/cache or scaling Search—not blindly raising `maxReplicas`.

## 25. Capacity Planning for Data and Background Tasks

Many teams size only for API requests and forget batches and storage. In microservices, backfills, retention jobs, reindexing, snapshots, backups, and message replays compete for CPU/I/O during user peaks.

For instance, reindexing 20 million products can overload Search Cluster even when HTTP traffic is flat. Therefore:
- Set explicit resource budgets for batches, jobs, and consumers.
- Schedule off-peak when business rules permit.
- Chunk batches with checkpoints; pause when CPU/I/O/latency thresholds cross.
- Forecast new index sizes and temporary storage needs.
- Account for replay load surges after downtime.
- Throttle backfills so they never starve critical transactions.
- Verify restore durations still satisfy committed RTO/RPO.

Storage plans must cover retention windows, compression, log/audit growth, backup versions, multi-AZ replication, and compliance rules. A system with plenty of CPU still halts transactions if disks fill or IOPS exhaust.

## 26. Common Mistakes

**Planning solely from average user counts:** misses fan-out, bursts, conversion spikes, and peak windows. Translate business demand into technical work over proper time windows.

**Scaling every microservice by the same multiplier:** services have different load shapes, SLOs, and dependencies. Adding replicas off the bottleneck mostly adds cost.

**Treating CPU usage as sole capacity:** services blocked on DBs, locks, or providers saturate while CPU stays low. Monitor saturation and boundary latencies.

**Assuming throughput scales linearly with replicas:** cache misses, connection pools, shared DBs, quotas, and networking break linearity. Measure across scales.

**Forecasting from old-release metrics:** code, cache, payload, and retry changes alter per-request cost. Tie benchmarks to versions.

**Ignoring autoscaling lag:** brief bursts can finish before new pods become Ready. Use headroom, pre-scaling, or queueing/rate limits matched to load shapes.

**Setting huge HPA `maxReplicas`:** without node quotas or DB room, pods stay Pending or crush downstream systems. Tie maxes to downstream capacity.

**Forgetting CPU throttling and memory RSS:** watching only heap or mean CPU misses container throttling and p99 spikes.

**Ignoring rolling deployments:** `maxSurge`, coexisting old/new pods, and cold warm-up temporarily elevate resource and connection demand.

**Skipping failure-domain headroom:** many replicas on one node do not survive node loss; a single-point DB remains a bottleneck.

**Ignoring queue backlogs and catch-up:** post-outage load combines live traffic with queued backlog. Measure drain times.

**Testing only warm caches and happy paths:** warm-cache numbers look far rosier than incident realities.

**Counting fast errors as throughput:** returning 429/500 quickly proves nothing about successful transaction capacity.

**Unowned forecasts:** without owners updating assumptions, forecasts and quotas go stale right before campaigns.

**Optimizing cost purely on mean CPU:** trimming replicas without checking SLOs, failover, and scale-up lag drops peak transactions.

## 27. Checklist Before High-Load Events or Major Releases

- [ ] Critical SLOs and business journeys defined with clear metrics.
- [ ] Hourly/daily baselines, short peaks, and sustained peaks measured.
- [ ] Representative request mix, fan-out, retries, and cache hit/miss ratios known.
- [ ] Sustainable per-replica capacity under SLO measured on the current release.
- [ ] Bottlenecks identified across CPU, memory, DB, broker, Redis, network, and providers.
- [ ] Base/high/stress forecasts built with documented input assumptions.
- [ ] Headroom, scale-up lag, rolling surges, and node/zone loss accounted for.
- [ ] CPU/memory requests, limits, pool sizes, and max replicas verified against cluster capacity.
- [ ] HPA/KEDA configured with right metrics, min/max, stabilization, and alerts.
- [ ] Node autoscaling/quotas can provision needed pods without stuck Pending pods.
- [ ] Database connections, locks, IOPS, and indexes have headroom for target replica counts.
- [ ] Queues/consumers have enough partitions, safe duplicate handling, and downstream caps.
- [ ] External providers have enough quotas or policy-compliant queueing/throttling/load shedding.
- [ ] Load tests executed: baseline, step, ramp, spike, soak, cold-cache, and failover.
- [ ] Capacity planned for batches, storage, logs, backups, and restores.
- [ ] Dashboards track successful throughput, latency, errors, backlogs, saturation, and cost.
- [ ] Event monitoring owner, stop thresholds, and response plans assigned.
- [ ] Post-event review scheduled to reconcile forecasts against actuals and update plans.

## 28. Applied Exercise

A system comprises Catalog, Order, Payment, and Inventory Worker. Assumptions:

- Catalog receives up to 900 GET/second during a promotion; one replica sustainably serves 125 GET/second under SLO.
- Order receives 140 checkouts/second; one replica sustainably serves 35 checkouts/second if the DB is unchoked.
- Payment Provider allows 100 transactions/second; every checkout requires payment.
- Inventory's Kafka topic has 6 partitions. One consumer handles 70 events/second; expected demand is 300 events/second.
- Catalog pods request 400m CPU and 512 MiB RAM; Order pods request 500m CPU and 768 MiB RAM.
- The cluster currently has 12 allocatable CPU cores and 20 GiB allocatable RAM remaining after baseline workloads.

Tasks:
1. Compute minimum Catalog and Order replicas from measured throughput.
2. Add burst headroom and explain your headroom choice.
3. Compute projected CPU/RAM requests and check whether the cluster can host all pods concurrently.
4. Explain Inventory's concurrency limit given only 6 partitions.
5. Propose handling when Payment needs 140 TPS against a 100 TPS quota.
6. List metrics to watch to verify Order's database still has capacity as replicas scale.
7. Build two scenarios: normal operation and losing one node/zone.
8. Design a pre-scale/HPA plan for an event lasting only 15 minutes.
9. Describe load tests proving replica counts and forecasts hold.
10. Post-event, decide which metrics indicate adding capacity, optimizing code, or recalibrating forecasts.

In your answer, distinguish **formulaic minimum values** from **end-to-end verified capacity**. When a database, broker, or provider hits its ceiling, mathematically valid pod counts still fail to deliver expected business throughput.

## Conclusion

Capacity planning in microservices is a continuous loop connecting **demand → technical workload → per-component capacity → end-to-end journey SLOs → resources and cost**. Forecasts must cover peaks, growth, events, and degraded modes; sizing must rest on benchmarks, headroom, dependencies, and scale lag; deployment relies on autoscaling, quotas, and fault tolerance; and operations must reconcile forecasts against live actuals after every change. Only when the system completes valid work within SLOs at sustainable cost and redundancy has capacity planning succeeded.

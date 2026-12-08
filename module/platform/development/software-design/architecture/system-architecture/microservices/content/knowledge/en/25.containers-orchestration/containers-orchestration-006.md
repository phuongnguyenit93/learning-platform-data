# Autoscaling Under Load and Choosing the Right Signals

## 1. Lesson Objectives

A service handling 100 requests/second smoothly may buckle at 1,000 requests/second. When user traffic, message volumes, or background workloads fluctuate, fixed capacity leads to either overload or wasted resources.

**Autoscaling** automatically adjusts compute capacity based on load signals and operational bounds. In Kubernetes, autoscaling spans Pod replica counts, Pod resource sizes, and cluster node counts.

The real goal of autoscaling is not lowering CPU graphs—it is preserving **acceptable latency, reliability, and business correctness** at reasonable cost.

After this lesson, you will be able to:

- Distinguish horizontal, vertical, node, and event-driven scaling.
- Select appropriate scaling signals for CPU-bound APIs, I/O-bound APIs, queue workers, and streaming jobs.
- Understand how HPA calculates desired replicas from resource, custom, and external metrics.
- Configure min/max replicas, scale-up/scale-down behavior, stabilization windows, and readiness interactions.
- Understand KEDA and scale-to-zero patterns for queues and event sources.
- Recognize bottlenecks that adding Pods cannot fix: databases, external quotas, partitions, locks, and hot keys.
- Read HPA dashboards, diagnose Pending Pods or scaling oscillation, and validate scaling via load tests.

## 2. Motivating Example

Suppose an order API runs 4 Pods, each sustainably serving ~120 requests/second under representative benchmarks.

~~~text
Normal traffic:         200 RPS
Current Pods:             4
Average load/Pod:        50 RPS

During a flash sale:
Traffic spikes to:      800 RPS
Pods unchanged:           4
Average load/Pod:       200 RPS
Benchmarked capacity:   120 RPS/Pod
~~~

Scaling to 8 Pods with even traffic distribution yields ~100 RPS per Pod. However, 120 RPS/Pod is not a fixed constant: cache hit rates, payload sizes, request mixes, connection pools, and dependency latency all shift actual per-Pod capacity.

The autoscaling challenge is **determining when capacity is needed, how much to add, and whether adding instances will actually help requests finish on time**.

## 3. Autoscaling Layers

### 3.1. Horizontal Scaling

Adding or removing homogeneous instances:

~~~text
Before: API-1  API-2  API-3
After:  API-1  API-2  API-3  API-4  API-5  API-6
~~~

This is standard for Kubernetes Deployments, where HPA adjusts the target workload's replica count.

Best suited for independent, divisible workloads—especially stateless apps. If all Pods share an already saturated database, adding Pods can worsen DB contention.

### 3.2. Vertical Scaling

Adjusting CPU/memory requests and limits on individual instances. **Vertical Pod Autoscaler (VPA)** recommends or updates resource requests depending on configuration. Updating Pod resources may trigger Pod recreation, and in-place resize support varies by cluster capabilities.

Vertical scaling helps when single tasks require substantial RAM/CPU or resist parallelization, though individual Pods remain bounded by node size and harder to schedule when large.

### 3.3. Cluster / Node Scaling

When HPA asks for 20 Pods yet the cluster fits only 12, the remaining 8 enter `Pending`. A node autoscaler provisions extra nodes if rules, quotas, cloud capacity, and budgets permit.

~~~text
HPA desired replicas increases
           |
           v
ReplicaSet creates Pods
           |
           v
Scheduler looks for node capacity
      /             \
    Room           No room
      |                |
  Pod runs        Pod Pending
                       |
                Node autoscaler
                       |
                New node ready
                       |
                    Pod runs
~~~

HPA never guarantees spare node capacity exists. Node provisioning, image pulls, and application startup all add delay before new capacity serves traffic.

### 3.4. Event-Driven Scaling

Workers frequently scale on queue depth, consumer lag, or schedules. Tools like **KEDA** provide scalers for external event sources and metrics, including scale-to-zero for appropriate workloads.

HPA, node autoscalers, VPA, and KEDA can complement each other, provided clear ownership prevents conflicting controllers from fighting over the same metrics or replica fields.

## 4. What Makes a Good Scaling Signal?

An effective scaling signal satisfies most of these criteria:

1. **Reflects real demand:** Moves noticeably when incoming work outpaces processing capacity.
2. **Responds to adding replicas:** Extra Pods reduce per-Pod load or drain backlogs within system constraints.
3. **Arrives early enough:** Collection + computation + startup latency leaves enough margin before requests miss SLOs.
4. **Uses clear units:** CPU%, RPS/Pod, concurrent requests, message counts, message age, consumer lag.
5. **Remains sufficiently stable:** Resists transient jitter or extreme outlier samples.
6. **Scoped accurately:** Grouped by service, queue, consumer group, region, route, or job type where needed.
7. **Grounded in empirical thresholds:** Targets come from load tests, throughput curves, saturation points, and SLOs.
8. **Has explicit bounds:** Enforces max replicas, resource quotas, cost caps, and downstream limits.

Never pick a metric simply because a dashboard displays it. Scaling on p99 latency during an external provider outage spins up more Pods without speeding up the provider.

## 5. Selecting Signals by Workload Type

| Workload | Useful Signals | Risk If Mischosen |
|---|---|---|
| CPU-bound API | CPU utilization, RPS/Pod, CPU throttling | Memory does not reflect compute demand |
| I/O-bound API | In-flight requests, concurrency, RPS/Pod, queue wait | CPU looks low while thousands of requests stall |
| WebSocket / SSE | Active connections/Pod, memory/concurrency | Low RPS hides high open connection counts |
| Queue worker | Queue depth, backlog age, arrival vs. processing rate | Looking only at CPU while blocking on external I/O |
| Kafka consumer | Consumer lag, per-partition lag, throughput | Scaling Pods past partition count leaves Pods idle |
| Deadline-driven batch | Remaining jobs, worker throughput, time-to-deadline | Raw queue count ignores completion deadlines |
| Memory-bound | Memory pressure, evictions, per-job footprint | Caches and JVM heap stay high even after load drops |
| Stream processor | Lag, checkpoint/processing rate, partition ownership | Scaling triggers state shuffling and rebalances |
| Scheduled peaks | Predictive schedules paired with live metrics | Reacting after load spikes wastes precious boot time |
| Quota-capped service | Budget/concurrency/quota headroom, queue | Unbounded scale-out triggers upstream `429` errors |

Multiple metrics can be combined, provided each has a clear causal explanation: when this metric crosses target and one replica is added, what improves?

## 6. CPU Utilization and Resource Requests

CPU is a straightforward signal, often effective for CPU-bound services. In HPA `Resource` CPU utilization, percentages are computed relative to **CPU requests**.

Example:

~~~text
Pod CPU request:   500m
Measured usage:    350m
Utilization:       350/500 = 70%
~~~

If the request changes from `500m` to `1000m` while usage stays `350m`, utilization drops to `35%`. HPA reacts very differently even though real CPU consumption is unchanged.

Set CPU requests based on profiling and load testing—never tweak requests merely to coerce HPA into spawning more or fewer Pods.

CPU works well when:

- Requests perform substantial local computation.
- Throughput scales roughly linearly with CPU usage.
- Load distributes evenly across Pods.
- No shared downstream caps throughput before CPU saturates.

CPU misleads when:

- Services spend most of their time waiting on DBs or external APIs (low CPU, high latency).
- Tight CPU limits cause throttling and spike tail latency.
- Threads pile up waiting on connection pools.
- Averages hide hot Pods caused by sticky sessions or key skew.
- Concurrent deployments mix revisions with different CPU requests.

Always evaluate CPU alongside latency, error rates, concurrency, and dependency metrics.

## 7. Memory Utilization and JVM / Cache Behavior

Memory rarely scales linearly with load across applications. JVM heaps, runtime allocators, and caches often retain memory long after traffic drops. Scaling purely on memory makes workloads scale up readily yet refuse to scale back down.

Memory is useful when concurrent jobs, active sessions, or per-request footprints correlate predictably with memory usage. Before deploying memory-based HPA, confirm:

- What working set/RSS vs. heap actually represent in your app.
- Memory requests, limits, and `OOMKill` risks.
- Whether caches grow monotonically over time.
- Whether memory per connection or job stays stable.
- Whether adding Pods relieves memory pressure on hot Pods.

Fix memory leaks in code; adding Pods only postpones crashes.

## 8. Requests Per Second (RPS) Per Pod

If an API has relatively uniform per-request cost, you can set a target RPS/Pod derived from SLO benchmarks.

Intuitive formula:

~~~text
desiredReplicas = ceil(totalIncomingRPS / safeTargetRPSPerPod)
~~~

Example:

~~~text
Incoming: 850 requests/second
Safe per-Pod capacity: 100 requests/second
Desired = ceil(850/100) = 9
~~~

This is an approximation. Simple reads cost far less than heavy search queries or image transforms. For mixed endpoints, measure per-route cohorts or benchmark weighted work units (e.g., one heavy search equals four simple reads in CPU cost).

Never place raw user IDs, order IDs, or ID-containing URLs in metric labels, which explodes metric cardinality and risks data exposure.

RPS/Pod tracks incoming demand, yet cannot detect queue buildup or shared downstream saturation on its own.

## 9. In-Flight Requests and Concurrency

I/O-bound APIs are typically constrained by active connections and concurrent operations rather than CPU. Each request holds sockets, futures, buffers, or threads while awaiting downstream responses.

Once safe per-Pod concurrency is benchmarked:

~~~text
desiredReplicas = ceil(activeConcurrentRequests / targetPerPod)
~~~

Example:

~~~text
Active concurrent requests = 640
Safe target per Pod = 80
Desired = ceil(640/80) = 8
~~~

Be cautious: if 640 concurrent requests piled up because the database stalled, adding 8 more Pods drives even more waiting connections into the database. Pair concurrency scaling with timeouts, circuit breakers, bounded concurrency, rate limiting, and backpressure.

### Little's Law

In a stable system:

~~~text
L = lambda × W

L = average concurrent work in the system
lambda = average throughput per second
W = average time each item spends in the system
~~~

For instance, 200 RPS at 0.2 s average latency produces ~40 concurrent requests. If a slow dependency pushes latency to 2 s at the same 200 RPS, concurrency jumps toward 400. This explains why concurrency is an informative signal—and why adding Pods helps only when the latency bottleneck is horizontally scalable.

## 10. Queue Depth and Worker Processing Rate

For queue workers, backlog counts must be weighed against arrival rates and worker processing rates.

Planning formula:

~~~text
requiredThroughput =
  incomingMessagesPerSecond + backlog / desiredDrainSeconds

desiredWorkers =
  ceil(requiredThroughput / safeMessagesPerSecondPerWorker)
~~~

Example:

~~~text
Backlog:                   600 messages
Incoming rate:              30 messages/second
Target drain window:        30 seconds
Capacity per worker:        10 messages/second

Required throughput = 30 + 600/30 = 50 messages/second
Desired workers = ceil(50/10) = 5
~~~

This assumes stable per-worker throughput, independent jobs, and no shared downstream cap. If a payment provider limits calls to 30 req/s, 5 workers still cannot hit the drain target.

Alongside queue depth, track arrival rate, processing rate, retries/redeliveries, DLQ depth, message size, per-worker throughput, and end-to-end business completion latency.

## 11. Oldest-Message Age and Deadlines

A queue holding just 10 messages is still unhealthy if the oldest message has waited 20 minutes.

**Oldest-message age** (queue age) strongly reflects deadline compliance. Keep in mind, though, that a poison message stuck in retry loops drives message age upward indefinitely—spawning hundreds of workers will not cure a poison message.

For deadline-bound batch processing, estimate remaining work against time left:

~~~text
Remaining jobs:             2,400
Mean time/job/worker:       4 seconds
Time remaining to deadline: 600 seconds

One worker ideally finishes 600/4 = 150 jobs
Ideal minimum workers = ceil(2400/150) = 16
~~~

Ideal math ignores retries, variance, Pod provisioning lag, and dependency limits—always pad production budgets empirically. Never terminate workers running long jobs without checkpoint/resume or graceful shutdown.

## 12. Kafka Consumer Lag and Partition Limits

Kafka consumer lag tracks uncommitted/unprocessed messages per consumer group and partition. Lag works well for scaling when backlog distributes evenly across partitions.

However, within a standard consumer group, each partition is assigned to at most one consumer at a time. On an 8-partition topic, scaling from 8 to 20 consumers cannot parallelize existing partitions further; extra Pods sit idle.

Account for:

- Total partition count and per-partition lag.
- Message arrival rate and per-consumer throughput.
- Hot keys and hot partitions.
- Group rebalances triggered by scaling consumers up or down.
- Consumer idempotency across broker redeliveries.
- Offset commit and checkpoint semantics.
- Consumer startup time and local state restoration.
- Downstream DB or provider rate limits.

If one hot partition holds most of the backlog, fix key distribution, partitioning, or processing design rather than adding Pods.

## 13. Kubernetes HPA: Formula and Behavior

`HorizontalPodAutoscaler` (HPA) periodically polls metrics and calculates desired replicas for a target workload.

Core calculation:

~~~text
desiredReplicas =
  ceil(currentReplicas × currentMetricValue / desiredMetricValue)
~~~

Example:

~~~text
currentReplicas = 6
Average CPU = 90% of requests
Target CPU = 60%

desiredReplicas = ceil(6 × 90/60) = 9
~~~

In practice, the controller also applies tolerance bands, missing-metric handling, unready Pod rules, min/max bounds, stabilization windows, and scale rate policies—so observed replica shifts may differ from the raw formula.

Common metric sources in `autoscaling/v2`:

- **`Resource`:** CPU, memory.
- **`ContainerResource`:** Per-container resource metrics when supported.
- **`Pods`:** Custom metric averaged across Pods.
- **`Object`:** Metric tied to a specific Kubernetes object.
- **`External`:** Queue depth, external workload demand, or off-cluster metrics via an adapter.

With multiple metrics, HPA computes a recommendation per metric and picks the highest valid replica count within policy limits. Missing or broken metrics can block scale-down even when other metrics recommend shrinking; always inspect HPA status and events.

## 14. `autoscaling/v2` CPU HPA Example

A Checkout API running 3–20 replicas targeting 65% CPU utilization:

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: checkout-api-hpa
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: checkout-api
  minReplicas: 3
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
      selectPolicy: Max
      policies:
        - type: Pods
          value: 4
          periodSeconds: 60
        - type: Percent
          value: 100
          periodSeconds: 60
    scaleDown:
      stabilizationWindowSeconds: 300
      selectPolicy: Min
      policies:
        - type: Percent
          value: 25
          periodSeconds: 60
~~~

Behavior: HPA stays between 3 and 20 replicas while aiming near 65% CPU utilization where workload scales horizontally. `scaleUp` caps growth rate via the listed policies, choosing the larger allowed step (`selectPolicy: Max`). `scaleDown` holds a 300-second stabilization window and trims cautiously (`selectPolicy: Min`) to avoid premature scale-in.

Numbers here are illustrative—never copy blindly. Base targets and policies on measured startup time, capacity, SLOs, dependencies, and cost.

### Deployments Need Reasonable Requests

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      containers:
        - name: checkout-api
          image: registry.example.com/checkout-api:2.4.1
          ports:
            - containerPort: 8080
          resources:
            requests:
              cpu: 300m
              memory: 256Mi
            limits:
              memory: 512Mi
          readinessProbe:
            httpGet:
              path: /readyz
              port: 8080
            periodSeconds: 5
            failureThreshold: 3
~~~

Substitute an immutable digest in production, and add startup/liveness probes, security settings, graceful shutdown, and platform resource policies. CPU limits do not have to equal requests; weigh throttling against node fairness policies.

When using HPA, ensure CI/CD or GitOps does not continuously overwrite `spec.replicas` on Deployments, which causes constant tug-of-war with HPA.

## 15. Inspecting HPA and Metric Pipelines

Common inspection commands:

~~~bash
kubectl get hpa
kubectl describe hpa checkout-api-hpa
kubectl get deployment checkout-api
kubectl get pods -l app=checkout-api -o wide
kubectl top pods -l app=checkout-api
~~~

If `metrics-server` or a custom metrics adapter fails, HPA reports `<unknown>` metrics, stops computing desired counts, or leaves replicas unchanged. Check HPA conditions, events, metric targets, and adapter logs.

Having a metric on a Prometheus dashboard does not automatically expose it to HPA. Custom/external metrics require a configured API/adapter pipeline with consistent metric names, units, scopes, labels, and handling for missing or stale data.

## 16. Rapid Scale-Up and the Cold-Start Problem

Adding desired Pods does not instantly add serving capacity.

~~~text
Load rises
  -> metric scraped/collected
  -> adapter exposes metric
  -> HPA computes desired replicas
  -> ReplicaSet creates Pods
  -> scheduler places Pods on nodes
  -> node autoscaler provisions nodes if needed
  -> image pull, container start, app boot
  -> warm-up, readiness probe passes
  -> load balancer routes traffic to new Pods
~~~

If traffic jumps 10x in 20 seconds while a Java service takes 90 seconds to boot, reactive CPU HPA responds far too late. Mitigations:

- Maintain `minReplicas` and baseline capacity headroom.
- Optimize image size/pulling, startup time, cache warm-up, and readiness speed.
- Pre-provision nodes ahead of known traffic peaks.
- Use scheduled/preemptive scaling before flash sales.
- Pick earlier leading signals such as arrival rate, backlog, or concurrency.
- Protect services with bounded queues, rate limiting, and load shedding while Pods start.
- Measure end-to-end **time-to-ready**, not just how fast HPA updates `desiredReplicas`.

A sound scaling policy accounts for the entire pipeline from load detection to ready Pod—not just the target percentage.

## 17. Stabilization, Cooldown, and Flapping

If RPS oscillates `200 -> 900 -> 250 -> 850`, chasing every short swing causes:

- Continuous Pod churn.
- Cold caches and connection churn.
- Repeated message consumer rebalances.
- Extra image pulls and scheduler overhead.
- Unstable DB connection counts.
- Higher bills paired with erratic latency.

Dampen oscillation using:

- **Stabilization windows:** Look back across historical recommendations, especially before scaling down.
- **Rate policies:** Cap Pods or percentage changed per time interval.
- **Cooldowns:** Prevent immediate scale-down after spikes per controller mechanics.
- **Hysteresis:** Separate scale-up and scale-down thresholds.
- **Smoothing:** Choose suitable metric aggregation windows.
- **Minimum replicas:** Keep baseline headroom when cold starts are slow.
- **Readiness and graceful shutdown:** Prevent premature traffic or dropped in-flight work.

Do not set excessively long cooldowns merely to hide flapping, as you will pay for idle Pods unnecessarily. Match settings to traffic cadence, boot duration, and decay rates.

## 18. KEDA and Event-Driven Autoscaling

**KEDA** scales workloads from event sources and external metrics such as queue lengths, Kafka lag, Prometheus queries, and many built-in scalers. Typical architecture:

~~~text
Queue / Prometheus / Kafka
         |
         v
    KEDA Scaler
         |
         v
External metric / HPA
         |
         v
Deployment replicas
         |
         v
    Worker Pods
~~~

Illustrative RabbitMQ worker scaler:

~~~yaml
apiVersion: keda.sh/v1alpha1
kind: ScaledObject
metadata:
  name: email-worker-scaler
spec:
  scaleTargetRef:
    name: email-worker
  pollingInterval: 30
  cooldownPeriod: 300
  minReplicaCount: 0
  maxReplicaCount: 20
  triggers:
    - type: rabbitmq
      metadata:
        queueName: email-jobs
        mode: QueueLength
        value: "100"
      authenticationRef:
        name: rabbitmq-auth
~~~

This snippet illustrates key fields; production use requires a compatible KEDA version, valid connections, `TriggerAuthentication`, permissions, and live queues. Verify exact scaler keys against your installed KEDA docs.

**Scale-to-zero** saves money during long idle periods yet incurs cold-start latency when new messages arrive. Avoid scale-to-zero when deadlines are tight or triggers are unreliable; set `minReplicaCount > 0` to keep warm workers ready.

Distinguish `pollingInterval`, `cooldownPeriod` (governing scale-to-zero delays), and HPA `behavior` (governing scaling between positive replica counts).

## 19. Combining Multiple Scaling Signals

For an API mixing CPU work and I/O waits, you might combine CPU utilization and in-flight requests:

~~~text
CPU metric recommends:          7 replicas
Concurrency metric recommends: 11 replicas
Highest valid recommendation:  11 replicas
~~~

Actual replica counts remain bounded by min/max limits, scale policies, and metric health. Add multiple metrics only when each has a clear justification; noisy metrics cause erratic scaling, and failing metrics can block scale-down.

Keep signals like p99 latency, DB timeouts, and business completion rates primarily as **guardrails and diagnostics** rather than direct control-loop inputs—scaling API replicas endlessly when the DB is down makes things worse.

## 20. Autoscaling Cannot Fix Bottlenecked Dependencies

Suppose Checkout scales from 5 to 30 Pods while its payment provider enforces a global 300 RPS quota against 900 RPS incoming demand. Even with 30 healthy Checkout Pods, at most ~300 calls/sec succeed if every request calls the provider synchronously.

Similarly, databases enforce finite connection and query limits. Thirty Pods with 40-connection pools can attempt up to 1,200 concurrent DB connections—pushing the DB deeper into overload.

Audit downstream constraints:

- DB connection acquisition wait, lock contention, CPU, IOPS, and query plans.
- External provider quotas, rate limits, and HTTP `429` responses.
- Broker partitions, hot keys, and consumer group limits.
- Network connections, DNS/NAT ephemeral ports, and egress bandwidth.
- Per-service concurrency and connection pool caps.
- Retry storms and upstream fan-out amplification.
- Shared cache saturation.

Cap `maxReplicas` in alignment with total system capacity, and protect downstreams using rate limiting, circuit breakers, backpressure, queues, batching, or caching. Good autoscaling never wrecks downstream SLOs.

## 21. Safe Scale-Down

Scaling down safely is harder than scaling up when work is in flight.

Desired flow:

~~~text
Controller reduces desired replicas
       |
       v
Pod selected for termination
       |
       v
Removed from routing for new requests
       |
       v
In-flight work completed or canceled cleanly
       |
       v
Offsets / acks / checkpoints committed per contract
       |
       v
Resources closed and process exits
~~~

HTTP/gRPC/WebSocket workloads require graceful draining, connection handling, and adequate termination windows. Queue workers must ack messages only after durable completion, backed by idempotency and redelivery if interrupted. Long batch jobs need checkpoint/resume.

Workloads holding local state, leader locks, partition leases, or Pod-attached storage cannot be scaled down like stateless processes. StatefulSets and brokers carry strict quorum and consistency rules.

## 22. Interactions Among HPA, Rolling Updates, and Canaries

During a rolling update, two Pod revisions coexist. HPA may adjust `desiredReplicas` mid-rollout, producing subtle interactions:

- If the new version has a CPU regression, HPA scales up and masks the regression.
- Old Pods drain while new Pods boot, causing temporary capacity dips.
- If the two revisions change CPU requests, average utilization becomes skewed.
- `maxSurge`, `maxUnavailable`, and HPA scale-out compete for node space simultaneously.
- Aggregated metrics obscure slower performance on a small canary slice.

Tag traces, logs, and metrics with `service.version`, deployment revision, or rollout stage. Compare per-Pod throughput, p95 latency, and business success rates across cohorts before promoting.

Never interpret "lower CPU after deploy" as an optimization win if replica count doubled—check total cost per unit of work and SLO compliance.

## 23. Multi-Layer Capacity Planning

Suppose an API runs 8 Pods, each safely handling 100 RPS (800 RPS nominal total). At 650 RPS, 150 RPS of headroom absorbs brief bursts.

If HPA tries to jump from 8 to 16 Pods while the cluster fits only 10:

~~~text
Desired Pods:   16
Schedulable:    10
Pending:         6
~~~

Verify that the node autoscaler can actually provision nodes within cloud quotas and region capacity. Node provisioning time plus Pod startup time determines spike latency.

Comprehensive capacity planning covers:

- Minimum replicas for node/AZ failure resilience.
- `PodDisruptionBudget` and topology spread constraints.
- CPU/memory requests/limits and scheduler bin-packing fragmentation.
- System-reserved capacity on nodes.
- Max Pods per node and VPC IP address limits.
- Aggregate DB and provider connections at `maxReplicas`.
- Egress traffic, load balancer, and logging costs.
- Node scale-down feasibility once traffic subsides.

Never pick `minReplicas`/`maxReplicas` from a single CPU graph—align with end-to-end system limits.

## 24. What Dashboards Should Track

| Category | Key Metrics |
|---|---|
| Autoscaler | Current vs. desired replicas, target vs. current metrics, conditions, events |
| Pods | Ready/Available/Pending/Unhealthy counts, restarts, OOMKills |
| Nodes | Allocatable capacity, Pending reasons, node provisioning duration |
| Traffic | Incoming RPS, concurrency, queue depth, lag, arrival rate |
| Performance | p50/p95/p99 latency, throughput per Pod |
| Reliability | 5xx rates, timeouts, retries, DLQ depth, data correctness |
| Dependencies | DB pool wait, provider `429`s, broker lag, network saturation |
| Cost | Requested vs. used CPU/memory, node-hours, overprovisioning waste |
| Scale lifecycle | Time-to-detect, time-to-scale, time-to-ready |
| Business | Completion rate, deadline compliance, transaction consistency |

Example incident timeline:

~~~text
14:00  RPS surges
14:01  HPA raises desired from 4 to 12
14:01  4 Pods Pending due to insufficient node capacity
14:03  New nodes become Ready
14:04  New app Pods pass readiness
14:05  p95 latency drops back down
~~~

HPA reacted promptly, yet capacity arrived too late. Improve baseline headroom, pre-warming, or node provisioning speed rather than just lowering the CPU target.

## 25. Troubleshooting Autoscaling

### 25.1. High CPU Yet HPA Does Not Scale Up

Check `scaleTargetRef`, metric pipeline health, Pod CPU requests, `maxReplicas`, HPA conditions/events, `scaleUp` policies, and whether GitOps/CI is overwriting `replicas`.

### 25.2. HPA Scales Desired Replicas Yet Pods Stay Pending

Check namespace `ResourceQuota`, Pod resource requests, scheduler events, node capacity, affinity/taints, image pulls, PVCs, PodSecurity/admission rules, and node autoscaler logs/quotas.

### 25.3. Pods Scale Up Yet p95 Latency Does Not Drop

Check dependency saturation, DB connection pools, locks, provider quotas, traffic skew, retries, cache misses, and actual per-Pod throughput. More Pods cannot cure a shared bottleneck.

### 25.4. Replicas Oscillate Continuously

Inspect metric scrape intervals, signal noise, stabilization windows, cooldowns, overly small CPU requests, startup/readiness lags, and burst cadence. Tune scaling rates deliberately instead of arbitrarily inflating cooldowns.

### 25.5. Queue Lag Does Not Shrink

Inspect partition counts, hot partitions, poison/DLQ messages, per-worker throughput, consumer rebalances, DB/provider quotas, and ack/retry loops.

### 25.6. Autoscaler Refuses to Scale Down

Check `minReplicas`, stabilization windows, stale metrics, retained JVM/cache memory, non-zero external metrics, and whether genuine backlog remains.

### 25.7. Scale-to-Zero Fails to Wake Up

Check scaler connectivity/auth, external metrics, polling intervals, queue events, KEDA/controller logs, node capacity, Pod readiness, and permissions. Never let missing metric errors masquerade as an empty queue without explicit failure handling.

## 26. Validating Autoscaling with Load Tests

A realistic test suite includes:

1. **Baseline:** Low traffic keeping replicas at minimum baseline.
2. **Ramp-up:** Gradual RPS climb measuring time from load increase to desired replicas.
3. **Burst:** Sharp traffic spike measuring SLO compliance while waiting for capacity.
4. **Sustained peak:** Prolonged high load verifying steady throughput and dependencies.
5. **Ramp-down:** Load drop testing stabilization windows and graceful shutdown.
6. **Oscillation:** Alternating traffic waves checking for flapping.
7. **Metric outage:** Interrupting metric adapters to observe HPA fallback behavior.
8. **Node shortage:** Triggering controlled Pod Pending states to verify node autoscaling.
9. **Dependency degradation:** Simulating slow DB or `429`s to confirm autoscalers do not amplify failures.
10. **Rolling update under load:** Deploying a new version mid-scaling.
11. **Long-running queue jobs:** Scaling down active workers to verify acks/checkpoints.
12. **Consumer rebalance:** Measuring lag and disruption as consumer Pod counts change.

Measure more than replica counts: track request latency, retries, time-to-ready, Pending durations, infrastructure cost, and business correctness. Spawning 20 extra Pods while users still time out means autoscaling failed its purpose.

## 27. Calculation Exercises

### Exercise 1: CPU HPA

5 current replicas at 84% average CPU against a 60% target. Ignoring tolerance and rate policies:

~~~text
desired = ceil(5 × 84 / 60) = ceil(7) = 7
~~~

If `maxReplicas: 6`, HPA caps replicas at 6. Raising max replicas requires checking node and dependency headroom.

### Exercise 2: RPS Per Pod

Incoming traffic is 1,250 RPS; benchmarks show 140 RPS/Pod meets SLO:

~~~text
desired = ceil(1250/140) = ceil(8.93) = 9
~~~

Add headroom for bursts, node loss, rolling updates, and uneven load balancing.

### Exercise 3: Queue Drain

Backlog is 1,800 jobs, arrival rate is 20 jobs/s, and each worker finishes 10 jobs/s. Target drain window is 60 seconds:

~~~text
Arrival = 20 jobs/s
Drain = 1800/60 = 30 jobs/s
Required throughput = 50 jobs/s
Required workers = ceil(50/10) = 5
~~~

If a shared dependency caps throughput at 30 jobs/s, this ideal target is impossible—either raise downstream quota or relax the deadline.

### Exercise 4: Kafka Lag

A topic has 6 partitions, the consumer group runs 6 Pods, and nearly all lag sits in 1 partition. Will scaling to 18 Pods triple throughput?

No. Partition count and hot-key skew cap parallelism. Fix key distribution, partitioning, or per-partition processing speed.

### Exercise 5: Memory Retention

A Java service holds 70% memory for 30 minutes after RPS drops near zero because caches do not evict. Will memory-only HPA scale replicas down properly?

Probably not. Measure real work demand, memory pressure/evictions, and cache retention to pick or supplement better signals.

### Exercise 6: Little's Law

Throughput is 300 RPS with 0.4 s average latency:

~~~text
L = 300 × 0.4 = 120 average concurrent requests
~~~

If a dependency slows down and pushes latency to 2 s at the same 300 RPS, `L` approaches 600. This signals growing concurrency wait—not proof that adding API Pods will speed up the dependency.

## 28. Production Checklist

- [ ] Classify workloads: CPU-bound, I/O-bound, queue, streaming, or stateful.
- [ ] Measure per-Pod throughput and startup/readiness duration under representative load.
- [ ] Pick signals that respond directly to adding replicas and use clear units.
- [ ] Configure targets, min/max replicas, scale-up/down rates, and stabilization windows.
- [ ] Base CPU/memory requests/limits on profiling and cluster policies.
- [ ] Ensure sufficient node capacity or node autoscaling headroom.
- [ ] Verify readiness, startup probes, draining, and graceful shutdown work cleanly.
- [ ] Confirm HPA/custom/external metrics flow reliably through adapters.
- [ ] Prevent GitOps/CI pipelines from overwriting HPA-managed `replicas`.
- [ ] Enforce bounds on DB connections, provider quotas, and dependency concurrency.
- [ ] Ensure queue workers handle idempotency, ack/redelivery, and checkpointing.
- [ ] Account for consumer group/partition parallelism limits.
- [ ] Emit metrics/logs/traces covering scale events and SLO health.
- [ ] Maintain dashboards for desired/current/ready/Pending replicas.
- [ ] Load-test ramps, bursts, scale-down, metric failures, and node shortages.
- [ ] Verify behavior during rolling updates/canaries and degraded dependencies.
- [ ] Document runbooks for stuck HPA, Pending Pods, flapping, and persistent queue lag.
- [ ] Evaluate cost and business correctness alongside latency and availability.

## 29. Common Mistakes

1. Slapping a 70% CPU target onto every service regardless of workload profile.
2. Omitting CPU requests, leaving CPU utilization calculations undefined.
3. Scaling strictly on latency when a database or external provider is the bottleneck.
4. Waiting for high CPU to scale when Pods take minutes to boot.
5. Setting unbounded `maxReplicas`, exhausting DB connection pools.
6. Forgetting node scaling capacity, leaving desired Pods stranded in `Pending`.
7. Scaling queues on message count alone while ignoring processing time and arrival rate.
8. Scaling Kafka consumers beyond usable partition counts.
9. Scaling cache-heavy apps on memory without accounting for memory retention.
10. Omitting stabilization/cooldowns, causing continuous Pod flapping.
11. Scaling down prematurely, dropping in-flight jobs or creating duplicate side effects.
12. Letting HPA and deployment pipelines fight over `spec.replicas`.
13. Ignoring business correctness metrics even while HTTP `200`s stay green.
14. Overlooking unavailable-metric or broken-adapter failure states.
15. Blending versions during rollouts so scale-up hides performance regressions.

## 30. Summary

**Horizontal autoscaling** adjusts Pod replica counts, **vertical autoscaling** adjusts Pod resource sizing, and **node autoscaling** expands or shrinks cluster compute capacity. For event-driven workloads, KEDA or custom/external metrics translate queue depth and lag into scaling decisions.

CPU fits CPU-bound tasks; RPS/Pod and concurrency capture API saturation; queue depth, processing rate, backlog age, and consumer lag guide workers. Adding Pods works only when work divides cleanly without hitting shared downstream bottlenecks first.

Autoscaling introduces end-to-end latency across metric scraping, decision loops, scheduling, node provisioning, image pulls, boot, and readiness. Pair scaling with headroom, stabilization, graceful shutdown, cost limits, and overload protection.

The ultimate measure of success is **SLOs and business outcomes**. Scaling from 5 to 50 Pods while p99 stays high, jobs miss deadlines, or transactions duplicate is not effective autoscaling.

**Core principle: choose signals reflecting scalable demand, set targets from measured capacity, bound scale safely, and verify that extra capacity genuinely improves user outcomes.**

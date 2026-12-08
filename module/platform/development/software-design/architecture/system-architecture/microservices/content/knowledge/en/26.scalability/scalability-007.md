# Autoscaling Lag and Pre-Warming for Traffic Surges in Microservices

> **Topic:** Software Design Architecture → System Architecture → Microservices → Scalability.
>
> **Central question:** Autoscaling can add replicas or infrastructure, yet it does not act instantaneously. How do you keep a service responsive when load rises faster than detection and provisioning speed? When do you need warm capacity reserves, scheduled scaling, demand forecasting, resource pre-warming, or load shedding?

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the differences between **reactive autoscaling**, **scheduled/predictive scaling**, **provisioned headroom**, and **overload protection**.
2. Break down every component of scale-up lag: metric collection time, evaluation windows, control loops, scheduling, node provisioning, image pulls, app startup, warm-up, and endpoint propagation.
3. Estimate replica counts needed for baseline load, peak load, and node/AZ loss scenarios; determine when scaling must start ahead of peaks.
4. Select appropriate HPA/KEDA or custom metrics: CPU, memory, requests in flight, RPS, queue age, backlog, and processing latency.
5. Design pre-scaling strategies that are bounded, self-reverting, measurable, and do not make the service wholly dependent on forecasts.
6. Combine autoscaling with rate limiting, backpressure, bounded queues, retries, circuit breakers, and graceful degradation.
7. Verify scalability with load tests covering **ramp, spike, burst, steady peak, and recovery** profiles, rather than watching replica counts alone.
8. Identify scenarios where autoscaling fails despite a working controller: Pending Pods, missing quotas, DB overload, stale metrics, flawed readiness, connection storms, and node pool limits.
9. Establish dashboards/SLOs, playbooks, and deployment checklists for services with seasonal, campaign-driven, or spiky traffic.

The thresholds and configurations below are **conditional examples**. Single-Pod capacity, metric cycles, HPA traits, node provisioner permissions, startup behavior, and Kubernetes versions must be validated on your live system.

## 2. Scenario: Traffic Surges Fast, HPA Reacts Slowly

Suppose Order Service averages 500 requests/second (RPS), yet when a promotion starts, traffic jumps to 3,000 RPS within 30 seconds.

~~~text
Traffic
3,000 RPS │              ╭──────────────────────────
          │             ╱
          │            ╱
  500 RPS ├───────────╯
          └─────────────────────────────────────► time
                        T0: flash sale starts

Ready Pods
       30 │                               ╭──────
          │                          ╭────╯
       10 ├──────────────────────────╯
          └─────────────────────────────────────► time
                        ↑ lag before capacity increases
~~~

The autoscaler sees CPU climb, yet still needs time for:

1. The metrics pipeline to record CPU and deliver data to the controller.
2. The autoscaler to compute desired replicas and update the Deployment.
3. The scheduler to find nodes with sufficient resources.
4. The node pool to spin up VMs if the cluster lacks room.
5. The container runtime to pull images.
6. The Spring Boot/JVM application to boot.
7. The app to connect to dependencies, initialize caches/connection pools, and pass startup/readiness.
8. Endpoints/service mesh/load balancers to recognize the new Pod as eligible.
9. Live traffic to actually route to the new Pod.

In the meantime, existing Pods can saturate: p95/p99 spikes, requests queue, timeouts and retries amplify incoming load further. Inspecting only after the peak and seeing HPA at 30 replicas misses the window during which thousands of customers failed.

**Conclusion:** an autoscaler is a **feedback controller with lag**, not an instant capacity source. Design to **survive the scaling wait window** or **provision capacity before load arrives**.

## 3. Scaling Layers and When Capacity Actually Appears

### 3.1. Application Replica Scaling

Horizontal Pod Autoscaler (HPA) or a similar controller adds running replicas of a service. If nodes already have free CPU/memory/IPs and cached images, new Pods can become Ready relatively quickly. If a JVM app takes significant time to boot and warm up, lag can still be substantial.

### 3.2. Node/Cluster Scaling

Cluster Autoscaler, a node auto-provisioner, or equivalent infrastructure adds machines when Pods go unschedulable. This step can include creating VMs, booting the OS, registering nodes, configuring networking, daemonsets, storage/CSI, and pulling images. It is typically slower than placing Pods onto existing nodes.

### 3.3. Database and Dependency Scaling

Adding 20 Order Pods increases connections and downstream calls. Databases, Redis, brokers, Inventory, or Payment APIs do not automatically scale in sync. If the DB is the bottleneck, adding app Pods can overload the DB further.

### 3.4. Global/Region/AZ Capacity

Some workloads need extra nodes in healthy Availability Zones (AZs), or regional expansion ahead of campaigns. Quotas, VM families, subnet IPs, and cloud capacity can block provisioning even when the autoscaler requests correctly.

### 3.5. What "Scaled" Truly Means

Distinguish:

- **Desired:** controller wants more replicas.
- **Scheduled:** Pod has an assigned node.
- **Running:** container/process has started.
- **Ready:** Pod is permitted to receive traffic per readiness.
- **Serving:** Pod is actively handling requests.
- **Warm and productive:** Pod has warmed caches/JIT/connections and operates at target throughput/latency.

For customer SLOs, what matters is **useful serving capacity**, not desired replicas or Running containers.

## 4. Decomposing Scale-Up Lag

A simple model:

~~~text
T_total = T_signal + T_decision + T_schedule
        + T_provision + T_startup + T_warmup
        + T_route
~~~

In practice phases can **overlap**, so this sum is a critical-path estimation model, not a strict equality. More accurately, measure timestamps from **when load starts rising** until **added capacity becomes effective**.

| Component | Symptom | Common Causes | How to Reduce |
| --- | --- | --- | --- |
| Signal collection | RPS/CPU rises before metrics reflect it | Scrape intervals, metric windows, pipeline lag | Choose suitable metrics/windows, measure sample age |
| Scale decision | Metrics are high but desired has not risen | Sync loops, tolerance, stabilization/policies | Tune HPA behavior carefully |
| Scheduling | New Pods stay Pending | Lack of nodes, affinity, spread, quotas | Reserve nodes/IPs, inspect scheduler events |
| Node provisioning | Nodes do not appear | Cloud capacity, quotas, boot/registration | Warm nodes, min node pools, quota prep |
| Image pull | Pods wait on pulls | Large images, slow registry, auth | Slim images, local registry, proper pre-pulling |
| App startup | Container Running but not Ready | JVM boot, migrations, startup probes | Optimize boot, separate migrations, tune startup |
| Warm-up | Ready but poor latency | Cold caches, JIT, DB pools, TLS | Controlled warm-up and proper readiness |
| Route propagation | Pod Ready but RPS is 0 | Service endpoints, ingress/mesh caches, LB | Measure endpoint propagation and routing policies |

**Do not assume all phases add sequentially.** Node boot can start while multiple Pods are Pending; images may be cached; traffic routing on some platforms reacts almost immediately after readiness. Timestamp telemetry is your source of truth.

### 4.1. Example Timeline

A hypothetical incident:

~~~text
T+00s  Traffic surges abruptly.
T+20s  CPU/RPS metrics reflect pressure.
T+35s  HPA raises desired from 10 → 24.
T+40s  8 Pods schedule on existing nodes; 6 Pods Pending.
T+65s  8 new Pods Running; some become Ready.
T+90s  Additional node joins cluster.
T+115s Remaining 6 Pods scheduled and started.
T+135s All new Pods Ready.
T+155s Cache/connection warm-up and routing stabilize.
~~~

**Operational scale-up lag is ~155 seconds** in this example. If a spike only lasts 45 seconds, scaling arrives after the peak; HPA still aids subsequent recovery, but fails to protect users during the surge.

## 5. Reactive Autoscaling vs. Proactive Scaling

| Approach | Driven By | Pros | Limits |
| --- | --- | --- | --- |
| **Reactive** | Live CPU, queues, RPS, custom metrics | Adapts to unknown loads | Has lag; may react after errors occur |
| **Scheduled** | Campaign calendars, batches, peak hours | Builds capacity before known events | Costs money if schedule is wrong or event canceled |
| **Predictive** | Time-series, seasonality, trend forecasts | Proactive ahead of recurring loads | Forecast error, concept drift, missing data |
| **Static headroom** | Pre-running spare Pods/nodes | Absorbs bursts instantly within reserve | Pays for idle resources |
| **Warm pool / warm nodes** | Pre-staged or near-ready infrastructure | Cuts provisioning lag | Not zero lag; incurs operational cost |
| **Traffic shaping** | Bounding admitted load | Protects core services when capacity lacks | Some requests delayed or rejected |

Practical architectures typically combine: **baseline headroom + dynamic autoscaling + scheduled pre-scaling for known peaks + overload protection for demand exceeding forecasts**.

### 5.1. Scheduled Does Not Replace Reactive HPA

If a sale starts at 20:00, raise `minReplicas` at 19:55 or earlier based on measured lead time. If sale traffic beats forecasts, HPA still scales up within `maxReplicas`; if lower, policies lower `minReplicas` afterward.

Good scheduled pre-scaling acts as **a minimum floor for a defined window**, rather than locking exact replica counts and disabling load-based adjustments.

### 5.2. Predictive Scaling Needs Fallbacks

Forecasting models can spot recurring evening or Monday peaks. Yet unexpected flash sales, viral ads, cross-region failovers, or retry storms deviate from historical data. Keep reactive controls, load shedding, and quota guardrails intact.

## 6. Incoming Demand vs. Serving Capacity

### 6.1. Offered, Admitted, and Completed Traffic

Key terms:

- **Offered load (λ):** request rate arriving from clients or producers.
- **Admitted load:** portion the system decides to accept.
- **Completed throughput (μ):** rate of work finished with deterministic outcomes.
- **Rejected/throttled:** portion turned away by policy or overload.
- **Backlog:** requests/jobs waiting in bounded queues.

If λ rises while μ lags, backlogs and wait times grow until extra capacity arrives or load limits kick in.

### 6.2. Example Queue Growth While Waiting for Scale

Suppose producers send 1,000 messages/second while workers complete only 700 messages/second. Assuming zero drops and constant rates for 120 seconds:

~~~text
Backlog growth = (1,000 − 700) × 120 = 36,000 messages.
~~~

If every message must finish within 30 seconds, waiting 120 seconds for autoscaling violates requirements even if the backlog drains afterward. Use **deadline SLOs**, higher baseline workers, intake limits, or priority processing.

Queue length alone does not reveal severity; check **oldest message age, throughput, retries/DLQs, and business completion limits**.

### 6.3. Little's Law and Concurrency

In a relatively stable system:

\[
L = \lambda W
\]

Where:

- $L$: average work items in the system.
- $\lambda$: average throughput.
- $W$: average time each item spends in the system.

If a service completes 500 RPS with 0.2 s mean latency:

\[
L = 500 \times 0.2 = 100.
\]

If latency rises to 0.8 s at constant 500 RPS, expected concurrency climbs to ~400. When thread/connection pools hold only 150, pending work and timeouts surge quickly.

The formula reflects **steady-state averages**. Short bursts, retries, drops, unbounded queues, and tail latency require separate observation.

## 7. SLO-Based Capacity Planning, Not Max-CPU Planning

Suppose Order Service was load tested:

- One Pod completes **200 RPS** before p95 latency begins breaching target.
- Operations chooses a **70%** target utilization for headroom.
- Planning capacity per Pod is therefore $200 \times 0.70 = 140$ RPS.
- Expected baseline load is 800 RPS; expected peak is 2,000 RPS.

### 7.1. Pods for Baseline Load

\[
N_{\mathrm{base}}=\left\lceil \frac{800}{140} \right\rceil=6.
\]

### 7.2. Pods for Expected Peak

\[
N_{\mathrm{peak}}=\left\lceil\frac{2,000}{140}\right\rceil=15.
\]

Thus holding strictly 6 baseline Pods and only scaling once peak hits forces waiting on at least 9 extra Pods while the service saturates.

### 7.3. Headroom Required to Absorb Bursts

Suppose you must immediately absorb a 1,500 RPS burst before new Pods become Ready:

\[
N_{\mathrm{warm}}=\left\lceil\frac{1,500}{140}\right\rceil=11.
\]

Keeping 11 warm Pods helps meet this burst example; HPA scales toward 15+ if high load persists. Still verify dependency capacity, even traffic distribution, node capacity, and AZ-failure conditions.

### 7.4. Losing One AZ Scenario

To serve 2,000 RPS **even when the largest AZ goes down**, with each Pod safely handling 140 RPS, at least 15 surviving Pods are needed. Across three evenly balanced AZs with 8 Pods each:

~~~text
Total pods = 24
Largest AZ = 8 pods
After one AZ fails = 16 pods
Safe capacity = 16 × 140 = 2,240 RPS
~~~

This covers Order tier capacity under assumptions. DB, broker, ingress, Inventory, and Payment must also sustain 2,000 RPS under AZ failure. Never equate Pod capacity with full checkout-chain capacity.

### 7.5. Do Not Size Capacity from 100% CPU

A Pod can breach p95 latency SLO at 55% CPU due to DB locks, remote calls, or GC. Use throughput measured under **end-to-end SLO compliance and sustained operation**, not peak throughput when latency/timeouts have already degraded.

## 8. Choosing Pre-Scale Timing from Lead Time

Suppose a flash sale starts at 20:00. Observed timings:

| Phase | Example Duration |
| --- | ---: |
| HPA detection and decision | 25 s |
| Scheduling when nodes have room | 10 s |
| Provisioning new nodes when full | 90 s |
| App/container startup | 35 s |
| Cache/JIT/connection warm-up | 40 s |
| Propagation/route stabilization | 10 s |

Some steps overlap, yet suppose end-to-end measurement from "scale requested" to "new Pods serving steadily" reaches **120–180 seconds** when new nodes are needed. Pre-scaling should begin **earlier than measured lead time**, plus a safety margin for variance:

~~~text
T_pre_scale_start
    ≤ T_expected_peak_start − (T_lead_p95 + T_safety_margin)
~~~

For example, $T_{\mathrm{lead,p95}}=150\text{s}$ and 90 s safety margin: start pre-scaling no later than **19:56** for a 20:00 peak.

**Do not blindly reuse 19:56 for every event.** Measure p95/p99 lead time from live telemetry, and check per-AZ dependencies/quotas.

### 8.1. Warm-Up Time Is Part of the Plan

A Pod passing Readiness in 20 seconds may still take 90 seconds for caches and JVM JIT to reach steady performance. Pre-scaling too close to the hour gives the right replica count on paper while p95 still suffers. Warm-up can include:

- Rate-limited, safe cache pre-loading.
- Initializing connection pools/HTTP clients.
- Running controlled internal requests along hot paths.
- Completing initialization/migrations or configuration loads.
- Ensuring the app can serve business requests within SLO before taking full traffic.

Avoid "synchronized warm-up storms" that stampede DBs/caches. Enable readiness once baseline serving capability is reached, without blocking rollouts on 100% cache fill if that risks deadlocking deployments.

## 9. Reactive Scaling: Which Signal to Choose?

### 9.1. CPU Utilization

Pros: measurable across runtimes and natively supported by HPA. Fits when throughput and CPU correlate well.

Cons:
- Services waiting on network or DB show low CPU while saturated.
- CPU utilization in HPA depends on resource requests.
- CPU throttling and GC can obscure behavior.
- CPU rises after traffic has already piled onto Pods.

CPU is a useful signal, **not a universal proxy for user health**.

### 9.2. Memory Usage

Memory does not always scale linearly with request load. JVMs often retain heap/caches after traffic drops; memory-based scaling may scale down very slowly or fail to reflect sudden demand.

Prevent OOMs via requests/limits, heap tuning, and monitoring, not replica scaling alone.

### 9.3. RPS

RPS predicts load more directly than CPU for HTTP services, yet requires measuring:

- Offered RPS at the edge to see unserved demand.
- Admitted/served RPS to see backend-routed volume.
- Per-operation cost, since 1 RPS of checkout does not equal 1 RPS of health checks.
- Retries, because outbound attempts can outpace user demand.

Do not scale solely on service-level RPS downstream of a rate limiter blocking most demand: internal dashboards look "normal" while customers receive 429s.

### 9.4. In-Flight Requests / Concurrency

Active or outstanding request counts reflect pressure directly when latency climbs. Useful for services bounded by concurrency/thread pools, though requiring paired timeouts, queues, and workload-cost awareness.

If traffic drops because the service rejects requests aggressively, in-flight may look low despite terrible user experience; pair with user-facing SLI alerts.

### 9.5. Queue Length and Lag

Suited to workers. Yet queue length must be combined with:

- Publish/consume rates.
- Processing time.
- Oldest message age.
- Active worker count.
- Deadlines and DLQs.
- Consumer partitions/ordering/quorums.

Targeting overly high concurrency can crash databases or providers. Rising queue depth can reflect **a broken downstream**, not a shortage of workers.

### 9.6. Latency and Error Rate

Latency/errors are **SLO and overload signals**, rarely good direct scaling triggers by themselves. If errors stem from bad config, adding Pods fixes nothing. If latency comes from a slow shared DB, adding Order Pods slows the DB further.

Use them as guardrails, alerts, and scaling validation; diagnose root cause before letting controllers auto-scale on errors.

## 10. Kubernetes HPA: Principles to Understand

HPA is a controller that periodically polls supported metrics, computes desired replicas for a target, and applies policies. For utilization metrics, the rough idea is:

\[
desiredReplicas = \left\lceil currentReplicas \times
\frac{currentMetricValue}{desiredMetricValue}\right\rceil.
\]

This formula illustrates control intuition. Real implementations include tolerance, missing-metric handling, startup delays, min/max caps, and scale policies, so outcomes do not always match manual math exactly.

### 10.1. Example HPA Configuration

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: order-service-hpa
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: order-service
  minReplicas: 6
  maxReplicas: 40
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 60
  behavior:
    scaleUp:
      stabilizationWindowSeconds: 0
      selectPolicy: Max
      policies:
        - type: Pods
          value: 8
          periodSeconds: 60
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

How to read this:

- `minReplicas: 6` maintains baseline replicas while controller and cluster operate.
- `maxReplicas: 40` caps desired count, without guaranteeing node room for 40 Pods.
- 60% CPU target requires sensible resource requests.
- Scale-up policies let the controller scale aggressively within declared bounds; **they do not make new Pods Ready instantly**.
- Scale-down stabilization and rate limits curb oscillation during brief dips.
- Values 6, 40, 60%, and 300 s are illustrative starting points; adjust for bursts, latency/cost, and dependencies.

**Concurrent control warning:** if a scheduled controller patches replica counts, HPA keeps reconciling against `minReplicas`/metrics. Maintain **one clear source of control** for desired/min replicas; avoid scripts patching replicas while HPA keeps reverting them.

### 10.2. Scaling Policies Do Not Replace Node Capacity

Even when HPA desired jumps from 6 to 20 in seconds, the scheduler leaves 14 Pods Pending if CPU, memory, taints/tolerations, valid AZs, or IP addresses are exhausted.

### 10.3. Scale Up Fast, Scale Down Slowly

A common strategy scales up decisively to protect SLOs and scales down cautiously to avoid flapping under noisy traffic.

However, scaling down too slowly wastes money; scaling up too fast can breach DB quotas. Measure actual outcomes rather than trusting neat-looking policies.

## 11. Kubernetes Deployment Design for Quality Scale-Up

Illustrative multi-AZ Java service deployment:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-service
spec:
  replicas: 6
  selector:
    matchLabels:
      app: order-service
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 2
      maxUnavailable: 1
  template:
    metadata:
      labels:
        app: order-service
    spec:
      terminationGracePeriodSeconds: 40
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: order-service
      containers:
        - name: order
          image: registry.example.org/order-service:2.0.0
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: "300m"
              memory: "512Mi"
            limits:
              memory: "1Gi"
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 5
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            failureThreshold: 3
~~~

Conceptually:

- **Request resources:** scheduler places Pods by requests; HPA CPU typically measures utilization against requests.
- **Topology spread:** avoids piling all Pods in one AZ, using `ScheduleAnyway` here to avoid blocking scheduling when one zone lacks capacity.
- **Startup probe:** gives the app valid boot time before liveness kills it prematurely.
- **Readiness:** admits Pods into traffic only after required initialization passes per policy.
- **Rolling update:** temporarily creates extra Pods beyond old replica count; reserve capacity for `maxSurge`.
- **Termination grace:** gives in-flight work a chance to finish.

Actuator endpoints must be enabled on the right port. Never make liveness check remote dependencies, or a database outage can restart every Pod simultaneously.

### 11.1. Overly Permissive Readiness

If readiness returns 200 as soon as the HTTP server binds while caches/JIT are cold, traffic hits cold Pods and spikes p95. Distinguish **Ready** from **warm capacity**. Use progressive traffic shifting or controlled warm-up before taking full load.

### 11.2. Overly Strict Readiness

If readiness checks every non-essential dependency, an outage in notification service turns Order Pods NotReady even when checkout could run in degraded mode. During scaling, all new Pods get stuck; define mandatory dependencies per business contract.

### 11.3. Pod Distribution and Nodes Both Matter

HPA adds 12 Pods, yet the scheduler packs them onto one node/AZ due to constraints or capacity. Losing that node/AZ removes far more capacity than planned. Monitor Ready replicas per node/zone, not just total count.

## 12. Scheduled Pre-Scaling for Known Events

Suppose a flash sale starts at **20:00** and ends around 22:00; product/marketing provides the schedule.

A sample plan:

~~~text
19:40  Verify health, quotas, DB capacity, and metrics ingestion.
19:50  Start ramping warm replicas/nodes.
19:55  Sufficient Ready + warm capacity; run synthetic checks.
20:00  Flash sale begins; HPA remains free to scale higher.
20:00–22:00  Monitor SLOs, traffic, queue age, saturation.
22:15  Once traffic stabilizes, step down minReplicas.
22:30+ Monitor scale-down and connection draining.
~~~

Exact lead timing must come from measured **p95/p99 lead time**, not a 10-minute guess. If node provisioning takes 15 minutes during cloud VM shortages, start earlier.

### 12.1. Managed `minReplicas` Adjustments

Options include:

- GitOps/manifests controlled by a scheduled controller with clear ownership.
- Native scheduled scaling features of the orchestration platform.
- Tools like the KEDA Cron scaler if installed and configured properly.
- Internal workflows raising minimum desired capacity on schedule with audit logs and rollback.

**Avoid:** a CronJob patching Deployment `replicas` while HPA simultaneously manages `replicas` without conflict resolution. HPA will overwrite it or oscillate.

### 12.2. KEDA Cron Trigger Concept

Some stacks support Cron scalers setting **minimum desired replicas per time window** alongside other triggers. Verify timezones, start/end boundaries, daylight-saving behavior if applicable, and out-of-window semantics. Confirm exact CRDs and versions against your running KEDA release.

Policy-level example:

~~~text
Service: order-worker
Normal minimum: 3 replicas
From 19:50 to 22:20 local schedule time:
    Maintain at least 20 replicas
Beyond scheduled minimum:
    Allow reactive scaling up to 50 replicas
After window:
    Return to normal minimum if metrics/SLO permit
~~~

This schedule is an illustrative plan, not a substitute for backups when forecasts miss.

### 12.3. Forgetting Scale-Down After the Event

Scheduled scaling without expiration/ownership leaves high Pod/VM counts running after the sale, burning budget. Include rollbacks, TTL/end schedules, approvals, monitoring, and checks ensuring scale-down drops no active job state.

## 13. Predictive Scaling: Forecast, Don't Trust Blindly

Forecasts can draw from:

- Historical traffic by hour/day/week.
- Campaign calendars, holidays, product launches.
- Pre-registered/expected checkout users.
- Message arrival rates or producer schedules.
- Leading indicators, e.g., add-to-cart surges preceding checkout.
- Approved, data-validated business signals.

Compute desired warm capacity:

\[
N_{\mathrm{forecast}} =
\left\lceil \frac{\widehat{RPS}_{\mathrm{peak}} \times \mathrm{safetyFactor}}
{C_{\mathrm{safe,pod}}} \right\rceil.
\]

If predicted peak is 1,800 RPS, safety factor 1.2, and safe Pod capacity 140 RPS:

\[
N_{\mathrm{forecast}} = \left\lceil 2,160/140 \right\rceil = 16.
\]

Choose safety factors from forecast error and cost, rather than defaulting to 1.2.

### 13.1. Leading Indicators

A spike in "users viewing products" can foreshadow checkout spikes minutes later. If correlation holds, it helps pre-scale Order ahead of checkout. Correlations shift with UI changes, campaigns, or bots; verify continuously against live metrics.

### 13.2. Model Drift and Anomalies

Traffic patterns shift when:

- Products expand to new markets.
- Heavy endpoints are added or business flows change.
- Regional outages shift traffic across regions.
- API clients change retry policies.
- Bot/abuse traffic spikes.
- Metric collection changes.
- Releases alter CPU/throughput per Pod.

Track forecast errors, cap maximum scale, and retain reactive scaling/load shedding when forecasts under- or over-shoot reality.

### 13.3. Two-Sided Errors

- **Under-forecast:** insufficient capacity; queues/p99/errors climb.
- **Over-forecast:** wasted cost; may consume nodes/DB connections and starve other services.
- **Bad timing:** enough scale arrives after the peak has passed, defeating pre-scaling.

Evaluate forecasts by **capacity available before demand**, not merely generic RPS MAE/MAPE.

## 14. Warm Capacity and Warm Pools

### 14.1. Warm Pods

Keep more Ready Pods running than baseline demand requires. This is the simplest way to absorb short bursts, especially with slow startups.

Trade-off: consumes CPU/memory and may open DB connections before traffic arrives. Balance warm reserves by SLO and cost.

### 14.2. Warm Nodes

Keep nodes with spare resources so Pods schedule immediately without VM boots. Implemented via node pool min size, low-priority overprovisioning placeholder Pods, or cloud warm-pool features.

**Note:** a Pod Pending solely for CPU can schedule once low-priority placeholders are preempted, yet priority/preemption logic must avoid disrupting other workloads. Operate this technique carefully.

### 14.3. Image Caching

Keep images slim, layers stable, and registries close to the cluster to cut pull lag. Pre-pulling images requires managing disk, security, tags/digests, and versions—never run stale code just because an image was cached.

### 14.4. Application Warm-Up

Warm-up tasks:

- JIT/class loading, framework initialization.
- Connection pools to DB/HTTP endpoints.
- Configs, routing tables, schema/serialization caches.
- Broker connections and consumer subscriptions.
- Bounded hot-data caches.
- TLS/DNS initialization.

Warm-up should **bound concurrency** so 100 new Pods do not simultaneously open 30 DB connections each, creating 3,000 connections before serving a single request.

### 14.5. Lazy Initialization Is Not Always Helpful

Lazy init shrinks Kubernetes startup time by pushing latency onto the first live request. With tight p99 SLOs, test **first-request latency**, pre-initialize hot paths, or hold readiness until baseline readiness is met.

## 15. Warm Capacity Cannot Replace Overload Protection

Even with accurate pre-scaling, unexpected events can jump 10x or a shared database can degrade. Keep protections:

### 15.1. Rate Limiting and Admission Control

Cap incoming requests by user, tenant, operation, or live capacity. Distinguish offered load from admitted load. If the gateway returns heavy 429s, Order traffic looks low while user impact is huge; SLIs must reflect contractual rejections.

### 15.2. Bounded Queues and Backpressure

Unbounded queues look like "zero dropped requests" until latency breaches SLAs, memory balloons, and processes crash. Bounded queues, deadlines, DLQs, and backpressure keep resources stable.

### 15.3. Concurrency Limits and Bulkheads

Cap outstanding calls to DB/Payment. If Payment slows, prevent it from consuming all Order threads and connection pools. Reject or degrade non-essential calls where contracts allow.

### 15.4. Retry Budgets

Every retry counts as **new work** downstream. When capacity is scarce, 3 retries per timeout multiply load and prolong incidents. Enforce bounded retries with jitter, deadlines, and mandatory idempotency keys on side effects.

### 15.5. Circuit Breakers and Fallbacks

Circuit breakers stop hammering failing dependencies. Fallbacks count as success only if they satisfy business contracts; never return HTTP 200 for an unconfirmed critical transaction and call it healthy.

### 15.6. Task Prioritization

Under scarce capacity, prioritize confirmed checkouts over product recommendations or marketing emails if product contracts allow. Separate queues/pools or priority policies to prevent starving lower-priority work indefinitely.

## 16. Do Not Scale Faster Than Dependencies Can Handle

Suppose each Order Pod opens up to 30 DB connections. With 10 Pods:

~~~text
10 pods × 30 max connections = 300 theoretical connections.
~~~

Scaling to 40 Pods:

~~~text
40 × 30 = 1,200 potential connections.
~~~

Yet the database only grants ~500 connections to this app. Scaling up triggers connection acquisition failures, timeouts, or overload before throughput rises.

Ensure:

- Per-Pod pool caps sized against maximum replica count.
- Connection proxies/poolers where appropriate.
- Concurrency caps on expensive queries.
- Monitoring of DB active/pending connections and slow queries.
- Assessment of cache miss surges when new Pods start cold.
- Scaling dependencies or cutting work per request.
- Load testing with real replica and connection topologies.

**Autoscaling a service requires a capacity budget across all mandatory dependencies.**

### 16.1. Shifting Bottlenecks

After adding Order Pods, the bottleneck can shift from Order CPU to DB, then to Inventory or Payment quota. Optimizing a single tier rarely satisfies end-to-end throughput goals.

### 16.2. Worker Scaling and Partition Limits

A Kafka consumer group has a fixed partition count; scaling consumers past partitions leaves idle consumers without adding throughput. For ordered or single-threaded per-key processing, inspect partition/key distributions rather than only adding Pods.

### 16.3. Network and Cloud Quotas

Spare CPU does not guarantee sufficient IP addresses, ephemeral ports, NAT capacity, DNS throughput, disk IOPS, or API provider quotas. Track infrastructure ceilings during peak scenarios.

## 17. Rolling Deployments Coinciding with Traffic Peaks

Sale windows can overlap deployments. Rolling updates spin up V2 Pods and drain V1 while the autoscaler adds replicas. Risks:

- V2 Pods start cold, unwarmed.
- `maxSurge` demands extra node capacity.
- `maxUnavailable` reduces Ready Pods.
- Mixed versions carry incompatible APIs/schemas.
- DB migrations acquire locks right at peak traffic.
- Cache invalidations spike query loads.
- New versions consume more CPU or memory than old ones.

Risk-based recommendations:

1. Avoid major rollouts right before highly sensitive events if your org uses freeze policies.
2. Finish pre-scaling and warm-up ahead of peaks.
3. Canary V2 on representative traffic and verify SLOs.
4. Ensure rollouts preserve minimum available capacity.
5. Do not rely on instant scale-up to replace capacity removed by a rolling update.
6. Maintain a rollback plan that preserves database schema/event compatibility.

**Never treat deployment freezes as the only tool.** Urgent security patches may require peak-hour rollouts; manage capacity, risk, and monitoring tightly when doing so.

## 18. Scale-Down Also Has Lag and Risk

After peaks, CPU/RPS falls. Scaling down too quickly risks:

- Interrupting unfinished async queues/jobs.
- Killing active long requests or streams.
- Evicting warm caches that must re-warm if traffic bounces back.
- Load balancers still routing to terminating Pods.
- HPA oscillating around thresholds.
- KEDA/workers scaling too low and spiking backlog age.

Therefore use **cooldowns/stabilization**, graceful shutdown, appropriate `minReplicas`, and traffic/queue checks before removing replicas.

### 18.1. Cost vs. Availability

Keeping warm capacity longer lowers risk at higher cost. Measure:

- Extra Pod-hours/node-hours spent on headroom.
- Error budget preserved.
- p95/p99 and rejected requests during spikes.
- Unnecessary scaling events from bad forecasts.
- DB/Redis connection costs or cache usage.
- Cross-zone infrastructure costs.

A sound pre-scaling plan delivers **sufficient capacity before peaks, timely scale-down afterward, and zero disruption when removing replicas**.

## 19. Observing the Entire Scale-Up Journey

Watching CPU and replica counts alone is insufficient. A dashboard should cover:

| Group | Signals | Question |
| --- | --- | --- |
| User experience | Good request ratio, 5xx/429, p95/p99, business failures | Are customers impacted? |
| Demand | Offered RPS, checkout intent, producer rate | How much did real demand grow? |
| Supply | Desired/Current/Ready/Available Pods | How do desired and live capacity differ? |
| Scheduling | Pending Pods, scheduler reasons, AZ distribution | Missing resources or constraints? |
| Node | Node count/Ready, provisioning time, IP/quotas | How fast is infrastructure expanding? |
| Startup | Startup duration, image pulls, readiness lag | Which boot phase is slow? |
| Warm-up | First-request latency, cache hits, DB connection acquisition | Do Ready Pods handle load well? |
| Runtime | CPU throttling, GC, threads, in-flight | Which resource nears saturation? |
| Dependencies | DB pool pending, broker lag, provider 429s | Where is the post-scale bottleneck? |
| Resilience | Retry attempts, circuit states, load shed rates | Did scale-up trigger amplification? |
| Economy | Replicas/node-hours, unused capacity | Is headroom oversized? |

### 19.1. Key Timestamps to Record

Record for every scale-up:

~~~text
T0  demand threshold crossed
T1  metric visible to autoscaler
T2  desiredReplicas increased
T3  new Pod created
T4  Pod scheduled
T5  node ready (if newly provisioned)
T6  container started
T7  Pod Ready
T8  first useful request served
T9  observed throughput/latency stable
~~~

From these, isolate:

- **Detection delay:** T1−T0.
- **Controller delay:** T2−T1.
- **Placement/provision delay:** T6−T2 along the relevant path.
- **Warm-serving delay:** T9−T6.
- **Total effective lead time:** T9−T0.

Do not measure only from HPA scale event to Pod Running, which ignores detection lag and warm-up.

### 19.2. Exemplars, Logs, and Traces

Metrics confirm behavior at scale. Scheduler, HPA, and node provisioner logs/events explain why steps slowed down. Traces of high-p99 requests pinpoint DB pools, cache misses, or downstream retries.

Never put `requestId`, `userId`, or raw URLs into high-cardinality metric labels; use access-controlled traces/logs for request-level identity.

## 20. Example PromQL Queries

Metric names here are **illustrative**; verify against actual exporters.

### 20.1. Service-Level RPS

~~~promql
sum(
  rate(http_server_requests_seconds_count{
    job="order-service",
    uri!~"/actuator.*"
  }[5m])
)
~~~

Use offered RPS at the gateway to spot demand blocked by rate limiting upstream of the service. During very short spikes, a 5-minute window smooths peaks; inspect 30s–1m windows depending on scrape interval and sample counts.

### 20.2. HTTP 5xx Ratio

~~~promql
sum(rate(http_server_requests_seconds_count{
  job="order-service",
  status=~"5.."
}[5m]))
/
clamp_min(
  sum(rate(http_server_requests_seconds_count{
    job="order-service"
  }[5m])),
  1e-9
)
~~~

Numerator/denominator must share the exact same scope. Clamping prevents division by zero, yet can make zero-traffic periods look meaningful; alerts must handle low traffic and missing metrics.

### 20.3. p95 Latency

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_requests_seconds_bucket{
      job="order-service"
    }[5m])
  )
)
~~~

Requires classic histogram buckets enabled. Result estimates over aggregated distributions; never average per-Pod p95s. If metrics export as native histograms or different namespaces, adapt queries accordingly.

### 20.4. Desired vs. Available Pods

Assuming Kubernetes exporter provides matching metrics:

~~~promql
kube_deployment_spec_replicas{
  namespace="production",
  deployment="order-service"
}
~~~

~~~promql
kube_deployment_status_replicas_available{
  namespace="production",
  deployment="order-service"
}
~~~

A prolonged wide gap after scaling indicates scheduling, startup, readiness, or node-provisioning issues. Inspect Pod/Node events to classify.

### 20.5. Queue Age and Rate

Assuming custom worker metrics:

~~~promql
queue_oldest_message_age_seconds{queue="order-events"}
~~~

~~~promql
sum(rate(queue_messages_processed_total{
  queue="order-events"
}[5m]))
~~~

These `queue_*` names are illustrative and require instrumentation. Growing queue length/lag means little without processing throughput and deadlines.

## 21. Alerts When Autoscaling Falls Behind

Useful alert rules once calibrated to the workload:

| Alert | Suggested Condition | Action Needed |
| --- | --- | --- |
| User-facing SLO burn | Bad event ratio breaches SLO across multiple windows | Handle incident by user impact |
| Desired ≫ Available | Gap persists longer than expected p95 lead time | Inspect scheduler/nodes/quotas/startup |
| Pending Pods | Pods Pending for insufficient resources/constraints | Inspect resources, IPs, AZs, affinity |
| Max replicas with high saturation | HPA at max while p95/errors degrade | Check capacity/dependencies, shed load |
| Node provisioning lag | VMs/nodes slow to join cluster | Check cloud capacity, quotas, subnets |
| Startup/warm-up regression | Pods Ready slower than baseline | Inspect image, JVM, cache, DB |
| DB overload post-scale | Connection pending/timeouts rise with replicas | Trim pools/requests, fix DB bottleneck |
| Queue deadline risk | Oldest message age approaches deadline | Scale workers if safe, or apply backpressure |
| Missing telemetry | Metric scrape/collector outage | Do not trust "zero error" charts |
| Prolonged overprovisioning | Warm replicas left running post-campaign | Check schedules/cooldowns and cost |

**Alerts must point to actions.** Do not page solely on 70% CPU for a few minutes if headroom remains and SLOs hold; equally, do not wait for 5xx spikes before noticing a queue nearing its deadline.

## 22. Strategies by Workload Type

### 22.1. User-Facing Synchronous APIs

Prioritize pre-existing capacity ahead of bursts since users have short patience. Use:

- `minReplicas` or warm capacity.
- Validated CPU/RPS/concurrency autoscaling.
- Sound readiness and startup probes.
- Admission control, timeouts, retry budgets.
- Edge SLIs, p95/p99, and 429/5xx observability.
- Scheduled pre-scaling for known campaigns.

### 22.2. Event-Driven Workers

Queues can buffer bursts if business deadlines allow. Use:

- Queue age/lag/arrival rates.
- Consumer concurrency and partition limits.
- HPA/KEDA on fitting metrics.
- DLQs, retries, idempotency.
- Scale-down respecting active job completion.
- Pre-warmed workers ahead of large batches with tight deadlines.

### 22.3. Batch/ETL

Prioritize completion deadlines and compute cost efficiency over HTTP latency. Pre-provision scheduled nodes and scale wide when jobs land, while bounding DB/storage/network impact.

### 22.4. Streaming/gRPC/WebSocket

Instances holding long-lived connections struggle to rebalance load simply by adding replicas once connections exist. Design connection rebalancing, reconnect/resume, per-connection caps, and connection draining.

### 22.5. Stateful Services

DBs, brokers, and caches follow distinct scaling procedures: rebalancing, leader election, replication, consistency, storage resizing. Never assume linear replica scaling like a stateless REST API.

## 23. Load Testing Must Expose Scale Lag

A load test ramping traffic gently over 30 minutes lets HPA keep up easily and **hides missing headroom for real bursts**. Test multiple load shapes:

| Scenario | Characteristics | What It Must Prove |
| --- | --- | --- |
| Baseline | Steady background load | Baseline SLOs and capacity |
| Ramp | Controlled gradual rise | HPA thresholds, scaling smoothness |
| Spike | Low to high within seconds | Warm capacity and load shedding |
| Step | Step up and hold steady | Lead time and steady-state behavior |
| Sawtooth | Repeatedly oscillating load | Absence of autoscaler flapping |
| Short burst | Peak shorter than scale-up time | Headroom/queue protection |
| Sustained peak | High load for tens of minutes | Dependency capacity and cost |
| Scale-down | Sharp traffic drop | No lost jobs or severed requests |
| AZ failure at peak | Capacity loss during high demand | N−1 reserve, routing, quotas |
| Dependency slowdown | Slow DB/Payment during scale | No cascading/retry storms |

### 23.1. Flash Sale Scenario

Suppose:

- Baseline load: 800 RPS.
- Expected peak: 2,000 RPS.
- One Pod handles 140 RPS safely.
- HPA range: 6 to 40.
- Observed lead time: 150 seconds at p95.
- Campaign starts at 20:00.

**Option A — Reactive only:** start with 6 Pods, abruptly jump to 2,000 RPS; measure errors/p99 during the first 150 seconds.

**Option B — Pre-scale:** prepare at least 15 Ready and warmed Pods before 20:00; leave HPA free to scale higher if demand exceeds forecast.

**Option C — Pre-scale + overload controls:** like B, plus rate limits, bounded queues, and retry budgets to stop cascading failures.

Measure identical SLIs:

- Good checkout ratio.
- p95/p99 latency.
- 429/5xx and oldest queue age.
- Effective Ready warm capacity.
- DB active/pending connections.
- Downstream retry attempts/RPS.
- Node-hours/cost.

Never compare only "final Pod count," because what matters is **how many requests suffered before new Pods started serving**.

### 23.2. Node Shortage Scenario

To test infrastructure in an authorized environment:

1. Start with a nearly full node pool.
2. Raise desired replicas.
3. Measure Pending Pods, node creation times, quota errors.
4. Record `T_request_scale → T_node_ready → T_pod_ready → T_effective_capacity`.
5. Compare against a test with a warm node pool.
6. Verify topology spread and AZ distribution.

Ensure fault/load tests never impact production beyond approved bounds.

### 23.3. Cold Pods and Connection Storm Scenario

Start 20 Pods simultaneously and track DB connections, cache misses, JVM startup, and first-request p99. If the DB bottlenecks before user RPS rises, the flaw lies in warm-up/pool settings, not real user demand.

## 24. Runbook When Load Spikes Ahead of Capacity

**Step 1 — Confirm status:** offered RPS, admitted RPS, errors, p95/p99, queue age, and when the peak started.

**Step 2 — Pinpoint the bottleneck:** CPU/throttling, in-flight requests, thread/DB pool pending, dependency timeouts, broker lag. Do not assume every failure means missing Pods.

**Step 3 — Inspect the autoscaler:** desired/current/available replicas; did it hit `maxReplicas`, miss metrics, or hit policy limits?

**Step 4 — Inspect scheduler/nodes:** Pods Pending for CPU/memory, zone constraints, taints, image pulls, quotas, or node autoscaler lag?

**Step 5 — Protect the system:** cap admitted traffic, curb retry amplification, prioritize critical flows, and activate designed fallbacks if needed.

**Step 6 — Add capacity at the right tier:** scale Pods/nodes if compute-bound; if DB-bound, address DB/connections/throttling first.

**Step 7 — Monitor warm-up:** are newly Ready Pods serving within SLO latency, or triggering cache stampedes/DB connection storms?

**Step 8 — Stabilize and recover:** error budgets, p95/p99, backlogs, stale connections, DLQs, idempotency, and business outcomes.

**Step 9 — Post-peak:** scale down replicas safely without dropping jobs/in-flight requests, returning capacity to sensible levels.

**Step 10 — Postmortem:** compare actual peak to forecast, actual lead time to plan, duration of capacity deficit, and actions to cut lag/improve pre-scaling.

**Avoid changing too many policies at once** when avoidable; tweaking HPA, node pools, and retries simultaneously obscures root causes and induces oscillation.

## 25. Easily Confused Situations

### 25.1. HPA Desired Climbs Fast Yet Errors Persist

Possible reasons: Pending Pods, image pulls, slow startup, failing readiness, cold caches, overloaded DB, or load balancers not routing to new Pods yet.

**Lesson:** `desiredReplicas` is an intent, not added throughput.

### 25.2. Low CPU Yet High p99

The service waits on DB or Payment; adding Pods does not speed up dependencies. Inspect traces, DB pool pending, queue age, and timeout metrics.

### 25.3. Scaling Up Makes the System Slower

Many Pods open connections, miss caches, and retry simultaneously; DB/NAT/provider quotas bottleneck. Enforce concurrency/pool budgets and controlled warm-up.

### 25.4. No Scaling Happens When Traffic Rises

Metrics may miss offered demand because the gateway returns 429s, CPU stays low under blocked I/O, metrics are missing, or HPA hit max. Pick signals matching the bottleneck and user journey.

### 25.5. Replicas Drop While Backlog Remains

Scale-down triggers on low CPU while consumers wait on a slow dependency; jobs are still unfinished. Use queue age/deadlines and proper drain policies.

### 25.6. Predictive Model Misses a New Event

History-based forecasts have not seen the new campaign, or the workload mix shifted. Keep warm baselines, reactive fallbacks, and overload controls.

### 25.7. Scheduled Scaling Uses Wrong Timezone

The controller reads UTC while marketing calendars use local time; capacity arrives after the event. Standardize timezones, DST rules if applicable, calendars, and pre-campaign schedule checks.

### 25.8. Pods Report "Ready" Too Early

Startup probes pass while JIT/caches are cold; new Pods show terrible p99. Measure first-request latency, warm capacity, and progressive routing.

### 25.9. Hard Topology Spread Blocks Recovery

When one AZ goes down, new Pods stay Pending because `DoNotSchedule` demands balance. Maintain runbooks to relax constraints carefully or hold enough spare capacity in surviving AZs.

### 25.10. Autoscaling Without Cost Guardrails

A faulty metric or retry loop drives desired replicas sky-high. Enforce `maxReplicas`, budgets/quotas, alarms, and upstream load controls.

## 26. Practical Exercises

### Exercise A — Calculating Replicas

One Pod handles 240 RPS before p95 breaches SLO. The team chooses a target utilization of 65% of that capacity. Baseline load is 700 RPS and peak is 2,300 RPS.

**Question:** what are minimum planned replicas at baseline and peak?

**Solution guide:** safe capacity per Pod $240\times0.65=156$ RPS. Baseline $\lceil700/156\rceil=5$. Peak $\lceil2300/156\rceil=15$. Dependencies and N−1 failure still require evaluation.

### Exercise B — Lead Time

A sale starts at 20:00. Observed effective scale-up lead time p95 = 210 seconds; an extra 90-second safety margin is required.

**Question:** when should pre-scaling start at the latest?

**Solution guide:** 210 + 90 = 300 seconds, i.e., **19:55**. If post-warmup load tests/synthetic checks are needed, add that time before peak.

### Exercise C — Queue Growth During Scaling Wait

Producers jump from 600 to 1,200 messages/second. Consumers serve 800 messages/second during the first 2 minutes while scaling waits.

**Question:** roughly how much does the backlog grow?

**Solution guide:** $(1200-800)\times120=48,000$ messages, ignoring drops, retries, and throughput changes. Check message age and SLAs to assess impact.

### Exercise D — DB Connection Budget

Each Order Pod has a max DB pool of 25 connections; HPA max is 50 pods; the DB only allows ~600 connections for Order.

**Question:** what can happen? What should be reviewed?

**Solution guide:** potential max 1,250 connections breaches the 600 budget. Adjust per-Pod pools, proxies/pooling, concurrency, DB scaling, or HPA limits before enabling 50 Pods.

### Exercise E — HPA Does Not Help an I/O-Bound Service

Order CPU is 20% while p99 spikes to 8 seconds; DB pool pending and active connections hit max. CPU HPA does not add replicas.

**Question:** is lowering the CPU target to 10% the right fix?

**Solution guide:** not necessarily. Confirm whether the DB is the bottleneck; adding Pods may open more connections and worsen it. Measure DB acquire latency/lock contention, optimize queries/pools, and choose suitable capacity/metrics.

### Exercise F — Wrong Forecast

Forecast called for 15 Pods, yet live traffic was only 200 RPS. The system kept 15 Pods for 12 extra hours because scale-down was forgotten.

**Question:** what improvements are needed?

**Solution guide:** schedules with end times, TTL/rollback, owners, metric-based scale-down stabilization, and cost alerts. Never leave replicas locked high after campaigns.

### Exercise G — Fast Startup but Low Throughput

New Pods become Ready in 10 seconds, yet for the first 60 seconds each Pod handles only 30% of normal throughput.

**Question:** how should lead time be calculated?

**Solution guide:** added capacity cannot be counted in full immediately at Ready. Measure `T_ready → T_warm_productive`, use progressive routing, warm-up, and time-aware capacity modeling.

### Exercise H — Losing an AZ at Peak

Three AZs each hold 6 Pods, each Pod safe at 140 RPS. Peak is 2,000 RPS. The largest AZ fails.

**Question:** is remaining app capacity sufficient?

**Solution guide:** remaining 12 Pods × 140 = **1,680 RPS**, short by 320 RPS. Either hold more warm capacity or permit load shedding; HPA reacts only after lag and does not guarantee nodes in surviving AZs.

## 27. Pre-Production Deployment Checklist

### Capacity and SLOs

- [ ] Defined user journeys, availability/latency SLIs, and target peak traffic.
- [ ] Load tested **SLO-compliant** per-Pod capacity rather than arbitrary max CPU.
- [ ] Calculated baseline, peak, burst, and Pod/node/AZ loss scenarios.
- [ ] Measured effective p95/p99 scale-up lead time including warm-up and routing.
- [ ] Maintained enough headroom for bursts shorter than lead time or clear overload policies.

### Autoscaling

- [ ] HPA/KEDA metrics match bottlenecks; sources and labels verified.
- [ ] `minReplicas`/`maxReplicas` and scale policies have owners and rationales.
- [ ] Node pools, subnet IPs, CPU/memory quotas suffice for new Pods.
- [ ] Topology spread/affinity do not leave Pods unexpectedly Pending.
- [ ] Startup/readiness/liveness and graceful termination tested.
- [ ] Scale-down neither drops jobs nor abruptly closes connections.
- [ ] Alerts exist for prolonged `desired − available` gaps.

### Pre-Peak Preparation

- [ ] Campaign schedules and timezones verified.
- [ ] Pre-scale timing derived from observed lead times and margins.
- [ ] Warm Pods/nodes/images/caches/connections designed without stampedes.
- [ ] Scheduled controllers do not fight HPA over ownership.
- [ ] Reactive scaling remains active if demand beats forecasts.
- [ ] Automatic schedule expiration and post-peak scale-down configured.
- [ ] Measured headroom cost and SLO impact.

### Dependencies and Overload Protection

- [ ] DBs/brokers/caches/providers have capacity budgets as app replicas scale.
- [ ] Max DB pools account for `maxReplicas`.
- [ ] Bounded queues, deadlines, limited retries, and backpressure in place.
- [ ] Rate limiting/load shedding and clear business priorities under overload.
- [ ] Idempotency covers retried side-effecting operations.
- [ ] Monitoring detects slow dependencies instead of endlessly scaling Pods.

### Verification and Operations

- [ ] Tested short bursts, ramps, sustained peaks, scale-down, and AZ failures.
- [ ] Measured `T0 → T9` across scale-up, not just Running Pod counts.
- [ ] Dashboards track offered/admitted RPS, 5xx/429, p95/p99, saturation, Ready/Available.
- [ ] Monitored Pending Pods, image pulls, node provisioning, and warm-up latency.
- [ ] Runbooks exist when autoscaling lags or is blocked by quotas/dependencies.
- [ ] Practiced responses: scaling the right tier, load shedding, queue draining, rollbacks.
- [ ] Post-peak postmortems update lead times and forecast error margins.

## 28. Summary

**Autoscaling has lag** because systems must measure load, decide, provision infrastructure, boot, and warm up applications before Pods actually serve more requests. A controller can function as designed while user-facing SLOs breach during the wait window.

To survive sharp surges, **measure true lead time**, **keep sufficient warm capacity for bursts**, **pre-scale ahead of known peaks**, **retain reactive fallbacks**, and **protect dependencies with backpressure, rate limits, and retry budgets**. When sizing replicas, always use SLO-compliant throughput and check surviving capacity after failure domains drop—never just normal-state total replicas.

Success is not measured by "HPA reached 30 Pods," but by **having enough useful capacity right when customers need it, keeping latency/errors on target, and avoiding secondary failures in databases, queues, or downstream services**.

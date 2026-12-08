# Rolling Update, Blue-Green, and Canary Deployment

## 1. Objectives

A user-facing service requires regular upgrades: bug fixes, security patches, API changes, new features, or performance optimizations. Stopping the entire service before deploying causes errors or downtime for users. Pushing a new version to 100% of traffic immediately means a small release defect can impact the entire system.

A **deployment strategy** defines how running versions are replaced, how instances and request flows are orchestrated, how new versions are verified, and how the system responds when issues arise.

This lesson focuses on three key deployment strategies in Microservices architecture:

1. **Rolling update:** replacing old instances with new ones incrementally.
2. **Blue-green deployment:** maintaining two complete environments/pools and shifting traffic from the active pool to the new pool.
3. **Canary deployment:** directing a small percentage of traffic or a small user cohort to the new version, monitoring it, and gradually expanding.

After reading, learners should understand how each works, their differences in risk, resource requirements, infrastructure prerequisites, monitoring, and rollback; know how to pick a strategy for each service; and build a safe deployment workflow.

## 2. Foundational Concepts

### 2.1. Release and Deployment

- **Build artifact:** a file/binary/container image produced from source code, typically carrying a version, build ID, Git commit, and image digest.
- **Release:** a published set of software changes ready to be deployed.
- **Deployment:** the act of placing an artifact into a specific environment, changing the active workload and serving traffic.
- **Rollout:** the phased process of delivering a new version to multiple instances or user cohorts.
- **Rollback:** reverting the system to a prior artifact/configuration or traffic flow following a prepared plan.
- **Roll forward:** releasing a new fix instead of reverting to the old version, appropriate when data/schemas cannot be reversed.
- **Traffic shifting:** adjusting the routing of requests between old and new versions according to defined rules.
- **Readiness:** an instance's current ability to process new requests.
- **Liveness:** a signal indicating whether a process is alive or unrecoverably stuck and may need a restart.
- **Drain:** stopping incoming new requests while allowing active requests/connections to finish cleanly.

A single version can be deployed multiple times across different environments and regions. A green CI/CD deployment does not automatically guarantee users receive correct behavior; runtime outcomes must be observed.

### 2.2. Do Not Equate "Zero Downtime" with "Zero Risk"

Zero-disruption deployment requires multiple conditions: sufficient replicas, accurate load balancer routing, reliable readiness, proper shutdown/long-lived connection handling, and compatible API/database contracts. Even if no requests drop, a new version can still compute wrong data or create unintended side effects.

**Zero downtime** is an operational goal; **safe deployment** also demands correctness, observability, and viable rollbacks.

### 2.3. Consistent Version Identification

Attach version identifiers to:

- Container image digests and build metadata.
- Kubernetes Deployment/Pod labels or annotations.
- OpenTelemetry `service.version` on spans.
- Structured logs and metrics with controlled cardinality.
- Deployment events and dashboard annotations.
- Feature flags, config revisions, and migration versions if applicable.

When two versions run concurrently, this metadata reveals which instances actually handled failing requests.

## 3. High-Level Comparison

| Criterion | Rolling Update | Blue-Green | Canary |
|---|---|---|---|
| Replacement method | Replace instances incrementally | Maintain two pools, then switch traffic | Shift traffic from small to full share |
| Old and new coexist | Yes, during rollout | Yes, typically two environments | Yes, across stages |
| Primary traffic shift | Follows replaced Pods/endpoints | Switch selector/router/LB | By percentage, cohort, or rule |
| Extra resource overhead | Generally moderate | Potentially near double for green pool | Depends on replica count and analysis scope |
| Verification on live traffic | During rollout, hard to isolate cleanly | Smoke testing possible before cutover | Well-suited for incremental experiments |
| Rollback | Re-apply old image, reverse rolling | Switch traffic back to blue if still healthy | Dial percentage down / route back to stable |
| Common risks | Bugs spread as Pods replace; mixed versions | Full cutover has a large blast radius | Small samples are noisy; routing/metrics complex |
| Platform prerequisites | Scheduler, health checks, capacity | Two independent pools, accurate switch | Controller/router supporting weights or cohorts |
| Best suited for | Low-risk changes, stateless services | Fast cutover and traffic-level rollback | Higher-risk changes needing production validation |

This table reflects common traits; in practice, strategies combine—for instance, using rolling updates to replace replicas inside a Green environment, or pairing blue-green pools with canary traffic shifting.

## 4. What Is a Rolling Update?

A **rolling update** replaces old-version instances with new-version instances in batches while the service continues handling requests.

For example, moving 6 replicas from A (v1) to B (v2):

~~~text
Step 0: A A A A A A
Step 1: A A A A A B
Step 2: A A A A B B
Step 3: A A A B B B
Step 4: A A B B B B
Step 5: A B B B B B
Step 6: B B B B B B
~~~

Throughout this process, the load balancer sends requests to both A and B. If the service is stateless and contracts are backward-compatible, users usually notice no interruption. If v2 changes schemas or APIs incompatibly with v1, coexistence introduces risk.

### 4.1. Mechanics in a Kubernetes Deployment

Kubernetes Deployments support `RollingUpdate` with two key parameters:

- **maxSurge:** how many Pods may be created above the desired replica count during rollout.
- **maxUnavailable:** how many Pods may be unavailable relative to the desired replica count during rollout.

For example, with 6 replicas, `maxSurge=2`, and `maxUnavailable=1`: the controller may add up to 2 extra Pods (normally not exceeding 8 total Pods managed by the ReplicaSets) and allow available Pods to drop to 5 during replacement. Exact progression depends on controller behavior, readiness, and cluster state; do not assume every batch strictly swaps 2 Pods at a time.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
spec:
  replicas: 6
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 2
      maxUnavailable: 1
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
        version: "2.1.0"
    spec:
      containers:
        - name: catalog-api
          image: registry.example.com/catalog-api:2.1.0
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: 8080
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /livez
              port: 8080
            periodSeconds: 10
            failureThreshold: 3
~~~

This manifest is illustrative. Production deployments should pin immutable image digests, define resource requests/limits, security settings, `startupProbe` if startup is slow, appropriate timeouts/probe thresholds, and shutdown handling. Exact values depend on service capacity and SLOs.

### 4.2. maxSurge and maxUnavailable Are a Capacity Problem

A 10-replica Deployment with `maxUnavailable=3` can temporarily lose 30% of capacity while new Pods are not yet ready. If the system runs near saturation, that capacity dip spikes latency or triggers errors.

Set parameters based on:

- Peak RPS and concurrency.
- Safe request throughput per Pod.
- CPU/memory requests and node capacity limits.
- Startup/warm-up duration.
- Remaining replicas available to handle requests while Pods drain.
- PDBs, autoscaling, quotas, and cluster readiness.

A large `maxSurge` does not guarantee actual capacity: the scheduler may fail to place surge Pods due to CPU/memory/quota shortages, or new Pods may lack established dependency connections.

### 4.3. Readiness Controls When Traffic Arrives

Readiness should succeed only when the service can fulfill its expected contract. For example, an app may start its HTTP server before loading required configs, establishing minimum connections, or warming critical caches; if readiness passes too early, traffic hits unprepared instances.

Liveness decides when to restart a broken process and should not blindly depend on every external service. If a shared database glitches and all Pods fail liveness simultaneously, the system enters a restart storm. Readiness and liveness serve different goals.

### 4.4. Draining and Graceful Shutdown

When replacing a Pod:

1. Stop accepting new requests (fail readiness or pull endpoint from router).
2. Allow load balancers/sidecars time to update endpoint lists.
3. Finish or cleanly cancel in-flight requests.
4. Close consumers, schedulers, connections, and resources.
5. Never lose unacknowledged jobs/messages.
6. Exit the process within an appropriate grace period.

For gRPC streaming, WebSockets, and long polling, design connection-migration strategies; you cannot assume all connections close within seconds.

### 4.5. Rolling Rollback

If a v2 rollout fails, pause progression and revert to a prior revision. In Kubernetes, commands such as these observe and roll back a Deployment:

~~~bash
kubectl rollout status deployment/catalog-api
kubectl rollout history deployment/catalog-api
kubectl rollout undo deployment/catalog-api
~~~

These commands are examples for Kubernetes clusters with appropriate resources and permissions. Revision history depends on configuration and retained revisions. An undo still swaps Pods, checks readiness, and takes time. If schemas/data changed incompatibly, undoing the image alone will not restore the system.

## 5. What Is a Blue-Green Deployment?

**Blue-green** maintains two sufficiently independent serving groups:

- **Blue:** the version currently serving production traffic.
- **Green:** the newly deployed version prepared to take traffic.

After verification, a router/load balancer/service selector flips traffic from Blue to Green. Blue can remain standing for an observation window to allow rapid switch-back if Green misbehaves.

~~~text
Before switch:
Users --> Load Balancer --> BLUE (v1) [active]
                       \-> GREEN (v2) [standby/test]

After switch:
Users --> Load Balancer --> GREEN (v2) [active]
                       \-> BLUE (v1) [standby/rollback]
~~~

Blue and green are purely relative labels. On the next release, their roles swap; never hardcode workflows assuming "Blue is always old, Green is always new."

### 5.1. Traffic Switching Mechanisms

Options include:

- Updating load balancer backend pools.
- Changing a Kubernetes Service selector when Pods carry appropriate labels.
- Updating API Gateway, ingress, or service mesh routing rules.
- Updating DNS, keeping in mind DNS caching/TTL and long-lived connections; DNS rarely provides instantaneous cutover.
- Using weighted routing for gradual shifting, turning blue-green into a hybrid with canary.

Example grouping Pods via labels and Service selector:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog-api
spec:
  selector:
    app: catalog-api
    color: blue
  ports:
    - port: 80
      targetPort: 8080
~~~

Once Green is ready, automation updates the `color` selector to `green`. This illustrates the mechanism, not a complete production workflow: check active controllers, ingress behavior, existing persistent connections, and full endpoint propagation.

### 5.2. Testing Green Before Switching

Run:

- HTTP smoke tests and contract checks.
- Readiness/startup checks.
- Database/cache/broker connectivity checks.
- Environment configuration validation.
- Safe synthetic transactions.
- Required security checks.
- Business tests using valid sandboxes/mocks.

**Side-effect warning:** if Green shares the production database and broker, a smoke test could place real orders, send emails, or charge cards. Use test accounts, sandbox providers, isolated test data, or safe operations that clean up properly. Never send test requests capable of causing irreversible real transactions.

### 5.3. Rollback by Switching Back

Blue-green's major advantage is fast traffic switch-back to Blue while Blue remains healthy and data-compatible. Still, limits apply:

- Caches and sessions may be incompatible.
- Green may have written data Blue cannot read.
- Persistent connections may stay pinned to Green.
- Green's queue consumers may keep processing messages after HTTP traffic flips back.
- Records or side effects already created by Green do not vanish.
- Blue's infrastructure may have been scaled down too early.

Blue-green rolls back fast at the **routing layer**, which does not mean all side effects roll back.

### 5.4. Cost and Protection Requirements

If both environments need full replica counts, compute/memory costs can surge dramatically. For stateful services, databases are often still shared; duplicating databases adds major complexity and data consistency risks. Clarify which components are duplicated and which are shared.

Green needs dedicated test routing before cutover and protection from unintended traffic. Never let both Blue and Green run side-effecting schedulers or consumers simultaneously if only one group should hold processing authority.

## 6. What Is a Canary Deployment?

A **canary** strategy sends a small slice of traffic or a controlled user/tenant group to the new version. Observe outcomes; expand gradually if healthy, or dial back/halt if issues appear.

~~~text
Stage 0: v1 = 100%, v2 =   0%
Stage 1: v1 =  99%, v2 =   1%
Stage 2: v1 =  95%, v2 =   5%
Stage 3: v1 =  75%, v2 =  25%
Stage 4: v1 =  50%, v2 =  50%
Stage 5: v1 =   0%, v2 = 100%
~~~

Difference from rolling updates: **canary focuses on controlled traffic cohorts and data-driven decisions**, not merely how many Pods were swapped. Adding 1 new Pod alongside 9 old Pods behind an even LB might send roughly 10% of requests to the new version, yet not necessarily 10% of equivalent traffic; real ratios depend on connections/sessions and routing.

### 6.1. Ways to Select Canary Cohorts

- **Random weighted traffic:** shift 1%, 5%, or 25% of requests by weight.
- **Sticky cohort:** keep a user/tenant/session on the same version for a window.
- **Internal users:** employees or designated QA testers.
- **Tenant/region:** roll out to a specific customer group, region, or cluster first.
- **Feature exposure:** same binary, enabling new code paths for a subset of users.

Canarying by tenant or region can introduce sampling bias because user behavior and load differ from stable cohorts. Document cohort selection methods; never assume canary and stable traffic are statistically identical by default.

### 6.2. Weighted Routing

In some architectures, an ingress, service mesh, or API Gateway controls weights:

~~~text
            +----> Stable v1 (95%)
Client -> Router
            +----> Canary v2 (5%)
~~~

Requirements:

- Controllable and observable routing.
- Enough new-version replicas/capacity for live traffic.
- Request-volume metrics broken down by version.
- Fast ability to shift traffic back to stable.
- Sticky session handling if state compatibility demands it.
- Routing logic never trusting unverified client-supplied headers.

Do not equate "5% of Pods" with "5% of traffic": differing Pod capacities, session affinity, or request durations can skew actual traffic splits considerably.

### 6.3. Rollout Stages

Example workflow:

1. Deploy canary v2 receiving zero or minimal traffic.
2. Run readiness/smoke tests.
3. Shift 1% traffic, record a marker, and begin the analysis window.
4. If sample size and guardrails pass, advance to 5%.
5. Compare identical routes/cohorts and advance to 25%.
6. Monitor peak load, latency, retries, and business metrics.
7. Advance to 50%, then 100% within your risk budget.
8. Monitor post-completion and decommission stable only after a suitable rollback window.

Percentages and pause durations are examples, not universal defaults. A service handling 50 requests/day needs very different sampling from one handling 50,000 requests/minute.

### 6.4. Advanced Deployment Controllers

Progressive delivery tools such as Argo Rollouts, Flagger, or equivalent platform features combine traffic shifting, metric queries, automated analysis, pause/abort, and rollback. Exact configuration depends on the controller, ingress/service mesh, and version used.

Conceptual step example:

~~~yaml
strategy:
  canary:
    steps:
      - setWeight: 5
      - pause:
          duration: 5m
      - setWeight: 25
      - pause:
          duration: 10m
      - setWeight: 50
      - pause: {}
      - setWeight: 100
~~~

This YAML is a **conceptual snippet**, not a complete Kubernetes manifest, and cannot be applied unless a compatible controller is installed and wired up. Pauses alone do not guarantee safety; you need SLI analyses and explicit decision rules.

## 7. When to Choose Which Strategy?

### 7.1. Stateless Service, Compatible Changes

For example, a 6-replica Catalog API with no schema changes and solid smoke tests. **Rolling update** is usually clean, resource-efficient, and native to the scheduler.

### 7.2. Need Fast Traffic Cutover

For example, a web application bundling several services in one environment with sufficient resources to run two copies. **Blue-green** is convenient once routing switches and Green verification are standardized.

### 7.3. Sensitive Business Changes

For example, changing a recommendation algorithm, payment path, or pricing engine. **Canary** limits initial blast radius, measures business correctness, and ramps traffic under guardrails.

### 7.4. Stateful Services or Long-Lived Connections

No deployment strategy solves state compatibility, WebSockets, gRPC streaming, database migrations, or message processing by itself. You must pair it with contract versioning, session migration, graceful shutdown, and resume protocols.

### 7.5. Strategies Are Not Mutually Exclusive

You can combine:

- Rolling updates **inside** the Green group before cutover.
- Blue-green environments paired with weighted routing to canary from Blue to Green.
- Kubernetes rolling updates for canary Pods.
- Feature flags to activate a feature after deploying code via rolling updates.
- Regional canarying for infrastructure changes, followed by per-cluster rolling updates.

Choose based on blast radius, risk level, SLOs, traffic, resource cost, rollback speed, and measurability.

## 8. Readiness, Liveness, and Startup Probes

In container orchestration, health checks directly govern rollout safety.

**Readiness probe:** decides whether a Pod should join the active endpoint list. If not ready, new requests should not reach it.

**Liveness probe:** detects severely wedged processes needing restart. Avoid tying liveness to every external service to prevent mass restart loops during shared dependency outages.

**Startup probe:** allows slow-starting apps to boot without getting killed prematurely by liveness. Once startup succeeds, liveness/readiness take over.

Example:

~~~yaml
containers:
  - name: orders
    image: registry.example.com/orders:3.2.0
    ports:
      - containerPort: 8080
    startupProbe:
      httpGet:
        path: /startupz
        port: 8080
      periodSeconds: 5
      failureThreshold: 24
    readinessProbe:
      httpGet:
        path: /readyz
        port: 8080
      periodSeconds: 5
      failureThreshold: 3
    livenessProbe:
      httpGet:
        path: /livez
        port: 8080
      periodSeconds: 10
      failureThreshold: 3
~~~

Timing thresholds must reflect real startup distributions. If readiness relies on cache warm-up or critical config sources, define readiness accurately; avoid marking every Pod NotReady during a brief optional-dependency glitch if the service can safely operate in degraded mode.

## 9. Graceful Shutdown and In-Flight Requests

A Pod pulled from endpoints may still be finishing old requests, or routers may lag behind endpoint updates. Exiting immediately drops active requests with 502/503 errors.

Desired flow:

~~~text
Controller begins termination
  -> Pod/traffic manager stops routing new requests
  -> Old connections/requests complete or cancel intentionally
  -> Consumers stop pulling new jobs, ack/nack cleanly
  -> App flushes data safely
  -> Process exits before grace period expires
~~~

Verify:

- HTTP keep-alive/HTTP/2/gRPC connections.
- Long-lived WebSocket/streaming sessions.
- Active batch jobs and message acknowledgements.
- Whether external side effects have already committed.
- Client retries on mid-request disconnects.
- Framework shutdown hooks.
- `terminationGracePeriodSeconds` and `preStop` hooks where applicable.

Adding a fixed sleep before exit does not solve all race conditions. Combine readiness/draining, hooks, and realistic timeouts, then test under heavy load.

## 10. Capacity Planning During Rollouts

Simple example: a service has 8 Pods, each safely handling 100 requests/second, giving 800 RPS nominal capacity. Normal traffic is 600 RPS.

If a rolling update temporarily leaves 6 Ready Pods, nominal capacity drops to 600 RPS—matching live load with zero burst headroom. If a Pod hits a cold start or slower requests, tail latency degrades quickly.

With a 10% canary on 600 RPS, the new version expects ~60 RPS under stable weighted routing. One canary Pod rated at 100 RPS looks adequate statically, yet traffic skew, retries, connection reuse, long-tail requests, and CPU/memory overhead alter real needs.

With blue-green running two full-capacity pools, costs nearly double during the switch window. You do not always need both at 100% capacity permanently; you can scale Green up before cutover and scale Blue down after the rollback window closes, accounting for scale-up latency if a switch-back is needed.

These numbers are **illustrative capacity planning**, not throughput guarantees. Estimate using load tests and real metrics.

## 11. Compatibility Across Concurrently Running Versions

Both rolling and canary create mixed-version windows. Blue-green typically requires backward compatibility during cutover or when sharing data stores.

### 11.1. HTTP/gRPC Contracts

Safe API evolution generally follows additive, controlled changes:

- Add optional fields with safe defaults.
- Keep critical endpoints/error codes stable during transition.
- Consumers must not rely on field ordering unless guaranteed by the protocol.
- Maintain contract tests between calling and receiving versions.
- Remove or repurpose fields only after all consumers have upgraded.

A v1 consumer may call a v2 provider while a v1 provider simultaneously serves a v2 consumer. Design compatibility for every active direction.

### 11.2. Database Schemas

Breaking schema changes—like dropping a column immediately upon deploying new code—break old versions mid-rollout and block rollbacks.

Use **expand-and-contract**:

1. Add new schema elements compatible with old code (expand).
2. Deploy code capable of reading/writing both old and new representations as needed.
3. Backfill historical data in batches and verify correctness.
4. Switch traffic/feature flags to the new code path.
5. Confirm no consumers still depend on the old schema.
6. Drop the old schema in a separate deployment (contract).

Evaluate online migrations, locks, transactions, and mutated rows. Rolling back application binaries **does not automatically revert** data/schemas.

### 11.3. Message/Event Schemas

A v2 producer may emit events a v1 consumer cannot parse. For event-driven systems:

- Use schema versions and compatibility rules.
- Add optional fields or appropriate defaults.
- Cross-test producer/consumer version combinations.
- Consider a schema registry and contract testing.
- Ensure consumers are idempotent against broker redeliveries.
- Never let stable and canary process the same job in a way that causes unintended duplicate side effects.

### 11.4. Session and Cache Compatibility

New code may alter session formats or cache keys, logging out users or serving stale/corrupt data when routed across Pods. Use shared stateless tokens, versioned cache keys, backward-compatible session formats, or controlled sticky routing when needed.

Sticky sessions stabilize user experience but skew canary traffic distributions and prevent instant rollbacks for active sessions. Measure actual exposure.

## 12. Health Checks Differ from Business Correctness Verification

A service can return `/healthz = 200` while order placement fails on an edge case. Layered verification is required:

| Check Type | Goal |
|---|---|
| Liveness | Process is healthy enough to keep running |
| Readiness | Safe to receive new requests |
| Startup | Past initialization phase |
| Smoke test | Core flows function |
| Contract test | API/events satisfy consumers |
| Synthetic transaction | Safe end-to-end flow succeeds |
| Canary SLI analysis | Impact on live traffic |
| Business invariant | Correct business outcomes, no duplicates/losses |
| Post-deploy monitoring | No regression after expansion |

Do not stuff synthetic business operations into readiness probes, as hundreds of Pods polling them constantly causes load, timeouts, or side effects. Run those checks in the deployment pipeline.

## 13. Canary Analysis: What to Measure?

A controlled rollout needs guardrails covering both technical and business correctness.

| Signal | Example Questions |
|---|---|
| Request rate | Has canary received enough traffic to evaluate? |
| Error rate | Are 5xx, timeouts, or gRPC errors rising? |
| Latency | Is p50/p95/p99 degrading per route? |
| Saturation | Are CPU, memory, pools, or queues nearing limits? |
| Retry rate | Are errors masked by retries inflating load? |
| DB behavior | Did query counts, lock waits, or connection waits change? |
| External calls | Did payment/provider calls, 429s, or quotas spike? |
| Business success | Are checkouts completing, orders valid, payments succeeding? |
| Correctness | Any corrupt data, duplicates, or missing events? |
| Cost | Did calls/cost per business transaction rise? |
| Feature exposure | Which cohort actually executed the new logic? |

Define baselines, thresholds, and actions. For example, a transactional system may halt a rollout immediately upon detecting an order/payment consistency violation even before HTTP error rates climb.

No single p95 or error-rate threshold fits every system. Choose thresholds based on SLOs, sample size, risk tolerance, and acceptable variance.

### 13.1. Same-Window Comparison

When stable and canary run concurrently, compare identical routes, regions, traffic mixes, and loads. Comparing "today's p95" against "last week's p95" is easily distorted by peak hours, cache states, or dependency shifts.

### 13.2. Mind Sample Size and Bias

A 1% canary on a low-traffic service might see only dozens of requests. A single error spikes the error percentage without statistical significance. Conversely, a rare but severe bug may warrant an immediate stop without waiting for statistical power.

Canarying on one region or a special customer is not a random sample; if that cohort behaves differently from stable, stratify or redesign cohort assignment.

### 13.3. Tail Latency and Histograms

When comparing p95/p99, use proper histogram metrics and recognize that small-sample percentiles carry high uncertainty. Never add or average p95s across instances to get a global p95; aggregate histogram buckets or raw distributions properly.

## 14. Example Canary Analysis Using Metrics

Suppose during the first 10 minutes:

| Metric | Stable v1 | Canary v2 |
|---|---:|---:|
| Requests | 20,000 | 2,000 |
| HTTP 5xx | 40 | 12 |
| p95 latency | 320 ms | 580 ms |
| Checkout completed | 19,200 | 1,850 |
| Retry attempts / request | 0.04 | 0.22 |

Calculations:

- Stable error rate = 40 / 20,000 = 0.20%.
- Canary error rate = 12 / 2,000 = 0.60%.
- Stable checkout completion = 19,200 / 20,000 = 96%.
- Canary checkout completion = 1,850 / 2,000 = 92.5%.

Canary shows degraded signals across error rate, p95, completion, and retries. This warrants **pausing traffic increases** and investigating; sensitive systems may drop canary back to 0% per guardrails. You cannot yet declare v2 the final root cause if traffic mix, region, dependencies, or feature flags differed.

Inspect traces of slow requests, error codes, dependencies, and new code paths, while checking request counts and stage transition timestamps.

## 15. Example PromQL Queries by Version

The queries below assume classic HTTP request histograms exported with labels `job`, `service_version`, `status`, and `uri`. Adapt metric/label names to your actual exporter.

### 15.1. Request Rate

~~~promql
sum by (service_version) (
  rate(http_server_requests_seconds_count{
    job="checkout"
  }[5m])
)
~~~

Purpose: confirm the canary actually receives live traffic rather than just having running Pods.

### 15.2. HTTP 5xx Ratio

~~~promql
sum by (service_version) (
  rate(http_server_requests_seconds_count{
    job="checkout",
    status=~"5.."
  }[5m])
)
/
sum by (service_version) (
  rate(http_server_requests_seconds_count{
    job="checkout"
  }[5m])
)
~~~

If the denominator has zero requests or the series disappears, do not interpret that as a 0% error rate; display request volume alongside error ratios on dashboards.

### 15.3. p95 Latency

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service_version) (
    rate(http_server_requests_seconds_bucket{
      job="checkout"
    }[5m])
  )
)
~~~

This applies to classic histograms, not directly to all native histograms. Estimated percentiles depend on bucket boundaries and request volume.

### 15.4. Breakdown by Route

~~~promql
sum by (service_version, uri) (
  rate(http_server_requests_seconds_count{
    job="checkout",
    uri="/checkout"
  }[5m])
)
~~~

Use normalized route templates; never attach raw `userId` or `orderId` to metric labels due to cardinality explosion and data exposure risk.

## 16. When to Promote, Pause, or Abort a Rollout?

A decision model may look like:

~~~text
Deploy new version
     |
     v
Readiness + smoke tests OK?
     |
     +-- No --> halt rollout, investigate failure
     |
     v
Shift small canary traffic
     |
     v
Sufficient traffic / observation time?
     |
     +-- Not yet --> keep observing within risk budget
     |
     v
Guardrails pass?
     |
     +-- No --> pause/abort/rollback/flag off
     |
     v
Advance to next traffic stage
     |
     +-- Repeat until reaching 100%
     |
     v
Post-deploy monitoring and complete
~~~

Key distinctions:

- **Pause:** hold the current stage for further analysis; does not necessarily mean an error occurred.
- **Abort:** cancel rollout progression; depending on the controller, scales down the new version or returns traffic to stable.
- **Rollback:** restore the previous version/traffic per plan.
- **Roll forward:** fix forward with a new version when rollback is unsafe.
- **Feature flag off:** disable the new code path if supported and safe to do so.

Automation is only trustworthy when guardrails, input telemetry, and permissions are carefully engineered. Never auto-rollback on missing telemetry without distinguishing observability outages from application failures, unless an approved fail-safe policy requires it.

## 17. Structuring the CI/CD Pipeline

A safe pipeline may include:

~~~text
Commit / Pull request
   -> Build + unit tests
   -> Static analysis + dependency/security scan
   -> Package + immutable image digest
   -> Contract/integration tests
   -> Deploy staging + smoke tests
   -> Select production strategy
   -> Apply manifests / start rollout
   -> Readiness + verify actual traffic
   -> Evaluate metrics, logs, traces, business guards
   -> Increase traffic or rollback
   -> Post-deploy observation
   -> Record final deployment outcome
~~~

Record deployment ID, source SHA, image digest, environment, region, config revision, migration status, and traffic stages to correlate with later incidents.

### 17.1. Immutable Artifacts

Deploy the exact tested artifact using an immutable digest when the platform supports it. If a mutable image tag is overwritten between deployments, rolling back by tag may pull an unexpected binary.

### 17.2. Idempotent Pipelines

Re-running a deployment step must never inadvertently trigger duplicate business actions or corrupt state. Status checks and manifest applies must be safe on re-run. Lock/serialize deployments for the same service and environment where needed to prevent two pipelines from shifting traffic concurrently.

### 17.3. Migrations Before, During, or After Rollout?

Sequence based on compatibility:

- Schema expansion usually precedes new code rollout.
- Backfills can run in bounded background batches.
- Enable the new code path once data is ready.
- Contract old schema only after all consumers stop depending on it.

Never bundle an irreversible migration into the same step as a traffic cutover without a rollback/remediation plan.

## 18. Feature Flags and Decoupling Deploy from Release

**Deploying code** places a new binary into the environment. **Releasing a feature** exposes new behavior to users. Feature flags allow these two events to happen at different times.

Example:

~~~text
Day 1: Deploy Checkout v2.4.1 to 100% of Pods
       new-checkout-flow = OFF for all users
Day 2: Enable flag for internal employees
Day 3: Enable for 5% of customers
Day 4: Enable for 25% of customers
Day 5: Enable for 100% after metrics stabilize
~~~

Benefit: you can turn off a feature branch quickly on regression without rolling back the entire service. However, disabling a flag also requires validation; if the new code already mutated data or caused side effects, toggling the flag off does not undo those effects.

Log flag change events, variant exposures, evaluation sources, and flag SDK cache latencies. Feature flags linger if uncleaned; governance should assign an owner, goal, and removal target date.

## 19. Observability by Version and Rollout Stage

Every service should emit enough context to answer: "Which version handled this request?"

Example metadata:

~~~json
{
  "service": "checkout-service",
  "serviceVersion": "2.4.1",
  "deploymentId": "checkout-prod-20261112-1408",
  "region": "region-a",
  "rolloutStage": "canary-25",
  "traceId": "example-trace-id",
  "operation": "POST /checkout",
  "outcome": "success"
}
~~~

This illustrates structured logging; never attach per-request `traceId` values to metric labels. In OpenTelemetry, `service.version` belongs on the resource; granular deployment IDs can be traced via a release registry to avoid time-series explosion.

**Deployment annotations** should mark start, Pods ready, traffic shifted, paused, completed, and rollback started/completed. When errors appear after a marker, comparing canary vs. stable tests hypotheses.

Do not confuse correlation with causation: errors appearing after a deploy do not alone prove the deploy caused them; check dependencies, traffic mix, configs/flags/migrations, and unchanged cohorts.

## 20. Ensuring Rollbacks Are Executable

Rollback plans must be prepared **before** deployment, including:

- Known-good artifact with digest and compatible configuration.
- Rules to shift traffic back to stable/Blue.
- Verified rollback safety for schemas and data.
- API/event compatibility while two versions run concurrently.
- Replica counts/capacity required to absorb 100% traffic again.
- Drain procedures for the new version and shutting down consumers/jobs.
- Remediation for side effects already emitted, especially payments/orders.
- Post-rollback correctness verification procedures.

### 20.1. Rolling Update Rollback

Reverse rolling takes time and creates another mixed-version window. Monitor readiness, unavailable Pods, and 5xx rates during recovery.

### 20.2. Blue-Green Rollback

If Blue remains up with adequate capacity, traffic can switch back quickly. However, stale connections, sessions, and data written by Green may prolong errors. Confirm the switch actually completed and background jobs are controlled.

### 20.3. Canary Rollback

Dial canary weight to 0 or remove cohort exposure. Long-lived connections and sticky users may still hit the new version; apply proper draining or session migration. Actions already executed by the new version are not undone by routing changes alone.

### 20.4. Rollback Is Not Always the Right Choice

If schema/data migrations cannot be safely reversed, rolling forward with a hotfix may carry less risk. For financial systems, reconcile transactions and sources of truth before changing behavior again.

## 21. Statefulness and Special Cases

### 21.1. Stateful Services

Databases, brokers, stateful stream processors, or services holding in-memory state cannot be treated like stateless HTTP APIs. They need replication, leader election, partition assignment, checkpointing, and specialized rolling workflows. Never use a stateless API's rolling manifest to replace a data cluster without understanding its quorum and consistency rules.

### 21.2. Message Consumers

If stable and canary subscribe to the same consumer group, the broker may split partitions between both versions; this can be a valid rollout, though it does not map linearly to HTTP traffic percentages. If they join separate groups, each group processes the same messages and triggers duplicate side effects. Control consumer groups and idempotency carefully.

### 21.3. Scheduled Jobs

In blue-green, if both Blue and Green run schedulers, cron jobs execute twice. Use leader election, distributed locks, or isolate schedulers into an independent service; execution rules during overlap must be explicit.

### 21.4. Long-Lived Connections

WebSockets, SSE, gRPC streaming, and HTTP/2 hold long-lived connections. Traffic shifts affect only new requests/connections unless active connections are terminated or migrated. Configure timeouts, resumption, draining, and client reconnect logic.

### 21.5. Sticky Sessions

Session affinity keeps users on one version but skews canary traffic ratios. On rollback, you may need to clear/remap sticky bindings and ensure session data compatibility.

## 22. Multi-Region Deployment and Blast Radius

Changes can roll out region by region or cluster by cluster:

~~~text
Region A: v2 canary 5%
Region B: v1 100%
Region C: v1 100%
        |
        v
Verify A stable -> promote A to 100%
        |
        v
Canary B then C
~~~

This limits geographic/infrastructure blast radius. However, regional traffic profiles differ; a bug triggered only by payment methods or data in Region C will not surface while testing in A.

Watch shared dependencies: if regions share a database or provider, a bug in Region A's canary can impact other regions via load/resource exhaustion. Actual blast radius is not always bounded by the direct canary traffic percentage.

For critical services, consider staging through internal environments → one low-risk region → remaining regions, with clear guardrails and approval gates.

## 23. Example System: Order, Inventory, and Payment

An e-commerce system consists of:

~~~text
API Gateway
  -> Checkout Service
       -> Inventory Service
       -> Payment Service
       -> Order Service
~~~

Task: release Checkout v2 with a new promotion algorithm and updated Payment call payload.

### Rolling Approach

If v2 is backward-compatible with Payment/Order and only adds optional fields, 6 Checkout replicas can be rolling-updated. Watch overall checkout success rates and per-version request metrics. Still verify discount calculations for requests hitting both v1 and v2.

### Blue-Green Approach

Stand up Green with Checkout v2, test APIs and synthetic checkouts using sandboxes or safe transactions. Then switch the router from Blue v1 to Green v2. On failure, switch back to Blue. Ensure both use compatible data/schemas.

### Canary Approach

Send 5% of eligible traffic to Checkout v2. Monitor:

- HTTP 5xx and timeouts.
- Checkout completed / checkout started.
- Payment authorizations / duplicate attempts.
- Order amounts vs. expected business rules.
- p95/p99 latency.
- Retries, queue backlogs, and DB connection pools.
- Cohort/region/payment method breakdowns.

If checkout completion drops or pricing miscalculates, halt rollout; if guardrails hold with enough samples, increase traffic. Here, business correctness matters far more than raw HTTP status codes.

## 24. Calculation Exercises

### Exercise 1: Rolling Update and Capacity

A service has 10 replicas, each safely handling 80 RPS, with current traffic at 620 RPS. If `maxUnavailable=3` and surge Pods are not yet ready:

- Minimum allowed Ready Pods in the worst case: `10 - 3 = 7`.
- Remaining nominal capacity: `7 × 80 = 560 RPS`.
- 560 RPS is below 620 RPS; overload risk exists.

Question: What adjustments should be considered?

Hint: lower `maxUnavailable`, raise `maxSurge` if cluster capacity permits, add baseline replicas/headroom, or throttle concurrency/traffic during rollout; verify real scaling capability and startup time.

### Exercise 2: Canary Sample Size

Over 10 minutes, stable sees 30,000 requests with 60 errors; canary sees 300 requests with 3 errors.

- Stable error rate = 60 / 30,000 = 0.20%.
- Canary error rate = 3 / 300 = 1.00%.

Canary looks worse, yet has only 300 requests; inspect error types, severity, traffic mix skew, sample size, and business guards. Avoid applying a generic statistical conclusion while ignoring incident semantics.

### Exercise 3: Blue-Green and Schemas

Green v2 writes a new JSON format into `orders.metadata` that Blue v1 cannot parse. Should you immediately flip traffic back to Blue when errors appear?

Answer: That cannot yet be considered a safe rollback. Assess the impact on written rows; you may need a compatibility layer, hotfix, or roll forward before switching back. Traffic rollback does not fix unreadable persisted data.

### Exercise 4: Async Consumers

Stable v1 and canary v2 join the same consumer group. After scaling canary to 25% of Pods, does canary necessarily process 25% of messages?

No. Message distribution depends on partition assignment, processing speed, rebalancing, key distribution, and broker semantics, not solely Pod ratio. Measure actual messages processed per version, lag, and side effects.

### Exercise 5: Metric Analysis

Canary v2 shows the same HTTP 5xx rate as v1, yet checkout completion drops from 97% to 92%. Should you keep raising traffic because error rates look fine?

Never automatically. That signals a potentially major behavioral change. Inspect business logic, payment/order states, event pipelines, and data correctness before proceeding.

## 25. Sample Runbook for a Safe Rollout

### Pre-Deployment

- [ ] Artifact built/tested with version and immutable image digest.
- [ ] API, event, and database schema changes identified; cross-versions compatible.
- [ ] Baselines established for technical and business SLIs.
- [ ] Capacity headroom and sensible resource requests/limits in place.
- [ ] Readiness/startup/liveness probes and graceful shutdown configured.
- [ ] Smoke tests and rollback target prepared.
- [ ] Data migration, session, and in-flight request handling verified.
- [ ] Dashboards include `service_version`, deployment markers, and trace/log correlation.
- [ ] Operational owner and explicit guardrails assigned.

### During Deployment

- [ ] Confirm new Pods genuinely reach Ready.
- [ ] Verify actual traffic/version split, not just pipeline status.
- [ ] Watch 5xx, p95/p99, retries, saturation, queues, and correctness.
- [ ] Log traffic-step milestones and analysis outcomes.
- [ ] Pause if sample data is insufficient or metrics look anomalous.
- [ ] Halt/roll back if guardrails are breached.
- [ ] Preserve change event details for investigation.

### Post-Deployment

- [ ] Confirm all new requests route to the target version.
- [ ] Verify old instances drained cleanly and consumers/schedulers are in proper state.
- [ ] Check business success, data consistency, and logs/traces.
- [ ] Watch for delayed backlogs or late-emerging errors.
- [ ] Record deployment outcome and completion timestamp.
- [ ] Retain rollback window or scale down old resources per policy.
- [ ] Clean up feature flags and temporary resources when appropriate.

## 26. Common Design Mistakes

1. **Deploying 100% at once without guardrails:** massive blast radius on failure.
2. **Confusing rolling updates with canary:** having new Pods does not mean traffic ratio and cohorts are controlled.
3. **Readiness returning OK too early:** un-warmed Pods receive traffic.
4. **Liveness checking external dependencies improperly:** shared outages trigger restart storms.
5. **No connection draining:** in-flight requests fail with 502/503 when Pods terminate.
6. **maxUnavailable too high for current load:** capacity collapses mid-rollout.
7. **Insufficient cluster capacity for maxSurge/Green:** rollouts stall or degrade.
8. **Mutable image tags:** rollbacks may fetch the wrong binary.
9. **Incompatible API/database schemas:** v1 and v2 fail when coexisting.
10. **Blue and Green both running side-effecting schedulers/consumers:** duplicate execution.
11. **Canary routed to a non-representative cohort:** misleading metric comparisons.
12. **Auto-promoting canaries with too few requests:** insufficient data to catch defects.
13. **Monitoring only CPU/HTTP 5xx:** misses pricing bugs, duplicate orders, and dropped events.
14. **Omitting versions from metrics/traces/logs:** unable to tell which version caused symptoms.
15. **Ramping traffic too fast before metrics stabilize:** delayed consequences go unseen.
16. **Rolling back code without considering data migrations:** unsafe recovery.
17. **Forgetting sticky sessions/long-lived connections:** traffic switches do not take immediate effect.
18. **No post-deploy observation:** late errors in queues, caches, or batch jobs slip past.

## 27. Strategy Selection Checklist

Before choosing rolling, blue-green, or canary, answer:

- Is the service stateful? Does it hold long-lived connections or queue consumers?
- How long are startup/warm-up times?
- What are peak loads and per-Pod/cluster headroom?
- Can v1 and v2 coexist and share the database/schema safely?
- Is ratio/cohort-based routing and exposure measurement available?
- How fast must traffic revert to the previous version?
- Are business SLIs available to catch data corruption beyond HTTP errors?
- How might a bug in a 5% canary impact shared dependencies?
- Are feature flags available to disable features without rolling back the entire binary?
- Is the cost of running Blue and Green or extra canary replicas acceptable?
- Have stop/abort/rollback flows been tested under live-like traffic?
- Do dependent services tolerate the mixed-version window?

Do not force a single strategy onto every service. Low-risk stateless APIs often suit rolling updates; payment or pricing changes warrant canaries with business metrics; environments needing rapid traffic cutover with ample resources can leverage blue-green.

## 28. Key Takeaways

**Rolling updates** swap Pods incrementally, offering simplicity and resource efficiency. **Blue-green** maintains two environments and flips traffic, useful when isolated pre-cutover testing and fast switch-back matter. **Canary** ramps exposure incrementally based on live data, fitting higher-risk changes needing production validation.

All three demand reliable readiness, graceful shutdown, adequate capacity, version identification, observability, API/database/event compatibility, guardrails, and rollback plans. No strategy guarantees zero downtime or business correctness by itself.

In practice, picking the strategy is only step one. What makes deployments safe is **knowing which version actually serves users, measuring real impacts, halting when bad signals appear, and recovering without corrupting data or transactions**.

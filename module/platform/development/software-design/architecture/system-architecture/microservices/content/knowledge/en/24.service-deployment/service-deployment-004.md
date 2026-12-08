# Readiness, Liveness, and Startup Time

## 1. Objectives and Scope

A service can have a **running process** yet not be ready to accept requests: the application may still be initializing its Spring context, connecting to databases, loading configuration, or waiting for essential caches. Conversely, a service can be processing normally yet temporarily lose connectivity to an external provider. If a deployment platform confuses these two states, it can route traffic too early to a Pod, restart entire fleets of instances during a dependency outage, or roll out a new version in a way that takes the whole service offline.

In Kubernetes, probes help the platform observe **three distinct questions**:

1. **Startup:** has the container had enough time to finish starting up?
2. **Readiness:** should this instance receive new traffic?
3. **Liveness:** is the process in a state that requires restarting to recover?

These three signals drive three different decisions. They do not replace transaction monitoring, tracing, SLOs, or business-state tracking. A §Ready§ Pod does not guarantee every request will succeed, a §Live§ Pod does not prove all dependencies are healthy, and a long-running Pod is not necessarily §Ready§.

This document focuses on microservice deployments with Kubernetes and Java/Spring Boot applications. YAML examples, endpoints, and timing thresholds are illustrative; adjust them to your actual runtime, version, workload, and dependency graph.

After this lesson, you will be able to:

- Distinguish the purpose, outcome, and consequences of each probe type.
- Design health endpoints that accurately reflect traffic-serving readiness, process health, and startup progress.
- Calculate realistic startup budgets to prevent §CrashLoopBackOff§ or stalled rollouts caused by overly strict probes.
- Configure §startupProbe§, §readinessProbe§, and §livenessProbe§ with appropriate §periodSeconds§, §timeoutSeconds§, §failureThreshold§, and §successThreshold§.
- Integrate probes with rolling deployments, graceful shutdown, autoscaling, and service discovery.
- Determine which dependencies should affect readiness and which should not trigger restarts.
- Test slow startups, dependency failures, deadlocks, traffic draining, and rolling updates.
- Measure, alert on, and investigate probe failures instead of guessing root causes from §NotReady§ status.

## 2. State Model: Running, Live, and Ready

Three concepts are easily conflated:

| State | Meaning | Practical Question |
|---|---|---|
| Process/container running | Main process is still alive | Is PID 1 or the application process still executing? |
| Live | Can the application continue making progress, or does it need a restart? | Is there an unrecoverable deadlock/hang? |
| Ready | Are conditions met to accept new requests? | Has the instance initialized and can it serve assigned traffic? |

Examples across scenarios:

| Scenario | Process | Expected Liveness | Expected Readiness | Appropriate Action |
|---|---|---|---|---|
| JVM loading classes, initializing app | Running | Startup probe protects initial phase | Not ready | Wait for startup |
| App initialized, mandatory cache not yet built | Running | Live | Not ready | Do not route traffic yet |
| Normal operation, handling requests | Running | Live | Ready | Route traffic |
| Shared DB glitches for a few seconds, app retries | Running | Live | Depends on serving contract | Limit traffic or return proper errors; do not auto-restart fleet |
| Unrecoverable deadlock | Running | Not live once confirmed | Typically not ready | Conditional restart |
| Shutting down and draining connections | Running | May remain live | Not ready | Stop routing new requests, finish old ones |
| Process exited | Not running | No longer an endpoint | Not ready | Container/controller restart policy applies |

**Quick mnemonic:** readiness decides *whether to receive new traffic*, liveness decides *whether to restart*, and startup decides *whether liveness/readiness should start checking yet*.

## 3. Actual Behavior in Kubernetes

Kubernetes provides three container probe types, each configurable via HTTP, TCP, exec, or gRPC depending on version and platform support.

### 3.1. Readiness Probe

When a readiness probe fails, the container is not restarted solely because readiness failed. Kubernetes updates the Ready condition accordingly, and the Pod is removed from ready endpoints for standard Service routing. EndpointSlice/kube-proxy/Ingress and traffic routers may take time to converge; **existing connections or direct traffic to Pod IPs do not necessarily stop instantaneously**.

Readiness runs continuously throughout the lifecycle after the startup probe (if configured) succeeds. Once readiness recovers, the Pod can be marked Ready again.

Use readiness for:

- Confirming startup completed and core dependencies/capabilities are ready to serve.
- Signaling planned shutdown or drain so no new traffic arrives.
- Isolating an instance during internal maintenance, mandatory cache warm-up, or instance-specific issues.
- Verifying safe access to data/resources owned by the instance.

Do not use readiness to assert completion of asynchronous business workflows; that belongs to business-process health metrics.

### 3.2. Liveness Probe

Consecutive liveness probe failures beyond threshold cause kubelet to **restart the container**. This is a heavy, costly action: the JVM must warm up again, caches are lost, in-flight work is interrupted, and load shifts onto other replicas.

Liveness fits situations where restarting can actually fix the process—such as a deadlocked or unrecoverably wedged app. It should **generally not depend directly on database, broker, DNS, or PSP availability**. If a shared DB fails and all Pods fail liveness simultaneously, the cluster falls into a restart storm that fixes neither the DB nor recovery.

Liveness does not replace timeouts, circuit breakers, backpressure, queue bounds, or dependency recovery logic.

### 3.3. Startup Probe

§startupProbe§ protects slow-starting containers. When configured, Kubernetes **disables readiness and liveness probes until the startup probe succeeds**. If the startup probe fails consecutively past its threshold, kubelet restarts the container. Once startup succeeds, the startup probe stops evaluating normal runtime health.

It is especially useful for:

- Java/Spring Boot apps with slow Spring context initialization, JIT, or complex dependency injection.
- Loading machine learning models, rule engines, or mandatory plugins before serving.
- Bounded bootstrap steps such as building indexes or in-memory structures.
- Apps needing warm-up longer than normal liveness thresholds allow.

Startup probes are **not a switch to ignore startup failures indefinitely**. Overly generous budgets can leave faulty deployments stuck for a long time before catching crashes or misconfigurations.

### 3.4. Without Declared Probes

Without a liveness probe, Kubernetes has no active probe to restart a running yet wedged process. If the process exits, container restart policies/controllers can still restart it. Without a readiness probe, default container readiness is not gated by custom app conditions, so the service may enter routing sooner than desired. Without a startup probe, readiness/liveness run from container start under their own thresholds.

## 4. Timeline from Deploy to Receiving Requests

Deployment progresses through multiple stages:

~~~text
Deployment spec applied
    |
    +--> Scheduler assigns node
    |
    +--> Node pulls image / creates sandbox
    |
    +--> Init containers (if any)
    |
    +--> Main container starts
            |
            +--> JVM/process startup
            +--> Framework/application initialization
            +--> Bind socket / HTTP server
            +--> Initialize mandatory resources
            +--> Startup probe success
            +--> Readiness probe success
                    |
                    +--> Pod Ready
                    +--> Service endpoints converge
                    +--> New traffic reaches Pod
~~~

Distinct milestones matter for timing measurements:

- **Scheduling delay:** from Pod creation to node assignment.
- **Image-pull time:** depends on image size, registry, network, and node caching.
- **Init-container time:** bootstrap or resource preparation before the main container starts.
- **Application startup time:** from process start until the app can serve.
- **Time to Ready:** from container start or Pod creation to Ready status, depending on measurement baseline.
- **Time to First Successful Request:** includes routing convergence, networking, and remaining warm-up.
- **Rollout completion time:** from applying the new revision until the full deployment meets rollout conditions.

A §startupProbe§ only monitors **the container it is attached to**; it does not fix slow image pulls or node scheduling shortages. When total rollout time lags, break down each phase rather than blindly raising §failureThreshold§.

## 5. Decision Flow of the Three Probes

~~~mermaid
flowchart TD
    A[Container started] --> B{Startup probe configured?}
    B -->|Yes| C{Startup probe succeeds?}
    C -->|No, under failure budget| D[Wait and probe again]
    D --> C
    C -->|Failure threshold reached| E[Restart container]
    C -->|Yes| F[Enable liveness and readiness checks]
    B -->|No| F
    F --> G{Liveness healthy?}
    G -->|No, failure threshold reached| E
    G -->|Yes| H{Readiness healthy?}
    H -->|No| I[Pod not ready; stop new Service routing]
    H -->|Yes| J[Pod ready for Service routing]
    I --> H
    J --> H
~~~

This is a conceptual decision flow. In reality, kubelet schedules probes periodically, readiness may run off-cycle while not Ready, and status propagation has latency; do not use this diagram to infer millisecond-exact execution order.

## 6. Health Endpoint Contracts in the Application

Never let all three endpoints call the same §SELECT 1 FROM database§ query and return §200§ on success. That turns a brief DB outage into a full fleet restart.

### 6.1. Liveness Endpoint

For example, §GET /actuator/health/liveness§ or §GET /livez§.

Goal: check whether the application can still make forward progress. If the HTTP handler responds and framework liveness state is valid, it can return success without querying every external dependency.

Principles:

- Very lightweight, minimal memory allocation, and no deep network calls.
- Avoid querying DBs, brokers, caches, or external providers.
- Do not return sensitive data; a simple status suffices for kubelet.
- Fail only on conditions that a restart can realistically cure.
- Never turn liveness into a heavy business test that adds load when the system is slow.

### 6.2. Readiness Endpoint

For example, §GET /actuator/health/readiness§ or §GET /readyz§.

Goal: verify the instance can **accept and handle its assigned traffic**.

Conditions to consider:

- Application initialization finished; not currently draining or shutting down.
- Mandatory runtime configuration loaded and validated.
- Schema/migrations compatible with the running code version.
- Essential internal components ready (such as a mandatory in-memory index).
- Capable of fulfilling the serving contract; if an absolutely mandatory dependency is lost, evaluate the readiness policy deliberately.

**Dependency policy requires caution:** if every replica marks itself NotReady during a brief shared DB disconnect, the Service loses all endpoints even though the app could return controlled errors, serve cached fallbacks, or handle DB-independent routes. Decide based on dependency criticality, fallback behavior, and recovery paths—never dump every dependency into readiness automatically.

### 6.3. Startup Endpoint

You can reuse the lightweight liveness endpoint if it only returns success after initialization completes, or expose §/startupz§ if startup has distinct states. The startup endpoint returns §200§ once pre-probe initialization finishes, and fails while still bootstrapping.

In Spring Boot, health probes are backed by §ApplicationAvailability§; understand when the app transitions from bootstrapping to accepting traffic. Never treat "socket open" as proof that all mandatory components are ready.

## 7. HTTP, TCP, exec, and gRPC Probes: Choosing the Right Verification Depth

| Type | Succeeds When | Strengths | Limitations |
|---|---|---|---|
| HTTP GET | Returns a success status per Kubernetes rules | Matches HTTP services, easy to separate endpoints | Heavy handlers, auth/redirects, or wrong ports fail |
| TCP socket | TCP connection to port succeeds | Simple for raw TCP services | Open port does not prove app logic works |
| exec | Command inside container exits 0 | Inspects internal/runtime-specific state | Process spawn overhead, shell/tool dependency; easily heavy |
| gRPC health | gRPC Health Checking Protocol returns SERVING | Fits gRPC-native workloads | Requires service/port config and version support |

Kubernetes HTTP probes treat status codes 200–399 as success. Codes 4xx/5xx fail, as do timeouts. Never require user auth tokens on health endpoints if kubelet cannot supply them; instead restrict access via network/security policies and return minimal responses.

**TCP probes are insufficient** if the app binds its port early before finishing initialization. Conversely, an exec probe running a complex query adds significant overhead across hundreds of Pods. Match check depth to purpose.

## 8. Sample Kubernetes Configuration

Example Deployment for a Spring Boot API on port 8080:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-service
spec:
  replicas: 3
  selector:
    matchLabels:
      app: order-service
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  minReadySeconds: 10
  progressDeadlineSeconds: 600
  template:
    metadata:
      labels:
        app: order-service
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: order-service
          image: registry.example.invalid/order-service@sha256:REPLACE_WITH_VALID_DIGEST
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 60
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
            successThreshold: 1
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          resources:
            requests:
              cpu: "250m"
              memory: "512Mi"
            limits:
              memory: "768Mi"
~~~

This is an **illustrative manifest**. Replace the image digest, selectors, resources, Spring Boot version, URLs, policies, and production settings accordingly. §sha256:REPLACE_WITH_VALID_DIGEST§ is only a placeholder and cannot be pulled. Do not treat this example as a complete production deployment; real deployments also need `securityContext`, Services, RBAC, secrets, `NetworkPolicy`, observability wiring, and infrastructure constraints.

### 8.1. Probe Fields Explained

| Field | Meaning |
|---|---|
| §httpGet.path§ | Path queried by kubelet |
| §httpGet.port§ | Port number or declared port name |
| §initialDelaySeconds§ | Delay before first probe, if configured |
| §periodSeconds§ | Configured interval between probe checks |
| §timeoutSeconds§ | Per-probe timeout before counting as failed |
| §failureThreshold§ | Consecutive failures before declaring unhealthy |
| §successThreshold§ | Consecutive successes to recover health; must be 1 for liveness/startup |
| §terminationGracePeriodSeconds§ | Shutdown window after termination signal; configured on Pod, with certain probe-level overrides available |

For example, §startupProbe§ with §periodSeconds=5§ and §failureThreshold=60§ gives roughly a 300-second startup budget. This is an **operational estimate**, not a millisecond-exact kill guarantee, due to probe timing, timeouts, scheduling, and kubelet execution intervals. If an app normally takes 40 seconds yet startup fails after 30 seconds, the container will loop on restarts and never reach Ready.

### 8.2. Why Configure Both startupProbe and livenessProbe?

If an app takes 90 seconds to boot, yet 30 seconds of unresponsiveness at runtime signals a genuine hang, using one wide liveness threshold to cover startup delays hang detection throughout the rest of the lifecycle. Startup probes allow a **generous startup budget** alongside a **tight runtime liveness threshold**, each active in its proper phase.

### 8.3. Readiness Too Sensitive vs. Too Loose?

§failureThreshold=1§ and §periodSeconds=1§ can make readiness flap during brief event-loop stalls or GC pauses, churning traffic routing. Conversely, overly high thresholds keep unready Pods in endpoints too long. Tune from P99 health latency, GC pauses, dependency behavior, live traffic, and required reaction time. Monitor §Ready ↔ NotReady§ transitions to calibrate.

## 9. Spring Boot Actuator Example

With Spring Boot Actuator in a compatible version, Kubernetes probes can be enabled:

~~~yaml
management:
  endpoint:
    health:
      probes:
        enabled: true

server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s
~~~

Common default endpoints:

- §/actuator/health/liveness§
- §/actuator/health/readiness§

Spring Boot represents liveness/readiness via §ApplicationAvailability§. Across boot phases, the app transitions from unready to accepting traffic; during shutdown, readiness reflects rejecting traffic.

**Verify endpoint exposure for your Spring Boot version, security rules, and actual management port.** If Actuator runs on a separate management port, that management port can report healthy even when the main application port is hung. For HTTP APIs, probes should reflect the actual serving path, or use `additional-paths` on the main application port when supported by the framework version.

### 9.1. Running on the Main Application Port

Supported Spring Boot versions can expose additional health probe paths:

~~~yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
        add-additional-paths: true
~~~

This configuration can expose §/livez§ and §/readyz§ on the main application port. Verify via tests which endpoints actually exist and update §path§ in your manifest accordingly. Do not assume all Spring Boot versions share identical options and behavior.

### 9.2. Health Endpoint Security

Never expose stack traces, environment variables, secrets, DB credentials, or full dependency inventories broadly. Kubelet typically needs only a minimal status and HTTP status code. Separate access:

- §/livez§, §/readyz§: minimal status, reachable only by node/cluster routes that need them.
- Detailed §/actuator/health§: role/network-restricted, no printed secrets.
- Metrics/traces/logs: dedicated observability channels with separate access control.

If Spring Security blocks kubelet with 401/403, probes fail continuously even when the app is healthy. Test the exact path kubelet uses rather than opening all of Actuator to the public Internet.

## 10. Designing Dependency Health for Readiness

Whether readiness should check databases, caches, brokers, and PSPs is often debated. The answer depends on the **serving contract** and **error-handling design**.

### 10.1. Classifying Dependencies

| Category | Examples | Guidance |
|---|---|---|
| Mandatory startup state | Required config/schema, identity keys, local index | Startup/readiness must confirm before taking traffic |
| Local unrecoverable condition | Deadlock or stalled main loop | Liveness can fail if restarting can cure it |
| Mandatory request path | DB needed for all write endpoints | Readiness may check, but weigh fleet-wide outage risk |
| Optional capability | Email/Notifications not blocking checkout | Should not mark the entire API NotReady |
| External unreliable service | PSP, logistics partner | Use timeouts/circuit breakers/degradation; never fail liveness directly |
| Async worker dependency | Broker/consumer assignment | Readiness can reflect worker eligibility, but avoid dropping whole fleet on shared broker blip |
| Background maintenance | Cache refresh, indexing, analytics | Track via separate metrics if not blocking core serving |

### 10.2. Example: Shared DB Loses Connectivity

Suppose 10 Order Service Pods all mark themselves NotReady the instant DB queries fail. During a 5-second DB blip:

1. All Pods drop from Service endpoints.
2. Gateway/Ingress sees zero upstreams and returns 503.
3. If liveness also checks the DB, all Pods restart.
4. The DB recovers, yet JVMs need warm-up, extending downtime beyond the original fault.

A better approach keeps liveness healthy, bases readiness on real serving criteria with thresholds/hysteresis, uses circuit breakers, and returns controlled business/technical errors when the DB is truly unreachable. If a service has zero functionality without the DB, marking NotReady may be valid; what matters is a **systematic decision** backed by measured effects and fault testing.

### 10.3. Do Not Turn Probes into Load Generators

If every §/readyz§ runs a DB query, 10,000 Pods probing every 5 seconds generate ~2,000 queries/second even with zero business traffic. Never trigger expensive deep dependency checks per probe call.

You can cache state from an asynchronous health monitor with a TTL and threshold so the endpoint reads a lightweight snapshot. Handle stale snapshots carefully and recognize their limits; avoid staying Ready forever based on a check that succeeded minutes ago.

## 11. Startup Time: Measuring and Budgeting

Startup time comes from several sources:

- JVM startup, class loading, JIT, CDS/AOT depending on runtime.
- Spring context creation, component scanning, reflection, bean initialization.
- Connecting to DB, Kafka, Redis, config service; startup calls to dependencies.
- Schema validation or migrations placed in startup.
- Loading caches, rule sets, ML models, certificates.
- DNS, TLS handshakes, and secret fetches.
- CPU throttling from overly low requests/limits on busy nodes.
- Image pulls and init containers (count toward Pod Ready, though not toward the main container's `startupProbe` window after container start).

### 11.1. Milestones to Measure

Illustrative event timeline:

~~~text
10:00:00.000  Pod created
10:00:02.100  Pod scheduled
10:00:09.500  Image ready
10:00:10.000  Container started
10:00:26.200  Spring context refreshed
10:00:32.000  Main HTTP port listening
10:00:35.100  Startup probe success
10:00:38.000  Readiness probe success
10:00:39.200  Pod Ready / endpoint observed
10:00:39.800  First successful traffic response
~~~

From this data:

- Pod creation → Ready: ~39 seconds.
- Container start → readiness: ~28 seconds.
- Container start → startup probe success: ~25 seconds.
- Numbers will be skewed if timestamps come from systems with clock drift; normalize to UTC and understand source precision.

Do not blindly sum overlapping intervals. Startup probes may start while the HTTP port is still closed; failing inside the warm-up budget is expected.

### 11.2. Choosing a Failure Budget

Suppose normal startup times are:

- P50: 18 seconds.
- P95: 35 seconds.
- P99: 65 seconds.
- Under node CPU contention, up to 100 seconds.

Never set the startup budget to P50. Pick a margin covering reasonable tail latency plus resource variance—e.g., 120–180 seconds—while alerting on **abnormally slow startups**. If actual startup routinely pushes the threshold, profile each phase and optimize rather than raising the limit endlessly.

With §periodSeconds=5§ and §failureThreshold=36§, max startup time is roughly 180 seconds. While startup runs, liveness/readiness are inactive; operators must inspect startup progress, logs, and Pod events.

### 11.3. StartupProbe Does Not Cover Every Phase

Issues like §ImagePullBackOff§, unschedulable Pods due to node shortages, ConfigMap/Secret mount failures, or failing init containers prevent the main container from starting. Its §startupProbe§ never even runs; monitor Pod conditions, image pulls, Init status, and events.

### 11.4. Fast Startup Yet Not Ready

An app can open its socket quickly and load critical data asynchronously afterward. If readiness returns success immediately upon socket bind, initial requests hit §CacheNotReady§ or 503. Tie readiness to **ability to serve**, not merely a framework socket event.

## 12. Interaction with Rolling Updates

During a Deployment rolling update, Kubernetes creates new Pods and gradually terminates old ones per §maxSurge§, §maxUnavailable§, and Ready/Available checks.

Illustrative configuration:

~~~yaml
strategy:
  type: RollingUpdate
  rollingUpdate:
    maxSurge: 1
    maxUnavailable: 0
minReadySeconds: 10
progressDeadlineSeconds: 600
~~~

Meaning:

- §maxSurge=1§: allows total Pods to exceed desired replicas by 1 during rollout.
- §maxUnavailable=0§: aims to keep desired Available Pods intact per Deployment accounting during rollout, though it does not guarantee zero request errors.
- §minReadySeconds=10§: Pods must stay continuously Ready for at least 10 seconds before counting as Available for rollout progression.
- §progressDeadlineSeconds=600§: time limit for Deployment progress; exceeding it sets condition §ProgressDeadlineExceeded§, which does not automatically trigger rollback in all environments.

### 12.1. Why Is Readiness a Critical Release Gate?

If a new Pod opens its port and reports Ready too soon, the controller quickly scales down old Pods. Seconds later, the new Pod discovers missing schema, cache, or secrets—meanwhile rollout already cut serving capacity.

Accurate readiness ensures new Pods count as ready only when genuinely able to serve. Still, **readiness does not replace integration smoke tests, canary metrics, rollout monitoring, or business SLIs**.

### 12.2. Rolling Updates for Contracted Microservices

When Order and Payment change API/event schemas, every Pod can report Ready while still being incompatible with coexisting versions. Safe rollouts require:

- Backward-compatible API and event schemas during the old/new overlap window.
- Expand–migrate–contract DB migrations.
- Feature flags kept off until all dependencies are compatible.
- Canary or progressive delivery measuring latency, errors, and business metrics per release.
- Readiness checking mandatory config/schema without heavy tests that overload production.

## 13. Graceful Shutdown and Traffic Draining

When a Pod terminates or scales down, stop new requests and let active requests finish within an appropriate window.

Conceptual sequence:

~~~text
Pod deletion / termination begins
   |
   +--> EndpointSlice signals terminating/not ready
   |
   +--> preStop hook (if configured)
   |
   +--> SIGTERM sent to main process
   |
   +--> Application stops accepting new work
   +--> In-flight requests finish or cancel safely
   +--> Consumers pause/stop pulling new messages, commit/ack safely
   +--> Resources released
   |
   +--> Container exits
       (or SIGKILL after grace period)
~~~

Actual timing and overlap between endpoint updates, hooks, and signals depend on kubelet, controllers, and networking. Never rely on strict cross-component ordering. §terminationGracePeriodSeconds§ is the total termination budget covering hooks and in-flight work; §preStop§ does not add extra time on top of the grace period.

### 13.1. Spring Boot Graceful Shutdown

~~~yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s
~~~

Pair with §terminationGracePeriodSeconds§ larger than the total time actually needed for shutdown and overhead. Upon receiving SIGTERM, Spring Boot stops accepting new HTTP requests and waits for active ones up to the phase timeout. Shutdown paths for broker consumers and background jobs must be verified separately; never assume web server graceful shutdown covers every thread/job.

### 13.2. Readiness During Drain

If the app switches readiness to NotReady before shutting down, traffic routers still need time to stop sending requests. A §preStop§ hook can provide a buffer in some architectures, yet **a fixed sleep alone never guarantees zero downtime**. Combine protocol/keep-alive handling, load balancer draining, termination grace, and end-to-end tests.

For event consumers, failing HTTP readiness is insufficient. Stop polling new messages, complete or safely requeue active ones, commit offsets/ACKs per contract, and preserve idempotency.

### 13.3. When Shutdown Times Out

If a Pod is killed mid-payment before persisting status, clients/brokers may retry. That is why idempotency and recovery are mandatory. Never simply extend the grace period and assume data is safe: transactions, outboxes, and bounded replays remain essential.

## 14. Readiness, HPA, and Autoscaling

Horizontal Pod Autoscaler adds replicas when CPU or custom metrics climb. However, **creating replicas does not instantly add usable capacity**: new Pods need scheduling, image pull, startup, warm-up, and Ready status while existing replicas absorb the load.

Risks include:

- Rapid HPA scale-out launching many JVMs concurrently, triggering CPU bursts and DB connection storms.
- Unready Pods altering aggregate metrics and causing scaling oscillation.
- Liveness probe timeouts from CPU starvation during cold starts lacking a startup budget.
- Scale-in terminating Pods with in-flight jobs without draining or adequate §terminationGracePeriodSeconds§.
- Long warm-up times requiring buffer capacity/overprovisioning for spikes.
- Queue consumers scaling on lag while still needing partition assignment and rebalancing.

Measure **time from scale decision to usable capacity**. Tune CPU requests, startup budgets, HPA stabilization windows, and scaling signals against real workloads—never from a single benchmark run.

## 15. Readiness for Worker / Consumer-Only Services

Not every service exposes an HTTP API. A Kafka consumer or scheduled worker still needs clear signals for whether it can take work and is making progress.

Examples:

- **Startup:** app loaded configuration, established contracted connections, initialized message processors.
- **Readiness:** able to handle assigned partitions/work or satisfy the managing controller's condition; an HTTP endpoint is just one mechanism to report status if exposed.
- **Liveness:** process is making forward progress or detects unrecoverable deadlocks.
- **Shutdown:** stop polling/claiming new jobs, flush/commit/ACK safely, let unfinished messages retry idempotently.

Beware of tying readiness to holding active consumer-group partitions: a healthy idle instance may hold zero partitions simply because replicas outnumber partitions; that is not an error. Never design readiness so idle Pods get ejected from the group, triggering endless rebalance loops.

For one-off jobs (§Job§/§CronJob§), process exit success/failure and job-controller semantics matter far more than traffic-routing readiness. Never copy HTTP deployment probes verbatim onto every container without considering lifecycle.

## 16. Designing a Per-Service Probe Policy Table

Every microservice should have an explicit decision table:

| Service | Startup Condition | Ready Condition | Liveness Condition | Shutdown |
|---|---|---|---|---|
| API Gateway | Proxy/config loaded | Essential routes/certs active, accepting requests | Process/worker loop not stalled | Stop new connections, drain |
| Order API | Spring context, valid schema/config | Can serve primary operations per contract | Local application progress | Stop new orders, finish/cancel safely |
| Payment API | Valid credentials/clients configured | Can accept payment requests and apply degradation policy | No deadlock/irrecoverable loop | No new attempts, reconcile in-flight |
| Inventory API | Database client/logic initialized | Can accept reservation commands per policy | Local process progress | Finish atomic updates, ack properly |
| Notification worker | Consumer and templates/config ready | Worker can accept jobs per contract | Event loop/worker pool advancing | Stop polling, ACK/requeue cleanly |
| Search API | Compatible index metadata | Essential index/snapshot loaded | Search process not hung | Drain queries |
| Reporting worker | Scheduler/job config loaded | Depends on job model; may not need Service readiness | Process health | Persist checkpoints |

This table is a discussion template, not a rigid default. Each service must verify dependencies/fallbacks, error semantics, and restart triggers experimentally.

## 17. Anti-Patterns That Cause Downtime

### 17.1. All Three Probes Querying the DB

When the DB fails, startup, readiness, and liveness all fail. At runtime, liveness restarts every Pod. Once the DB recovers, a thundering herd hits it without warm caches or JIT, prolonging the outage. Keep liveness scoped to local health; design readiness dependency policies deliberately.

### 17.2. Using TCP Probes When the App Binds Its Port Early

An open port does not guarantee request handlers, auth, schemas, caches, or routing are ready. Readiness should verify ability to serve, e.g., via a lightweight HTTP health state. Measure real startup behavior.

### 17.3. Readiness Returning §200§ Without Reflecting Drain

A terminating Pod can still receive new requests while routes converge. Combine readiness transitions, termination signals, load balancer draining, and graceful shutdown.

### 17.4. Expensive Liveness Probes

Deep SQL queries or cascading downstream calls on every check add load and time out under pressure. Keep probes fast and move detailed diagnostics to dedicated observability channels.

### 17.5. Startup Budget Lower Than P99 Startup

Unready apps get restarted repeatedly before finishing boot. Inspect Pod events, §lastState.terminated§, startup logs, and resource-correlated startup metrics. Add sensible headroom.

### 17.6. Overly Long Startup Budget Masking Real Errors

Invalid credentials, failed schema migrations, or broken configs sit waiting for minutes before restarting. Non-recoverable errors should fail fast, emit clear reason codes, and let the controller handle them instead of returning "starting" endlessly.

### 17.7. Management Port Separate from Main Port

Probes on the management port pass while the main application port is deadlocked or misbound. Validate the actual serving path or expose additional health paths on the main port.

### 17.8. Failing to Re-Measure Startup After Changes

A newly added startup dependency pushes boot time from 20 to 90 seconds; next day's rollout starves capacity. Use CI/perf smoke tests, startup histograms, and review changes adding initializers.

### 17.9. Treating Ready as Full System Health

Pods are Ready while Payment returns 429 or workflows stall. Pair readiness with E2E metrics, error budgets, queue lag, and business outcomes.

### 17.10. Scaling Solely via Replica Count

New replicas take 2 minutes to start while traffic spikes last 20 seconds. Maintain capacity headroom, reduce cold starts, pre-warm, or choose fitting scaling policies.

## 18. Functional Testing of the Three Probes

Never treat §kubectl get pods§ showing READY as sufficient proof. Write targeted tests with explicit expected outcomes.

| Test | Injected Stimulus | Expected Outcome |
|---|---|---|
| Normal startup | Deploy new revision | Startup succeeds, readiness succeeds, traffic reaches only Ready Pods |
| Slow startup | Inject controlled initializer delay/CPU throttling | Startup probe waits within budget; no premature liveness restarts |
| Broken mandatory config | Missing secret reference/invalid schema | Fails fast or clearly fails startup; zero traffic routed |
| Temporary dependency loss | Disable test DB/PSP for a few seconds | Liveness does not restart fleet; readiness obeys contract |
| Unrecoverable local deadlock | Deliberately hang handler/worker in test env | Liveness detects/restarts if designed for that failure mode |
| Readiness flips false | App enters drain/maintenance | Pod stops receiving new Service traffic after routing convergence |
| Shutdown with in-flight requests | Delete Pod mid-long-request | Request finishes/cancels cleanly within grace, idempotent retry works |
| Rolling update | Deploy old→new with §maxUnavailable=0§ | New Pod Ready before old capacity drops, no metric regression |
| Autoscaling | Load spike creates new Pods | Time to usable capacity stays within budget |
| Probe flapping | Short delay/GC pause, network jitter | No unexpected continuous Ready flapping |
| Consumer restart | Kill worker after DB commit before ACK | Safe redelivery, zero duplicate side effects |

### 18.1. Checking HTTP Endpoints in Test Environments

Illustrative commands when the service runs locally:

~~~bash
curl -i http://localhost:8080/actuator/health/liveness
curl -i http://localhost:8080/actuator/health/readiness
~~~

Never conclude from localhost checks on a developer machine that kubelet can reach the endpoint inside the cluster. Verify security, address/port binding, container networking, and readiness conditions in-cluster. Fault-injection tests must stay within authorized environments and scopes.

### 18.2. Testing in Kubernetes

Non-mutating observation commands:

~~~bash
kubectl get pods -n orders -o wide
kubectl describe pod order-service-example -n orders
kubectl get deployment order-service -n orders
kubectl rollout status deployment/order-service -n orders
kubectl get endpointslice -n orders
kubectl logs pod/order-service-example -n orders --previous
~~~

Namespace/Pod names are placeholders. §--previous§ only returns logs if the container restarted and prior logs exist. In multi-Pod environments, inspect §describe§ events and container restart counts before drawing conclusions from a single log.

### 18.3. Reading Pod Error States

Common conditions:

- §Startup probe failed§: endpoint never opened or failed within threshold; may indicate slow app init or a real crash/bug.
- §Readiness probe failed§: Pod marked NotReady, not necessarily restarted; check app state, endpoint, and networking.
- §Liveness probe failed§: container may restart past threshold; inspect root reason, GC/CPU starvation, and timeouts.
- §CrashLoopBackOff§: container repeatedly crashes/restarts with backoff; check startup probes, app exceptions, or resources.
- §OOMKilled§: container killed by memory limit, not a health endpoint bug; investigate memory sizing/leaks.
- §ImagePullBackOff§ / §ErrImagePull§: image/registry issue; main probes haven't started running yet.
- §ProgressDeadlineExceeded§: rollout did not progress within deadline; check Pod Ready state, images, crashes, quotas, and readiness flapping.

## 19. Observing and Measuring Startup/Readiness

Every deployment should record:

- Application version and image digest.
- Config revision, feature flag revision, secret reference version (never log secrets).
- Timestamps for Pod created, scheduled, container started, startup success, and Ready.
- Restart counts, reasons, and OOM events.
- Readiness transition counts and total time spent NotReady.
- Sanitized failure reasons.
- Available/Unavailable Pod counts, rollout duration, and canary traffic errors.
- Request latency/errors and business outcomes after traffic reaches Pods.

### 19.1. Suggested Metrics

~~~text
app_startup_duration_seconds
app_readiness_transition_total{to_state="ready|not_ready",reason="..."}
app_liveness_failure_total{reason="..."}
app_health_check_duration_seconds
deployment_time_to_ready_seconds
deployment_available_replicas
deployment_unavailable_replicas
container_restart_total
request_error_rate
request_duration_seconds
workflow_completion_rate
~~~

These are illustrative names; do not assume Kubernetes or Spring Boot exports these exact strings by default. Inspect actual metric names from kube-state-metrics, cAdvisor, kubelet, and your application registry. Never place unbounded identifiers like Pod UID, order ID, or secrets into labels. Failure reasons should use a bounded enum such as §config_invalid§, §initializing§, §draining§, or §resource_exhausted§.

### 19.2. Per-Rollout Dashboard

A rollout dashboard should display:

1. Desired/updated/ready/available replicas over time.
2. Histogram or P50/P95/P99 time-to-ready per release.
3. Restart counts and termination reasons.
4. Readiness flapping, startup failures, and liveness failures.
5. Traffic RPS, P95/P99 latency, and 5xx/429s through the Gateway.
6. Queue lag and business workflow error/stuck metrics.
7. Config/schema versions, rollout timestamps, regions, and nodes.

Ready Pods paired with dropping workflow completions signal a problem requiring investigation. Conversely, Pods temporarily NotReady during startup while rollout retains enough capacity can be completely normal.

## 20. Scenario-Based Incident Investigation

### 20.1. Pods Restarting Repeatedly After Deploying a New Java Version

Symptoms: §CrashLoopBackOff§ and startup/liveness failure events. Investigation steps:

1. Confirm which probe actually failed and when the container started.
2. Inspect §kubectl describe pod§, container §lastState§, previous logs, and memory events.
3. Compare startup duration, Java version, CPU requests/limits, classpath, and new initializers.
4. Verify endpoint/port/path; check if Actuator security returns 401/403.
5. If startup is valid yet slower, tune startup budget based on P99 and optimize boot.
6. If config/secrets are invalid, fix the root cause or fail fast with a clear reason.
7. Confirm Pods reach Ready and traffic/SLIs recover after remediation.

### 20.2. All Pods NotReady During a Database Disconnect

Symptoms: Service has zero endpoints, Gateway returns 503, even though the app hasn't crashed.

1. Check whether readiness includes a DB health indicator.
2. Identify which endpoints truly need the DB and whether fallbacks exist.
3. Re-evaluate readiness policy for shared dependency outages; never blindly force "green" at the expense of correctness.
4. Ensure liveness does not depend on the DB.
5. Verify circuit breakers, timeouts, rate limits, cache fallbacks, and recovery behavior.
6. Run fault tests simulating short and prolonged DB outages; measure user-facing errors, recovery time, and queue state.

### 20.3. Green Deployment Yet 503 Errors for the First 30 Seconds

Symptoms: Pods become Ready quickly, yet initial requests fail.

- Is the probe hitting a separate management port?
- Does the app run mandatory warm-up/indexing after §ApplicationReadyEvent§?
- Does readiness turn true early, then flap while caches remain unready?
- Are Istio/Ingress/Service endpoints converging slowly?
- Is there an incompatible schema/event mismatch while old and new coexist?
- Is §minReadySeconds§ long enough to catch brief flapping?
- Did smoke tests actually exercise business flows through the Gateway once the new revision took traffic?

Never just bump §initialDelaySeconds§ without understanding the true readiness milestone.

### 20.4. Pod Terminated Yet In-Flight Requests Dropped

Inspect §terminationGracePeriodSeconds§, Spring graceful shutdown, async worker stops, preStop hooks, keep-alive, LB draining, route propagation, and request durations. For side-effecting transactions, verify idempotent retries and recovery. Requests exceeding the grace period need checkpoint/cancel/retry designs or an operationally bounded grace increase.

### 20.5. Slow Scale-Out During a Flash Sale

Measure the time from HPA scaling decision to Pod Ready and serving traffic. If it takes 90 seconds while spikes last 20 seconds, reactive scale-out cannot catch up. Address via capacity headroom, faster image/JVM startup, avoiding connection storms, pre-warming, leading-indicator HPA signals, queueing/backpressure, and sensible request limits.

## 21. Startup Performance in Java and Spring Boot

No single JVM tuning flag is fastest everywhere. Pinpoint bottlenecks by phase:

| Phase | Signal | Optimization Ideas to Measure |
|---|---|---|
| JVM/class loading | Time to main, class load count | Trim unused classpath dependencies, CDS/AOT where suitable |
| Spring context | Bean creation, component scan | Prune unused beans, audit auto-configuration |
| External config/secrets | Network waits, timeouts | Sensible caching/timeouts, avoid unnecessary sequential calls |
| DB/migrations | Locks, schema validation, migration duration | Run controlled migrations separately, avoid every Pod migrating concurrently |
| Client initialization | DNS/TLS, connection pools | Lazy/async init for optional parts, keeping readiness accurate |
| Warm-up/caches | Bulk fetches and memory | Bounded snapshots/preloads, measure net benefit |
| CPU throttling | CPU throttled time | Size requests/limits properly, avoid cold-start CPU starvation |

**Beware of lazy initialization:** it speeds up startup by deferring work to the first live request, hurting P99 or causing initial errors. If a resource is mandatory for core routes, readiness or warm-up tests must confirm it before routing traffic.

### 21.1. Never Run Breaking Migrations in Every Pod

If every new Pod runs heavy migrations on startup, rolling updates trigger races, DB locks, and timeouts. Manage migrations as controlled release steps with backward compatibility, clear status, and rollback plans. Readiness should only verify the schema required by the code version; it never replaces migration design.

## 22. Security Risks of Health Endpoints

Probe endpoints belong to the operational control plane and require protection:

- Expose minimal status only for liveness/readiness.
- Never return secret lists, JDBC URLs with credentials, stack traces, or internal topology publicly.
- Ensure kubelet can call endpoints under network policies without needing user auth tokens.
- Protect detailed diagnostic endpoints with proper authorization.
- Never let health handlers run arbitrary commands or queries built from external inputs.
- Monitor abnormal traffic to health endpoints if publicly reachable.
- Never let user-supplied headers or query parameters dictate Ready/Live status.

Detailed diagnostics belong in RBAC-protected, retention-governed logs/metrics/traces. Status probes should not become an admin API.

## 23. Designing a Phased Test Plan

### 23.1. Unit and Component Tests

Test §ApplicationAvailability§ logic, "starting/ready/draining" state transitions, valid guards, timeouts/fallbacks, and endpoint status codes. For custom health indicators, test dependency errors, slow responses, and recovery; avoid hitting real external dependencies in unit tests.

### 23.2. Integration Tests

Run Spring Boot against mocked or controlled containerized DBs/caches. Verify the app is NotReady before init finishes, Ready once serving begins, NotReady during drain, and still Live when an optional external dependency fails. For critical dependencies, test the exact designed policy.

### 23.3. Kubernetes Deployment Tests

Roll out to a test cluster and confirm:

- Startup probe protects containers from premature liveness restarts.
- Readiness flips true only once the app can serve.
- Old Pods retain capacity until new Pods turn Ready per rollout policy.
- A NotReady Pod stops receiving new Service requests after convergence.
- Shutdown with in-flight requests completes cleanly.
- When startup cannot finish, the deployment reports failure within finite time and logs clearly show why.

### 23.4. Performance, Soak, and Resilience Tests

Apply steady load while creating Pods, scaling out, killing Pods, and slowing dependencies. Measure P95/P99, error rates, queue backlogs, time-to-ready, restart counts, and business outcomes. Never test health endpoints from an isolated client while ignoring real traffic impact.

### 23.5. Rollback Tests

Deploy a new revision with broken readiness or incompatibility, verify pipelines/controllers detect the stalled rollout, execute platform rollback, and confirm the old version returns to Ready/serving. Never assume Deployments auto-rollback on §ProgressDeadlineExceeded§; rely on CD controllers or explicit operator procedures.

## 24. Deployment Checklist

### Pre-Deploy

- [ ] Every service explicitly defines startup, readiness, liveness, and shutdown behavior.
- [ ] Liveness does not depend directly on shared dependencies prone to transient outages.
- [ ] Readiness reflects ability to serve traffic, not just an open socket or running JVM.
- [ ] Startup budget matches measured startup distributions with a finite cap.
- [ ] Probes are fast, lightweight, return minimal status, and target the right path/port.
- [ ] Actuator security and application/management ports are verified.
- [ ] Rolling strategy, §minReadySeconds§, §progressDeadlineSeconds§, and headroom fit capacity.
- [ ] Graceful shutdown and termination grace period are configured.
- [ ] App handles retries/idempotency for interrupted side effects on Pod termination.
- [ ] Pod metadata carries app/config versions for troubleshooting.

### During Deploy

- [ ] Sufficient Available replicas remain throughout rollout.
- [ ] New Pods progress startup → Ready within expected timing; no restart loops.
- [ ] Probe failure reasons and readiness flapping are monitored.
- [ ] Traffic errors, latency, queue lag, and workflow outcomes show no regression.
- [ ] Old and new versions coexist cleanly across APIs/schemas.
- [ ] Canaries/rollouts have explicit halt and rollback conditions.

### Post-Deploy

- [ ] Time-to-ready recorded against baseline.
- [ ] Alerts configured for excessive restarts, prolonged NotReady, and stalled rollouts.
- [ ] Scale-in and shutdown drop zero messages or side-effecting requests.
- [ ] Dependency failures trigger designed degradation without restart storms.
- [ ] Traffic spikes do not outrun HPA due to startup latency.
- [ ] Metrics and health endpoints leak zero sensitive data.
- [ ] Incident runbooks point clearly to Pod conditions, logs, rollout history, traces, and business SLIs.

## 25. Practice Exercises

### Exercise A — Choosing Probes per Scenario

Classify a Java Pod in each scenario below:

1. Spring context not finished yet; HTTP port not open.
2. App is running, warming up a mandatory local search index.
3. Shared DB drops connections for two seconds then recovers; app uses a circuit breaker.
4. Thread pool suffers an unrecoverable deadlock.
5. Pod receives SIGTERM and is finishing active requests.
6. PSP returns 429 for one minute, while Order can validly record "pending payment" per contract.

For each case, state expected startup/readiness/liveness states, whether a restart should occur, and explain the dependency policy.

### Exercise B — Calculating Startup Budget

A service has P50 startup of 25 seconds, P95 of 60 seconds, P99 of 90 seconds, and occasional CPU throttling stretching startup to 120 seconds. Design a §startupProbe§ with §periodSeconds=5§ and pick a §failureThreshold§ with reasonable margin. Explain why a §livenessProbe§ with §failureThreshold=3§ and §periodSeconds=10§ would cause a restart loop without a startup probe.

### Exercise C — Rolling Update and Zero Downtime

Order Service has 3 replicas; each Pod takes 50 seconds to start, 15 seconds to warm up, and requests can take up to 20 seconds. Design §maxSurge§, §maxUnavailable§, §minReadySeconds§, and §terminationGracePeriodSeconds§; list measurements/tests to verify minimal disruption. Discuss limitations from Service endpoint propagation, keep-alive, and schema incompatibility.

### Exercise D — Diagnosing CrashLoopBackOff

A Spring Boot Pod restarts continuously. Logs show no exceptions; each container runs ~30 seconds, and events report liveness failures. The readiness endpoint returns 503 for the first 45 seconds while loading caches.

List hypotheses and minimal changes to distinguish slow startup, misconfigured path/port, probe timeout, and genuine deadlock. Design how to measure time-to-ready before adjusting thresholds.

### Exercise E — Dependency Outage

Ten Payment Service Pods all check the PSP in both liveness and readiness. The PSP loses network connectivity for 20 seconds. Describe likely consequences, redesign live/ready policies, timeouts/circuit breakers, and recovery testing to prevent double charges or stuck payment attempts.

### Exercise F — Worker Shutdown

Notification Service consumes Kafka events. Kubernetes scales in a Pod right after it commits a side effect but before ACKing the message. Design the stop-poll sequence, flush/commit/ACK or redelivery handling, idempotency, and grace period. Explain why HTTP readiness=false is insufficient to prevent duplicate processing.

## 26. Key Takeaways

In service deployment, always separate three decisions:

- **Startup probe:** lets applications complete valid initialization while catching unbootable failures within finite time.
- **Readiness probe:** routes traffic only to instances genuinely able to serve and pulls instances out when unready or draining.
- **Liveness probe:** triggers restarts strictly when a process enters a state where restarting can restore health.

The three probes are only lifecycle signals. Safe deployment also depends on **measured startup performance, dependency policies, rolling updates, graceful shutdown, autoscaling, version compatibility, and business-outcome metrics**. A reliable system does not just show green Pods—it routes traffic accurately, completes in-flight requests, and recovers from faults without losing or duplicating side effects.

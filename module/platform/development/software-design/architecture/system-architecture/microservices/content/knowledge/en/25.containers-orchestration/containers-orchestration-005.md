# Health Probes and Application Lifecycle Interaction

> **Context:** Software Design Architecture -> System Architecture -> Microservices -> Containers and Orchestration. This guide covers designing, configuring, and testing health probes for containerized applications—especially on Kubernetes—and explains how probes interact with startup, readiness, liveness, overload, graceful shutdown, and rolling deployments. Examples use Java / Spring Boot, though the principles apply across runtimes and orchestrators.

## 1. Why Health Probes Are Part of Microservices Architecture

In microservices, a live OS process does not mean an instance is ready to handle requests. A container may be running while still initializing, temporarily disconnected from a critical dependency, warming caches, or draining active connections ahead of termination during a rollout. Conversely, a brief external dependency hiccup does not mean the application process itself is broken and needs restarting.

When an orchestrator relies purely on process existence, failure modes quickly emerge:

- **Cold start:** The HTTP port opens before database migrations, cache warm-up, consumer group assignments, or bootstrapping complete; live traffic arrives prematurely.
- **Stalled processing:** Event loops or thread pools deadlock even though the process remains alive and its TCP port stays open.
- **Transient external outage:** Every Pod restarts simultaneously because health checks ping a momentarily unavailable database; a restart storm amplifies the outage.
- **Rolling deployment:** Terminating Pods receive new requests after shutdown begins, or new Pods take traffic before being ready.
- **Overload:** Probes compete with request threads for CPU, time out, and trigger restarts precisely when stability matters most.
- **Asynchronous workers:** An HTTP port reports green while the message consumer stopped polling, or the consumer stopped while readiness still signals capacity.
- **Misconfiguration:** A service returns `200` despite missing secrets, mismatched schemas, or inability to execute its assigned workload.

A **health probe** is a periodic check used by an orchestrator or monitoring layer to determine operational status. Every probe result must carry **clear actionable semantics**: should it receive traffic, does the container need a restart, or does it simply need more initialization time?

A well-designed probe does not merely check "can it return 200"; it accurately expresses the decision of the layer consuming its signal.

## 2. The Three Core Kubernetes Probes

| Probe | Question Answered | On Exceeding Failure Threshold | When Useful |
|---|---|---|---|
| **startupProbe** | Has the application finished booting? | Kubelet kills and restarts the container per `restartPolicy` | Long cold starts, heavy initialization |
| **readinessProbe** | Should this instance accept new traffic or work right now? | Pod is marked unready and removed from ready Service endpoints | Bootstrapping, critical dependencies, draining, intentional load shedding |
| **livenessProbe** | Is the process healthy or stuck in an unrecoverable state requiring restart? | Kubelet restarts the container upon reaching `failureThreshold` | Deadlocks or corrupted internal state cured by restart |

**Do not conflate their effects:** Failing readiness **does not restart** the container. Failing liveness **does not merely remove the Pod from load balancing**; it terminates and restarts the container. Startup failures can likewise trigger restarts. A service can be live yet unready—such as while booting, draining, or temporarily unable to accept work.

### 2.1. Startup Probe

`startupProbe` prevents liveness checks from killing slow-starting applications. When `startupProbe` is configured, Kubernetes **defers liveness and readiness probes until `startupProbe` succeeds**. Once it passes, liveness and readiness take over normally. A startup probe is not meant to verify database connectivity indefinitely after boot.

For example, if a service needs up to two minutes to bootstrap, a `startupProbe` with `periodSeconds: 5` and `failureThreshold: 30` grants roughly a 150-second budget (excluding execution timing, timeouts, and kubelet specifics). Base budgets on measured cold-start timings rather than arbitrary numbers.

### 2.2. Readiness Probe

Readiness indicates capacity to accept **new work**. When a Pod becomes unready, Kubernetes updates endpoint state so it is excluded from ready Service endpoints for new connections during network state updates. Propagation to `kube-proxy`, gateways, service meshes, or external load balancers **is not guaranteed to be instantaneous**.

A live-but-unready Pod may be initializing, draining, briefly resource-constrained, or recovering a mandatory dependency. Once recovered, readiness flips back to passing without restarting the container.

### 2.3. Liveness Probe

Liveness should fail only when **a restart can cure the condition**: prolonged deadlocks, unrecoverable internal corruption, or main processing loops wedged with no self-recovery path. Restarting every instance for a slow DB or network blip wipes caches, causes connection churn, and prolongs outages.

**Rule of thumb:** Liveness checks internal process viability; readiness checks serving capability; startup checks one-time bootstrap. Avoid reusing one heavy health predicate for all three simply out of convenience.

## 3. Container Lifecycle and Probe Interactions

~~~text
CREATE POD
    |
    v
Image pull / container start
    |
    v
Application bootstrap
    |
    +--> startupProbe fails temporarily -> keep checking
    |
    +--> startupProbe succeeds
              |
              v
       liveness/readiness active
              |
          readiness OK?
           /        \
          no        yes
          |          |
     Not Ready     Ready -> new traffic
          |          |
     retry probe    liveness check
          |          |
          +----------+
              |
         termination requested
              |
              v
      Pod marked terminating
              |
        preStop hook / TERM
              |
              v
       stop new work + drain
              |
              v
       finish in-flight + flush
              |
              v
             EXIT
~~~

In reality, Pod state also depends on Pod conditions, init containers, sidecars, readiness gates, restart policies, scheduling, service discovery, and controllers. This diagram captures the core application lifecycle.

**Common confusion:** Container `Running` is a runtime status; Pod `Ready` is a Pod-level condition. In multi-container Pods, readiness of every relevant container and any readiness gates affect overall Pod readiness. If a sidecar is unready, the Pod may stay out of endpoints even when the app container is healthy.

## 4. Choosing Probe Mechanisms: HTTP, TCP, Exec, gRPC

Kubernetes supports four mechanisms:

| Type | Mechanism | Advantages | Limitations |
|---|---|---|---|
| **httpGet** | Kubelet sends HTTP GET to Pod IP/port/path | Expresses app readiness/liveness cleanly | Requires an HTTP endpoint; must protect and keep checks lightweight |
| **tcpSocket** | Kubelet opens a TCP connection to the port | Simple, suits non-HTTP services | Open port does not prove app can process business work |
| **exec** | Kubelet runs a command inside the container | Works when no HTTP probe endpoint exists | Spawns a process per check, adding overhead; requires binary in image |
| **grpc** | Uses gRPC Health Checking protocol | Fits gRPC services implementing the health service | Requires health protocol implementation and careful port/probe config |

HTTP probes treat response codes **200–399** as success. A redirect or reverse proxy returning `302` makes the probe pass even if readiness logic is broken—design health endpoints to return `200` directly when healthy and `503` when unready, never redirecting to login pages.

A TCP probe can succeed when the OS accepts sockets even though worker pools are deadlocked. Conversely, an HTTP probe running on the main event loop catches stalled event loops, whereas a health handler isolated on a separate thread pool can falsely report live when the primary business path is dead. Match probe mechanics to your concurrency architecture.

gRPC Health Checking relies on the standard gRPC health service/status; kubelet will not automatically understand arbitrary custom `Health` RPC methods. Align protocol, port, and health handler config carefully.

## 5. Designing Health Endpoints: Minimal, Fast, Deterministic

A straightforward contract:

~~~http
GET /health/live HTTP/1.1
Host: pod.internal

HTTP/1.1 200 OK
Content-Type: application/json

{"status":"UP"}
~~~

When unready:

~~~http
GET /health/ready HTTP/1.1
Host: pod.internal

HTTP/1.1 503 Service Unavailable
Content-Type: application/json

{"status":"OUT_OF_SERVICE"}
~~~

Paths are illustrative. With Spring Boot Actuator, use `/actuator/health/liveness` and `/actuator/health/readiness` once probe groups are enabled and exposed. Keep YAML and application paths synchronized.

Technical requirements:

- Respond quickly, ideally reading known in-memory state and cheap internal checks.
- Perform no data writes, migrations, message publishing, or real payment calls.
- Avoid global locks or unbounded waits on DBs/APIs.
- Enforce timeouts and concurrency budgets; probes must never spark a dependency storm.
- Signal failure via HTTP status codes; keep diagnostic bodies free of secrets or stack traces.
- Require no user login session.
- Expose clear status/metrics so operators see why an instance is unready.
- Maintain sufficient stability/hysteresis so probes do not flap at tight thresholds.

Separate orchestration probes from deep **diagnostic health** endpoints used by operators. Diagnostic endpoints can inspect multiple dependencies, but kubelet should not poll heavy checks every few seconds.

## 6. Which Dependencies Belong in Readiness?

This is an architectural choice grounded in **real serving capability**. There is no rule stating "readiness must ping every dependency."

| Dependency / Situation | Typical Readiness Decision | Rationale |
|---|---|---|
| Required config unloaded or invalid schema | Not Ready / fail startup | Cannot serve requests accurately |
| Internal router, listener, or workers uninitialized | Not Ready | Not yet able to process requests |
| DB required for all operations with no retry/circuit breaker | Not Ready during bootstrap; evaluate carefully during cluster-wide outages | Marking all Pods unready removes every backend from gateways |
| DB serves only a subset of endpoints | Keep service Ready; fail affected endpoints cleanly | Remaining APIs continue providing value |
| Cache has DB fallback or stale data is permitted | Usually stay Ready | Losing cache does not eliminate serving capability |
| Telemetry backend unreachable | Do not fail liveness or readiness | Logging outages should not take down app uptime |
| External Payment API failing | Consider circuit breakers, degradation, controlled errors | Restarting or delisting all Pods will not fix a partner outage |
| Instance shutting down for rollout | Not Ready and stop accepting new work | Allows active requests to drain cleanly |
| Worker stopped polling broker for shutdown | Worker no longer ready for new work | Accurately reflects consumer state |

**Cascade risk:** If every Pod's readiness synchronously pings a shared database and that DB drops, all Pods go Not Ready simultaneously. Gateways and load balancers lose all backends—even for cached endpoints or controlled error responses. Distinguish **dependency availability** from **local instance capability**.

Readiness can reflect mandatory internal capabilities while surfacing dependency states via metrics, circuit breakers, and diagnostic endpoints. For services where 100% of requests require an absent dependency, shape readiness around SLOs and upstream gateway behavior rather than reflexively "pinging the DB."

## 7. Configuring a Kubernetes Deployment with All Three Probes

Example for a Java HTTP service with distinct health endpoints:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-service
  namespace: orders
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
  template:
    metadata:
      labels:
        app: order-service
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: order-service
          image: registry.example.com/order-service:1.8.0
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            successThreshold: 1
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
~~~

**Note:** This manifest is illustrative. The app must expose Actuator readiness/liveness endpoints on port 8080; exact paths and management ports depend on Spring Boot config. Image tags are illustrative; production rollouts should track verified digests/versions. Tune probe timings, replica counts, grace periods, and rollout strategies to measured cluster performance.

Behavior summary:

- `startupProbe` grants a generous bootstrap window; liveness and readiness wait until it passes.
- `readinessProbe` polls periodically to control traffic eligibility.
- `livenessProbe` restarts the container after consecutive failures hit the threshold.
- `terminationGracePeriodSeconds: 60` budgets controlled termination, including any `preStop` hook execution.
- `maxUnavailable: 0` and `maxSurge: 1` fit this 3-replica example, requiring sufficient quota and scheduler capacity for the surge Pod.

**Do not confuse `failureThreshold` with exact wall-clock seconds:** `periodSeconds`, `timeoutSeconds`, `initialDelaySeconds`, scheduling jitter, and kubelet execution affect actual timing. Measure under CPU pressure and cold starts rather than assuming arithmetic formulas equal strict SLAs.

## 8. Slow Startups and Coordination with Liveness

A Java/Spring Boot container builds dependency graphs, validates config, opens connection pools, warms caches, and loads initial data. If liveness starts too soon, Kubernetes kills the app right before boot finishes—forcing repeated cold starts.

Example timeline:

~~~text
t=0s     Container created
t=5s     Startup probe not yet passing
t=20s    JVM init, dependency injection
t=45s    Cache warm-up
t=70s    App listening on HTTP
t=75s    Startup probe succeeds
t=80s    Readiness succeeds => traffic starts flowing
~~~

Startup probes should verify the process bootstrapped cleanly without gating on unrelated dependencies that stretch boot times. If required config is missing, fail startup with a redacted error; restarts may continue until config is fixed, without ever reporting false readiness.

**Never use liveness to catch unready apps.** An alive app still booting does not need restarting simply because it cannot serve requests yet. Only after `startupProbe` passes should liveness guard against unrecoverable stalls.

## 9. Readiness During Rolling Deployments

A sequential Deployment rollout proceeds cleanly when:

1. Controller creates new-version Pods within `maxSurge`/`maxUnavailable` and quota bounds.
2. New Pods run bootstrap/startup.
3. `startupProbe` passes, and `readinessProbe` evaluates serving readiness.
4. Once new Pods turn Ready, the controller gains usable capacity and advances the rollout.
5. Old Pods enter termination and transition to terminating; new traffic stops routing to them.
6. Old Pods drain in-flight requests, close connections, and exit within the grace period.
7. Steps repeat until the new revision reaches desired replicas and availability.

An easily missed nuance is that **readiness does not prove end-to-end request success**: readiness can pass while ingress rules, mTLS, DB configs, or discovery fail. Pair rollouts with smoke tests and post-deploy error/latency monitoring.

Depending on config, Deployment `minReadySeconds` requires a Pod to remain continuously Ready for a set duration before counting as Available, preventing flapping Pods from falsely signaling healthy capacity—though it does not replace testing or SLO gates.

**With only one replica**, `maxUnavailable: 0` depends on creating the new Pod before deleting the old one, and connection handling/dependency state still determine whether zero downtime truly holds. Never promise zero downtime from `rollingUpdate` YAML alone.

## 10. Graceful Shutdown: From `SIGTERM` to Request Completion

When a Pod is deleted or rolled out, Kubernetes initiates termination within the grace period. Typically kubelet runs any `preStop` hook, then sends `SIGTERM` to the container's main process; if the grace window expires, the runtime forcefully kills remaining processes.

~~~text
Pod deletion requested
       |
       v
Mark terminating / update endpoint state
       |
       v
preStop hook (if configured)
       |
       v
SIGTERM to main process
       |
       v
Application enters draining state
       |
       +-- stop accepting new HTTP connections/work
       +-- stop broker polls or new job acquisition
       +-- finish/cancel in-flight by deadline
       +-- flush/commit messages and state safely
       +-- close external resources
       |
       v
Process exits
       |
       v
Container termination complete
~~~

EndpointSlice updates and traffic stop signals do not reach every proxy instantaneously. HTTP keep-alive, HTTP/2 multiplexing, mesh sidecars, and long-lived streams can keep delivering new requests after termination starts. Applications must proactively enter draining and refuse or bound new work.

### 10.1. Safe In-Application Shutdown Sequence

- Transition app state to **DRAINING**, failing readiness or signaling refusal before tearing down serving paths.
- Stop acquiring new jobs or pause broker consumers/pollers per broker semantics.
- Let active requests finish within an **in-flight budget**.
- Cancel or cleanly fail requests exceeding the budget, relying on idempotency/reconciliation to avoid lost side effects.
- Flush buffered logs/metrics under a tight timeout; never block shutdown indefinitely on telemetry.
- Commit/ack messages only after durable completion—never commit incomplete work just because shutdown started.
- Close listeners, thread pools, and DB connections cleanly, ensuring shutdown hooks execute.

Protocol mechanics differ: HTTP servers stop accepting new requests and drain active ones; TCP/gRPC/WebSocket use mechanisms like `GOAWAY` or close handshakes. Apps with long-lived streaming RPCs must enforce **drain timeouts** and client reconnect logic.

### 10.2. `preStop` Hooks and Grace Periods

`preStop` executes **before `SIGTERM`**, and its duration counts against `terminationGracePeriodSeconds`. An overly long sleep hook consumes the grace budget, leaving almost no time for in-flight draining once `SIGTERM` arrives.

For example, `preStop: sleep 10s` can give proxies time to observe endpoint removal, yet it is only a stopgap matched to measured propagation delay—not a substitute for server graceful shutdown. If `preStop` calls a local drain endpoint, ensure that endpoint is safe, idempotent, and requires no credentials exposed in manifests.

**Budget total duration as:** propagation delay + max in-flight request deadline + broker commit/outbox flush + resource close + safety margin. Excessive grace periods slow rollouts and consume Pod quotas; overly short ones drop requests and interrupt messages mid-flight.

## 11. Spring Boot Actuator Liveness and Readiness Example

Spring Boot provides `ApplicationAvailability` tracking two states:

- **`LivenessState`:** Internal viability (`CORRECT` / `BROKEN`).
- **`ReadinessState`:** Traffic readiness (`ACCEPTING_TRAFFIC` / `REFUSING_TRAFFIC`).

When configured, Actuator exposes probe groups:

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

This example targets Spring Boot versions supporting these properties; verify your framework version, ports, and paths. Exposing probes and Actuator endpoints must comply with deployment security policies.

Probe group endpoints:

~~~text
GET /actuator/health/liveness
GET /actuator/health/readiness
~~~

If Actuator runs on a separate management port, it may report healthy while the primary application port stalls due to exhausted request threads. To test the real serving path, consider exposing probe groups on the main server port or pairing with internal progress checks as supported by your framework.

**Do not add DB pings to liveness:** Spring Boot liveness should rely on internal state. For readiness, weigh DB health indicators carefully per Section 6 rather than blindly including every health indicator in the readiness group.

### 11.1. Signaling Unready When Draining Begins

An application can explicitly flip readiness to refuse traffic during shutdown:

~~~java
import org.springframework.boot.availability.AvailabilityChangeEvent;
import org.springframework.boot.availability.ReadinessState;
import org.springframework.context.ApplicationContext;
import org.springframework.stereotype.Component;

@Component
public class DrainController {
    private final ApplicationContext context;

    public DrainController(ApplicationContext context) {
        this.context = context;
    }

    public void stopAcceptingTraffic() {
        AvailabilityChangeEvent.publish(
            context, ReadinessState.REFUSING_TRAFFIC
        );
    }
}
~~~

This illustrates publishing an availability transition. Invoke it at the start of draining aligned with the app lifecycle and ensure listeners actually stop accepting new work. Publishing a readiness event **does not close existing TCP connections**, nor does it guarantee instant proxy cutover.

In Spring Boot, embedded server graceful shutdown, request handling, and shutdown responses vary across Tomcat, Jetty, and Netty versions; test directly on your chosen server rather than assuming uniform behavior.

## 12. Tying Probes to Asynchronous Lifecycles and Message Consumers

Health semantics for an HTTP service differ from a Kafka or RabbitMQ worker. A consumer may expose no business HTTP endpoints yet still needs to communicate work readiness.

Example consumer lifecycle:

~~~text
STARTING
  -> connect broker
  -> subscribe / join consumer group
  -> assignment ready
  -> RUNNING (receiving messages)
  -> DRAINING (stop fetching new messages)
  -> complete or hand off in-flight work
  -> commit/ack safely
  -> STOPPED
~~~

Worker readiness should not mean merely "broker reachable"; it should reflect **whether the consumer is ready to process messages**—for example, holding partition assignments if required. Even without inbound HTTP Services, readiness remains valuable for Pod conditions and rollout pacing, though flipping readiness unready **does not pause a Kafka consumer**. Workers must explicitly pause/stop polling and protect in-flight work.

For Kafka:

- Stop fetching new batches or pause partitions via client APIs while handling group heartbeats/rebalances cleanly until shutdown.
- Finish active records and commit **only contiguous completed offsets** per partition—never skip past incomplete records.
- Handle rebalances and idempotency when Pods lose assignments to prevent duplicate side effects.
- If drain times out, uncommitted work will be redelivered; consumers must tolerate redelivery safely.

For RabbitMQ:

- Cancel/stop new deliveries and manage prefetch and unacked messages.
- Ack only after durable side effects finish; disconnecting beforehand lets the broker redeliver.
- Avoid blindly requeueing failed messages in infinite loops; enforce bounded retries and DLQs.

For scheduled jobs, forbid starting new runs once `DRAINING`, persist checkpoints, or use expiring leases/locks. A worker can be live without being ready for new tasks—and that never justifies a restart.

## 13. Health Probes Under Overload: Preventing Restart Storms

An overloaded service slows liveness responses due to CPU or thread contention. If liveness is too sensitive, kubelet restarts Pods en masse. Restarts drop caches, churn DB connections, add cold-start CPU spikes, and push traffic onto surviving Pods—creating a vicious cycle.

Safeguards:

1. Keep probes lightweight with tight deadlines yet **enough `failureThreshold` to absorb jitter** from CPU scheduling and normal GC pauses.
2. Benchmark p99 health endpoint response time under load tests rather than assuming idle latencies hold.
3. Readiness can reflect admission control during sustained overload, using hysteresis to avoid flapping.
4. Use bounded queues, concurrency limits, rate limiting, and load shedding instead of delegating overload protection to liveness.
5. Ensure health handlers get scheduling priority without using an isolated green-reporting thread that masks a dead business event loop.
6. If every Pod goes Not Ready under overload, gateways lose all backends; weigh controlled `503` responses against total endpoint removal.
7. Keep liveness decoupled from external API failures, since restarts cannot fix external dependencies.

Suppose 3 Pods each sustain 100 req/s. When traffic jumps to 500 req/s, failing liveness and restarting all 3 Pods adds zero capacity—in fact, effective capacity drops to zero during cold starts. Proper solutions combine admission control, scaling where dependencies permit, and deliberate load shedding.

## 14. Tuning Thresholds and Avoiding Oscillation

Common probe parameters:

| Parameter | Meaning | Tuning Guidance |
|---|---|---|
| `periodSeconds` | Regular check interval | Fast enough to detect issues without adding load |
| `timeoutSeconds` | Per-check timeout | Above p99 probe latency under load + margin |
| `failureThreshold` | Consecutive failures before action | Covers transient recoverable hiccups |
| `successThreshold` | Consecutive successes to recover | Prevents readiness flapping; liveness/startup are constrained by Kubernetes rules |
| `initialDelaySeconds` | Initial delay before probing | Usable, though `startupProbe` handles long cold starts more cleanly |
| `terminationGracePeriodSeconds` | Termination window | Long enough for drain and cleanup without stalling rollouts |

Readiness can use a state machine with hysteresis rather than raw instantaneous CPU or queue thresholds:

~~~text
READY:
  queue_depth >= HIGH for sustained period
      -> NOT_READY

NOT_READY:
  queue_depth <= LOW for recovery window
      -> READY
~~~

Distinct `HIGH` and `LOW` thresholds provide hysteresis. Still, in many architectures, **load shedding via HTTP `429`/`503` at admission** behaves more predictably than repeatedly pulling Pods in and out of Service endpoints, which destabilizes rollouts and load balancing.

Never leave `timeoutSeconds: 1` solely because it is a common default if GC pauses or CPU throttling exceed one second under load. Conversely, multi-minute liveness timeouts delay deadlock detection. Tune from observed telemetry and failure models.

## 15. Naive Probes Produce False Conclusions

### TCP Liveness: "Open Port = Alive"

A TCP port can remain open while worker pools are deadlocked or exhausted. TCP alone fails to detect stalled execution. Prefer internal HTTP checks or main-loop progress heartbeats where appropriate.

### Readiness Pinging Every Downstream

Calling a DB, Redis, a broker, and 10 HTTP APIs on every readiness check multiplies probe traffic. When one upstream fails, every Pod flips Not Ready and probe retries pound the failing upstream. Check only essential local capabilities or read rate-limited background status state.

### Liveness Coupled to Database Connectivity

A brief DB outage restarts every Pod; simultaneous reconnect storms and migration retries trigger secondary outages. Liveness should detect only failures remediable by container restarts.

### Readiness Always Returning `200`

Returning `200` before config loads, workers initialize, or during active draining steers traffic to unready or terminating instances.

### All Three Probes Pointing to One `/health` Endpoint

Blurs causes and actions: one dependency blip restarts liveness, delists readiness, and breaks startup simultaneously. Give each probe distinct semantics even if JSON bodies share a status format.

### Health Endpoints Redirecting to Login

Returning `302` to a login page makes HTTP probes report success! Health endpoints must return direct `200`/`503` statuses protected via port, network, and architecture boundaries.

### Probes Bypassing the Main Execution Path

Endpoints running on an isolated management thread pool can report healthy while the primary web server sits wedged. Know whether you are probing the JVM process, listening socket, or real serving path, and supplement with metrics accordingly.

## 16. Security: Which Endpoints Should Be Exposed?

Health endpoints must never leak passwords, tokens, DSNs, detailed internal hostnames, or stack traces. Unauthenticated probe responses should expose only what orchestration needs (`200`/`503`). Deeper diagnostic endpoints for operators require authentication/RBAC and restricted visibility.

Practical hardening measures:

- Allow kubelet probes to reach Pod IPs and internal health ports cleanly.
- Never expose detailed diagnostic endpoints on public ingresses.
- Expose only required liveness/readiness groups with minimal payloads.
- Do not put login redirects in front of kubelet probes.
- Restrict access to management ports via `NetworkPolicy` or equivalent, accounting for actual node/kubelet probe paths.
- Keep secrets out of status reasons and exception messages.
- Log and emit metrics on readiness/liveness state transitions rather than logging every 5-second success.
- When using service mesh sidecar probe rewriting, verify the actual endpoint kubelet hits and how sidecar readiness affects the Pod.

**Probes are not a security control.** A healthy Pod does not authorize callers. Enforce authentication, mTLS, `NetworkPolicy`, and authorization along real request paths.

## 17. Deployments and `PodDisruptionBudget`

Health probes directly govern rollouts since the Deployment controller watches Pod `Ready` and `Available` states. Related controls include:

- **`maxSurge`:** Extra Pods permitted during rolling updates; requires quota and node capacity to schedule.
- **`maxUnavailable`:** Caps unavailable Pods during rolling updates; size against capacity and SLOs.
- **`minReadySeconds`:** Requires continuous readiness before counting a Pod as Available.
- **`progressDeadlineSeconds`:** Bounds rollout duration to detect stuck deployments.
- **`PodDisruptionBudget` (PDB):** Limits unavailable Pods during certain voluntary evictions; **does not replace** Deployment strategy settings and does not prevent crashes or involuntary outages.
- **Readiness gates:** Incorporates external signals into Pod readiness when strictly required and operationally backed.

A Pod lacking a `readinessProbe` is treated as ready as soon as its containers start, even before caches warm. Probes form the essential contract between application and orchestrator.

**Rollout tests must check more than replica counts:** verify new Pods reach Ready, real traffic succeeds, old Pods drain cleanly, error rates hold steady, and compatible rollbacks work.

## 18. Graceful Shutdown Across HTTP, gRPC, and WebSockets

### Synchronous HTTP

Flip readiness to Not Ready when draining, stop accepting new requests as supported, let in-flight requests run until deadline, and return controlled errors for unfinished work. Protect side-effecting endpoints with idempotency/reconciliation since clients may time out mid-flight.

### HTTP Keep-Alive and HTTP/2

Open connections can continue sending requests after a Pod starts terminating. Never assume "EndpointSlice updated" means proxies closed existing sockets. Servers and proxies must actively drain connections and stop accepting new requests on terminating sockets.

### gRPC

For long-lived gRPC connections, trigger graceful stop (`GOAWAY`) so clients open fresh connections elsewhere. For streams outliving the grace period, you cannot wait forever—design reconnect logic, cursors/checkpoints, and deadlines.

### WebSocket / SSE

Persistent connections can stay open for minutes or hours. During Pod termination, send close/reconnect frames where supported, persist state externally, and implement client backoff/reconnect. Readiness alone never migrates an open WebSocket to another Pod.

### Background Tasks

Do not block Pod termination waiting on multi-hour tasks when grace periods last tens of seconds. Use checkpoints, leases/fencing, or small idempotent units so replacement Pods resume cleanly.

## 19. Liveness vs. Forward Progress

A process can answer `/health/live` while every business request stalls on an exhausted thread pool. Conversely, a batch worker can remain completely healthy during quiet intervals with zero incoming messages.

Track forward-progress metrics alongside probes:

| Signal | Meaning |
|---|---|
| `http_server_requests_in_flight` | Concurrent active requests |
| `http_request_duration` p95/p99 | User-experienced latency |
| `executor_active_threads` / `queue_depth` | Internal thread/queue saturation |
| `event_loop_lag` | Event loop delay |
| `last_successful_message_timestamp` | Recency of completed consumer work |
| `consumer_lag` / `oldest_message_age` | Broker backlog and drain health |
| `database_pool_active` / `pending` | Connection pool contention |
| `readiness_state_changes_total` | Readiness flapping frequency |
| `container_restarts_total` | Impact of liveness/startup failures |
| `probe_duration_seconds` | Probe cost and tail latency |
| `termination_drain_seconds` | In-flight drain duration during shutdown |

Do not wire every metric above directly into instantaneous liveness failures. Metrics empower SRE root-cause analysis; probes should execute simple, stable, recoverable orchestration decisions.

## 20. Testing Probes in CI

Health behavior is an operational contract and should be tested just like business logic.

### 20.1. Startup

- With missing required config, the app never reports ready and logs a redacted, clear failure.
- Within slow cold-start budgets, `startupProbe` waits appropriately without premature liveness kills.
- When bootstrap permanently fails, containers do not hang indefinitely claiming readiness.
- Once booted, readiness switches from false to true according to real capability.

### 20.2. Readiness

- Before initialization completes, readiness returns `503` (or failing contract).
- Once initialized, returns `200` and joins Service endpoints after controller/kubelet observation.
- Upon entering drain, readiness flips Not Ready and the app rejects or stops pulling new work.
- During transient mandatory-dependency errors, readiness obeys policy without cluster-wide flapping.
- Recovering from Not Ready returns to Ready without restarting when self-recoverable.

### 20.3. Liveness

- Healthy apps respond quickly even under expected peak load.
- Telemetry or non-critical external API failures do not fail liveness.
- Unrecoverable internal deadlocks/corruption trigger liveness failure past threshold.
- Isolated management ports do not report falsely healthy when the main request path is completely wedged without complementary monitoring.

### 20.4. Graceful Termination

- Send `SIGTERM` under active traffic; short requests finish, long ones respect deadlines.
- Once draining, the app acquires no new jobs/messages and closes connections cleanly.
- Consumers never ack/commit unfinished messages.
- Broker redelivery and client retries produce no duplicate business effects.
- Process exits within `terminationGracePeriodSeconds` under target load.
- Post-rollout, 5xx and timeout rates stay within acceptable thresholds.

Unit/component tests can drive lifecycle state transitions directly; cluster-level integration tests on Kubernetes/Compose validate actual routing, `SIGTERM` delivery, and termination timings.

## 21. Example Testing Readiness Semantics in Spring Boot

You can inspect `ApplicationAvailability` via the Spring context or invoke real HTTP endpoints using `WebTestClient` or `TestRestTemplate`. A simple state-transition example:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.boot.availability.AvailabilityChangeEvent;
import org.springframework.boot.availability.ApplicationAvailability;
import org.springframework.boot.availability.ReadinessState;
import org.springframework.context.ApplicationContext;

import static org.assertj.core.api.Assertions.assertThat;

class AvailabilityTransitionTest {
    private final ApplicationContext context;
    private final ApplicationAvailability availability;

    AvailabilityTransitionTest(
        ApplicationContext context,
        ApplicationAvailability availability
    ) {
        this.context = context;
        this.availability = availability;
    }

    @Test
    void entersRefusingTrafficDuringDrain() {
        AvailabilityChangeEvent.publish(
            context, ReadinessState.REFUSING_TRAFFIC
        );

        assertThat(availability.getReadinessState())
            .isEqualTo(ReadinessState.REFUSING_TRAFFIC);
    }
}
~~~

This is an **illustrative skeleton**, not a standalone runnable JUnit test: it requires a Spring test context to inject `ApplicationContext`/`ApplicationAvailability` and proper state cleanup afterward. For complete verification, query the HTTP endpoint, check status codes, and verify traffic drain and endpoint updates in Kubernetes. Never treat a unit assertion on an enum as proof of cluster-wide draining.

### Deployment Test Scenario

~~~text
Given: 3 Ready replicas, with active 15-second requests
When: rolling out a new image version
Then:
  - New Pods receive no traffic prior to passing readiness
  - Old Pods are marked terminating and stop receiving new requests
  - In-flight requests complete within the grace budget if supported
  - Zero lost business transactions
  - No 5xx/timeout spike exceeding SLO
  - New Pods become Ready and maintain serving capacity
~~~

Capture timestamps for Pod `deletionTimestamp`, readiness flips, EndpointSlice changes, `SIGTERM` delivery, server stop, request completion, container exit, and error metrics. Include real sidecars and ingresses when they form part of the risk surface.

## 22. Incident Runbook: Repeated Pod Restarts

**Symptom:** Pods accumulate high restart counts, intermittent `503` responses occur, and Kubernetes events log startup/liveness probe failures.

Investigation steps:

1. Inspect events and container status: restart reasons, exit codes, startup/liveness timeouts, or `OOMKilled`.
2. Correlate restart timestamps with deployments, GC pauses, CPU throttling, heap pressure, and probe latency.
3. Check whether the liveness endpoint queries downstreams or runs expensive checks.
4. Confirm `startupProbe` grants enough budget for real cold starts and readiness does not fire prematurely.
5. If all Pods restart together during a DB blip, remove the DB check from liveness and review readiness policy.
6. If Pods are killed mid-drain, inspect `preStop` hooks, `SIGTERM` handling, server timeouts, and grace periods.
7. Apply one controlled change and load-test to verify the restart storm is eliminated.
8. Monitor restarts, 5xx rates, p99 latency, time-to-ready, and availability afterward.

Never raise `failureThreshold` infinitely just to hide a genuine deadlock. Distinguish **false-positive probes** from **genuinely wedged processes**.

## 23. Incident Runbook: Pod Running Yet Receiving No Traffic

**Symptom:** Container is `Running` with normal CPU, yet Service sends no traffic to it or rollouts stall.

Check sequentially:

- Is the Pod `Ready` condition `False`? Which container's `readinessProbe` is failing?
- Does the Pod have multiple containers/sidecars? Is a sidecar or readiness gate keeping the Pod unready?
- Are probe path, port, and scheme right—or returning `302` redirects or `401` auth errors?
- Did the app bind `127.0.0.1` instead of the Pod IP interface while kubelet probes the Pod IP?
- Are `NetworkPolicy`, service meshes, or probe rewrites interfering with probe paths?
- Did the app boot yet wait on a dependency for readiness? Check redacted logs and state transitions.
- Do Service selectors, EndpointSlices, `targetPort`, and DNS match Pod labels and ports?
- Are all Pods Not Ready together due to a shared dependency or overly aggressive overload readiness?

`Running` does not guarantee `Ready`, and `Ready` does not guarantee public ingress routing works. Isolate layer by layer instead of blindly restarting Pods.

## 24. Incident Runbook: Error Spike During Rolling Deployments

If timeouts, `502`, or `503` spike during deployments, check:

1. Did new Pods report Ready before bootstrapping or cache warm-up finished?
2. Did proxies keep routing new requests to terminating Pods over keep-alive/HTTP/2 connections?
3. Did the app execute graceful shutdown with sufficient drain time?
4. Did a `preStop` hook consume most of the grace period?
5. Were consumer jobs canceled mid-flight, acked prematurely, or lacking idempotency?
6. When did EndpointSlices, ingresses, and service meshes observe terminating state?
7. Did the rollout strategy lack `maxSurge` or quota, shrinking active capacity too far?
8. Did the new version introduce schema or config incompatibilities with concurrent old Pods?

Rollback helps when compatible, yet deployment errors often trace back to configs, secrets, DB migrations, or policies. Pinpoint root cause before re-deploying.

## 25. Additional Operational Principles

### 25.1. Probes Do Not Replace Metrics or Synthetic Transactions

Readiness and liveness are binary orchestration signals. They miss subtle bugs like `200 OK` responses with corrupted data, rising p99 latency, or partial workflow stalls. Pair probes with SLO metrics, tracing, and controlled synthetic transactions for critical flows.

### 25.2. Probe Timings Are Not Strict SLAs

Failure detection latency reflects `periodSeconds`, thresholds, timeouts, scheduler jitter, and kubelet loops. Endpoint propagation to proxies adds further delay. Measure real traffic loss and recovery windows rather than trusting paper math.

### 25.3. Probes Consume Real Resources

Every Pod answers health checks multiple times per minute. Across 1,000 Pods at a 5-second period, one probe type generates ~200 requests/second; if each probe hits a DB, probe traffic loads the DB. Keep probes cheap and prefer reading cached/local state.

### 25.4. Do Not Cram Every Decision into One Boolean

A service can be live yet degraded, serving HTTP while missing a broker consumer, or broken on only one secondary endpoint. Keep orchestration signals simple while exposing granular causes via metrics and diagnostic endpoints to avoid overly blunt restarts or delistings.

### 25.5. Separation of Responsibilities

- **Application:** Defines live/ready/draining states, graceful shutdown, and idempotency.
- **Orchestrator:** Executes probes, restarts, endpoint updates, and rollouts.
- **Gateway / mesh:** Updates routing and drains connections according to observed state.
- **Operations / SRE:** Owns SLOs, dashboards, alerts, runbooks, and rollout policies.
- **CI:** Tests transitions and termination under repeatable failure scenarios.

## 26. Common Mistakes Table

| Mistake | Consequence | Right Approach |
|---|---|---|
| Reusing one heavy `/health` for all three probes | DB blip triggers a restart storm | Separate startup, readiness, and liveness semantics |
| Liveness pinging the database | All Pods restart during a shared DB outage | Base liveness on internal process viability |
| Readiness returning `200` as soon as the port opens | Traffic arrives before bootstrap finishes | Reflect real serving capability |
| Liveness running too early | Kills slow-booting applications | Use `startupProbe` with a cold-start budget |
| Treating TCP probes as equivalent to business health | Port stays open during deadlocks | Use HTTP or progress-aware checks |
| Probes returning `302` to login | Redirects can register as probe success | Return direct `200`/`503` statuses |
| Health endpoints exposing secrets or stack traces | Leaks operational internals | Minimal public payloads; protect diagnostic endpoints |
| Probes polling dozens of downstreams every 5 seconds | Adds load and triggers cascades | Keep checks lightweight with cached status |
| Readiness flapping on brief CPU spikes | Endpoints and rollouts oscillate | Use hysteresis, thresholds, and admission control |
| `preStop` sleeping through the whole grace period | Leaves zero time for graceful drain | Budget `terminationGracePeriodSeconds` explicitly |
| Sending `SIGTERM` without stopping new jobs | Kills jobs mid-flight | Enter drain state, stop acquisition, checkpoint |
| Acking events before completion | Loses messages on shutdown | Ack/commit only after durable completion |
| Ignoring duplicate deliveries / retries | Double charges or duplicate side effects | Enforce idempotency and reconciliation |
| Equating Pod `Ready` with an open port | Misses config/dependency startup failures | Align readiness contract with capability |
| Relying on readiness alone for zero downtime | `502`/`503` during endpoint propagation | Drain connections and test real rollouts |
| Judging rollouts solely by replica counts | Ready Pods can still fail business flows | Use smoke tests, SLO gates, and traffic metrics |
| Ignoring sidecars and readiness gates | Pods stay mysteriously Not Ready | Inspect full Pod conditions across all containers |

## 27. Design and Implementation Checklist

- [ ] Clearly distinguish startup, readiness, and liveness and their respective actions.
- [ ] Add `startupProbe` if cold starts can exceed normal liveness budgets.
- [ ] Fail liveness only when restarting can fix internal state.
- [ ] Tie readiness to serving capability and service SLOs.
- [ ] Keep health endpoints fast, side-effect-free, and devoid of unnecessary secret reads.
- [ ] Never return login redirects or auth pages that fool kubelet probes.
- [ ] Prevent periodic probes from calling every downstream to avoid outage cascades.
- [ ] Select HTTP/gRPC/TCP/exec probes suited to architecture on the right port and path.
- [ ] Tune timeouts, periods, and thresholds from measured cold-start and load-test metrics.
- [ ] Model explicit `STARTING -> READY -> DRAINING -> STOPPED` states.
- [ ] Stop accepting new work during drain and finish in-flight work within budgets.
- [ ] Budget `SIGTERM`, `preStop`, and `terminationGracePeriodSeconds` together.
- [ ] Never ack/commit messages before durable completion; support redelivery and idempotency.
- [ ] Pair rolling deployments with resource budgets, rollout strategies, readiness, and smoke tests.
- [ ] Monitor restart counts, readiness transitions, probe latencies, and drain durations.
- [ ] Enforce network/access policies on health endpoints without leaking secrets or stack traces.
- [ ] Test slow startups, dependency failures, overload, `SIGTERM`, and rollouts in CI.
- [ ] Validate real cluster routing and termination behavior including ingresses and sidecars.
- [ ] Maintain runbooks for `CrashLoopBackOff`, `Running` Not Ready Pods, and rollout 5xx spikes.

## 28. Frequently Asked Questions

**Are health probes just an HTTP `GET /health` returning `200`?**

No. HTTP GET is merely one transport mechanism. What matters is that each probe answers a distinct operational decision: has startup finished, should this Pod accept new work, and must the process restart to recover?

**Should databases be checked in liveness?**

Generally no. A shared database outage cannot be cured by restarting every application Pod. Handle DB disruptions through readiness, circuit breakers, error handling, and metrics; fail liveness only for internal states fixable by a restart.

**Does Kubernetes restart a container when readiness fails?**

Not from readiness failure alone. The Pod is marked unready to receive Service traffic; restarts stem from liveness/startup failures or container exits.

**Is `startupProbe` always required?**

Not if startup is consistently fast enough for normal liveness settings. It is invaluable when cold starts are long or variable, shielding booting apps from premature liveness restarts.

**Can I replace HTTP probes with TCP probes?**

Yes, though TCP proves only that a socket accepts connections—not that business handlers can process work. Choose based on the failure modes you need to catch.

**Should readiness fail when an external API goes down?**

It depends on whether the service can still serve other routes or degrade gracefully. Pulling all Pods Not Ready when partial serving remains viable can create a larger outage. Design readiness around serving capability and measure behavior during dependency outages.

**Does `preStop: sleep` guarantee zero downtime?**

No. Sleeping only buys time for endpoint propagation; it consumes the grace budget and cannot replace server graceful shutdown. Stop accepting traffic, drain active work, handle keep-alive/gRPC/workers, and test under realistic load.

**Is Spring Boot Actuator sufficient on its own?**

Actuator supplies useful endpoints and lifecycle states, yet it does not make architectural choices for you: which dependencies gate readiness, when to drain, timeout budgets, embedded server shutdown behavior, or SLO enforcement. Integrate it carefully with Kubernetes manifests, client retries, and messaging semantics.

**Can readiness be used for CPU-based load balancing?**

Possible, though risky. Readiness flapping near CPU thresholds shunts traffic back and forth and reduces effective capacity. Prefer admission control, rate limiting, concurrency budgets, and resource/latency autoscaling; reserve readiness for when a Pod truly should not take more work.

**Why do `502` errors still spike during rollouts when Pods are Ready?**

Endpoint updates lag, proxies reuse keep-alive sockets, servers exit before draining finishes, or new configs/routes break. Readiness is only one piece of traffic shifting; inspect `SIGTERM`, `preStop`, grace periods, keep-alive, mesh/ingress behavior, and SLOs.

---

**Guiding Principle:** *Startup answers when an app has initialized; readiness answers when an instance should accept new work; liveness answers when a process needs restarting to recover. These three signals only work well when backed by explicit lifecycle states, genuine graceful shutdown, bounded in-flight budgets, dependency isolation, and real rollout testing.*

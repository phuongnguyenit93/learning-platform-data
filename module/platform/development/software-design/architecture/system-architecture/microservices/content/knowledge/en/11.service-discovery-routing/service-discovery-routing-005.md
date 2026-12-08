# Health Checking and Avoiding Routing to Unready Instances

## 1. Context and Objectives

In a microservices architecture, a capability such as Order or Catalog typically has multiple **service instances**. Not every instance is in a serving state: one instance may be starting up, another loading configuration, another may have just lost connectivity to an essential resource, and another may be preparing to stop for a new version deployment.

If a load balancer only checks whether a TCP port is open and forwards requests to every instance, the system can suffer 502/503 errors, timeouts, mid-flight request drops, or access to uninitialized data. Conversely, if health checks are overly sensitive, a minor glitch in a shared dependency can cause **all replicas to remove themselves from the routing pool**, making the service unavailable even though some functions still work.

The design question is: **At this moment, which instances can safely receive new requests, which instances need to be restarted, and how should traffic shift between versions without causing unnecessary errors?**

This lesson focuses on:
- Distinguishing liveness, readiness, startup, and degraded states.
- Designing health endpoints with clear semantics, low cost, and zero self-inflicted outages.
- Understanding how Kubernetes Services, EndpointSlices, gateways, load balancers, and registries use health signals.
- Avoiding sending traffic too early during startup/warm-up and too late during shutdown.
- Handling dependency outages, overload, retries, and scenarios where no Ready endpoints remain.
- Illustrative configurations for Spring Boot/Java and Kubernetes.
- Measuring, testing, and recording architecture decisions for real scenarios.

**Core principle:** A running process does not mean the service is ready. Readiness informs the decision of **whether to route new requests to an instance**; liveness informs the decision of **whether the instance needs to be restarted**. These two questions should not share a single unexamined condition.

## 2. Concepts to Distinguish

### 2.1. Process alive

A Java process can exist, hold an HTTP port open, and still accept TCP connections. However:
- The Spring context may only be partially initialized.
- A cache holding mandatory rules may not be loaded yet.
- The business thread pool may be exhausted.
- Connection pools may still be waiting on config or secrets.
- The app may have begun shutting down while finishing old requests.

Therefore, a successful TCP connect only confirms part of the network path, not business-processing capability.

### 2.2. Liveness

**Liveness** answers: is the instance still in an operable state to continue, or has it failed to the point of needing a restart?

In Kubernetes, when a liveness probe fails past its threshold, kubelet may restart the container. A good liveness probe typically:
- Responds quickly without generating heavy load.
- Focuses on the health of the process itself.
- Only fails on internal faults unlikely to self-recover otherwise.
- Does not require every downstream API/database to be working.

If liveness calls Payment and Payment suffers a regional outage, all Order pods could restart together. Restarting Order does not fix Payment and wastes CPU, cache warm-up, and triggers connection storms.

### 2.3. Readiness

**Readiness** answers: is the instance **eligible to receive new requests** through the configured routing path?

Readiness may not be met because:
- Essential startup/warm-up has not finished.
- Required local configuration is not valid yet.
- The instance transitioned into a draining state before shutdown.
- Essential local resources are insufficient to serve per contract.
- A dependency genuinely mandatory for all requests hitting the instance is unavailable, subject to cascading-failure protections.

In Kubernetes, a readiness failure prevents the Pod from being considered Ready to serve via a standard Service; **it does not restart the container**. Once the condition recovers, the instance can return to the pool.

Readiness is not a guarantee that previously routed requests will be aborted. Endpoint updates take time to propagate, and existing connections may remain open.

### 2.4. Startup

**Startup probes** serve slow-starting applications. When a startup probe is configured in Kubernetes, liveness/readiness probes are held off until the startup probe succeeds. If startup fails past its threshold, the container may be restarted.

For example, a Java service might take 30–50 seconds to load classes, initialize Spring, load configuration, and warm up. A liveness failure after a few seconds can cause `CrashLoopBackOff` even though the app could have finished starting. A startup probe allocates a dedicated startup window instead of overly relaxing regular liveness.

### 2.5. Dependency health

A service may check its database, broker, Redis, and related APIs. Yet not every dependency failure must mark the entire instance NotReady.

Ask: “Does this failure make **every kind of request entering the pool** unservable, and would routing to another instance help?”

Examples:
- The broker is temporarily failing, yet Order uses an outbox and still writes intents to its database: many commands can still be accepted.
- Redis fails, yet Catalog has a database fallback: it can still serve with suitable load limits.
- Recommendation fails, yet the product page can render without suggestions: no need to pull all of Catalog out of rotation.
- The write database is unavailable for all commands: it may need to return errors or pause accepting commands, yet service-wide readiness must be decided by traffic scope.

### 2.6. Degraded differs from NotReady

A service can be **degraded** while still providing a useful subset of functions. For example, users can still view order history while new order creation is unavailable. This should be recorded in metrics/API contracts, without necessarily flipping a single instance-wide readiness boolean to false.

## 3. Instance Lifecycle Model

An illustrative lifecycle:

    CREATED
       |
       v
    STARTING
       |
       | essential startup/warm-up
       v
    NOT_READY
       |
       | Conditions met
       v
    READY <---------> TEMPORARILY_NOT_READY
       |
       | rollout / scale down / shutdown
       v
    DRAINING
       |
       | Stop accepting new, process in-flight
       v
    TERMINATED

Liveness, readiness, startup, and draining are related signals/lifecycles, though they do not form a single identical mandatory state machine across every framework.

| State | Can process run? | Should receive new traffic? | Handling |
|---|---|---|---|
| Starting | Yes | Not yet | Wait for required conditions to finish |
| Warming | Yes | Not yet, if warm-up mandatory | Continue warm-up |
| Ready | Yes | Yes | Accept requests within capacity |
| Temporarily NotReady | Yes | Usually not via that pool | Recover and re-evaluate |
| Draining | Yes | Should not take new requests | Finish running requests |
| Dead/unrecoverable | No or useless | No | Restart/replace per policy |

The key distinction is that an instance can be **Live yet NotReady**: no restart needed, just pause routing so it can recover.

## 4. Designing the Health Endpoint Contract

A common design:

    GET /livez    -> liveness status
    GET /readyz   -> readiness status
    GET /startupz -> initialization completion status

The path names are not a mandatory standard. Spring Boot Actuator has separate health groups such as `/actuator/health/liveness` and `/actuator/health/readiness`; additional paths can be exposed on the main application port in supported versions.

A health endpoint must have a concrete contract:
- Is the probe for restarts, routing, or observation only?
- When does it return success or failure?
- Which HTTP statuses are interpreted by infrastructure?
- Does the body leak internal details?
- How long can a single call take?
- How frequently does the probe run?
- Does it call DB/broker/downstreams, and if so, why?
- During shutdown, what status is emitted first?
- Who owns resolving probe false positives/negatives?

### 4.1. Health checks must be lightweight

If 30 pods are each probed multiple times per second, a health endpoint running heavy aggregate queries or test writes can generate significant load.

Prefer local state and already-available signals:
- Initialization/warm-up flags.
- Draining flags.
- Essential local resource status.
- Lightweight, time-bounded dependency check results if needed.
- Short caching of expensive check results, with an explicit freshness policy.

Do not send test payment transactions, create fake orders, or run migrations on a GET probe. A heavy probe can itself make the service unhealthy.

### 4.2. Probe port must reflect the serving port

If a management server runs on port 9090 while the app serves on port 8080, management `/health` might return 200 even while the business HTTP connector on 8080 is hung.

Where appropriate, expose readiness/liveness on the **main application port** to improve detection of real serving-path issues. If a separate port must be used, understand its limitations and add corresponding checks/monitoring.

### 4.3. Do not turn health endpoints into detailed dashboards

Probes usually only need an HTTP status and a short message. Failure causes, connection pool metrics, queues, GC, latency, and dependency health belong in the observability system. Avoid returning schema details, passwords, database URLs, or tenant names in bodies on externally reachable endpoints.

## 5. Service Discovery and Endpoint Selection

Services do not need to know each other's fixed IP addresses. **Service discovery** maintains or provides the instance set; **routing/load balancing** picks an endpoint per request.

Common approaches:
1. **Client-side discovery:** Client reads registry/DNS, caches, and chooses an endpoint itself.
2. **Server-side load balancing:** Caller hits a logical endpoint; the load balancer selects the backend.
3. **Kubernetes Service:** Infrastructure uses Pods/EndpointSlices and related state to forward traffic.
4. **Ingress/API gateway:** Makes HTTP-level routing decisions, optionally combining its own health checks.
5. **Service mesh:** Data plane enforces backend selection policies, retries, and outlier detection.
6. **Dedicated registry:** Consul, Eureka, or similar systems with specific heartbeats/checks/leases.

Questions to answer:
- Who decides an instance is Ready?
- How long until state propagates to the registry?
- Does the endpoint selector respect readiness?
- Do clients cache addresses or hold keep-alive connections?
- When no endpoints remain, do we error, wait, fail over across zones, or use a fallback?
- How are in-flight requests on a removed instance handled?

**There is no guarantee of instantaneous endpoint removal across a distributed system.** DNS TTLs, registry propagation, sidecars, connection pools, and proxies all take time to update.

### 5.1. Active health vs. passive health

**Active checks** send periodic probe requests, catching dead backends before user traffic hits them. They risk false positives if the endpoint is overly simplistic.

**Passive checks** rely on real request outcomes like connection resets, timeouts, or certain 5xx errors. They track user experience closely yet depend on live traffic and can confuse business errors with instance failures.

Outlier detection in a mesh/load balancer can temporarily eject a backend with an abnormal error rate. This is a routing-layer decision, **not synonymous with application-reported readiness**. Coordinate carefully to avoid every layer aggressively ejecting instances at once.

## 6. Kubernetes: Pod Ready and the Endpoint Set

In Kubernetes, kubelet executes probes and updates Pod status. Controllers and data-plane components reflect that status in backends serving the Service. EndpointSlices hold endpoint conditions for selection.

When readiness fails, a Pod is normally not chosen as a Ready backend for a Service. However:
- Endpoint updates do not reach every proxy simultaneously.
- Previously routed requests may still arrive.
- Keep-alive connections can persist.
- A custom load balancer or caller hitting Pod IPs directly can bypass the Service path.
- Special settings like `publishNotReadyAddresses` can alter behavior.

Readiness is a routing signal **that propagates over time**, not an instant kill switch for all existing connections.

### 6.1. Important probe fields

| Field | Design Meaning |
|---|---|
| periodSeconds | Interval between scheduled checks |
| timeoutSeconds | Timeout waiting for each probe |
| failureThreshold | Consecutive failures threshold |
| successThreshold | Consecutive successes threshold to recover per probe type |
| initialDelaySeconds | Delay before the first probe if used |
| httpGet.path/port | Endpoint path and port checked |
| startupProbe | Startup phase prior to normal liveness/readiness |

If readiness flips to NotReady on a single brief error, instances may flap. If liveness is too sensitive, a GC pause or CPU spike causes unnecessary restarts. Thresholds must reflect real application latency, stability, and recovery times.

### 6.2. Deployment example

Assume a Spring Boot app exposes `/readyz` and `/livez` on port 8080, where readiness reflects local initialization and draining:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-service
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: order-service
  template:
    metadata:
      labels:
        app: order-service
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: order
          image: example-registry/order-service:1.0.0
          ports:
            - containerPort: 8080
          startupProbe:
            httpGet:
              path: /readyz
              port: 8080
            periodSeconds: 2
            timeoutSeconds: 1
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /readyz
              port: 8080
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
            successThreshold: 2
          livenessProbe:
            httpGet:
              path: /livez
              port: 8080
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
~~~

When `startupProbe` uses `/readyz`, startup succeeds only once readiness first passes. That works if readiness primarily reflects required initialization. **If readiness also depends on an external service that can fail long-term**, a startup probe tied to `/readyz` can cause pointless restarts. In that case, consider a separate startup endpoint indicating initialization completion alone, or reconfigure readiness scope.

These numbers are examples, not defaults for every application. Cross-check startup times, p99 latency, and real load.

Basic Service:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: order-service
spec:
  selector:
    app: order-service
  ports:
    - name: http
      port: 80
      targetPort: 8080
~~~

Do not infer from a manifest alone that all traffic traverses the Service. Ingress, service mesh, or client-side discovery must be inspected separately where present.

## 7. Spring Boot Actuator and Health Groups

Spring Boot Actuator supports health indicator groups and liveness/readiness mechanisms. An illustrative configuration in supported versions:

~~~yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
        add-additional-paths: true
      show-details: never
  endpoints:
    web:
      exposure:
        include: health,info

server:
  port: 8080
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s
~~~

In Spring Boot versions supporting the corresponding properties, `add-additional-paths` can expose `/livez` and `/readyz` on the main application port alongside Actuator health group paths. Verify property names, version availability, and paths against your actual application version; do not assume a snippet runs unchanged across all Spring Boot releases.

### 7.1. Liveness in Java applications

Avoid adding every dependency to liveness. A shared database going down is not a good reason to restart all JVMs. Focus on:
- Internal runtime/progress of the service.
- Unrecoverable conditions where restarting actually helps.
- Check endpoints that can respond reliably within a tight timeout.

If the business thread pool is blocked yet a separate health executor keeps returning 200, liveness may miss it. Combine latency, queue, and request error metrics to observe real health.

### 7.2. Readiness in Java applications

Example:

    ready =
      applicationInitialized
      AND essentialWarmupComplete
      AND configurationValid
      AND NOT draining
      AND requiredLocalCapacityAvailable

This is a mental model formula, not a universal algorithm.

Avoid conditions like “ready only when all 20 downstreams return 200”. A region-wide external service outage could mark every replica NotReady. If an unservable condition affects only one specific API, handle it in that API via timeouts, fallbacks, or temporary errors per contract.

### 7.3. Reporting readiness during shutdown

A framework may update readiness when shutdown begins. Yet never assume the data plane stopped routing immediately. The application must stop accepting new work at the right moment, finish already-accepted requests, and keep business state consistent if connections close.

## 8. Mandatory Startup and Warm-Up

An instance may already have an open port yet still not process business logic properly. Examples:
- Unit conversion tables or pricing policies not loaded yet.
- Required database connections not established yet.
- Mandatory secrets or certificates not available yet.
- A local search model not loaded yet.
- Configuration data needing a minimum version.

Classify initialization steps:

| Category | Example | Impact on Readiness |
|---|---|---|
| Mandatory for correctness | Required pricing rules | Block Ready until complete |
| Performance optimization | Data cache with fallback | Can warm in background if requests remain accurate |
| Long task not needing HTTP wait | Large report backfill | Separate into its own job |
| Schema migration | Data structure changes | Plan compatible rollout, don't just block probes |
| Optional dependency connection | Recommendation provider | Should not necessarily block Ready |

Java cold start can increase under CPU throttling, heavy class loading, or many replicas starting together. Measure under realistic resource limits, not just on a laptop.

### 8.1. Do not use readiness to hide incompatible migrations

If a new Pod requires a new schema while old Pods fail on that schema, readiness only picks who gets traffic—it does not solve data compatibility. Use expand–migrate–contract or a coordinated migration plan so both versions can run together during rolling updates when needed.

### 8.2. Avoiding startup restart loops

If cold start normally takes 40 seconds, liveness starts checking at second 5 and restarts after three failures spaced 5 seconds apart, the application may never finish initializing. A startup probe with its own budget is the right mechanism.

## 9. Rolling Updates and Pool Entry Timing

A desired rollout:
1. Old version is Ready.
2. New version is created in a not-Ready state.
3. Initialization and warm-up complete.
4. New readiness succeeds.
5. New endpoint enters the routing set.
6. Platform scales down old instances per rolling strategy.
7. Old instances drain and exit after completing work.

In a Kubernetes Deployment:
- `maxSurge` allows creating extra Pods during rollout.
- `maxUnavailable` bounds unavailable Pods per Deployment accounting.
- `minReadySeconds` can require a Pod to stay Ready for an interval before counting as Available.

For example, `replicas=3, maxSurge=1, maxUnavailable=0` aims to keep enough available Pods during a rolling update. Yet it **does not guarantee absolute zero-downtime**: a shared database error, overly long requests, or proxies with un-updated endpoints can still cause errors.

### 9.1. Canary and blue-green

Readiness is only a baseline operational condition; it does not prove every business function works correctly. For canaries, also monitor:
- HTTP 5xx and request timeouts by version.
- p95/p99 latency.
- Divergent business metrics.
- Retries and circuit breaker activations.
- CPU/GC/thread/connection saturation.
- Serialization/deserialization and compatibility errors.
- Pod Ready ratios alongside startup duration.

A version can return 200 on `/readyz` while miscalculating prices. Canaries and new business tests help catch this class of regression.

## 10. Graceful Shutdown and Draining

During scale-down, rollout, or Pod eviction, the goal is to **stop accepting new requests before the process stops serving**, while completing in-flight requests.

A logical timeline:

    T0  Decision to terminate an instance
    T1  Mark instance draining / NotReady
    T2  Endpoint change propagates to routers
    T3  Stop accepting new requests where possible
    T4  Finish or hand off remaining running requests
    T5  Close resources and exit within grace period

Actual signal ordering in Kubernetes depends on the Pod lifecycle, hooks, and how the framework handles SIGTERM. Verify under live traffic.

### 10.1. Why do requests still reach a NotReady Pod?

- Request was already routed before readiness flipped.
- Sidecar/Ingress has not updated its endpoint list yet.
- Client holds an old connection or cached DNS.
- Traffic hits the Pod IP directly, bypassing the Kubernetes Service.
- Routing platform has its own mechanisms/configurations.

Therefore, receivers must handle late-arriving requests safely. Readiness false does not promise “not a single byte will arrive from now on”.

### 10.2. SIGTERM and shutdown

A Java service on shutdown should:
- Transition into a state refusing new tasks.
- Reflect readiness appropriately if supported.
- Allow already-received requests to finish within limits.
- Flush or persist outbox/transactions per committed state.
- Close database connections, HTTP clients, and workers in a safe order.
- Exit before the grace period expires when feasible.

With Spring Boot, graceful shutdown helps finish in-flight requests within a configured timeout. Yet it must still be coordinated with `terminationGracePeriodSeconds`, routing propagation, and request deadlines.

### 10.3. preStop is not the only solution

A `preStop` hook can trigger draining or add a buffer for endpoint updates. However, a simple `sleep` does not prove the app became NotReady, and hook execution time eats into the termination budget.

Adding a 5-second sleep while the app still accepts new requests only delays shutdown without preventing errors. Pinpoint when the instance leaves routing and when the server stops accepting on its listener.

### 10.4. Long requests and streaming

With WebSockets, SSE, gRPC streams, or long uploads, you cannot always wait for every connection to end naturally. You need:
- Maximum lifetime or stream termination policies.
- Reconnect/resume mechanisms.
- Operation IDs, offsets, or durable state if recovery is required.
- Idempotency when clients resend.
- Resource cleanup paths.
- Bounding grace periods rather than extending them indefinitely.

If a business request routinely takes several minutes, consider turning it into an asynchronous job instead of holding an HTTP connection open on an evictable Pod.

## 11. When a Shared Dependency Fails: Do Not Self-Eject All Replicas

Suppose 20 Order Pods all call Payment. If every Order Pod's readiness requires Payment to return 200 within 200 ms, when Payment goes down:
1. All 20 Pods flip NotReady together.
2. The Kubernetes Service may have zero Ready endpoints left.
3. Order APIs that do not even need Payment also lose availability.
4. Health probes keep hammering the failing Payment service.
5. When Payment recovers, all 20 Pods resume traffic simultaneously, causing a spike.

Distinguish:
- Liveness does not depend on Payment.
- Readiness reflects ability to serve primary ingress paths.
- Payment-dependent APIs can return PENDING/UNAVAILABLE or use a circuit breaker.
- Read-only or fallback-capable features continue serving.
- Metrics/dashboards publish Payment's degraded status.

### 11.1. Broker temporarily unavailable

If Order uses a transactional outbox, requests can persist local changes and the event record in the same transaction. The publisher sends events when the broker recovers. Thus, a brief broker outage grows the backlog without necessarily preventing Order from accepting commands.

If backlog crosses a safe threshold or the business needs immediate event confirmation, policies may differ. Decide based on **business commitments**, rather than one readiness template for everything.

### 11.2. Cache temporarily unavailable

If Redis is purely a cache, Catalog can fall back to the DB. Yet simultaneous fallback across all pods can cause a cache stampede that overloads the DB; hence concurrency limits, timeouts, bulkheads, and degradation policies are needed. Do not let health checks remove every Catalog Pod from the pool simply because Redis is down without assessing actual serving capability.

### 11.3. Core DB unavailable

If the database is indispensable for all traffic, readiness may need to flip. Yet if some routes can serve from local data or projections, pulling every Pod from the pool kills still-useful capabilities.

When invariants cannot be guaranteed, commands must reject or wait per contract; never use stale cached data to pretend a write committed.

## 12. Overload, Backpressure, and Health-Based Routing

An instance can be Live and Ready yet overloaded due to:
- Thread pool completely busy.
- Connection pool queueing heavily.
- GC pauses and CPU throttling.
- Slow downstreams holding many in-flight requests.
- Unbounded internal queues.
- Retry storms.

Flipping NotReady as load rises can push even more traffic onto remaining instances and cascade overload. Complementary tools:
- Concurrent request limits.
- Rate limiting and admission control.
- Bounded queues.
- Appropriate timeouts/deadlines.
- Per-dependency bulkheads.
- Circuit breakers and retries with backoff/jitter.
- Autoscaling on meaningful metrics.
- Load shedding for low-priority requests.
- Semantically valid fallbacks.

Readiness does not replace capacity and SLOs. A cluster with 4 Ready Pods can still lack capacity for a major sale event.

### 12.1. Hysteresis and anti-flapping

Readiness flapping is repeatedly toggling UP/DOWN under minor load fluctuations. Reduce it via:
- Suitable `failureThreshold` and `successThreshold`.
- Windowed measurement or stability conditions.
- Cooldowns where needed.
- Never using a single random dependency call as the sole condition.
- Only changing state when it genuinely matters to routing decisions.

Balance early fault detection against excessive state transitions. An overly loose probe hides incidents; an overly twitchy probe generates churn.

## 13. Service Mesh, Registries, and Cloud Load Balancers

### 13.1. Registry-based discovery

With registries like Consul/Eureka or equivalents, health may tie to heartbeats, leases, active checks, or service-reported status. Consumers may cache lists; upon deregistration, updates are not simultaneous.

Do not assume these registries share identical semantics with Kubernetes liveness/readiness/startup. Verify the exact checks and instance states in your system.

### 13.2. Cloud load balancers

An LB may run TCP or HTTP target checks. TCP checks can let an instance enter the pool before the application is ready. When warm-up matters, use an HTTP health path reflecting true contract readiness.

Also configure deregistration delay/connection draining to align with in-flight requests and instance lifecycles, avoiding pulling backends too quickly.

### 13.3. Service mesh

A service mesh can route by version, apply timeouts, retries, and outlier detection. Meshes watch request failure rates and can temporarily eject endpoints. That is not necessarily the same signal as application readiness.

Avoid Gateway, mesh, HTTP clients, and SDKs all retrying multiple times simultaneously and amplifying load. Readiness cannot stop a retry storm if every layer keeps hammering the remaining backends.

### 13.4. Zonal routing

When Pods span multiple zones, health and locality impact failover time. When a zone loses Ready backends, routers may shift to another zone, return errors, or apply custom policies. Measure failover time and standby-zone capacity; never assume “one Ready endpoint remains in another zone” satisfies all SLOs.

## 14. Security of Health Endpoints

Health endpoints typically need automated calls from kubelet/LBs, yet diagnostic internals should not be exposed to the public Internet.

- Expose probe paths only to callers that need them.
- Align auth policies with infrastructure callers; requiring auth credentials kubelet lacks will fail every probe.
- Never include passwords, secrets, JDBC URLs, customer data, or stack traces in bodies.
- Use minimal bodies and clear HTTP statuses.
- Send detailed errors to access-controlled logs/metrics.
- Cap the cost of each probe to avoid abuse/load amplification.
- Never allow health endpoints to mutate business state.

Compact HTTP response example:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"status":"UP"}
~~~

When failing:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json

{"status":"DOWN"}
~~~

Exact codes and bodies depend on framework/contract. Infrastructure must be configured to interpret them accurately.

## 15. Observability: What to Measure to Trust Health-Based Routing

Metrics should separate **Pod state**, **actual endpoint list**, and **request experience**.

| Metric or Event | Question Answered |
|---|---|
| Ready instance count by version/zone | How many backends are serving? |
| NotReady/Starting/Terminating count | Where are Pods in their lifecycle? |
| Startup-to-Ready duration | How long do cold start or warm-up take? |
| Readiness transition count | Is flapping occurring? |
| Liveness failure/restart count | Is there a restart storm or overly sensitive liveness? |
| Startup probe failures | Are instances stuck initializing? |
| Actual routing endpoint count | Has the load balancer seen the updated list? |
| HTTP 5xx/timeouts per instance | Which Pod is serving errors? |
| Requests after draining started | Are late requests arriving? |
| In-flight requests at termination | Is there risk of mid-flight cutoff? |
| Graceful shutdown/forced termination count | Do Pods exit cleanly? |
| CPU/GC/thread/connection pool saturation | Is an instance overloaded despite being Ready? |
| Dependency degraded/fallback rate | What is the blast radius of a failure? |
| Traffic split by version | Do canary/rollouts match policy? |
| Outlier ejection/circuit breaker state | Is routing ejecting additional endpoints? |

A passing readiness probe does not prove the order-creation API works; live request metrics and business events remain indispensable.

### 15.1. Logging state transition reasons

Log the reason whenever readiness changes, for example:
- `INITIALIZING`
- `WARMUP_NOT_COMPLETE`
- `LOCAL_RESOURCE_UNAVAILABLE`
- `DRAINING`
- `OVERLOAD_POLICY`

Do not log the same reason on every probe tick and spam logs. Emitting **state-transition events** alongside dedicated gauges for current status is far more useful.

### 15.2. Alerting on total loss of Ready endpoints

One NotReady Pod while many others serve has very different impact from zero endpoints remaining. Alerts should distinguish:
- One failing instance.
- Ready percentage below required capacity.
- Entire pool has zero Ready endpoints.
- Readiness flapping across the whole deployment.
- 5xx spikes during rollout or scale-down.

An alert saying merely “health=DOWN” without context creates noise with low operational value.

## 16. Testing Must Include Real Routing Infrastructure

### 16.1. Cold start and warm-up

1. Start a Pod and intentionally delay mandatory warm-up.
2. Verify readiness remains unready even after the process opens its port.
3. Verify Kubernetes Service/LB does not pick that instance per policy.
4. Complete warm-up; readiness succeeds.
5. Observe the new endpoint appear in the pool.
6. Send the first business request and verify the result.

### 16.2. Optional dependency failure

1. Make Redis or Recommendation Service return errors.
2. Confirm liveness does not fail needlessly.
3. Non-dependent endpoints keep working.
4. Dependent endpoints use fallback or return contract-defined errors.
5. No restart storms and no loss of all Ready endpoints unless policy requires it.

### 16.3. Liveness on genuine process hang

1. Trigger a controlled unrecoverable failure in a test environment.
2. Verify liveness fails past its threshold.
3. Container gets restarted.
4. During restart, the instance receives no traffic before becoming Ready.
5. After recovery, the endpoint rejoins the pool.

Never run tests that risk losing data or making real payments in production without a proper plan.

### 16.4. Rolling update under load

1. Send continuous traffic to the Service/Gateway.
2. Deploy a new version with simulated warm-up.
3. Track 2xx/5xx requests, latency, and Ready endpoint counts.
4. Ensure no new traffic hits the unready new version via the tested path.
5. As old Pods terminate, record in-flight requests and errors.
6. Identify whether late arrivals came from prior route selection, endpoint propagation, keep-alive, or Service bypass.

### 16.5. Scale-down and shutdown

1. Generate both short and long-running requests.
2. Trigger scale-down.
3. Observe readiness/draining/SIGTERM/endpoint removal.
4. Confirm committed requests do not lose events/outbox records.
5. Test grace period expiration and forced Pod termination.
6. Ensure clients have idempotency or resume mechanisms for safe retries.

### 16.6. Shared outage and overload

Simulate Payment down for 30 seconds, slow database, or CPU throttling:
- How many Pods flip NotReady?
- Do any Pods restart needlessly?
- Do unrelated APIs keep serving?
- Do remaining backends avoid mass failures?
- On recovery, is there a simultaneous traffic stampede?
- Do hysteresis/retries/backpressure operate as designed?

## 17. Two Incident Analysis Examples

### 17.1. All Pods Ready yet POST /orders times out

Suppose Order has four Pods and readiness only checks that Spring initialized. PostgreSQL becomes abnormally slow. All Pods stay Ready yet threads block waiting on DB, causing timeouts.

Both extreme reactions are dangerous:
- Letting every request hang indefinitely because Pods are Ready, exhausting thread pools.
- Pulling all Pods from the Service immediately because the database is slow, breaking even GETs that need no DB.

Controlled approach:
- Keep liveness independent of transient DB slowness.
- Readiness reflects initialization/draining/local resources and required policies.
- Write APIs use transaction timeouts, admission control, and proper error contracts.
- Read APIs can keep serving if semantics and security hold.
- Dashboards show DB degraded, rejected request counts, and queue depths.
- Only mark NotReady when the instance cannot serve its routed traffic under agreed policy.

### 17.2. Terminating Pods still see 502/503s

A rolling deployment has proper readiness yet still shows brief errors when Pods terminate. Causes:
- Ingress/mesh updates endpoints slowly.
- Previously established keep-alive connections.
- App closes its listener while in-flight requests remain.
- Insufficient termination grace period.
- Long tasks lack resume/idempotency.
- An external router ignores readiness.

Investigation steps:
1. Correlate timestamps of Pod deletion, readiness transition, EndpointSlice update, SIGTERM, and request errors.
2. Identify which connections existed before endpoint removal.
3. Check Spring graceful shutdown and grace period limits.
4. If needed, trigger draining actively before termination via an appropriate mechanism.
5. Re-test rollout under steady traffic and distinguish late arrivals from errors on un-warmed new Pods.

Do not simply raise the grace period without identifying the root cause.

## 18. Common Design Mistakes

**“Pod Running means Ready.”** False. A Pod may still be warming up or not yet fit to serve.

**“Liveness and readiness just need one shared /health.”** Poor idea if transient dependency errors trigger restarts or uninitialized startup receives traffic.

**“Readiness failure causes a restart.”** Not the direct function of a readiness probe.

**“Port 8080 open means business endpoints work.”** Not guaranteed; required initialization steps must be checked.

**“Liveness must ping all downstreams.”** Can trigger restart storms when a shared dependency fails.

**“Readiness false stops all requests immediately.”** False; route propagation and old connections have lag.

**“A probe returning 200 proves business API quality.”** False; contract/integration/canary tests are required.

**“Adding preStop sleep gives zero downtime.”** No: sleeping does not guarantee NotReady, draining, and in-flight completion.

**“The deeper the health query, the better.”** No: heavy health endpoints can create self-inflicted load or needless sensitivity.

**“All Pods Ready means sufficient capacity.”** No: throughput also depends on CPU, DB, pools, traffic, and latency distribution.

**“HPA adding Pods fixes readiness failures.”** Not if the shared failure lies in configuration or a dependency.

**“If one dependent API fails, the whole service must go NotReady.”** Not automatically; examine blast radius and real serving paths.

## 19. Decision Process for Health-Based Routing

### Step 1 — Identify traffic types

Does the instance serve commands, queries, streams, jobs, or a mix? Do all endpoints share the same dependencies? Does the router select targets per Pod, service, or API group?

### Step 2 — Write testable readiness conditions

Example: “Order instance is Ready when initialization succeeded, mandatory fee rules are loaded, local config is valid, not draining, and local policy permits accepting more requests.”

Avoid vague rules like “every dependency must be green”.

### Step 3 — Design liveness separately

Include only internal faults where restarting helps. Choose timeouts/thresholds accounting for GC pauses and realistic CPU scheduling.

### Step 4 — Design startup

Measure cold start p95/p99, identify mandatory warm-up, and set the startup window. Do not use arbitrary `initialDelaySeconds` to mask variable startup times when a startup probe fits better.

### Step 5 — Choose health points along the routing path

Confirm whether Gateway, Service, EndpointSlice, Ingress, mesh, client-side discovery, and connection caches actually honor readiness or which source supplies health.

### Step 6 — Design draining

Define when NotReady triggers, when new requests stop, how in-flight work finishes, SIGTERM/preStop/grace periods, and recovery for interrupted tasks.

### Step 7 — Design for shared dependency failures

Choose fallbacks, circuit breakers, rate limits, degraded states, and NotReady policies so you never drop all replicas for a fault that swapping instances cannot fix.

### Step 8 — Measure and fault-test

Simulate cold starts, dependency outages, overloaded instances, rollouts, and scale-downs. Measure 5xx/timeouts, endpoint propagation, restarts, Ready counts, warm-up, and shutdown.

## 20. ADR Template

~~~text
ADR: Health checks and routing for <service>

Context and capabilities:
Infrastructure: Kubernetes Service, Ingress, mesh, registry, LB...
Routed request types:
Target SLOs and capacity:

Health contracts:
  Liveness: conditions, endpoint, port, thresholds:
  Readiness: conditions, endpoint, port, thresholds:
  Startup: conditions, endpoint, port, thresholds:

Warm-up:
  Mandatory work before Ready:
  Optional work runnable in background:
  Cold start p95/p99:

Dependency policy:
  Dependencies that genuinely block Ready:
  Dependencies that only signal degraded:
  Fallback/circuit breaker/load shedding:
  Behavior when all replicas fail together:

Discovery/routing:
  Source of Ready endpoints:
  DNS/registry/proxy caching:
  Endpoint propagation delay:
  Behavior when no backends remain:

Rollout:
  maxSurge/maxUnavailable/minReadySeconds:
  Canary, rollback, and metrics:

Shutdown:
  Readiness/draining sequence:
  preStop/SIGTERM:
  Termination grace:
  In-flight requests, streams, and idempotency:

Security:
  Who is allowed to call probes:
  Information allowed in response body:

Observability:
  Ready count/restarts/5xx/latency:
  Reasons, alerts, dashboards:

Mandatory tests:
Owner, risks, and re-evaluation date:
~~~

## 21. Practice Exercise: Order Service on Kubernetes

An e-commerce platform runs four Order Pods using Spring Boot.

Assumptions:
- Cold start takes 15 to 45 seconds.
- Port 8080 opens 12 seconds before fee calculation rule caches finish loading.
- `POST /orders` requires PostgreSQL.
- `GET` order history can use a read model.
- Emails are sent via a transactional outbox.
- Redis is used strictly as an optional cache.
- Payment may fail for 30 seconds.
- Normal p99 for `POST /orders` is 1,200 ms.
- Scale-downs occasionally see 502/503s.
- The team currently uses `/health` checking PostgreSQL, Redis, Payment, and broker for both liveness and readiness; no startup probe; termination grace is 10 seconds.

**Practice tasks:**
1. Analyze why a shared `/health` risks causing a restart storm.
2. Propose three separate contracts for liveness, readiness, and startup.
3. Identify mandatory warm-up steps and steps runnable in the background.
4. Write a Deployment manifest with `startupProbe`, `readinessProbe`, `livenessProbe`, and appropriate thresholds.
5. Explain why Redis/Broker do not necessarily belong in readiness when fallbacks/outbox exist.
6. During a region-wide PostgreSQL outage, which APIs can still operate? What status should be returned for unprocessable commands?
7. Design a draining/NotReady/SIGTERM/`terminationGracePeriodSeconds` sequence to cut 502/503s.
8. Explain how to distinguish errors caused by unready new Pods from errors caused by old Pods stopping too quickly.
9. Design six metrics covering startup, readiness flapping, Ready endpoints, liveness restarts, 5xx, and draining.
10. Plan three tests: cold start, Payment outage, rolling deployment under continuous traffic.
11. Write a short ADR explaining why liveness does not depend on Payment and why readiness does not replace timeouts/circuit breakers.

### One approach

The startup probe budgets for the 45-second cold start plus a safety margin. Readiness passes only after initialization and mandatory fee rule loading complete, local config is valid, and the instance is not draining. Liveness does not depend on Payment/Redis/Broker so external failures never restart all Pods.

When Payment is unavailable, dependent commands can return PENDING/UNAVAILABLE or follow a defined workflow; independent APIs continue serving. During rollouts, new endpoints receive traffic only after Ready, and old endpoints drain within bounds. Late requests must still be handled safely rather than relying on a zero-downtime promise.

## 22. Key Takeaways

1. **Liveness** assesses whether a restart is needed; **readiness** governs routing new traffic; **startup** manages the initialization window.
2. A running process or open port does not prove the service can handle business requests.
3. Readiness should include only conditions truly needed for the pool's traffic, rather than checking every downstream by default.
4. Readiness changes take time to propagate to registries/load balancers; old connections and in-flight requests can still arrive.
5. Essential startup and warm-up must finish before admitting a new instance into the pool.
6. Shared dependency failures should not cause restart storms or self-ejection of all replicas if doing so does not improve serviceability.
7. Timeouts, circuit breakers, bulkheads, admission control, bounded retries, and autoscaling complement health checking.
8. Draining, graceful shutdown, and termination grace must be tested under real traffic.
9. Health endpoints must be lightweight, safe, and semantically clear; metrics and tracing explain failure causes.
10. **The architectural goal is to route requests to serviceable instances, remove unready instances cleanly, and prevent cascading failures across startup, degradation, and shutdown.**

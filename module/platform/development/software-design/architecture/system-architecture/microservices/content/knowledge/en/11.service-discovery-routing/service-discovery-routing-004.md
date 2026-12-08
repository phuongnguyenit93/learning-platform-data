# Load Balancing and Distributing Requests to Healthy Instances in Microservices

## 1. Why Is Service Discovery Not Enough?

In a microservices architecture, a logical service such as Order, Inventory, or Payment usually runs across **multiple instances/replicas** to increase processing capacity and maintain availability. A client should not have to know the fixed IP addresses of individual containers or pods because instances are continuously created, deleted, restarted, rescheduled, and deployed in new versions.

**Service discovery** answers: “Which endpoints currently represent this service?”

**Load balancing** answers: “From the set of eligible endpoints, which endpoint should the next request go to?”

**Health-aware routing** adds the condition: “Which endpoints are healthy, ready, and capable of handling that request at the moment of decision?”

If discovery is accurate yet the load balancer keeps sending requests to a crashed, uninitialized, or overloaded instance, the system still returns errors to users. If health checks are accurate yet the distribution algorithm pushes too many requests to one replica, that instance bottlenecks while others sit idle.

The goal is to combine **endpoint discovery, state awareness, selection policies, fault control, and real-world observability** to distribute traffic safely.

### Learning Outcomes

After this lesson, you can:

1. Distinguish service discovery, load balancing, readiness, liveness, and circuit breakers.
2. Describe the request flow from client through proxy/load balancer to an eligible instance.
3. Choose a load balancing algorithm suited to resource homogeneity, processing cost, long-lived connections, and affinity needs.
4. Design health checks, eject failing endpoints, and reintroduce recovered endpoints at the right time.
5. Distinguish skewed load caused by connection pooling/HTTP2 from routing algorithm bugs.
6. Explain timeouts, retries, failover, draining, and how to avoid retry storms.
7. Set up a Kubernetes Service and probes example, then observe request distribution.
8. Propose metrics and test scenarios to verify load balancing works effectively in practice.

## 2. Basic Model

Suppose Inventory has three replicas:

```mermaid
flowchart LR
    Client["Order Service"] --> LB["Load Balancer / Proxy"]
    Discovery["Service discovery / Endpoint registry"] -. "Eligible endpoints" .-> LB
    LB --> A["Inventory A - Ready"]
    LB --> B["Inventory B - Ready"]
    LB -. "Not selected" .-> C["Inventory C - Not Ready"]
```

In this model:

- Order knows the **logical service name** Inventory, without needing individual replica IPs.
- Discovery provides the endpoint list and optionally zone, version, or status metadata.
- The load balancer maintains the **eligible** endpoint set per health and routing policies.
- A request goes to an eligible endpoint; depending on the protocol, connections may be reused.
- An instance that is Not Ready receives no **new requests** per routing rules, even though its process remains running to finish in-flight work.

This diagram simplifies reality: some systems use client-side balancing instead of a central proxy; some have multiple layers of gateways, ingress, service mesh, and infrastructure load balancers. Hence you must identify **which layer actually decides the final endpoint**.

### 2.1. Concepts to distinguish

| Concept | Question | Meaning |
| --- | --- | --- |
| Logical service | Which capability does the client want to call? | For example, inventory-service |
| Instance / replica | How many copies are running? | Pod, VM, process, or task |
| Endpoint | Where to connect? | IP:port, socket, appropriate URL |
| Service registry | Which instances are registered? | List and metadata for discovery |
| Eligible endpoint | Which endpoints are permitted to receive new requests? | Filtered by readiness, health, subset, policy |
| Active health check | Does the endpoint respond to probes? | LB or control plane actively probes |
| Passive health check | What errors/timeouts does real traffic report? | Based on outcomes of live requests |
| Liveness | Should the process be restarted? | A different signal from readiness |
| Readiness | Should the endpoint enter the traffic-receiving pool? | Decides routing of new requests |
| Load-balancing policy | By which rule is an endpoint chosen? | Round robin, least requests, hash, locality |
| Outlier ejection | Temporarily eject an endpoint with consecutive errors? | Protects clients, configure to avoid ejecting all |

**Healthy does not mean always returning success.** An instance can return HTTP 409 due to a business conflict and still be completely healthy. Conversely, an instance can return 200 on `/health` while business paths are stalled because the database connection pool is exhausted. Readiness signals must reflect the ability to serve requests within the designed scope, not merely “the process is still running”.

## 3. Full Flow from Discovery to Routing

A typical lifecycle:

1. **Instance starts up**: loads config, creates connection pools, prepares needed caches, runs startup tasks.
2. **Registers or is discovered**: registry/control plane learns the new endpoint exists.
3. **Evaluated for readiness**: endpoint only becomes eligible after passing appropriate checks.
4. **Load balancer receives updated list**: endpoint set changes via watch/push/poll, DNS, or service registry.
5. **Client issues request**: routing system filters endpoints by route, version, zone, health, and policy.
6. **Selection algorithm picks target**: uses round robin, weighted choice, least outstanding requests, or another policy.
7. **Sends and observes**: establishes or reuses connection, tracks duration, success/failure, and overload signs.
8. **Handles failures**: timeouts, retries to another endpoint when safe, ejection, or weight reduction per policy.
9. **Instance prepares to leave**: transitions to Not Ready, stops accepting new requests, drains running requests, then closes connections.
10. **Discovery updates endpoint set**: proxies/clients stop using the departed endpoint after convergence time.

### 3.1. Control plane and data plane

- **Control plane:** supplies route configs, membership, endpoint discovery, policies, and version info.
- **Data plane:** directly forwards requests/packets to endpoints and collects outcomes.

For example, the Kubernetes control plane updates Service/EndpointSlice objects; data-plane components such as kube-proxy or another implementation forward traffic. In a service mesh, the control plane can distribute endpoints and policies to sidecar/ambient proxies.

Separating the two planes helps diagnosis: “pod is Ready yet proxy hasn't received the new endpoint” is a discovery/config convergence issue; “proxy knows the endpoint yet always picks the hot instance” may be an algorithm, connection pooling, or load metric issue.

## 4. Load Balancer Deployment Locations

### 4.1. Server-side load balancing

Clients call a logical address/virtual IP/proxy. The load balancer sits in infrastructure and selects the backend.

```mermaid
flowchart LR
    C1["Client A"] --> LB["Proxy / L4-L7 LB"]
    C2["Client B"] --> LB
    LB --> S1["Service Replica 1"]
    LB --> S2["Service Replica 2"]
    LB --> S3["Service Replica 3"]
```

**Pros:** simple clients, consistent policies at the proxy, centralized observability, TLS termination, and routing.

**Trade-offs:** extra hop and operational component. If deployed as a single proxy without redundancy, it becomes a single point of failure; proper HA architecture is needed. Misconfiguration in a centralized LB can impact multiple services.

### 4.2. Client-side load balancing

The client or SDK library fetches the endpoint list and picks a target itself:

```mermaid
flowchart LR
    Reg["Discovery registry"] -. "Endpoint list" .-> Client["Order Service + LB client"]
    Client --> S1["Inventory 1"]
    Client --> S2["Inventory 2"]
    Client --> S3["Inventory 3"]
```

**Pros:** avoids a mandatory proxy hop and can combine metadata/load balancing right in the caller.

**Trade-offs:** health/routing logic lives across many clients; libraries and configs must stay consistent. Must manage endpoint caches, versions, and behavior when the registry is unavailable.

### 4.3. Layer 4 (L4) and Layer 7 (L7)

| Characteristic | L4 | L7 |
| --- | --- | --- |
| Typical scheduling unit | TCP or UDP connection/flow | HTTP/gRPC request/stream depending on proxy |
| Available information | IP, port, protocol, connection state | Host, path, headers, method, status, metadata |
| Routing by HTTP path | Usually no | Yes |
| App-level health/rate limiting | Limited or via add-ons | More flexible |
| Best suited for | Efficient connection forwarding, protocols not needing inspection | API routing, canary, auth, header-based routing |
| Pitfalls | Long-lived connections cause skewed request distribution | Higher processing cost, complex configuration |

One connection can carry many requests. L4 splitting connections evenly **does not guarantee even requests** if some connections send more traffic. HTTP/2/gRPC multiplexing makes this trait pronounced.

### 4.4. Multiple load balancing layers

A flow might pass through Cloud LB → Ingress/API Gateway → Service Mesh → Backend. Each layer serves a different purpose: external access, authentication, path/tenant routing, or internal traffic.

When debugging, know **which layer owns backend selection and which health signals it uses**. A single request can be balanced at multiple layers; if two layers both retry, attempts can multiply uncontrollably.

## 5. Health-Aware Routing: Which Signals Define “Healthy”?

### 5.1. Liveness, readiness, and startup

Three signal types commonly used in orchestration:

**Liveness probe** checks whether the app can still make progress. Failure may trigger a container restart. Do not use it to force restarts whenever an external dependency flickers; if all pods restart simultaneously due to a brief database glitch, the incident worsens.

**Readiness probe** checks whether the app should receive new requests. Failure should remove the instance from the routable endpoint set while letting the process keep running to recover.

**Startup probe** protects slow-starting apps from being evaluated too early by liveness/readiness per Kubernetes behavior. While startup has not succeeded, those probes should not treat the process as finished starting.

| Scenario | Liveness | Readiness | Explanation |
| --- | --- | --- | --- |
| Process healthy, config loaded | OK | OK | Can receive traffic |
| Process warming up and not ready | May be OK | Fail | Wait before adding to routing |
| Process deadlocked, making no progress | Fail | Usually Fail | Needs restart after threshold |
| Non-essential dependency temporarily failing | OK | May be OK | System can still serve degraded |
| Dependency mandatory for all requests disrupted | May be OK | May Fail | Avoid sending requests certain to fail, yet weigh global outage risk |
| Instance draining during rolling deploy | OK until exit | Fail | No new requests; finish in-flight |

**Do not equate readiness with a simple database query run every second**. If a shared DB failure makes every instance Not Ready at once, the load balancer may have zero upstreams left. Sometimes returning controlled errors while keeping some endpoints in the set better supports recovery; design readiness around **true serving ability**, not a mechanical checklist.

### 5.2. Active health checks

The LB/proxy periodically calls `/health`, `/ready`, or performs TCP probes. Important parameters:

- Probe interval and timeout.
- Consecutive failures threshold to mark unhealthy.
- Consecutive successes threshold to restore.
- Distinguishing connection errors from business HTTP statuses.
- Whether probe frequency fits replica count and cluster scale.
- Auth/access limits on health endpoints while allowing legitimate control-plane probes.

If probes are too infrequent, broken endpoints may keep receiving traffic for too long. If probes are too strict, network jitter or brief GC pauses can cause continuous endpoint ejection.

### 5.3. Passive health and outlier detection

Rather than relying solely on probes, proxies can use observations from live requests:

- Connection failures or resets.
- Server errors indicating a broken backend.
- Timeouts exceeding threshold.
- Abnormal success rate compared to the peer group.
- Elevated latency correlated with saturation.

**Be careful with error classification.** HTTP 4xx from invalid client input is generally not a reason to eject a backend. Do not lump all business errors into unhealthy-instance signals.

Outlier ejection typically needs:

- Observation window and minimum sample count.
- Bounded ejection duration.
- Re-entry trial after cooldown with recovery observation.
- Cap on maximum percentage of endpoints ejected to avoid wiping out total capacity.
- Combination with active checks where suitable.

### 5.4. Hysteresis and flapping

An endpoint repeatedly flipping Ready ↔ Not Ready can cause **flapping**: LBs constantly update membership, load piles onto remaining replicas, and things worsen. Use multi-attempt thresholds, stabilization windows, and controlled ramp-up.

Do not set ultra-short probe timeouts if normal startup, network, and GC jitter exceed that threshold.

## 6. Common Load Balancing Algorithms

### 6.1. Round robin

Cycles through A, B, C, then back to A within the eligible endpoint set.

**Good fit:** relatively homogeneous backends, comparable request costs, no session affinity required.

**Weakness:** only counts turns, unaware which request takes 2 ms vs. 20 seconds. If an instance is slow yet still Ready, round robin keeps feeding it requests and grows its queue.

### 6.2. Weighted round robin

Each endpoint gets a relative weight, e.g., A:B:C = 2:1:1, because A has higher capacity or is in canary/ramp-up.

Weights do not guarantee exact request ratios over every time window, especially with distributed balancers and low traffic. Do not use weights to mask chronic under-capacity or a frequently failing instance.

### 6.3. Least connections / least outstanding requests

Picks the endpoint with fewer active connections or in-flight requests.

- **Least connections** helps when connections correlate well with load.
- **Least requests** fits better when one connection carries many HTTP/2 requests.

These algorithms require accurate in-flight accounting and can be skewed by long requests, unclosed streams, or idle connections. An endpoint with few in-flight requests is **not necessarily healthy** if it just restarted or continuously fails fast.

### 6.4. Power of Two Choices (P2C)

Randomly samples two endpoints from the eligible set, then selects the one with lower estimated load. This balances distribution quality and backend tracking cost well, especially with large instance counts.

For example, if two sampled endpoints have 4 and 11 outstanding requests respectively, select the one with 4; on the next request pick another pair. Add tie-breakers, weighting, and eligibility criteria per system needs.

### 6.5. Random and weighted random

Selects an endpoint randomly, optionally weighted. Simple, requires no global state, and usually works well under high traffic and homogeneous replicas. With very low traffic or skewed workloads, short-term distribution can be uneven.

### 6.6. Consistent hashing / rendezvous hashing

From a key like `tenantId` or `sessionId`, maps related requests to a relatively stable endpoint. Useful for cache locality, session affinity, or workloads minimizing key movement on membership changes.

**Trade-offs:** a hot tenant can create a hotspot; a departing replica shifts keys and causes cold caches. Do not use hash pinning to replace stateful persistence or transaction guarantees. If pinning sessions to replicas, define failover behavior when that replica is lost.

### 6.7. Latency-aware / EWMA

Estimates recent latency or uses load metrics to reduce picking slow backends. Usually requires sufficient samples, smoothing, weight bounds, and separating network errors from backend slowness.

Do not blindly pick the endpoint with the lowest average latency across heterogeneous request types. An instance handling lightweight requests will look faster without actually having better capacity.

### 6.8. Quick comparison

| Algorithm | Pros | Risks / Conditions |
| --- | --- | --- |
| Round robin | Easy to understand, minimal state | Unaware of request duration |
| Weighted RR | Supports differing capacities | Weights must be accurate and kept current |
| Least connections | Balances long-lived connections | Does not reflect request count on HTTP/2 |
| Least outstanding | Accounts for active requests | Needs accurate accounting; can be fooled by fast-failures |
| P2C | Low cost, good distribution | Needs valid candidate set and load estimate |
| Random | Simple, distributed | Skew at low traffic |
| Consistent hash | Preserves locality/affinity | Hot keys, failover, and redistribution |
| Latency-aware | Adapts to performance | Must avoid noise and request-type bias |

There is no best algorithm for all services. For homogeneous stateless APIs, round robin/P2C may suffice. For workloads with widely varying request durations, least outstanding is often worth trying. For sessions/tenants needing locality, consider hashing with hotspot protections.

## 7. Quantitative Example: Three Replicas, One Replica Fails

Suppose Inventory receives around **600 requests/second**, with three instances A, B, C of equal capacity under normal conditions.

Before the incident, round robin sends roughly 200 req/s to each instance. If C turns Not Ready and is removed promptly, A and B must absorb all 600 req/s, roughly 300 req/s each if load and the algorithm balance evenly.

**Risk point:** if each instance can only sustain 250 req/s at target latency, the system lacks enough capacity after losing one replica. Health-aware routing avoids sending traffic to the broken instance, yet **does not create new capacity**. You need N+1 headroom, auto-scaling, rate limiting, graceful degradation, or load shedding.

If C has not been ejected yet, some requests may continue timing out. If every timed-out request is retried by clients onto A/B, total attempts and latency climb, overloading A and B as well. Thus failing-endpoint removal must be paired with **retry budgets and overload protection**.

## 8. Filter Endpoints Before Running Selection

A good load balancer should not run round robin over **the entire registered list** and only check health afterward. Determine the **eligible** set first:

1. Do service and route match?
2. Does the endpoint belong to an allowed version/traffic group?
3. Is it Ready/healthy per appropriate signals?
4. Is it in a preferred zone with available capacity?
5. Is it draining, ejected, or concurrency-capped?
6. Are there special routing policies like sticky sessions, canary, or regulatory locality?

Apply weighted/load selection only after filtering.

**Not every state is binary.** An endpoint may be healthy yet low-capacity while warming up; instead of taking full traffic immediately, ramp up its weight gradually. A draining endpoint can finish old requests while taking no new ones.

### 8.1. When no eligible endpoints remain

This scenario requires an explicit policy:

- **Fail closed / fast fail:** return an error quickly, e.g., 503 when no backend exists; avoid continuing to send traffic to known broken endpoints.
- **Bounded fail open:** some systems allow falling back to endpoints marked unhealthy as a last resort. This can recover from bad health probes, yet can also hammer genuinely broken backends.
- **Fallback/degraded mode:** serve from cache, read-only path, or degraded response if business rules permit.
- **Queue/reject:** accept asynchronously or reject cleanly if immediate serving is impossible.

This policy must be chosen by **business semantics**, not just proxy defaults. For payments, “retry all backends and duplicate requests” can be far more dangerous than returning Pending/Unknown and reconciling.

## 9. Health Checks Must Reflect Real Serving Capability

### 9.1. An endpoint returning 200 is not necessarily healthy enough

Suppose `/health` returns 200 because the JVM is still alive, yet:

- The request thread pool is exhausted.
- The database connection pool has no available connections.
- The event loop is blocked.
- Thousands of requests are queued ahead.
- The instance suffers memory pressure and constant GC pauses.
- A dependency required for the specific use case is unavailable.

A readiness endpoint that only checks process existence can keep routing traffic to an instance with zero capacity.

Combine active readiness with **passive metrics and overload protection**: concurrency limits, queue depth, error rates, timeouts, and saturation signals. Do not measure every metric inside one health endpoint; overly heavy or wide-dependency probes can trigger outages themselves.

### 9.2. Functional readiness

An instance may serve read-only requests while unable to process write transactions. If routers and API contracts allow, separate pools or routes can exist for read/write. If one readiness signal covers the entire service, define the **minimum requirement** for the service to be deemed ready.

Do not define readiness as OK merely because one trivial endpoint works while most critical traffic will fail.

### 9.3. Hysteresis and ramp-up

A recovering endpoint may still have cold caches, cold connection pools, and unoptimized JIT. Immediately sending 100% of steady-state replica share can make it time out and get ejected again.

Consider applying:

- Multiple consecutive probe successes.
- Slow start: ramping weight from low up to normal.
- Bounded connection pool warm-up.
- Ramp-up keyed to actual latency/concurrency.
- Minimum ejection duration and controlled re-entry.

These mechanisms help prevent **thundering herds** after multiple replicas restart simultaneously.

## 10. Connection Pooling, HTTP/2, and Skewed Distribution

Many “uneven LB” diagnoses are actually caused by **mismatch between the balancing unit and the measurement unit**.

### 10.1. Balancing per connection vs. per request

One TCP connection can live for minutes and carry thousands of HTTP requests. If an L4 load balancer picks a backend **when the connection opens**, requests over that connection continue hitting the same backend even when new replicas appear.

Therefore:

- Balancing **TCP connection count** does not mean balancing requests/sec.
- Clients with a few long-lived connections can pin traffic onto a few backends.
- HTTP/2 multiplexing and long-lived gRPC channels accentuate this effect.
- After adding replicas, new backends may receive little traffic unless older connections rebalance.

### 10.2. gRPC and client-side balancing

With gRPC, one channel can carry many HTTP/2 streams. Resolver and LB policy configs determine whether multiple subchannels/backends are used or traffic sticks to one connection. If there is only a single connection to an L4 virtual IP, actual distribution may diverge from expectations.

Measure:

- Active connections/channels per backend.
- Requests/streams per backend.
- Connection age and reconnect activity.
- The endpoint set the client is using.
- Policy (`pick-first`, `round-robin`, or another policy if supported by the library).

Do not arbitrarily force high connection churn: establishing new connections/TLS sessions too frequently also adds overhead. When request-level distribution is needed, pick mechanisms supporting request-aware routing.

### 10.3. DNS caching and endpoint staleness

If a client resolves DNS returning multiple IPs yet only uses the first IP or caches too long, added/removed instances are not reflected promptly.

Check:

- DNS TTL and resolver behavior in the runtime.
- Custom caching in the SDK, JVM, or HTTP client.
- Whether DNS returns a virtual IP or a list of pod/instance IPs.
- Watch/refresh mechanisms of the service registry.
- Convergence time from endpoint removal until the client stops calling it.

**DNS round robin does not replace health-aware request balancing**. It depends on resolvers, TTLs, IP ordering, connection reuse, and how clients handle failing IPs.

## 11. Timeouts, Retries, and Failover

### 11.1. Failover differs from infinite retries

**Failover** shifts requests/traffic to another suitable instance when the current endpoint cannot serve. It can occur before sending because health state changed, or after a request fails.

**Retry** re-attempts an operation, potentially to the same or a different instance. The two concepts are related but not synonymous.

Example:

```mermaid
sequenceDiagram
    participant Client as Order
    participant LB as Load Balancer
    participant A as Inventory A
    participant B as Inventory B
    Client->>LB: ReserveStock(requestId=R-42)
    LB->>A: POST /reservations
    Note over A: Response timeout
    A--xLB: Connection lost
    Note over LB: Outcome unknown
    LB->>B: Retry only if policy and idempotency allow
    B-->>LB: Result / accepted
    LB-->>Client: Result
```

**Warning:** A may have committed the reservation before timing out. If the LB retries B and the business command is not idempotent, stock could be reserved twice. A safe retry policy must inspect **protocol, HTTP method, commit state, and business idempotency key**, not just HTTP status.

### 11.2. Error classification for retries

| Outcome | Should retry immediately? | Considerations |
| --- | --- | --- |
| Cannot connect to endpoint | Possibly, to another healthy backend | Control total attempts/deadline |
| HTTP 503 from temporary overload | Possibly, if capacity exists elsewhere | Retry storm can worsen overload |
| HTTP 429 | Per policy, respect Retry-After | Back off/reduce load instead of multiplying traffic |
| HTTP 409 from business conflict | Usually no | Not an unhealthy instance |
| HTTP 400/422 from bad input | No | Fix request |
| Timeout after sending write request | Risk of unknown outcome | Needs idempotency/reconciliation |
| Idempotent GET network failure | Usually safely retryable within limits | Still needs deadline/budget |
| External payment charge | Do not blindly retry with new key | Idempotency key and reconciliation |

### 11.3. Overall deadline

A request with an 800 ms deadline should not allow consecutive layers to each wait 800 ms on their own and then retry three times. Propagate **remaining deadline**, and set connect timeouts, read/response timeouts, and retry policies so total time stays within budget.

Measures:

- Finite total attempts.
- System-wide or per-client/route retry budgets.
- Exponential backoff with jitter.
- Per-try timeout smaller than the overall deadline when suitable.
- Avoid simultaneous retries across multiple layers.
- Propagate cancellation where supported by the system.
- Circuit breakers and bulkheads to contain cascading failures.

**Every retry is also another request loading the backend.** During capacity shortages, uncontrolled retries can push the system into collapse.

### 11.4. Hedging and speculative retries

Some systems issue a parallel request if the first one is slow to cut tail latency. This strategy only fits safe operations when spare capacity exists; for non-idempotent writes it can cause duplicate side effects.

Do not enable hedging for payments, reservations, or arbitrary POSTs just to chase lower p99. Prove semantics and load caps first.

## 12. Graceful Shutdown and Connection Draining

During rolling deployments or scale-downs, an instance should not vanish abruptly while still processing requests.

Recommended sequence:

1. Receive termination notice or start drain plan.
2. Flip readiness to **false**, or let the orchestrator update the appropriate endpoint condition.
3. Wait for routes/discovery/LBs to converge and stop sending new requests.
4. Stop accepting new requests where possible; finish in-flight requests within a bounded window.
5. Stop background consumers/schedulers per policy and flush durable state.
6. Close connections and exit before exceeding the termination grace period.

In practice there is a **race window**: a proxy that has not yet received the endpoint update may still send requests to a departing instance. The app must handle this gracefully via keepalive draining, connection close/GOAWAY (depending on protocol), safe retries, or clear errors. Do not expect a single readiness flip to synchronize the whole distributed system instantaneously.

### 12.1. Drain duration

Required duration depends on:

- EndpointSlice/discovery update cadence and data-plane propagation.
- p99 request duration and active in-flight request count.
- Long-lived HTTP/2/gRPC streams.
- Shutdown time of message consumers.
- Actual orchestrator grace period and SIGTERM signal timing.

Do not put an arbitrary `sleep` and treat it as a guarantee. Measure convergence times and actual deadlines in the deployment environment.

### 12.2. Do not accept traffic before warm-up completes

In the reverse direction, a new instance:

- Must load configs and complete needed migrations.
- Initialize connection pools or mandatory resources.
- Confirm endpoints/handlers can process requests.
- Pass readiness once prepared.
- Optionally ramp load gradually via slow-start if needed.

A replica that is “Running” yet “Not Ready” is **not a bug**; it is a critical mechanism preventing premature traffic.

## 13. Kubernetes Example: Service, Deployment, and Probes

Kubernetes provides service discovery and traffic distribution to backends via the Service object and appropriate data-plane mechanisms. Pods matching the selector **and meeting endpoint conditions** enter routing depending on state/configuration.

Example Deployment running three replicas of `inventory-service`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: inventory
spec:
  replicas: 3
  selector:
    matchLabels:
      app: inventory
  template:
    metadata:
      labels:
        app: inventory
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: inventory
          image: example.com/inventory:1.0.0
          ports:
            - containerPort: 8080
          startupProbe:
            httpGet:
              path: /health/startup
              port: 8080
            periodSeconds: 5
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /health/ready
              port: 8080
            periodSeconds: 5
            timeoutSeconds: 2
            successThreshold: 1
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /health/live
              port: 8080
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
---
apiVersion: v1
kind: Service
metadata:
  name: inventory
spec:
  type: ClusterIP
  selector:
    app: inventory
  ports:
    - name: http
      port: 80
      targetPort: 8080
      protocol: TCP
```

**Meaning:**

- Deployment requests three replicas.
- Service `inventory` is the logical address called by in-cluster clients.
- Startup probe gives the app time to finish bootstrapping before remaining probes run normally.
- Readiness probe decides whether the instance should receive new traffic.
- Liveness probe aims to detect stalled processes and trigger restarts.
- Grace period reserves time for controlled shutdown.

The paths `/health/startup`, `/health/ready`, and `/health/live` are **illustrative paths**. The application must actually expose them, not just list them in YAML. Health endpoints must be cheap, safe, and avoid leaking secrets.

### 13.1. EndpointSlice and readiness

In Kubernetes, EndpointSlices publish Service endpoints and their status conditions. Routing components use Service/EndpointSlice and data-plane implementations to send traffic to suitable backends.

Access through ClusterIP may operate at the connection level, so **per-HTTP-request round robin is not guaranteed by default**. If clients use long-lived connections, per-request distribution still depends on keepalive and connection behavior. For L7 request-aware balancing, use appropriate proxy/mesh/client policies.

### 13.2. Practical inspection commands

```bash
kubectl get deployment inventory
kubectl get pods -l app=inventory -o wide
kubectl describe pod <pod-name>
kubectl get service inventory -o wide
kubectl get endpointslices \
  -l kubernetes.io/service-name=inventory
kubectl describe service inventory
kubectl top pods -l app=inventory
```

Commands apply to the current namespace; add `-n <namespace>` when needed. `kubectl top` requires an active metrics API. When inspecting EndpointSlices, check endpoint conditions and pod/IP bindings; do not just count total Running pods.

### 13.3. Readiness and Java/Spring Boot applications

With Spring Boot Actuator properly configured for health probes, the app can expose liveness/readiness endpoints, typically under `/actuator/health/liveness` and `/actuator/health/readiness`, depending on version and configuration.

Example options:

```yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
  endpoints:
    web:
      exposure:
        include: health,info
```

If mapping probes to a specific port/routing rule, verify those endpoints actually reflect the serving health of the **main application port**, not just the management port. Define service readiness around dependencies mandatory for the use case, avoiding deep downstream chains that turn a minor outage into cluster-wide Not Ready.

### 13.4. Kubernetes does not handle every application policy

Service/EndpointSlice and readiness help filter backends, yet do not automatically handle:

- Request idempotency.
- Business-safe retries or failover.
- Application-level concurrency control.
- Business-key sticky sessions.
- Header- or user-segment canary routing.
- API schema compatibility during rolling deploys.
- HTTP/2 request skew under connection reuse.
- Deep outlier detection by request type.

These requirements may belong in ingress, gateway, service mesh, client libraries, or the application itself. Avoid duplicating conflicting configs across layers.

## 14. Distribution by Zone, Region, and Locality

When systems run across multiple availability zones or regions, endpoint selection must also consider **network latency, data transfer cost, and regional fault tolerance**.

Example:

```mermaid
flowchart TB
    A["Order client - Zone A"] --> LB["Locality-aware routing"]
    LB --> A1["Inventory A1 - Zone A"]
    LB --> A2["Inventory A2 - Zone A"]
    LB -. "Failover when needed" .-> B1["Inventory B1 - Zone B"]
    LB -. "Failover when needed" .-> B2["Inventory B2 - Zone B"]
```

Locality-aware load balancing can prefer backends in the same zone when capacity and policy allow, shifting to another zone when healthy endpoints run short. The organization must decide:

- Headroom level if an entire zone is lost.
- Whether remaining zones have enough capacity for traffic bursts?
- Whether any data must stay consistent/pinned to a region for legal reasons?
- Could load balancing inadvertently create request asymmetry across zones?
- When one zone has fewer replicas, should traffic spill over early?
- Does cross-region failover significantly increase p99 and egress costs?

**Locality is not always an absolute priority.** Pushing all traffic to a near-overloaded local zone can be worse than sending part of it to another zone with spare capacity.

### 14.1. Avoiding failover collapsing the remaining zone

If zone A holds 50% of total capacity and zone B holds 50%, losing zone A means B must carry 100% of traffic. If B lacks headroom, failover can trigger a cascading failure.

Design with spare capacity, load shedding, rate limits, auto-scaling, traffic shaping, and SLOs. Load balancing is a **distribution mechanism**, not a capacity multiplier.

## 15. Autoscaling Does Not Replace Load Balancing

Autoscalers add or remove replicas based on CPU, memory, queue length, request rate, or custom metrics. Load balancers distribute traffic across **currently eligible replicas**.

A control loop:

```mermaid
flowchart LR
    Load["Traffic increases"] --> Metrics["CPU / RPS / Queue metrics"]
    Metrics --> HPA["Autoscaler"]
    HPA --> Pods["Create extra replicas"]
    Pods --> Ready["Startup + readiness"]
    Ready --> Pool["Eligible endpoint pool"]
    Pool --> LB["Load balancer"]
    LB --> Target["Service instances"]
```

Critical sequence: new replicas **do not add request capacity** until they are ready and the control/data plane sees the endpoints. If traffic spikes faster than startup and scale-out times, the system still needs queueing, backpressure, or load shedding.

### 15.1. Capacity planning with N+1

If a service needs three instances to handle normal load and must survive losing one instance without breaching SLOs, calculate true headroom rather than just setting `replicas=3`. N+1 means having **meaningful spare capacity**, not merely incrementing pod counts.

Capacity depends on CPU, memory, connection pools, database capacity, request duration, and networking—not just replica counts. New pods may share the same database bottleneck, so scaling out the app alone may not solve high load.

## 16. Keeping Stateful APIs and Session Affinity Safe

For stateless HTTP APIs, any replica can usually serve requests equivalently because state is managed externally. This simplifies load balancing and failover.

For apps keeping session state in a single replica's memory, routing a request to another replica can lose state. Session affinity/sticky routing offers a temporary fix yet introduces:

- A failed replica loses or forces rebuilding sessions.
- Hot users skew load.
- Scale up/down remaps keys/connections.
- Canary routing and rollbacks become harder.
- New deployments may hold incompatible state.

When possible, externalize session state into a shared store and design idempotent requests. If affinity is genuinely required (such as streams or cache locality), document the affinity key, TTL, failover strategy, and hotspot bounds.

**Session affinity does not guarantee transaction isolation or consistency**; it is purely a routing policy.

## 17. Pseudocode: Picking a Healthy Instance with Power of Two Choices

The following is conceptual pseudocode, not a complete production implementation:

```text
function chooseEndpoint(service, requestContext):
    discovered = registry.endpoints(service)

    eligible = discovered.filter(endpoint =>
        endpoint.isReady
        and not endpoint.isDraining
        and not endpoint.isEjected
        and endpoint.matchesRoute(requestContext)
        and endpoint.hasAvailableConcurrencySlot
    )

    if eligible.isEmpty():
        return NoHealthyBackend

    candidates = weightedRandomSample(eligible, upToTwo = true)

    selected = candidate with lower normalizedOutstandingLoad
    if tie:
        selected = candidate by stable tieBreak

    reserveConcurrencySlot(selected)
    return selected

function afterRequest(selected, outcome, duration):
    releaseConcurrencySlot(selected)
    recordLatencyAndOutcome(selected, outcome, duration)
    maybeUpdateOutlierState(selected)
```

Important notes:

1. “Reserve slot” must be thread-safe/concurrency-safe across multiple threads.
2. Health state updates continuously; an endpoint can leave the pool right after selection. Connection failures must still be handled.
3. Outstanding requests should be normalized by instance capacity/weight if heterogeneous.
4. Sampling two candidates must handle the edge case where the pool has only one endpoint.
5. Retries should not run automatically for all operations; callers must supply request semantics/deadlines.
6. Not every system can observe a backend's internal queue/concurrency; sometimes load must be estimated from active proxy requests.
7. Large systems usually use proven proxy/framework implementations rather than writing LBs from scratch.

### 17.1. Strategy when a backend starts failing

In modern load balancers, do not mark a backend unhealthy from **one** isolated timeout at low traffic. Accumulate failure scores, require consecutive errors, run active probes, and only then eject. Upon recovery, bring the backend back with slow-start.

If there is an unambiguous connection failure across requests on a dead pod, fast removal can make sense. Sensitivity should be tuned to traffic and SLOs.

## 18. Reference Architecture: API Gateway and Internal Load Balancing

A hypothetical e-commerce system:

```mermaid
flowchart TB
    User["Web / Mobile"] --> PublicLB["External Load Balancer"]
    PublicLB --> Gateway["API Gateway"]
    Gateway --> Orders["Order replicas"]
    Orders --> InvLB["Inventory service routing"]
    InvLB --> I1["Inventory 1 Ready"]
    InvLB --> I2["Inventory 2 Ready"]
    InvLB -. "Excluded" .-> I3["Inventory 3 Not Ready"]
    Orders --> PayLB["Payment service routing"]
    PayLB --> P1["Payment 1 Ready"]
    PayLB --> P2["Payment 2 Ready"]
```

### 18.1. Responsibilities

- External LB protects/routes public traffic to eligible gateway instances.
- Gateway handles authentication, route selection, and edge rate limiting per architecture.
- Order calls logical Inventory and Payment via proxy/service discovery.
- Backend routing filters endpoints by health/readiness and selects per policy.
- Each service still enforces timeouts, concurrency limits, and idempotency for its use cases.

**Notable point:** `Order.reserve()` may require idempotency because an Inventory timeout does not prove the reservation failed to commit. Routing to another instance does not undo a shared database already committing the earlier command.

### 18.2. Failure of one Inventory replica

Suppose Inventory 3 loses network connectivity:

1. New requests may briefly continue going to I3 during convergence.
2. Connection failures and readiness/proxy health remove I3 from the eligible set.
3. New requests distribute across I1 and I2 if capacity permits.
4. Old requests with unknown outcomes must retry **only if safe**, preserving `reservationId`/idempotency key.
5. When I3 recovers, wait for startup/readiness, then reintroduce it to the pool cleanly.
6. Verify whether p99 and error rates return to acceptable thresholds.

A dashboard showing merely “3 pods Running” is insufficient to confirm this process.

## 19. Observing Distribution Quality

### 19.1. Metrics to track

| Metric | Question | Guidance on Reading Data |
| --- | --- | --- |
| Ready/eligible endpoints | How many backends are actually receiving traffic? | Compare against desired replicas and available capacity |
| Request rate per instance | Is load skewed abnormally? | Group by route/method and capacity |
| In-flight requests / concurrency | Which instance is saturated? | Compare against concurrency limits and queues |
| Connection count / age | Is load pinned on long-lived connections? | Compare L4 connection balance vs. per-request balance |
| p50/p95/p99 latency | Where is load causing tail latency? | Separate end-to-end vs. per-upstream |
| 5xx/connection errors | Which backend is genuinely failing? | Do not conflate business 4xx with unhealthy |
| Timeout/retry rate | Is retry amplification happening? | Total attempts per logical request |
| Outlier ejection count | How are endpoints ejected and recovered? | Watch for flapping and false positives |
| Endpoint propagation delay | How slowly does LB update membership? | Critical during scaling/deploys/draining |
| Queue depth / rejected requests | Is overload occurring? | Shed load before system collapse |
| Per-zone load | Is spillover or imbalance happening? | Compare traffic/capacity and zone failures |
| Readiness failures | Are probes stable? | Distinguish warm-up from systemic outage |

Do not look solely at service-wide averages. If one instance has multi-fold higher p99 yet low traffic, aggregate p99 can mask the problem. Metric labels must bound cardinality; avoid putting `userId`, tokens, or raw URLs with IDs into labels.

### 19.2. How to diagnose load imbalance

An investigation method:

1. Pick the same endpoint/route and a time window with sufficient samples.
2. Count truly eligible replicas at each timestamp.
3. Compare requests per backend, connection counts, in-flight counts, and CPU.
4. Check whether requests share similar costs (lightweight GET vs. heavy POST).
5. Check sticky policies, HTTP/2 connection pooling, and routing weights.
6. Check if newly added replicas are currently in slow-start.
7. Check if a backend failing fast looks “low in-flight” despite being unhealthy.
8. Check variations by zone/region/tenant.

**Uneven distribution is not always a bug.** If one replica has double the CPU or receives affinity routing to boost cache hits, different request counts may be intentional. Evaluate by **capacity-normalized utilization, latency, and success rate**, rather than demanding every replica receive exactly 1/N requests.

## 20. Essential Test Scenarios

### 20.1. One replica crashes under traffic

**Action:** apply steady load; abruptly terminate one pod/instance.

**Observe:** detection time, requests sent to dead backend, error rate, p99, retry count, and stabilization speed after removal.

**Expectation:** stop picking the known-ineligible backend once state converges. In-flight requests may fail or require handling uncertain states; do not claim “zero error” if topology/protocol cannot guarantee it.

### 20.2. Replica starts up slowly

**Action:** intentionally prolong startup or delay cache warm-up.

**Expectation:** pod that is Running yet Not Ready receives no new requests, then joins once genuinely ready; optionally ramps up gradually.

### 20.3. Backend is slow yet still returns 200

**Action:** inject latency into one instance while its health endpoint remains OK.

**Observe:** does RR keep pushing traffic into the slow backend? Does least outstanding/outlier policy shed load? Do passive signals confuse high latency from heavy request types?

### 20.4. A zone is lost or partitioned

**Action:** isolate a zone/region or simulate loss of connectivity.

**Expectation:** failover per policy if capacity exists without exceeding load limits; timeouts and errors remain bounded. Separate loss of data-plane traffic from control-plane updates.

### 20.5. Rolling deployment

**Action:** swap backend versions while requests are in flight.

**Observe:** proper readiness transitions, old endpoints draining, new endpoints warming up, no mass broken connections from ungraceful shutdown. Verify API/schema compatibility between old and new versions.

### 20.6. Long-lived HTTP/2 connections

**Action:** client holds a few long gRPC channels while replicas scale out.

**Observe:** do requests/instance change after scale-out? If not, inspect connection vs. request LB level, retry routing, connection age, and resolver policy.

### 20.7. Retry storm

**Action:** make backends return 503 or time out under high load.

**Observe:** total attempts/request, CPU, queues, 429/503, and circuit breakers; confirm retry budgets prevent unbounded traffic multiplication.

### 20.8. No healthy backends remain

**Action:** force all endpoints Not Ready.

**Expectation:** the system executes predefined behavior: fast fail, queue, degraded response, or controlled fail-open. Clients receive clear errors rather than spinning in infinite retries.

## 21. Easy-to-Hit Anti-Patterns

### 21.1. Using liveness instead of readiness

An un-warmed instance is treated as healthy just because the process runs, or the entire cluster restarts on a brief database glitch. Use readiness to govern receiving traffic; liveness to detect non-progressing processes.

### 21.2. Health check only returns HTTP 200

`/health` always returns 200 even when the thread pool is saturated. Monitor request errors, saturation, concurrency, and design meaningful probes.

### 21.3. Sending requests to every registered instance

Registered does not equal eligible. Filter out Not Ready/draining/ejected or wrong-version endpoints before balancing.

### 21.4. Blindly retrying another replica on timeout

A timeout after sending a write can be an **unknown outcome**. Blind retries cause duplicate reservations/charges. Use stable idempotency keys and bounded attempts.

### 21.5. Every layer retries

Gateway retries three times, service client retries three times, SDK retries three times. One logical request generates huge attempt amplification. Assign retry ownership and enforce path-wide budgets.

### 21.6. Counting only Running replicas

Three Running replicas do not prove three Ready replicas exist in EndpointSlices or receive traffic. Inspect actual eligible endpoints and routing metrics.

### 21.7. Assuming round robin yields exact equal RPS

Connection-level balancing, request duration, sticky sessions, HTTP/2 channels, sampling, and weights can skew distribution. Measure the right unit instead of just pod counts.

### 21.8. Ejecting an instance over an HTTP 409

409 may indicate a business conflict, not an unhealthy backend. Classify statuses/errors by contract before counting outliers.

### 21.9. Health probes depending on too many downstreams

One domain database failing causes every dependent service to mark itself Not Ready; the system loses all eligible endpoints and struggles to recover. Design degradation and readiness around real serving capabilities.

### 21.10. Scaling out to fix a database bottleneck

Adding app replicas while all contend on one small DB connection pool or lock contention. Measure end-to-end bottlenecks before assuming more replicas solve the problem.

### 21.11. Not draining on shutdown

SIGTERM terminates the process immediately, resetting connections and failing active requests. Use readiness propagation, graceful shutdown, and realistic grace periods.

### 21.12. Changing algorithms without checking traffic semantics

Switching to least requests may help load, yet will not fix backends pinned by long-lived sticky sessions, hot tenant keys, or very heavy request types. Understand the root cause before picking a policy.

## 22. Design Decision Template for a Service

| Question | Information to Record |
| --- | --- |
| Service | Name, owner, business scope |
| Replica pattern | Stateless or stateful; instance counts, zones |
| Entry point | HTTP, gRPC, TCP, message consumer |
| Discovery | DNS, registry, Kubernetes Service/EndpointSlice, mesh |
| Routing layer | Client SDK, L4, L7 proxy, or multi-tier |
| Health semantics | Startup, liveness, readiness, active/passive |
| Eligibility | Version, zone, drain, circuit, concurrency, traffic subset |
| Balancing policy | RR, weighted, P2C, least outstanding, hash |
| Retry/failover | Safe operations, max attempts, deadline, idempotency |
| Shutdown | SIGTERM, endpoint removal, drain, and connection behavior |
| Capacity | Headroom, autoscaling, zone failure, rate limits |
| Metrics | Per-endpoint RPS, p99, errors, in-flight, skew, ejection |
| Validation | Load test, kill pod, slow pod, rolling deploy, all-unhealthy |
| Trade-off | Complexity, latency overhead, coupling, cost, SLO |

Example:

> Inventory serves stateless HTTP across three replicas on Kubernetes. Clients call the `inventory` Service DNS; readiness turns OK only after warm-up and when core business handlers can accept requests. Routing selects backends with available capacity; with L4 Services, watch connection reuse and per-request skew. Stock reservation commands carry an idempotent `reservationId`, retrying strictly within a clear deadline; graceful shutdown flips Not Ready and drains before exiting. Load tests verify losing one replica stays within p99/error budgets.

This is an illustrative decision; replace numbers and assumptions with production data.

## 23. Practice Exercises

### Exercise 1: Three instances and one Not Ready

An API has three replicas A, B, C, each sustaining 250 requests/second at latency SLO. Current load is 600 req/s. C turns Not Ready.

1. After C is removed, how many req/s must A/B handle each under even distribution?
2. Does the system still meet SLO under the assumed capacity?
3. How much minimum extra capacity or load shedding is needed to stay within bounds?
4. If clients retry every error twice, how much higher than 600 logical requests/second can actual load get?

**Hint:** A/B handle roughly 300 req/s each, exceeding 250 req/s/instance. Simply ejecting C is insufficient; headroom, more ready replicas, or load shedding is required. Actual attempts depend on failure rates and retry policies, not always 3x.

### Exercise 2: Load skew after gRPC scale-out

Inventory scales from 3 to 6 replicas yet the three new replicas receive very little traffic. The app uses gRPC with a few long-lived channels to the Service IP.

1. Is L4's routing unit the connection or individual HTTP/2 requests?
2. Why can old connections stay pinned to old pods?
3. Which metrics and traces help confirm the hypothesis?
4. When should a gRPC client-side policy or request-aware proxy be used?

### Exercise 3: Readiness causing a global outage

All replicas check a shared database via a query inside readiness. The database slows down for 15 seconds, flipping all pods Not Ready, even though several cache-only APIs could still respond.

Propose:

- Should readiness depend on the database for every route?
- Can read-only/cache endpoints or degraded responses be separated?
- How to prevent liveness from restarting all pods?
- How to set probe thresholds and recovery to avoid flapping?

### Exercise 4: Write operation timeout

Order calls `Inventory.reserve(R-123)` and times out. Inventory A committed successfully, yet the caller does not know. The load balancer retries Inventory B.

Identify:

1. Why can a retry produce duplicate side effects?
2. Which `reservationId`, unique constraint, and transaction must protect invariants?
3. How should the client handle an Unknown outcome?
4. How to observe attempts, idempotency hits, and business state?

## 24. Pre-Deployment Checklist

- [ ] Service has a logical address and discovery mechanism; clients do not rely on static IPs.
- [ ] Clear distinction between registered/member endpoints and eligible/healthy endpoints.
- [ ] Identified which layer actually picks the backend (client-side, L4, L7, mesh).
- [ ] Startup/liveness/readiness have distinct semantics and appropriate configs.
- [ ] Readiness reflects request-handling capability, not merely process returning 200.
- [ ] Active and/or passive health monitoring configured with sensible thresholds.
- [ ] Outlier ejection avoids wiping out the entire pool and supports recovery.
- [ ] Balancing policy fits request duration, capacity, statefulness, and connection model.
- [ ] Inspected HTTP/2/gRPC connection pooling and skew during scale-out.
- [ ] Defined behavior when no eligible backends remain.
- [ ] Retries/failover bounded by deadlines, budgets, and business idempotency.
- [ ] One failing backend cannot easily trigger a retry storm or thread/connection starvation.
- [ ] Graceful shutdown/draining uses measured intervals and the app handles SIGTERM.
- [ ] New replicas take traffic only after warm-up and passing readiness.
- [ ] Spare capacity covers losing a replica/zone if required by SLOs.
- [ ] Autoscaling coordinates with readiness, cooldowns, and headroom.
- [ ] Per-endpoint metrics, p95/p99, error rate, in-flight, retries, and ejections are collected.
- [ ] Practiced replica kill, slow replica, rolling deploy, all-unhealthy, and peak load tests.
- [ ] Documented owners of service/routing policies and rollback procedures.
- [ ] Do not confuse traffic balancing with data consistency or transaction guarantees.

## 25. Conclusion

Load balancing is the mechanism that **selects a suitable endpoint for each request or connection**, while health-aware routing ensures that selection reflects true readiness and load-handling capacity. Service discovery, readiness, distribution algorithms, convergence times, connection reuse, retries, and graceful shutdown must all work together.

Running many replicas does not guarantee high availability if the load balancer picks broken endpoints or piles traffic onto a subset of instances. Conversely, no clever router can replace spare capacity, idempotency on write commands, and recovery mechanisms when dependencies go down.

**A reliable design does not merely answer “how many replicas are running?”, but also “which replicas can actually serve, by what criteria are requests chosen, and how fast and safely does the system converge when a replica leaves the pool?”.**

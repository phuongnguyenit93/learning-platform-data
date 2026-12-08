# Preventing the Gateway from Becoming a Bottleneck or Single Point of Failure

## Lesson Objectives

In a Microservices architecture, the API Gateway acts as a shared entry point for web, mobile, partner, or external clients. Gateways typically handle routing, TLS termination, boundary authentication, rate limiting, request size checks, observability, and some protocol translations. This position is valuable because it provides a **unified control point**. Yet if poorly designed or operated, the gateway can also become a **performance bottleneck** or a **single point of failure (SPOF)**.

Two risks must be distinguished:

- **Bottleneck:** The gateway or one of its dependencies cannot keep up with traffic, driving up latency, queues, timeouts, and error rates even while downstream services still have spare capacity.
- **Single point of failure (SPOF):** A single instance, infrastructure component, configuration, or dependency can take down all incoming traffic when it fails.

A gateway can be **both a bottleneck and an SPOF**. Conversely, three gateway replicas can all crash together due to a bad config, a failed shared Redis, or a single downed Load Balancer. Never equate pod count alone with high availability.

After this lesson, you can:

1. Identify where the gateway sits on the critical path and map failure domains.
2. Design multi-replica deployments, load balancing, failure-zone distribution, and accurate health checks.
3. Understand how to scale gateways based on latency, connections, CPU, bandwidth, and request patterns.
4. Apply timeouts, rate limits, bulkheads, circuit breakers, and retry budgets to stop cascading stalls.
5. Minimize synchronous dependencies and keep unnecessary business logic out of the gateway.
6. Design deployments, config updates, observability, and fault testing to prevent the gateway from becoming an SPOF.

## 1. The Gateway Sits on the Critical Path

Example:

~~~text
Browser / Mobile / Partners
             |
             v
         API Gateway
         /    |     \
        v     v      v
    Catalog  Orders  Payments
       |        |       |
      DB       DB      PSP
~~~

A Catalog outage should impact only catalog lookups within bounded scope. If the **gateway goes down completely**, even healthy APIs become unreachable to clients. Blast radius follows position on the request path, not source code size.

This holds true whether the gateway is:
- A reverse proxy like NGINX/Envoy.
- A cloud-managed API Gateway.
- Spring Cloud Gateway or a custom service.
- An ingress controller / Kubernetes Gateway.
- An API management platform with auth, policies, and analytics.

Product names do not guarantee availability. What matters are **deployment topology, failure isolation, load-handling policies, and runtime dependencies**.

### 1.1. The Gateway Is Not the Only Potential SPOF

Common points to inspect:

- DNS and name resolution.
- Global/regional Load Balancers.
- TLS certificates and secret stores.
- Service discovery or route configuration.
- Identity providers and JWKS endpoints.
- Shared Redis or databases used for rate limiting/sessions.
- Logging/tracing collectors if request paths block on them.
- Network egress, NAT gateways, or outbound proxies.
- Configuration control planes and rollout pipelines.
- Clusters/nodes/zones hosting all replicas together.

Multiple gateway instances placed on one node will all die if that node fails. Multiple instances on separate nodes inside a single Availability Zone can still fail together during a zone outage.

### 1.2. Bottlenecks Are Not Always 100% CPU

A gateway can stall because:
- Connection or file-descriptor limits are reached.
- Upstream connection pools are too small.
- Worker threads are blocked by synchronous libraries.
- TLS handshakes and certificate verification saturate CPU.
- Proxy buffers hold too many large request/response bodies.
- Network bandwidth or packets-per-second hits a ceiling.
- Rate-limit stores, DNS, or identity providers respond slowly.
- Queues grow deep even while CPU stays low.
- Gateway retries overload downstreams.
- One slow route monopolizes shared resources and starves other routes.

Watching gateway CPU graphs alone is never enough.

## 2. Target Design: No Single Instance

A baseline topology:

~~~text
                    External clients
                           |
                           v
                   Load Balancer
                           |
           +---------------+---------------+
           |               |               |
           v               v               v
      Gateway A        Gateway B        Gateway C
        Zone 1           Zone 2           Zone 3
           |               |               |
           +---------------+---------------+
                           |
                    Service discovery
                           |
                     Internal services
~~~

Goals:
- If one gateway pod/process dies, new requests shift to surviving instances.
- Losing one node does not eliminate all gateway instances.
- Losing one zone does not wipe out service, where multi-zone infra exists.
- Instances do not rely on unshared local state that cannot survive failover.
- The Load Balancer detects ready instances and removes unhealthy ones from rotation.

Exact mechanics depend on the environment. Cloud-managed Load Balancers include provider HA mechanisms, yet you must verify regional/zonal scope, quotas, and service limits rather than assuming they never fail.

### 2.1. Active-Active vs. Active-Passive

**Active-active:** Multiple gateway instances serve traffic simultaneously. This distributes load and uses capacity efficiently, requiring synchronized routes/configs/policies and appropriate load balancing.

**Active-passive:** One primary instance or site serves traffic while a standby takes over on failure. Simpler in some setups, yet relies on failure detection and failover mechanics. Failover duration and standby config drift must be measured.

At the stateless gateway-instance level, active-active usually fits both scaling and resilience. At the region level, active-active demands complex data synchronization, global routing, and ops policies; active-passive can sometimes be simpler to operate.

### 2.2. Never Store Session or Routing State Solely in One Gateway's RAM

If a gateway keeps login sessions, request mappings, or critical quotas only in one replica's local memory, subsequent requests routed to another replica see inconsistent state.

Options:
- Stateless signed tokens with reasonable lifetimes, where appropriate.
- An HA-designed shared session store.
- Idempotency/business state owned by business services, not confined to the gateway.
- Cookie/session affinity if strictly needed, without treating sticky sessions as an HA replacement for state sharing.

Keeping gateways stateless makes replica replacement, scaling, and failover far easier. Even stateless tokens still require handling key rotation, revocation, and authorization per security rules.

## 3. Distinguishing Health Checks from Real Availability

A running pod returning `200` on `/health` may still fail to serve real requests. Possible causes:
- Event loops or thread pools are wedged.
- The gateway failed to load route configs.
- Upstream connection pools are exhausted.
- Authentication checks are timing out.
- The proxy is returning 502 to most clients.

Distinguish:

- **Liveness:** Is the process healthy enough not to need a restart?
- **Readiness:** Is the instance ready to accept new requests?
- **Startup:** Has the app finished initializing before liveness/readiness probes start?
- **End-to-end synthetic check:** Can a real user flow pass through the gateway and a representative API?
- **Dependency health:** Which external dependencies are failing or degraded?

### 3.1. Do Not Over-Couple Readiness to Downstreams

If gateway readiness fails merely because a minor service is down, the Load Balancer could pull **every gateway instance** out of rotation—turning a minor downstream issue into a total outage.

Readiness should generally reflect the **gateway's own core ability** to receive and route requests. Downstream health belongs in separate observability, circuit breakers, and per-route fallbacks. If a dependency truly is mandatory for safe operation, document that readiness policy explicitly and test wide-failure behavior.

### 3.2. Overly Sensitive Liveness Triggers Restart Storms

If liveness probes depend on a slow external service, every gateway replica may continuously restart, adding startup load and slowing recovery. Never tie liveness directly to all downstream health.

### 3.3. Load Balancing When Instances Lose Readiness

The Load Balancer should:
- Stop sending **new requests** to unready instances.
- Give in-flight requests time to finish during rolling updates or shutdowns, per contract.
- Support connection draining or graceful termination.
- Never blindly replay commands with side effects just because a connection closed.

Graceful shutdown cannot guarantee every in-flight request completes: idempotency and recovery in business services remain mandatory.

## 4. Horizontal Scaling Based on Real Capacity

A gateway replica does not have one fixed RPS capacity across all workloads. Capacity depends on:

- Request and response sizes.
- TLS, HTTP/2, WebSocket/SSE, or gRPC usage.
- Share of requests needing auth or transformation.
- New connections vs. keep-alive reuse.
- JSON parsing, schema validation, or header transformation load.
- Upstream latency and timeouts.
- Network throughput, CPU/memory, connection pools, and runtime overhead.
- Tenant counts, policies, and route complexity.
- Rate-limited or cache-hit traffic ratios.

A gateway handling 20,000 req/s of tiny responses will not achieve 20,000 req/s when proxying 10 MB files or holding minute-long streams.

### 4.1. Budget-Driven Capacity Planning

A structured approach:
1. Measure peak-hour RPS and peak bursts.
2. Measure request/response size distributions, not just averages.
3. Measure concurrent connections and connection lifetimes.
4. Benchmark each replica with realistic production configs.
5. Define safe operating envelopes using latency SLOs and error budgets.
6. Reserve headroom so losing an instance or zone does not overload survivors.
7. Test autoscaling and recovery under rising traffic.

Estimate minimum capacity across multiple constraints:
- Peak requests per second / safe RPS per replica.
- Concurrent connections / safe connections per replica.
- Network bytes per second / safe bandwidth per replica.
- CPU, memory, queue, or event-loop saturation.

Replica counts must satisfy **all constraints simultaneously**, not simply RPS division.

### 4.2. Impact of Losing One Replica

Suppose three gateways split load evenly. When one instance fails, the two survivors absorb its traffic. If all three already ran near peak capacity, losing one triggers timeouts and overload across the remaining two.

Therefore, HA requires **headroom** and load shedding—not merely running multiple instances.

### 4.3. Autoscaling Is Not Instantaneous Incident Protection

HPA/KEDA and similar autoscalers lag due to metric collection, decision windows, pod scheduling, warm-up, and traffic shift. During a multi-second traffic spike, autoscalers may react too slowly.

Best practices:
- Maintain adequate minimum replicas and spare headroom.
- Scale on signals aligned with real bottlenecks—combining CPU, RPS, connections, and latency where supported.
- Tune scale-up/scale-down rates and stabilization windows to avoid thrashing.
- Measure startup times, route cache warm-up, and TLS handshakes.
- Avoid scaling down aggressively while long-lived streams or connections remain active.

## 5. Network Boundaries and Connection Pools

A gateway bridges two connection sides:
- Client → Gateway.
- Gateway → Upstream service.

Bottlenecks can form on either side.

Example:

~~~text
10,000 clients
       |
       v
     Gateway
       |
       | connection pool max = 50
       v
   Orders service
~~~

If the gateway caps upstream connections at 50 while requests take long, queues build up inside the gateway even if Orders still has capacity. Conversely, sizing connection pools unboundedly can exhaust connections and database capacity inside Orders.

Settings to measure:
- Maximum upstream connections.
- Connect timeouts and response timeouts.
- Idle/keep-alive lifetimes.
- HTTP/2 multiplexing where supported.
- Pending acquisition queues and queue timeouts.
- Per-host/per-route vs. global connection limits.
- DNS caching and refresh when service discovery updates endpoints.
- Handling of half-open connections or network resets.

### 5.1. Never Block the Event Loop with Synchronous Work

In non-blocking gateways like Spring Cloud Gateway WebFlux, calling blocking SDKs, JDBC queries, or CPU-heavy JSON transforms on the event loop allows a handful of slow requests to stall vast numbers of unrelated requests.

Avoid:
- `Thread.sleep` inside filters.
- Unbounded blocking network calls.
- Uncontrolled large-payload serialization on the event loop.
- Buffering entire request bodies in memory just to inspect one header.

If blocking work is unavoidable, isolate it on a bounded executor—and ask whether it belongs in the gateway at all or in a dedicated service.

## 6. Keep Business Logic Out of the Gateway

The gateway should focus on **edge concerns** such as:
- Routing and load balancing.
- TLS termination and protocol policies.
- Boundary authentication and token verification.
- Rate limiting, quotas, and request size limits.
- Header normalization and correlation IDs.
- Logging/metrics/tracing.
- CORS policies, edge protections, and version routing.

Business logic belongs in domain-owning services:
- Pricing and promotion calculation.
- Order acceptance rules.
- Inventory reservation.
- Payment and refund rules.
- Fulfillment state management.

If the gateway calls three services per request to calculate totals, reserve stock, and pick promotions, it turns into an accidental business orchestrator—adding latency and coupling every release to the gateway.

### 6.1. API Composition and Backend for Frontend (BFF)

When UIs need one aggregated endpoint across services, use a dedicated BFF or API composition service with clear ownership rather than stuffing all composition into a global gateway.

~~~text
Mobile/Web Clients
        |
        v
     Gateway
       /   \
      v     v
   BFF-A   BFF-B
    / \      / \
Catalog Orders Payments Profile
~~~

This does not eliminate risks inside the BFF, yet it **isolates load and ownership** per client/use case. Changing a mobile screen no longer forces changes to shared global gateway filters.

### 6.2. Limit Synchronous Fan-Out at the Gateway

If one gateway call triggers 10 backends in parallel, latency tracks the slowest backend while multiplying downstream load by 10x. Combined with retries, request amplification escalates fast.

When fan-out is necessary:
- Enforce total deadlines and per-dependency timeouts.
- Cap concurrency.
- Separate required data from optional data.
- Provide valid fallbacks for optional parts.
- Expose partial results explicitly in the contract if business allows.
- Monitor downstream calls per incoming request.

## 7. Timeouts and Deadlines: Avoid Holding Requests Too Long

A request may traverse:

~~~text
Client -> Gateway -> BFF -> Orders -> Inventory
~~~

If each hop configures an independent 10-second timeout ignoring the caller's deadline, downstream work continues long after the user has given up.

Sound design includes:
- Appropriate connect timeouts.
- Response/idle timeouts.
- Total request deadlines.
- Propagating correlation IDs and deadlines where feasible.
- Per-hop budgets sized well within the total budget.
- Bounds on request-body processing and stream lifetimes.

Never apply a single timeout across all traffic types. Tiny catalog GETs, long-lived SSE streams, and file downloads behave completely differently.

### 7.1. Timeouts Do Not Prove Side Effects Failed

If the gateway times out after dispatching `POST /payments`, Payments may have committed. The gateway must never auto-replay the request with a fresh idempotency key. Side-effecting APIs require stable operation IDs and business-owned retry/status-lookup contracts.

The gateway can translate timeouts into standardized errors or undetermined states per contract, never inferring business rejection.

## 8. Retry Budgets: Prevent the Gateway from Multiplying Load

Retries help recover from brief glitches, yet fuel retry storms if unchecked.

Example:
- Client retries 3 times.
- Gateway retries 3 times.
- BFF retries 3 times.

One original request can trigger many backend attempts. When the backend is already overloaded, multiplied traffic prevents recovery.

### 8.1. Retry Design Rules

- Assign **one retry-owning layer** per operation type.
- Retry only operations/errors with safe semantics—specifically idempotent GETs or idempotency-protected POSTs.
- Use exponential backoff and jitter, with capped attempts.
- Honor total deadlines and retry budgets.
- Do not retry once client deadlines expire unless business logic requires completion.
- Respect `Retry-After` or backend hints where appropriate.
- Track retries per original request.
- Avoid simultaneous retries across routes that hit a shared overloaded dependency.

Circuit breakers stop calling failing upstreams to save load and fail fast. They do not replace idempotency or tell whether a prior command executed its side effect.

### 8.2. Hedged Requests

Some systems send read requests to multiple replicas concurrently to cut tail latency. However, hedging raises load and risks side effects on commands. Consider hedging only for safe read-only operations with strict deadlines, tight quotas, and measured evidence—never by default for order creation or payments.

## 9. Rate Limiting and Load Shedding

Rate limits stop one client/tenant or traffic burst from saturating shared resources.

Limiting dimensions:
- Trusted API key / user / tenant / IP.
- Route, HTTP method, or service group.
- RPS and bursts.
- Concurrent in-flight requests.
- Upload/download bytes.
- Operation cost (e.g., exports or heavy queries).
- Aggregate workload as the system nears capacity.

Illustrative policy table:

| API Group | Strategy |
| --- | --- |
| `GET` public catalog | RPS/burst limits, caching enabled |
| `POST /orders` | Concurrency caps and idempotency |
| `POST /payments` | Tight quotas, auth, no blind retries |
| `GET /reports/export` | Low concurrency, queued jobs |
| SSE / WebSocket | Connection caps and max lifetimes |
| Large file uploads | Byte quotas, concurrency and duration limits |

### 9.1. Local vs. Distributed Rate Limiters

**Local limiter:** Each gateway replica tracks quotas independently. Simple to run with few dependencies, yet distributed tenant requests across replicas can exceed cluster-wide budgets.

**Distributed limiter:** Uses a shared store/service to enforce cluster-consistent quotas. However, that shared store can itself become a bottleneck or SPOF.

Evaluate:
- How strictly accurate must quotas be?
- What happens when the shared limiter fails?
- Can local caching/quota leasing cut round trips?
- When quotas cannot be verified, **fail open** or **fail closed** by risk level?
- The distinction between resource-protection limits and security/financial limits.

For fraud-prevention or financial-limit APIs, never auto-switch to fail-open purely for availability. For low-sensitivity public endpoints, degraded local limiters may be acceptable if backed by other guardrails. Policies must be signed off by business and security owners.

### 9.2. Load Shedding Before Queues Grow Unbounded

Once a gateway exceeds capacity, accepting requests into unbounded queues spikes latency and memory, degrading every client. Options:
- Return 429 when callers breach quotas.
- Return 503 when overall system capacity is exhausted.
- Cap queue depths and in-flight requests.
- Prioritize critical paths with explicit fairness policies.
- Provide `Retry-After` when semantically valid.
- Isolate critical endpoints from batch exports and oversized payloads.

Failing fast, consistently, and recoverably is far healthier system-wide than cascading timeouts.

## 10. Bulkheads: One Slow Route Must Not Sink All Routes

Bulkheads partition resource budgets by traffic stream or dependency group. When one backend slows down, prevent it from exhausting connections, queues, or threads needed by healthy backends.

Example:

~~~text
                    API Gateway
                /       |        \
               v        v         v
         Orders pool Catalog pool Reports pool
            max A       max B       max C
               |          |           |
               v          v           v
            Orders      Catalog     Reporting
~~~

Isolatable resources:
- Per-upstream connection pools.
- Per-route concurrency caps.
- Queue bounds and connection-acquisition timeouts.
- Dedicated threads/executors for any blocking work.
- Memory buffers.
- Per-upstream circuit breakers and timeout policies.

This lets order APIs continue serving within their own budget even when Reporting lags or exports consume bandwidth. Size every pool against real load and underlying infra limits.

### 10.1. Avoid Unnecessary Shared State

A shared filter holding a global lock, a blocked event loop, or an undersized shared connection pool silently couples unrelated routes. Validate bulkheads with load tests: deliberately slow one upstream and measure latency on unrelated routes.

## 11. Caching: Intentional Offloading

Caching reduces backend calls:
- CDN caching for static/public assets.
- Gateway caching for semantically safe GETs.
- Client caching via `ETag`/`Cache-Control`.
- Application/service caching owned close to data.

Gateway caching also carries risks:
- Keys missing tenant/user context leak private data.
- Long TTLs serve stale business values.
- Shared cache stores introduce new runtime dependencies.
- Mass cache misses after deploys/expiries trigger traffic spikes.
- Cache stampedes occur when many callers rebuild the same key simultaneously.
- State-changing commands cannot simply be cached.

Define cache keys using all relevant public parameters, access permissions, and variations; enforce contracted TTLs/invalidations and bypass caches for sensitive data where required.

### 11.1. Caching Does Not Replace Scaling

If 90% of GETs hit cache yet the 10% misses overwhelm an already-saturated backend, cold caches will stall the gateway. Capacity plans must test warm caches, cold caches, cache-store outages, and bulk invalidations.

## 12. Controlling Large Requests/Responses and Streaming

Gateways may proxy files, large JSON payloads, SSE, WebSockets, and gRPC—each with distinct hazards:

- File uploads: cap body bytes, multipart size, timeouts, and concurrency.
- Large downloads: avoid buffering entire files on the heap.
- SSE/WebSockets: long-lived sockets need connection limits and idle policies.
- gRPC streaming: manage flow control, message size, deadlines, and max concurrent streams.
- Large JSON: avoid full parse/reserialization just to inspect one small field.
- Compression: bound CPU cost and decompressed size when the gateway inspects bodies.

Even non-blocking gateways run out of memory if filters buffer full request bodies.

### 12.1. Avoid Routing Massive Files Through the Gateway When Unneeded

A better pattern:
1. Client requests an upload/download intent through the gateway.
2. Business service authenticates, checks permissions, and issues a short-lived signed URL.
3. Client transfers directly to/from object storage.
4. Service verifies upload completion, checksums, quotas, and state.

This keeps bandwidth and long socket holds off the gateway, provided signed URLs, permissions, expirations, and audits are securely engineered.

## 13. Authentication and Dependencies That Easily Turn Gateways into SPOFs

Gateways frequently verify JWTs or call identity providers. If every request makes a remote call to an identity service and that service slows down, the whole gateway stalls.

Mitigations matched to security posture:
- Verify digitally signed JWTs locally using securely distributed public keys.
- Cache JWKS/public keys with explicit TTLs, rotation, and fallback rules.
- Use bounded connection pools/timeouts when token introspection is required.
- Isolate authentication resources from unrelated routes where feasible.
- Monitor auth errors, key refresh failures, and identity-provider latency.

**Never bypass signature or permission checks just to dodge an outage.** Failing closed when tokens cannot be verified is a valid security stance even if availability drops. Improve IdP HA or key distribution instead of disabling protection.

### 13.1. Gateway Authentication Does Not Replace Business Authorization

Gateways check tokens and coarse permissions, yet resource-owning services must still enforce owner/tenant and state-based authorization. Never let a gateway outage expose unprotected internal services directly.

### 13.2. External Dependencies Must Have Failure Policies

Dependencies such as Redis, service discovery, config servers, JWKS, audit collectors, or trace collectors need clear answers:

- If it stalls for 5 seconds, do requests stall for 5 seconds?
- If it goes down, can the gateway still route?
- Can last-known-good configs be cached safely?
- Which data must never be served stale for security reasons?
- Are retry caps and circuit breakers active?
- Do alerts and recovery runbooks exist?

Never block API responses on synchronous log/trace shipping unless explicitly required for business/compliance reasons.

## 14. Deploying Gateways in Kubernetes: Illustrative Example

Deployments can use multiple replicas spread across zones/nodes. Abbreviated YAML example:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api-gateway
spec:
  replicas: 3
  selector:
    matchLabels:
      app: api-gateway
  template:
    metadata:
      labels:
        app: api-gateway
    spec:
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: api-gateway
      containers:
        - name: gateway
          image: example.invalid/api-gateway:v1
          ports:
            - containerPort: 8080
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              memory: 512Mi
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: 8080
            periodSeconds: 10
~~~

This is a **structural example for study**, not a ready-to-use production manifest. Health paths assume Spring Boot Actuator; the image is a placeholder. Check:
- Does the cluster actually span multiple zones and nodes?
- With `ScheduleAnyway`, Kubernetes **prefers** spreading but does not strictly enforce it in all cases.
- If strict spreading (`DoNotSchedule`) is used, understand what happens if capacity runs short and pods stay unscheduled.
- Add `PodDisruptionBudget`, rolling updates, autoscaling, security contexts, and graceful shutdown.
- Size resource requests/limits from real workload measurements.
- Ensure readiness/liveness probe the right health signals without coupling to every backend.

### 14.1. PodDisruptionBudget and Rollouts

A PDB caps simultaneous pod interruptions during Kubernetes-managed **voluntary disruptions**. It does not prevent crashes, node losses, or full zone outages.

Rolling updates need:
- Sufficient minimum replicas.
- Tuned `maxUnavailable`/`maxSurge`.
- Accurate readiness probes accounting for startup time.
- Graceful termination/draining for in-flight requests.
- Rollback procedures when error rates spike.

Never cite a PDB as proof the system survives an Availability Zone outage—test that independently.

### 14.2. HPA and Metrics

HPAs can scale on CPU or custom metrics where supported. CPU alone misses network saturation, long-lived connection counts, and pending queues. Measure and pick appropriate scaling signals, preventing rapid flapping on brief spikes.

Running three replicas each at 95% steady utilization leaves minimal fault headroom. Align scaling policies with SLOs and instance/zone-loss tolerance.

## 15. Safe Route Configuration and Rollouts

A single bad route configuration pushed cluster-wide can break the whole gateway. Examples:
- Catch-all route shadowing specific routes.
- `RewritePath` turning all requests into 404.
- New global filter throwing exceptions.
- Misconfigured token validation failing all requests with 401.
- Expired certificates or secrets.
- Overly tight timeouts or rate limits.
- Config server serving incomplete or version-incompatible files.

Safeguards:
1. Version-control configs and enforce peer review.
2. Validate schemas and detect route conflicts before rollout.
3. Run synthetic request tests against critical endpoints.
4. Canary rollouts on a small traffic slice where supported.
5. Compare 4xx/5xx rates, p95/p99, and throughput between old and new versions.
6. Auto-halt or roll back when thresholds breach.
7. Retain last-known-good configs where safe and appropriate.
8. Rotate TLS certificates/keys well before expiration.

### 15.1. Blue-Green, Canary, and Backward Compatibility

A gateway often serves multiple API/client versions concurrently. New gateway releases must remain compatible with running backends, and new backends must stay compatible with older gateways during rolling updates.

When changing headers, paths, auth, or request transforms, test all mixed-version combinations across rollout skew windows so independent deployments stay intact.

### 15.2. A Control Plane Outage Should Not Immediately Stop the Data Plane

In gateways with a separate control plane pushing routes/policies, verify:
- Can the data plane keep routing using its last received config if the control plane goes down temporarily?
- Is that cached config fresh and safe enough?
- How do secret/certificate rotations behave while the control plane is unreachable?
- When the control plane recovers, do all replicas converge on the same version?

Letting the data plane continue with a verified config reduces SPOF risks, though security-critical policies may still dictate failing closed in specific scenarios. Balance via risk models rather than blindly failing open.

## 16. Multi-Region and Disaster Recovery

Multiple replicas inside one region do not survive a regional outage. High availability targets may demand multi-region deployments:

~~~text
                  Global traffic routing
                      /            \
                     v              v
                 Region A        Region B
                 LB + Gateways   LB + Gateways
                    |                |
                 Services A       Services B
~~~

Key decisions:
- RTO (recovery time objective) and RPO (acceptable data loss).
- Active-active vs. active-passive at the region tier.
- How fast DNS/global load balancers and health routing shift traffic.
- Whether TLS certificates, secrets, and configs sync safely across regions.
- Whether services and databases are ready in the standby region.
- Whether sessions/tokens work across regions.
- Whether data residency laws restrict cross-region processing.
- If Region B has gateways yet Payments exists only in Region A, can failover actually serve checkout?

**Multi-region gateways alone do not deliver end-to-end availability if critical dependencies live in only one region.** Evaluate availability across the entire business path.

### 16.1. DNS Failover Has Latency

DNS TTLs, resolver caching, and persistent open connections can slow traffic shifts more than expected. Never promise "instant" regional failover without real testing. Global load balancing with health-based routing often handles failover more predictably than plain DNS.

## 17. Graceful Degradation and Isolating Failing Services

A gateway cannot heal an unhealthy backend, yet it can **contain impact away from other routes**.

Examples:
- Catalog failing: order APIs backed by verified data may continue operating per policy.
- Reporting slow: cap route concurrency so Orders stays uncongested.
- Recommendation service failing: BFF drops optional suggestions per API contract.
- Payments outcome unknown: checkout preserves `PENDING`/`UNKNOWN` status safely instead of claiming success.

Principles:
- Use fallbacks only when semantically valid and data access is authorized.
- Never let one route exhaust connections/queues of other routes.
- Standardize error envelopes while preserving business error codes.
- Curb retries during widespread upstream outages to aid recovery.
- Keep read-only or low-dependency flows running if business permits.
- Never drop authentication/authorization just to keep returning 200.

Graceful degradation must be co-designed across gateways, BFFs, and domain services; the gateway cannot make every fallback call alone.

## 18. Observability: Finding the Real Bottleneck

Key metric categories:

| Category | Examples |
| --- | --- |
| Traffic | RPS, concurrent requests, new connections/s |
| Latency | p50/p95/p99 gateway latency, upstream latency, queue wait |
| Errors | 4xx/5xx by route and cause, 502/503/504 |
| Resource | CPU, memory, GC, event-loop delay, thread usage |
| Network | Throughput bytes/s, retransmits, TLS handshake time |
| Pool | Active/idle upstream connections, pending acquisition waits |
| Protection | 429s, rate-limit decisions, circuit breaker state, retries |
| Availability | Ready replicas, unhealthy LB targets, zone distribution |
| Streaming | Active long-lived streams, buffered bytes, write stalls |
| Dependencies | Auth/JWKS, Redis, config server, DNS latency/error rates |
| Deployments | Config version, canary error-rate delta, rollback events |

Tag metrics by service, route template, upstream, region/zone, and status class. Avoid raw paths containing user IDs or order IDs as metric labels to prevent cardinality explosions.

### 18.1. Separating Gateway Latency from Backend Latency

If a request takes 900 ms:
- Gateway overhead: 20 ms?
- Waiting for a connection: 300 ms?
- Backend processing: 550 ms?
- Network transit: 30 ms?

Total latency alone hides where to optimize. Distributed tracing plus upstream timing and queue-wait metrics pinpoint the bottleneck.

### 18.2. SLIs and SLOs

Targets can track:
- Success rate of valid requests on critical routes.
- p95/p99 latency across the gateway and end-to-end paths.
- Rate of gateway-originated 5xx errors.
- Route availability after losing one instance/zone.
- Time to detect and recover from faults.
- Error budgets governing rollout/change velocity.

Separate gateway faults from valid business rejections (e.g., 409 because an order cannot be cancelled). Never lump all 4xx responses into outages.

### 18.3. Synthetic Monitoring

Send periodic probes along real client paths: DNS → LB → Gateway → representative route. Synthetic checks catch expired certs, bad route configs, and broken LBs before CPU dashboards ever react.

Keep probes lightweight without triggering business side effects or heavy load. Secure synthetic identities and credentials on protected routes.

## 19. Load and Failure Testing Across Tiers

Never benchmark a gateway solely on a Hello World endpoint. Tests must reflect:
- Realistic request/response sizes.
- TLS and authentication.
- Realistic endpoint mix (Catalog, Orders, Payments, Exports).
- Burst and sustained traffic.
- Long-lived connections/streams.
- Slow clients and slow upstreams.
- Real client retry/backoff behavior.
- Replica counts, autoscaling, and LB topology.

### 19.1. Load Test Scenarios

1. **Baseline:** ramp RPS until latency SLOs begin breaching.
2. **Burst:** sharp multi-second spikes; watch queues and load shedding.
3. **Large bodies:** large uploads/downloads checking memory buffers.
4. **Slow upstream:** slow down one route; measure impact on unrelated routes.
5. **Retry storm:** upstream returns 503; verify gateway/clients do not amplify traffic unboundedly.
6. **Long-lived streams:** many concurrent SSE/WebSocket/gRPC connections.
7. **Cold cache:** reduce cache hits to verify backend endurance.
8. **Uneven load balancing:** some replicas receiving far more connections than others.

### 19.2. Failure Injection Scenarios

| Simulated Fault | Expected Outcome |
| --- | --- |
| Kill one gateway pod | LB drops unhealthy target; remaining pods handle load |
| Rolling restarts/updates | Graceful drain without major traffic drops |
| Node loss | Replicas on surviving nodes keep serving |
| Zone loss | Service continues within committed HA bounds if infra supports it |
| Redis rate limiter timeout | Configured fail mode activates cleanly |
| Slow Identity/JWKS endpoint | Event loop never blocks indefinitely; security intact |
| Config server down | Data plane follows designed resilience policy |
| One upstream returning 5xx | Circuit/bulkhead shields unrelated routes |
| High gateway CPU/memory | Scales or sheds load rather than queuing unboundedly |
| Invalid/expired certificate | Early alerts and rotation/rollback process work |
| Client drops stream mid-way | Resources clean up with no leaked sockets |
| DNS / global LB failover | Traffic shifts within tested RTO |

Record **actual impact**, recovery time, error rates, affected data, and config lessons after every test. Never mark a test passed merely because three replicas were configured.

## 20. Playbook When the Gateway Becomes a Bottleneck

When gateway p99 rises or 502/503s spike, troubleshoot with data:

1. **Scope the incident:** all routes or one route? One region or global?
2. **Locate where time is spent:** event loop, queue, TLS, connection acquisition, upstream, or auth?
3. **Inspect saturation thresholds:** in-flight counts, CPU, memory, file descriptors, network, pools, buffered bytes.
4. **Separate cause from symptom:** slow backends fill gateway queues; blindly adding gateway replicas won't fix a slow DB.
5. **Shed load safely:** tighten rate limits, shed load, disable non-essential exports, curb retries.
6. **Restore capacity:** scale out only if the gateway is the bottleneck and upstreams can absorb traffic.
7. **Isolate failing routes:** apply per-dependency bulkheads or circuit breakers.
8. **Audit recent changes:** routes, filters, timeouts, certs, pools, rate limits.
9. **Verify post-mitigation:** success rates, latency, connections, retries, and error budgets.
10. **Capture follow-ups:** capacity headroom, alerts, runbooks, and regression tests.

Avoid blindly restarting the whole gateway fleet before identifying root cause; mass restarts drop connections, flush caches cold, and slam remaining instances.

## 21. Common Design Mistakes

### "Putting a gateway in front of services gives us HA"

False. A single gateway instance is an obvious SPOF. Multiple instances still fail if co-located on one node/zone, sharing critical dependencies, or sharing broken configs.

### "With three pods, we can't go down"

Correlated failures wipe out all three pods at once: bad secrets, broken route configs, shared dependency outages, or traffic-triggered memory leaks. Separate failure domains and test them.

### "Gateway CPU is low, so it can't be bottlenecked"

Exhausted connection pools, blocked event loops, network quotas, deep queues, and slow auth providers all bottleneck gateways at low CPU.

### "More retries are always better"

Retries worsen overload on struggling downstreams. Use retry budgets, idempotency, backoff, and never stack retries across tiers.

### "Circuit breakers guarantee requests succeed"

Circuit breakers fail fast and spare failing upstreams; they do not heal backends or tell whether an already-sent request committed side effects.

### "Global filters can hold all business rules"

Embedding pricing, ordering, and payment logic in the gateway expands coupling and blast radius. Keep domain rules in owning services; use purposeful BFF/application composition when needed.

### "The gateway can cache every GET response"

False for sensitive data, per-user state, or authorization-dependent GETs. Keys and policies must respect tenant/user identity and freshness.

### "If the Redis limiter goes down, disable all rate limiting"

Can cause overload or security violations. Fail-open vs. fail-closed depends on endpoint sensitivity and threat models.

### "Raising timeouts fixes all 504s"

If backends or pools are saturated, longer timeouts tie up connections longer and grow queues. Fix the underlying slowdown and bound resources.

### "Liveness probes must check every downstream"

One broken downstream can trigger mass gateway restarts. Keep readiness, liveness, and dependency health distinct.

### "If one gateway instance dies, the LB safely retries POSTs"

Unsafe assumption. POSTs may have committed side effects, demanding idempotency and business-level status recovery.

### "Multi-region gateways keep checkout running without interruption"

If Payments, Inventory, or core data exist only in the failed region, multi-region gateways alone do not provide end-to-end availability.

## 22. Sample Architecture Decision Record

~~~text
Title:
  Deploy active-active API Gateway distributed across multiple zones.

Context:
  The gateway serves all HTTP APIs for web and mobile clients.
  Peak-hour traffic is rising; a single-instance failure can disrupt the platform.

Decision:
  - Run at least three replicas spread across appropriate nodes/zones.
  - Keep the gateway stateless with versioned route configs and canary rollouts.
  - Configure the Load Balancer with readiness probes and connection draining.
  - Enforce route-level concurrency limits, upstream pool limits, and timeouts.
  - Enforce per-tenant/route rate limits with explicit policies when the limiter store fails.
  - Keep business orchestration out of global gateway filters.
  - Run observability and synthetic monitoring through the real public entry path.

Trade-offs:
  - Higher runtime and monitoring overhead than a single instance.
  - Distributed rate limiting and route config management add complexity.
  - Requires spare capacity headroom to survive losing a zone.
  - Gateway HA does not replace HA for auth, DNS, LBs, and backends.

Evidence / Revisit:
  - Track p99, 5xx, RPS, active connections, and zone health.
  - Test instance loss, zone loss, and dependency outages.
  - Revisit when traffic, routes, or workload profiles shift significantly.
~~~

This sample illustrates how to record architectural reasoning; do not treat its replica counts or fail modes as universal mandates.

## 23. Practical Checklist

Before promoting a gateway to production or raising fault-tolerance guarantees:

- [ ] Complete architecture diagram exists: client → DNS/LB → gateway → services?
- [ ] All synchronous dependencies on the critical path are identified?
- [ ] More than one instance runs across failure domains aligned with HA goals?
- [ ] Load Balancer routes via readiness probes and supports graceful draining?
- [ ] Liveness does not unconditionally depend on all downstreams?
- [ ] Gateway holds no unshared local state that breaks failover?
- [ ] Routes, configs, secrets, and certificates are versioned, validated, and rollback-ready?
- [ ] Replica counts and headroom cover load when losing an instance or zone?
- [ ] Autoscaling keys off real bottleneck signals without scaling down too fast?
- [ ] Connection pools, pending queues, and concurrency are bounded per route/upstream?
- [ ] Timeouts/deadlines are appropriate and retry budgets are coordinated?
- [ ] Circuit breakers, bulkheads, and load shedding are applied where needed?
- [ ] Quotas cover tenants, bytes, and long-lived connections?
- [ ] Shared Redis/config/JWKS/DNS have HA and explicit failure policies?
- [ ] Complex domain logic is excluded from global gateway filters?
- [ ] Large-payload buffering is avoided and streaming works safely?
- [ ] Authentication/authorization are never bypassed when dependencies fail?
- [ ] p95/p99, 5xx, pool/queue, retry, saturation, and synthetic monitoring are active?
- [ ] Pod kills, node/zone losses, slow upstreams, Redis outages, and bad configs have been tested?
- [ ] Runbooks and owners exist for gateway outages and failed rollouts?

## 24. Scenario Exercises

### Exercise 1 — Three Gateway Replicas on One Node

Three gateway pods all run on one worker node. When that node dies, the API goes completely offline even though all services remain healthy.

**Question:** Why wasn't replica count enough? How do you fix it?

**Hint:** Use node/zone anti-affinity or topology spread constraints, ensure capacity on other nodes, and test real failover. Replicas protect against single-instance failures only when failure domains are genuinely separated.

### Exercise 2 — Low CPU, High p99

Gateway CPU sits at 30%, yet p99 latency climbs to several seconds and pending connection queues grow. Orders service CPU is also low.

**Question:** What should you measure before adding replicas?

**Hint:** Upstream connection pools, connection acquisition time, event-loop delay, pending queues, network throughput, and timeout settings. An undersized `maxConnections` pool stalls traffic at low CPU.

### Exercise 3 — Identity Provider Timeouts

Every gateway request calls a remote token introspection API. When the identity provider slows down, latency spikes across every route.

**Question:** What improvements are possible?

**Hint:** Evaluate offline token validation using securely distributed public keys, bounded introspection pools/timeouts, JWKS caching/rotation, and IdP HA. Never disable authentication to preserve uptime.

### Exercise 4 — Reporting Slows Down Orders

A heavy report creates many streaming connections. Soon `POST /orders` begins returning 503 even though the Orders backend has spare resources.

**Question:** Where should protection be added?

**Hint:** Per-route connection/concurrency budgets, byte quotas, backpressure, async export jobs, and bulkheads. Monitor network and pool utilization by route.

### Exercise 5 — Retry Storm

Client, gateway, and BFF all retry `POST /payments` on response timeouts.

**Question:** What are the risks and remediation plan?

**Hint:** Retry amplification and duplicate side effects. Enforce a stable idempotency key in Payments, a single retry owner, status polling, retry budgets, backoff, and overall deadlines.

### Exercise 6 — Readiness Coupled to Catalog

Gateway readiness pings Catalog. A Catalog outage marks every gateway pod `NotReady`, cutting off access to the Payments API too.

**Question:** Why did a localized outage become system-wide?

**Hint:** Readiness checked a non-universal downstream dependency. Decouple gateway readiness from downstream health and enforce route-level protections instead.

### Exercise 7 — Faulty Config Rollout

A new global filter triggers 401 on every route. Despite multiple replicas, all instances receive the bad config simultaneously.

**Question:** Why didn't multiple replicas save availability?

**Hint:** Correlated failure via config propagation. Use versioning, synthetic validation, canary/blue-green config rollouts, rollout gates, and fast rollbacks.

### Exercise 8 — Full Region Outage

The gateway runs multi-region, while Inventory exists only in Region A. Region A fails, traffic shifts to Region B, and checkout still fails.

**Question:** How would you change the architecture?

**Hint:** Trace the end-to-end business path and RTO/RPO targets. Design data/service failover consistent with consistency, regional constraints, and compliance—do not replicate only the gateway.

## 25. Conclusion

An API Gateway provides a unified entry point while concentrating traffic and dependencies in one spot. To keep it from becoming a **bottleneck**, measure and bound connections, queues, event loops, payload sizes, retries, concurrency, and capacity. To keep it from becoming a **single point of failure**, deploy multiple instances across separated failure domains with accurate Load Balancing/health checks, shareable state, safe rollouts, and failure plans for auth, DNS, config, certificates, and rate-limit stores.

All safeguards must work together: **replicas without headroom still overload when one fails; autoscaling without load shedding can lose to sudden bursts; circuit breakers without idempotency cannot resolve uncertain side effects; multi-region gateways without ready backends still fail end-to-end availability**.

The foremost principle: **A gateway should be a replaceable, scalable, and recoverable access-and-protection layer—never the sole keeper of business rules or an unbacked single dependency.**

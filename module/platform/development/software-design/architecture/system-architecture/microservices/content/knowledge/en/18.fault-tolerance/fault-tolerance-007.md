# Rate Limiting, Admission Control, and Deliberate Load Shedding

**Topic:** Fault tolerance in system architecture and microservices.

A service may run smoothly at 100 requests/second yet collapse at 300 requests/second, even when every individual request is valid. Under overload, queues lengthen, response times climb, and connections and worker threads are held longer; expired requests trigger retries, pushing extra load onto an already weakened system. Therefore, fault tolerance is not only about recovering after an outage—it is also about **making controlled decisions on what work to accept, what must wait, and what to reject early**.

This lesson covers three complementary mechanisms: **rate limiting** (capping request rate), **admission control** (gating work intake based on current capacity), and **load shedding** (deliberately dropping load when the system is under pressure). The ultimate goal is to give accepted work a chance to finish on time, protect shared resources, and prevent cascading overload across services.

## 1. Mental Model: Incoming Demand Does Not Equal Processing Capacity

Picture the call chain in an ordering system:

~~~mermaid
flowchart LR
    U[Client] --> G[API Gateway]
    G --> O[Order Service]
    O --> I[Inventory Service]
    O --> P[Payment Service]
    I --> D[(Database)]
    P --> X[Payment Provider]
~~~

During peak hours, the gateway might receive 2,000 requests/second, while the payment service or database can sustain only a fraction of that at acceptable latency. If the gateway keeps forwarding every request, backend services queue up; a slow service also ties up resources in its callers, creating a cascading effect.

A simple model:

- **Offered load:** the volume of work trying to enter the system, measured in requests/second, tasks/second, or resource cost.
- **Admitted load:** the portion of work the system actually permits to start executing.
- **Sustainable capacity:** the load a service can sustain while latency, error rates, and resource usage stay within targets.
- **Rejected/shed load:** work intentionally turned away or dropped to keep the system stable.

No policy can force every request to succeed instantaneously. When resources are scarce, rejecting a portion of requests early is usually far better than admitting everything and letting most requests expire.

## 2. Distinguishing the Three Mechanisms

| Mechanism | Decision Question | Primary Signals | Typical Behavior |
|---|---|---|---|
| **Rate limiting** | How much work may this caller send over a time interval? | Quotas, request rate, remaining tokens | Rejects excess above limit, typically HTTP 429 |
| **Admission control** | Does the system have room to start new work right now? | In-flight count, slots, queue state, time budget | Accepts, queues within bounds, or rejects |
| **Load shedding** | Under overload, which work should be dropped to protect critical flows? | Saturation, queue age, latency, priority, resource cost | Drops low-priority work or rejects early, typically HTTP 503 |

**Example:** Tenant A has a quota of 20 requests/second. Even if the tenant is only sending 5 requests/second, the service's 64 execution slots may already be full from other tenants, so admission control still rejects new requests. When the database nears saturation, load shedding can temporarily drop product recommendations while keeping payment flows running. Meeting a quota therefore never guarantees admission.

These three layers solve three distinct problems: **fairness and usage budgets**, **current intake capacity**, and **service survival when demand exceeds capacity**.

## 3. Why Are Unbounded Queues Dangerous?

Let the average arrival rate be `lambda` and the average completion rate be `mu`. In a basic queueing model, as `lambda` approaches `mu`, wait times rise steeply; if `lambda` stays above `mu`, queued work grows continuously until memory, connections, threads, or time budgets run out.

Little's Law in a steady-state system:

**L = lambda × W**

Where `L` is the average number of items in the system, `lambda` is the average completion throughput, and `W` is the average time spent in the system. If a service completes 120 requests/second with an average time in system of 0.2 seconds, roughly 24 requests are concurrent. This figure helps gauge scale, yet **is not automatically the optimal concurrency limit**: processing-time distributions, DB limits, intra-request parallelism, and load skew across instances all matter.

Long queues also produce **expired work**: clients cancel or time out, yet the server processes the request anyway. Bound queue length, check deadlines before starting expensive work, and cancel processing when safe.

Principle: **queueing only helps when expected wait time remains within the response budget and processing throughput can catch up**.

## 4. Rate Limiting: Controlling Request Cadence and Usage Rights

### 4.1. Choosing the Scope of a Limit

A limit can be keyed by IP, user, API key, tenant, endpoint, operation type, or downstream system. Pick the key that matches the real goal:

- **IP:** curbs unauthenticated bursts, though many users may share NAT; never blindly trust client-supplied IP headers.
- **User/API key:** restricts abuse per identity, though one person may hold multiple keys.
- **Tenant:** ensures customer A cannot consume capacity belonging to customer B.
- **Route or operation:** writes, report exports, and heavy queries need different policies.
- **Downstream shared resource:** aggregate cost on a DB or external API may need a shared cap even if individual routes are under quota.

A cache lookup and a 30-second report export have vastly different costs. For expensive resources, use **weighted rate limiting**: each operation consumes tokens proportional to its estimated cost instead of assuming every request costs one token.

### 4.2. Common Algorithms

| Algorithm | Idea | Advantages | Limitations |
|---|---|---|---|
| Fixed window counter | Counts requests in fixed time buckets | Cheap, simple to implement | Can allow two large bursts straddling a window boundary |
| Sliding window log | Stores timestamps of recent requests | Accurate across sliding windows | High memory and operation cost at high volume |
| Sliding window counter | Approximates a sliding window via counters | Balances cost and smoothness | Slight interpolation approximation error |
| Token bucket | Tokens refill at rate `r`; each request takes tokens | Permits bounded short bursts | Requires choosing an appropriate burst capacity |
| Leaky bucket / pacer | Dispatches work at a relatively steady rate | Protects resources intolerant of bursts | Can add wait latency if maintaining a queue |

**Token bucket** is often well suited for APIs with short traffic spikes. Let `r` be the refill rate per second and `B` the maximum bucket capacity. After elapsed time `delta`, available tokens are:

**tokens = min(B, tokens + r × delta)**

A request of cost `c` is allowed if `tokens >= c`; when allowed, subtract `c`. If insufficient, deny and optionally estimate refill wait time. A **10 tokens/second, 20-token bucket** setting permits a burst of up to 20 requests when full, while sustaining an average of ~10 requests/second over time at one token per request.

Pseudocode for a rate-limit key:

~~~text
allow(key, now, cost):
    state = load_atomically(key)
    elapsed = max(0, now - state.last_refill)
    available = min(capacity, state.tokens + elapsed * refill_rate)

    if available >= cost:
        save_atomically(key, tokens=available-cost, last_refill=now)
        return ALLOW

    save_atomically(key, tokens=available, last_refill=now)
    return DENY(retry_after=(cost-available)/refill_rate)
~~~

Across multiple instances, the read-compute-write cycle **must be atomic** so two instances do not spend the same token. With Redis, use atomic operations/scripts and a consistent clock source. Manage TTLs, hot keys, clock skew, and backing-store failures. When the limit store fails, choose **fail-open** or **fail-closed** based on risk: expensive or sensitive endpoints usually require stricter handling; emergency local fallback limits with a documented degradation policy can be used.

### 4.3. Local Limits vs. Global Limits

If each instance locally permits 100 requests/second, a 5-instance cluster permits roughly 500 requests/second; autoscaling changes the aggregate cap. For cluster-wide quotas, use a shared counter, per-instance quota allocation, or controlled synchronization. State your **consistency requirement**: does the system prioritize strict quota accuracy, low latency, or availability when the coordinator fails? No single choice fits every API.

Gateway rate limits shed load early, yet internal services may still need their own limits for shared resources or internal traffic bypassing the gateway.

## 5. Admission Control: Admitting Work Only While Execution Budget Exists

Unlike time-window-based rate limiting, admission control inspects **capacity at the moment of intake**. Its core mechanism is capping concurrent in-flight requests, known as a **concurrency limit**.

For instance, Order Service runs 4 instances. Each allows up to 8 concurrent DB-backed requests; the nominal total is 32. This is only a starting point: the DB may serve other services, workloads vary, and DB connections do not map 1:1 to requests. Measure real capacity via load testing and latency monitoring.

An admission controller typically performs:

1. Cheap authentication and request validation; block malformed or abusive traffic early.
2. Check quotas appropriate to the caller's identity and request type.
3. Estimate or assign work cost and verify enough deadline remains.
4. Acquire a **permit/slot** for the bottleneck resource; if unavailable, wait in a **bounded** queue only while enough time remains.
5. Execute with downstream timeouts and **release the permit on every exit path**: success, error, cancellation, or timeout.

Minimal synchronous Spring MVC example:

~~~java
@RestController
@RequestMapping("/reports")
final class ReportController {
    private final Semaphore permits = new Semaphore(32);
    private final ReportService reportService;

    ReportController(ReportService reportService) {
        this.reportService = reportService;
    }

    @GetMapping("/{id}")
    ResponseEntity<?> get(@PathVariable String id) {
        if (!permits.tryAcquire()) {
            return ResponseEntity.status(503)
                .header(HttpHeaders.RETRY_AFTER, "1")
                .body(Map.of("code", "OVERLOADED"));
        }

        try {
            return ResponseEntity.ok(reportService.find(id));
        } finally {
            permits.release();
        }
    }
}
~~~

This example shows rejecting **before doing expensive work** and releasing the permit in `finally`. It only caps **within a single JVM** for synchronous execution. With WebFlux, `CompletableFuture`, or asynchronous processing, hold the permit until work genuinely finishes or cancels—never release it as soon as the publisher/future is returned. In practice, filters, middleware, or concurrency-limiting libraries are preferable to repeating this logic in every controller.

### 5.1. Static vs. Adaptive Limits

- **Static:** set slot counts from measured throughput, p95/p99, CPU, DB pools, and memory budgets. Predictable and simple to operate, though slower to react if a downstream degrades unexpectedly.
- **Adaptive:** raise slots while the system stays stable and shrink them when latency, queue waits, or errors exceed thresholds. Additive increase / multiplicative decrease (AIMD) algorithms are one option; guard against oscillation on noisy signals.
- **Per work class:** partition slots across interactive requests, batch requests, and critical writes. Idle capacity can be borrowed, provided reserved headroom for high-priority work is protected.

Concurrency limiting protects **in-flight** work, whereas rate limiting caps **arrival** rate. Services often need both when long and short requests produce different overload patterns.

## 6. Load Shedding: Dropping Excess Load to Keep Critical Work Alive

Load shedding activates when signals indicate the system is approaching or exceeding capacity—even if no individual caller breached a personal quota. Rather than letting every request slow down and time out, the system rejects selected work early by policy.

### 6.1. Signals to Start Shedding

- Active requests and permit wait times reach thresholds.
- Queue depth or **oldest item age** in the queue exceeds budget.
- Connection pools, worker pools, memory, or CPU near saturation; pick signals tied to the actual bottleneck resource.
- Downstream latency and timeout rates climb, indicating extra requests will only increase pressure.
- Predicted completion already exceeds the request's remaining deadline, even if the queue is not yet long.

Watching CPU alone is insufficient: an I/O-bound service can stall on a DB for seconds at low CPU. Relying solely on p99 is also lagging because it reports problems already underway. Combine leading signals (queues, in-flight, pool utilization) with outcome signals (latency, errors).

### 6.2. Choosing Which Work to Shed

**Prioritize by business value.** Example:

| Tier | Workload | Behavior Under Overload |
|---|---|---|
| High | Payment confirmation, mandatory steps to complete orders | Reserve capacity upfront; fail fast clearly if truly out of capacity |
| Medium | Viewing cart, order status checks, standard lookups | Cap concurrency; serve cached/stale data if semantics permit |
| Low | Product recommendations, heavy dashboards, non-urgent syncs | Skip optional steps, defer, or return simplified responses |

Priority classification must rely on **server-side identity and rules**. Never blindly honor a client-supplied "critical" header to bypass limits. Reserved capacity for critical flows is also finite.

Common strategies:

- **Early rejection:** reject before acquiring DB connections or starting expensive work.
- **Priority shedding:** drop low-priority tiers first to preserve capacity for core requests.
- **Brownout / feature degradation:** skip optional steps like recommendations or enrichment while keeping core features intact.
- **Deadline-aware shedding:** skip tasks whose estimated completion already misses the remaining deadline.
- **Cost-aware shedding:** favor cheaper tasks when aligned with business commitments.
- **Probabilistic shedding:** gradually reduce admission probability as saturation rises, paired with fairness safeguards so critical work is not dropped randomly.

**Never silently drop committed work.** For writes, payments, or ACKed messages, uphold the processing contract: either complete it, persist it to a durable queue with recovery, or return an explicit failure before confirming receipt. Use HTTP 202 only when work has **actually been durably accepted under an async contract**, such as persisted to a durable queue.

## 7. Coordinating Across the Microservices Chain

A sensible request-handling flow inside a service:

~~~text
Incoming request
    |
    +-- Early-limit unauthenticated / anomalous traffic
    |
    +-- Authenticate, identify tenant and work class
    |
    +-- Rate limit by quota and cost                 -> over quota: 429
    |
    +-- Check deadline + priority policy
    |
    +-- Load-shedding policy on saturation signals   -> shed load: 503
    |
    +-- Admission control: request slot / bounded queue -> no slots: 503
    |
    +-- Execute with timeouts, retry budget, circuit breaker
    |
    +-- Release resources and record metrics
~~~

Exact ordering varies by service: unauthenticated traffic must be gated before costly processing; per-tenant operations need proper classification; load-shedding policies can integrate directly into the admission controller to reserve slots by priority. The essential rule is **making the decision as early as possible ahead of the bottleneck resource**.

Each layer protects a different bottleneck:

- **Edge/Gateway:** client burst caps, identity quotas, public route protection.
- **Service:** in-flight limits, endpoint priorities, deadlines, queues.
- **Downstream client:** per-target connections/concurrency, timeouts, and circuit breakers.
- **Worker/queue consumer:** prefetch limits, concurrent job caps, DB or external API call rates.

Do not set a single global limit and assume every backend resource is safe. Even at a constant 100 RPS, a rising share of heavy queries can saturate the DB.

## 8. Explicit Rejection Protocol with Clients

| Situation | Appropriate HTTP Response | Meaning |
|---|---|---|
| Exceeded published user/tenant quota | **429 Too Many Requests** | Client is sending faster than its allowed budget |
| Service temporarily lacks capacity or intentionally sheds overload | **503 Service Unavailable** | Service cannot accept more work right now |
| Valid request durably queued for background execution | **202 Accepted** | Accepted for async processing per API contract |
| Rejected due to auth or permissions | **401/403** | Identity/permission issue; never disguise as overload |

Include a **`Retry-After`** header when a reasonable wait estimate exists, as seconds or standard HTTP-date. For rate limiting, quota and reset headers help clients pace themselves, provided they match the API contract. Do not promise an exact retry timestamp when load depends on volatile factors.

Responses should include a machine-readable error code, e.g.:

~~~json
{
  "code": "CAPACITY_EXCEEDED",
  "message": "Service is temporarily overloaded",
  "retryable": true
}
~~~

Clients need to distinguish **quota-limited** from **temporarily overloaded** to decide whether to back off, notify users, or reduce call frequency. For side-effecting work, retries must include an **idempotency key** or deduplication mechanism when required by the contract.

## 9. Avoiding Retry Spirals and Cascading Overload

A failed request should not mean retrying immediately. If 100 requests/second each retry twice during an incident, downstreams may face **300 calls/second** in the worst case. If multiple microservice layers retry independently, traffic amplifies even further.

Design rules:

1. **Overall timeouts and deadlines:** multi-hop requests share a single time budget; each hop consumes part of it. Never start a retry when insufficient time remains.
2. **Exponential backoff with jitter:** prevent thousands of clients from retrying at the exact same instant.
3. **Retry budget:** cap retry attempts or retry ratio relative to original requests; retry only explicitly permitted transient errors.
4. **Respect `Retry-After`** when supplied, while still enforcing sensible upper caps.
5. **Circuit breaker:** when a downstream repeatedly fails or stalls, short-circuit calls to avoid wasting resources. A circuit breaker differs from admission control: it reacts to dependency health rather than replacing quotas and concurrency bounds.
6. **Idempotency for side-effecting operations:** the same payment request must not create multiple charges just because the client timed out.
7. **Backpressure:** propagate pressure back to producers or consumers via prefetch limits, credits, receive windows, and throttling signals instead of accumulating unbounded queues.

Outer rate limiting, service admission control, and client retry budgets must align. If a service returns 503 while clients retry instantaneously, load shedding loses almost all effectiveness.

## 10. Designing Fairness Across Tenants and Priority Tiers

Protecting the system does not mean giving every tenant the same absolute throughput. Define an explicit **capacity-sharing policy**:

- **Protected minimum quota:** small tenants keep access even when a large tenant surges.
- **Weighted fairness:** allocate slots/tokens by service tier or agreed priority.
- **Borrowing:** tenants may use idle capacity, but yield reserved headroom back when owners need it.
- **Per-layer enforcement:** tenant quotas must never bypass global DB limits; global overload may require partial throttling across all tenants.
- **Avoid identity leaks in metric labels:** aggregate by tier, route, or priority; avoid raw user IDs in high-cardinality metric labels.

Separate **business budgets** (daily/monthly quotas, billing limits) from **instantaneous protection limits** (tokens/second, concurrent requests). A tenant with plenty of monthly quota left must still face temporary rejection if the DB is overloaded.

## 11. Sizing Example: Finding Initial Thresholds

A report-query API runs 4 instances. Under near-production load testing, sustainable throughput measures 120 requests/second at an average latency of 200 ms. Average concurrent requests via Little's Law:

**L ≈ 120 × 0.2 = 24 requests.**

If evenly distributed, each instance handles ~6 concurrent requests on average. The team can **experimentally** set 8 concurrent requests/instance—a nominal cluster cap of 32—and validate with load tests. This is not an automatic formula: inspect p99, DB connection pools, cache miss rates, load-balancer skew, and heterogeneous request costs.

Suppose during a launch event, 250 requests/second arrive:

- The gateway enforces per-tenant quotas so one customer cannot monopolize capacity.
- Each instance admits only work fitting its permits, with a very short wait queue.
- If a downstream slows down, the admission controller reduces new slots or sheds low-priority reporting tiers.
- Early-rejected requests receive 503/429 with retry guidance where appropriate; clients back off with jitter.
- Payment/checkout flows, if sharing any underlying resource, keep an isolated capacity reserve.

**Success criterion** is not "all 250 requests/second get served," but rather **admitted throughput stays stable, critical work latency meets its SLO, and the system recovers cleanly once load drops**.

## 12. Observability and Operations

Separate metrics for **offered requests**, **admitted requests**, and **rejected requests**; looking only at successful RPS makes effective load shedding look like missing traffic.

| Metric Group | Examples | Question to Answer |
|---|---|---|
| Traffic | `offered_rps`, `admitted_rps`, `rejected_rps` | How much work arrived, entered, and was shed? |
| Rejection reasons | `rejected_total` by quota, concurrency, queue, deadline, overload | Which mechanism blocked traffic? |
| Saturation | `in_flight`, `permit_wait`, `queue_depth`, `oldest_queue_age`, `pool_usage` | Which bottleneck is nearing its limit? |
| Outcomes | `latency` p50/p95/p99, timeouts, errors, `completed_rps` | Is admitted work finishing on time? |
| Dependencies | downstream latency, open circuits, DB pool wait | Which service is causing cascading delays? |
| Retries | `original_requests`, `retry_attempts`, `retry_ratio` | How much extra load are clients generating? |

Break charts down by route, priority, service, and tenant tier at controlled cardinality. Dashboards must display both rejection rates **and** latency of admitted traffic: lowering latency simply by rejecting nearly all traffic does not mean goals are met.

Alerts can trigger on **sustained SLO breaches**, queue age, permit saturation, retry ratio, shed rate exceeding budget, or shrinking headroom; avoid paging merely on high RPS if the system remains healthy.

### 12.1. Pre-Release Testing

- **Ramp test:** gradually increase load to pinpoint saturation onset and sustainable throughput.
- **Spike test:** inject short bursts to verify token buckets, admission caps, queues, and recovery speed.
- **Soak test:** sustain high load to catch permit leaks, memory leaks, connection leaks, and queue drift over time.
- **Downstream degradation:** deliberately slow DBs/external APIs to confirm timeouts, breakers, and shedding prevent cascading failure.
- **Mixed workload:** blend light/heavy requests, small/large tenants, and priority tiers to validate fairness.
- **Retry storm simulation:** confirm client backoff, retry budgets, and 429/503 handling do not excessively amplify traffic.

Test both **mid-flight client cancellation** and **server timeouts** to verify permits are released and wasted work stops.

### 12.2. Gradual Rollout and Tuning

Start by measuring offered load and current capacity. Run policies in **metrics-only shadow mode** to estimate rejection rates before canarying on a slice of traffic. Document thresholds, reserves, rollback steps, config owners, and adjustment procedures when scaling instances or downstream capacity.

Decide explicitly upfront: how the system behaves if the Redis quota store fails; what limits an adaptive limiter falls back to if telemetry drops; whether scaling out unintentionally multiplies cluster-wide budgets; and who is authorized to raise priorities or quotas. These are operational contracts—never leave them to be invented during an incident.

## 13. Common Mistakes

1. **Per-instance limits mistaken for cluster limits:** autoscaling expands total quota unintentionally.
2. **Relying solely on rate limiting:** long-running requests still exhaust workers/DB connections even at low RPS.
3. **Unbounded queues:** wait times grow endlessly; clients time out while servers keep processing.
4. **Placing limiters after expensive work:** DB and CPU are spent before returning 429/503, leaving the bottleneck unprotected.
5. **Retrying immediately on 429/503:** creates repeated load waves and undermines self-protection.
6. **Monitoring CPU only:** misses I/O stalls, connection pools, queue age, and downstream saturation.
7. **Keeping static test-environment limits forever:** request profiles, infrastructure, and dependencies evolve; observe and recalibrate.
8. **Trusting priority headers from untrusted clients:** one client claiming "high priority" breaks fairness.
9. **Releasing permits too early or leaking them on cancellation:** corrupts concurrency accounting, causing overload or permanent stalls.
10. **Silently dropping ACKed jobs:** violates processing contracts and loses orders or data.
11. **Judging success solely by latency of surviving requests:** always evaluate rejection rates and per-tier SLOs too.

## 14. Practice Scenarios

**Scenario A — Multi-tenant.** A system grants 40 requests/second per tenant, but one large tenant opens 50 concurrent 20-second report exports. Why can a token bucket alone still exhaust resources? Propose per-tenant concurrency limits, global limits, and reserved slots.

**Scenario B — Slow dependency.** Payment Service usually responds in 100 ms, now rises to 3 seconds. Trace how in-flight requests grow when Order Service keeps receiving the same RPS. Specify where to place timeouts, circuit breakers, admission control, and client responses. Explain how to prevent a retry storm.

**Scenario C — Choosing what to sacrifice.** During a shopping event, recommendations and checkout share a DB. Classify priorities, propose what can be temporarily shed, define metrics to watch, and specify criteria for restoring normal operations.

**Scenario D — Stability testing.** From load test results, select initial thresholds for max in-flight, max queue wait, tenant quotas, and shed triggers. Drive load past those thresholds; verify admitted request latency, rejection rates, fairness, and recovery time. Do not pick thresholds from a single CPU reading or single RPS number.

## 15. Takeaways

- **Rate limiting** protects usage budgets and rates per caller or operation.
- **Admission control** protects how much work executes **right now**, typically via concurrency limits and bounded queues.
- **Load shedding** proactively drops or degrades low-priority work under overload to protect critical tasks and prevent cascading collapse.
- **429** typically signals quota limits; **503** signals temporary lack of capacity; responses must be explicit and retries budgeted.
- A fault-tolerant architecture places decisions **ahead of the bottleneck**, coordinating deadlines, backpressure, timeouts, circuit breakers, idempotency, and visibility into both admitted and rejected traffic.

A resilient system does not have to serve every request during overload. It must know how to **admit the right amount of work, preserve priorities, and reject at the right time**, so committed work completes reliably.

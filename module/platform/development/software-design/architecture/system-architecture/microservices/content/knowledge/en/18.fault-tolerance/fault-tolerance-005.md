# Circuit Breakers and Recovery Verification in Microservices

> **Topic:** Software Design Architecture → System Architecture → Microservices → Fault Tolerance.
>
> **Focus:** When a dependent service slows down or fails, a Circuit Breaker decides when to stop calling it, when to probe with a small amount of traffic, and what evidence is required before allowing normal traffic to resume.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why a failure in one service can spread to thread pools, connection pools, and healthy services.
2. Accurately describe the three states **CLOSED**, **OPEN**, and **HALF_OPEN**, along with their state transitions.
3. Distinguish technical errors that belong in Circuit Breaker accounting from expected business errors; understand the effects of timeouts, retries, and slow calls.
4. Define **trip** criteria from an observation window and **recovery** criteria from controlled probe calls.
5. Design fallbacks, observability, testing, and operations for a Circuit Breaker protecting a dependency in a microservices system.

This article focuses on the behavior of a Circuit Breaker on the **client side calling a downstream service**. A different dependency with different load characteristics, correctness requirements, and criticality may require a different configuration.

## 2. The Problem: One Failing Service Can Take Down Others

Suppose **Order Service** synchronously calls **Inventory Service** to check stock:

~~~text
Client → API Gateway → Order Service → Inventory Service → Inventory DB
                           │
                           └→ Payment Service
~~~

Normally, Inventory replies in 40–80 ms. When the Inventory DB stalls, each call may hang until a 2-second timeout. If Order receives 200 requests/second, many requests hold threads, connections, and memory simultaneously. Longer queues slow down Order itself, even though Order's business logic has no bugs.

If Order automatically retries twice right away, one user request can turn into three requests to Inventory. When upstream/downstream is already overloaded, simultaneous retries add more pressure. This is a form of **cascading failure**: an initial incident spreads through synchronous calls and shared resources.

A **Circuit Breaker (CB)** is a decision mechanism based on the recent health of a dependency:

- When the call path is healthy, allow calls through and record their outcomes.
- When the failure rate or slow-call rate exceeds thresholds, **open the circuit** and reject subsequent calls fast.
- After a cooldown period, allow a small number of probe calls through.
- Return to normal mode only when data from the probe phase satisfies recovery criteria.

A CB reduces wasted calls and helps the upstream service preserve resources for other work. A CB **does not fix** the dependency, does not replace timeouts, does not automatically guarantee the system is ready when reopening, and does not replace business-level error handling.

## 3. State Model and Transitions

### 3.1. CLOSED — Normal Operation

In **CLOSED**, calls to the dependency are permitted. The CB collects statistics from calls that actually execute: successes, failures, execution durations, and slow-call counts.

Once enough observation samples exist, the CB evaluates its thresholds. If the failure rate or slow-call rate hits the configured threshold, it transitions to **OPEN**.

The name CLOSED can be misleading: a *closed circuit* means current flows (calls pass through), not that access is locked.

### 3.2. OPEN — Fast Rejection

In **OPEN**, the CB does not execute normal downstream calls. The caller receives a rejection signal such as **`CallNotPermittedException`** (in Resilience4j), after which the application layer can choose a safe fallback or return a meaningful error to the client.

Rejections are typically very fast, reducing the risk of holding threads and connections waiting on a failing dependency. Rejected calls are **not** new failed downstream calls; track them with dedicated metrics.

The CB stays OPEN for at least a configured wait duration. That time elapsing only means it is **eligible to begin checking**, not that the dependency is healthy.

### 3.3. HALF_OPEN — Bounded Recovery Testing

In **HALF_OPEN**, the CB permits a small number of test calls (probes) and blocks excess traffic. Probes still use real timeouts and error classification; errors are not exempted just because a test is running.

Once enough results are collected per the library's rules:

- If failure rate or slow-call rate still exceeds thresholds, transition back to **OPEN**.
- If probe data satisfies the thresholds, transition to **CLOSED** and resume normal traffic observation.

Some libraries may decide early based on partial probe outcomes or impose timeouts on how long probes can stay in flight. Always verify the exact library version and configuration when designing tests.

~~~text
                  failures / slow calls exceed threshold
       ┌──────────────────────────────────────┐
       │                                      ▼
    CLOSED                                  OPEN
  calls allowed                          fail fast
       ▲                                      │
       │                    wait duration elapsed and
       │                    probe trigger condition met
       │                                      ▼
       │                                  HALF_OPEN
       │                              allow N probe calls
       │                                      │
       └───────────── probes pass threshold ──┤
                                              │
                        probes fail ──────────┘ → OPEN
~~~

### 3.4. Special States

Some implementations, such as Resilience4j, also provide **FORCED_OPEN**, **DISABLED**, and **METRICS_ONLY** modes. These serve operational control or observation and behave differently regarding calls and metrics. Do not conflate them with the automatic CLOSED → OPEN → HALF_OPEN cycle.

## 4. What Does a Circuit Breaker Measure?

A CB should not trip just because "one request failed." It needs **metrics**, an **observation window**, and a **minimum sample size**.

| Parameter | Meaning | Question to Answer |
|---|---|---|
| Sliding window | Scope of recent calls used to compute statistics | Observe the last 20 calls or the last 30 seconds? |
| Minimum number of calls | Minimum samples before evaluating trip rules in CLOSED | Is there enough data to avoid reacting to an isolated glitch? |
| Failure rate | Calls classified as failed / evaluated calls | At what rate is the dependency failing? |
| Slow-call rate | Calls slower than slow threshold / evaluated calls | Is the dependency degrading even before timing out? |
| Slow-call duration threshold | Duration cutoff to classify a call as slow | Is 700 ms slow enough relative to our latency budget? |
| Wait duration in OPEN | Cooldown interval before the next test opportunity | When can probing begin? |
| Permitted calls in HALF_OPEN | Cap on probe calls | How many requests are allowed to evaluate recovery? |

**Count-based window (`COUNT_BASED`):** tracks the outcomes of the last N recorded calls. Useful when you want a fixed sample size, though 20 calls may span a few milliseconds at peak traffic or several minutes at low traffic.

**Time-based window (`TIME_BASED`):** tracks outcomes over a recent time interval. Useful when recency in wall-clock time matters, though at low traffic you still need a minimum sample count to avoid premature conclusions.

Illustrative configuration example:

- Window of 20 calls, minimum 10 calls.
- Failure-rate threshold 50%.
- Slow-call threshold 700 ms and slow-call-rate threshold 70%.

If only 4 calls occurred and 3 failed, the CB should not yet trip from CLOSED under a minimum-10-samples rule. Once 10 calls have completed and 5 are classified as failures, the 50% rate meets the trip threshold. If all 10 calls succeeded yet 7 took longer than 700 ms, the 70% slow-call rate can also open the circuit.

**Note:** A single call can be both **slow** and **failed**. Those are two classifications on the same sample, not two separate calls. Do not double-count them when reporting total requests.

## 5. Defining "Failure" Accurately Before Enabling a CB

A CB is only useful when its stats reflect **dependency health**. Not every exception proves the dependency is broken.

| Signal | Count as CB Failure? | Reason |
|---|---|---|
| Connection refused, DNS/transport error, dropped connection | Usually yes | Cannot establish communication with the dependency |
| Timeout from dependency | Usually yes | Dependency did not respond within latency budget |
| HTTP 500, 502, 503, 504 | Usually yes | Downstream service or chain suffered a technical error |
| HTTP 429 | Depends on API contract | Could indicate overload protection, or a caller-specific quota breach |
| HTTP 404 when a product does not exist | Usually no | May be a valid business outcome |
| HTTP 400 from bad input, 401/403 from authorization | Usually no | Sending an invalid request does not mean downstream is unhealthy |
| "Out of stock", "insufficient credit" | No, if expected business result | Do not open the breaker when the dependency answered properly |
| Malformed schema or deserialization error | Context-dependent | May be an integration bug requiring separate monitoring; classify per contract |

Key rule: **distinguish errors at the integration boundary from business errors in the caller**. For example, Inventory returning "SKU does not exist" is an operationally successful response, even though Order cannot place the order.

With HTTP clients, make sure 5xx responses are actually mapped to exceptions or failure results recognized by the CB. A client that returns a normal response object for every HTTP status could cause the CB to count HTTP 503 as *success* if no classification logic exists.

Three common classification patterns:

1. Configure **record exception** for transport failures, timeouts, and server errors.
2. Configure **ignore exception** for expected business errors.
3. For clients returning result objects, use a result-evaluation predicate or convert technical error states into exceptions before the CB records them.

Do not ignore errors wholesale just to make failure rates look better. Conversely, counting every 4xx will falsely trip the breaker when clients repeatedly send invalid requests.

## 6. How Timeout, Retry, Circuit Breaker, and Bulkhead Work Together

Resilience mechanisms answer different questions:

| Mechanism | Role | What It Does Not Solve |
|---|---|---|
| **Timeout** | Caps wait time for one call | Does not stop new calls from continuously hitting a broken dependency |
| **Retry** | Re-attempts likely transient errors | Can trigger a retry storm when the dependency is overloaded |
| **Circuit Breaker** | Decides whether to allow downstream calls based on recent metrics | Does not directly cap concurrent requests while CLOSED |
| **Bulkhead** | Caps resources/concurrency allocated to a dependency | Does not detect on its own when the dependency has recovered |
| **Rate limit** | Caps request frequency per policy | Does not infer actual dependency health |
| **Fallback** | Provides alternative behavior after an error or rejection | Cannot turn stale data into accurate data |

**Decorator ordering matters.** For example, placing retries *inside* the Circuit Breaker means the CB sees a single logical call after all retries finish; placing retries *outside* means the CB records every individual attempt. Moreover, retrying "circuit OPEN" rejections is pointless and increases load on the caller.

A pragmatic policy for read operations:

- Set connect timeout and response timeout to fit the latency budget.
- Retry only transient errors when safe and budget remains; use exponential backoff with jitter and small attempt counts.
- Never retry when the CB rejects due to OPEN.
- Use a Bulkhead for dependencies capable of exhausting threads or connections.
- Design fallbacks around business semantics, not a desire to "always return 200."

For payment or order-creation writes, retries are safe only with an **idempotency key** and deduplication contract. A timeout does not prove the downstream did not execute the request.

## 7. Trip Conditions: Policy for Detecting Degradation

Define trip decisions with clear, measurable, testable criteria:

**Example for inventory read calls**:

- Observe the last 20 calls.
- Wait for at least 10 calls before applying CLOSED statistics.
- Open if failure rate reaches at least 50%.
- Open if slow-call rate reaches at least 70%, where "slow" means longer than 700 ms.
- Count only transport, timeout, and server failures; ignore contract-defined non-existent SKU errors.

Illustrative data snapshots:

| Observation Point | Samples | Failures | Slow | Decision |
|---|---|---|---|---|
| A | 6 | 4 | 4 | Below `minimumNumberOfCalls` |
| B | 10 | 3 (30%) | 4 (40%) | Remain CLOSED |
| C | 10 | 5 (50%) | 6 (60%) | Transition to OPEN due to failure rate |
| D | 10 | 1 (10%) | 7 (70%) | Transition to OPEN due to slow-call rate |

Each row is an **independent scenario** illustrating the decision rule, not a sequential event stream over the same sliding window.

A CB is not an outage detector for every situation. A low-traffic dependency may not accumulate enough samples to open quickly. Conversely, too small a window with overly sensitive thresholds causes **flapping**: repeatedly opening and closing due to a few random requests.

## 8. Recovery Verification Conditions: OPEN Does Not Mean Healthy

This is the most critical part of the design. Transitioning from **OPEN** to **HALF_OPEN** does not mean recovery occurred; it only means it is time to **test the hypothesis that the dependency has recovered**.

### 8.1. Condition 1 — Cooldown Duration Elapsed

Time in OPEN lets the dependency shed load, restart, scale, or restore connection pools. Suppose **`waitDurationInOpenState = 20 seconds`**.

After 20 seconds:

- If automatic transition is disabled, typically the next eligible call triggers the move to HALF_OPEN.
- If the library supports automatic transition and it is enabled, state may shift on an internal timer, yet probe calls are still required as proof of recovery.
- Without traffic, never infer that the CB verified health successfully.

This is a **backoff between evaluation rounds**, not a guarantee that "after 20 seconds the dependency will work."

### 8.2. Condition 2 — Cap Probes to Avoid Recreating the Incident

HALF_OPEN permits only **N** probe calls concurrently or in a trial batch, depending on the implementation. With N = 4, permitted probe requests can come from live user traffic or a dedicated synthetic check. Requests beyond the permit count must be rejected fast.

Good probes should:

- Traverse **the exact call path** being protected; an admin health endpoint returning "UP" does not prove business queries work.
- Have clear timeouts and success criteria.
- Be lightweight yet representative of the workload that failed.
- Be safe if repeated; prefer read-only or idempotent operations.
- Avoid causing a load spike right while the system is recovering.

Never use a side-effecting "test payment creation" command as a probe. For Payment, use a contract-defined health/authorization check or observe a small slice of safely guarded live requests.

### 8.3. Condition 3 — Probe Results Satisfy Policy

Suppose the configuration is:

- Permitted calls in HALF_OPEN: **4**.
- Failure-rate threshold: **50%**.
- Slow-call-rate threshold: **70%**.
- Slow-call duration threshold: **700 ms**.

Illustrative outcomes:

| Outcomes of 4 Probes | Failure Rate | Slow-Call Rate | Decision |
|---|---:|---:|---|
| 4 succeeded, all fast | 0% | 0% | Eligible to transition to CLOSED |
| 3 succeeded, 1 failed, all fast | 25% | 0% | Can close under 50% threshold |
| 2 succeeded, 2 failed | 50% | Depends on latency | Reopen to OPEN |
| 4 succeeded, 3 slow | 0% | 75% | Reopen to OPEN due to latency |

Easy detail to miss: **"Returning to CLOSED" does not necessarily mean all probes succeeded.** If the policy threshold is under 50% failure, 1 failure out of 4 may still pass. If business rules demand *zero failures* during the probe phase, you must define and configure a stricter policy explicitly; never assume a library enforces 100% success by default.

In Resilience4j, the HALF_OPEN probe count is configured separately from **`minimumNumberOfCalls`** used by the CLOSED window; do not look at CLOSED's minimum and assume HALF_OPEN requires the same sample size.

### 8.4. Condition 4 — Return Traffic Responsibly

CLOSED means the CB allows normal calls again. Yet recovery may still be fragile if:

- Many Order instances exit OPEN nearly simultaneously.
- Inventory just restarted and caches or connection pools are still cold.
- Backlogs drain all at once, causing a spike.
- The DB just recovered but latency remains elevated.

A CB is not by default a **traffic ramp-up** system. If a dependency is load-sensitive, combine it with rate limits, concurrency limits, queue control, gradual rollout, or coordination at the service mesh/gateway. Never treat a single passing probe batch as proof the dependency can handle full peak traffic.

### 8.5. What If Probes Fail?

When probes fail the check, the CB returns to OPEN. It may keep a fixed wait duration or apply an increasing cooldown for consecutive failed rounds, depending on the library or orchestration. Bounded backoff with jitter prevents instances from retrying at the exact same instant.

Avoid leaving a breaker stuck OPEN indefinitely due to **missing probes** or an operational **FORCED_OPEN** left enabled unnoticed. Monitor state duration, last transition timestamp, and probe counts.

## 9. End-to-End Example: Inventory Recovering After 503s

Suppose Order calls Inventory at 100 requests/second:

**Phase A — Normal.** Circuit Breaker CLOSED; p95 latency 110 ms; failure rate 0–1%.

**Phase B — Degradation.** Inventory DB runs out of connections; HTTP 503s and timeouts climb; across 10 eligible samples, 6 fail (60%). CB trips to OPEN.

**Phase C — Protection.** For the next 20 seconds, calls to Inventory are rejected fast. Order applies appropriate business behavior: displays "stock unconfirmed" on browsing screens, yet **does not confirm orders** using stale stock data when actual inventory reservation is required.

**Phase D — Recovery probing.** After 20 seconds, the first eligible calls trigger HALF_OPEN. Four calls pass per the permit count; remaining calls receive fallbacks or temporary unavailability.

**Phase E — Evaluation.** If all four probes run fast without errors, CB transitions to CLOSED. If two probes hit 503, the 50% failure rate trips it back to OPEN.

**Phase F — Post-recovery monitoring.** Watch error rate, p95/p99 latency, rejected calls, and Inventory load. If it oscillates between CLOSED and OPEN, traffic may be returning too fast or the dependency has not sustainably recovered.

Illustrative timeline (hypothetical times and figures, not library defaults):

~~~text
t=00s    CLOSED    Inventory starts returning 503
t=03s    OPEN      error rate in window hits threshold
t=03–23s OPEN      downstream requests fail fast
t≈23s    HALF_OPEN first eligible call starts probe batch
t≈24s    CLOSED    enough valid probes pass, error/slow thresholds not breached
t>24s    CLOSED    monitor closely as real traffic returns
~~~

If no request arrives around t≈23s, probing starts later. Never treat this timeline as a precise SLA.

## 10. Illustrative Configuration with Spring Boot and Resilience4j

A common implementation uses Resilience4j in Java services. This example picks deliberate parameters for clarity; real values must come from SLOs, traffic, and dependency characteristics.

~~~yaml
resilience4j:
  circuitbreaker:
    instances:
      inventoryRead:
        slidingWindowType: COUNT_BASED
        slidingWindowSize: 20
        minimumNumberOfCalls: 10
        failureRateThreshold: 50
        slowCallRateThreshold: 70
        slowCallDurationThreshold: 700ms
        waitDurationInOpenState: 20s
        permittedNumberOfCallsInHalfOpenState: 4
        automaticTransitionFromOpenToHalfOpenEnabled: false
~~~

Practical meaning:

- **`inventoryRead`** names a breaker for a call group sharing the same resilience contract. Do not lump inventory reads and payments together just because both use HTTP.
- **`slidingWindowType/Size`** defines the sample set for calculating CLOSED ratios.
- **`minimumNumberOfCalls`** avoids opening prematurely under low traffic.
- **`failureRateThreshold`** and **`slowCallRateThreshold`** are two independent triggers to open the circuit.
- **`slowCallDurationThreshold`** must match the latency requirement of that specific call.
- **`waitDurationInOpenState`** only governs when probing may begin.
- **`permittedNumberOfCallsInHalfOpenState`** limits probes; probe outcomes determine CLOSED vs. OPEN.
- **`automaticTransition... = false`** means do not actively shift to HALF_OPEN on a schedule when no call triggers it.

For synchronous I/O, configure **connect timeout and response/read timeout** on the HTTP client. Declaring a Circuit Breaker alone does not guarantee requests are aborted on time. For async/Reactive workloads, choose an appropriate `TimeLimiter`, timeout operator, and task cancellation mechanism.

Exact dependencies (Spring Boot starter, core module, AOP, or Reactor adapter) depend on your project stack and version. Check your version's API docs when applying YAML or annotations; this example focuses on the CB contract.

### 10.1. Java Pattern Placing the CB at the Downstream Call Boundary

Assume an `InventoryClient` interface already handles HTTP statuses and timeouts, returning `StockView` on valid responses and throwing exceptions on integration failures. This Java example uses the core `Supplier` API to illustrate the call-recording scope:

~~~java
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.circuitbreaker.CallNotPermittedException;
import java.util.Optional;
import java.util.function.Supplier;

record StockView(String sku, Integer available, boolean estimated) {}

interface InventoryClient {
    StockView fetch(String sku); // timeout + HTTP 5xx mapping must live inside client
}

interface StockCache {
    Optional<StockView> findRecent(String sku);
}

public final class InventoryGateway {
    private final InventoryClient client;
    private final StockCache cache;
    private final CircuitBreaker breaker;

    public InventoryGateway(
            InventoryClient client,
            StockCache cache,
            CircuitBreaker breaker) {
        this.client = client;
        this.cache = cache;
        this.breaker = breaker;
    }

    public StockView lookup(String sku) {
        Supplier<StockView> protectedCall =
                CircuitBreaker.decorateSupplier(
                        breaker,
                        () -> client.fetch(sku));

        try {
            return protectedCall.get();
        } catch (CallNotPermittedException openCircuit) {
            // Use cached data only when the contract permits showing estimates.
            return cache.findRecent(sku)
                    .map(x -> new StockView(x.sku(), x.available(), true))
                    .orElse(new StockView(sku, null, true));
        }
    }
}
~~~

Here:

1. The CB wraps **only the external call**; unrelated surrounding code is not accidentally counted as a downstream failure.
2. When the CB is OPEN or HALF_OPEN has exhausted permits, **`CallNotPermittedException`** is handled explicitly.
3. If the client fails during a permitted call, the error propagates to the business/HTTP mapper layer. The CB still records the outcome per its classification policy.
4. Cache fallback returns **`estimated=true`** and may return `available=null` to express "unknown." Never use this data for reservation transactions requiring exact accuracy.
5. The **`breaker`** instance must come from the application's named registry/config, never constructed anew per request. A fresh CB per request loses all historical statistics.

This code illustrates separation of responsibilities; `InventoryClient`, cache, error mapping, and response strategies must be implemented for the real system. If using **`@CircuitBreaker`** annotations, watch out for Spring proxy/AOP: self-invocation within the same object can bypass the proxy, leaving calls unprotected.

### 10.2. Error Classification at the HTTP Client Layer

Make the contract explicit:

~~~text
HTTP 200 + valid stock   → StockView → CB records success
HTTP 404 SKU missing     → Domain NotFound → CB ignores / does not count as failure
HTTP 503/504             → UpstreamUnavailable → CB records failure
Connect timeout          → Timeout/Transport exception → CB records failure
CB OPEN                  → CallNotPermitted → HTTP client is not called
~~~

If the HTTP library retries automatically, know whether retries run **outside or inside** the CB's scope, as that changes statistics and actual outbound request counts.

## 11. System-Level Recovery: Is a Health Check Enough?

**No.** Health checks usually confirm a process can answer basic requests; a service can be UP while business queries fail due to DB pools, partitions, caches, quotas, or deeper dependencies.

Distinguish three types of signals:

| Check Type | Proves | Limitations |
|---|---|---|
| Liveness | Process has not crashed/hung | Does not guarantee business logic works |
| Readiness | Instance declares readiness for traffic per policy | May not cover the specific downstream path |
| Circuit Breaker Probe | Calls permitted by the CB meet error/latency criteria | Small sample; does not prove full-load readiness |

If you design a dedicated probe, ensure proper authorization, side-effect safety, and latency budget. A probe directly hitting an admin endpoint may skip auth, routing, connection pools, or business logic and yield false confidence.

For dependencies with side-effecting writes, instead of "creating real data to test," evaluate representative read-only endpoints plus valid idempotent requests, or require operational confirmation before ramping traffic up. Any mechanism must state **what is proven** and **what remains unproven**.

## 12. Multi-Instance Deployments and Coordinated Recovery

In a multi-replica deployment:

~~~text
                  ┌─ Order A ─ CB A ─┐
Clients → Gateway ┼─ Order B ─ CB B ─┼→ Inventory
                  └─ Order C ─ CB C ─┘
~~~

A local CB usually holds data for only one process. Order A might be OPEN while Order B stays CLOSED; that is not necessarily a bug. Each instance sees different traffic and statistics.

Risks:

- All instances share a 20-second wait duration, so they probe nearly simultaneously after an outage ends.
- Total system-wide probes equal the sum of permits across all CBs, which may still be too high.
- Low-traffic instances lack enough samples to transition states.
- Service restarts wipe local CB history unless state is externally persisted.

Coordination measures: concurrency limits, jittered backoff where appropriate, load balancing, service/dependency alerting, and staged recovery procedures. Do not share breaker state cluster-wide indiscriminately: local state can be beneficial when faults affect only one network zone, pod, or routing path.

## 13. Fallbacks Must Be Honest About Data Certainty

Design fallbacks around business semantics, not just to suppress HTTP 5xx responses.

| Feature | Acceptable Fallback | What to Avoid |
|---|---|---|
| Product recommendations | TTL-bounded cache + "data may be outdated" flag | Disguising stale data as real-time |
| Reference stock display | "Unable to confirm", cached with `estimated` flag if allowed | Claiming definite availability from stale cache |
| Stock reservation | Temporary rejection, enter compensation workflow if contracted | Assuming reservation succeeded while Inventory is unavailable |
| Payment | "Verifying/unknown" status, check transaction via idempotency key | Automatically issuing a second charge on timeout |
| Document search | Cached results or degraded search mode | Returning empty results pretending "no documents found" |

An HTTP-level fallback success is not necessarily a business success. Degraded responses should include fields/metadata indicating `estimated`/`stale`/`degraded` and emit separate metrics so both product and operations teams have visibility.

## 14. Circuit Breaker Observability and Alerting

Monitor at least by **breaker name**, **dependency**, **calling service**, **instance**, and where feasible, **operation**.

| Signal | Tells You |
|---|---|
| CLOSED/OPEN/HALF_OPEN state over time | Is it protecting or testing recovery? |
| State transition count | Is there flapping or prolonged opening? |
| Failed / slow / successful calls | Why did the breaker open? |
| Not-permitted calls | How much traffic is failing fast? |
| Timing and outcomes of each probe round | Did recovery pass verification? |
| Dependency p50/p95/p99 latency and error rate | Real health outside the breaker |
| Fallback count, cache age, degraded responses | How severely are users impacted? |
| Bulkhead concurrency/queue, timeouts, retries | Is there a risk of cascading overload? |

With Micrometer/Resilience4j, metrics like **`resilience4j.circuitbreaker.state`**, **`resilience4j.circuitbreaker.calls`**, and buffered-call/failure-rate metrics can be exported when enabled. When scraped by Prometheus, names are typically normalized with underscores. **Exact names and tags depend on version and instrumentation**; verify directly against the application's metrics endpoint.

Useful alerts:

- Breaker remains OPEN longer than the SLO allows.
- Repeated OPEN ↔ HALF_OPEN transitions without stabilizing in CLOSED.
- High not-permitted or fallback rate degrading user requests.
- Breaker is CLOSED yet dependency p95/p99 latency rises sharply: early warning before tripping.
- Some replicas stay OPEN while others are healthy: possible local network, routing, or instance fault.

Do not alert merely because "breaker transitioned to OPEN." A breaker opening at the right moment may mean **the protection mechanism worked as designed**; the actionable root cause lies in the dependency or misconfigured thresholds.

## 15. Testing State Transitions and Recovery Criteria

Tests should control downstream outcomes deterministically (fake client, MockWebServer, WireMock, or equivalent) and inspect state, actual HTTP call counts, and fallback outputs. Avoid long sleeps, random timing, or public networks as primary test assertions.

### Suggested Test Matrix

| Case | Setup | Technical Expectation |
|---|---|---|
| Healthy operation | Successful calls in CLOSED | Traffic flows; CB stays CLOSED |
| Insufficient samples | 4 errors in 6 requests, `minCalls=10` | Does not trip on CLOSED failure rate yet |
| Exceeds failure threshold | 5 errors/10 samples at 50% threshold | Transitions to OPEN |
| Exceeds slow-call threshold | 7 slow/10 samples at 70% threshold | Transitions to OPEN even without errors |
| OPEN blocks traffic | Send more requests right after opening | Downstream receives zero calls; caller receives rejection/fallback |
| Wait duration not elapsed | Try before cooldown ends | Probes not yet permitted |
| Enter HALF_OPEN | Cooldown elapsed, triggering request arrives | Only configured number of permits granted |
| HALF_OPEN recovers | Probe outcomes stay below thresholds | Transitions to CLOSED; normal traffic resumes |
| HALF_OPEN fails | Probes hit failure/slow threshold | Returns to OPEN; subsequent traffic blocked |
| Business error | Valid HTTP 404 / domain exception | Not miscounted as dependency health failure |
| Timeout | Dependency hangs past latency budget | Recorded as failure per classifier; request does not hang indefinitely |
| Fallback | CB OPEN, cache hit vs. miss | Returns degraded/unknown response per contract |
| Multiple replicas | Two independent breakers | State tracked independently per instance |

Key verification checks:

**A. Count real calls:** Use a counter on the fake downstream to confirm zero HTTP requests arrive while OPEN. Asserting exceptions in the caller alone is insufficient.

**B. Test state transitions:** Verify CLOSED → OPEN → HALF_OPEN → CLOSED and HALF_OPEN → OPEN. For timeouts and wait durations, prefer a fake clock/timer or the library's built-in time controls.

**C. Verify classification:** A domain validation exception must not push failure rate over threshold; timeouts and HTTP 503s must be counted properly. If the client swallows exceptions and returns an error DTO as a success, tests must catch that bug.

**D. Verify permit bounds:** HALF_OPEN must not allow more concurrent or batch calls than configured. Test slow in-flight calls to ensure state does not hang forever.

**E. Integration test:** Real Spring config must bind the named CB **`inventoryRead`**; the gateway must use that shared instance, not instantiate new objects per request or bypass proxies via self-invocation.

**F. Business contract test:** Order must not confirm stock reservation from stale cache; Payment must not duplicate transactions on retry; user responses accurately reflect degraded status.

These tests verify **resilience logic and business contracts**. A separate load test is required to prove the system sustains expected traffic once load returns.

## 16. Choosing Parameters from SLOs Instead of Copying Configs

No single set of thresholds fits every endpoint. During design, answer:

1. **What is the caller's latency budget?** If Order has only 800 ms total, a 2-second Inventory timeout makes no sense.
2. **What is normal traffic?** A 20-request window at 100 RPS spans a fraction of a second; at 1 RPM it spans 20 minutes.
3. **How severe is a single failure?** Payment processing requires different handling than product recommendations.
4. **How long do outages typically last?** A 20-second open wait may be too short for a database restart, yet too long for a brief network blip.
5. **Do probes cause side effects?** If yes, use idempotent requests or change how recovery is verified.
6. **Will traffic spike upon recovery?** Consider concurrency, retries, and replica counts—not just the breaker.
7. **Is there a business-valid fallback?** If not, prefer clear errors and resource protection.

A tuning workflow:

- Start from SLOs and dependency latency/error baselines.
- Set timeouts so requests finish within bounded time.
- Choose accurate classifiers for error categories.
- Pick window sizes and minimum calls large enough to filter noise.
- Pick failure/slow thresholds and open waits based on real failure modes.
- Simulate outages, recoveries, and peak loads in test environments.
- Watch for false trips, late trips, flapping, and degraded durations in production.
- Adjust via traceable configuration changes, pairing each change with before/after metrics.

Under low traffic in particular, failure percentage alone may be insufficient. Supplement with timeouts, readiness checks, synthetic monitoring, manual intervention, or custom policies, without treating them as unconditional substitutes for business-path probes.

## 17. Operational Playbook When a Breaker Stays OPEN

When the system reports **`Inventory breaker OPEN`**:

1. **Measure user impact:** rate of unconfirmable orders, fallback counts, wait times, and impacted features.
2. **Inspect trip reason:** failure rate, slow-call rate, timeouts, exception types, and downstream statuses. Determine whether it is a real outage or a classifier/config bug.
3. **Inspect the dependency:** CPU, memory, thread pools, connection pools, DB, queues, recent deployments, and deeper dependencies.
4. **Keep effective protection active:** avoid forcing the CB to CLOSED while Inventory is still congested; doing so can spread the outage.
5. **Observe HALF_OPEN rounds:** permitted probes, latency, errors, and state duration. If probes keep failing, resolve the root cause before increasing load.
6. **If it closes then immediately reopens:** check for retry storms, load spikes, cold caches, autoscaling surges, and total instances recovering simultaneously. Traffic throttling or ramping may be needed.
7. **Verify business recovery:** live requests succeed, state data is consistent, no duplicate side effects occurred, and backlogs drain cleanly.
8. **Document the incident:** open/close timestamps, policy decisions, SLO impact, and configuration improvements to test.

**Never manually force a circuit open or closed** without defining scope and expiration. A forgotten **`FORCED_OPEN`** state can keep rejecting traffic long after the downstream has recovered.

## 18. Common Mistakes

**Mistake 1 — Tripping on all HTTP 4xx.** Client-induced bad requests are not proof of dependency unavailability; classifiers must follow the API contract.

**Mistake 2 — No timeouts.** In CLOSED, the breaker can still hold requests indefinitely; in HALF_OPEN, hanging probes delay recovery evaluation.

**Mistake 3 — Unbounded retries before reporting failure.** Retries multiply traffic compared to original load and distort both timeouts and metrics.

**Mistake 4 — Treating OPEN wait time as proof of recovery.** It is only an opportunity to probe; probe outcomes must be evaluated.

**Mistake 5 — Treating an UP health endpoint as sufficient.** The business path needing DBs, networks, or downstream services may still be broken.

**Mistake 6 — Creating a new CB per call.** Without sliding window history, thresholds never work as intended.

**Mistake 7 — Sharing one CB across all dependencies.** One failing upstream blocks healthy services; scope breakers by failure domain and operation.

**Mistake 8 — Turning fallbacks into fake "success" data.** Stale cache must never confirm payments, stock reservations, or real-time inventory.

**Mistake 9 — Ignoring multi-instance behavior.** Dozens of breakers recovering together can generate substantial aggregate probe load.

**Mistake 10 — Testing only that code does not throw.** Verify downstream truly receives no calls while OPEN, HALF_OPEN permit limits hold, state transitions work, and business rules remain intact.

## 19. Reasoning Exercises

### Exercise A: Measuring Failure Rate

A Circuit Breaker uses a `COUNT_BASED` window of 20, minimum 10, and failure threshold 50%. After 10 calls, there are 4 transport errors, 1 valid HTTP 404 configured as ignored, and 5 successes. Does the circuit open?

**Hint:** Determine how ignored calls are accounted for in your implementation's sample window, then recompute valid samples and compare against the minimum call count. Never count HTTP 404 as a failure by default.

### Exercise B: Designing Recovery

A pricing service peaks at 1,000 RPS; CB stays OPEN for 15 seconds, and HALF_OPEN allows 3 probes. All 3 probes succeed; upon returning to CLOSED, full traffic floods back and overloads the downstream again.

**Question:** What did the CB do right? What additional mechanisms are needed to protect the ramp-up phase?

**Solution guide:** The CB properly verified health at small scale. You need concurrency/rate limiting, backpressure, or gradual traffic rollout while monitoring latency and errors as load rises.

### Exercise C: Side Effects

Payment Service times out after the caller submits a payment request. The CB records a failure and opens. The caller does not know whether funds were captured.

**Question:** Should you retry immediately when entering HALF_OPEN? Is a "payment failed" fallback accurate?

**Solution guide:** A timeout creates an **unknown** state. You need an idempotency key, transaction status lookup by transaction ID, and a reconciliation workflow; never automatically declare failure or create a fresh transaction.

### Exercise D: Choosing Thresholds

Between an internal analytics endpoint called twice per minute and a catalog read endpoint called 200 times per second, should both use the same `COUNT_BASED` window of 20 requests and 20-second OPEN wait?

**Solution guide:** Not necessarily. Twenty samples represent vastly different time spans; consider data freshness, noise, minimum samples, latency budgets, and recovery request volume.

## 20. Pre-Production Design Checklist

- [ ] Breaker is scoped to dependencies/operations sharing a failure domain.
- [ ] HTTP/network client timeouts align with the caller's time budget.
- [ ] Explicit lists define which errors are counted, ignored, or mapped to result failures.
- [ ] Sliding window, minimum calls, failure, and slow-call thresholds are grounded in traffic/SLOs.
- [ ] OPEN wait duration is treated as a cooldown before probing, not proof of recovery.
- [ ] HALF_OPEN enforces bounded permits with representative, low-side-effect probes.
- [ ] Probe outcomes decide OPEN/CLOSED based on concrete measurable criteria.
- [ ] Retries are bounded with sensible backoff/jitter and idempotency for writes.
- [ ] Fallbacks preserve business correctness and explicitly indicate estimated/uncertain data.
- [ ] Metrics cover state, failed/slow/not-permitted calls, fallbacks, and downstream latency.
- [ ] Tested both CLOSED → OPEN → HALF_OPEN → CLOSED and HALF_OPEN → OPEN transitions.
- [ ] Accounted for multi-replica deployments, aggregate recovery load, alerting, and operational playbooks.

## 21. Key Takeaways

A Circuit Breaker protects call boundaries between microservices by deciding **when to allow calls, fail fast, or run bounded recovery probes**. Trip criteria must rely on accurately classified errors and slowness. Recovery verification requires **a cooldown period, bounded probes, and measurable pass criteria**; an expired timer or a green health check alone cannot prove a system is healthy. When properly combined with timeouts, controlled retries, bulkheads, honest fallbacks, and operational observability, a CB isolates faults and reduces the risk of one failing dependency bringing down the entire system.

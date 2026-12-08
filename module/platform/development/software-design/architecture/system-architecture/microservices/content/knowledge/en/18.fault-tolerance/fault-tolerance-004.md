# Preventing Retry Storms and Multi-Layer Load Amplification

## 1. Context and Goals

In a microservices architecture, a single user request often passes through multiple synchronous services before returning a result. When a service slows down or becomes temporarily unavailable, retrying can sometimes get past a short-lived glitch. However, if the API Gateway, service A, service B, the HTTP client, and a proxy all retry independently, a single fault can generate dozens of extra calls. This extra traffic makes it even harder for the troubled service to recover.

A **retry storm** is a phenomenon where many clients repeat requests simultaneously—often at the exact same moment—creating a feedback loop that overloads the system. **Retry amplification** is the multiplication of call counts when multiple layers each retry the same operation chain.

The goal of this lesson is to design retries as part of the entire flow's resource and time budget rather than enabling retries independently in every library.

After this lesson, you will be able to:
- Explain why nested retries create exponentially growing load.
- Distinguish retryable errors, non-retryable errors, and operations unsafe to repeat.
- Design bounded retries using deadlines, timeouts, retry budgets, exponential backoff, and jitter.
- Combine retries with circuit breakers, bulkheads, concurrency limits, and load shedding.
- Measure actual amplification, test failure modes, and respond when a retry storm occurs.

## 2. Why Can One Call Turn into 27 Calls?

Suppose the synchronous processing flow is:

```text
User
  |
API Gateway --(calls Order Service)--> Order Service
                                         |
                                         +--(calls Inventory Service)--> Inventory Service
                                                                             |
                                                                             +--(calls DB)--> Database
```

Each of the three layers Gateway → Order, Order → Inventory, and Inventory → DB is configured with `maxAttempts = 3`, meaning **at most 3 total attempts including the first call**, not 3 retries on top of the initial call.

If the Database encounters an error and every layer fails in a way that triggers retries:

| Layer | Max Attempts per Call from Layer Above |
| --- | ---: |
| Gateway calling Order | 3 |
| Order calling Inventory | 3 |
| Inventory calling DB | 3 |
| **Max DB calls per incoming request** | **3 × 3 × 3 = 27** |

When 1,000 incoming requests per second hit this same failure mode, theoretically up to 27,000 DB calls per second can be generated. This is an **upper bound assuming every retry executes**, not a fixed prediction: deadlines, circuit breakers, early-rejected errors, or runtime state may lower the actual number.

With `L` independent layers, where each layer permits `Aᵢ` attempts, the upper bound on calls reaching the leaf layer along a single branch is:

```text
MaxLeafCallsPerRequest = A1 × A2 × ... × AL

Example: 4 layers, 3 attempts each → 3^4 = 81 calls to the leaf layer.
```

If business logic inherently fans out to multiple services in parallel, baseline traffic already exceeds 1 call per request. Separate **legitimate business fan-out** from extra calls caused by retries. Never label every downstream call as a retry.

Another common source of confusion is `maxRetries = 3`, which usually means **1 initial call + 3 retries = 4 attempts**. When reading library configurations, always verify parameter names and how attempts are counted.

## 3. How Does an Overload Spiral Form?

Typical sequence of events:

1. A dependent service starts slowing down due to CPU, connections, pools, disk, or a network issue.
2. Wait times rise; clients time out and re-send requests while prior calls may still be executing.
3. Retries increase request count, open connections, and queued tasks, slowing the dependency down further.
4. More clients time out, triggering even more retries. If clients share identical retry schedules, they create synchronized load spikes.
5. Queues, thread pools, connection pools, and upstream services run out of resources; failures spread across multiple layers.

```text
Service slows down
    ↓
Timeouts / 503s increase
    ↓
Clients retry more
    ↓
Traffic and in-flight requests increase
    ↓
Queues grow longer, system slows further
    └─────────────────── loops back to more Timeouts / 503s
```

Retries succeed for transient glitches when the system has spare capacity. Once the system is saturated, retries can turn local degradation into a **cascading failure**.

Timeouts are especially tricky: not receiving an answer **does not prove** the server failed to finish the operation. Retrying a payment command, order creation, or notification can duplicate side effects without deduplication protection.

## 4. Design Principle: One Retry Owner for a Synchronous Chain

For a synchronous call path, designate clearly **which layer makes retry decisions**, and have the remaining layers return sufficiently descriptive errors to that layer. The owner could be the client closest to the fault, a service integration adapter, or an orchestrating layer with full business context. There is no single fixed position right for every system.

Example policy:

```text
API Gateway → Order Service → Inventory Service → Database
  no retry      retry max 2 times      no retry at DB client layer
                for Inventory call
```

In this example, the Order layer owns retries for the Inventory call. Internal proxies, SDKs, and clients must not silently add extra retries for the same operation. If the Database layer has specialized retries for specific transaction errors, account for them in the overall budget or isolate them as a distinct operation with explicit justification.

Do not interpret the "single owner" principle as banning all retries across the system. The objective is to **prevent nested retry loops lacking a shared budget**. Different branches and operation types may need different strategies, but you must know the maximum call count reaching the end of the chain.

A retry design document should specify:

| Decision | Question to Answer |
| --- | --- |
| Placement | Which component owns retries? |
| Conditions | Which errors are genuinely transient, and which operations are safe to repeat? |
| Limits | How many max attempts and total extra retries are permitted in the system? |
| Timing | What are the overall deadline and per-attempt timeout? |
| Pacing | How are backoff, jitter, and `Retry-After` handled? |
| Protection | Where do circuit breakers, concurrency limits, and load shedding operate? |
| Observability | Who measures retry count, retry ratio, and amplification factor? |

## 5. Retry Only When Both Technical and Business Conditions Hold

The retry decision must weigh **error + operation type + system state + remaining time**, not just an HTTP status code.

| Situation | Handling Approach |
| --- | --- |
| Transient connection errors, temporary DNS/transport glitches, connection reset | May retry with bounds if operation is safe and deadline permits. |
| HTTP 502/503/504 | May retry under control; if widespread or upstream is overloaded, throttle retries and open breaker as needed. |
| HTTP 429 | Respect `Retry-After` if provided, while checking deadline and budget; do not create bursts. |
| HTTP 500 | Do not automatically treat every 500 as transient; rely on API contracts and side-effect awareness. |
| HTTP 400/401/403/422 | Usually input, auth, permission, or business errors; repeating the same request will not fix them. |
| HTTP 404 | Usually do not retry; eventual-consistency exceptions must be explicitly documented per API. |
| HTTP 409 | Analyze version/state conflict; do not blindly retry the exact same command. |
| Client timeout / lost response | Server-side execution outcome is **unknown**; retry only if idempotency safety is in place. |
| Dependency persistently overloaded | Favor fail fast, circuit breakers, admission control, or bounded queues. |

**Idempotency** is the property that repeating the same operation does not multiply its business effect. Read-only `GET`s are usually safe to retry; `PUT` or `DELETE` may be idempotent by API contract; `POST` creating side effects should only be retried when the application implements matching deduplication. Do not rely on the HTTP verb alone while ignoring the actual implementation.

Payment example:

```http
POST /payments
Idempotency-Key: order-8472-payment-v1
Content-Type: application/json

{"orderId":"8472","amount":250000,"currency":"VND"}
```

The client keeps the **same** `Idempotency-Key` across attempts of the **same logical operation**, never generating a new key on each retry. The server persists state and result by key durably and handles concurrency safely; if the request already succeeded, duplicates return the appropriate stored result instead of charging again. Key scope, TTL, and mismatched payloads under the same key must be explicitly defined. Sending the header from the client without server support does not provide idempotency.

## 6. Deadlines and Timeouts: Never Let Each Layer Reset the Clock

A **timeout** bounds how long a single call waits. An **end-to-end deadline** is the latest moment the overall request remains valid. A flow past its deadline should not start new retries even if attempts remain.

Suppose the total response budget is 800 ms. If Gateway already spent 200 ms, Order has at most about 600 ms left for remaining work, not a fresh 800 ms allowance. When Order calls Inventory, it must reserve time to process the response and reply upstream.

```text
Total budget:                   800 ms
Spent in prior steps:           200 ms
Remaining at Order:             600 ms
Inventory call timeout:         min(configured timeout, remaining time)
After call + backoff:           recompute remaining time before retrying
```

Proper design requires:

- Recording the deadline or remaining budget at ingress and propagating it downstream via an agreed mechanism. gRPC has native deadlines; HTTP typically requires application headers or framework propagation.
- Using a monotonic clock to measure intervals within a process. If passing absolute timestamps across machines, account for clock skew and clamp client-supplied values.
- Configuring connect, read, overall call, and queue-wait timeouts per layer. A timeout does not necessarily cancel work already running on the server.
- Before every retry, checking remaining time, backoff delay, and minimum useful time for an attempt. If insufficient, stop.
- Avoiding "orphan" calls that keep consuming resources after the caller gave up, wherever protocols and libraries support cancellation.

**Anti-pattern example:** 4 layers, each independently waiting 2 seconds and retrying 3 times, while the user's HTTP request must finish within 1 second. Later attempts have zero value to the user yet still generate load.

## 7. Exponential Backoff and Jitter: Spreading Out Attempts

**Exponential backoff** increases wait times between retries—for example, 100 ms base, then 200 ms, 400 ms, capped at 800 ms. This gives dependencies breathing room to recover. Yet if thousands of clients fail at once and all wait exactly 100 ms, then 200 ms, they still wake up together (thundering herd).

**Jitter** adds randomness to spread attempts out. With *full jitter*:

```text
retryIndex = 0 for the first retry
cap = min(maxBackoff, baseBackoff × 2^retryIndex)
delay = random(0, cap)
```

Java 21 example illustrating the wait calculation for non-negative `retryIndex`:

```java
import java.util.concurrent.ThreadLocalRandom;

public final class BackoffPolicy {
    private BackoffPolicy() {}

    public static long fullJitterMillis(int retryIndex) {
        long baseMillis = 100L;
        long maxMillis = 800L;
        long exponential = baseMillis << Math.min(retryIndex, 20);
        long cap = Math.min(maxMillis, exponential);
        return ThreadLocalRandom.current().nextLong(cap + 1);
    }
}
```

This is a delay calculator, **not** a complete retry policy. In reactive/non-blocking applications, schedule delays asynchronously instead of calling `Thread.sleep` on an event loop. Enforce retry caps and deadlines independently of backoff; randomization does not permit infinite retries.

When the server returns `Retry-After` (in seconds or a valid HTTP date), clients should honor it within the deadline, retry budget, and safety policy. If waiting per the header would exceed the deadline, stop early and return an appropriate error.

## 8. Retry Budgets: Controlling Total Extra Traffic

Capping at "max 3 attempts per request" is necessary but insufficient. If one million requests fail together, 2 retries each can still add two million extra calls.

A **retry budget** caps the *total number of extra retries* over a time window or via a token bucket. For example, if policy allows at most 10% extra traffic and 1,000 original requests reach a downstream in a window, only about 100 extra retries are permitted in that window (depending on the budget accounting method). Initial attempts still pass through separate load controls. Do not treat 10% as a strict per-second guarantee if the token bucket allows bursts.

```text
Original requests to downstream in window:  1,000
Target extra retry ratio:                     10%
Corresponding retry budget:                   100
Total attempts under budget:                1,100
```

Implementation practices:

1. Maintain retry counters/tokens scoped per downstream or operation class; avoid sharing one giant budget across endpoints of unequal importance.
2. Consume tokens only when preparing to **retry**, not on the initial call.
3. If tokens run out, return a controlled error or designed fallback; do not "borrow" retries through another SDK.
4. Combine with per-request attempt limits, remaining time, and in-flight concurrency caps. A percentage budget alone cannot protect against excessive baseline load.
5. Distribute or partition budgets appropriately across multi-instance deployments; if each instance keeps a local budget, understand that aggregate bursts can exceed expectations.

A budget should not sustain a high retry rate when a backend is completely dead. Once the breaker opens, allow only a few probes in half-open instead of burning the entire budget hammering the backend.

## 9. A Safe Retry Decision Model

Recommended decision pipeline:

```text
Initial call
    |
    +-- Succeeded? --------------------------> Return result
    |
    +-- Failed
          |
          +-- Safe to repeat operation? ----- No --> Stop
          |
          +-- Transient recoverable error? -- No --> Stop
          |
          +-- Circuit breaker allows? ------- No --> Stop
          |
          +-- Under maxAttempts? ------------ No --> Stop
          |
          +-- Retry budget has tokens? ------ No --> Stop
          |
          +-- Deadline fits delay + call? --- No --> Stop
          |
          +-- Compute backoff + jitter, check Retry-After
          |
          +-- Wait non-blocking and retry
```

Language-agnostic pseudocode emphasizing decision order:

```text
deadline = monotonicNow() + endToEndBudget
maxAttempts = 3

for attempt from 1 to maxAttempts:
    remaining = deadline - monotonicNow()
    if remaining < minimumUsefulCallTime:
        return DEADLINE_EXCEEDED

    perAttemptTimeout = min(configuredAttemptTimeout, remaining)
    result = callDownstream(timeout = perAttemptTimeout)

    if result.success:
        return result

    if not isSafeToRepeat(operation, idempotencyKey):
        return result

    if not isTransient(result) or not breakerAllowsRequest():
        return result

    if attempt == maxAttempts:
        return result

    delay = chooseBackoffWithJitter(attempt - 1, result.retryAfter)
    remaining = deadline - monotonicNow()

    if delay + minimumUsefulCallTime >= remaining:
        return DEADLINE_EXCEEDED

    if not retryBudget.tryAcquireToken():
        return result

    awaitNonBlocking(delay)

return LAST_FAILURE
```

In production implementations, handle races between budget checks, deadline checks, and attempt execution; refund tokens if a retry never happens if required by your counter contract. The circuit breaker must wrap calls accurately and record failures per policy; decorator ordering (retry/breaker/timeout) changes how many requests actually go out. Count attempts near the transport layer so hidden attempts are not missed.

## 10. Retries Must Be Paired with Overload Protection

| Mechanism | Role | When Especially Useful |
|---|---|---|
| Circuit breaker | Pauses calls to heavily failing dependencies; allows limited probes during recovery. | Sustained errors, wasted connections, widespread 503s. |
| Bulkhead / concurrency limit | Bounds concurrent tasks, threads, or connections a dependency can occupy. | A slow downstream threatens to starve resources of other services. |
| Rate limiting / admission control | Throttles or defers traffic at entry, prioritizing critical work. | Offered load or bursts exceed sustainable capacity. |
| Load shedding | Rejects requests early under overload instead of queueing unboundedly. | Queues grow and latency escalates. |
| Bounded queue | Caps queue size, wait time, and overflow behavior. | Work can wait briefly but overflow must be bounded. |
| Deliberate fallback | Returns cached data, temporary status, or approved degraded flow. | When business rules permit reduced quality over extra retries. |

Ordering matters: not every request should enter a queue and then retry. When the backend is overloaded, responding fast with `429` or `503` and appropriate metadata is often better than holding connections open. Clients must still obey their budgets; `Retry-After` is not permission to ignore limits.

**A circuit breaker does not replace idempotency.** A breaker reduces load on a failing service; when a command with side effects is retried, preventing duplicate execution remains the responsibility of the business protocol.

## 11. Real-World Scenario: Checkout Calling Payment and Inventory

Suppose the flow is:

```text
Client → Checkout API → Payment Service
                    └→ Inventory Service
```

An acceptable policy:

- Checkout sets an overall deadline, e.g., 900 ms for the synchronous request; each downstream call receives only the remaining time.
- Checkout only retries **inventory reads** on transient errors within total bounds, e.g., max 2 attempts; default HTTP clients, proxies, and child services do not repeat the same call.
- For **payment writes**, Checkout does not retry on timeout alone unless an idempotency contract is in place; once a durable key and status lookup exist, it applies a bounded retry or status query policy.
- Payment Service checks `Idempotency-Key` on arrival and serializes/synchronizes duplicate processing to avoid double charging.
- Inventory and Payment have separate concurrency limits; Payment has a breaker and a way to report a "verifying" status if the payment result is unknown.
- Retry budgets are isolated per dependency so an Inventory incident does not exhaust the budget allocated for Payment.

Subtle point: after timing out on Payment, a "failed" response from Checkout may be wrong if Payment actually committed. Represent an **unknown/pending reconciliation** state or query status by operation ID; never automatically treat it as "unpaid" and issue a fresh payment command.

For asynchronous queue processing, brokers can redeliver and workers can retry. Set requeue limits, backoff, dead-letter queues, and idempotent consumers; never combine unbounded HTTP retries with unbounded broker redelivery. Queues only shift load in time; they do not eliminate the need for load control.

## 12. Observability to Catch Amplification Before It Becomes an Incident

Track at minimum per downstream and operation class:

| Metric | Meaning |
|---|---|
| `incoming_requests_total` | Incoming/original requests; serves as denominator for a clearly defined scope. |
| `outbound_attempts_total` | Total actual calls sent downstream, including the first attempt. |
| `retries_total` | Extra attempts; break down by reason and outcome. |
| `retry_budget_denied_total` | Times a retry was wanted but denied by the budget. |
| `downstream_inflight`, `queue_depth` | Waiting load and active requests, revealing resource buildup. |
| `timeout_total`, `http_429_total`, `http_503_total` | Error/throttling signals; inspect alongside latency and saturation. |
| `circuit_breaker_state` | Active protection state: closed/open/half-open. |
| `request_duration` (p95/p99) | End-to-end latency; retries can "save" success rate while violating SLOs. |

In a flow with one baseline call per request, you can define:

```text
retry_ratio = retries_total / original_outbound_calls_total

amplification_ratio = outbound_attempts_total / original_outbound_calls_total
                    = 1 + retry_ratio
```

These metrics apply within the **same scope and measurement window**; if there is fan-out, batching, or requests that legitimately spawn multiple work items, define `original_outbound_calls` against the business baseline rather than blindly dividing all DB calls by Gateway incoming requests.

Distributed traces should record a span for each actual attempt capturing attempt index, reason, remaining deadline, backoff, retry owner, and retry budget decision. Use a trace ID or operation ID to link requests across layers. Avoid high-cardinality tags (user ID, order ID, raw URL, tokens) in metrics; also never log secrets or full request bodies.

A practical warning sign is **`outbound_attempts` growing faster than `incoming_requests`** while p99 latency and in-flight counts climb; at that point, adding more retries usually makes things worse.

## 13. Fault and Load Test Scenarios

Do not just test a single isolated request succeeding on retry. Test the system under concurrent load with deliberate fault injection:

1. **Transient error:** downstream returns one `503` then succeeds. Verify attempt count, delays, and recovery rate.
2. **Sustained error:** downstream always returns `503`. Verify all requests stop within the deadline, and breakers and retry budgets block extra traffic.
3. **Synchronized failures:** many clients time out at once. Verify jitter spreads retry times and concurrency stays bounded.
4. **429 with `Retry-After`:** client honors the guidance but stops if waiting exceeds the deadline.
5. **Timeout after write:** server finishes Payment then drops the response. Resend with the same idempotency key and verify no duplicate charge occurs.
6. **Multi-layer retries:** enable simulated retries at proxy, SDK, and service to confirm the final config leaves only the intended retry owner active; count actual attempts reaching the leaf layer.
7. **Recovery after failure:** backend returns to normal. Verify half-open probes do not cause a synchronized wave and throughput ramps up safely.

In every scenario, measure total actual calls, success rate, p95/p99, rejected requests, queued/in-flight work, and recorded side effects. "All requests eventually succeeded" is not enough if achieved at the cost of missed deadlines or tenfold load amplification.

## 14. Responding When a Retry Storm Is Happening

When monitoring reveals retry-driven load amplification:

1. **Locate the source of amplification:** separate incoming traffic from attempts originating at gateways, services, SDKs, and proxies using metrics and traces.
2. **Cut non-essential retries:** lower `maxAttempts`, shrink retry budgets, or disable retries for unsafe operations through controlled configuration changes.
3. **Shed or block load at the right place:** circuit breakers, load shedding, concurrency limits, queue caps, and prioritizing critical traffic.
4. **Protect business data:** preserve idempotency keys and do not reissue payment/write commands when outcomes are unknown.
5. **Recover gradually:** allow few probes, ramp traffic up slowly, and watch saturation and p99 before fully reopening.
6. **Post-incident review:** measure the amplification factor, locate nested retries, fix mismatched timeouts and missing deadlines/budgets, and align retry contracts across service-owning teams.

Adding replicas may be needed if true capacity is lacking, yet it cannot replace stopping a self-amplifying retry loop. Scaling slower than the retry storm or pushing more load onto a shared bottleneck may not improve matters at all.

## 15. Practice Exercises

**Exercise 1 — Worst-case load.** A request traverses 3 synchronous layers. Each layer has `maxAttempts = 4`, including the first call. There are no deadlines, breakers, or budgets. Compute how many times the leaf layer can be called if every attempt fails. With 200 incoming requests/s, determine the upper bound on calls/s hitting the leaf layer. Hint: multiply attempts across layers; this is a worst-case hypothetical bound.

**Exercise 2 — Fixing configuration.** System A → B → C has 3-attempt retries at A and B; the SDK from B to C also retries 3 attempts. Propose a single retry owner, a 700 ms deadline, a retry budget threshold, backoff with jitter, and breaker trip criteria. Show how to disable unintended retries in proxies/SDKs.

**Exercise 3 — Business safety.** Checkout calls Payment and times out right after Payment commits. Specify the idempotency key contract, result storage, status lookup, and handling of two concurrent requests with the same key. Explain why generating a new key per retry can create duplicate transactions.

**Exercise 4 — Measurement.** An operation has 10,000 original calls and 800 extra attempts in the same window; compute the retry ratio and amplification ratio. If the architecture also has a legitimate fan-out of 2 downstream calls per original call, propose an appropriate denominator so fan-out is not mistaken for retries.

## 16. Takeaways

- **Retries are extra load** and must be managed as a finite resource.
- **Nested attempts multiply**; designate a single retry owner and eliminate hidden retries.
- **Bound all four dimensions:** error/business eligibility, attempt count, retry budget, and deadline.
- **Backoff with jitter** spreads attempts; **circuit breakers and load shedding** protect backends during sustained errors.
- **A timeout does not prove an operation did not happen**; side-effecting commands require idempotency or status verification.
- **Measure actual downstream attempts**, compare against business baselines, and fault-test under load before trusting a configuration.

A well-designed retry strategy improves completion rates on transient glitches while respecting load limits, time budgets, and business correctness even in the worst system states.

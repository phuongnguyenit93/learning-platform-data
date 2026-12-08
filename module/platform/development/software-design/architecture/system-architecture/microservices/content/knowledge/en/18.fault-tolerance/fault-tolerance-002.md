# Designing Timeout Budgets Along the Request Path

In a microservices architecture, a single HTTP request may pass through an API Gateway, multiple services, databases, and external systems. If each component picks its own timeout without considering the remaining time for the overall request, the system may keep doing work after the user has already given up, retry too many times, or hold resources for results that no longer have value.

A **timeout budget** is a finite amount of time allocated to the entire path of a request, distributed and updated as the request moves through each step. Good design starts from the **end-to-end deadline**, then bounds each operation according to the **actual remaining time**.

## 1. Learning Outcomes

After this lesson, you will be able to:

- Distinguish between latency SLO, timeout, deadline, budget, cancellation, and retry budget.
- Map the actual path of a request, identifying sequential branches, parallel branches, and the critical path.
- Calculate per-hop budgets, including queueing, connection acquisition, retries, and safety margins.
- Propagate deadlines across service boundaries and force downstreams to stop when results are no longer useful.
- Design sensible timeouts for HTTP/gRPC, databases, gateways, and asynchronous tasks.
- Read traces, metrics, and test results to detect overlapping timeouts or budget exhaustion.

## 2. Start with the End-to-End Requirement

Suppose the `POST /orders` API follows this path:

~~~text
Client App
    |
    v
API Gateway
    |
    v
Order Service -- auth/order validation
    |
    +------> Inventory Service -----+
    |                              |
    +------> Pricing Service -------+  (two parallel calls)
    |
    v
Payment Service -> payment provider
    |
    v
Order Database
    |
    v
Return response
~~~

Users care about the time **from sending the request until receiving the response**. Whether Inventory responds in 200 ms or Payment responds in 350 ms only matters within that overall limit. Each component's timeout must serve the end-to-end limit while also protecting that component's own resources.

You need to measure and document:

1. **Start point:** e.g., when the gateway receives the request; if measuring the SLO from the client side, include the network time between client and gateway.
2. **End point:** response completion or request expiration/cancellation.
3. **Commitment target:** e.g., 99% of valid requests complete within 1,000 ms over a defined measurement window.
4. **Execution limits:** e.g., client waits at most 1,000 ms, gateway allows at most 900 ms, Order Service executes for at most 800 ms.

**A latency SLO is not a timeout.** An SLO describes the distribution of outcomes the system aims for; a timeout is a stopping point to avoid waiting too long. Setting a 900 ms timeout does not automatically make p99 latency equal 900 ms, and a fast error response still fails the success objective.

## 3. Master the Core Concepts

| Concept | Meaning | How It Is Used |
|---|---|---|
| **Timeout** | Maximum duration an operation is allowed to wait, usually measured from when the operation starts. | `connectTimeout = 100 ms`, `requestTimeout = 220 ms`. |
| **Deadline** | The latest point in time at which a result is still acceptable. | The request must finish before the deadline received from upstream. |
| **Remaining budget** | Time left until the deadline at the exact moment a decision is made. | Every downstream call must recompute this rather than using values from the start of the request. |
| **Reserve / safety margin** | Time kept aside for serialization, response writing, cleanup, jitter, and variance. | Never give 100% of remaining time to a single call. |
| **Cancellation** | Signal to stop work when the client cancels or the deadline expires. | Abort in-flight calls, release connections/workers, and avoid late writes. |
| **Retry budget** | The portion of time and attempt count still permitted for retries. | A retry is only issued if enough time remains for backoff, the new attempt, and the response. |

There are two distinct layers of limits:

- **Request deadline** ensures work does not drag on indefinitely along the business path.
- **Local timeouts** protect each dependency from abnormal waits: acquiring a pooled connection, DNS/TCP/TLS, reading data, database locks, external service calls, etc.

An HTTP call with a 200 ms total timeout may still need a shorter connect timeout and a separate pool-wait limit. Exact names and scopes vary by HTTP client, driver, and proxy; verify when each timer starts and which phases it covers.

## 4. Map the Path and Find the Critical Path

Before allocating time, break the request into steps:

- **Sequential:** the next step starts only after the previous step finishes; their durations add up.
- **Parallel:** branches run concurrently and all must complete before proceeding; duration is roughly the slowest branch plus coordination overhead.
- **Conditional:** some branches only execute for certain request types or states; budget per scenario.
- **Off the response path:** events, logs, or background jobs can run asynchronously; avoid accidentally making the response depend on them.

With two parallel calls `Inventory` and `Pricing`:

~~~text
T_path ≈ T_gateway + T_validate
       + max(T_inventory, T_pricing) + T_join
       + T_payment + T_database + T_response
~~~

If Inventory has a 210 ms budget and Pricing has 160 ms, and both truly start concurrently, they do not sum to 370 ms on the critical path. However, they still simultaneously consume threads, sockets, connection pools, CPU, and downstream capacity. If one branch has to wait on a pool or runs after the other, the parallelism assumption no longer holds.

**Probabilistic note:** summing per-hop p99s does not yield the end-to-end p99. Latencies across hops can be correlated, and fan-out increases the chance of hitting a slow branch. Use real traces, histograms, and load tests to evaluate end-to-end distributions; a budget table is a limit-design tool, not a proof of SLO compliance.

## 5. Example Allocation of a 900 ms Budget

Suppose the gateway allocates at most **900 ms** for backend processing, with the stages below. These values are design assumptions that must be calibrated with measurements:

| Stage | Budget Cap | Relationship |
|---|---:|---|
| Gateway: auth, routing, request prep | 50 ms | Sequential |
| Order Service: business validation | 60 ms | Sequential |
| Inventory Service | 210 ms | Parallel with Pricing |
| Pricing Service | 160 ms | Parallel with Inventory |
| Payment Service, including network/provider wait | 260 ms | After fan-out |
| Order Database save, including pool/query/commit wait | 130 ms | After Payment |
| Prepare and send response | 40 ms | Sequential |
| Reserve for variance, forwarding, and cancellation | 100 ms | Dedicated margin |

Critical path when the two branches run in parallel:

~~~text
50 + 60 + max(210, 160) + 260 + 130 + 40 + 100
= 850 ms

Gateway budget: 900 ms
Unallocated buffer: 50 ms
~~~

This shows the design **can theoretically fit** within 900 ms in terms of upper bounds; it does not mean every request will take these exact durations. When actual time spent in early steps exceeds expectations, downstream hops receive less time. Never keep granting a fixed 210 ms or 260 ms when the overall deadline is nearly exhausted.

If a stage takes longer than its allocated budget, the usual options are optimization, deliberate limit adjustment, or returning a business-approved degraded/fallback result. Do not arbitrarily raise all timeouts, as that easily saturates resources and merely pushes the timeout to an outer layer.

### Nested Timeout Structure

A typical configuration has this relationship:

~~~text
Client total:           1,000 ms
  Gateway upstream:       900 ms
    Order request:        800 ms
      Downstream call: min(hop cap, remaining - reserve)
~~~

These are **independent caps by observation point**, not additive layers. You must account for client-to-gateway overhead and leave room for the gateway to emit an error response before the client times out. If a load balancer or service mesh enforces a smaller limit, that becomes the effective limit and must be included in the diagram.

## 6. Use a Single Deadline and Allocate Dynamically at Each Hop

Create the deadline at an ingress point you control. Before every operation, recompute the remaining time. Basic rule:

~~~text
remaining = request_deadline - now

usable = remaining - reserve_for_return_and_cleanup

hop_timeout = min(hop_policy_cap, usable)

if usable <= 0 or hop_timeout < minimum_useful_time:
    fail fast / return valid fallback / cancel request
else:
    execute call with hop_timeout
~~~

Where:

- `hop_policy_cap` is the limit configured for that dependency's characteristics; e.g., Inventory max 220 ms, Payment max 300 ms.
- `reserve_for_return_and_cleanup` is the time kept to handle results or errors, build the response, and release resources.
- `minimum_useful_time` avoids starting operations that cannot possibly finish in the few milliseconds left.
- `remaining` is **never reset** to the initial budget at each service.

For example, Payment Service has a local cap of 300 ms, but the request only has 170 ms left and must keep 40 ms for recording the result and responding. The actual timeout for the Payment call is at most **130 ms**, even though Payment's configuration allows 300 ms.

If a downstream has a lower timeout policy, the downstream may stop earlier. Conversely, a downstream should never extend a deadline received from upstream.

### Relative vs. Absolute Deadlines Over the Network

Within **the same process**, measure elapsed time with a monotonic clock such as `System.nanoTime()` in Java; never use `System.currentTimeMillis()` to compute elapsed time because the system wall clock can be adjusted.

Across **different machines**, never pass `nanoTime` values directly because machines do not share the same epoch. Options include:

- **gRPC:** deadlines/call timeouts are managed by the library; gRPC natively propagates per-call deadlines on the wire. Verify propagation and cancellation settings for your framework.
- **Internal HTTP:** define an explicit header contract, such as `X-Request-Deadline-Epoch-Ms` with bounded trust and clock-skew tolerance, or pass remaining budget accounting for transit time. Custom headers are **not a universal HTTP standard**.
- **At ingress:** enforce a local cap even if the client sends a far-future deadline or invalid value; only trust deadline headers from authenticated gateways or internal services.

Absolute deadlines avoid per-hop resets cleanly but are sensitive to clock skew between hosts. Remaining duration avoids clock synchronization issues, but if hops re-grant the full received TTL, transit latency can accumulate. You need a consistent propagation contract, trace-based verification, and clock-skew safeguards when using absolute deadlines.

## 7. Java Example: A `TimeBudget` Object Inside a Service

The snippet below illustrates a **local budget** in Java 21. One instance is created when a request arrives; do not serialize `deadlineNanos` across machines.

~~~java
import java.time.Duration;

public final class TimeBudget {
    private final long deadlineNanos;

    private TimeBudget(Duration total) {
        if (total.isZero() || total.isNegative()) {
            throw new IllegalArgumentException("total must be positive");
        }
        // Practical budgets are bounded to a few seconds.
        this.deadlineNanos = System.nanoTime() + total.toNanos();
    }

    public static TimeBudget start(Duration total) {
        return new TimeBudget(total);
    }

    public Duration remaining() {
        long nanos = deadlineNanos - System.nanoTime();
        return Duration.ofNanos(Math.max(0L, nanos));
    }

    public Duration forCall(Duration hopCap, Duration reserve) {
        if (hopCap.isZero() || hopCap.isNegative() || reserve.isNegative()) {
            throw new IllegalArgumentException("invalid budget parameters");
        }

        long usableNanos = remaining().toNanos() - reserve.toNanos();
        if (usableNanos <= 0) {
            throw new IllegalStateException("request deadline exceeded");
        }
        return Duration.ofNanos(Math.min(usableNanos, hopCap.toNanos()));
    }
}
~~~

Usage when calling a downstream with the Java HTTP Client:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

TimeBudget budget = TimeBudget.start(Duration.ofMillis(800));

HttpClient client = HttpClient.newBuilder()
    .connectTimeout(Duration.ofMillis(100))
    .build();

Duration inventoryTimeout = budget.forCall(
    Duration.ofMillis(220),  // Inventory policy cap
    Duration.ofMillis(80)    // reserve for remaining steps
);

HttpRequest request = HttpRequest.newBuilder()
    .uri(URI.create("http://inventory.internal/items/42"))
    .timeout(inventoryTimeout)
    .GET()
    .build();

HttpResponse<String> response = client.send(
    request, HttpResponse.BodyHandlers.ofString()
);

// Before the next call, you must invoke budget.forCall(...) again.
~~~

This is a single-flow example, not a complete framework: real systems need dedicated deadline exception types, response mapping, context propagation, unsafe-retry prevention, and task cancellation on client disconnect. `HttpRequest.timeout` bounds the client-side HTTP request duration; connect timeouts and pool constraints must be evaluated separately per library.

**Never reuse a precomputed `Duration` across calls.** If Inventory already took 190 ms, that elapsed time must be deducted from the budget before calling Payment or the database.

## 8. Propagating Deadlines Across Microservices

At each service, follow this cycle:

1. **Receive:** read the deadline from a trusted context; validate the value and clamp it to the service's own cap.
2. **Initialize local budget:** convert the received deadline into remaining duration using the process's monotonic clock.
3. **Check before work:** if already expired, fail fast and avoid calling dependencies.
4. **Forward:** send the appropriate limit to downstream services and set the effective client timeout from remaining time.
5. **Parallel waits:** use a shared deadline for fan-out groups; a slow branch must not starve other branches uselessly.
6. **Finish:** complete the response before the deadline; on error, timeout, or client cancellation, propagate cancellation signals to still-running tasks.

**Fan-out example:** Inventory and Pricing are called concurrently. If Inventory fails after 90 ms so the order cannot proceed, cancel Pricing if its result is no longer needed. If Pricing has a business-approved cache or fallback, a backup price may be returned; explicitly mark it as a degraded response rather than silently assuming data is always fresh.

With Spring WebFlux/Reactor, the `timeout(Duration)` operator bounds a publisher and propagates cancellation down the subscription. However, verify that the HTTP client/driver actually stops I/O on cancel. With `CompletableFuture`, `orTimeout` or `cancel` does not automatically guarantee that underlying sockets or server-side queries stop running. Verify cancellation behavior at every layer.

## 9. Coordinating Timeouts with Retries, Backoff, and Circuit Breakers

Retries consume additional budget and add load right when a downstream may already be slow. Only retry when **time remains**, the error is **likely transient**, and the operation is **safe to repeat**.

Minimum condition:

~~~text
remaining > reserve
          + estimated_backoff
          + minimum_useful_next_attempt
~~~

If 420 ms remain and 80 ms is reserved for the response, only 340 ms are available for retrying. Two 150 ms attempts with a 20 ms backoff take at most 320 ms; two 180 ms attempts plus a 25 ms backoff total 385 ms, exceeding the usable budget. In real execution, recompute `remaining` right before each attempt because other overhead also elapses.

Design tips:

- **Cap retry count** and total duration; prevent every layer in Gateway → Order → Payment from retrying independently and causing request amplification.
- **Backoff with jitter** reduces synchronized retry waves; backoff itself must stay within the deadline.
- **Never blindly retry commands with side effects.** For payments, a timeout can occur after the provider already recorded the transaction. Use idempotency keys, status lookups, or reconciliation per provider contract before deciding to retry.
- **Circuit breakers** fail fast when a dependency fails repeatedly; **bulkheads** cap queued/in-flight requests; **rate limits** shed incoming pressure. They complement deadlines rather than replacing them.
- **Hedging** (sending an extra parallel request) can reduce tail latency for certain read-only workloads, but significantly increases load; bound it tightly and only use it on idempotent operations where the losing branch can be canceled.

Too low a timeout causes false timeouts and unnecessary retries; too high a timeout creates queue backlogs, pool exhaustion, and cascading failures. Choose values from latency histograms, failure cost, capacity, and API goals, then refine using measurements.

## 10. Aligning with Gateways, Service Meshes, and HTTP Clients

A single request can pass through multiple independent timeout layers:

~~~text
Mobile/Web client
    -> CDN / Edge / Load Balancer
    -> API Gateway / Service Mesh
    -> Service HTTP client
    -> Downstream server
    -> Database client
~~~

Document configurations by **timeout name and measurement scope**, not just millisecond numbers. Common variables to check:

| Location | Limit Type | What to Verify |
|---|---|---|
| Client | Total response wait time | Does it time out before the gateway can report an error? Does it support request cancellation? |
| Gateway/proxy | Upstream response timeout, idle timeout, route timeout | Is the limit for the whole request or for periods with zero bytes transferred? Are default retries enabled? |
| HTTP client | Connection/pool wait, connect, TLS, request/response/read timeout | Which limits include pool wait? Do they include body reading time? |
| Service execution | Business deadline, async task timeout | Is the deadline propagated across threads/contexts and checked before side effects? |
| Database | Pool wait, query/statement timeout, lock timeout, transaction timeout | Do transactions/locks actually abort when the client times out? |
| External provider | Timeout contract, idempotency, and transaction state | Upon timeout, could the action already have succeeded at the provider? |

For instance, on proxies, an **idle timeout** may reset whenever bytes flow, so it does not guarantee the entire request stops after an absolute duration. When a hard deadline is needed, configure an overall request limit rather than relying solely on idle or read timeouts.

Do not confuse error codes: HTTP 504 typically indicates a gateway/proxy timeout waiting for upstream; 408 refers to a server timeout receiving the request; an actively canceled client may yield no complete HTTP response. Internally you can map these to domain error codes. With gRPC, distinguish `DEADLINE_EXCEEDED` and `CANCELLED` when recording causes; the server may have already executed side effects before observing the deadline.

## 11. Budgets for Databases and Queues

Database time is not just SQL execution time:

~~~text
T_db = connection pool wait + lock wait + query execution
     + data transfer + commit/rollback/cleanup
~~~

If the DB call budget is 130 ms while the pool allows a 500 ms wait, the effective timeout is broken before SQL even starts. Set consistent bounds on pool wait, query duration, locks, and transactions; lower-layer limits must not exceed the remaining time the request can actually tolerate.

When the application times out or cancels a request, do not assume the database has rolled back or stopped the query. Verify transaction semantics, statement cancellation behavior, and commit status before attempting any retry.

**Synchronous queues:** time spent waiting in a queue must be subtracted from the deadline. A worker picking up an already-expired job should drop it or handle it per the failure contract rather than running it just because it was dequeued.

**Durable asynchronous workflows:** background jobs accepted by the user may require their own SLA and deadline (minutes or hours) and should not inherit the short HTTP timeout of the initial request. Return an acceptance code with a job ID, then apply a separate budget/TTL and retry policy for that workflow. Decoupling request-response from background execution must be an explicit business decision.

## 12. What Should the System Do When the Budget Runs Out?

No single action fits every API. Decide upfront by business type:

- **Fail fast:** do not start new work when `remaining` is too small; return a standard error and record deadline expiration as the reason.
- **Fallback/degrade:** serve cached/stale data or omit non-essential suggestions if permitted by the API contract; mark as degraded, bound staleness, and never hide critical inaccuracies.
- **Cancel propagation:** send cancellation signals down supported HTTP calls, coroutines/reactive streams, tasks, and DB queries; release pools and semaphores.
- **Unknown outcome:** for writes or payments, a timeout does not prove failure. Use idempotency keys, transaction status checks, and reconciliation.
- **Stop doing wasted work:** inability to send a response or client disconnect must be observed and handled, except for mandatory cleanup/compensation.

A server trying to send a response after the client has already timed out wastes resources and can produce confusing results if the client retries. The design must make late-finishing requests and their side effects observable.

## 13. Observing via Metrics, Traces, and Logs

A budget table is only valuable when verified against the live system. For each request, collect:

- **End-to-end latency:** histograms by API, success/failure outcome, and p50/p95/p99 percentiles measured from the same observation point.
- **Remaining budget:** at ingress, before/after major hops, and remaining time when deciding on fallback or retry.
- **Per-layer timeouts:** gateway, connect, pool wait, dependency, DB statement, deadline exceeded, and client cancellation.
- **Retries:** attempt count, backoff, retry reason, and requests rejected due to insufficient budget.
- **Resources:** active requests, thread/connection pool saturation, queue wait, error rate, CPU, and tasks continuing after client cancellation.
- **Business correctness:** unknown payment outcomes, duplicate requests, reconciliation counts, and degraded responses.

In distributed tracing, a trace can look like:

~~~text
POST /orders      [0 ....................................... 900 ms]
  auth            [0 .. 42]
  validate        [43 .. 95]
  inventory       [96 ............... 286]
  pricing         [96 ........ 205]
  payment         [287 ..................... 535]
  database        [536 ............ 650]
  response        [651 ... 681]
  unused budget   [682 ................................. 900]
~~~

The timeline must come from actual timestamps rather than reconstructing it by summing span latencies. Attach custom attributes like `request.deadline_remaining_ms` and `dependency.timeout_ms` consistently across services; these are illustrative names, not standard OpenTelemetry semantic conventions. Never put high-cardinality fields like request ID or user ID into **metric labels**; use traces and logs to correlate individual requests.

When a trace shows the Gateway timing out at 900 ms while Order keeps running until 1,800 ms, the problem is not a missing Gateway timeout; inspect propagation, cancellation, and downstream deadline enforcement.

## 14. Testing the Design Before Production

Meaningful tests must cover **remaining time** and behavior when limits are hit:

| Scenario | Expectation |
|---|---|
| Simple request, fast downstreams | Completes normally without waiting for the full timeout before returning. |
| Inventory hits cap slowly, Pricing fast | Inventory is bounded; Pricing does not reset the overall deadline. |
| Early stages take too long | Payment/DB receive a correspondingly smaller timeout, or are skipped if usable budget is insufficient. |
| Client cancels mid-flight | Cancellable work stops; resources are released. |
| Retry with low remaining budget | No new attempt starts if backoff, attempt time, and reserve no longer fit. |
| DB pool congested or long lock | Wait time counts against the budget; does not block indefinitely past the deadline. |
| Gateway times out before service | Service detects deadline/cancellation and stops wasted work. |
| Payment timeout with unknown outcome | Does not record a definite failure or retry into a duplicate charge. |
| High fan-out or simultaneously slow dependencies | Load is bounded, no retry storm occurs, and tail latency and errors are clearly observable. |

Use a fake clock or clock abstraction for deterministic budget logic; use integration/load tests with latency injection to test real-world I/O, pools, and cancellation. Compare results under normal and high load; p99 shifts dramatically as queueing grows.

## 15. Common Design Mistakes

1. **Every hop gets the same 1-second timeout:** a request across multiple sequential hops can take many seconds. Fix with a shared deadline and remaining budget.
2. **Summing all parallel branches:** leads to unnecessary over-allocation. Fix with critical-path modeling while also checking real resource contention.
3. **Timeout only at the gateway:** services keep working after the client has left. Fix with deadline propagation and cancellation.
4. **Ignoring pool/queue wait times:** total request time exceeds expectations even when queries or HTTP calls are short. Fix by starting the clock when waiting for resources begins.
5. **Retrying after timeout without checking the deadline:** adds load and risks duplicate side effects. Fix with retry budgets, idempotency, and outcome tracking.
6. **Increasing timeouts to mask bad p99:** requests hang longer and work piles up. Fix by investigating root causes of slowness, saturation, concurrency limits, and degradation options.
7. **Using wall clock to measure elapsed time in-process:** breaks on clock adjustments. Fix with a monotonic clock, and use cross-host deadlines only under contracts that account for clock skew.
8. **Assuming canceling a `Future` stops all work:** I/O or database queries may keep running. Fix by verifying driver/client behavior and tracking wasted work.
9. **Treating a write timeout as a guaranteed failure:** risks duplicate results. Fix with idempotency, status lookup, and reconciliation.
10. **Applying a single HTTP deadline to long-running background jobs:** jobs expire out of context. Fix with dedicated SLAs and deadlines for asynchronous processing.

## 16. Applying This to a Real API

**Step 1 — Choose targets:** define end-to-end SLOs by request class and identify existing client timeouts.

**Step 2 — Map dependencies:** diagram the request path with sequential/parallel branches, proxies, pools, DBs, and external APIs. Mark mandatory steps versus fallback-capable steps.

**Step 3 — Measure baseline:** collect latency histograms, error rates, queue waits, saturation, and traces at both typical and peak load. Never pick timeouts from averages alone.

**Step 4 — Establish the end-to-end deadline:** agree on where it starts, how it propagates, header trust boundaries, clock-skew limits, and expiration responses.

**Step 5 — Allocate along the critical path:** carve out reserves, set hop caps, connect/pool/query/lock timeouts, max retries, and minimum useful budgets.

**Step 6 — Enforce at each hop:** check remaining time before calling, cap the call at `min(cap, remaining − reserve)`, and cancel downstream work when the request ends.

**Step 7 — Test failure modes:** latency injection, lost responses, slow DB locks, connection exhaustion, retries, and client cancellation; measure both dropped requests and indeterminate side effects.

**Step 8 — Operate and refine:** break down deadline-exceeded errors by cause, adjust budgets as new data arrives, and watch for regressions after each change.

## 17. Scenario Exercise

A request has **620 ms** of deadline remaining at Order Service. It must reserve **70 ms** for persisting data and sending the response. Order calls Inventory (cap 260 ms) and Pricing (cap 180 ms) concurrently, then calls Payment (cap 300 ms). Assume coordination overhead is 20 ms.

**Questions:**

1. When the two branches run in parallel, what is the maximum duration of the fan-out group based on caps?
2. If Inventory finishes in 220 ms and Pricing in 150 ms, after 20 ms overhead how much usable time remains before Payment?
3. Should Payment automatically be granted the full 300 ms? If not, what formula determines its timeout?
4. If Payment is a transaction-creation call that times out with an unknown outcome, should you immediately retry with a new idempotency key?

**Self-check hints:** The parallel group takes `max(260, 180) = 260 ms` by cap; with actual measurements, `max(220, 150) + 20 = 240 ms` was spent, leaving 380 ms before reserve and **310 ms usable** after keeping 70 ms. Payment must still be bounded by the time remaining when it actually starts: `min(300 ms, remaining − 70 ms)`. Never use a new idempotency key for a blind retry of the same transaction; reuse the same key per contract and/or verify transaction status.

## 18. Conclusion

Designing timeouts in microservices is a problem of **controlling time along the entire request path**. Start from the end-to-end deadline, analyze the critical path, set aside a reserve, and recompute the remaining budget before each operation. Place explicit bounds on networks, pools, DBs, and retries; propagate cancellation signals to stop work that no longer has value; and inspect traces and metrics to confirm real behavior. A resilient system knows **when to stop**, **when to fall back**, and **when the outcome of an operation with side effects is still unknown**.

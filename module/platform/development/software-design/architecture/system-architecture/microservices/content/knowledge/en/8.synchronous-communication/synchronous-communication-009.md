# Request Aggregation and Bounded Parallel Execution

> **Topic:** Software Design Architecture → System Architecture → Microservices  
> **Knowledge Area:** Synchronous Communication

## 1. The Problem: One Response Requires Data from Multiple Services

In a microservices system, each service typically owns a slice of data and business rules. Yet a product page, order detail screen, or admin dashboard needs **one consolidated view** to display. If the client calls a string of services itself, the client must understand multiple endpoints, authentication schemes, error handling, and relationships across business domains.

One design approach introduces an **API Composition / Aggregator** or **Backend for Frontend (BFF)** layer that receives one request, calls the required services, and merges their results:

    Client
      |
      | GET /orders/8042/summary
      v
    OrderSummaryAggregator
      |----> OrderService       (order details)
      |----> PaymentService     (payment status)
      |----> ShippingService    (shipping status)
      '----> CustomerService    (customer details)
      |
      '---> SummaryResponse

Calls to other services carry network overhead, processing latency, and individual failure probabilities. If the aggregator executes every call **sequentially** despite independence, total latency can be large. Conversely, launching everything **in unbounded parallel** lets a traffic spike unleash thousands of internal requests, exhausting connection pools and overloading multiple services.

Thus the problem has two halves that must be solved together:

1. **Parallelize only genuinely independent tasks**, cutting wait time on the response path.
2. **Bound concurrency and resources**, ensuring a single request or traffic surge cannot bring down the system.

The goal is not spawning as many threads or futures as possible. The goal is achieving latency aligned with user-experience commitments, preserving data correctness, and protecting dependent services.

## 2. Three Dependency Relationships Between Calls

Before choosing parallel execution, understand the data and business relationships across steps.

### 2.1. Independent, Eligible for Parallel Execution

For example, `OrderSummary` has received an order ID and holds sufficient permissions to query `OrderService`, `PaymentService`, and `ShippingService` for read-only views keyed by that ID. When calls do not depend on one another's outputs, they can launch concurrently and merge upon completion.

    Start
       |--------- OrderService ---------|
       |------------ PaymentService ------------|
       |------ ShippingService ------|
       '--------------------------------------> Assemble response

In the ideal case, total duration of the parallel group approximates **the slowest finishing branch**, plus coordination and merging overhead.

### 2.2. Output-Dependent, Must Execute Sequentially

Suppose you must call `OrderService` to obtain the item list before knowing which IDs to pass to `Pricing`. Then `Pricing` must wait for `OrderService`'s output. Do not force both to start concurrently by guessing inputs.

    OrderService.getOrder(orderId)
              |
              v
    PricingService.quote(order.items, context)

Once the item list is known, however, subsequent independent calls can run together or be batched.

### 2.3. Partially Independent, Partially Dependent

In practice, many workflows form a **dependency graph (DAG)**:

    [Order] ---------------------> [Summary]
       |
       +----> [PriceQuote] ------> [Summary]

    [Shipping] ------------------> [Summary]
    [Payment] -------------------> [Summary]

`Order` must finish before `PriceQuote`, whereas `Shipping` and `Payment` can start immediately. A clean implementation splits execution into stages and awaits only the outputs each subsequent step genuinely needs.

**Note:** When two steps mutate or touch sensitive states like reserving stock, charging payments, and confirming orders, parallelism is not merely a threading question. You must define business invariants, consistency mechanisms, and plans for when one branch succeeds while another fails.

## 3. How Do Sequential and Parallel Execution Differ?

Suppose loading a screen requires three independent calls, whose observed durations on one run are:

| Service | Observed Duration |
| --- | ---: |
| OrderService | 80 ms |
| PaymentService | 140 ms |
| ShippingService | 110 ms |

If executed sequentially, total wait time across the three calls is roughly:

    80 + 140 + 110 = 330 ms

If started concurrently, without resource contention or dependencies:

    max(80, 140, 110) = 140 ms

End-to-end duration still includes auth, processing, scheduling, serialization, network, and merging overhead. These two calculations illustrate step relationships for one specific request—**they do not promise end-to-end p95 equals the max or sum of downstream p95s**. Percentiles must be measured over real distributions, accounting for correlation across branches.

Parallelism also does not eliminate resource costs. The same request still consumes three remote calls and may hold three connections simultaneously rather than one at a time. It is a trade-off between **latency** and **concurrent resource consumption**.

## 4. Why Is Unbounded Parallelism Very Dangerous?

A fan-out pattern typically takes the form:

    User requests × Downstream calls/request
      = Generated internal call volume

For example, 300 requests/second arriving at an aggregator, each calling 8 downstreams:

    300 × 8 = 2,400 remote calls/second

This is the total calls emitted if every request triggers all eight calls; actual target load varies by endpoint. If retries occur across multiple layers, call volume climbs even higher.

When each call holds resources longer because a downstream slows down, in-flight work grows. By Little's Law intuition, under near-steady arrival rates, work in the system approximates **arrival rate × residence time**. For example, a downstream serving 500 requests/second at 0.2 seconds each averages around 100 concurrent requests under steady-state assumptions.

If response time climbs to 1 second while traffic remains 500 requests/second, required concurrency jumps roughly fivefold. Without bounds, threads, connections, memory, and queues bloat; timeouts rise and provoke retries, spreading overload across the system.

### 4.1. Limits to Distinguish

- **Per-request parallelism limit:** how many concurrent tasks a single user request may launch at once.
- **Aggregator global limit:** total active tasks or connections across an entire instance.
- **Per-downstream limit:** total concurrent calls targeting `PaymentService`, `CatalogService`, or a third-party partner.
- **Queue limit:** how much work may wait in queues before being rejected.
- **Rate limit:** how many requests may start per unit time; distinct from concurrent in-flight requests.
- **Connection pool:** available connections and pending waiters; must match multiplexing and client type.

A 20-permit semaphore caps **tasks currently holding a permit**, not 20 requests/second. Conversely, a 200 requests/second rate limit does not keep concurrency low if every request takes several seconds.

### 4.2. Per-Service Limits Isolate Failures

Suppose Dashboard calls both Catalog and Payment. If Payment slows down, tasks waiting on Payment must not consume all resources and halt Catalog too. Use per-dependency **bulkheads** (semaphores, thread pools, or bounded connection pools) so one failing dependency cannot monopolize capacity.

In multi-replica systems, a 20-permit limit per instance does not mean 20 concurrent calls cluster-wide. With 6 replicas, theoretical concurrency reaches 120. Factor in cluster scale and real downstream quotas when selecting thresholds.

## 5. Designing an Aggregator Around Responsibilities

An aggregator primarily handles **querying and composition**. Before building one, decide:

1. Which use case does this endpoint serve: order overview, cart, user list, or dashboard?
2. Which fields belong to which service? Is the aggregator recomputing business rules owned by another service?
3. Which components are required for a valid response, and which may be absent?
4. When data from different services is sampled at slightly different instants, is that acceptable to users?
5. Do any fields hold sensitive information needing dedicated authentication and access control?
6. Can remote calls be reduced via batching or read projections before adding fan-out?

**Never turn an aggregator into a "super-service" owning every domain's rules.** If `PaymentService` owns deciding whether a transaction is refundable, the aggregator should read that decision from `PaymentService` or follow its published contract, rather than duplicating financial logic and deciding itself.

### 5.1. Response Structure Must Convey Data Meaning

Example response for an order screen:

    {
      "order": {"id": "8042", "status": "CONFIRMED"},
      "payment": {"status": "PAID"},
      "shipping": {
        "status": "UNAVAILABLE",
        "detailAvailable": false
      },
      "partial": true
    }

If `ShippingService` times out and shipping status is **optional** for viewing the order, the response can explicitly report shipping info unavailable rather than fabricating "not shipped". If `Payment` is required to confirm a critical action, never default to `"PAID"` or `"UNPAID"` when unknown.

The `"partial"` flag is meaningful only when the API explicitly documents which sections may be missing. A client can use it to show "Could not load shipping details, please retry", while never altering payment decisions from an incomplete reply.

## 6. Required vs. Optional: Choosing Error Policies

Classify every branch by business need.

| Category | Example | Applicable Policy |
| --- | --- | --- |
| Required | Order details when viewing an order by ID | On failure, endpoint fails or returns undetermined status |
| Required for decision | Payment status before allowing a refund | Never make decisions on missing data |
| Optional | Avatar, product recommendations, browsing history | Can return partial response flagging unavailable section |
| Cacheable | Product name/image on read screens, when business allows | Use cache with documented staleness bounds |
| Deferred load | Detailed shipping timeline on an overview screen | Return core data; client requests details on demand |

### 6.1. Fail-Fast Is Not Always Optimal

If `OrderService` fails, the response is meaningless, so stopping early saves resources. Yet if an optional branch disconnects, aborting all healthy branches needlessly degrades UX.

### 6.2. Partial Responses Require Explicit Contracts

Returning HTTP 200 with a body indicating partial unavailability is valid when **the endpoint's own semantics mean "fetch an overview that may be partial"**. For endpoints demanding completeness like "confirm payment eligibility", returning 200 with partial fake data is wrong.

Beyond schema, define stable error codes per section, cacheability, client retries, and authorization. Never represent unavailable data with stale values or `null` in ways clients could misread as real business state.

## 7. Overall Deadlines and Per-Branch Timeouts

Running calls in parallel cuts elapsed time, yet **every request still needs a finite time budget**.

Suppose the summary endpoint targets completion within 700 ms:

    Client request
       |
       |  60 ms: authentication, input validation
       | 450 ms: run required branches concurrently
       | 120 ms: merge data, serialize, return
       |  70 ms: safety margin
       v
    Total budget: 700 ms

These figures are illustrative. Production designs must rely on SLOs, real measurements, load profiles, payload sizes, and dependency p95/p99 latencies.

A classic mistake is granting 700 ms **to every branch at every layer**, allowing child calls to keep running after the overall request deadline expired. Propagate deadlines or remaining time across services and cap budgets per downstream limit.

### 7.1. A Future Timeout Does Not Stop the HTTP Call

Suppose a `CompletableFuture` times out after 300 ms; the underlying HTTP call on its worker thread may keep running. Completing a future with a timeout exception does not guarantee the socket or remote operation was cancelled.

Configure timeouts on the **HTTP client** or actual transport layer, bound overall deadlines, and track held resources. For side-effecting operations, even if the client cancels, the target service may have succeeded; never assume it is safe to resend as a brand-new command.

### 7.2. Deadlines and Retries Share One Budget

With 100 ms left before deadline, a retry expected to take 400 ms makes no sense. Retry only for likely transient faults, safe/idempotent operations, with backoff, and when sufficient budget remains. Avoid multi-layer retries multiplying fan-out simultaneously.

## 8. Three Essential Layers of Concurrency Control

### 8.1. Layer 1: Per-Request Fan-Out Limit

Prevent one request from launching unbounded calls. For example, a search aggregator querying 25 sources may allow at most 4 concurrent calls; remaining sources wait by priority or get skipped when the deadline expires.

First ask why 25 sources are called at all. If all are similar queries, consider batching, projections, or caching to reduce fan-out demand.

### 8.2. Layer 2: Execution Resource Limits

Executors and schedulers need bounded concurrency and queues. A `ThreadPoolExecutor` with an **unbounded queue** avoids initial rejections, yet holds queued tasks indefinitely during downstream slowdowns—causing out-of-memory crashes or skyrocketing queue latency.

Prefer a bounded thread pool, finite queue, and explicit rejection policy. Rejections should map to observable overload errors rather than silently queuing unboundedly.

### 8.3. Layer 3: Per-Dependency Isolation

A single shared thread pool only caps total aggregator tasks. If one slow downstream fills every worker slot, healthy dependencies suffer too. Use dedicated semaphores or pools for critical dependencies.

Example:

    Aggregator: max 64 concurrent outbound tasks / instance
       |
       +--> Catalog: max 32 in-flight
       +--> Payment: max 12 in-flight
       '--> Shipping: max 20 in-flight

These are example figures. Tune thresholds from downstream capacity, connection limits, replica counts, and measurements. Never calculate the global cap by mechanically summing sub-caps if tasks share mixed execution models and resources.

## 9. Pseudocode for Bounded Aggregation

Example read-aggregation flow for an order:

    function getSummary(orderId, deadline):
        validateAccess(orderId)

        orderTask    = submitBounded(() => orderClient.get(orderId))
        paymentTask  = submitBounded(() => paymentClient.getByOrder(orderId))
        shipmentTask = submitBounded(() => shippingClient.getByOrder(orderId))

        order   = awaitRequired(orderTask, deadline)
        payment = awaitRequired(paymentTask, deadline)
        ship    = awaitOptional(shipmentTask, deadline)

        return combine(order, payment, ship)

Here, `submitBounded` must enforce genuine task and queue limits, never spawning unconstrained threads per request. `awaitRequired` and `awaitOptional` share **the same deadline**, paired with clear error handling. If a required branch fails early, cancel/stop unneeded work where transport cancellation actually helps.

### 9.1. Java Example with Executor and Semaphore

The following snippet illustrates concurrency-limiting mechanics. It is a **building block**, not a full aggregator with Spring wiring, HTTP clients, tracing, and error contracts:

    import java.util.concurrent.*;
    import java.util.function.Supplier;

    public final class BoundedCalls implements AutoCloseable {
        private final ThreadPoolExecutor workers =
            new ThreadPoolExecutor(
                16, 16, 0, TimeUnit.MILLISECONDS,
                new ArrayBlockingQueue<>(64),
                new ThreadPoolExecutor.AbortPolicy()
            );

        private final Semaphore paymentSlots = new Semaphore(12);

        public <T> CompletableFuture<T> paymentCall(Supplier<T> action) {
            // Throws RejectedExecutionException when pool and queue are full.
            return CompletableFuture.supplyAsync(
                () -> withPermit(paymentSlots, action), workers
            );
        }

        private <T> T withPermit(
            Semaphore permits, Supplier<T> action
        ) {
            boolean acquired = false;
            try {
                acquired = permits.tryAcquire(
                    80, TimeUnit.MILLISECONDS
                );
                if (!acquired) {
                    throw new RejectedExecutionException(
                        "Payment bulkhead is full"
                    );
                }
                return action.get();
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                throw new CompletionException(e);
            } finally {
                if (acquired) {
                    permits.release();
                }
            }
        }

        @Override
        public void close() {
            workers.shutdown();
        }
    }

Key points:

- The pool has 16 workers and at most 64 queued tasks, rejecting excess work cleanly upon saturation rather than piling up unboundedly.
- The Payment semaphore caps active permit holders at 12 **per instance**. This is not a 12 requests/second rate limit.
- The 80 ms `tryAcquire` wait is illustrative; permit wait time must fit within the overall deadline.
- If an HTTP client keeps blocking after an outer future times out, the permit stays held until the underlying call ends. Enforce HTTP client timeouts too.
- This example shares one `ThreadPoolExecutor`; real systems may isolate pools, use different bulkheads, or use non-blocking async APIs so slow dependencies never pin shared workers.
- Bind executor shutdown to the application lifecycle, such as bean destruction on shutdown. Never **create a new thread pool per request**.

In Spring Boot, encapsulate limits inside application-scoped beans, configure per environment, and expose executor/queue/semaphore metrics. With reactive non-blocking clients, capping in-flight requests and backpressure remain vital; reactive alone does not solve overload.

### 9.2. What This Illustrative Code Does Not Replace

This snippet does not automatically provide network timeouts, rate limiting, deadline propagation, circuit breakers, retries, authentication, idempotency, or partial response handling. Those belong in concrete API/client contracts and business design.

Never copy pool, queue, or semaphore sizes into production without measuring workloads. Especially never re-invoke side-effecting methods just because a `CompletableFuture` threw or timed out.

## 10. Common Pitfalls with `CompletableFuture` and Fan-Out

### 10.1. Launching and Immediately Joining Each Task

The following code **looks like it uses `CompletableFuture`, yet still executes sequentially** because each task starts only after the previous one finishes:

    order = asyncGetOrder().join();
    payment = asyncGetPayment().join();
    shipment = asyncGetShipment().join();

To run in parallel, **launch all independent tasks first**, then await their results:

    orderFuture = asyncGetOrder();
    paymentFuture = asyncGetPayment();
    shipmentFuture = asyncGetShipment();

    // After all three have started:
    order = await(orderFuture);
    payment = await(paymentFuture);
    shipment = await(shipmentFuture);

Even then, enforce deadlines and error policies so waits never hang indefinitely.

### 10.2. Calling `allOf` and Treating Every Branch as Required

`CompletableFuture.allOf` waits on multiple futures, yet applying one uniform failure handler lets an auxiliary widget fail the entire response. Separate required and optional branches upfront and handle failures per branch contract.

### 10.3. Using the Common Pool for Blocking HTTP Calls

`CompletableFuture.supplyAsync` without an explicit executor uses the default common pool. Heavy blocking I/O there causes contention with unrelated tasks across the JVM. Control executors, concurrency, and queues explicitly—or use non-blocking HTTP clients with clear in-flight caps.

### 10.4. Spawning a New Thread per Call

10 threads per request times 1,000 concurrent requests equals thousands of threads. Ad-hoc thread/executor creation adds overhead and makes resource limits unenforceable. Virtual threads reduce OS platform thread overhead in modern Java, yet **do not increase downstream capacity** and still require capping network calls, connection pools, and queues.

### 10.5. Holding a Permit While Waiting on Another Unrelated Task

If a task holds a permit while waiting on another future that needs a permit from the same pool, deadlock or wasted concurrency occurs. Narrow permit scopes strictly to the work using the protected resource.

### 10.6. Amplifying Retries When Downstream Is Overloaded

An aggregator calling 5 dependencies with multi-layer retries magnifies traffic spikes during downstream congestion. Cap retries, add backoff with jitter, honor `Retry-After` where appropriate, and prefer shedding load when needed.

## 11. Not Every Aggregation Should Be Solved with Parallel HTTP Calls

Before tuning worker counts, ask whether all those remote calls are even needed.

### 11.1. Bulk/Batch APIs

If an aggregator fetches 50 products, replace 50 Catalog calls with one bulk endpoint accepting a list of IDs. Define batch limits, missing-item handling, authorization, and data freshness.

### 11.2. Read Models and CQRS Projections

A dashboard mostly reading combined data from multiple domains can query an asynchronously updated read projection. This cuts request-path fan-out while introducing sync lag management, event schemas, rebuilds, reconciliation, and staleness tolerance.

### 11.3. Caching and Snapshots

Infrequently changing product names or display metadata can be cached per policy. Confirmed orders can store price snapshots at purchase time instead of querying Catalog's "current price" for historical views.

Caching never replaces correctness checks for monetary, reservation, or state-transition operations where stale reads are forbidden.

### 11.4. Moving Non-Immediate Work Off the Synchronous Path

If order creation triggers emails, analytics, or search indexing, do not block the response waiting on them. Emit events or schedule background jobs when contracts permit. Note that async messaging still requires deduplication, retries, ordering, backlog monitoring, and observability.

### 11.5. Refining Service Boundaries

If two services constantly call each other to enforce one business invariant and always change and deploy together, ownership boundaries may be misplaced. Merging or shifting responsibilities sometimes reduces coupling better than tuning concurrency. Never merge services solely because one trace has many calls; weigh domain cohesion and change cadence.

## 12. Observability, Measurement, and Testing

An aggregator working smoothly under light load is not proven safe under concurrent bursts. Observe both end-to-end UX and pressure on each dependency.

### 12.1. Recommended Metrics

| Metric Group | Examples |
| --- | --- |
| Request experience | request rate, p50/p95/p99 latency, error rate, partial response rate |
| Fan-out | downstream calls/request, parallel branch count, dependency depth |
| Execution resources | active workers, queue length, queue wait time, rejected tasks |
| Bulkhead | permits in use, permit wait time, rejection rate |
| HTTP client | active connections, connection wait, connect/read timeouts |
| Dependencies | per-service latency and error rates, retry counts |
| Deadlines | deadline-exceeded count, branches still running after caller timeout |
| Data quality | missing sections, stale data, cross-source mismatch alerts |

Distributed tracing should depict overlapping parallel spans, start/end timestamps, and per-dependency outcomes. One trace helps spot the slowest branch, while tuning limits requires analyzing many requests under live load and fault conditions.

### 12.2. Test Scenarios

1. **Normal load:** compare latency and call counts between sequential mode and bounded parallel mode.
2. **Traffic burst:** verify queues stay bounded, permit caps trigger, and rejections return clear overload errors.
3. **One slow downstream:** inject delay into Payment while keeping other branches fast; verify bulkheads isolate the slowdown.
4. **One unresponsive downstream:** verify end-to-end deadlines, real client timeouts, and resource cleanup.
5. **Optional branch failure:** confirm partial responses follow the contract without fabricating business values.
6. **Required branch failure:** ensure the endpoint never returns success as if critical data were present.
7. **Retry storm:** inject transient errors to measure request amplification and confirm retries remain bounded.
8. **Recovery:** once downstream recovers, verify queues, latency, rejection rates, and data return to normal.

Record pool, queue, permit, replica, input load, and SLO configs before every test run. If an optimization improves light-load numbers while worsening heavy-load metrics, report that trade-off rather than hiding behind one average.

## 13. Example: Choosing Concurrency Limits from Workload

Suppose one aggregator instance handles ~100 requests/second. Each request reads three independent sources, averaging 100 ms each at current load. A rough baseline estimate:

    Total downstream calls/sec = 100 × 3 = 300
    Mean in-flight calls ≈ 300 × 0.1 = 30

The number 30 is merely a steady-state mean assuming the example distribution—not the thread pool size you should configure. At p99, under connection pool waits, or during downstream slowdowns, in-flight concurrency jumps sharply.

Factors when picking limits:

- Peak request rates rather than averages alone.
- Per-downstream latency, especially tail distributions.
- Fraction of requests actually invoking each branch.
- Replica counts of both aggregator and downstreams.
- CPU, memory, network, and connection pool resources.
- Priority between critical and non-critical endpoints.
- Downstream saturation thresholds.
- Maximum wait before rejecting or returning partial data.

In practice, start with conservative limits, run load tests, step up cautiously within safe margins, monitor tail latency and errors, and settle on operable bounds. **Never optimize throughput alone if p99 latency and recovery degrade.**

## 14. Practical Exercise

A `GET /dashboard` endpoint aggregates five sources:

| Source | Latency in Sample Run | Required for Screen? |
| --- | ---: | --- |
| Account | 70 ms | Yes |
| Orders | 160 ms | Yes |
| Shipping | 210 ms | No |
| Recommendation | 350 ms | No |
| Alerts | 90 ms | Yes |

Assume calls are independent, the caller has a 500 ms total deadline, and at most **two concurrent remote calls** are permitted.

Explain:

1. If called sequentially in table order, what is the ideal wait time excluding overhead?
2. With a concurrency limit of two, how would you schedule the calls so required sections finish first?
3. If Recommendation slows to 2 seconds, should you wait, return partial, or drop that branch? How must the response schema signal this to clients?
4. Why could setting a 500 ms timeout on all five downstreams individually cause the request to exceed its deadline?
5. If 500 requests/second hit the endpoint, each fanning out to five branches, which limits must be monitored to protect downstreams?
6. If the dashboard needs 50 products from Recommendation, how can batch APIs or projections reduce call counts?
7. When a required branch fails, which branches should continue and how can unneeded ones be stopped? Consider real HTTP client cancellation behavior.
8. Which metrics and traces would you record to compare before and after?

**Hint:** Sequential sum from the sample timings is 880 ms. Yet with only two concurrent slots, total duration is no longer simply the max of five branches: you must analyze slot scheduling, queuing wait, prioritizing required branches, and deadlines. Never let slow optional branches occupy slots and delay core required data.

## 15. Mental Traps to Avoid

- **"Parallel is always faster and better."** It can raise concurrency and resource pressure enough to overload downstreams.
- **"One request doesn't make many calls, so it's safe."** Thousands of concurrent requests amplify outbound call rates massively.
- **"`CompletableFuture` or async means non-blocking."** Blocking tasks inside a thread pool still pin worker threads during I/O waits.
- **"Timing out a future cancelled the HTTP request."** The underlying task may still run; enforce transport-level timeouts and cancellation.
- **"Semaphores solve all overload."** You still need queue bounds, connection pools, rate limits, replica math, retries, and system-wide resource caps.
- **"Return default data whenever any branch fails."** For states like payments or inventory, fabricated values cause wrong actions.
- **"All data must always be fetched synchronously."** Batching, caching, projections, and async fit better when business rules allow.
- **"Calling many endpoints? Just grow the thread pool."** Often the real root cause is N+1 calls or misplaced service boundaries.
- **"Every layer gets its own independent timeout."** Manage one end-to-end budget and propagate remaining time.
- **"Reducing p50 is enough."** Tail latency, error rates, saturation, and recovery reveal true behavior under load.

## 16. Key Takeaways

**Request aggregation** builds use-case-specific responses without forcing clients to orchestrate multiple services. **Parallel execution** reduces wait time when steps are independent; **bounded parallel execution** keeps traffic, resources, and failure blast radius within operable bounds.

A sound design features clear data/responsibility boundaries, accurate dependency graphs, end-to-end deadlines, required/optional classification, per-request and per-downstream caps, finite executors/queues/connection pools, transparent error policies, metrics/tracing observability, and high-load testing. Whenever call volume grows too high, examine batching, caching, projections, or service boundaries before simply adding more concurrency.

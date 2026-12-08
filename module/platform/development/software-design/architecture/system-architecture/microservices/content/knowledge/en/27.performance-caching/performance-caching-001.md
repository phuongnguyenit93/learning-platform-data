# Defining a Latency Budget for a User Journey

> **Context:** Software Design Architecture → System Architecture → Microservices → Performance & Caching. This document guides you through translating user experience goals into a **latency budget** for an entire journey, allocating it across frontend, gateway, services, databases, caches, and external dependencies; and then measuring, testing, tuning, and protecting the budget with deadlines, concurrency control, caching, graceful degradation, and observability.

## 1. The problem: a fast API does not guarantee a fast user journey

In a microservices system, users do not care how many milliseconds a single service takes to respond if the "Checkout" screen still freezes for several seconds. A journey may include loading HTML/JavaScript, authentication, calling an API gateway, checking inventory, calculating pricing, applying promo codes, calling a payment provider, writing to a database, emitting events, and updating the UI.

Example "Place Order" journey:

~~~text
User clicks "Place Order"
      |
      v
Browser: input -> JavaScript -> network
      |
      v
API Gateway: auth / routing / limits
      |
      v
Order Service
   |          \
   |           \--> Inventory Service --> Database
   |
   +--------------> Pricing Service --> Cache/DB
   |
   +--------------> Payment Service --> External Provider
   |
   +--------------> Order Database / Outbox
      |
      v
HTTP response -> browser render -> visual feedback
~~~

If each team independently sets a target of "my API p95 under 300 ms" without an overall budget, the journey can fall short of expectations when latencies add up sequentially or when fan-out amplifies tail latency.

A **latency budget** is a planned time limit for an operation or a stage of a journey so that the overall experience meets its goal, includes a reserve, and defines how to handle work that exhausts its allotted time. It is not just a collection of timeout settings; it is a performance contract among product, architecture, and service-owning teams.

## 2. Distinguishing latency, response time, throughput, and availability

| Concept | Question | Example |
| --- | --- | --- |
| End-to-end latency | How long does the user wait from action to useful response? | Click → order confirmation appears in the UI |
| Server response time | How long does the backend take to return an HTTP response? | `POST /orders` completes in 650 ms |
| Service time | How long does a worker actually spend processing work? | SQL execution 15 ms |
| Queue waiting time | How long does work wait before being served? | 80 ms waiting for a connection pool or executor |
| Network latency | How long do data transfer and round-trips take? | Browser ↔ edge 60 ms |
| Rendering/interaction delay | How long does the UI need to render/respond? | 120 ms after receiving the API response |
| Throughput | How many requests/second are processed? | 500 req/s |
| Concurrency | How many concurrent requests are in the system? | 250 in-flight |
| Error rate | How many requests fail to meet the contract? | 0.3% 5xx over one hour |
| Availability | Is the journey usable within the SLO window? | 99.9% of requests succeed as defined |

**Latency** is often measured on completed requests; if timeouts, client cancellations, or errors are completely excluded from analysis, metrics can look great while users are experiencing failures. You must measure **success rate, error rate, waiting time, and the ability to finish before the deadline** together.

A 503 returned in 3 ms is not a good checkout experience. An API returning `202 Accepted` in 80 ms while the actual task finishes 30 seconds later cannot be presented as "order completed in 80 ms." You must precisely define the **completion milestone of the journey**.

## 3. Start from the journey and product value

Before allocating budgets to individual services, define the critical journeys in user terms.

| Journey | Starting point | Useful ending point | Characteristics |
| --- | --- | --- | --- |
| Product search | User enters and submits search | Interactive list of results | Read-heavy, sensitive to p95/p99, cacheable |
| View product details | Clicks on a product | Name/price/stock can be displayed | Multiple data sources, can load progressively |
| Add to cart | Clicks "Add" | UI confirms the cart was updated | Can use optimistic UI if rollback exists |
| Confirm order | Clicks "Place Order" | Knows the order is durably recorded | Write path, requires idempotency |
| Payment | Clicks "Pay" | Result is reliable enough to display | Depends on provider, state may be asynchronous |
| Track order | Opens order screen | Current status/last-updated displayed | Eventual consistency may be acceptable |

Not every screen needs the same SLO number. For example, search data can tolerate briefly stale cache, whereas calculating charges and confirming payment require correctness over shaving a few tens of milliseconds. Product owners, frontend engineers, backend engineers, and SREs should align on what "useful" means.

**Set targets for the journey, not just for services:** if a user clicks a button at 10:00:00.000 and the confirmation screen becomes interactive at 10:00:01.100, the journey latency is roughly 1,100 ms even if individual API requests are much faster.

## 4. Choosing metrics and SLOs for a journey

A sample target:

> Over 28 days, at least 95% of valid "view cart" actions must display useful content within 800 ms from the moment the user triggers them, while the defined action success rate must be at least 99.9%.

This is an **illustrative example**, not a default standard for every product. An SLO should specify:

1. **Population:** which requests/journeys count, distinguishing mobile/desktop, network region, and logged-in/guest when needed.
2. **Start event:** a consistent starting point such as the user interaction timestamp.
3. **End event:** when the UI has useful content/confirmation, not necessarily when a network request finishes.
4. **Success criteria:** HTTP status codes, valid data, business state, or meaningful acknowledgement.
5. **Latency threshold:** for example, 800 ms.
6. **Compliance target:** at least 95%, 99%, or another share of journeys within the window.
7. **Window:** rolling 7 days, 28 days, or an appropriate business window.
8. **Exclusions:** synthetic traffic, bots, or non-system client aborts if the SLO policy permits; must be disclosed transparently.
9. **Owner:** who monitors, decides when the budget is exceeded, and prioritizes improvements.

**p95 under 800 ms** means roughly 95% of observations have latency not exceeding 800 ms under an appropriate percentile calculation method; it does not mean every request is faster than 800 ms. **p99** is especially useful when long-tail experiences cause cart abandonment or affect customers on weak networks.

Do not use the arithmetic mean as the sole metric. A distribution with 99 requests at 100 ms and 1 request at 10 seconds still produces a misleading average about the tail. At the same time, high percentiles have high statistical noise when sample counts are low; report sample count, window, and confidence where appropriate.

## 5. From user journey to total budget

An example for "View product detail page":

**Target:** 95% of journeys deliver a useful response in no more than 1,200 ms.

Break down the budget from the outside in:

| Stage | Planned budget | Notes |
| --- | ---: | --- |
| Browser input + main-thread scheduling | 80 ms | Avoid blocking JS for too long |
| Network request to edge | 100 ms | Varies by region/connection |
| Edge/Gateway + auth | 70 ms | Includes routing and queueing |
| Backend application critical path | 650 ms | Service, DB/cache, downstream |
| Response transfer + UI render | 150 ms | Payload, hydration, UI painting |
| **Reserve/jitter** | **150 ms** | Headroom for variance |
| **Total** | **1,200 ms** | Illustrative allocation only |

Sum: 80 + 100 + 70 + 650 + 150 + 150 = 1,200 ms.

**An allocation is not a guaranteed prediction:** network and rendering latency can fluctuate widely across devices. These numbers are governance targets that must be calibrated using real-user monitoring (RUM), server tracing, and load tests. If a journey must meet targets across different devices/connections, you may have per-segment budgets, but do not hide slow traffic from the overall SLO if the product must serve that group.

**Reserve is a design component, not waste.** When teams commit to using the entire 1,200 ms with zero headroom, a single spike in network jitter or DB p99 will push the journey over target.

## 6. Modeling the critical path, not just summing every call

A request to Order may call Inventory and Pricing in parallel, then write Order and return a response.

~~~text
Gateway (40)
   |
   v
Order validation (30)
   |
   +----> Inventory (120) ----+
   |                          |
   +----> Pricing (180) ------+-- join (10)
                                   |
                                   v
                              Order DB (70)
                                   |
                                   v
                              Response (20)
~~~

If Inventory and Pricing truly run **independently in parallel**, the nominal critical path is:

40 + 30 + max(120, 180) + 10 + 70 + 20 = **350 ms**.

If the two calls execute sequentially, or share a pool with only one worker, the model becomes roughly:

40 + 30 + 120 + 180 + 10 + 70 + 20 = **470 ms**.

**Warning:** The values above are illustrative single-execution durations. Never mechanically take each service's p95 and sum or take their max to conclude that is the journey's p95, because the percentile of a sum/max depends on distributions, correlation, queueing, load timing, and calculation method. Use the critical path model to **design the budget**, while verifying actual SLOs from measured end-to-end latency.

For a DAG (directed acyclic graph) of spans, total user wait time is dominated by the **critical path** plus overhead not captured in spans. A long span that runs completely in parallel with an even longer span may not determine total latency; optimizing it will not necessarily reduce user wait time.

## 7. Allocating the budget down to services

From the 650 ms backend budget in the previous example, assign targets to each stage:

| Component | Internal budget | Owner | Primary risk |
| --- | ---: | --- | --- |
| Gateway → application entry | 35 ms | Platform/API | Routing, auth context, queue |
| Request parsing/validation | 30 ms | Product service | Large input, JSON allocation |
| Inventory + Pricing fan-out | 250 ms | Catalog/Inventory | Tail latency and contention |
| DB read/cache path | 120 ms | Product/Data | Pool wait, SQL, cache misses |
| Assembly/serialization | 65 ms | Product service | Payload and object graph |
| **Backend reserve** | **150 ms** | Cross-team | Jitter, shared dependencies |
| **Planned total** | **650 ms** | | |

Sum: 35 + 30 + 250 + 120 + 65 + 150 = 650 ms.

Note that if Inventory + Pricing run independently in parallel, the 250 ms budget describes the **fan-out segment**, not 250 ms per branch added together. In practice, allocate per-branch targets and account for the probability of the slowest fan-out branch:

- Inventory should respond fast enough not to become the critical path frequently.
- Pricing has cache hits/misses; the DB query tail must be measured separately.
- Cold cache state, new deployments, and invalidation can make branches slow together.
- An upstream may have a smaller budget than total backend time because it must reserve time for fallback, serialization, and response handling.

Each owning team should receive a **budget, traffic envelope, test conditions, and consequences when over budget**, rather than just a timeout configuration. A service-level SLO may need to be stricter than the journey target if that service is called multiple times within a single request.

## 8. Be careful when using component p95/p99

**Common mistake:** Gateway p95 is 50 ms, Inventory p95 is 150 ms, Pricing p95 is 100 ms, DB p95 is 80 ms, so checkout p95 = 380 ms.

That equality is **generally false**. Requests that land in the tail of one component may not coincide with those in another. Conversely, a shared DB outage or overload can slow multiple components simultaneously; latencies are correlated.

If $n$ independent calls run in parallel and each finishes before time $t$ with probability $F(t)$, the probability that **all $n$ calls** finish before $t$ is $F(t)^n$. With eight branches:

- If each branch meets $t$ at p95, the rate at which all eight meet the mark together is only about $0.95^8 = 66.3\%$.
- For the slowest of eight branches to meet $t$ with 95% probability under independence, each branch needs $F(t)$ at least $0.95^{1/8}$, approximately 99.36%.
- If branches are correlated, actual results differ; do not apply this formula without evaluating workload and topology.

This explains why **fan-out amplifies tail latency**. When a journey calls multiple services, you cannot simply require every service to have "good p95" and expect the journey to achieve a good p95 as well.

Measurement principles:

1. Record end-to-end latency from client/RUM or synthetic journeys.
2. Use distributed tracing to analyze spans, wait times, connection pools, and the critical path.
3. Measure percentiles over the same window, segment, and population; avoid comparing tables with different traffic mixes.
4. Never average p95 values across instances to produce a cluster-wide p95; aggregate histograms/distributions properly.
5. Measure errors/timeouts separately because requests that fail fast or get dropped are not successful user experiences.
6. With small sample sizes, p99 percentiles fluctuate heavily; use sample counts and rolling windows.

## 9. How do percentiles and error budgets relate?

A **latency budget** is the time allocation for a single journey and its stages. An SLO **error budget** is the allowed violation level over a time period, which may include functional errors and operations slower than the defined threshold.

If a target requires at least 95% of operations under 800 ms, at most about 5% of observations are allowed to exceed the latency threshold within that window, per the defined population and counting rules. However, do not blindly add latency violations and business errors without explicitly defining SLI success/validity.

Another example: require 99.9% checkout success and, among successful operations, 95% displaying confirmation under 1 second. These two SLOs measure different aspects; a fast-failing checkout is still an availability error and must not make the successful-operation latency SLO look better in a way that hides the real user experience.

When the budget is exhausted, have an **operational policy**: pause risky rollouts, reduce fan-out, enable cache/stale-while-revalidate within business bounds, optimize queries, or scale capacity in a controlled way.

## 10. End-to-end deadline vs. per-request timeout

A **timeout** limits a specific wait operation, such as an HTTP client waiting 300 ms for Inventory. A **deadline** is the final time boundary for the entire journey—for example, the request must complete before a relative monotonic point corresponding to 900 ms after arrival.

If every service has a 2-second timeout across a chain of five services, total wait time can stretch to many seconds. You need **deadline propagation/coordination** so each hop knows how much time remains.

~~~text
Client budget 900 ms
  |
  v
Gateway receives after 80 ms -> remaining 820 ms
  |
  v
Order parsing/auth 40 ms -> remaining 780 ms
  |
  v
Inventory request must finish within its local cap
  |
  v
Order DB + response reserve
  |
  v
Finish before end-to-end deadline
~~~

Before calling downstream, compute:

**Allowed downstream time = min(local dependency cap, remaining parent deadline − reserved time for response/finalization)**.

For example, if the parent has 500 ms remaining, the local Inventory cap is 350 ms, and 100 ms must be reserved for DB/response, the maximum time for calling Inventory is 350 ms. If the parent only has 260 ms left, the cap drops to at most 160 ms. When remaining time is insufficient to complete the work safely, **fail fast** or return an async/degraded state rather than starting work doomed to miss the deadline.

**Clocks:** measure elapsed time in-process using a monotonic clock such as `System.nanoTime` or the runtime's monotonic clock. When passing deadlines across machines, use a protocol with clear semantics—typically passing **remaining timeout/budget** or a normalized deadline while accounting for clock skew; never blindly trust a wall-clock timestamp from a public client.

In gRPC, deadline/timeout propagation is supported by the library; in HTTP, depending on the stack, explicit context/middleware is needed. Never accept a client-provided header saying "wait 1 hour" and let it override server limits.

## 11. Java example: relative deadline using a monotonic clock

A simple helper to track a budget within **the same JVM**:

~~~java
import java.time.Duration;

public final class DeadlineBudget {
    private final long deadlineNanos;

    private DeadlineBudget(long deadlineNanos) {
        this.deadlineNanos = deadlineNanos;
    }

    public static DeadlineBudget start(Duration budget) {
        if (budget.isNegative() || budget.isZero()) {
            throw new IllegalArgumentException("budget must be positive");
        }
        return new DeadlineBudget(
            System.nanoTime() + budget.toNanos()
        );
    }

    public Duration remaining() {
        long nanos = deadlineNanos - System.nanoTime();
        return Duration.ofNanos(Math.max(0L, nanos));
    }

    public Duration allowance(
        Duration dependencyCap, Duration reserve
    ) {
        Duration available = remaining().minus(reserve);
        if (available.isNegative() || available.isZero()) {
            return Duration.ZERO;
        }
        return available.compareTo(dependencyCap) < 0
            ? available
            : dependencyCap;
    }
}
~~~

Usage:

~~~java
DeadlineBudget deadline =
    DeadlineBudget.start(Duration.ofMillis(800));

Duration inventoryTimeout = deadline.allowance(
    Duration.ofMillis(300),
    Duration.ofMillis(140) // reserve for DB + serialization
);

if (inventoryTimeout.isZero()) {
    throw new RequestDeadlineExceededException();
}

InventoryResponse result = inventoryClient.reserve(
    command, inventoryTimeout
);
~~~

This is an **illustration** of how to allocate a budget. Production code must handle `nanoTime` overflow for overly large durations, validate budget inputs from external sources, and integrate HTTP client timeout policies, cancellation, and exception mapping. When requests cross to another JVM, propagate the **remaining budget** over a safe protocol or use the framework's deadline API.

**Note on async:** `CompletableFuture.orTimeout` completes the future on timeout but does not guarantee that the underlying network/DB task is canceled. Configure real timeouts on the client, plus proper cancellation or cleanup; do not keep consuming resources after the caller has given up. On write paths, cancellation must be paired with idempotency/reconciliation because downstream may have already committed.

## 12. Timeout budget, retries, and retry amplification

Retries can improve success rates against transient errors, but they consume latency budget and add load to an already struggling dependency.

For example, a request has 500 ms remaining until its deadline:

- Attempt 1: 180 ms timeout.
- Backoff with jitter: 40 ms.
- Attempt 2: max 180 ms timeout.
- Reserve for response processing: 100 ms.

Planned total: 180 + 40 + 180 + 100 = 500 ms. If Attempt 1 takes 250 ms instead of 180 ms due to misconfigured client timeouts, the plan will breach the deadline. **Retries must check remaining budget before every attempt**, including backoff.

A recommended policy:

1. Only retry errors identified as transient and **safe with respect to idempotency**.
2. Cap both the number of attempts and the total retry budget.
3. Use exponential backoff with jitter to avoid synchronized retry storms across clients.
4. Reuse a single idempotency key for the same write operation when downstream supports it.
5. Do not retry at every layer; if Gateway, Order, and Payment each retry 3 times, calls to the provider can grow exponentially.
6. Track `retry_attempts`, `retried_requests`, `wasted_work`, and `latency of successful retries`.
7. If too little deadline remains or the dependency circuit is open, fail fast or degrade instead of retrying.
8. For external payments, a timeout can leave an ambiguous outcome; query status/reconcile before assuming failure.

**Skipping retries is also a valuable decision:** a non-critical step such as recommendations can return a placeholder in 100 ms instead of retrying and slowing the whole page by 1 second.

## 13. Fan-out, parallelism, and tail latency

Parallel requests can shorten the critical path when branches are **truly independent** and capacity is sufficient. However, concurrent fan-out increases total work and the risk that one slow branch drags down the entire request.

~~~text
Order Aggregator
   |
   +-- Product Info ---- 80 ms
   +-- Inventory ------- 210 ms
   +-- Promotions ------ 340 ms
   +-- Recommendations - 600 ms
   |
   +-- wait-for-all --> ~600 ms + join/overhead
~~~

If recommendations are only a secondary section of the page, **do not force the entire screen to wait 600 ms**. Return the primary data first and load recommendations later, or use cache/skeletons without corrupting order information. Classify which branches are critical and which can degrade.

Techniques:

- **Controlled parallelization:** eliminate sequential waits when calls have no data dependencies on each other.
- **Bound concurrency:** do not fire 100 simultaneous requests when each downstream has a small pool; balance with bulkheads and quotas.
- **Timebox optional enrichment:** cap time spent fetching reviews/recommendations; when budget expires, return a partial response with an explicit contract.
- **Per-dependency caching:** prioritize stable, cacheable branches; never mistakenly cache expired prices/stock.
- **Hedged requests:** sometimes reduce tail latency with a backup call after a threshold, at the cost of extra load/expense; only use for idempotent operations with spare capacity, cancellation, and observability.
- **Batch/coalesce:** replace N calls for N products with a batch API or data loader to reduce round-trips and N+1.
- **Avoid fan-out to fan-out:** analyze the full DAG; 5 fan-out calls in service A times 5 in B can generate 25 downstream calls.

Never parallelize business steps that require explicit ordering or consistency, such as charging payment before verifying reservation when business policy does not allow compensation.

## 14. Databases, connection pools, and queueing in the latency budget

Many APIs appear slow due to SQL when most of the time is actually spent **waiting for a connection** or in queues. Break it down:

~~~text
HTTP request
  -> wait thread/executor queue
  -> wait DB connection pool
  -> acquire connection
  -> SQL execution
  -> transaction/commit
  -> serialization
  -> response
~~~

If SQL execution is 10 ms while connection pool wait is 80 ms, tuning an index will not fix the 80 ms pool wait. Beyond query p95/p99, measure pending pool requests, active/idle counts, connection acquisition time, and DB saturation.

### Little's Law

For a stable system, **L = λ × W**:

- L: average number of work items in the system.
- λ: average throughput (items/second).
- W: average time in the system (seconds).

For example, 200 requests/second with an average time in the system of 0.3 seconds corresponds to roughly **60 in-flight requests**. This is an average relationship and does not replace p99 calculations or capacity planning under bursts.

### Queueing as utilization rises

In an idealized M/M/1 model, if a service processes an average of μ = 100 req/s and traffic arrives at λ = 80 req/s, average time in the system is W = 1/(μ − λ) = 1/20 s = **50 ms**, even though mean service time is 1/μ = 10 ms. As λ approaches μ, wait time grows nonlinearly.

That model assumes simple arrival/service distributions and a single server; **do not apply M/M/1 directly to real-world DB pools or Kubernetes**. The key design insight is not to run continuously at excessive utilization and expect stable tail latency.

### Bounding queues

- Bounded thread pools and request queues.
- Timeouts when waiting for connections so requests do not hang indefinitely.
- Admission control, rate limiting, and load shedding returning HTTP 429/503 with an appropriate `Retry-After`.
- Backpressure for message consumers when queues fill up.
- Scale only when downstream has enough capacity; adding replicas can sometimes overload the DB even more.

**Capacity is not just Pod count:** if 20 Pods × 40 DB connections = 800 connections while the DB only allows 500, adding Pods can make latency worse.

## 15. Caches in the budget: hit path and miss path

Caching is a common tool for improving latency, but you must distinguish **hit**, **miss**, **stale**, **refresh**, and consistency.

Example product price lookup service:

~~~text
GET price
   |
   v
Cache lookup (5 ms)
   |
   +-- HIT --> return (5 ms + overhead)
   |
   +-- MISS --> DB read (90 ms) --> populate cache
   |
   v
Response
~~~

If cache hit ratio $h = 0.90$, simple mean latency may be close to $0.90 \times 5 + 0.10 \times 95 =$ **14 ms** (excluding network, encoding, and contention). However, p99 can still belong to the **cache miss** branch with 95 ms or higher DB latency. Thus, a 90% hit ratio does not automatically guarantee fast p99.

Measure:

- `cache_hit_ratio` by endpoint/key/behavior.
- `cache_get_latency` for hits/misses and `backend_load_on_miss`.
- `cache_ttl`, evictions, `stale_age`, and invalidation lag.
- Miss bursts when new Pods deploy, TTLs expire simultaneously, or the cache cluster restarts.
- Cache stampede: many concurrent requests missing the same key and hitting the DB together.
- Whether stale/error fallback is allowed by business rules.

### Cache policies by data type

| Data | Strategy | Risks to control |
| --- | --- | --- |
| Slowly changing product catalog | TTL cache with invalidation | Stale data |
| Product recommendations | Cache + stale-while-revalidate | Personalization and privacy |
| Descriptions/images | CDN, HTTP caching, immutable assets | Purging and versioning |
| Price/stock | Short TTL, invalidation, or exact query at checkout | Displaying wrong price/stock |
| Session/authorization | Cache per security policy, TTL/revocation | Revoked permissions still active |
| Fee calculation results | Cache with full parameter key | Wrong region/tenant/currency |

If checkout requires exact stock counts at confirmation time, a warm cache can help the UI render quickly but **must not be used as proof of a successful inventory reservation**. The budget of the transaction confirmation step must include authoritative processing.

### Preventing cache stampedes

Use TTL jitter, per-key request coalescing/single-flight, selective prewarming, or stale-while-revalidate when business rules allow. Negative caching can reduce queries for non-existent keys, but requires a short TTL so newly created data is not blocked.

Adding a cache only helps if invalidation, serialization, network hops, and consistency costs are lower than the gains. With a remote cache, contention on a hot key or an overloaded cache cluster can itself become a bottleneck.

## 16. Experience design to reduce perceived latency

Some journeys can be improved significantly by changing the **rendering sequence** rather than just adding backend CPU.

- **Progressive rendering:** display product name and images first, and load recommendations afterward.
- **Skeleton/placeholder:** can improve perceived waiting, but must not count as "journey completion" if the user lacks useful information.
- **Optimistic UI:** suits rollback-safe actions such as adding an item to a local cart; do not display "payment succeeded" before having a sufficiently reliable state.
- **Prefetch:** preload high-probability data while bounding cost and privacy impact.
- **Batching:** combine multiple small requests to reduce connection/round-trip overhead.
- **Streaming/server-sent updates:** deliver early feedback on long-running jobs while still defining the true completion milestone.
- **Async workflow:** if a business operation takes many seconds, return `202 Accepted` with a job ID and `PENDING` status instead of holding an HTTP connection open indefinitely.
- **Payload reduction:** avoid transferring 2 MB of JSON when the UI needs 10 fields; compress, paginate, and cache static assets.

A UI that shows a skeleton in 100 ms while actual prices arrive after 4 seconds must not be reported as 100 ms completion latency. Fire RUM events accurately when real data is displayed and interactive.

## 17. Critical vs. optional paths: contract-defined degraded responses

Example product detail aggregation API:

~~~json
{
  "product": {
    "id": "p-001",
    "name": "Sample Product",
    "price": 125000,
    "currency": "VND"
  },
  "availability": "IN_STOCK",
  "recommendations": [],
  "enrichmentStatus": "PARTIAL"
}
~~~

When recommendations exhaust their budget, the service can return primary data with `enrichmentStatus=PARTIAL` so the frontend displays secondary sections later. Returning partial responses must be **defined in the API contract**, never by silently omitting required fields.

Classification:

1. **Critical:** data required for business decisions (authoritative checkout price, stock during reservation). Never trade correctness to hit a latency number.
2. **Important but degradable:** reviews, recommendations, view history; may use stale data or placeholders within a bound.
3. **Background:** confirmation emails, analytics events, indexing; can use outbox/messaging after the durable transaction commits, without blocking synchronous responses unless required.

Every degradation path must have metrics and alerts; if a branch constantly degrades while the API still returns 200, the system may be masking real failures. Users must be informed appropriately when critical information is not up to date.

## 18. API gateway and client network budget

The backend often does not control the whole experience: DNS, TLS, mobile radio, browser main thread, edge cache, and connection reuse all matter.

A budget should distinguish:

- **Browser to edge:** network RTT, TLS handshakes, connection setup, packet loss.
- **Edge to backend:** regional routing, proxy hops, WAF, auth/rate limiting.
- **Backend critical path:** application and downstream dependencies.
- **Response transfer:** payload size and user bandwidth.
- **UI:** hydration, event loop blocking, layout/render.

Never promise p95 under 1 second across all devices/connections based solely on data-center measurements. Segment RUM by device type, network, and region, supplemented with network-throttled synthetic tests to understand slow cohorts.

**Server-Timing** can safely expose a stage breakdown to the browser when configured properly, without leaking sensitive content or internal hostnames in public headers. Backend distributed traces support deeper server investigation, while RUM reflects the end-to-end journey.

## 19. Distributed tracing to build a realistic budget

A distributed trace can reveal:

~~~text
checkout trace (total 850 ms)
|
+-- Gateway/Authenticate                 45 ms
+-- Order Service total                 720 ms
    |
    +-- Inventory call                  180 ms
    +-- Pricing call (parallel)         260 ms
    +-- Payment authorization           300 ms
    +-- DB commit                        90 ms
    +-- Serialize response               30 ms
|
+-- Transfer/render                      (measured via RUM)
~~~

**Note:** Span sums do not always equal end-to-end latency due to nesting/overlap, gaps, uninstrumented network time, and sampling. Tracing helps identify the critical path, services waiting on connections/queues, and where elapsed time is spent, but must be combined with server histograms and RUM.

Useful observability fields:

| Attribute/signal | Meaning |
| --- | --- |
| `trace_id`, `span_id` | Link hops across a journey |
| `service.name`, `service.version` | Identify component and release |
| `http.route` | Group requests by route template to avoid high cardinality |
| `duration_ms` or histogram | Per-operation latency |
| `downstream.name` | Group by dependency |
| `timeout_budget_ms` | Granted local budget |
| `deadline_remaining_ms` | Remaining budget when calling downstream |
| `retry_attempt` | Retry amplification |
| `pool_wait_ms`, `queue_wait_ms` | Non-business waiting time |
| `cache.hit/miss` | Explain hit/miss distribution |
| `error.code`, `outcome` | Distinguish errors from successes |
| `deployment.region` | Analyze topology and locality |

Do not put request IDs or trace IDs into metric labels because cardinality can explode. Those belong in logs/traces; metrics should use bounded-cardinality fields such as service, route, outcome, and dependency.

## 20. Measuring percentiles accurately with histograms

Measure ingress and service latency using histograms or distributions with buckets aligned to the SLO. If the target is 800 ms, buckets need enough granularity around 800 ms to see the threshold; do not only have 100 ms and 10 s buckets.

An illustrative PromQL expression for aggregated p95:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, route) (
    rate(http_server_request_duration_seconds_bucket{
      route="/orders"
    }[5m])
  )
)
~~~

Metric names and labels depend on instrumentation and Prometheus version. With native histograms, syntax and functions may differ. **Do not average p95 values across Pods**; aggregate bucket counts for a population before estimating the percentile.

To measure compliance with a 0.8-second SLO threshold, you can use a bucket with `le="0.8"` if the histogram has that exact boundary; otherwise choose an appropriate boundary and document estimation error. Combine this with success/error status and population rules so fast-failing requests are not counted as successes.

### Journey-level dashboard

A dashboard should bring together:

- RUM end-to-end p50/p95/p99 by journey and segment.
- Success rate, 4xx/5xx, timeouts, cancellations.
- Backend latency by route/service/dependency and trace exemplars.
- Critical path breakdown, queue/pool waits, cache hit ratio.
- Retry rate, fan-out call count, total downstream requests per user action.
- Release/config changes, region, and load.
- SLO burn rate, traffic/sample count.

A p95 increase seen only on 4G mobile while backend latency stays flat points to network/payload/rendering. A p99 spike across all regions accompanied by pending DB pool waits points to a different root cause. Never rely on a single "API average latency" chart to draw conclusions.

## 21. Load testing by journey rather than isolated endpoints

A load test that only fires `GET /products` continuously may fail to reproduce real traffic mixing login, search, cart, checkout, and background events. To evaluate a latency budget, build a workload model:

- Proportions of each journey type in the traffic mix.
- Concurrent users or arrival rate; think time when testing user journeys.
- Hot/cold data mix, tenant distribution, items per order.
- Cache hit/miss ratio and warm/cold start behavior.
- Request/response sizes and network profiles.
- Fan-out, timeout, retry, and event-processing distributions.
- Bursts, traffic ramps, steady state, and recovery.
- External provider stubs with realistic latency distributions.

Run at least these phases:

1. **Baseline:** normal load, measuring the end-to-end distribution.
2. **Expected peak:** projected peak traffic, verifying SLO compliance and headroom.
3. **Burst:** sudden spike, checking queues, admission control, and retry amplification.
4. **Dependency slowdown:** increase DB or Inventory p99 to verify degraded behavior.
5. **Cache cold/miss spike:** after a deploy or invalidation, measuring the impact on the DB.
6. **Recovery:** after an incident, ensuring no lingering backlog or retry storm persists.

Record results alongside artifact digests, config revisions, test datasets, arrival rates, resource limits, timestamps, and dependency profiles. Passing a load test in staging against a DB beefier than production does not prove production will stay within budget.

## 22. Capacity planning from the latency budget

At 300 req/s with a 200 ms average request duration, Little's Law indicates roughly 60 in-flight requests in steady state. If duration rises to 500 ms at the same throughput, average in-flight count increases to roughly 150. Queueing and memory pressure can escalate even if incoming traffic does not change.

To plan capacity:

1. Measure service demand and concurrency per hop.
2. Identify the real bottleneck: CPU, DB IOPS, connection pool, external quota, or broker.
3. Keep headroom so p95/p99 remain stable during traffic bursts.
4. Size queues and worker counts according to downstream capacity.
5. Autoscale on signals correlated with the SLO—such as concurrency, queue pressure, or appropriate CPU metrics—not just replica count.
6. Account for new Pod cold starts and cache warm-up.
7. Maintain rate limits and retry budgets so the system degrades gracefully.
8. Verify whether the DB or external provider can scale; adding Pods when the DB is already saturated will not improve latency.

**High throughput does not imply low latency:** a service can achieve high req/s by building long queues, yet user journeys still miss their deadlines. Plot throughput, latency, error rate, and resource saturation on the same view.

## 23. SLO-driven alerts instead of a fixed CPU threshold

Alerting when CPU > 80% does not directly confirm that users are experiencing slowness. A good journey-level alert starts from:

- Share of operations exceeding the latency threshold over a rolling window.
- Error/latency SLO burn rate.
- End-to-end p95/p99 increases backed by a reliable sample count.
- Checkout failure rate or payment timeouts.
- Queue wait/pool pending or dependency p99 as causal signals.

Multi-window burn-rate alerts detect issues quickly while avoiding alert fatigue from brief noise. Avoid hard thresholds disconnected from traffic volume or risk—for example, a high p99 across 10 rare requests warrants different triage than 50,000 slowed requests at once.

Alert recipients need a runbook: from user journey SLI → trace/metrics critical path → identify bottleneck → degrade/rollback/rate-limit or optimize the right layer.

## 24. Investigation workflow when exceeding the budget

Suppose checkout p95 jumps from 650 ms to 1,400 ms over 15 minutes:

**Step 1:** Verify the measurement: are traffic, device/region mix, success rate, and instrumentation unchanged?

**Step 2:** Separate RUM vs. backend. If RUM jumped while API latency stayed flat, inspect payload, network, long tasks, and rendering; if API latency rose, inspect route traces and histograms.

**Step 3:** Inspect the critical path, not merely the longest span. A 900 ms Recommendations span that does not block the response may not be the cause.

**Step 4:** Check queue/pool waits, DB queries, cache misses, retries, fan-out, network hops, and provider latency. Correlate the timeframe with release/config changes.

**Step 5:** Apply a low-risk mitigation: disable optional enrichment, serve stale cache where permitted, curb retries, shed load, roll back config/code, or cap concurrency.

**Step 6:** Once impact is contained, fix the root cause: SQL/index, N+1, connection pool, batch API, dependency architecture, or SLO/UX alignment.

**Step 7:** Add a load-test scenario and dashboard panel to catch regressions early; verify that p95/p99 and success rate truly recover.

Avoid simply raising the Gateway timeout to 30 seconds to "solve" slow checkout; that keeps requests waiting longer, ties up resources, and masks symptoms.

## 25. Budget allocation case studies

### 25.1. Search journey

Assume a p95 target of displaying results within 1 second. Allocate 200 ms for input/network/render, 600 ms for backend, and 200 ms reserve. The backend might allocate:

- Gateway: 40 ms.
- Query parsing/filtering: 35 ms.
- Search index: 300 ms.
- Product metadata hydration: 140 ms.
- Serialization: 35 ms.
- Reserve: 50 ms.

Backend total: 40 + 35 + 300 + 140 + 35 + 50 = 600 ms. If 140 ms hydration and 300 ms index search can run partially in parallel, recalculate the critical path using the real DAG rather than summing overlapping spans. If search results matter less than primary product details, return the first page within budget and load suggestions later.

### 25.2. Checkout journey

Assume a p95 target of delivering a reliable response within 1,500 ms. Separate **request acknowledgement** from **payment completion** if the provider can take several seconds. Return `202` with an order ID after persisting durable state, then communicate `PENDING`/`PAID` transitions via an async workflow.

**Do not use `202` to "game the SLO"**: call it completion of request submission, not payment success. The SLO must also measure time to final outcome when that matches user expectations.

### 25.3. Product detail view journey

A model has Inventory (100 ms), Product metadata (120 ms), and Recommendations (500 ms). If the UI waits for all three, the tail approaches the 500 ms branch. If recommendations are optional, the service returns product + availability immediately and fetches recommendations afterward, letting the user interact sooner. Classify critical vs. degradable dependencies up front.

## 26. Multi-step journeys and asynchronous completion

A journey can span multiple HTTP requests and several seconds:

~~~text
Click Checkout
   |
   +-- POST /orders -> 202 Accepted (orderId, status=PENDING)
   |
   +-- Poll /orders/{id} or subscribe to updates
   |
   +-- Payment provider callback
   |
   +-- Order state transitions to PAID / FAILED
   |
   +-- UI displays final result
~~~

Define **two separate latency SLIs**:

1. **Acknowledgement latency:** click → system confirms durable receipt of the request.
2. **Business completion latency:** click → final result is displayed or queryable per contract.

Do not use `POST` 202 latency as a proxy for the entire transaction. With polling, account for interval/backoff and offline clients. If completion exceeds the SLO, show a clear status message instead of an endless spinner.

A long-running workflow may not fit per-hop synchronous timeouts; it requires **saga deadlines, expirations, retry policies, delayed queues, and durable per-step state**. When a step is delayed, the system must still determine true state to avoid duplicate execution.

## 27. Budgets by tenant, region, and workload

A single global average SLO can mask poor experiences in a specific region or device class. Segment reporting by:

- Region and distance to data centers.
- Mobile/desktop and network connection classes.
- Anonymous vs. authenticated flows.
- Large/small tenants and SKU/query complexity.
- Cold cache vs. warm cache.
- Peak vs. off-peak; weekday vs. campaign traffic.
- Read vs. write APIs and synchronous vs. async flows.

Do not create hundreds of unowned SLOs. Pick segments with real product significance or architectural differences. Targets may differ due to network conditions, while still maintaining minimum standards for key customer groups.

**Fairness:** When a heavy tenant causes saturation, smaller tenants should not suffer unbounded tail latency. Per-tenant concurrency quotas, fair queueing, and rate limits protect budgets. Also track shed request rates so latency metrics do not look artificially good by rejecting traffic.

## 28. Security and data hygiene in latency observability

Measuring journey latency does not require collecting sensitive payloads. Never put emails, tokens, card numbers, addresses, or user IDs into metric labels. Permitted fields typically include route template, service, region, status class, error code, and cache hit/miss.

To correlate user journeys with traces, use properly generated request/trace IDs and restrict access to logs/traces. A correlation ID is not an authorization token; never grant access to personal data merely because a caller knows an ID.

On the frontend, RUM instrumentation must follow consent/privacy policies and minimize capturing screen content or personal search queries. `Server-Timing` and error responses must not expose internal hostnames, SQL queries, or stack traces.

Latency budgets must preserve **correctness and safety**: never skip authorization, validation, transaction durability, or payment confirmation just to hit p95. To go faster, optimize the path or transition transparently to an async state.

## 29. Automated testing of latency budgets

A performance test can express acceptance criteria as:

~~~text
Scenario: Product detail, normal traffic
Given:
  - pinned image digests
  - 500 virtual users with defined traffic mix
  - target cache hit ratio, with a separate cold-miss scenario
  - compatible Product, Inventory, and Pricing versions
When:
  - load ramps up to expected peak
Then:
  - journey p95 <= 1200 ms
  - journey p99 is tracked and within defined guardrails
  - success rate meets SLO
  - backend path stays within sustained allocation
  - retry amplification stays within limits
  - DB pool/queue does not saturate
  - no dependency is called outside its budget
~~~

This is an illustrative contract; real conditions must specify hardware, datasets, warm-up, durations, tenant distribution, and network parameters. A single run of 50 requests is insufficient for reliable p99 conclusions.

**Test failures too:** On Inventory timeout, ensure the service responds properly within deadline instead of hanging. On cache outage, verify degradation/throttling protects the DB. On traffic bursts, verify overload responds cleanly with 429/503 without triggering restart storms. On ambiguous payment outcomes, verify retries never cause double charges even on client timeout.

## 30. Latency budget checklist

- [ ] User journey is defined with clear start and useful completion events.
- [ ] SLIs/SLOs specify population, percentile/threshold, compliance target, and window.
- [ ] Latency is measured from actual user experience, not just API/server logs.
- [ ] Successful requests, failures, timeouts, and cancellations are tracked separately.
- [ ] Total budget is allocated across frontend, network, gateway, backend, rendering, and reserve.
- [ ] DAG/critical path diagrams capture sequential, parallel, and asynchronous steps.
- [ ] Service p95/p99 values are not summed to infer journey p95/p99.
- [ ] Fan-out and tail amplification are identified; optional branches have dedicated deadlines.
- [ ] End-to-end deadlines are propagated/enforced using remaining budget limits.
- [ ] Retries, backoff, and fallbacks stay within parent deadline and retry budgets.
- [ ] Write retries enforce idempotency and ambiguous outcomes use reconciliation.
- [ ] Connection pool/queue waits are measured separately from execution time.
- [ ] Cache hits/misses/staleness and miss storms are included in the performance model.
- [ ] Degradation never masks critical business errors or incomplete states.
- [ ] Load tests cover traffic mix, peak/burst, cold caches, and dependency slowdowns.
- [ ] Metrics/histograms/tracing/RUM include route/service/span IDs with safe cardinality.
- [ ] Dashboards link p95/p99, error rate, critical path, and release changes.
- [ ] Owners, runbooks, and enforcement actions exist when budgets are exceeded.
- [ ] Correctness, security, and durability are never sacrificed to lower latency.
- [ ] Targets are reviewed periodically against real data and product priorities.

## 31. Frequently asked questions

**Should we split 1 second evenly across five services as 200 ms each?**

Not by default. Some services run in parallel, while others sit on the critical path or have wider tails; network and frontend also consume time. Allocate based on the dependency graph, empirical measurements, risk, and reserve.

**If three services have p95 of 100, 150, and 200 ms, is the journey p95 equal to 450 ms?**

No. The percentile of a sum depends on distributions and correlation. Even using that sum as a rough upper allocation budget requires caveats, and it must never be reported as actual p95; measure end-to-end.

**Should timeouts be set equal to the p95 SLO?**

Not mechanically. A timeout is a guardrail protecting resources and deadlines, whereas p95 is a distribution target. Setting timeouts right at p95 cuts off valid requests and can trigger retries; set timeouts based on remaining budget, dependency behavior, failure tolerance, and business deadlines.

**If cache hit ratio increases, will p99 definitely drop?**

No. If more than 1% of requests still miss the cache and the miss path is very slow, p99 can remain dominated by misses. Inspect hit/miss latency distributions, stampedes, cache outages, and staleness policies.

**Why doesn't adding Pods improve latency?**

The bottleneck may be the DB pool, external quotas, a Redis hotspot, locks, fan-out, or retry storms. Adding Pods can sometimes increase connections/downstream calls and worsen latency. Identify the bottleneck or queue before scaling.

**Do we need frontend measurement if the backend already has tracing?**

Yes. Backend tracing does not capture device, network, rendering, or main-thread time. User journey latency must be measured where users perceive it via RUM or synthetic browser tests, paired with server traces.

**If a `202` is returned in 100 ms, is checkout completed in 100 ms?**

That only measures acknowledgement latency. If payment/order placement is not yet finished, measure completion latency and final status separately and communicate clearly in the UI.

**When a dependency is slow, should we time out, retry, or degrade?**

It depends on dependency criticality, idempotency, remaining deadline, and failure mode. Secondary branches can degrade; critical branches need explicit failure or async states; retry only with sufficient budget and without adding futile load.

**How do we set a budget before production data exists?**

Start from user goals and an assumed allocation with reserve; build synthetic/load tests using well-founded traffic and dependency distributions, then calibrate with RUM and traces once deployed. Document assumptions so initial numbers are not mistaken for measured guarantees.

**Should we always prioritize optimizing the longest span?**

Only if it dominates the critical path or is a bottleneck under real workload. A 600 ms span running in parallel with an 800 ms span may yield zero journey improvement if sped up to 100 ms. Check the critical path, wait times, and fan-out before investing.

---

**Key takeaway:** *A latency budget starts from the user journey, is allocated by critical path and dependency risk, is protected by deadlines, retry budgets, caching, and admission control, and must be verified via end-to-end latency alongside success rates. A fast individual API means nothing if the overall experience remains slow or fails to complete correctly.*

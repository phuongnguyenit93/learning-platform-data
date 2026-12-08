# Tail Latency and the Impact of Fan-Out Calls

> **Topic:** Software Design Architecture → System Architecture → Microservices → Performance & Caching.  
> **Objective:** Explain **tail latency** in microservices, the impact of parallel or sequential fan-out calls, and how to design execution paths, caches, deadlines, concurrency limits, fallbacks, and observability to protect p95/p99, correctness, and user experience.

## 1. The problem: a page fast on average but very slow at the tail

Suppose an e-commerce system has a **Product Page BFF** serving the product detail page. One user request may cause the BFF to call:

- Catalog Service for name, description, and images.
- Pricing Service for valid pricing.
- Inventory Service for stock availability.
- Reviews Service for customer reviews.
- Recommendation Service for suggestions.
- Promotions Service to check promotional campaigns.
- Delivery Service to estimate delivery time.

Most individual services respond in 20–80 ms, yet occasionally a call takes 500–900 ms due to a cache miss, queue wait, GC pause, network jitter, or slow database query. If the BFF **waits for every single result**, one slow call slows down the entire page.

Operations teams might see a 45 ms average across individual services and assume the system is fast. Yet a 1% slow-request rate in each dependency can surface in a large share of aggregated requests because **each parent request creates many opportunities to hit a slow branch**.

This is **tail latency amplification** caused by fan-out—especially critical in API aggregation, GraphQL resolvers, service orchestration, search, recommendations, batch lookups, and multi-hop RPC systems.

## 2. Latency, percentiles, and tail latency

**Latency** is the duration between a defined start event and end event. Always specify where it is measured: client, Gateway, server processing, outbound RPC, database, queue, or UI rendering.

**Tail latency** focuses on the slowest requests in the distribution.

| Metric | Meaning |
| --- | --- |
| **p50** | Roughly 50% of requests are no slower than this threshold |
| **p90** | Roughly 90% of requests are no slower than this threshold |
| **p95** | Roughly 95% of requests are no slower than this threshold |
| **p99** | Roughly 99% of requests are no slower than this threshold; 1% sit in the slow tail |
| **p99.9** | Roughly 99.9% of requests are no slower than this threshold; 0.1% sit in the slow tail |
| **Maximum** | Highest value in the measurement window, sensitive to outliers and sample size |

Inventory Service example:

~~~text
p50    32 ms
p90    65 ms
p95    90 ms
p99   280 ms
p99.9 970 ms
~~~

Reporting only a 48 ms mean makes it easy to overlook users waiting many times longer.

**Percentiles are not experienced equally by all users.** At low request volumes, p99.9 can be unstable; check sample size, histogram calculation method, and observation window.

### 2.1. Layers of latency

A request can spend time in:

1. DNS, TCP/TLS connection establishment, or connection pool acquisition.
2. API Gateway, authentication, and routing.
3. Queueing for a thread, coroutine, event loop, or semaphore.
4. Application logic, serialization, and validation.
5. RPCs to other services.
6. Database queries, lock waits, disk I/O, or transaction commits.
7. Retries, backoff, timeouts, and fallback handling.
8. Response transmission and client-side rendering.

Shaving 5 ms off Java business logic may not budge p99 if 300 ms is spent waiting in a queue or on a remote dependency.

## 3. Fan-out and fan-in

**Fan-out:** one parent call triggers multiple child calls.  
**Fan-in:** the parent collects results to decide when it can complete.

~~~mermaid
flowchart LR
  Client[Web/Mobile] --> BFF[Product Page BFF]
  BFF --> CAT[Catalog]
  BFF --> PRICE[Pricing]
  BFF --> INV[Inventory]
  BFF --> REV[Reviews]
  BFF --> REC[Recommendations]
  BFF --> DEL[Delivery]
  CAT --> JOIN[Join responses]
  PRICE --> JOIN
  INV --> JOIN
  REV --> JOIN
  REC --> JOIN
  DEL --> JOIN
  JOIN --> Client
~~~

The number of child calls can exceed the number of services: a BFF calling Inventory individually for 20 SKUs already generates at least 20 outbound calls to the same service.

Distinguish between:

- **Sequential fan-out:** calling service B after service A completes.
- **Parallel fan-out:** initiating multiple calls and waiting for results.
- **Nested fan-out:** a dependency itself fans out to multiple other dependencies.
- **Conditional fan-out:** calling only the services actually needed for the request.
- **Optional fan-out:** returning a response before non-essential data is ready.

A request with multi-layer fan-out can trigger dozens or hundreds of internal operations even though the user sees only a single HTTP request.

## 4. Critical path: why parallel does not always mean fast

With three sequential calls:

~~~text
Catalog 40 ms -> Pricing 70 ms -> Inventory 80 ms
Approximate total wait: 190 ms
~~~

If the three calls run truly in parallel and **all are required**, the approximate wait is:

~~~text
max(40, 70, 80) = 80 ms
~~~

Plus BFF, network, serialization, and scheduler overhead.

In a more complex graph:

~~~text
Catalog 40 ms -> Pricing 70 ms -> Inventory 80 ms
               \-> Reviews 120 ms
               \-> Recommendations 60 ms
~~~

If Pricing needs Catalog first while Reviews and Recommendations start concurrently after Catalog, the critical path can be 40 + 70 + 80 = 190 ms. Map out the real dependency graph to identify the slowest path.

**Do not sum every dependency's p99 as if all were sequential. Neither take the max of individual p99 values and claim it as the parent's p99.** The percentile of a sum or maximum depends on distributions, correlation, ordering, and call overlap.

## 5. The math: probability of hitting at least one slow call

Suppose each call has probability **p** of being slower than a given time threshold. A parent request must wait for **n** child calls.

Assuming slow events are **independent** with equal probability:

\[
P(\text{no slow call})=(1-p)^n
\]

Therefore:

\[
P(\text{at least one slow call})=1-(1-p)^n
\]

For example, if each dependency exceeds 200 ms on **1%** of calls, a request with 20 required calls has:

\[
1-(0.99)^{20} \approx 0.1821
\]

That means roughly **18.2%** of parent requests hit at least one slow branch, even though each branch alone is slow only 1% of the time.

| Required calls $n$ | Slow probability per call | Probability of at least one slow call |
| ---: | ---: | ---: |
| 1 | 1% | 1.0% |
| 5 | 1% | 4.9% |
| 10 | 1% | 9.6% |
| 20 | 1% | 18.2% |
| 50 | 1% | 39.5% |
| 20 | 5% | 64.2% |

These values come from an **independence assumption** model, not guaranteed production figures.

### 5.1. Cumulative distribution of the maximum

For $n$ concurrent, independent, identically distributed calls with cumulative distribution function $F(t)$:

\[
T_{\mathrm{fanout}}=\max(T_1,T_2,\ldots,T_n)
\]

\[
P(T_{\mathrm{fanout}}\leq t)=F(t)^n
\]

To have 99% of the parent's fan-out complete before $t$ when $n=20$, each call must satisfy:

\[
F(t)\geq (0.99)^{1/20}\approx 0.9994976
\]

Thus $t$ is close to the **p99.95 of a single call** under these assumptions.

This is why designing **20 dependencies each with p99 = 200 ms** does not mean the aggregated endpoint will achieve p99 = 200 ms.

### 5.2. Slowdowns can be correlated

Calls sharing a network, DNS, database, Redis, cluster, or API Gateway are often not independent. A single incident can slow every branch together. Therefore:

- Do not treat the independence formula as an exact forecast when shared bottlenecks exist.
- Use distributed traces to uncover correlations.
- Measure latency by region, zone, node, dependency, and cache-hit/miss cohort.
- Test both single-straggler scenarios and shared-resource failures.

**In practice, tail latency must be measured with real data; the formula is a tool for understanding risk direction.**

## 6. Two-point distribution example: parent p95 stretched out

Suppose each call is independent:

- 99% of calls take 50 ms.
- 1% of calls take 500 ms.
- The BFF invokes 20 child calls in parallel and waits for all.
- Ignore overhead.

About 81.8% of requests hit no slow child and finish the fan-out in 50 ms. About 18.2% encounter at least one 500 ms child and must wait 500 ms.

In this model:

~~~text
Child p50  = 50 ms
Child p95  = 50 ms
Child p99  = 50 or 500 ms depending on quantile convention at the jump point
Child p99.9 = 500 ms

Fan-out parent p50 = 50 ms
Fan-out parent p95 = 500 ms
Fan-out parent p99 = 500 ms
~~~

The key takeaway is that **the parent's tail degrades dramatically** when waiting on the maximum of many calls. For real continuous distributions, define the exact percentile convention rather than using discrete boundary cases to argue over a child p99 value.

If only three essential dependencies must finish, the probability of at least one slow branch drops to:

\[
1-(0.99)^3 \approx 2.97\%
\]

Moving 17 non-essential branches out of the **wait-all** condition can markedly improve the tail, provided fallbacks preserve business semantics.

## 7. How fan-out models multiply downstream load

Suppose Product BFF receives 1,000 requests/second and each triggers 20 outbound calls:

~~~text
1,000 requests/s * 20 calls/request
= 20,000 downstream calls/s
~~~

If some calls retry, total **attempts** rise even higher than 20,000. If child services also fan out, a single edge request can trigger multiple layers of work.

### 7.1. Amplification factor

Track:

- **Child calls per parent request.**
- **Retry attempts per logical operation.**
- **Hedged attempts per logical operation.**
- **Cache miss fetch count.**
- **Database queries per external request.**
- **CPU milliseconds or network bytes per request.**

A 300 ms request generating 100 calls may become unsustainable if traffic grows 10×.

### 7.2. Retry storms

When Inventory slows down, the BFF retries. If the Gateway also retries the BFF and the client retries the Gateway, attempts multiply across layers. When the bottleneck is queue saturation, extra retries increase load and worsen latency further.

Establish **one retry policy with clear ownership**, bounded attempts, backoff + jitter, and a **retry budget**. Never enable blind retries at every layer.

## 8. Queueing: a common driver of tail latency

Many requests are slow because they are **waiting for resources**, not because processing logic got more expensive:

- Connection pool exhaustion.
- Thread pool worker exhaustion.
- Semaphore/bulkhead permit exhaustion.
- Database lock contention.
- CPU throttling or GC pauses.
- Disk IOPS or network throughput saturation.
- Head-of-line blocking where heavy requests precede light ones.

Under an idealized M/M/1 queueing model:

\[
E[W]=\frac{1}{\mu-\lambda}
\]

Where $\lambda$ is arrival rate and $\mu$ is service rate, with $\lambda < \mu$.

If $\mu = 100$ req/s:

| $\lambda$ | Utilization $\lambda/\mu$ | M/M/1 $E[W]$ |
| ---: | ---: | ---: |
| 50 req/s | 50% | 20 ms |
| 80 req/s | 80% | 50 ms |
| 90 req/s | 90% | 100 ms |
| 95 req/s | 95% | 200 ms |
| 99 req/s | 99% | 1,000 ms |

M/M/1 does not capture production systems with multiple workers and arrival bursts, but it illustrates that **near saturation, wait times spike rapidly**.

### 8.1. Connection to Little's Law

In steady state:

\[
L=\lambda W
\]

Where $L$ is average requests in the system, $\lambda$ is throughput, and $W$ is average time in the system.

If a system sustains 1,000 req/s and $W$ rises from 0.1 s to 0.8 s, average in-flight requests can climb from roughly 100 to 800. Requests hold connections, memory, or threads longer, creating a vicious cycle.

Little's Law applies to **averages**, not directly to p99. Use it to reason about why tail latency and concurrency limits are tightly coupled.

## 9. Distinguishing required vs. optional dependencies

An effective way to reduce fan-out tail latency is not waiting on data unnecessary for the core action.

| Dependency | Required for product page? | Behavior when slow |
| --- | --- | --- |
| Catalog | Yes | Return error or valid cached copy per policy |
| Pricing | Yes when displaying/setting price | Never substitute price 0 or disallowed stale price |
| Inventory | Yes when committing availability/checkout | Show `UNKNOWN` or block purchase depending on contract |
| Reviews | Usually no | Omit reviews section or mark unavailable |
| Recommendations | Usually no | Show fewer suggestions or valid cached data |
| Promotions | Depends on business rules | Never silently drop mandatory discount logic |
| Delivery ETA | Depends on checkout stage | Distinguish estimated vs. guaranteed delivery |

**Optional does not mean returning fake data.** If Reviews times out, return an unavailable state rather than acting as if the product has zero reviews.

### 9.1. Partial response example

~~~json
{
  "productId": "BOOK-101",
  "name": "Java Book",
  "price": {
    "amountMinor": 150000,
    "currency": "VND"
  },
  "inventory": {
    "status": "IN_STOCK",
    "available": 8
  },
  "reviews": {
    "status": "UNAVAILABLE",
    "items": []
  },
  "recommendations": {
    "status": "READY",
    "items": [
      { "productId": "BOOK-102" }
    ]
  }
}
~~~

This is an illustrative contract. Clients must distinguish:

- **READY with empty items:** no matching data exists.
- **UNAVAILABLE:** data could not be retrieved within budget.
- **STALE:** cached data of a known age.
- **ERROR:** failure beyond fallback capability.

Never optimize latency by sacrificing the correctness of pricing, access permissions, payments, or committed inventory.

## 10. Overall deadlines vs. per-call timeouts

A **timeout** bounds waiting on a single operation.  
A **deadline** bounds the duration of the **entire request/workflow**.

Example where BFF has a 400 ms deadline:

~~~text
Client budget          400 ms
Gateway/routing         45 ms
Remaining at BFF       355 ms
BFF aggregation         25 ms
Network/response        30 ms
Budget for child calls 300 ms
~~~

If Inventory is configured with an 800 ms timeout, it can keep working well past the point where the client is still waiting. That drives up wasted work during overload.

Rules:

1. Set the overall deadline at ingress based on the SLO.
2. Propagate remaining budget across layers or use framework-supported deadline propagation.
3. A child timeout must never exceed the parent's remaining time.
4. Separate connect timeout, response timeout, and queue acquisition timeout.
5. Retries share the same budget; never reset the deadline on each attempt.
6. Optional calls should cut off earlier than the required path.
7. Parent timeout should cancel underlying operations where client/transport supports it.
8. Never assume cancellation immediately halts work on a remote server.

### 10.1. Parallel does not mean splitting the budget equally

If three parallel children must finish within 300 ms, you do not have to mechanically give each 100 ms. Because their execution overlaps, you can set reasonable caps per dependency's SLO while staying within the shared deadline.

Conversely, for a sequential chain **Catalog → Pricing → Inventory**, reserve budget for downstream steps. If Catalog consumes the whole 300 ms, later steps have little chance of succeeding.

## 11. Absolute deadlines, monotonic clocks, and clock skew

Within a Java process, measure **elapsed time** with a monotonic clock such as `System.nanoTime()`. Never use wall-clock system time—which can jump due to adjustments—for short wait intervals.

Example deadline tracking class:

~~~java
import java.time.Duration;

public final class RequestBudget {
    private final long endNanos;

    private RequestBudget(long endNanos) {
        this.endNanos = endNanos;
    }

    public static RequestBudget start(Duration budget) {
        if (budget.isZero() || budget.isNegative()) {
            throw new IllegalArgumentException("budget must be positive");
        }
        return new RequestBudget(System.nanoTime() + budget.toNanos());
    }

    public Duration remaining() {
        long nanos = Math.max(0L, endNanos - System.nanoTime());
        return Duration.ofNanos(nanos);
    }

    public boolean expired() {
        return endNanos - System.nanoTime() <= 0L;
    }
}
~~~

This snippet illustrates short deadlines within **the same process**. Production systems need input bounds and overflow handling for very large durations.

**Never pass `System.nanoTime()` directly across microservices**, because monotonic clocks on separate processes do not share a common origin. RPC protocols can transmit remaining duration or a deadline designed to account for clock skew.

Even if a client sends an arbitrary deadline, the server must still **cap it against internal limits**; never let clients tie up workers indefinitely.

## 12. Cancellation and orphan work continuing after timeout

An HTTP client timeout does not prove the remote server stopped working:

- The request may already be received and executing a database query.
- Cancellation signals may not propagate across frameworks.
- An already-queued task can still execute after the caller leaves.
- A remote operation with side effects may have already committed.
- A new retry may arrive before the old attempt finishes.

To minimize wasted work:

- Set proper timeouts on HTTP/DB clients.
- Propagate cancellation to tasks and queries where supported.
- Check request context before expensive operations or side effects.
- Bound in-flight counts and queues.
- Measure tasks continuing after parent cancellation.
- For side effects, use idempotency and business state to resolve uncertain outcomes.

Especially for payments: **a timeout does not mean unpaid**. Query transaction status before retrying.

## 13. Spring WebFlux example: parallel calls with controlled fallback

A Product Page BFF can call multiple dependencies via reactive `WebClient`:

~~~java
import java.time.Duration;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Mono;

@Service
public class ProductPageService {

    private final CatalogClient catalog;
    private final PricingClient pricing;
    private final InventoryClient inventory;
    private final ReviewsClient reviews;

    public ProductPageService(
            CatalogClient catalog,
            PricingClient pricing,
            InventoryClient inventory,
            ReviewsClient reviews
    ) {
        this.catalog = catalog;
        this.pricing = pricing;
        this.inventory = inventory;
        this.reviews = reviews;
    }

    public Mono<ProductPage> load(String productId) {
        Mono<ProductInfo> info = catalog.fetch(productId)
            .timeout(Duration.ofMillis(180));

        Mono<PriceQuote> price = pricing.quote(productId)
            .timeout(Duration.ofMillis(200));

        Mono<StockStatus> stock = inventory.status(productId)
            .timeout(Duration.ofMillis(200));

        Mono<ReviewSummary> review = reviews.summary(productId)
            .timeout(Duration.ofMillis(100))
            .onErrorReturn(ReviewSummary.unavailable());

        return Mono.zip(info, price, stock, review)
            .map(tuple -> new ProductPage(
                tuple.getT1(),
                tuple.getT2(),
                tuple.getT3(),
                tuple.getT4()
            ))
            .timeout(Duration.ofMillis(350));
    }
}
~~~

`CatalogClient`, `PricingClient`, `InventoryClient`, `ReviewsClient`, `ProductInfo`, `PriceQuote`, `StockStatus`, `ReviewSummary`, and `ProductPage` are illustrative application abstractions, not built-in classes.

In the example:

- Catalog, Pricing, and Inventory are treated as **required**.
- Reviews is optional; on error or timeout it returns an unavailable state.
- `Mono.zip` waits for component `Mono`s to finish and combines the results.
- The overall timeout caps total waiting time.
- Calls run concurrently if the client adapters are genuinely asynchronous.

Additions needed for production:

1. Propagate the parent deadline; do not reset 350 ms after time already spent at the Gateway.
2. Configure connect/read/response timeouts, max body size, and connection pools in the HTTP client.
3. Bound concurrency and rate limit; being reactive does not give dependencies infinite capacity.
4. Map errors properly for required dependencies; never return HTTP 200 with fake prices.
5. Instrument tracing and metrics per child span.
6. Test cancellation: canceling a subscription does not guarantee the backend stops processing.
7. Never run blocking JDBC or synchronous network I/O on the event loop.
8. Narrow fallback conditions; `onErrorReturn` swallows every error type in this example, whereas production may need to distinguish timeouts from permission or contract errors.

Fixed timeouts here are for learning clarity, not default recommended SLOs.

## 14. Blocking I/O, thread pools, and bounded queues

With blocking I/O, spawning fan-out calls across too many threads or an unbounded executor can exhaust resources uncontrollably.

An example bounded executor:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public final class InventoryExecution {
    public static ThreadPoolExecutor boundedPool() {
        return new ThreadPoolExecutor(
            12, 12,
            0L, TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(100),
            new ThreadPoolExecutor.AbortPolicy()
        );
    }
}
~~~

The numbers **12 workers and queue size 100** are illustrative and must be tuned via load testing and Inventory capacity.

When the queue is full, `RejectedExecutionException` should be translated into an overload response or appropriate fallback. Executors are shared lifecycle-managed resources—**never create one per HTTP request**.

If Pricing, Reviews, and Inventory share one pool, slow Reviews calls can consume all workers and starve Pricing. Consider **bulkheads by dependency or priority**, combined with separate connection pools when necessary.

### 14.1. Virtual threads do not eliminate downstream load

Java 21 virtual threads reduce the cost of many I/O-waiting blocking tasks under suitable conditions. However:

- DB connection pools remain finite.
- Downstreams can still handle only a bounded QPS.
- Sockets, memory, and rate limits remain constrained.
- One request spawning 100 child calls still multiplies load.
- Semaphores, rate limiters, queue caps, or bulkheads are still needed even when threads are cheap.

Virtual threads improve the **programming model**, not fan-out amplification automatically.

## 15. Bulkheads: isolating slow dependencies from healthy ones

A **bulkhead** partitions resource quotas so degradation in one dependency cannot consume all shared capacity.

Hypothetical limits:

~~~text
Inventory:        max 30 in-flight calls
Pricing:          max 40 in-flight calls
Reviews:          max 10 in-flight calls
Recommendations:  max  8 in-flight calls
~~~

Specify:

- Max concurrent calls per instance.
- Max wait/queue length.
- Rejection semantics (fail fast, fallback, 503, or 429 per contract).
- Metrics for permits in use, queue wait, rejections, and latency.
- Caller replica count; 30 permits per replica across 10 replicas equals up to 300 calls to the backend.

An illustrative semaphore:

~~~java
import java.time.Duration;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

public final class BoundedInventoryClient {
    private final Semaphore permits = new Semaphore(30);
    private final InventoryClient delegate;

    public BoundedInventoryClient(InventoryClient delegate) {
        this.delegate = delegate;
    }

    public StockStatus fetch(String sku, Duration waitBudget)
            throws InterruptedException {
        long nanos = Math.max(0L, waitBudget.toNanos());

        if (!permits.tryAcquire(nanos, TimeUnit.NANOSECONDS)) {
            throw new InventoryOverloadedException();
        }

        try {
            return delegate.fetchStock(sku);
        } finally {
            permits.release();
        }
    }
}
~~~

`InventoryClient`, `StockStatus`, and `InventoryOverloadedException` are illustrative domain types. Configure a timeout on `delegate.fetchStock`, because if a call hangs forever, the permit remains held.

With async APIs, release the permit when the operation completes or cancels properly—**never release immediately after creating the future**.

## 16. Admission control and load shedding

A service nearing saturation is usually better off **rejecting part of the work** than accepting everything and timing out every request.

Options:

- Cap concurrency when in-flight requests cross a threshold.
- Keep queues small and bounded.
- Rate-limit per client/tenant.
- Shed optional branches such as Recommendations.
- Pause heavy reporting jobs while checkout is overloaded.
- Prioritize resources for critical business actions.
- Return HTTP 429 or 503 according to error semantics and API contract.

Never use "load shedding" to skip security checks or mandatory transaction logic. If Pricing is overloaded, returning a clear error is far better than returning price `0` just to send HTTP 200.

## 17. Retries: helpful for transient faults, dangerous for tails

Retries help with transient failures like a brief connection reset. However, if a dependency is slow due to queue saturation, retries add more load and lengthen queues.

Retry policy:

1. Retry only semantically safe operations.
2. Cap attempt counts.
3. Exponential backoff with jitter.
4. Enforce a **retry budget** as a ratio of traffic.
5. Do not retry at multiple layers for the same logical operation.
6. Do not retry when insufficient parent deadline remains.
7. For operations with side effects, require an idempotency key and deterministic state checks.
8. Monitor retry rate, retry success rate, and retry-amplified QPS.

For example, with 180 ms left in a request:

- The first attempt waited 130 ms and timed out.
- Only 50 ms remain before backoff and response serialization.
- If downstream normally takes 90 ms, retrying again adds little value and increases load.

**A retry after timeout is never "free."** It consumes the caller's remaining budget.

## 18. Hedged requests: adding a controlled backup attempt

**Hedging** sends a backup attempt if the first shows signs of being a straggler, taking whichever valid result completes first.

~~~text
t=0   Send read to replica A
t=90  A has not replied; send backup read to replica B
t=110 B returns success; accept result
t=120 A may still process even if caller attempts cancel
~~~

Hedging helps when replica latencies have an independent component. Apply it only when:

- The operation is read-only/idempotent or reliably deduplicated.
- Both hedge count and share of hedged requests are capped.
- Backup replicas reside in an appropriate failure domain; avoid hitting the same shared bottleneck.
- Returned data satisfies the consistency contract.
- Sufficient deadline and resources exist.
- Metrics track both p99 benefit **and extra load**.
- Hedging can be disabled quickly when the backend saturates.

Never hedge payment charges or state writes without strict idempotency design. Hedging can inject **extra load directly into an already overloaded service**.

## 19. Circuit breakers: failing fast when a dependency degrades

A circuit breaker typically has three states:

- **CLOSED:** allows calls and collects error/slow-call metrics.
- **OPEN:** rejects new calls immediately.
- **HALF_OPEN:** lets a limited number of probe calls through to check recovery.

For optional Reviews, an OPEN breaker lets the BFF quickly return `UNAVAILABLE` instead of stalling the parent request. For required Pricing, an OPEN breaker should return a structured error—never a fake price.

A circuit breaker does not replace:

- Deadlines and timeouts.
- Bulkheads/concurrency limits.
- Rate limiting.
- Caching strategies.
- Monitoring DB/network overload.
- Business fallback semantics.

Ensure slow-call and failure-call thresholds use adequate sample sizes and windows; 1 failure out of 2 requests should not trip a region-wide block immediately.

## 20. Caching to reduce fan-out on the hot path

Multiple cache layers exist:

| Layer | Suitable data | Watch-outs |
| --- | --- | --- |
| Browser/CDN | Static assets, images | TTL, invalidation |
| BFF/edge | Public product summaries | Cache key, personalization |
| Local cache | SKU metadata, policy snapshots | Data divergence across replicas |
| Distributed cache | Catalogs, recommendations | Cache itself can overload |
| Read model/materialized view | Pre-built aggregated pages | Eventual consistency, projection lag |
| DB buffer/query cache | Hot read data | Locks, IOPS, invalidation |

Caching reduces outbound calls and latency on **cache hits**. However, with a 95% hit rate, the remaining 5% misses can still determine p99; measure the **cache miss penalty** and differences across cohorts.

### 20.1. Request coalescing and cache stampede

When a hot product's TTL expires, hundreds of concurrent requests can miss simultaneously and call the same dependency. This is a **thundering herd / cache stampede**.

**Request coalescing / single-flight** lets multiple concurrent requests for the same key share a single fetch:

~~~text
Request A --\
Request B ---> Shared fetch BOOK-101 ---> Cache ---> A/B/C
Request C --/
~~~

Requirements:

- Keys with full context: tenant, currency, locale, customer segment, permissions, version.
- Never coalesce personalized results across different users.
- Cap waiter count and wait duration.
- Handle failed shared fetches cleanly so the in-flight map never leaks keys.
- Track coalesced count and wait duration metrics.

Using only `productId` as a cache key when prices differ per tenant can leak data or miscalculate charges.

### 20.2. Stale-while-revalidate

You can return permitted stale data while refreshing in the background for fields like descriptions or recommendations. **Do not default to stale cached price/stock to charge money**, because transactional prices have specific freshness and business policies.

Stale values need a clear maximum age, source, version, and acceptance rules.

## 21. Materialized views: moving fan-out off the request path

Another architectural option is building a **ProductPageReadModel** from Catalog, Reviews, and Recommendations events. When a client calls the BFF, the BFF reads the projection instead of fanning out to every service.

~~~mermaid
flowchart LR
  CAT[Catalog events] --> BROKER[Event broker]
  REV[Review events] --> BROKER
  REC[Recommendation events] --> BROKER
  BROKER --> PROJ[Projection builder]
  PROJ --> STORE[(Product page read model)]
  CLIENT[Client] --> BFF[BFF]
  BFF --> STORE
  BFF --> LIVE[Authoritative price/stock if required]
~~~

Benefits:

- Fewer calls on the critical path.
- Less tail amplification and runtime load.
- Easy to cache and optimize reads for UX.
- Keeps serving fast even when downstream services momentarily slow down.

Trade-offs:

- Eventual consistency.
- Projection lag and replay/backfill needs.
- Outbox/inbox, idempotency, and event ordering.
- Schema/version management and ownership.
- Data authorization and cache invalidation.

Do not turn a projection into the authoritative source for fields requiring live verification at checkout.

## 22. Batching: reducing N+1 calls

If a page displays 30 SKUs and the BFF sends 30 separate requests to Inventory, consider a batch endpoint:

~~~http
POST /api/inventory/batch-lookup HTTP/1.1
Content-Type: application/json

{
  "skus": ["SKU-1", "SKU-2", "SKU-3"]
}
~~~

Batching reduces connection overhead and fan-out pressure. However:

- Bound batch size and body size.
- Per-item partial errors may be required.
- One slow item should not unnecessarily stall the entire batch.
- Queries with huge lists can produce bad DB execution plans.
- Prevent any single tenant from sending unbounded batches.
- Separate batches by workload type if prioritization is needed.

The goal is not merely fewer HTTP requests, but lower **total resource cost** and better actual p99.

## 23. Lazy loading and conditional fan-out

Not all page data needs to arrive in the initial response:

- Below-the-fold reviews can load when the user scrolls or opens them.
- Recommendations can load after primary content renders.
- Shipping ETA is called only when an address is available.
- Product metadata can live in a read model.
- Identical fields requested by multiple components can be merged and cached.

Some applications use **GraphQL/DataLoader** to batch field lookups and prevent N+1 queries. However, GraphQL does not automatically solve N+1: resolvers can still call downstream services repeatedly without proper batching/coalescing.

Balance:

- Critical requests return quickly.
- Client contracts remain clear and consistent.
- The UI does not spawn dozens of uncontrolled separate requests.
- Cancellation triggers when the user leaves the page.
- Data adheres to a defined freshness policy.

## 24. Distributed tracing to locate slow paths

An example trace:

~~~text
Product BFF                 0-360 ms
  Catalog GET              10-55 ms
  Pricing GET              11-110 ms
  Inventory GET            12-290 ms
  Reviews GET              13-210 ms
  Recommendations GET      13-125 ms
  Response aggregation    290-360 ms
~~~

Tracing helps answer:

- Are children truly parallel or accidentally sequential?
- Which branch lies on the critical path?
- Where do queue waits and connection acquisitions occur?
- Are retries or hedges creating redundant work?
- Do child requests continue running after parent timeout?
- Is the same key fetched repeatedly due to a cache stampede?
- Does a slow request traverse services sharing a bottleneck?

**Never sum all child durations** and claim that as the parent's wall-clock latency: intervals can overlap.

Tracing must propagate context across services. Sampling can miss p99.9; retain slow/error traces where appropriate and pair them with histograms/metrics for the complete picture.

## 25. Required instrumentation and metrics

| Category | Metric | Purpose |
| --- | --- | --- |
| Endpoint | Request duration histogram | p50/p95/p99 by route |
| Dependency | Outbound duration histogram | Identify slow dependencies |
| Fan-out | Child calls per parent | Measure amplification |
| Critical path | Latest required completion | Identify stragglers dictating latency |
| Retry | Attempts per operation | Guard against retry storms |
| Hedging | Extra attempts, winner rate | Evaluate benefit vs. cost |
| Queue | Wait, depth, rejected | Detect saturation |
| Connection pool | Active/pending, acquire timeout | Separate queueing from network latency |
| Cache | Hit, miss, stale served, stampede | Explain miss-driven tails |
| Fallback | Partial response rate | Monitor user experience quality |
| Cancellation | Aborted work, late completions | Quantify wasted work |
| Runtime | CPU, GC, memory, I/O | Pinpoint bottlenecks |
| Business | Checkout errors, price mismatches | Avoid sacrificing correctness |

### 25.1. Never average percentiles across replicas

If Pod A has p99 = 100 ms over 100 requests, Pod B has p99 = 200 ms over 1,000 requests, and Pod C has p99 = 500 ms over 10,000 requests, do not average those three p99 numbers to get cluster p99.

Aggregate distributions using **compatible histogram buckets, raw observations, or mergeable sketches**. Check sample counts and ensure identical time windows.

### 25.2. p99.9 requires enough samples

With 1,000 requests, on average only one request falls in the slowest 0.1% tail. Thus p99.9 estimates are very noisy at low volume.

Check:

- Total request count.
- How timeouts and errors are recorded.
- Histogram bucket resolution.
- Region/tenant/version/cohort breakdown.
- Cache hits vs. misses.
- Response size and traffic bursts.
- Evaluation time window.

Never report p99 solely for successful requests while dropping timeouts; that produces falsely "green" dashboards.

### 25.3. Avoid high-cardinality metric labels

Never place raw URLs containing `orderId`, `userId`, `traceId`, `email`, or per-request IDs into Prometheus labels. Use route templates and dependency operations; `traceId` belongs in tracing systems with sensitive-data controls.

## 26. SLOs and error budgets for aggregated endpoints

An illustrative SLO:

> 99% of `GET /product-page/{id}` requests must return essential data within 400 ms, measured at the ingress server over a 28-day window for target markets.

Clarify:

- Are 5xx/timeouts counted, or only latency of successes?
- Is a partial response missing Reviews considered a success?
- Is missing Pricing or Inventory considered a success?
- How long may data be stale?
- Which regions/tenants/clients are in scope?
- Which window and histogram method apply?

**A latency SLO does not replace a correctness SLO.** Returning HTTP 200 in 100 ms with price `0` because Pricing timed out is wrong even if p99 looks good.

When a BFF has 20 required branches, "each branch has p99 < 400 ms" does not prove the BFF achieves p99 < 400 ms. Dependency SLOs must derive from the call graph, tail probabilities, and overlap.

Architectural levers:

- Reduce required child calls.
- Cache data with suitable freshness.
- Batch lookups.
- Use read models.
- Reduce queue waits and maintain headroom.
- Enforce deadlines and fail fast when uncompletable.
- Fall back only where the domain permits.

## 27. Controlled testing: injecting a slow branch

A load test should start with a baseline:

1. Measure BFF p50/p95/p99, throughput, and error rate.
2. Measure dependency histograms, queue waits, and connection pools.
3. Count child attempts per external request.
4. Separate cache hits from misses.
5. Capture traces of slow requests.

Then inject faults in an isolated environment:

- Slow down 1% of Inventory requests by 700 ms.
- Time out 5% of Reviews requests.
- Trigger simultaneous misses on the Catalog shared cache.
- Saturate the database connection pool.
- Introduce network jitter in one zone.
- Hit worker queue limits.
- Have clients cancel before receiving responses.
- Toggle retries and hedging at various levels.

Verify:

- How BFF p99 responds.
- How much downstream load increases.
- Whether partial responses match the contract.
- Whether required data returns fake or disallowed stale values.
- Whether orphaned requests keep running.
- How quickly the system recovers after bursts.

Never run fault injections that trigger duplicate payments, emails, or real data writes in an uncontrolled production environment.

## 28. Example: optimizing Product Page from wait-all to deadline-driven design

Hypothetical baseline:

~~~text
Traffic                     1,000 page requests/s
Fan-out                     20 child calls/request
BFF p50                     110 ms
BFF p95                     650 ms
BFF p99                   1,200 ms
Reviews p99                 700 ms
Inventory p99               400 ms
Downstream calls/s       20,000
~~~

### Step 1 — Identify the critical path

Tracing shows Reviews is optional, yet the BFF waits for it as if required. Update the contract so the BFF can return the page before Reviews is ready.

### Step 2 — Reduce fan-out

Ten SKU inventory lookups are merged into a single batch. Catalog metadata is cached with proper keys. Recommendations use a read model or cache where suitable. Reduce work on the hot path instead of merely raising timeouts.

### Step 3 — Enforce deadlines

The BFF receives a 400 ms budget at ingress and propagates remaining time to child calls. Reviews gets a 100 ms cutoff, and the whole request never waits past the defined deadline.

### Step 4 — Isolate resources

Inventory, Pricing, and Reviews use dedicated bulkheads and bounded queues. If Reviews overloads, return `unavailable` for the optional section without starving Pricing threads or connections.

### Step 5 — Constrain retries

Do not retry unconditionally when queues are saturated. Keep retry attempts bounded, jittered, and within the remaining deadline.

### Step 6 — Re-measure and canary

Hypothetical post-optimization result:

~~~text
BFF p50                      95 ms
BFF p95                     240 ms
BFF p99                     380 ms
Downstream calls/s        8,000
Reviews unavailable rate      2%
Pricing correctness errors    0
~~~

Illustrative numbers are not real benchmarks. Validate peak traffic, cache misses, region failovers, version rollouts, and business invariants before finalizing the design.

## 29. Common mistakes

1. Monitoring only average latency and ignoring p95/p99.
2. Setting child p99 SLOs and assuming the parent gets the same p99.
3. Summing every child's p99 as if all calls were sequential.
4. Waiting on all branches even when Reviews/Recommendations are optional.
5. Setting child timeouts longer than the parent's remaining deadline.
6. Failing to propagate deadlines across layers.
7. Retrying every timeout when the backend already has saturated queues.
8. Hedging every request, doubling load.
9. Using unbounded queues to "never drop requests," inflating tails and memory.
10. Sharing one thread pool across critical and non-critical dependencies.
11. Assuming virtual threads give the backend infinite capacity.
12. Calling dozens of single-SKU APIs without batching.
13. Leaving hot keys uncached/uncoalesced and suffering cache stampedes.
14. Omitting tenant, currency, user segment, or access scope from cache keys.
15. Falling back to price `0` when Pricing is slow.
16. Using stale stock data to commit fulfillment when business rules forbid it.
17. Optimizing services that are not on the critical path.
18. Ignoring queue waits and connection acquisition time.
19. Overlooking correlated failures across dependencies.
20. Timing out on the caller while the server keeps working, amplifying load.
21. Not instrumenting retries, hedges, and cancellations.
22. Averaging p99 across Pods.
23. Dropping timed-out requests from latency metrics and claiming p99 looks good.
24. Testing against a single cached hot SKU that fails to reflect production.
25. Skipping tests for cache miss spikes and overload.
26. Returning partial responses without informing the client which sections are unavailable.
27. Conflating HTTP success with business correctness.
28. Leaving fallbacks, SLOs, and runbooks without owners.
29. Enabling new features that increase fan-out without measuring downstream capacity.
30. Failing to bound child calls driven by client-controlled input.

## 30. Fan-out endpoint design checklist

### Architecture

- [ ] Call graph and critical path mapped.
- [ ] Child calls per parent request capped.
- [ ] Dependencies classified as required vs. optional by business rules.
- [ ] Explicit partial response contract and fallback semantics defined.
- [ ] Batching, caching, and coalescing applied where appropriate.
- [ ] Financial, inventory, and authorization data protected from unsafe fallbacks.

### Deadlines, concurrency, and overload protection

- [ ] Overall request deadline enforced.
- [ ] Child timeouts never exceed remaining budget.
- [ ] Connect, response, and queue timeouts configured separately.
- [ ] Executors, connection pools, and queues bounded.
- [ ] Bulkheads isolate dependencies prone to cascading failures.
- [ ] Retries bounded and not stacked across multiple layers.
- [ ] Hedging restricted to eligible operations with guardrails.
- [ ] Cancellation propagated wherever supported.
- [ ] Load shedding and fail-fast active under genuine saturation.

### Observability and testing

- [ ] Histograms track p50/p95/p99/p99.9 where volume supports them.
- [ ] Outbound latency and queue metrics instrumented per dependency.
- [ ] Distributed tracing captures slow and error requests.
- [ ] Metrics track child attempts, retries, hedges, and fallbacks.
- [ ] Cache hits and misses measured separately.
- [ ] Percentiles never averaged across replicas.
- [ ] Stragglers, correlated failures, stampedes, and overload tested.
- [ ] Business guardrails verified, never inflating p99 by dropping errors.

## 31. Self-check questions

**1. Why can 20 calls each slow 1% of the time slow down 18% of parent requests?**  
If calls are independent and all required, the probability of at least one slow call is **$1 - 0.99^{20} \approx 18.2\%$**.

**2. If three parallel calls each take 100 ms, must the parent wait 300 ms?**  
No. If truly parallel and all three are awaited, waiting time is roughly 100 ms plus overhead.

**3. Why can't you use `max(child p99)` as the parent p99?**  
Because the maximum of multiple random variables has a different distribution than any individual child; tail amplification depends on $n$ and correlation.

**4. When does the independence assumption break down?**  
When multiple children share a backend, network, node, zone, or suffer simultaneous overload.

**5. What is wrong with a 1,000 ms child timeout when the parent has 100 ms remaining?**  
The child can tie up resources long after the parent expires, generating wasted work.

**6. Does a Payment call timeout mean the payment was not charged?**  
No. Use idempotency and query transaction status before retrying.

**7. Why can Reviews fall back while Pricing must not return 0?**  
Reviews are usually optional; pricing is transactional data with strict correctness and freshness requirements.

**8. Do virtual threads eliminate the need for bulkheads?**  
No. Downstreams, connection pools, and databases still have finite capacity.

**9. Does a 95% cache hit rate guarantee good p99?**  
No. The 5% misses can be slow enough to dominate p99.

**10. When is hedging dangerous?**  
When it adds load to a shared bottleneck, when the operation has side effects, or when it lacks limits.

**11. Why is averaging per-Pod p99 values wrong?**  
Percentiles are properties of a distribution; aggregate histograms or observations properly instead.

**12. What should you measure to tell whether p99 stems from queue wait or service logic?**  
Queue wait, connection acquisition time, request duration, downstream spans, saturation, and retry attempts.

**13. What are the trade-offs of replacing runtime fan-out with a read model?**  
Lower latency in exchange for eventual consistency, projection lag, and data update/recovery ownership.

**14. Can you improve p99 by excluding timed-out requests from metrics?**  
No. That distorts measurement; record timeouts and errors under explicit policies.

**15. Does an endpoint returning HTTP 200 quickly without a price meet requirements?**  
No, if price is a required field. A latency SLO never replaces a correctness SLO.

## 32. References

- Google Research — The Tail at Scale: https://research.google/pubs/the-tail-at-scale/
- Google SRE Book — Addressing Cascading Failures: https://sre.google/sre-book/addressing-cascading-failures/
- Google SRE Book — Handling Overload: https://sre.google/sre-book/handling-overload/
- Google SRE Book — Service Level Objectives: https://sre.google/sre-book/service-level-objectives/
- OpenTelemetry — Traces: https://opentelemetry.io/docs/concepts/signals/traces/
- OpenTelemetry — Metrics: https://opentelemetry.io/docs/concepts/signals/metrics/
- Prometheus — Histograms and Summaries: https://prometheus.io/docs/practices/histograms/
- Spring Framework — WebClient: https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html
- Project Reactor — Reference Guide: https://projectreactor.io/docs/core/release/reference/
- Resilience4j — Documentation: https://resilience4j.readme.io/docs
- gRPC — Deadlines: https://grpc.io/docs/guides/deadlines/

**Remember:** Fan-out reduces latency for steps that can execute in parallel, but increases the odds of hitting a straggler and multiplies downstream load. Sustainably reducing tail latency requires **fewer required branches, critical-path control, caching and batching, cross-layer deadlines, bounded concurrency, conditional retries/hedging, distribution-aware observability, and preserving business correctness**.

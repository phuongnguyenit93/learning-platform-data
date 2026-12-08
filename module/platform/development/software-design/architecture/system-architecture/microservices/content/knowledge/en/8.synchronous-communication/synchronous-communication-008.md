# Avoiding Long Call Chains and Unnecessary Sequential Calls

> **Principle:** In a microservices system, every synchronous call on the user-facing response path consumes latency budget and can propagate failures from dependent services. Identify the **critical path**, keep only decisions that truly must finish before replying, parallelize independent steps safely, batch repeated calls, and move non-blocking work off the response path. Never trade business correctness for a prettier latency number.

This lesson belongs to **Synchronous Communication** in system and microservices architecture. The focus is not merely reducing HTTP/gRPC request counts, but eliminating **unnecessary sequential wait dependencies**, **request amplification**, and **load bottlenecks** while preserving business boundaries, data ownership, and consistency rules.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish internal service processing time from end-to-end response time.
2. Identify **sequential call chains**, **fan-out**, **remote N+1**, the **critical path**, and unnecessary back-and-forth calls.
3. Evaluate which steps must be sequential, which can run in parallel, and which can execute asynchronously later.
4. Explain when batching, composite APIs, caching, read models, and event-driven processing reduce wait dependencies.
5. Design appropriate timeouts, deadlines, retries, concurrency limits, idempotency, and fault handling.
6. Use distributed tracing and metrics to pinpoint real bottlenecks and re-measure p95/p99, throughput, and reliability.
7. Design Java/Spring Boot examples for bounded parallel calls and eliminating RPC loops.

## 2. What Is a Long Synchronous Call Chain?

A UI request may traverse multiple microservices:

~~~text
Browser
  |
  v
API Gateway
  |
  v
Order Service
  |
  +--> Customer Service
           |
           +--> Address Service
                    |
                    +--> Region Service
                             |
                             +--> Tax Service
                                      |
                                      +--> Policy Service
~~~

When services must wait one after another for downstream results before replying upstream, you have a **deep synchronous call chain**. Each hop adds connection setup/acquisition, authentication, network transit, serialization/deserialization, business processing, database access, server queuing, and response writing.

A multi-call flow is not automatically wrong. Some decisions genuinely depend on prior outputs, such as calculating tax after resolving the shipping address. However, when intermediate services merely relay data, or later steps do not affect the immediate user response, deep chains introduce avoidable cost.

### 2.1. Common Consequences

- **Accumulated latency:** the outermost service waits across multiple downstream hops.
- **Tail latency:** one slow branch sharply degrades end-to-end p95/p99.
- **Availability coupling:** one slow or failing dependency can fail the entire request.
- **Request amplification:** one external request generates many internal requests.
- **Resource exhaustion:** threads, connections, pools, or databases stay tied up while waiting.
- **Harder debugging:** logs, traces, and retries spread across many services.
- **Change coupling:** pass-through APIs get forced to change in lockstep.

The design objective is **reducing mandatory wait times and runtime coupling**, not banning every RPC.

## 3. Critical Path: The Execution Path Governing Response Time

The **critical path** is the chain of dependent tasks with the longest cumulative duration among work required to build the response. For a simple request:

~~~text
Validate request
      |
      +--> Query Pricing --------+
      |                          +--> Assemble response
      +--> Query Inventory ------+
~~~

If Pricing and Inventory are independent once SKU and quantity are known, both branches can launch concurrently and join afterward. Conversely:

~~~text
Get shipping address
      |
      v
Choose delivery region
      |
      v
Compute shipping fee
~~~

If the fee depends on delivery region, calling the final step before knowing the region produces wrong data. Reducing depth here requires redesigning contracts or placing related decisions within the right bounded context—not spawning extra threads and hoping order stops mattering.

### 3.1. Sequential Cost Model

For three RPCs executed sequentially A → B → C:

~~~text
T_sequential ~= T_A + T_B + T_C + T_overhead
~~~

Illustrative example with fixed assumptions:

~~~text
Authentication         20 ms
Customer lookup        50 ms
Address lookup         65 ms
Tax calculation        90 ms
Response assembly      15 ms
----------------------------
Approximate total     240 ms
~~~

These figures are educational assumptions. Real latencies follow distributions, vary with load, and interact across dependencies. In production, measure end-to-end timings from live traffic.

### 3.2. Parallel Cost Model

If two independent tasks take 70 ms and 110 ms:

~~~text
Sequential:
  Work A (70) -> Work B (110)     ~= 180 ms

Parallel:
  Work A (70) ----------------+
                             +--> Join  ~= 110 ms + overhead
  Work B (110) ---------------+
~~~

Under ideal conditions, parallel completion approximates **the slowest branch**, plus coordination and aggregation overhead. Total CPU and network work still occur—and concurrent pressure on downstreams actually increases.

### 3.3. Never Sum Individual p95s as End-to-End p95

p95 is a percentile of a distribution. The sum of per-RPC p95s does not equal end-to-end p95; similarly, the maximum of per-branch p99s is not the combined p99 across branches. End-to-end traces provide far more reliable evidence than arithmetic on isolated percentiles.

**Distinguish:** sum of span durations in a trace, user-perceived wait time, and resource utilization are three different quantities.

## 4. Three Structural Patterns That Cause Slowness

### 4.1. Deep Multi-Tier Chains

~~~text
Client -> A -> B -> C -> D -> E -> Database
~~~

A depends on E through multiple intermediaries. If B–D own no distinct business decisions and merely forward requests, review API boundaries and service responsibilities.

### 4.2. Remote N+1

An endpoint returns 100 orders and calls the Customer API for each order to fetch customer names:

~~~text
GET /orders
  |-> read 100 orders
  |-> getCustomer(order 1)
  |-> getCustomer(order 2)
  |-> getCustomer(order 3)
  ...
  +-> getCustomer(order 100)
~~~

This is the network equivalent of the **N+1 query problem**. With 100 orders, it fires 100 RPCs to Customer—and even more if each order has line items querying Catalog. Executed sequentially, cumulative latency explodes; executed unboundedly in parallel, Customer gets hammered by sudden traffic spikes.

### 4.3. Nested Fan-Out

~~~text
Gateway (1 request)
  |
  v
Aggregator
  |----> A: 20 internal calls
  |----> B: 30 internal calls
  +----> C: 10 internal calls
                 |
                 +--> D: 20 more calls
~~~

One external request can trigger dozens or hundreds of internal calls. Parallelism reduces caller latency under light load yet inflates total workload, queuing, and timeout risk under heavy load.

**Depth** governs the critical path; **breadth** governs fan-out, resource consumption, and the probability of hitting a slow tail branch. Measure both separately.

## 5. Classifying Calls by Business Meaning

Before optimizing, ask whether each step belongs to **the API's promise**.

| Step Type | Examples | Handling Strategy |
| --- | --- | --- |
| Mandatory for a correct reply | Auth checks; final price quote; transaction confirmation rules | Keep on critical path; shorten and guard deadlines |
| Needed in response, independent | Fetching profile and order list for a dashboard | Parallelize or use a composite API |
| Optional for UX | Recommendations, badges, secondary images | Apply fallbacks or load separately |
| Does not affect immediate result | Confirmation email, analytics, search indexing | Defer via events/queues where appropriate |
| Aggregated data tolerant of lag | Reporting tables, search indexes, display history | Read models/projections or caches |
| Cross-context state mutations | `ReserveStock`, `CapturePayment` | Design clear state machines/transactions, then pick sync/async |

If a service only promises "request received", it can return `PENDING` per contract. If the response promises "paid", Payment must provide verified state evidence before making that promise.

### 5.1. Distinguishing Acceptance from Completion

~~~text
201 Created:
  orderId = O-1001
  status  = CONFIRMED
  meaning: policy-required confirmation checks have completed

202 Accepted:
  orderId = O-1001
  status  = PENDING
  meaning: system accepted the request; remaining steps continue processing
~~~

Returning 202 reduces browser wait time, yet does not shorten **actual business completion time**. Users need a way to query status or receive notifications when complete.

## 6. Observe with Distributed Tracing Before Changing Code

First, measure real request shapes instead of guessing from code diagrams. A distributed trace should show:

- Spans for Gateway and each service with parent-child relationships.
- Endpoint/RPC names, start/end times, statuses, errors, and retries.
- Local work duration vs. downstream wait time.
- Whether spans overlap in parallel or execute sequentially.
- How many times the same downstream is called within one request.
- Connection acquisition, DB queries, queue wait, and thread pool saturation when instrumented.
- Trace/correlation IDs propagated across boundaries.
- Which flows sit on the critical path and drive high p95/p99.

Simulated trace:

~~~text
GET /checkout-preview                     480 ms
 |-- Auth                                 25 ms
 |-- Read Cart                            30 ms
 |-- Pricing                             100 ms
 |-- Inventory                           120 ms
 |-- Recommendations                     260 ms
 +-- Serialize response                   20 ms
~~~

You cannot sum span durations when spans overlap. If Recommendations is optional and delays the response by 260 ms, it is a prime candidate to move off the main path or guard with a fallback.

### 6.1. Measure the User-Facing Path

Baseline metrics should cover p50/p95/p99, throughput, error rate, timeout rate, internal RPCs per request, chain depth, fan-out factor, CPU, memory, DB query latency, and connection pool utilization. For critical endpoints, know what percentage of requests hit slow branches rather than inspecting one isolated trace.

### 6.2. Tie Optimizations to Measurable Targets

For example, "checkout-preview p95 under 500 ms at 300 requests/second" is verifiable. "Make microservices faster" is too vague to guide engineering trade-offs.

## 7. Technique 1: Move Non-Blocking Work Off the Critical Path

Before switching transport protocols, check whether endpoints wait on secondary side tasks.

~~~text
Before:
POST /orders
  -> Create Order
  -> Send email
  -> Write analytics
  -> Update recommendations
  -> Return

After (when business contract allows):
POST /orders
  -> Commit Order + outbox record
  -> Return actual Order state

Outbox publisher -> Event broker
    |-> Notification worker
    |-> Analytics consumer
    +-> Recommendation consumer
~~~

If the email provider stalls for 4 seconds, order creation need not suffer that delay if email delivery does not decide order validity. Likewise, an email failure after Order commits must never cause the API to report "failed to create order" and provoke duplicate retries.

### 7.1. Persisting Events Durably

Do not commit an Order and then fire-and-forget an event without handling publish failures. A transactional outbox writes the Order change and an "event to publish" record inside the same local transaction. A publisher reads the outbox and sends to the broker with retries; consumers enforce idempotency against duplicates.

An outbox does not make Notification's database and Ordering's database commit atomically together. It prevents losing event intent between local state persistence and publishing.

### 7.2. Never Defer Mandatory Decisions

For instance, shipping fees or final quotes are prerequisites for customer purchase consent. Never use unapproved "estimated" prices to return `CONFIRMED` and fix prices later. Moving work to the background is valid only when it preserves the meaning of the API response.

## 8. Technique 2: Parallelize Independent Queries

If a dashboard needs profile and recent orders based on an authenticated `customerId`:

~~~text
Before:
Authentication -> Profile -> Orders -> Response

After:
Authentication -> +-> Profile ---+
                  +-> Orders ----+-> Response
~~~

Two branches can run in parallel when neither needs the other's output and consistency policies allow it. If data requires a shared snapshot or version, parallel reads across two services do not automatically guarantee identical point-in-time views.

### 8.1. When Blind Parallelism Breaks Correctness

~~~text
Validate coupon
      |
      v
Calculate final payable amount
      |
      v
Authorize payment
~~~

Payment requires the post-discount amount. Fetching an unvalidated amount and authorizing concurrently with `Validate coupon` risks charging the wrong total. This is a true data dependency; optimize inside Pricing or adjust the contract instead of wrapping dependent steps in futures.

### 8.2. Preserve Business Boundaries

Querying Pricing and Inventory in parallel does not give Ordering license to update inventory tables or pricing rules directly. Each bounded context still owns its data and invariants. Response composition can change while decision authority remains intact.

## 9. Spring Boot Example: Bounded Fan-Out

An account dashboard use case queries two ports:

~~~java
package example.dashboard;

import java.util.List;

interface ProfilePort {
    Profile getProfile(String customerId);
}

interface OrderHistoryPort {
    List<OrderSummary> recentOrders(String customerId);
}

record Profile(String displayName) {}
record OrderSummary(String orderId, String status) {}
record DashboardView(Profile profile, List<OrderSummary> orders) {}
~~~

Declare a bounded executor instead of spawning unrestricted threads per request:

~~~java
package example.dashboard;

import java.util.concurrent.Executor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
class QueryExecutorConfig {
    @Bean("dashboardIoExecutor")
    Executor dashboardIoExecutor() {
        var pool = new ThreadPoolTaskExecutor();
        pool.setCorePoolSize(8);
        pool.setMaxPoolSize(16);
        pool.setQueueCapacity(100);
        pool.setThreadNamePrefix("dashboard-io-");
        pool.initialize();
        return pool;
    }
}
~~~

Invoke both independent queries concurrently:

~~~java
package example.dashboard;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.TimeUnit;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
class DashboardService {
    private final ProfilePort profiles;
    private final OrderHistoryPort orders;
    private final Executor executor;

    DashboardService(
            ProfilePort profiles,
            OrderHistoryPort orders,
            @Qualifier("dashboardIoExecutor") Executor executor) {
        this.profiles = profiles;
        this.orders = orders;
        this.executor = executor;
    }

    DashboardView load(String customerId) {
        var profileFuture = CompletableFuture.supplyAsync(
                () -> profiles.getProfile(customerId), executor);

        var ordersFuture = CompletableFuture.supplyAsync(
                () -> orders.recentOrders(customerId), executor);

        CompletableFuture.allOf(profileFuture, ordersFuture)
                .orTimeout(350, TimeUnit.MILLISECONDS)
                .join();

        return new DashboardView(
                profileFuture.join(), ordersFuture.join());
    }
}
~~~

**Limitations of this example:** 350 ms is hypothetical. `orTimeout` on `CompletableFuture` bounds waiting for the result, **not guaranteed cancellation** of blocking HTTP calls; configure HTTP client timeouts and cancellation properly. When one future fails, map `CompletionException` to errors or partial results per contract. Size executors and connection pools via load testing; this snippet illustrates expressing two independent branches, not full production configuration.

### 9.1. Avoid `parallelStream` for Unbounded Fan-Out

~~~java
return ids.parallelStream()
        .map(catalogClient::getProduct)
        .toList();
~~~

This snippet can fire RPCs proportional to input size with no awareness of Catalog's capacity, overloading it when `ids` grows large. Prefer a batch API if available; otherwise apply concurrency limiters, deadlines, and tuned pools.

### 9.2. Reactive Code Does Not Eliminate Sequential Dependencies

`WebClient`, `Mono.zip`, and `Flux` perform non-blocking I/O, yet if B requires A's output, `A.flatMap(B)` remains sequential. Rewriting a codebase as reactive cannot shorten a chain of genuinely dependent business decisions.

## 10. Technique 3: Batching to Eliminate Remote N+1

Code prone to remote N+1:

~~~java
var orders = orderRepository.findRecent(customerId);

for (var order : orders) {
    var profile = customerClient.getById(order.customerId());
    // Combine order and profile
}
~~~

With 100 orders, this loop can emit 100 RPCs—even when many orders belong to the same customer. The fix collects unique keys and fetches in batches:

~~~text
1. Read recent orders.
2. Extract distinct customerIds.
3. Call one bounded batch API for those IDs.
4. Join results locally into view models.
~~~

Java pseudocode:

~~~java
var orders = orderRepository.findRecent(customerId);

var customerIds = orders.stream()
        .map(Order::customerId)
        .distinct()
        .toList();

var customers = customerClient.getByIds(customerIds);

var views = orders.stream()
        .map(o -> toView(o, customers.get(o.customerId())))
        .toList();
~~~

This illustrates the concept; `Order`, `toView`, and `getByIds` must be defined in the real application. Batch APIs must bound ID count, payload size, per-ID authorization, partial failures, missing entries, pagination, and chunking when lists exceed batch limits.

**Never replace 100 small RPCs with one giant request** without measuring; oversized batches spike memory, latency, and head-of-line blocking. Pick batch sizes according to workload and SLOs.

## 11. Technique 4: Design Query APIs Around Use Cases

If Catalog owns product names, images, and categories, a detail screen should not force clients to call:

~~~text
GET /products/{id}/name
GET /products/{id}/thumbnail
GET /products/{id}/category
GET /products/{id}/brand
~~~

An endpoint like `GET /products/{id}/summary` returns the exact fields the screen needs, cutting round trips. Still, it should return a **contract DTO**, never exposing raw JPA entities or table structures.

### 11.1. API Composition and BFF

A Backend for Frontend (BFF) aggregates data from multiple services tailored to web or mobile needs:

~~~text
Web app -> Web BFF -> Catalog + Reviews + Pricing
Mobile  -> Mobile BFF -> Catalog + Pricing + Availability
~~~

A BFF helps when clients should not orchestrate multiple backends directly. It still needs bounded fan-out, deadlines, caches/fallbacks, and observability. Never let a BFF absorb domain business rules belonging to Pricing, Inventory, or Ordering.

### 11.2. Remove Pure Pass-Through Proxy Layers

~~~text
Before: A -> B -> C -> D

Possible review:
- Do B or C actually own distinct business logic?
- Can A fetch data from the owner via an appropriate contract?
- Should B return an already aggregated view?
- Can a read projection serve the query directly?
~~~

Removing pure pass-through layers cuts hops, yet **letting A call D directly is not automatically better** if it introduces coupling, bypasses authorization, or leaks models. Respect boundaries and contracts.

## 12. Technique 5: Read Models / Projections for Composite Views

An order history page needs product names, locked prices, shipping status, and support status. Querying multiple services per row scales fan-out linearly with list size.

Maintain a read model instead:

~~~text
[Ordering] -- OrderConfirmed -----+
[Catalog]  -- ProductPublished ---+--> Projection updater
[Shipping] -- ShipmentChanged ----+
                                          |
                                          v
                                  [OrderView Store]
                                          |
                                          v
                                GET /my-orders
~~~

A read model is a **read-optimized copy** updated from event contracts. It does not replace authoritative sources of truth or write ownership in each context. When consumers lag, projections become stale; document acceptable staleness, rebuild/replay procedures, duplicate/out-of-order event handling, and reconciliation.

For example, order history can tolerate a few seconds of shipping-status lag. However, refund or capture decisions must query the authoritative owner per rules rather than blindly trusting a lagging projection.

## 13. Technique 6: Cache in the Right Places

Caching helps for infrequently changing data such as taxonomies, public configurations, or read-heavy reference data. Before caching, clarify:

- Does the cache key include market, currency, segment, and access scope?
- What is the TTL and is temporary staleness acceptable?
- Is there event/version-based invalidation to limit staleness?
- On concurrent cache misses, can a stampede overload downstream?
- Should missing records or transient errors be negative-cached?
- Is the data sensitive per tenant or user?

Caching prices, permissions, stock availability, and payment statuses demands extra care because stale reads cause incorrect business decisions. If Pricing issues quotes with `quoteId` and expiry, consumers must honor expiration instead of reusing old prices unconditionally.

**Caching never fixes broken data ownership.** Ordering reading Pricing's tables directly and caching them still couples Ordering to Pricing's internal schema.

## 14. When Must Synchronous Calls Never Be Removed?

Certain checks must finish before making a commitment:

- Verifying caller authorization to read sensitive data.
- Confirming the final price quote before the user approves payment.
- Evaluating credit limits before approving a loan.
- Verifying stock invariants before promising guaranteed inventory.
- Checking a business invariant that determines whether to accept a command.

For these steps, optimize placement and contracts, enforce deadlines, cap retries, and clarify error handling. **Never make a step async just to make the frontend feel faster if doing so misreports the actual state.**

### 14.1. Keep Invariants Inside the Owning Service

For example, Inventory ensures reservations never exceed sellable stock. Whether Ordering uses REST, gRPC, or messaging, Inventory must enforce concurrency control and local transactions. Never let Ordering directly `UPDATE` Inventory tables just to save a network hop.

### 14.2. Workflows Can Combine Sync and Async

For instance, Order may fetch a synchronous quote, persist a `PENDING` order, and dispatch `ReserveStock` asynchronously. However, if business rules mandate confirmed stock before returning `CONFIRMED`, wait for the reservation outcome or adjust the API's promised response state.

## 15. Deadlines, Timeouts, and Retries Across Call Chains

A classic bug: Browser waits 800 ms, while Gateway, Order, and Inventory each set 3-second timeouts and multiple layers retry. Requests burn resources long after the user gave up.

Establish an **end-to-end time budget**:

~~~text
Client deadline        800 ms
Gateway/auth budget     80 ms
Ordering local         120 ms
Downstream critical    450 ms
Response/margin        150 ms
~~~

These numbers are illustrative. Propagate deadlines across child calls where supported, or compute remaining time at each layer. HTTP client timeouts must still be configured explicitly.

### 15.1. Retry Amplification

Suppose A calls B, B calls C, and both layers retry up to three times on failure:

~~~text
Request A
   |
   +-- B attempt 1 -> C attempt 1,2,3
   +-- B attempt 2 -> C attempt 1,2,3
   +-- B attempt 3 -> C attempt 1,2,3

Potential calls to C = 9 for one A request
~~~

Add fan-out, and one request generates massive load right when downstream is struggling. Cap retries, use backoff/jitter, stop when deadlines expire, designate one retry-owning layer, and separate transient errors from business rejections.

### 15.2. Timeout Does Not Mean Unprocessed

Payment may have committed while the reply was lost. An Ordering timeout does not prove Payment failed. Retrying with a new `paymentId` risks double-charging. Use stable idempotency keys, query status by `operationId`, and reconcile.

Closing an HTTP wait also does not roll back started work in other services. Undoing prior steps requires a state machine/Saga and explicit compensation commands.

## 16. Bounded Concurrency: Parallelism Without Overload

If an Aggregator serves 500 requests/second and each fans out to 20 downstream calls in parallel, one layer generates 10,000 internal requests/second before counting retries. Parallelism speeds up a single request under light load, yet saturation slows the entire system down under heavy load.

Common controls:

- Bounded executors and connection pools.
- Per-downstream semaphores/bulkheads capping concurrent RPCs.
- Batch APIs reducing request counts per use case.
- Caching/projections for repeated reads.
- Rate limits, bounded queues, or backpressure when saturated.
- Dependency-tailored deadlines and circuit breakers.
- Load testing at normal and peak traffic.

**The goal is not running as many concurrent RPCs as possible.** The goal is meeting latency SLOs with acceptable error rates and resource usage.

### 16.1. Protect Critical Workloads

If heavy search queries and payment processing share one thread/connection pool, search spikes can stall checkout. Isolate pools or enforce resource caps by workload class based on traces, profiles, and measured capacity.

## 17. Graceful Degradation and Partial Responses

Explicitly distinguish **required** and **optional** branches:

~~~text
Checkout:
  Required: Auth, valid price, order decision
  Optional: Recommendations, decorative badges
~~~

If Recommendations returns 503, the UI can omit the recommendation widget. If Pricing fails to reply with no valid quote, never fall back to price 0 or unauthorized stale prices to finalize an order.

Strategies:

- **Fail fast:** abort early when a required step cannot meet the deadline.
- **Partial response:** return available data when the contract allows and flag missing sections explicitly.
- **Fallback:** use a business-approved alternative source with valid TTL/version bounds.
- **Graceful degradation:** shed non-essential features only.
- **Async continuation:** return `PENDING`/`operationId` when workflows allow deferred completion.
- **Circuit breakers/bulkheads:** halt cascading failures and resource exhaustion.

A branch may be optional on one screen yet required in another use case. For instance, loyalty points might be display-only on a profile page, yet mandatory when calculating payable checkout balance. Classify by **specific business behavior**.

## 18. Code Smell: Hidden RPCs Inside Mappers and Getters

A mapper that looks like pure data transformation:

~~~java
public OrderView toView(Order order) {
    var customerName =
            customerClient.getName(order.customerId());
    var productImage =
            catalogClient.getImage(order.productId());

    return new OrderView(
            order.id(), customerName, productImage);
}
~~~

Running this mapper across 200 orders fires 400 RPCs. Reviewers glancing at `toView` miss the hidden I/O. Separate **data fetching** from **data mapping**:

~~~text
1. Load orders once.
2. Collect distinct customer and product IDs.
3. Fetch bounded batches (possibly independent and parallel).
4. Assemble views locally without network calls in the mapper.
~~~

Make I/O explicit inside service orchestration so timeouts, load limits, and tracing stay visible.

## 19. Does Choosing REST, gRPC, or Messaging Change the Problem?

| Communication Style | What It Can Help With | What It Does Not Solve Automatically |
| --- | --- | --- |
| REST/HTTP | Broad contracts, easy integration and debugging | Multi-hop wait chains, distributed transactions |
| gRPC | Typed contracts, efficiency on certain workloads, streaming | Sequential dependencies if callers still wait |
| Queues | Buffering work, decoupling producer/consumer timing | Immediate completion promises, consistency, idempotency |
| Pub/sub events | Independent reactive consumers, fewer blocking paths | Schema/semantic coupling, duplicate delivery |
| Read models | Reducing composite read fan-out | Staleness, replay, reconciliation |
| Local module calls | Zero network overhead and simpler transactions | Protecting module boundaries and ownership |

No transport replaces dependency-graph analysis. Switching `A → B → C` from REST to gRPC reduces wire overhead yet remains three sequential steps if B must wait for C. Switching to Kafka lets the API reply sooner, while the business task may still be unfinished.

## 20. When Do Service Boundaries Create Unnecessary Chains?

A layered technical split might look like:

~~~text
Order API Service
  -> Order Validation Service
  -> Order Business Service
  -> Order Repository Service
  -> Order Database
~~~

If these components serve the exact same Order capability with no independent models, data ownership, or deployment cadences, distributing them adds latency and coupling without autonomy. Consolidating them into one Ordering context/module/service preserves invariants inside local transactions.

Conversely, Pricing and Inventory are genuinely distinct contexts; never merge them or allow cross-domain DB reads/writes just to eliminate one RPC. Boundary changes must weigh domain cohesion, data ownership, contracts, independent deployment, and business value.

### 20.1. Optimize Without Creating a Worse Distributed Monolith

Letting A query D's database directly to "skip B and C" introduces tight schema coupling and breaks data ownership. A composite API on D or a read projection owned by A is far healthier when meeting data and latency requirements.

**Fewer hops is a helpful clue, not the ultimate goal.** A diagram with fewer arrows where services read each other's tables directly remains brittle.

## 21. Process for Optimizing a Slow Endpoint

### Step 1 — State the Target

For example, `GET /checkout-preview` needs p95 under 500 ms at target load, returning quotes and stock counts per contract. Recommendations are optional.

### Step 2 — Collect a Baseline

Record p50/p95/p99, request rate, error/timeout rates, dependency call counts, retry counts, DB latency, saturation, cache hit rates, and traces for slow requests.

### Step 3 — Draw the Actual Call Graph

~~~text
Auth -> Read Cart
            |
            +-> Pricing --------+
            +-> Inventory ------+-> Assemble
            +-> Recommendation -+
~~~

Identify which branches are sequential due to real data dependencies vs. accidental sequential coding.

### Step 4 — Identify the Critical Path and Optional Branches

Mark mandatory calls, branches allowing partial/fallback behavior, data tolerating staleness, and post-commit async work.

### Step 5 — Apply Small, Targeted Interventions

Batch pricing across SKUs, parallelize pricing and stock checks, move recommendations to a separate call, or serve a read model from a single query. Avoid rewriting the whole system at once.

### Step 6 — Design Failure Semantics

If Pricing times out, can a still-valid quote be used? If one SKU fails in a batch, what does the response return? If a request cancels, how are already-dispatched commands handled? Define policies before rollout.

### Step 7 — Test Under Representative Load

Re-measure end-to-end latency, throughput, error rates, and downstream load. Ensure lowering p50 does not worsen p99 or error rates.

### Step 8 — Monitor Post-Deployment

Keep using traces/metrics to spot new bottlenecks, saturation, and business outcomes. Architecture is judged by production behavior, not by how many `CompletableFuture`s were added.

## 22. Quantitative Example: Product Detail Page

Hypothetical timings:

~~~text
Product core API           60 ms
Pricing API                85 ms
Availability API          110 ms
Reviews summary API       145 ms
Recommendations API       190 ms
Gateway/assembly           35 ms
~~~

If five calls run sequentially:

~~~text
T ~= 60 + 85 + 110 + 145 + 190 + 35 = 625 ms
~~~

If the four branches after Product core are independent and run in parallel:

~~~text
T ~= 60 + max(85,110,145,190) + 35 = 285 ms
~~~

If Recommendations is optional and loaded separately:

~~~text
T_main ~= 60 + max(85,110,145) + 35 = 240 ms
Recommendation completed separately.
~~~

These calculations are intuitive mental models ignoring queuing, contention, and latency variance. Never substitute them for real p95/p99 benchmarks. If Pricing needs availability to compute stock-conditioned prices, they are not independent and parallel math no longer holds.

## 23. Common Optimization Pitfalls

**"Just wrap everything in `CompletableFuture` to go fast."** When tasks depend on each other, parallel execution yields wrong results. Excessive futures also exhaust thread or connection pools.

**"Using WebFlux eliminates long call chains."** Non-blocking I/O improves resource efficiency, yet does not alter the dependency graph.

**"Switch REST to gRPC to eliminate latency."** Serialization may improve, yet network RTT, DB queries, and chain depth remain.

**"Cache everything to skip RPCs."** Caching without honoring TTLs/ownership leads to stale prices, stock, or permissions.

**"One request calling 20 services is definitely wrong."** Evaluate critical path, fan-out, workload, and goals; background reports can query many sources without slowing interactive users.

**"Sending the message means success."** Broker ACKs only confirm configured ingestion durability, not business completion.

**"Timeout means uncommitted."** The server may commit and drop the reply; make retries safe and track status.

**"Run as many parallel calls as possible."** Downstream saturation inflates queuing and tail latency.

**"Removing an intermediary service is always better."** It can create direct coupling or break data ownership. Understand boundaries and contracts first.

## 24. Case Exercises

### Exercise 1 — Identify Dependent Branches

Checkout Preview needs the cart, price quotes, available stock, and loyalty points. Quotes and stock both need the SKU list from the cart; loyalty points are display-only. Draw the critical path.

**Hint:** Read Cart first. Then Pricing and Availability can run concurrently if independent per policy. Loyalty points can run alongside if `customerId` is known, or load separately if not required for payable totals. Never serve stale data that contradicts checkout promises.

### Exercise 2 — Remote N+1

A page displays 150 orders, each calling Customer and Catalog for details. If each order has one product and no cache exists, how many RPCs can occur?

**Hint:** 300 downstream RPCs (150 Customer + 150 Catalog), excluding other queries. Collect IDs, deduplicate, batch, or use a read model. Multiple line items per order multiply lookups further.

### Exercise 3 — Sequential vs. Parallel Comparison

Three independent queries take 40 ms, 80 ms, and 120 ms. Ignoring overhead, what are sequential and parallel times?

**Hint:** Sequential ~240 ms; parallel ~120 ms. This is not a production p95/p99 guarantee.

### Exercise 4 — Email Breaks Order Creation

Order commits, yet Email Service returns 500, failing the API. The client retries and creates a duplicate order. What should change?

**Hint:** If email does not govern order creation validity, move it to an async consumer via outbox/events. Add an idempotency key to `PlaceOrder`, and return the actual committed Order state.

### Exercise 5 — Payment Timeout

Ordering calls Payment and times out; an engineer proposes resending with a different `paymentId` to avoid waiting.

**Hint:** Risks double-charging. Use a stable idempotency key/`operationId`, status lookup, and reconciliation per contract. Timeouts do not prove payment failure.

### Exercise 6 — Wrong Parallelization

A team runs `ValidateCoupon` and `AuthorizePayment` concurrently to save 100 ms, while the authorized amount depends on coupon validity.

**Hint:** These two steps have a data dependency; parallelizing risks charging the wrong amount. Optimize inside Pricing or reshape requests to cut hops, preserving decision order.

### Exercise 7 — Fan-Out Bottleneck

An aggregator receives 500 requests/second, each firing 20 RPCs in parallel. Light-load p50 improved, yet production p99 spiked and connection pools exhausted.

**Hint:** Total workload surged. Measure request amplification, cap concurrency, batch, use read models, and check capacity. System-wide SLOs outweigh single-request latency.

### Exercise 8 — Multi-Context Reporting

An admin view shows 20,000 rows, each needing data from 6 services; 30-second data lag is acceptable.

**Hint:** A projection/read model fits much better than per-row fan-out. Design for event lag, rebuilds, replays, idempotency, and reconciliation.

### Exercise 9 — Lower Latency, Higher Errors

After batching, p50 dropped 25% while peak-hour error rates jumped from 0.1% to 1.5%. Can we declare success?

**Hint:** No. Evaluate p95/p99, batch size limits, memory, queues, DB load, error budgets, and business outcomes. Optimization goals must include reliability.

### Exercise 10 — Bypassing Ownership to Cut One Hop

Order proposes updating the stock table directly instead of calling Inventory Service to save latency.

**Hint:** Never break Inventory's ownership and invariants. Reduce call counts, design batch reservations, optimize Inventory, or revisit sync/async workflows per business rules.

## 25. Pre-Release Checklist

- [ ] Use case, SLO, and response promises are explicitly documented.
- [ ] Real call graph/traces exist with the critical path identified.
- [ ] Mandatory, optional, and post-response steps are clearly separated.
- [ ] Only steps free of data and invariant dependencies are parallelized.
- [ ] Remote calls inside loops, mappers, and getters have been audited for N+1.
- [ ] Batching, use-case query APIs, caching, and projections have been evaluated where fitting.
- [ ] Bounded context boundaries and data write ownership remain intact.
- [ ] End-to-end deadlines and downstream timeouts are properly configured.
- [ ] Retries are bounded with idempotency and unknown-outcome handling.
- [ ] Concurrency caps, pool sizing, and backpressure are enforced.
- [ ] Contracts explicitly allow partial responses/fallbacks where used.
- [ ] Trace/correlation IDs, logs, metrics, and alerts are in place.
- [ ] Caches and projections have explicit staleness policies.
- [ ] p95/p99, throughput, saturation, and error rates have been measured under representative load.
- [ ] Post-rollout monitoring can spot new bottlenecks and roll back safely.

## 26. Key Takeaways

1. **The critical path governs end-to-end latency.** Cutting mandatory waits helps far more than micro-optimizing code off the slow path.
2. **Sequence only when genuine data or business dependencies exist.** Independent queries can run in parallel with bounded concurrency.
3. **Remote N+1 and nested fan-out amplify load.** Apply batch APIs, composite DTOs, or projections where clearly beneficial.
4. **Move background tasks off the response path when contracts allow.** Returning `PENDING` differs from `CONFIRMED`; broker ACKs differ from business completion.
5. **Preserve invariants and data ownership.** Never break boundaries or misuse stale data just to save one hop.
6. **Deadlines, timeouts, safe retries, and idempotency** contain cascading failures on synchronous paths.
7. **Measure under real load with tracing and SLOs.** An optimization succeeds only when latency drops while correctness, capacity, and reliability still meet requirements.

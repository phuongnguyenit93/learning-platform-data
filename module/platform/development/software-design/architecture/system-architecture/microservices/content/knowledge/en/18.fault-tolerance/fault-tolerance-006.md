# Bulkhead and Resource Isolation Between Dependencies

> **Scope:** Software Design Architecture → System Architecture → Microservices → Fault Tolerance.  
> **Focus:** Limit how many resources each dependency can consume so a slow or failing service does not exhaust capacity needed by other business flows.

## 1. The Problem: One Slow Dependency Can Bring Down the Whole Service

Consider **Order Service** receiving order-creation requests. Within a single request, it sequentially or concurrently calls **Inventory Service** to check stock, **Payment Service** to process payment, and **Recommendation Service** to fetch suggested items. Recommendation is merely a secondary feature, yet all three calls share a single pool of threads, connections, or executors.

Normally, Recommendation responds in 100 ms. When Recommendation degrades and each call holds resources for 5 seconds, requests waiting on it pile up rapidly. If everything shares one 200-thread pool, Recommendation calls can occupy nearly the entire pool. Even though Inventory and Payment remain healthy, they cannot acquire threads to run. As a result, order creation fails alongside the recommendation feature.

This is **resource exhaustion** leading to **cascading failure**: an issue starts in one dependency and spreads to unrelated capabilities through shared resources.

Commonly contended resources include:

- HTTP handling threads, executor worker threads, or event loops if blocked by synchronous I/O.
- Connections in HTTP or database pools; sockets, file descriptors, and memory.
- Queues awaiting execution; memory holding unfinished tasks or requests.
- CPU, heap, container quotas, and downstream concurrency limits.

A **timeout** only caps how long an individual call waits. If many calls wait simultaneously until their timeouts expire, the system can still run out of threads or connections. You also need mechanisms to cap concurrent calls and partition resources across dependencies.

## 2. What Is a Bulkhead?

The **Bulkhead pattern** borrows from watertight compartments on a ship: when one compartment floods, water does not spill across the entire vessel. In microservices, each dependency or work group is given an **independent resource limit**. An overloaded dependency fills only its own allocation; the rest of the system continues serving.

A bulkhead typically defines:

1. **Isolation boundary:** per dependency, endpoint, business capability, or workload type.
2. **Limit:** concurrent requests, threads, connections, or queue capacity.
3. **Policy when full:** fail fast, wait briefly at most, switch to a fallback, or return a clear error.
4. **Telemetry:** active slots, wait duration, rejections, and impact on business latency.

~~~mermaid
flowchart LR
    C[Client] --> O[Order Service]
    O --> P["Payment bulkhead<br/>30 concurrent calls"]
    O --> I["Inventory bulkhead<br/>25 concurrent calls"]
    O --> R["Recommendation bulkhead<br/>12 concurrent calls"]
    R -->|Slots exhausted / timeout| F["Fallback: omit recommendations"]
    P --> PD[Payment Service]
    I --> ID[Inventory Service]
    R --> RD[Recommendation Service]
~~~

The diagram illustrates **independent limits**. The numbers are examples only, not defaults to copy into every system.

A bulkhead does not make a downstream faster and does not fix downstream errors. It protects healthy parts of the system by **confining incidents within allocated resource boundaries**.

## 3. Choosing the Right Isolation Boundaries

Define boundaries by **failure domain**: which groups of calls tend to slow down, fail, or spike together, and which must remain independently operable.

| Boundary | Example | When Appropriate |
|---|---|---|
| By dependency | Payment, Inventory, and Recommendation have separate limits | A single downstream can degrade independently |
| By capability | Checkout isolated from reporting and recommendations | Core capabilities must not be starved by secondary tasks |
| By workload | Interactive requests isolated from batch/exports | Long-running batch jobs risk consuming threads and connections |
| By tenant/priority | Standard customers separated from critical admin flows | Fairness or policy-based prioritization is required |
| By infrastructure level | Separate connection pools, executors, pods, or processes | Deeper isolation is needed beyond application-level concurrency caps |

You do not need a separate bulkhead for every single endpoint. If dozens of endpoints call one service with the same risk profile, they can share a limit group. Conversely, if checkout and reporting access the same database with different latency requirements, consider separate pools or workloads even though they share one database.

**Watch out for shared resources underneath.** Two independent semaphores do not guarantee isolation if calls still compete for a single 20-connection HTTP pool, one global executor, or a database that accepts only 50 connections. Trace the request path down to every genuinely finite resource.

## 4. Ways to Implement a Bulkhead

### 4.1. Semaphore Bulkhead: Limiting Concurrent Calls

A semaphore grants up to **N permits** for a dependency. A call must acquire a permit before executing and release it afterward. When permits run out, requests fail immediately or wait a very short time.

**Advantages:** low thread overhead, simple configuration, well suited for synchronous calls or flows already running on a controlled executor. **Limitations:** a semaphore does not create dedicated threads, does not enforce I/O timeouts, and cannot protect against an upstream shared executor already blocked before reaching the bulkhead. It only bounds **the number of concurrent tasks inside the guarded block**.

For example, allow Recommendation at most 12 concurrent calls; the 13th request failing to acquire a permit within 10 ms returns a fallback. Payment uses a separate limit, so Recommendation filling its slots never takes permits away from Payment.

### 4.2. Thread-Pool Bulkhead: Dedicated Executor and Bounded Queue

Each work group gets its own executor with a **bounded** thread count and queue. For example, Recommendation gets 8 workers and a 16-task queue; Payment uses a separate executor. When Recommendation's queue fills, the system rejects new tasks for that group.

**Advantages:** clear isolation when using blocking I/O or synchronous libraries; straightforward per-dependency bounds on threads and queue length. **Trade-offs:** extra context switching, memory for threads and queues, and management overhead; deep queues can cause high latency even after the downstream recovers. Separate pools still do not prevent exhausting process-wide CPU, RAM, or shared connections.

In **Spring MVC** with blocking HTTP clients, a thread-pool bulkhead can be helpful. In **Spring WebFlux / Reactor**, never use one to disguise blocking an event loop: prefer non-blocking clients, limit concurrency with appropriate operators, and offload unavoidable blocking work only to a dedicated bounded scheduler.

### 4.3. Isolating Connection Pools, Queues, and Infrastructure Resources

Effective bulkheads often span multiple layers:

- **HTTP:** configure total max connections, max connections per host, connection acquisition wait time, and per-dependency timeouts.
- **Database:** limit connections per access group or split pools when genuinely needed; ensure aggregate pool sizes never exceed database capacity.
- **Async workers:** separate queues for real-time tasks and batch jobs; cap per-consumer concurrency.
- **Containers/deployments:** consider autoscaling, CPU/memory quotas, and separate deployments for workloads with sharply different resource profiles.
- **Downstream:** aggregate traffic across many pods can still exceed the target service's capacity; a per-pod bulkhead does not replace cluster-wide limits.

Choose the lightest isolation level that addresses the actual failure domain. Splitting everything into separate processes prematurely adds operational complexity without corresponding value.

## 5. Processing Flow When a Bulkhead Is Full

Calls passing through a bulkhead should follow a clear path:

1. Identify the dependency and the request's remaining time budget.
2. Try to acquire a slot or enqueue the task into a bounded queue.
3. If no slot is obtained within the allowed wait, return a **bulkhead rejection** immediately.
4. If acquired, execute the call with appropriate connect and request/read timeouts.
5. Regardless of success, error, or interruption, release the slot and emit metrics.
6. The controller or service applies a fallback or returns an error according to **business criticality**.

| Dependency Category | When Slots Are Full | Principle |
|---|---|---|
| Recommendations, analytics, secondary enrichment | Skip result, serve cached data or empty list | Prioritize preserving core functionality |
| Inventory/stock check | Return controlled error or "unconfirmed" state | Never assume stock exists when unverified |
| Payment | Return explicit status, preserve idempotency, enable status check/reconciliation | Never fabricate payment success or retry into duplicate charges |
| Deferrable background work | Enqueue into a bounded durable queue or reject retriably | Do not buffer unboundedly in memory |

**Failing fast** helps when a downstream is slow and waiting longer yields no useful outcome. HTTP errors may be 503 with `Retry-After` during temporary capacity shortages; 429 is typically appropriate when enforcing caller quotas/rate limits. Status codes must align with the API contract rather than returning 429 on every bulkhead rejection by default.

## 6. Java Example: Protecting Recommendation with a Semaphore

This example illustrates a **synchronous** call path. Since Recommendation is optional, when no permits remain or the dependency is unavailable, the gateway returns an empty list. The client interface represents an application adapter responsible for enforcing real I/O timeouts.

~~~java
import java.time.Duration;
import java.util.List;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

public final class RecommendationGateway {
    private static final int MAX_IN_FLIGHT = 12;
    private static final long MAX_WAIT_MILLIS = 10;

    private final Semaphore permits = new Semaphore(MAX_IN_FLIGHT);
    private final RecommendationClient client;

    public RecommendationGateway(RecommendationClient client) {
        this.client = client;
    }

    public List<String> getSuggestions(String customerId) {
        boolean acquired = false;

        try {
            acquired = permits.tryAcquire(
                MAX_WAIT_MILLIS, TimeUnit.MILLISECONDS
            );

            if (!acquired) {
                // Record bulkhead_rejected metric; this feature allows degradation.
                return List.of();
            }

            // Adapter must enforce this timeout on the real network client.
            return client.fetch(customerId, Duration.ofMillis(250));

        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            return List.of();

        } catch (RecommendationUnavailableException unavailable) {
            // Record dependency_failed metric; fallback applies only to suggestions.
            return List.of();

        } finally {
            if (acquired) {
                permits.release();
            }
        }
    }

    public interface RecommendationClient {
        List<String> fetch(String customerId, Duration timeout);
    }

    public static final class RecommendationUnavailableException
            extends RuntimeException {
        public RecommendationUnavailableException(Throwable cause) {
            super(cause);
        }
    }
}
~~~

**Key points of this example:**

- The `Semaphore` is a **shared field across all calls through the same gateway instance**; creating it inside the method nullifies the limit.
- **`tryAcquire`** waits at most 10 ms for a permit. It cannot abort a network call after 250 ms; the adapter must enforce that timeout.
- **`finally`** guarantees the permit is released even if the client throws an exception. Only release if acquisition succeeded.
- If the thread is interrupted, restore the interrupt flag so upper layers observe the cancellation.
- Each application instance owns 12 permits independently. Across 5 replicas, aggregate concurrent calls can reach 60; account for downstream capacity.
- Returning an empty list is valid for suggestions, but **must never be copied** to payments, transfers, or critical writes.

In production applications, emit logs/metrics per outcome type, use dependency-specific exceptions, ensure other code paths cannot bypass the gateway, and keep timeouts consistent across the entire request chain.

## 7. Named Dependency Configuration with Resilience4j

Instead of managing semaphores manually, Spring Boot applications can use **Resilience4j Bulkhead**. The two common variants are semaphore bulkheads and thread-pool bulkheads. Below is an illustrative configuration; property names and annotations must match your Resilience4j/Spring version.

~~~yaml
resilience4j:
  bulkhead:
    instances:
      recommendations:
        maxConcurrentCalls: 12
        maxWaitDuration: 10ms
      payments:
        maxConcurrentCalls: 30
        maxWaitDuration: 0ms

  thread-pool-bulkhead:
    instances:
      reporting:
        coreThreadPoolSize: 4
        maxThreadPoolSize: 8
        queueCapacity: 16
~~~

When integrating:

- Name instances after dependencies or workloads so operational metrics stay meaningful.
- Apply bulkheads at the **outbound call boundary**, not solely in controllers; other callers of the same dependency must go through the corresponding limit.
- Handle **`BulkheadFullException`** (or equivalent rejection signal) according to the business contract.
- With thread-pool bulkheads, check async return types compatible with your library version's decorators or annotations.
- When using Spring AOP annotations, beware that self-invocation within the same bean may bypass the proxy. Test under real load to confirm limits take effect.
- Export Micrometer/Actuator metrics where available and wire them to dashboards and alerts.

A syntactically valid configuration can still create a new bottleneck if limits are set too low. Values must be derived from traffic, service times, SLOs, and downstream capacity.

## 8. Estimating Capacity and Queueing

As a starting point, apply Little's Law for a steady-state system:

**L ≈ λ × W**

Where:

- **L:** average number of concurrent calls in flight.
- **λ:** arrival rate of calls to the dependency (requests/second).
- **W:** duration each call occupies a slot (seconds).

For example, if Recommendation receives 60 requests/second with an average call duration of 150 ms:

**L ≈ 60 × 0.15 = 9 concurrent calls.**

A limit of 12–16 permits can serve as an initial hypothesis for load testing, given traffic bursts and long-tailed latency distributions. This is not a performance-guarantee formula; evaluate p95/p99, actual concurrency, retries, and per-replica traffic.

When the dependency slows to 3 seconds while still receiving 60 requests/second, slot demand would climb to roughly **180** if left unrestricted. A 12-slot bulkhead will **not** expand to 180; it protects Order Service by rejecting or degrading excess requests.

When sizing limits, consider:

1. **Request budget:** if the overall API budget is 800 ms, do not let a queue wait 700 ms before even calling downstream.
2. **Downstream capacity:** with `N` replicas, max concurrency can approach `N × maxConcurrentCalls`, plus traffic from other callers.
3. **Queue depth:** deep queues convert overload into latency. A 100-task queue draining at 20 tasks/second adds up to several seconds of wait for the last task.
4. **Per-request cost:** CPU-heavy requests and I/O-bound requests require different sizing; do not share one permit figure across all types.
5. **Bursts and fairness:** with multiple tenants or priority levels, one traffic class can monopolize permits without explicit partitioning.

Start with small, measurable limits; refine per dependency using canaries, load tests, and production telemetry.

## 9. Combining Bulkhead with Other Fault-Tolerance Mechanisms

| Mechanism | Question It Answers | Relationship to Bulkhead |
|---|---|---|
| **Timeout** | How long to wait for one call? | Bounds how long a permit is held; timeouts alone do not cap concurrency |
| **Circuit Breaker** | Dependency is failing heavily—should we keep calling? | Short-circuits calls to unstable dependencies, while bulkheads cap resource consumption under high concurrency |
| **Rate Limiter** | How many requests to accept over a time interval? | Bounds arrival rate rather than in-flight count; both may be needed |
| **Retry** | Should transient errors be retried? | Can amplify load; every retry must respect the bulkhead and overall deadline |
| **Load Shedding** | Under overload, what should be dropped proactively? | Bulkheads provide a boundary for controlled rejection decisions |
| **Fallback/Cache** | When a dependency is unusable, what safe output can be returned? | Lets the service keep delivering remaining business value |

No single decorator order fits all applications. For instance, you may check Circuit Breaker state before acquiring a permit to avoid reserving a slot for a call guaranteed to be blocked, though exact behavior depends on the library and composition. The key rule is that every retry must honor the **total deadline**, stay within concurrency policies, and never turn one request into dozens that worsen overload.

For operations with side effects, retries must rely on an **idempotency key**, distinguish transient failures from unknown outcomes, and never assume a timeout means the downstream did not execute the business action.

## 10. Observability: How Do You Know the Bulkhead Is Working?

Measure at least **by bulkhead/dependency name**, broken down by instance, environment, and outcome:

| Signal Group | Examples to Track | Meaning |
|---|---|---|
| Capacity | Available/used permits, active threads, active connections | Is the bulkhead staying near saturation? |
| Rejections | Rejected calls, rejection rate per minute | Where is overload being actively shed? |
| Timing | Wait-to-acquire, queue wait, downstream p50/p95/p99 | Is slowness from waiting for slots or from the dependency itself? |
| Errors | Timeouts, connection errors, Circuit Breaker opens, cancellations | Identify causes instead of lumping everything into 5xx |
| Business | Checkout success rate, payment pending rate, recommendation fallback rate | Is fault containment preserving business goals? |
| Infrastructure | Thread pool saturation, HTTP/DB pool usage, CPU, heap | Are there shared bottlenecks outside the bulkhead? |

If Recommendation rejections spike while checkout latency and success rates remain steady, that is likely a sign of **successful isolation** during a downstream incident. However, sustained rejections could also indicate the limit is too tight or upstream traffic grew; examine throughput, error budgets, and downstream capacity together.

Avoid putting customer IDs, request IDs, or dynamic URLs into high-cardinality metric labels. Use distributed tracing to inspect individual requests when investigating.

## 11. Testing with Degradation Scenarios

Set up a test environment where Order Service calls two critical dependencies and one optional dependency:

1. **Baseline:** measure throughput, error rate, p95 latency, slot usage, and queues when all dependencies are healthy.
2. **Slow Recommendation:** raise latency from 100 ms to 3–5 seconds while maintaining Order traffic. Expect Recommendation to hit its cap and fall back; Payment and Inventory keep sufficient resources.
3. **Failing Recommendation:** inject timeouts/503s. Expect errors to be properly classified, slots released, and recovery once healthy again.
4. **Traffic burst:** spike concurrency suddenly. Expect queues to stay bounded, wait times not to grow unbounded, and the API to enforce clear rejection policies.
5. **Slow Payment:** verify critical flows report accurate statuses, never fabricate success, and never create duplicate transactions via retries.
6. **Multi-replica run:** measure aggregate outbound calls and downstream load; verify local limits do not exceed cluster-wide downstream capacity.

**Verification criteria:** the slow dependency is contained within its pool; unrelated requests do not stall; queues do not grow unboundedly; permits/connections are released across every exit path; core business success rates beat shared-resource configurations.

Combine load tests with fault injection or network impairment. A unit test of one rejected call only proves the exception handler runs—not isolation under contention.

## 12. Common Mistakes

- **Adding a semaphore while still sharing an already-exhausted executor:** the cap sits too late in the call path. Isolate or bound the genuinely shared resource.
- **Separate pools with unbounded queues:** prevents immediate thread exhaustion at the cost of backlogs, memory pressure, and expired requests.
- **Omitting I/O timeouts:** a single permit can be held indefinitely, wedging the entire bulkhead permanently.
- **Setting permits too high:** each dependency can still consume most of the process's connections or CPU, defeating isolation.
- **Setting permits too low and silently falling back:** features degrade constantly while top-level dashboards stay "green."
- **Creating a new semaphore per request:** enforces zero cross-request limit.
- **Releasing permits on the wrong branch:** leaks permits if `finally` is missing, or inflates limits if released when `tryAcquire` failed.
- **Sizing only for a single replica:** autoscaling pushes aggregate concurrency past downstream limits.
- **Retrying immediately on rejection:** causes retry storms; use backoff with jitter and total retry caps when business policy allows.
- **Holding permits over too broad a scope:** keeping a slot during response serialization, local processing, or unrelated waits.
- **Splitting thread pools while sharing a tiny connection pool:** contention simply moves to the connection layer.
- **Misapplying fallbacks to core business operations:** recommendations can be omitted; payments and order state transitions require accurate status and clear recovery flows.

## 13. Step-by-Step Adoption Guide

For an existing microservices system, a practical rollout looks like:

1. Map the call graph of 1–2 critical APIs, noting downstreams and genuinely shared resources.
2. Distinguish optional from mandatory dependencies; document rejection and fallback policies for each.
3. Pick one high-risk failure domain and apply an observable concurrency cap.
4. Align timeouts, max wait, connection pools, and queues with the request deadline.
5. Publish metrics and load-test with a slow dependency before expanding the pattern.
6. Tune permit counts using traffic, latency, downstream capacity, replica count, and SLOs, then roll out to other dependencies.

**Design decision example:** If Order Service must keep checkout running when Recommendation slows down, give Recommendation a dedicated bulkhead, keep permit wait short, return a safe fallback, and ensure it cannot consume the pool used by Payment. If Payment slows down, prioritize explicit payment status, timeouts, idempotency, and reconciliation; never reuse Recommendation's "succeed anyway" fallback.

## 14. Self-Check Questions

**1. Why can a 2-second timeout still exhaust threads?**  
Because during those 2 seconds, hundreds of requests can hold threads/connections concurrently. A timeout caps how long one request holds a resource, while a bulkhead caps how many requests hold resources at once.

**2. Can a 100 requests/second rate limit replace a 20-permit bulkhead?**  
No. If each call takes 5 seconds, 100 requests/second can still accumulate hundreds of in-flight calls. Rate and concurrency are two distinct dimensions.

**3. With 10 replicas, each allowing up to 20 Payment calls, how much concurrency must the downstream handle?**  
This application alone can open around 200 concurrent calls, excluding other callers. Verify downstream capacity and add coordination if needed.

**4. When a mandatory dependency's slots are full, should we return fake data to meet the SLA?**  
No. Return an error or pending status faithful to business semantics, with idempotency/recovery for side-effecting transactions.

**5. When should you use a thread-pool bulkhead instead of a semaphore?**  
When blocking tasks must be isolated onto a separate executor with bounded threads and queue capacity; a semaphore is better suited when you only need concurrency bounding over an already-controlled execution model.

## References

- Resilience4j — Bulkhead: https://resilience4j.readme.io/docs/bulkhead
- Java SE 21 — Semaphore: https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Semaphore.html
- AWS Builders' Library — Using load shedding to avoid overload: https://aws.amazon.com/builders-library/using-load-shedding-to-avoid-overload/

**Takeaway:** A bulkhead is a **capacity-allocation and fault-containment decision**. A system is resilient when a fault in one dependency stays bounded, observable, properly handled by business rules, and unable to drain resources from other flows.

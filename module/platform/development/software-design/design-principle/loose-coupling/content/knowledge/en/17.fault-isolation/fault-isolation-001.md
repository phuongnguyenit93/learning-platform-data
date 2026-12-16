# Analyzing Fault Propagation Across Calls and Shared Resources

In a system composed of multiple collaborating components, an initial fault can spread beyond its origin and disrupt other components. A slow payment service can hold request threads in the checkout service; long-held threads exhaust the thread pool; new requests queue up and time out; consumers continue to retry and add extra load to the failing system. A fault at a single point can therefore become a widespread outage.

Faults can also propagate through shared resources. Multiple components may share a connection pool, mutable cache, queue, file, lock, or state object. When one component holds a resource for too long, modifies data improperly, or corrupts shared state, the remaining components can be blocked, read incorrect data, or become unable to serve traffic.

Loose coupling design needs to consider not only source code dependencies but also runtime call paths, shared resources, and shared state. Fault isolation helps limit the blast radius, keep remaining functionality operational, and enable controlled recovery. After this lesson, you will be able to:

- Trace a fault from the originating component through the call chain and shared resources.
- Distinguish local faults from propagating faults caused by timeouts, retries, queues, and resource exhaustion.
- Identify shared resources that can become bottlenecks or common points of failure.
- Choose appropriate timeouts, deadlines, bulkheads, circuit breakers, and backpressure.
- Reduce the impact of shared mutable state using ownership, immutability, and bounded synchronization.
- Design fallbacks, graceful degradation, and tests for fault isolation.

## 1. Local Faults and Propagating Faults

A local fault affects only the operation or component where the fault originates. For example, an invalid postal code lookup request is rejected with a validation error; other requests continue to operate normally.

A propagating fault occurs when a failing component affects dependent components or shared resources, causing the fault to cross its original boundary. For example:

- The promotion service responds slowly, causing checkout to hold threads waiting for results.
- The checkout thread pool becomes exhausted, preventing even requests that do not need promotions from being processed.
- Clients retry repeatedly, increasing the number of requests sent to the promotion service.
- The promotion service becomes even slower, creating a load amplification loop.

```mermaid
flowchart TD
    A[Promotion service is slow] --> B[Checkout holds waiting threads]
    B --> C[Checkout thread pool exhausted]
    C --> D[Other requests queue and time out]
    D --> E[Clients retry]
    E --> F[Load on Promotion increases]
    F --> A
```

An important point is that propagating faults are not necessarily caused by direct bugs in every component. Components may be correct in their own logic yet still be affected by wait times, resource limits, access ordering, or shared state.

## 2. Analyzing a Synchronous Call Chain

Suppose an order creation request passes through the following components:

1. `CheckoutController` receives the request.
2. `CheckoutService` reads the shopping cart.
3. `PromotionClient` fetches discount policies.
4. `InventoryClient` checks stock availability.
5. `PaymentGateway` processes the payment.
6. `OrderRepository` persists the order.

```mermaid
flowchart LR
    Client[Client] --> API[Checkout API]
    API --> Cart[Cart Service]
    Cart --> Promo[Promotion Service]
    Promo --> Inventory[Inventory Service]
    Inventory --> Pay[Payment Provider]
    Pay --> DB[(Order Database)]
```

In a synchronous call chain, each step can extend completion time and add another condition for the request to succeed. If each service waits indefinitely, a hanging dependency can hold resources across all upstream callers. If timeouts are uncoordinated, a request may continue executing in lower layers after the caller has already given up.

To analyze this, ask:

- Which component initiated the fault, and what is the evidence: exception, timeout, saturation, or invalid data?
- Which callers are waiting on it, and what resources are they holding while waiting?
- Does the request have an overall deadline or only per-step timeouts?
- When a fault occurs, does the caller retry, fall back, return an error, or continue with missing data?
- Have any tasks or side effects already completed before the fault appeared?
- Do unrelated requests share the same thread pool, connection pool, lock, or queue?

Drawing the call graph and marking held resources often reveals the propagation path faster than reading only the stack trace of the final error.

## 3. Timeouts and Deadlines Must Be Coordinated

A timeout limits how long an operation is allowed to wait. A deadline is the final point in time at which the entire operation still has value. Each nested call should receive the remaining time from the request deadline rather than using an unrelated long timeout of its own.

For example, the checkout API has a 2-second deadline. If reading promotions has already taken 1.2 seconds, the inventory and payment steps have only 0.8 seconds left in total. If each client sets its own 2-second timeout, total request duration can far exceed the original deadline.

```mermaid
flowchart LR
    R[Request deadline: 2.0s] --> P[Promotion: max 0.7s]
    P --> I[Inventory: max 0.5s]
    I --> G[Payment: remaining time]
```

The numbers in the diagram only illustrate how budgets are allocated; actual timeouts should be based on SLOs, latency distributions, dependency characteristics, and time needed for internal processing.

Design principles:

- Set timeouts on all network calls and operations that may wait on resources.
- Propagate deadlines or remaining time across layers when the protocol supports it.
- Set a dependency's timeout lower than the caller's deadline so the caller still has time to handle errors and return a response.
- Cancel or stop work that is no longer useful once the deadline has expired, if the operation supports cancellation.
- Distinguish connection timeouts, response read timeouts, and overall deadlines.
- Do not treat a timeout as definitive proof that the server-side operation did not occur.

The last point is especially critical for payments or data writes: a caller can time out after the server has already committed. Blind retries can produce duplicate side effects. Idempotency keys, queryable transaction status, or reconciliation workflows are needed.

## 4. Retries Can Amplify Incidents

Retries are helpful when faults are transient and the operation can be safely repeated. However, unbounded retries can turn a slow dependency into an overloaded one.

Suppose 1,000 concurrent requests all call a service. If each request retries 3 times on timeout, the dependency can receive up to 4,000 calls for the same initial demand. When multiple layers retry, the call count can grow exponentially.

```mermaid
flowchart TD
    C[1000 initial requests] --> R1[Retry at API: max 3 times]
    R1 --> R2[Retry at client service: max 2 times]
    R2 --> D[Dependency overloaded]
    D --> T[Timeouts increase]
    T --> R1
```

Retries must be bounded and coordinated:

- Retry only errors likely to be transient, such as certain connection errors or rate limits per policy.
- Do not retry validation errors, authorization errors, or business errors that cannot resolve on their own.
- Use a maximum attempt count and exponential backoff.
- Add jitter so clients do not retry at the exact same moment.
- Bound total retry duration by the deadline.
- Use idempotency or deduplication for operations with side effects.
- Avoid retrying across multiple layers without clear ownership; typically one coordinating layer should decide retry policy.

If a dependency is already overloaded, failing fast or using a fallback may be safer than continuing to send more requests.

## 5. Thread Pools and Connection Pools Are Shared Resources

Pools limit the number of resources that can operate concurrently. They protect the system from unbounded resource creation, but can also become propagation points if multiple types of work share a pool.

For example, a web server has 100 request threads. If 100 requests are all waiting on a slow reporting service, the thread pool is completely occupied. Even a lightweight login request has no thread available to run, despite having no dependency on the reporting service.

Similarly, if one group of tasks holds database connections for too long, other tasks cannot acquire a connection. Keeping a transaction open while calling an external API can hold a connection for the entire network wait duration, exhausting the pool.

Consider:

- How long a thread/connection/lock is held per operation.
- Whether database connections are held while waiting on network services.
- Whether pools are partitioned by workload type or criticality.
- Whether queues are bounded or unbounded.
- When a pool is exhausted, whether the system rejects fast, waits within bounds, or creates additional resources.
- Whether metrics exist for active, idle, pending, wait time, and timeouts.

Do not increase pool size as a default fix. A larger pool may simply shift the bottleneck to the database or downstream dependency and make the incident harder to control.

## 6. Shared Mutable State Creates Another Propagation Path

Some faults propagate not through a call chain, but through shared data or state. Multiple components may hold references to the same mutable object, cache, singleton, or collection. An improper modification in one place breaks assumptions elsewhere.

For example, a service directly returns its internal list:

```java
final class PricingRules {
    private final List<Rule> rules = new ArrayList<>();

    List<Rule> allRules() {
        return rules;
    }
}
```

A caller can remove or modify rules in the list without going through `PricingRules`'s controlled API. One request can alter pricing policies for another request. If multiple threads access it concurrently, bugs can also become timing-dependent and very hard to reproduce.

Ways to reduce risk:

- Keep mutable state inside the module that owns it and expose only meaningful operations.
- Return immutable collections or snapshots instead of internal mutable references.
- Use immutable value objects for data that may be widely shared.
- Avoid storing per-request data in shared singletons or Strategy instances.
- If mutable state must be shared, clearly define ownership, synchronization, and lifecycle.
- Prefer message passing or updates through a single owner whenever possible.

A read-only view is not necessarily a snapshot: its contents can still change when the owner updates the collection. Clear semantics must be chosen for the caller.

## 7. Locks and Deadlocks Can Halt Multiple Components Together

Locks protect invariants when multiple threads update shared state. However, locks held for too long or acquired in inconsistent order can cause deadlocks or force requests to queue up.

For example:

- Thread A holds lock X and waits for lock Y.
- Thread B holds lock Y and waits for lock X.
- Neither can proceed; other requests waiting on the same locks are also affected.

```mermaid
flowchart LR
    A[Thread A] -->|holds X, waits for Y| Y[Lock Y]
    B[Thread B] -->|holds Y, waits for X| X[Lock X]
    X --> A
    Y --> B
```

To reduce the blast radius:

- Keep critical sections short and never perform network I/O while holding a lock.
- Enforce a consistent order for acquiring multiple locks.
- Use timeouts when waiting for locks if consistent with semantics.
- Reduce shared mutable state through partitioning or ownership.
- Monitor lock wait time, contention, and deadlocks.
- Do not use a single global lock for operations that do not need to coordinate with each other.

Lock acquisition timeouts help a thread escape infinite waiting, but the caller still needs to handle operation state and retry in a controlled manner.

## 8. Bulkhead: Partitioning Resources to Limit Blast Radius

Bulkheads borrow their idea from watertight compartments on a ship: a breach in one compartment does not sink the entire ship. In software, a bulkhead partitions pools, semaphores, queues, or concurrency limits by workload type or dependency.

For example, a system can dedicate one pool to reporting queries and a separate pool to checkout operations. If the reporting service slows down, reporting requests only exhaust their own pool, while checkout still has resources to operate.

```mermaid
flowchart TD
    API[Application] --> CP[Checkout bulkhead]
    API --> RP[Reporting bulkhead]
    CP --> Pay[Payment dependency]
    RP --> Report[Reporting dependency]
```

Bulkheads can be implemented using:

- Separate thread pools per workload group.
- Semaphores limiting concurrent calls to a dependency.
- Separate queues with bounded capacity.
- Separate connection pools for workloads requiring isolation.
- Per-tenant or per-operation rate limits or concurrency limits.

Do not split pools arbitrarily for every class. Each separate pool increases configuration, memory, and operational overhead. Partition where criticality, load characteristics, or dependency failure modes differ.

## 9. Circuit Breaker: Stopping Calls to a Failing Dependency

A circuit breaker monitors errors or timeouts of a dependency and temporarily stops sending requests when the failure rate exceeds a threshold. The goal is to avoid continuing to consume resources on calls almost certain to fail, while giving the dependency time to recover.

Three common states:

- **Closed:** allows requests through and records outcomes.
- **Open:** fails fast or returns a fallback without calling the dependency.
- **Half-open:** allows a limited number of probe requests to evaluate whether the dependency has recovered.

```mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: errors exceed threshold
    Open --> HalfOpen: wait duration elapsed
    HalfOpen --> Closed: probe requests succeed
    HalfOpen --> Open: probe requests fail
```

A circuit breaker must be configured according to dependency characteristics. Overly sensitive thresholds may trip on a single isolated error; overly loose thresholds may leave the system waiting too long. Define the statistical window, minimum number of requests, open duration, number of half-open probes, and which errors count.

A circuit breaker does not replace a timeout. Timeouts bound an individual call; a circuit breaker decides whether to send new calls based on failure history. Both are typically used together.

## 10. Backpressure and Bounded Queues

When producers generate work faster than consumers can process it, queues grow. If a queue is unbounded, the system can run out of memory or hold work for so long that it is no longer valuable.

Backpressure is a way to regulate the rate of work generation according to downstream intake/processing capacity. Common mechanisms include:

- Bounding queue capacity and rejecting or delaying when full.
- Limiting send rates with a rate limiter.
- Limiting the number of concurrently in-flight messages.
- Asking producers to slow down or wait for demand signals if the protocol supports it.
- Coalescing or dropping older work when semantics permit, such as keeping only the latest state for a key.
- Priority classification so critical work is not blocked by lower-priority batch jobs.

A full queue should produce clear behavior: returning a retryable error, writing to a durable store, controlled rejection, or applying a load-shedding policy. Messages should not be silently dropped if the contract requires complete processing.

## 11. Graceful Degradation and Fallback

When a dependency is unavailable, the system can continue serving functionality that does not require that dependency. This is graceful degradation.

Examples:

- If the product recommendation service fails, the product page still displays core product information.
- If the analytics service is slow, events can be written to a queue for later processing.
- If the cache is unavailable, reads can fall back to the primary source within appropriate load limits.
- If the geolocation service is down, the application can allow users to enter their address manually.

Fallbacks must preserve safe semantics. Never return a fake result as if payment succeeded when the payment provider has not confirmed. For critical operations, an "outcome unknown" or "processing" response can be safer than a default value.

Classify features by criticality:

| Feature category | When dependency fails | Potentially appropriate behavior |
|---|---|---|
| Core and mandatory | Cannot complete safely | Fail fast, preserve clear state, and allow retry/reconciliation |
| Auxiliary | Can be temporarily skipped | Hide feature or use a safe fallback |
| Asynchronous-capable | Immediate result not needed | Durably record work and process later |
| Read-only, cacheable | Stale data acceptable within limits | Return cached data with update timestamp |

## 12. Shared Resources and Ownership

To isolate faults, you need to know who owns a resource and who has the right to modify or release it.

| Resource | Propagation risk | Control measures |
|---|---|---|
| Thread pool | One slow workload occupies all threads | Separate pools/bulkheads, deadlines, bounded queues |
| Database connection pool | Connections held too long or leaked | Bounded transactions, timeouts, proper lifecycle closing, pool metrics |
| Shared cache | Corrupt data or cache stampede affects many requests | Ownership, TTL, single-flight, concurrency limits |
| Mutable singleton | One request alters state for another request | Stateless services, immutable config, per-request state |
| Lock/global mutex | Contention or deadlock | Short critical sections, lock ordering, partitioning |
| Message queue | Unbounded backlog, prolonged consumer failures | Capacity, backpressure, DLQ, retry policy |
| File or OS resource | File locks, handle leaks, full disk | Lifecycle management, quotas, timeouts, and cleanup |

Sharing is not inherently bad. Pools and caches are intentional sharing mechanisms. The problem is lacking bounds, ownership, or behavior under overload/failure.

## 13. Cascading Failures from Multi-Layer Retries and Timeouts

A common anti-pattern is each layer independently configuring timeouts and retries without knowing the policies of other layers. For example:

- The API gateway waits 5 seconds and retries twice.
- The application service waits 5 seconds and retries three times.
- The dependency SDK waits 5 seconds and retries twice on its own.

A single logical operation can generate many physical requests and hold resources far longer than expected. If layers retry simultaneously, peak load spikes sharply.

Define an overall deadline and allocate time budgets to each step. Clearly specify which layer owns retries. If an SDK retries internally, count those attempts against the overall budget and disable duplicate retries in other layers as needed.

For operations with side effects, retries must rely on idempotency keys or inspectable status. If you cannot tell whether the previous attempt committed, retrying can create duplicate orders, duplicate payments, or repeated notifications.

## 14. Distinguishing Technical Faults from Business Errors

Not every error should trip a circuit breaker or trigger retries.

| Error type | Example | Typically appropriate handling |
|---|---|---|
| Transient fault | Connection reset, certain 5xx errors, timeout | Bounded retry if operation is safe; may count toward circuit breaker |
| Overload fault | HTTP 429, full queue, exhausted pool | Backpressure, reduce concurrency, honor retry-after if present |
| Input error | Missing field, invalid format | Return validation error; do not auto-retry |
| Authorization error | Unauthorized/forbidden | Handle credentials/permissions; do not repeatedly retry the same request |
| Business error | Insufficient stock, payment declined | Return business outcome; do not treat as infrastructure failure to open circuit |
| Unknown-outcome fault | Timeout after sending payment command | Look up status/idempotency; do not retry blindly |

Misclassification can open a circuit breaker due to valid rejections, or repeatedly retry a request guaranteed to fail.

## 15. Observing Propagation Paths

To analyze incidents, you need data linking calls and resources:

- Distributed traces with trace IDs and spans for each downstream call.
- Metrics for p50/p95/p99 latency, timeouts, retries, error rates, and concurrency.
- Pool metrics: active/idle connections, pending acquisitions, thread utilization, queue depth.
- Circuit breaker state, open/half-open counts, and probe results.
- Backlog, consumer lag, dead-letter count, and message processing duration.
- Logs with correlation ID, operation ID, and dependency name; avoid logging sensitive data.

When inspecting traces, locate the first slow span and check what resources parent spans are holding. If multiple independent requests slow down at the same dependency, inspect shared pools or infrastructure. If only one tenant or workload type is affected, examine bulkheads and per-group resource limits.

Do not monitor only aggregate error rates. A service might return few errors yet increase latency long enough to exhaust caller pools. Saturation and queueing are often early signals before errors spike.

## 16. Testing Fault Isolation

Tests must verify that a fault in one dependency does not bring down unrelated parts of the system.

| Test type | What to verify | Example |
|---|---|---|
| Timeout test | Caller stops waiting within configured bound | Dependency hangs; request finishes before deadline |
| Retry test | Retry count and backoff match policy | 503 error retries only up to allowed maximum |
| Circuit breaker test | Circuit opens and recovers properly | After error threshold, calls fail fast; successful half-open probe closes circuit |
| Bulkhead test | Failing workload does not consume another workload's resources | Reporting pool saturates yet checkout keeps processing |
| Shared-state test | Components cannot mutate state outside their ownership | Caller cannot alter internal collection via read API |
| Load/saturation test | Queues and pools have clear bounds | Load beyond capacity triggers backpressure instead of unbounded growth |
| Fault injection/chaos test | System maintains controlled behavior when dependency fails | Disconnect a downstream service in a test environment |

Fault injection must be performed in a controlled environment and scope. The goal is to verify hypotheses about failure boundaries, not cause unbounded outages in user-facing production.

## 17. Comprehensive Example: Isolating the Product Recommendation Service

A checkout page calls `RecommendationService` to display recommended products. This is an auxiliary feature; order creation does not require recommendation results.

Initial design calls synchronously without a timeout:

```java
List<Product> recommendations = recommendationClient.getFor(customerId);
return checkoutView(order, recommendations);
```

If recommendation is slow, checkout slows down too. This can be improved with a short timeout, a dedicated bulkhead, and a fallback:

```java
List<Product> recommendations;
try {
    recommendations = recommendationClient.getFor(
        customerId,
        Duration.ofMillis(150)
    );
} catch (DependencyUnavailableException ex) {
    recommendations = List.of();
}

return checkoutView(order, recommendations);
```

In a real implementation, timeouts/circuit breakers/bulkheads should live in an adapter or reusable resilience layer rather than repeating `try/catch` in every controller. An empty fallback is valid only because recommendations are auxiliary; never apply this approach to payment or inventory results when the business requires exact confirmation.

```mermaid
flowchart LR
    Checkout[Checkout] --> Core[Order and payment flow]
    Checkout --> Bulkhead[Recommendation bulkhead]
    Bulkhead --> CB[Circuit breaker]
    CB --> Rec[Recommendation service]
    CB --> Fallback[Empty recommendations]
```

If recommendation fails, the core checkout flow can still complete. This is an isolation boundary based on feature criticality.

## 18. Process for Analyzing and Limiting Fault Propagation

When evaluating a collaborative flow, follow these steps:

1. **Map call paths and resources.** List services, clients, queues, thread pools, connection pools, caches, locks, and shared state.
2. **Identify the origin.** Distinguish code bugs, data errors, latency, saturation, and infrastructure faults.
3. **Trace wait times.** Identify timeouts/deadlines, retries at each layer, and resources held while waiting.
4. **Find amplification points.** Check for retry storms, unbounded queues, shared pools, and wide fan-outs.
5. **Define failure boundaries.** Choose which parts must continue operating when a dependency fails and which parts must stop safely.
6. **Choose protective mechanisms.** Timeouts/deadlines, bounded retries, circuit breakers, bulkheads, backpressure, or fallbacks.
7. **Check state ownership.** Reduce mutable sharing, clarify lifecycles, and synchronize only when truly needed.
8. **Test with simulated faults.** Make dependencies slow, drop connections, fill pools/queues, or inject bad data in a controlled environment.
9. **Measure and observe.** Track latency, saturation, pool usage, queue depth, retries, and circuit state.
10. **Rehearse recovery.** Verify the system returns to normal after dependency recovery and that backlogs drain in a controlled manner.

Do not apply every resilience pattern to every call. Select mechanisms based on the consequences of dependency failure, safe retryability, SLOs, and operational cost.

## Summary

Propagating faults occur when a failing or slow component causes callers to hold resources, exhaust pools, build queue backlogs, or trigger cascading retries. Shared mutable state, locks, and caches can also spread faults from one component to many others sharing them. Analyze call graphs alongside held resources, set coordinated timeouts and deadlines, bound retries, partition pools/queues with bulkheads, use circuit breakers when dependencies fail persistently, and apply backpressure when downstream cannot keep up. Reduce shared mutable state through ownership and immutable data; use fallbacks only when business semantics permit. Traces, saturation metrics, and fault-injection tests help verify that faults remain contained within intended failure boundaries while unrelated functionality continues working.

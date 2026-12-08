# Long Synchronous Call Chains Reduce Availability

> **Topic:** Software Design Architecture → System Architecture → Microservices → Design Pitfalls.  
> **Objective:** Understand why passing a request through many synchronous calls increases latency and reduces availability; identify cascading failures, dependency amplification, and misconfigured timeouts/retries; design bounded execution paths using deadlines, bulkheads, circuit breakers, graceful degradation, caches, messaging, and observability.

## 1. The Problem: One Request Depends on Too Many Services

An e-commerce platform checkout page sends a request to the Checkout API. To respond, the API sequentially calls Customer Service to check the profile, Cart Service to read the cart, Pricing to compute prices, Promotion to apply discounts, Inventory to reserve stock, Payment to authorize, Shipping to calculate delivery, and Notification to send confirmation.

If every call is synchronous and the request only completes when every dependency replies, Checkout becomes dependent on the health of the entire chain. One slow service forces all downstream steps to wait; one failing service can fail the entire request even when most of the system is healthy.

While waiting, the request can hold threads, connections, memory, and transaction contexts. Under rising load, queues grow longer; clients time out and retry; downstream receives even more traffic; the incident spreads.

**An API can have very little code yet hide a massive dependency graph behind it.** User-perceived availability depends on the entire mandatory request path, not only the process accepting HTTP.

## 2. What Is a Synchronous Call Chain?

A synchronous call is one where the caller must wait for the result to proceed with the current step. Over HTTP/gRPC, the caller sends a request and keeps the workflow active until it receives a response or times out.

~~~text
Client
  -> API Gateway
     -> Checkout Service
        -> Customer Service
        -> Cart Service
        -> Pricing Service
        -> Promotion Service
        -> Inventory Service
        -> Payment Service
        -> Shipping Service
~~~

Distinguish:

- **Synchronous:** the caller needs the result immediately to continue or return a response.
- **Asynchronous:** the caller sends a command/event and proceeds; results arrive later via events, callbacks, or workflow state.
- **Sequential:** the next step starts only after the previous step completes.
- **Parallel fan-out:** multiple dependencies are called concurrently.
- **Nested call:** a called service in turn calls other services.
- **Required dependency:** without its result, the use case cannot complete correctly in business terms.
- **Optional dependency:** its data can be omitted while still completing the use case under an appropriate contract.

Not every synchronous call is bad. Problems arise when call chains run deep, mandatory dependencies proliferate, timeouts go unmanaged, or a single request holds resources for a long time.

## 3. How Is End-to-End Availability Affected?

Suppose a request requires five independent dependencies and all must succeed. If each dependency has 99.9% availability over the same measurement window, ignoring caller/gateway errors:

\[
A_{request} \approx 0.999^5 \approx 0.99501
\]

The illustrative result is about 99.501%. With ten mandatory dependencies:

\[
A_{request} \approx 0.999^{10} \approx 0.99004
\]

This calculation **assumes independence**, identical availability definitions, and the same observation window. It is not a production forecast: failures can be correlated via shared networks, databases, identity providers, clusters, or control planes.

### 3.1. Required vs. optional changes the outcome

If Reviews only displays star ratings and is not required for checkout, do not make it a condition for checkout success. When optional dependencies are removed from the critical path, their failures do not automatically fail the use case.

Conversely, if Payment authorization is required to confirm a transaction, you cannot ignore a timeout and return "paid." You must distinguish `pending`/`unknown` from `success`.

### 3.2. Per-request availability differs from windowed SLOs

Multiplying availabilities is a simplified model for serial, independent components. Real SLOs measure the proportion of good requests over a window, which may factor in both latency and correctness. Retries, fallbacks, redundancy, and correlated failures alter the outcome.

Do not mechanically multiply service availabilities if the architecture includes failover, caching, replicas, optional branches, or shared failure domains.

## 4. Cumulative Latency in a Call Chain

Suppose a request has four sequential steps:

~~~text
Gateway       15 ms
Customer      40 ms
Pricing       70 ms
Inventory    100 ms
-------------------
Approx. total 225 ms
~~~

If Payment adds 180 ms, the request climbs to roughly 405 ms, before accounting for queue wait, serialization, network, connection acquisition, and caller processing time.

For sequential calls:

\[
T_{total} \approx \sum_{i=1}^{n} T_i + T_{overhead}
\]

For truly parallel calls where the caller waits for all:

\[
T_{fanout} \approx \max(T_1,T_2,\ldots,T_n)+T_{join}
\]

This is an approximation. Calls may overlap partially, depend on one another, and tail latency cannot be computed accurately by summing individual p99 values.

The **critical path** is the dependency chain that determines when the request can finish. Optimizing a service off the critical path may not make the request faster. Distributed traces reveal span start/end times, overlaps, and queue waits.

## 5. Deep Call Graphs Expand the Failure Surface

A request at the edge can trigger calls across many tiers:

~~~text
API
  -> Checkout
       -> Pricing -> Tax
       -> Inventory -> Warehouse
       -> Payment -> Fraud -> Provider adapter
       -> Shipping -> Carrier quote
~~~

Each tier adds a network boundary, timeout, connection pool, queue, authentication, serialization, retry point, and operational dependency.

If multiple tiers retry simultaneously, total attempts can grow exponentially with depth. You must bound fan-out, call graph depth, and the number of mandatory dependencies per use case.

## 6. Cascading Failure: One Service Degrades Into a System-Wide Outage

A common feedback loop:

1. The Inventory database slows down due to lock contention.
2. Inventory API holds requests and connections longer.
3. Checkout holds threads waiting on Inventory.
4. Checkout's thread pool or connection pool exhausts.
5. Checkout latency rises and clients time out.
6. Clients retry, increasing request volume.
7. API Gateway also retries Checkout.
8. Inventory receives extra load from duplicate attempts.
9. Services sharing the database/network begin slowing down.

~~~mermaid
flowchart TD
  I[Inventory slow] --> Q[Checkout queue grows]
  Q --> T[Checkout timeouts]
  T --> R[Client/Gateway retries]
  R --> L[Downstream load increases]
  L --> I
  Q --> C[Connection/thread pool exhausted]
  C --> E[Checkout errors increase]
~~~

This is a positive feedback loop: the slower it gets, the more retries occur; the more retries occur, the slower it gets. Cascading failures typically begin by accepting more work than capacity allows and holding it waiting too long.

## 7. Queueing and Saturation

Latency is not only CPU processing time. Requests can wait on threads/workers, connections from a pool, semaphore permits, database locks, event-loop slots, network sockets, rate-limit tokens, or message consumer capacity.

As a system approaches saturation, wait times rise sharply. Unbounded queues allow requests to be accepted only to finish too late while consuming memory and holding resources.

Little's Law in steady state:

\[
L=\lambda W
\]

where $L$ is the average number of requests in the system, $\lambda$ is throughput, and $W$ is the average time spent in the system. If throughput stays constant while wait time grows, in-flight requests grow proportionally.

For example, 500 requests/second with an average time of 0.2 seconds corresponds to roughly 100 in-flight requests. If time rises to 1 second, that figure becomes roughly 500. This illustrates averages, not a direct formula for p99.

## 8. Tail Latency Slows Down Parent Requests

A dependency with a good p50 but poor p99 can still dictate the parent API's tail.

~~~text
Inventory:
p50    35 ms
p90    70 ms
p95   110 ms
p99   650 ms
~~~

If Checkout waits on Inventory on the critical path, requests hitting Inventory's tail will also appear in Checkout's tail.

If a request waits on all $n$ independent calls, the probability that at least one branch exceeds threshold probability $p$ is:

\[
P(\text{at least one slow branch})=1-(1-p)^n
\]

With $p=1\%$ and $n=20$, the probability is roughly 18.2%. This assumes independence and mandatory calls. When shared bottlenecks exist, slowdowns can correlate and must be measured with real traces and metrics.

Parallel fan-out cuts waiting compared to sequential calls, but **it does not eliminate straggler risk**.

## 9. Timeouts: Bounding Wait Time

Every outbound call needs an appropriate timeout. Never let HTTP clients, database queries, or connection acquisitions wait indefinitely.

Types of timeouts:

- DNS/connect timeout.
- TLS handshake timeout.
- Connection pool acquisition timeout.
- Response/read timeout.
- Database query/statement timeout.
- Queue wait timeout.
- Overall request deadline.

Timeouts should be grounded in SLOs and latency distributions. Too short creates false failures; too long holds resources and lengthens queues.

### 9.1. Per-step timeouts alone are not enough

If Checkout has a 500 ms budget yet calls five dependencies each configured with a 500 ms timeout, the request can far exceed 500 ms across sequential steps or retries.

You need an **overall deadline** and must propagate the remaining budget downward. Child timeouts must never exceed the parent's remaining time.

~~~text
Client budget              500 ms
Gateway/auth overhead       40 ms
Checkout internal work      30 ms
Remaining for dependencies 430 ms
Response/serialization      30 ms
Reserve                      30 ms
~~~

These numbers are illustrative. Measure real overhead and allocate budgets along the critical path.

## 10. Deadline Propagation and Cancellation

A timeout bounds a single operation. A **deadline** is the final point in time by which the entire workflow must complete.

When service A calls B, A passes the deadline or remaining duration. B divides the remaining budget for C. Do not reset a fresh full timeout at every tier.

Protocols can transmit an absolute deadline or remaining duration. When passing absolute timestamps across machines, account for clock skew. Within a single Java process, use a monotonic clock like `System.nanoTime()` to measure elapsed time; never pass `nanoTime` values across processes.

Servers still need to cap deadlines using internal limits so clients cannot demand unbounded resource retention.

When a parent times out or cancels, child calls should be cancelled if supported by the transport/framework. However, cancellation does not guarantee the remote server stopped its query or side effect.

Propagate cancellation contexts, configure HTTP/DB client timeouts, verify the request is still valid before expensive work, measure tasks continuing past parent cancellation, and apply idempotency to operations with side effects. Never treat a timeout as proof that a transaction did not commit.

## 11. Retries: Useful Yet Easy to Amplify Outages

Retries can recover from transient failures such as brief connection resets or certain rate-limit errors. However, retrying against an overloaded backend increases attempt counts and holds queues open longer.

Guidelines:

1. Retry only errors classified as retryable.
2. Cap the number of attempts.
3. Use exponential backoff with jitter.
4. Enforce a traffic-based retry budget.
5. Let only one layer own retries for a logical operation where possible.
6. Do not retry if insufficient deadline remains.
7. Retry side effects only with idempotency.
8. Monitor attempts per operation and extra QPS.

With three tiers each allowing up to three attempts, one logical request can generate up to 27 attempts at the leaf tier under nested retries. Audit policies across the entire call graph rather than per service in isolation.

### 11.1. Retries do not replace timeouts

Retries without timeouts wait forever. Timeouts without an appropriate retry policy can turn a transient blip into a user-facing failure. Both mechanisms must work together under the same deadline.

### 11.2. Do not retry every HTTP status

- Some 5xx errors can be transient, though not always.
- 429 typically requires honoring `Retry-After` and budgets.
- 400/401/403 rarely resolve themselves on retry.
- Timeouts can occur after the server already committed.
- POST/payment requests require idempotency keys or status queries before retrying.

## 12. Circuit Breakers: Failing Fast When Dependencies Degrade

A circuit breaker typically has three states:

- **CLOSED:** allows requests and tracks error/slow-call metrics.
- **OPEN:** fails fast on new requests during a cooldown period.
- **HALF_OPEN:** lets a limited number of probe requests through to check recovery.

If Reviews is slow, its breaker can open and Checkout can return reviews as unavailable instead of stalling requests. If Payment is a mandatory dependency, an OPEN breaker must return an appropriate error/pending state rather than faking payment success.

Circuit breakers keep callers from piling load onto an already degraded dependency. They do not replace timeouts, bulkheads, rate limiting, or capacity planning.

Configuration must account for failure rate, slow-call rate, minimum calls, sliding windows, open duration, half-open probes, and which exceptions/statuses count as failures. Overly sensitive thresholds cause flapping; overly loose ones detect issues too late. Test against representative traffic.

## 13. Bulkheads: Isolating Resources per Dependency

Bulkheads partition limits so one slow dependency cannot consume all of a caller's resources.

~~~text
One Checkout instance:
Inventory calls:        max 30 in-flight
Payment calls:          max 20 in-flight
Pricing calls:          max 25 in-flight
Recommendations calls:  max  5 in-flight
~~~

When Reviews or Recommendations slow down, they cannot exhaust workers or connections reserved for Payment.

Bulkheads can be implemented using semaphores, separate thread pools, separate connection pools, concurrency limits, bounded queues, or rate limits.

Calculate totals across all replicas. If 10 instances each have 30 permits for Inventory, the backend can receive 300 concurrent calls.

### 13.1. Bounded queues and fast rejection

Unbounded queues mask overload by accumulating work. Small queues enable early rejection, shorten wait times, and protect memory.

When over the limit, return 429/503 or an API-contract fallback. Avoid letting load rejections turn into generic 500 errors indistinguishable from bugs when the cause is known overload.

## 14. Graceful Degradation: Preserving Core Functionality

Not all dependencies carry equal criticality.

| Dependency | Role | When slow / failing |
| --- | --- | --- |
| Customer identity/authorization | Protects access control | Never bypass security checks |
| Pricing | Determines transaction price | Do not return fake or out-of-policy stale prices |
| Inventory reservation | Holds stock | Return pending/unavailable per contract |
| Payment authorization | Monetary transaction | Never report paid when unconfirmed |
| Reviews | Supplementary content | Can display as unavailable |
| Recommendations | Suggestions | Can be omitted or served from valid cache |
| Delivery estimate | Estimation | Can be deferred if not a binding commitment |
| Notification | Post-transaction message | Can be processed asynchronously after commit |

Graceful degradation means the system continues providing the portion of correct functionality it can guarantee. It does not mean violating invariants just to return HTTP 200.

An API can return primary data alongside optional section statuses:

~~~json
{
  "orderId": "ORD-100",
  "status": "PENDING",
  "price": {
    "status": "READY",
    "amountMinor": 150000,
    "currency": "VND"
  },
  "recommendations": {
    "status": "UNAVAILABLE",
    "items": []
  }
}
~~~

`READY` with empty items differs from `UNAVAILABLE`. Clients must know whether data is missing, empty, stale, or errored.

## 15. Offloading Non-Immediate Work to Asynchronous Processing

Some tasks do not need to finish before returning a response:

- Sending email/SMS.
- Generating audit/reporting events.
- Updating analytics.
- Syncing search indexes.
- Computing recommendations.
- Updating read models.
- Running long stateful workflows.

Instead of Checkout waiting on Notification and the email provider, Checkout can write the business mutation together with an outbox record in one transaction, after which a publisher sends the event to a broker and a Notification worker processes it.

~~~mermaid
flowchart LR
  C[Checkout] --> DB[(Order DB + Outbox)]
  DB --> P[Outbox publisher]
  P --> B[Message broker]
  B --> N[Notification worker]
  N --> E[Email provider]
~~~

The core request does not wait on the email provider. If the broker or worker is temporarily slow, the outbox/backlog holds the work for policy-driven retries.

Asynchronous processing is not free. You must handle duplicate delivery, consumer idempotency, ordering, retries, dead-letter queues, backpressure, schema evolution, workflow state, and end-to-end completion observability. APIs must represent accepted/pending states clearly.

## 16. Sagas for Multi-Service Workflows

If checkout involves Order, Inventory, and Payment, do not keep a synchronous HTTP request waiting across a long chain if the workflow can proceed across multiple steps.

~~~mermaid
flowchart TD
  A[Create pending order] --> B[Reserve inventory]
  B --> C[Authorize payment]
  C --> D[Confirm order]
  D --> E[Publish events]
  B -->|reservation rejected| X[Cancel pending order]
  C -->|payment failed| Y[Release inventory]
  Y --> X
~~~

If payment fails after reserving stock, the saga issues a compensating command to release inventory. This is not a global ACID rollback; compensation is a new business action that can itself fail.

You need a durable state machine, idempotency, retry policies, per-step timeouts, compensation semantics, manual recovery, correlation IDs, and a way to query workflow status. Sagas decouple long execution from HTTP requests, though they do not eliminate business complexity.

## 17. Choosing Synchronous vs. Asynchronous by Use Case

| Question | Synchronous fits when | Asynchronous fits when |
| --- | --- | --- |
| Need immediate result? | Yes, caller needs it to decide next step | No, can be processed later |
| Processing duration | Short, bounded | Long or unpredictable |
| Coupling | Caller accepts dependency availability | Eventual consistency is acceptable |
| Failure handling | Return error/fallback immediately | Retry, backlog, pending status |
| Side effects | Result needed before response | Can acknowledge acceptance and process later |
| UX | User waits for outcome | User tracks status/notifications |

Do not push every call onto a queue just to dodge latency. If Checkout must verify stock before confirming an order, it needs either a synchronous decision or a clear stateful workflow.

## 18. Caching, Read Models, and Batching to Shrink the Hot Path

If every request calls Catalog, Customer, and Pricing to assemble data, consider caching infrequently changing data, using read models/projections, capturing price/address snapshots at order time, batch lookups, and request coalescing.

Caching cuts call counts and latency on cache hits, though cache misses often determine tail latency. Cache keys must include tenant, currency, locale, customer segment, and access permissions whenever those affect the result.

Do not serve stale cache for data required to be up to date, such as payment status or charge amount, unless policy allows it.

If a request displays 30 products and calls Inventory 30 times, a batch endpoint can reduce overhead. You must bound batch/body sizes, timeouts, response sizes, per-item partial errors, query plans, and multi-tenant fairness. The goal is reducing total resource cost and improving p99, not simply reducing HTTP request counts.

## 19. API Gateways and BFFs Must Not Become Deep Orchestration Chains

Gateways fit routing, authentication, rate limiting, and cross-cutting policies. If the Gateway calls multiple business services and each in turn calls several others, the Gateway sits atop an unmanageable call chain.

A BFF can aggregate data for a client, but should keep orchestration minimal, distinguish required vs. optional fields, enforce an overall deadline, cap fan-out/concurrency, avoid duplicating domain owners' invariants, and consider read models if aggregated queries are heavy.

Do not move entire domain workflows into the API Gateway merely because it sits in front of all requests.

## 20. Timeout Budgets in Java/Spring

A Java application can configure timeouts on `WebClient` or an HTTP client. Illustrative Reactor example:

~~~java
Mono<InventoryResult> inventory =
    webClient.get()
        .uri("/inventory/{sku}", sku)
        .retrieve()
        .bodyToMono(InventoryResult.class)
        .timeout(Duration.ofMillis(120));
~~~

The 120 ms timeout is only an example. Production requires an overall ingress deadline, connect/response timeouts on the underlying HTTP client, connection pool acquisition timeouts, remaining budget propagation, cancellation, error mapping, retry budgets, and metrics for queue/acquire/response times.

A reactive timeout does not automatically stop blocking work underneath. Never run blocking JDBC or synchronous network calls on an event loop.

### 20.1. Blocking clients and thread pools

With blocking I/O, each call holds a worker while waiting. Use bounded pools and bounded queues. If all dependencies share one pool, slow Reviews can occupy workers and starve Payment.

Use separate bulkheads/pools per dependency or priority. Never spin up a new executor per request.

### 20.2. Virtual threads

Java virtual threads reduce the cost of managing many blocking tasks in suitable workloads. They do not make database connections, sockets, downstream QPS, or rate limits infinite.

Concurrency limits, deadlines, bounded queues, and capacity planning remain necessary.

## 21. Resilience4j and Protection Mechanisms

Resilience4j provides modules such as `CircuitBreaker`, `Retry`, `RateLimiter`, `Bulkhead`, and `TimeLimiter`. They can be composed, but decorator order and error mapping affect behavior.

Example policy for an Inventory client:

- Overall remaining deadline.
- Bounded response timeout.
- Bulkhead capping in-flight calls.
- Circuit breaker failing fast when slow/failure rates spike.
- Retry only for transient errors, at most one extra attempt.
- Fallback returning `UNKNOWN`/`UNAVAILABLE` per contract.

No single set of defaults fits every service. Run load tests and fault injection. Wrapping retry around a circuit breaker or bulkhead behaves differently depending on ordering; consult documentation for your exact version and inspect traces/metrics.

## 22. Admission Control and Load Shedding

When a service nears saturation, rejecting part of the work early keeps the rest healthy.

- Concurrency limits per route/dependency.
- Small, bounded queues.
- Rate limits per tenant/client.
- Rejecting excess requests with appropriate 429/503 responses.
- Dropping optional branches like recommendations.
- Prioritizing checkout/payment over background reports.
- Pausing heavy batch jobs when the system is hot.
- Shedding load via prepared feature flags.

Never load-shed authorization checks or bypass financial invariants. A clear overload response is better than returning wrong results.

## 23. Fallbacks Must Have Business Semantics

A fallback can be a valid cache still within its freshness window, a partial response, read-only mode, a pending workflow, a verified backup provider, or controlled rejection.

A fallback must not:

- Return a price of 0 when Pricing times out.
- Assume inventory is in stock when the service does not respond.
- Return payment success when the outcome is unknown.
- Skip tenant authorization.
- Serve stale data without disclosing it when the user requires freshness.

A sound fallback has an owner, trigger conditions, duration limit, metrics, and a recovery path.

## 24. Hedged Requests and Replicas

Hedging sends a backup request when the first attempt shows signs of being a straggler, typically to another replica, and takes whichever valid response arrives first.

It can reduce tail latency when replicas are independent and operations are read-only/idempotent. However, it adds extra load and can worsen an already overloaded backend.

Use it only when the operation is safe to run multiple times, hedge rate is capped, replicas belong to appropriate failure domains, consistency satisfies the contract, sufficient deadline remains, metrics track winners/losers/extra load, and it can be disabled quickly under saturation.

Never hedge payment charges or side effects lacking idempotency/deduplication.

## 25. Comparing Protection Patterns

| Pattern | Question addressed | Effect |
| --- | --- | --- |
| Timeout/deadline | How long at most to wait? | Bounds request holding time |
| Circuit breaker | Should we keep calling a failing dependency? | Fails fast during degradation |
| Bulkhead | How many resources may one dependency use? | Isolates saturation |
| Retry | Should transient failures be retried? | Improves success rate under control |
| Rate limiter | What is the max request rate accepted? | Protects capacity |
| Load shedding | Which work to drop under overload? | Preserves capacity for priority requests |
| Cache/read model | Must every read call the dependency? | Reduces call volume |
| Async messaging | Must the request wait for the result? | Decouples processing time |
| Fallback | What partial value can be served on failure? | Preserves valid functionality |

Resilient architectures combine multiple mechanisms rather than hunting for a single annotation to fix all failures.

## 26. Observability: Knowing Which Dependency Hurts Availability

Measure at both caller and callee:

- Request rate, error rate, and latency histograms.
- p50/p95/p99 per route.
- Outbound latency per dependency.
- Connection acquisition and queue wait times.
- In-flight requests and rejections.
- Timeouts and cancellations.
- Retry attempts and extra QPS.
- Circuit breaker state and transitions.
- Bulkhead permits and queue depth.
- Cache hits, misses, and stale-served counts.
- Partial response and fallback rates.
- Consumer backlog and workflow completion time.

Distributed tracing must propagate trace context across HTTP/gRPC/messages. Traces expose the call graph, span durations, and critical path.

Never look only at average latency. Never sum parallel span durations to estimate wall-clock time. Never average p99 across replicas; use aggregatable histograms/observations.

## 27. SLOs for Composite APIs

Example SLO:

> 99% of Checkout API requests must return a valid result within 500 ms over a 28-day window.

Define whether latency is measured at ingress or client, which HTTP 4xx codes are excluded, whether timeouts count as errors or latency misses, whether partial responses count as good events, which use cases permit `payment pending`, which regions/tenants/clients are in scope, and how error-budget/burn-rate alerts fire.

A fast HTTP 200 that fails to reserve inventory or leaves payment status unknown is not a success if the business requires those outcomes.

Dependency SLOs cannot simply be added or multiplied to prove a parent SLO. You need call graphs, critical paths, traffic profiles, failure correlation, and real measurements.

## 28. Testing Failures and Saturation

Normal functional tests do not show how the system behaves when a dependency slows down. Test:

1. Inventory adds 500 ms latency to a fraction of requests.
2. Payment times out after potentially having committed.
3. Reviews returns 503 continuously.
4. Connection pools are exhausted.
5. Database lock waits spike.
6. DNS/network jitter occurs.
7. Broker backlog grows.
8. A dependency returns a very large response.
9. Clients cancel mid-workflow.
10. Retries fire simultaneously at the Gateway and service tiers.
11. Cache miss spikes occur.
12. One region loses connectivity to another.
13. One tenant sends burst traffic.
14. Threads or event loops become blocked.

Measure p95/p99, throughput, errors, queues, in-flight requests, downstream QPS, and business correctness. Verify the system recovers once the fault clears.

Do not merely assert that the circuit breaker switched to `OPEN`; verify caller resources are freed and the dependency is no longer overloaded.

## 29. Example: Redesigning Checkout

### Before

~~~text
POST /checkout
  -> Customer lookup
  -> Cart lookup
  -> Pricing
  -> Promotion
  -> Inventory reserve
  -> Fraud check
  -> Payment authorize
  -> Shipping quote
  -> Notification
  -> Return response
~~~

Every step waits synchronously. Even a slow notification provider makes users wait after the order has already been created.

### After

~~~text
POST /checkout
  -> Validate identity/cart
  -> Price and required policy checks
  -> Reserve inventory
  -> Start durable checkout workflow
  -> Return PENDING/accepted state

Workflow:
  -> Fraud assessment
  -> Payment authorization
  -> Confirm order
  -> Publish events
  -> Shipping/notification asynchronously
~~~

This direction is illustrative; actual ordering depends on the business. Some steps must finish before order confirmation. The workflow must persist state and support idempotency/compensation.

Improvements include an overall deadline for the synchronous segment, bounded required dependencies, moving notifications off the critical path, caching/partial responses for optional UI data, idempotency for payment/inventory, and a saga managing long-running steps.

## 30. Common Mistakes

1. Routing one request through too many synchronous services.
2. Treating every dependency as mandatory.
3. Never mapping call graphs and critical paths.
4. Setting timeouts only at the Gateway, not on outbound clients.
5. Resetting full timeouts at every tier.
6. Failing to propagate deadlines.
7. Retrying all errors and all HTTP statuses.
8. Retrying across multiple layers, multiplying attempts.
9. Retrying POST/payment without idempotency.
10. Using unbounded queues to hold every request.
11. Sharing thread pools between critical and optional dependencies.
12. Failing to cap in-flight calls.
13. Using circuit breakers without timeouts.
14. Returning fake data in fallbacks just to keep HTTP 200.
15. Sending emails/notifications on the critical path.
16. Using synchronous chains for workflows lasting several minutes.
17. Pushing everything to events without state, ordering, or deduplication.
18. Ignoring saga compensation failures.
19. Serving stale cache for transactional data requiring freshness.
20. N+1 fan-out per line item.
21. Not observing queue wait and connection acquisition times.
22. Watching averages while ignoring p95/p99.
23. Averaging percentiles across pods.
24. Never testing slow dependencies or network partitions.
25. Never checking whether work continues after parent timeouts.
26. Letting optional dependencies exhaust pools needed by required paths.
27. Omitting retry/hedge traffic from downstream capacity planning.
28. Treating Pod Ready as meaning all dependencies are ready for every workflow.
29. Failing to distinguish `pending` from `success`.
30. Lacking owners for fallbacks and runbooks.

## 31. Call Chain Design Checklist

### Architecture and dependencies

- [ ] Call graph mapped per use case.
- [ ] Critical path identified.
- [ ] Dependencies classified as required vs. optional.
- [ ] Fan-out and call chain depth bounded.
- [ ] No service accesses another service's internal storage.
- [ ] Caching, batching, and read models evaluated.
- [ ] Long workflows have durable state.

### Resilience and capacity

- [ ] Overall deadline and propagation implemented.
- [ ] Outbound calls have timeouts.
- [ ] Cancellation propagated where possible.
- [ ] Retries are bounded, jittered, and budgeted.
- [ ] Side effects have idempotency.
- [ ] Bulkheads and queues are bounded.
- [ ] Circuit breaker thresholds are tested.
- [ ] Rate limiting/admission control/load shedding in place.
- [ ] Fallbacks uphold business semantics.
- [ ] Optional dependencies cannot starve required-path resources.

### Observability and operations

- [ ] p50/p95/p99 and histograms tracked per route.
- [ ] Outbound latency tracked per dependency.
- [ ] Queue wait, connection pool, and in-flight metrics tracked.
- [ ] Retry, breaker, fallback, and cancellation metrics tracked.
- [ ] Distributed tracing propagates context.
- [ ] SLOs/error budgets and burn-rate alerts configured.
- [ ] Stragglers, overload, partitions, and recovery tested.
- [ ] Runbooks exist for degraded dependencies.

## 32. Self-Check Questions

**1. Why can a chain of five required dependencies have lower availability than any individual dependency?**  
If independent and all must succeed, request success probability is roughly the product of each dependency's availability.

**2. Does parallel fan-out eliminate dependency failures?**  
No. It cuts wait time compared to sequential calls, but if all branches are required, a single failing branch can still fail the request.

**3. Why do deep call chains easily trigger cascading failures?**  
Failures or slowness tie up caller resources, growing queues, while timeouts and retries push additional load down the chain.

**4. Is setting each dependency's timeout equal to the overall timeout enough?**  
No. You need remaining-deadline propagation because sequential steps and overhead can push the total request past budget.

**5. How do a circuit breaker and a timeout differ?**  
A timeout bounds the duration of a single call; a circuit breaker stops calling a degraded dependency for a period.

**6. What problem does a bulkhead solve?**  
It caps resources per dependency so one slow branch cannot exhaust the caller's capacity.

**7. Why can retries worsen an incident?**  
Each logical request generates extra attempts precisely when downstream is already overloaded.

**8. When is a fallback wrong?**  
When it fabricates business state, such as returning payment success or a price of 0 without verification.

**9. Should notifications sit on the checkout critical path?**  
Usually no; emit an event/outbox after commit and process asynchronously.

**10. Does asynchronous processing eliminate duplicate errors?**  
No. Messages can be replayed; consumers need idempotency and ordering handling.

**11. Do sagas roll back like database transactions?**  
No. Sagas use local transactions and compensation; compensations can also fail.

**12. Why do virtual threads not replace bulkheads?**  
Databases, sockets, downstream QPS, and connection pools remain finite.

**13. Does the parent's p99 equal the sum of the children's p99s?**  
No. The percentile of a sum or max depends on distributions, overlap, correlation, and the call graph.

**14. Which metrics distinguish a slow service from queue waiting?**  
Outbound spans, server processing time, queue wait, connection acquisition, pool saturation, and traces.

**15. When should a workflow become asynchronous?**  
When the caller does not need an immediate result, work is long-running, or side effects can be processed later with clear state/consistency.

## 33. References

- Google SRE Book — Addressing Cascading Failures: https://sre.google/sre-book/addressing-cascading-failures/
- Google SRE Book — Handling Overload: https://sre.google/sre-book/handling-overload/
- Google SRE Book — Service Level Objectives: https://sre.google/sre-book/service-level-objectives/
- Google Research — The Tail at Scale: https://research.google/pubs/the-tail-at-scale/
- Martin Fowler — Circuit Breaker: https://martinfowler.com/bliki/CircuitBreaker.html
- Microsoft — Circuit Breaker pattern: https://learn.microsoft.com/en-us/azure/architecture/patterns/circuit-breaker
- Microsoft — Bulkhead pattern: https://learn.microsoft.com/en-us/azure/architecture/patterns/bulkhead
- Microsoft — Retry pattern: https://learn.microsoft.com/en-us/azure/architecture/patterns/retry
- Microsoft — Queue-Based Load Leveling: https://learn.microsoft.com/en-us/azure/architecture/patterns/queue-based-load-leveling
- Microsoft — Saga distributed transactions: https://learn.microsoft.com/en-us/azure/architecture/patterns/saga
- Resilience4j Documentation: https://resilience4j.readme.io/docs
- Spring WebClient Reference: https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html
- Project Reactor Reference Guide: https://projectreactor.io/docs/core/release/reference/
- OpenTelemetry — Traces: https://opentelemetry.io/docs/concepts/signals/traces/
- Prometheus — Histograms and Summaries: https://prometheus.io/docs/practices/histograms/

**Remember:** Long synchronous call chains tie a request to many failure domains and hold resources longer. Good design starts by **reducing mandatory dependencies**, enforcing **cross-tier deadlines**, bounding **concurrency/queues**, applying **conditional retries and circuit breakers**, moving non-immediate work to **asynchronous workflows**, and measuring the critical path with tracing and SLOs. Every fallback must preserve valid business state.

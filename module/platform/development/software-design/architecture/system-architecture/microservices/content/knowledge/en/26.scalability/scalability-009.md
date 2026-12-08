# Concurrency Limiting to Protect Downstream Systems from Overload

> **Context:** Software Design · System Architecture · Microservices · Scalability  
> **Objective:** Understand how to bound concurrent in-flight work (concurrency limits), throttle queues, allocate dependency budgets, and protect databases, APIs, or message consumers when traffic surges or downstream slows down.

## 1. Problem: Scaling Upstream Can Overload Downstream

Consider an architecture:

~~~text
Internet
   |
   v
API Gateway
   |
   v
Order Service (with HPA, scaling 3 → 20 Pods)
   |
   +------> Inventory Service
   |
   +------> Payment Service ---> Payment DB / external provider
   |
   +------> Kafka / Notification workers
~~~

As request volume climbs, Kubernetes can add Order replicas. However, Payment Service, databases, or external payment providers have **finite capacity**.

Consider a case:

- Order scales to 20 Pods.
- Each Pod can concurrently open 50 HTTP calls to Payment.
- Potential load hitting Payment is **20 × 50 = 1,000 in-flight calls**.
- Payment actually handles only ~150 concurrent calls steadily per load tests.
- Payment starts queueing, holding connections, responding slowly, timing out, or failing.
- Order retries and keeps forwarding new load, spreading the outage.

**Adding threads or caller replicas does not automatically raise a dependency's sustainable throughput.** Instead, it can cause **overload propagation** and **cascading failures**.

**Concurrency limits** ensure no more than a bounded number of calls/tasks **occupy a given resource simultaneously**. Beyond that threshold, callers must apply an explicit policy: **fail fast**, **bounded wait**, **bounded queue**, **async processing**, or **safe degradation**.

> **Principle:** Protect the bottleneck before it collapses; do not rely on thousands of request timeouts as a throttling mechanism.

## 2. Concurrency Differs from Rate Limits, Throughput, and Queue Length

| Concept | Unit | Meaning |
|---|---|---|
| **Concurrency** | in-flight tasks | Work items currently executing or holding a resource |
| **Arrival rate** | requests/s | Rate at which new requests arrive |
| **Throughput** | operations/s | Work items completed per second |
| **Latency** | ms/s | Time for one work item from start to finish |
| **Queue length** | jobs | Work items waiting before execution begins |
| **Rate limit** | requests/time window | Bounds initiation or admission frequency |
| **Concurrency limit** | permits/slots | Bounds simultaneous active work |
| **Capacity** | throughput at an SLO | Sustainable load a dependency can handle |

A rate limiter like a **token bucket** bounds requests per time interval. A concurrency limiter like a **semaphore** bounds unfinished active calls.

At the same 100 requests/s:

- If each call averages 0.1 seconds, ~10 concurrent calls may be needed.
- If the dependency slows to 1 second per call at constant arrival rate, ~100 concurrent calls may accumulate.
- If clients retry, total attempts sent downstream grow further.

**A 100 requests/s rate limit does not guarantee at most 10 in-flight requests.** Protecting connection pools, thread pools, downstream workers, or concurrent API quotas requires proper concurrency limits.

## 3. Little's Law Explains Rising In-Flight Counts

In a stable system, under suitable assumptions:

~~~text
L = λ × W

L: average work items in the system
λ: average completion/arrival rate in steady state
W: average time a work item spends in the system
~~~

If considering both queue and processing, $L$ includes **queued + executing work**. If looking only at dependency time, measure within that corresponding scope.

For example, 300 Payment calls/s with 120 ms mean duration:

~~~text
L ≈ 300 × 0.12 = 36 active calls on average
~~~

When Payment slows to 900 ms mean duration at unchanged arrival rate:

~~~text
L ≈ 300 × 0.9 = 270 active calls on average
~~~

Higher latency strains sockets, threads, connections, memory, and downstream queues; that pressure raises latency further. This is a **positive feedback loop leading to saturation**.

**Do not plug p95/p99 directly into the formula as if it were the mean.** Little's Law describes steady-state expectations; p95/p99 remains vital for SLOs, timeouts, queue waits, and tail-latency detection.

## 4. The "Knee": From Rising Throughput to Rising Wait Time

A dependency typically has an unsaturated region and a saturated region:

~~~text
Latency
   ^
   |                                 o o o
   |                             o o
   |                         o o
   |                     o o
   |          o o o o o
   |  o o o
   +--------------------------------------------> In-flight work
                         Knee / saturation
~~~

When concurrency passes the useful optimum:

- CPU contention and context switching climb.
- Database connection pools run out of slots.
- Transactions hold locks longer while throughput stalls.
- I/O requests queue and miss deadlines.
- Garbage collection or memory pressure worsens.
- Timeouts and retries inflate real backend traffic.

A good concurrency limiter keeps the system **before the saturation zone**, with a safety margin. Determine the saturation point under realistic traffic mixes, rather than guessing "8 cores means limit 8."

## 5. Where Should Concurrency Limits Sit?

A system has multiple resources needing protection:

~~~text
                API Gateway
                    |
             inbound admission
                    |
                    v
                Order API
                    |
       +------------+-------------+
       |            |             |
       v            v             v
  Payment gate  Inventory gate   DB gate
    [20]           [40]         [pool]
       |            |             |
       v            v             v
 Payment API     Inventory API   Order DB
~~~

Limits can be placed at:

1. **Gateway/edge:** total in-flight requests by route/tenant or region.
2. **Caller per dependency:** allow at most N concurrent Payment calls from each Order instance.
3. **Provider-side:** Payment sheds load before its own resources saturate.
4. **Database connection/admission layer:** bound transactions/connections/queries.
5. **Queue consumers:** bound concurrently executing jobs.
6. **Service mesh/proxies:** limit requests or streams within actual implementation capabilities.

One coarse limit across all features is usually too blunt. If Payment slows down, it should not consume shared slots and block Order read endpoints that do not even touch Payment.

**Bulkhead thinking** separates capacity "compartments" by dependency/failure domain so one congested dependency cannot drain resources from independent features.

## 6. How Does a Semaphore-Based Bulkhead Work?

Suppose the Payment gate has 40 permits:

~~~text
Each new Payment call
          |
          v
      Acquire permit
          |
       +--+---------------------+
       |                        |
  Slot available           Out of slots
       |                        |
       v                        v
Call Payment HTTP        Reject or bounded wait
       |
       v
Response / error / timeout / cancellation
       |
       v
Release permit
~~~

**Permits must be held for the entire true lifecycle of the dependency call.** Starting an async HTTP call and releasing immediately while the network request is still running renders the limit meaningless.

Handle every termination path:

- Success.
- Downstream HTTP error.
- Network exception.
- Timeout.
- Async task cancellation.
- Circuit breaker rejection or spawned retry paths.

**Release exactly once.** Missing releases cause **permit leaks**, gradually starving all work; double releases allow limits to be exceeded.

## 7. Plain Java: Protecting Payment Calls with a Semaphore

~~~java
public final class PaymentConcurrencyGate {

    private final Semaphore permits = new Semaphore(40);
    private final PaymentClient paymentClient;

    public PaymentConcurrencyGate(PaymentClient paymentClient) {
        this.paymentClient = paymentClient;
    }

    public PaymentResult authorize(PaymentRequest request) {
        if (!permits.tryAcquire()) {
            throw new PaymentCapacityExceededException();
        }

        try {
            return paymentClient.authorize(request);
        } finally {
            permits.release();
        }
    }
}
~~~

This is an instructional example. `PaymentClient`, `PaymentRequest`, `PaymentResult`, and `PaymentCapacityExceededException` are application-defined; the HTTP client needs its own timeouts. The `PaymentConcurrencyGate` instance must be **shared/reused** at the right scope (such as a Spring singleton bean). Creating a new gate per request gives every request 40 fresh permits and enforces zero total concurrency limiting.

`tryAcquire()` does not block: when 40 calls are running, the 41st fails immediately. This is **fail-fast admission**.

To let brief bursts wait up to 50 ms for a permit:

~~~java
boolean acquired =
    permits.tryAcquire(50, TimeUnit.MILLISECONDS);

if (!acquired) {
    throw new PaymentCapacityExceededException();
}

try {
    return paymentClient.authorize(request);
} finally {
    permits.release();
}
~~~

`tryAcquire(timeout)` can throw `InterruptedException`; integration code must propagate or handle interruption properly (restoring the interrupt flag if caught) and honor remaining request deadlines. This snippet illustrates wait policy, not a complete production method.

**With WebFlux/Netty:** Never block an event-loop thread waiting on a semaphore. Use non-blocking limiters that subscribe/release on terminal signals and cancellation; if a blocking client must be used, run it on a bounded scheduler/worker pool.

## 8. Four Options When Slots Run Out

| Option | Behavior | When to Use |
|---|---|---|
| **Fail fast** | Return overload error immediately | Latency-sensitive synchronous APIs |
| **Bounded wait** | Wait a few ms for a permit within budget | Short bursts with slack in deadlines |
| **Bounded queue** | Enqueue up to a cap then process | Workloads tolerating brief waits |
| **Durable queue** | Persist job durably, return async status | Long tasks like imports/reports/emails |

You can also **degrade** (e.g., skip optional recommendations, serve safe caches) or **prioritize** critical traffic per policy.

**Never use unbounded in-RAM queues.** If arrivals exceed sustainable throughput, backlogs grow until memory exhausts or requests expire.

When queues fill, **shed load** before creating more tasks. Queue size, max wait time, and memory footprint all need bounds.

## 9. Distinguishing Semaphores, Thread Pools, and Connection Pools

### Semaphore

Counts active operations via permits. Can wrap blocking or async calls if released across the true lifecycle. Does not create threads itself.

### Thread-Pool Bulkhead

Bounds worker threads and queue size for a group of tasks. Fits isolating blocking operations. Yet if one task launches multiple async calls, thread pool size no longer bounds actual network in-flight work.

### HTTP Connection Pool

Bounds sockets or connections to a host. **Not synonymous with request concurrency**: with HTTP/2 or gRPC, one connection multiplexes many streams. Internal HTTP client request queues can also grow large unless bounded.

### Database Pool

For instance, HikariCP bounds active DB connections per process. It protects the DB up to a point, yet if thousands of requests wait for connections, callers still burn threads, memory, and time out. Enforce admission ahead of DB work where appropriate.

**Limits are not interchangeable:** `maxSockets=50`, `maxRequests=100`, and `maxDBConnections=30` govern three distinct resources. Measure at the exact bottleneck.

## 10. Spring Boot and Resilience4j Bulkhead

Resilience4j provides **Bulkhead**, **RateLimiter**, **CircuitBreaker**, **Retry**, and other modules. Example semaphore bulkhead config:

~~~yaml
resilience4j:
  bulkhead:
    instances:
      paymentClient:
        maxConcurrentCalls: 40
        maxWaitDuration: 0ms
      inventoryClient:
        maxConcurrentCalls: 80
        maxWaitDuration: 20ms
~~~

This config **does nothing automatically** unless the app binds calls to the corresponding bulkhead instance via annotations, decorators, or integration glue. Exact property names/behavior depend on library and Spring module versions; verify against actual dependencies.

Java example using decorator APIs:

~~~java
BulkheadConfig config = BulkheadConfig.custom()
    .maxConcurrentCalls(40)
    .maxWaitDuration(Duration.ZERO)
    .build();

Bulkhead bulkhead = Bulkhead.of("paymentClient", config);

Supplier<PaymentResult> protectedCall =
    Bulkhead.decorateSupplier(
        bulkhead,
        () -> paymentClient.authorize(request)
    );

PaymentResult result = protectedCall.get();
~~~

Reuse **the bulkhead instance** rather than recreating it per HTTP request. When permits exhaust, the library raises its own error; map it to stable responses and emit rejection metrics.

**Bulkhead vs. CircuitBreaker:** Bulkhead caps concurrent calls; CircuitBreaker watches errors/slowness and temporarily halts new calls. RateLimiter caps frequency; Timeout caps duration; Retry can add load. Coordinate them together rather than expecting one mechanism to cover all failure modes.

## 11. Async, Reactor, and Virtual Threads Do Not Expand Backend Capacity

Services using Spring WebFlux, `CompletableFuture`, or Java virtual threads can hold many pending operations with lower overhead than platform-thread-per-request models. Yet Payment, DBs, brokers, and external providers still have fixed limits.

Reactor example:

~~~java
Flux.fromIterable(payments)
    .flatMap(
        request -> paymentClient.authorizeAsync(request),
        16
    );
~~~

The parameter **16** bounds inner-publisher concurrency within **one pipeline/subscription** per Reactor operator semantics; it **does not become an application-wide global limit of 16**. If 1,000 HTTP requests spawn 1,000 separate subscriptions, total calls can be huge.

For process-wide caps, share a non-blocking limiter across requests/subscriptions and release on completion or cancellation without blocking the event loop.

**Virtual threads** let blocking I/O scale cheaply, yet neither multiply database connections nor raise payment partner quotas. Switching from a 100-thread pool to thousands of virtual threads without admission control can suddenly overwhelm downstream systems.

## 12. Local Concurrency Limits Are Not Cluster-Wide Limits

Suppose Order has HPA max 12 replicas, each with a 40-permit semaphore:

~~~text
12 Pods × 40 calls/Pod = 480 possible in-flight Payment calls
~~~

If Payment safely handles 150, that setup can still overload it. Budget allocation math:

~~~text
Payment measured safe concurrency: 150
Reserve for other clients + safety margin: 30
Max budget for Order: 120
Order max: 12 Pods
Reference limit: 120 / 12 = 10 calls/Pod
~~~

These figures are **illustrative**. Traffic can skew across Pods, Payment handles varied operations, `maxSurge` temporarily raises Pod count, and other callers may ignore budgets.

Strategies:

1. **Per-Pod cap + replica bounds:** easy to reason about, though must sum across max scale.
2. **Provider-side admission:** Payment directly guards its own capacity as the final line of defense.
3. **Gateway/mesh global policies:** if implementations support true cluster-wide budgets.
4. **Distributed limiter services:** coordinate global quotas, adding latency and a new dependency requiring failover rules.
5. **Adaptive limits:** callers adjust concurrency from latency/error feedback, still bounded by safe floors/ceilings.

**Never confuse a global limit with every proxy independently applying the same number.** Ten independent proxies each allowing 100 requests allow 1,000 total unless sharing a coordinated budget.

## 13. Multiple Callers Competing for One Backend

Payment is also called by Subscription, Refund, and Backoffice—not just Order.

~~~text
Order         budget 100 ──┐
Subscriptions budget  60 ──┼──> Payment capacity ≈ 150
Refund        budget  40 ──┘
                             Total demand 200
~~~

Each client limiting itself independently can still overload the backend. Coordinate capacity at the provider or gateway, allocating by business priority, SLA, and tenant.

Techniques:

- **Global cap + per-client budgets.**
- **Fair queuing** so one client cannot seize all slots.
- **Reserved capacity** for primary checkout transactions or critical system work.
- **Weighted permits** when one operation consumes more resources.
- **Tenant quotas** and noisy-neighbor protection.
- Track **admitted, delayed, and rejected** rates across bounded operation classes.

A plain FIFO queue is rarely fair when clients have vastly different arrival rates.

## 14. Backpressure Instead of Piling Work into RAM

**Backpressure** propagates overload signals upstream to producers/callers so they stop sending faster than downstream can finish.

Example:

~~~text
Producer
   |
   v
Bounded queue (max 200, max age 2s)
   |
   v
Worker pool / semaphore (max 40)
   |
   v
Downstream
~~~

When the queue fills or job age exceeds thresholds, stop admitting or reject per contract. Never simply raise heap size to hold growing backlogs.

Across transports:

- **HTTP:** return 429/503 with retry hints where appropriate; callers use backoff/jitter.
- **Reactive streams:** `demand`/`request(n)` bounds items producers emit when every pipeline operator honors backpressure.
- **Kafka/RabbitMQ:** cap consumer concurrency, prefetch/in-flight records, pause/resume, and ack/commit accurately across lifecycles.
- **Batch:** lower parallelism or shrink batches; avoid unbounded fan-out.
- **External webhooks:** return status codes matching partner retry policies while ensuring idempotency.

Queues only absorb bursts; if arrival exceeds throughput continuously, backlogs still grow or jobs expire.

## 15. Retry Amplification: Recovery Mechanisms Can Cause Overload

One client sends 100 requests, each permitted up to 3 attempts:

~~~text
100 original requests
  × 3 attempts max
  = up to 300 downstream attempts
~~~

When multiple tiers retry independently, load multiplies rapidly. If tier A retries B and B retries C, a failure in C can receive far more attempts than A's original request count.

Rules:

- **Never retry deterministic errors** such as validation failures, unauthorized errors, or non-recoverable business conflicts.
- Retry only **idempotent operations** or those with reliable idempotency keys/dedup/reconciliation.
- **Exponential backoff + jitter** and retry budgets.
- Cap attempts, total deadlines, and aggregate retry traffic.
- Respect **Retry-After** when published and permitted by contract.
- When backends overload, curb retries rather than fueling retry storms.
- Every attempt must pass through concurrency admission.
- During backoff sleep, do not hold downstream permits if the operation is not actively consuming resources and policy allows.

For Payment, if timeouts occur after a request reached the provider without a response, transaction state may be **unknown**. Query status/reconcile or use idempotency keys before retrying; never assume timeout means "unpaid."

## 16. Deadlines, Timeouts, and Bounded Waiting

If Checkout SLO requires a 2-second response, allocate an **end-to-end budget**. Example:

~~~text
Checkout budget:            2,000 ms
Validation/auth:              100 ms
Inventory step:               300 ms
Wait for Payment permit:       50 ms
Payment call:                 700 ms
Order DB/outbox:              300 ms
Reserve slack:                550 ms
----------------------------------
Total:                      2,000 ms
~~~

This is hypothetical. In practice branches may run in parallel, so wall-clock paths depend on the dependency graph.

**Max permit wait** must fit inside remaining deadline. A request with 100 ms left should not wait 500 ms for a permit and then call Payment with a 2-second timeout.

Rules:

1. Propagate overall deadlines across layers where appropriate.
2. Enforce explicit network and response timeouts; never wait forever.
3. Evict deadline-expired work items still waiting in queues.
4. Release permits properly upon cancellation, without assuming HTTP cancellation guarantees downstream side effects aborted.
5. Retries use **remaining budget**, not a fresh 2 seconds per attempt.
6. Circuit breakers and bulkheads must emit clear failure reasons for observability.

## 17. Circuit Breakers, Bulkheads, Rate Limiters, and Timeouts

| Mechanism | Primary Role | Does Not Automatically Solve |
|---|---|---|
| **Bulkhead/concurrency limit** | Caps active in-flight work | High latency even at small slot counts |
| **RateLimiter** | Caps request/attempt frequency | Rising concurrency when downstream slows |
| **Timeout/deadline** | Stops operations holding resources indefinitely | High load before timeouts trigger |
| **CircuitBreaker** | Stops new calls when dependency fails/slows per policy | Slot/queue sizing or fairness |
| **Retry** | Recovers from transient glitches | Can multiply load without budgets |
| **Load shedding** | Rejects load before overload spreads | Does not create new capacity |
| **Bounded queue** | Absorbs short bursts | Sustained load exceeding capacity |
| **Autoscaling** | Adds replicas if bottleneck scales | Does not auto-scale all dependencies |

Illustrative call sequence:

~~~text
Validate request + auth
       |
       v
Apply quota / request deadline
       |
       v
Check circuit and admission policy
       |
       v
Acquire dependency permit (bounded)
       |
       v
Execute one attempt with remaining deadline
       |
       v
Release permit
       |
   Success / failure
       |
       +-- retry? → backoff+jitter within total budget
~~~

Exact decorator ordering depends on the framework; ensure permits never release before async calls finish and retries never bypass limiters.

## 18. Database Connection Pools: Multiplying by Replicas

Suppose HikariCP sets **`maximumPoolSize=30`** on each Order Pod:

~~~text
10 Pods × 30 = 300 potential DB connections
20 Pods × 30 = 600 potential DB connections
~~~

If the database only allocates 250 connections to this app, scaling from 10 to 20 Pods risks connection errors or heavy waits.

Consider:

- Actual allowed backend connections after subtracting other services, replication, and admin.
- Max replicas, **`maxSurge`** during rolling updates, and background workers.
- Connection hold times, transaction locks, and query latency.
- Pool acquisition timeouts and Hikari pending threads.
- Query/index tuning, short transactions, and connection poolers where fitting.
- Throttling ahead of DB transactions, not only at the network edge.
- Database replication/scaling if workload genuinely demands it.

An anti-pattern:

~~~text
BEGIN TRANSACTION
  update order row
  call external Payment (2 seconds with retries)
COMMIT
~~~

Holding connections/locks across network waits cuts capacity and spikes deadlocks/lock waits. Define proper transaction boundaries using outbox, sagas/state machines, or domain-level two-phase patterns rather than naively moving lines around while breaking consistency.

**Increasing pool size does not automatically raise throughput.** It can push overload straight into the DB.

## 19. Message Consumer Concurrency and Ack/Commit

In Kafka/RabbitMQ, producers can outpace consumers. Workers must bound:

- Consumer replicas and partitions/queues.
- Listener concurrency.
- Prefetch/max poll/held records.
- Handler concurrency and bounded work queues.
- Downstream connection budgets.
- Ack/commit/checkpoint policies.
- Retries, DLQs, poison-message handling.

Example:

~~~text
Kafka payment-events
        |
        v
Consumer group: 3 Pods
        |
        v
Each Pod: max 8 handlers active
        |
        v
Payment database / external API
~~~

Total illustrative handler concurrency is **3 × 8 = 24**, excluding other producers/callers. With fewer partitions, useful consumers remain bounded by partition assignments.

**When backends slow down**, pause fetching, cut prefetch/parallelism, or let backlogs stay on the broker. Never keep reading messages into RAM and queueing them unboundedly.

**Acks/commits** must match durable work completion contracts. Committing before work finishes risks losing work on crashes; committing after side effects risks replays after crashes, making **idempotency** mandatory in handlers.

Design Kafka poll/heartbeat/rebalance loops cleanly without blocking consumer loops indefinitely on slow calls.

## 20. Durable Queues for Long-Running Work

When generating a 2-minute report, do not hold an HTTP connection open for 2 minutes waiting on permits.

~~~text
POST /reports
      |
      v
Validate + quota
      |
      v
Persist job into durable queue/store
      |
      +--> Return 202 + jobId
      |
      v
Workers max N concurrently
      |
      v
Result/status stored for polling
~~~

Condition for reliably returning **202 Accepted**: you have **durable proof the job was accepted**, not merely enqueued in Pod RAM that vanishes on restart.

Provide a **`jobId`**, statuses, completion SLAs, queue age limits, dead-letter handling, cancellation/expiry, quotas, and idempotency. If backlogs keep growing even with full worker concurrency, adjust admission policies or scale the true bottleneck.

## 21. Per-Tenant Fairness and Noisy Neighbors

One tenant sending a huge burst can seize every slot and time out all other tenants. Per-service semaphores protect backends, yet do not guarantee fairness.

A model could look like:

~~~text
Tenant A ──┐
Tenant B ──┼──> Admission scheduler --> Shared backend
Tenant C ──┘       |
                   +-- per-tenant quota
                   +-- priority/weight
                   +-- max total in-flight
                   +-- bounded queue/wait
~~~

Policies:

- Per-tenant concurrency quotas within an overall global ceiling.
- Priority or weighted fair queuing.
- Reserved capacity for primary payments, idempotency lookups, or health-critical flows.
- Aging so low-priority work never starves permanently.
- Audited operator policies for quota changes.
- Measure rejection rates and wait times by tier/operation.

**Never put `user_id`/`order_id` in metric labels** to analyze fairness; unbounded values cause cardinality explosions. Use bounded tenant tiers or access-controlled logs/traces; consider per-tenant metrics only for small, budgeted tenant sets.

## 22. Weighted Concurrency: Operations Vary in Cost

A **`GET /balance`** call uses minimal CPU/DB, whereas **`POST /settlement`** holds multiple locks and **`GET /report/export`** scans huge datasets.

One flat slot per operation rarely reflects uniform resource cost. You can:

1. Separate bulkheads by operation class.
2. Use weighted permits if supported by the limiter.
3. Cap batch sizes, fan-out counts, and scanned ranges.
4. Dedicate separate executors/workers to long-running exports.
5. Maintain DB budgets separately from HTTP request concurrency.
6. Calibrate weights from empirical measurement rather than trusting client-supplied hints.

Splitting into too many pools creates waste and operational overhead. Choose **granularity** matching real resource/failure domains and interfering workloads.

## 23. HPA and Concurrency Limiters Must Be Designed Together

As HPA scales a Deployment up, total per-Pod permits multiply too:

~~~text
5 Pods × 40 = 200 in-flight
20 Pods × 40 = 800 in-flight
~~~

Whenever tuning **`minReplicas`/`maxReplicas`** or **`maxSurge`**, revisit downstream capacity budgets. HPA reacts to CPU or custom metrics, yet if Payment/DB is the bottleneck, scaling Order does not add capacity at Payment.

A cohesive design includes:

- Per-Pod caps sized for `maxReplicas`.
- Provider-side admission at Payment/DB as final protection.
- HPA driven by backlog/CPU/concurrency when metrics reflect real bottlenecks.
- Paced scale-up policies, min replicas, and headroom.
- Queue age/rejection rates to decide **which component** needs scaling.
- Protecting capacity during cluster rollouts or node loss.

**HPA is not an end-to-end throttling system.** It has sensing and Pod-startup lag; absorb bursts with bounded queues or load shedding.

## 24. Fan-Out Pushes Downstream Calls Past Inbound Requests

One checkout request can fan out:

~~~text
One checkout request
      |
      +--> Inventory.reserve
      +--> Fraud.score
      +--> Promotions.validate
      +--> Shipping.quote
      +--> Payment.authorize
~~~

If 200 checkout requests arrive simultaneously, downstream calls can far exceed 200 depending on parallel branches and retries.

Capping at 200 inbound requests does not automatically prevent **1,000 child requests**. Implement:

- Per-request fan-out caps.
- Separate bulkheads per dependency.
- Shared deadlines; abort remaining work once obsolete.
- Lifecycle-safe cancellation.
- Retry budgets at the proper tier.
- Avoid calling every remaining dependency if the business flow has already deterministically failed.

Do not serialize parallel calls solely to save slots if doing so breaks latency SLOs; shape execution from the dependency graph and measured limits.

## 25. HTTP/2, gRPC, Streaming, and Long Polling

**HTTP/1.1:** connection pools and keep-alive indirectly bound some calls, though client-side queues still accumulate.

**HTTP/2/gRPC:** one connection multiplexes many concurrent streams. **One TCP connection is not one RPC permit.** Cap active RPC streams, server workers, flow control, and actual quotas.

**Streaming/WebSockets:** a stream can live minutes or hours. Sharing one semaphore with brief unary requests lets streams starve unary slots. Design **separate stream/connection quotas**, idle timeouts, bandwidth caps, and bounded buffers.

**Databases:** one HTTP request can execute multiple queries concurrently. HTTP concurrency caps do not bound DB queries if code spawns async tasks and fan-outs.

Place limits directly on **the actual resource being protected**.

## 26. Adaptive Concurrency: Adjusting from Feedback

**Static limits** are predictable, yet provider capacity shifts across loads, request mixes, regions, and deployments. **Adaptive concurrency** dynamically adjusts permits from throughput/latency/error feedback.

Concept:

~~~text
If latency is low and throughput rises steadily:
    increase permits slowly
If queues/latency/errors signal saturation:
    decrease permits faster
Always enforce min/max guardrails
Update only after sufficiently stable measurement windows
~~~

Methods such as AIMD or latency gradients are implementation options, not automatically optimal. Ensure your design:

- Distinguishes network jitter from backend saturation.
- Avoids heavy oscillation when many clients adjust together.
- Keeps min/max bounds and fallbacks when telemetry drops.
- Prevents tiny samples or single outlier requests from skewing adjustments.
- Exposes metrics for current limit, adjustment reason, reject rate, and provider tail latency.
- Enforces separate policies for critical operations/tenants.

Starting with **static limits and load tests** is simpler and easier to reason about. Adopt adaptive limits only when data shows clear value over added complexity.

## 27. Overload Responses: 429, 503, 202, and Retry-After

An API needs clear contracts when capacity runs out:

- **429 Too Many Requests:** client/tenant breached its quota or rate limit.
- **503 Service Unavailable:** server/downstream temporarily lacks capacity.
- **202 Accepted:** only when work is durably accepted into an async pipeline.
- **Retry-After:** provide reasonable delays when estimable; clients add jitter to avoid synchronized retries.

Example overload response:

~~~json
{
  "type": "https://errors.example.com/capacity",
  "title": "Temporarily unavailable",
  "status": 503,
  "code": "PAYMENT_CAPACITY_EXCEEDED",
  "retryable": true,
  "correlationId": "example-correlation-id"
}
~~~

The **`retryable`** flag is advisory. For payment side effects with unknown outcomes, clients must verify status/idempotency before retrying.

Failing fast can beat holding requests for 10 seconds until timeout, provided policies never drop work needing durable persistence and UX handles rejections gracefully.

## 28. Picking Initial Limits via Load Testing

A process:

1. Identify dependencies and concrete SLOs: throughput, p95/p99, error rates, queue age.
2. Measure baseline operation mixes including small/large requests and background traffic.
3. Step concurrency up, recording completed throughput and tail latency.
4. Locate where throughput nears saturation while latency spikes sharply.
5. Set limits with a safety margin below that saturation region.
6. Sum across `maxReplicas`, `maxSurge`, and co-located callers.
7. Size bounded waits and queues to fit deadlines.
8. Evaluate 429/503/retry business impacts.
9. Canary limits and re-measure when provider scaling or query patterns shift.

Hypothetical illustrative table:

| Concurrency | Completed throughput | p95 latency | Notes |
|---:|---:|---:|---|
| 20 | 160 ops/s | 110 ms | Spare capacity |
| 40 | 290 ops/s | 180 ms | Stable |
| 60 | 315 ops/s | 310 ms | Diminishing throughput gain, rising latency |
| 100 | 320 ops/s | 1,100 ms | Overloaded/queueing |

With a p95 target under 300 ms, a limit of 100 fails SLO. You might test around 40–50 and re-verify. **This table illustrates reasoning methodology**, not a benchmark or universal recommendation for Payment Services.

**Never treat average λ×W as an "exact limit"** without testing overload, bursts, p99, and workload mixes.

## 29. Essential Metrics

Measure directly at acquire/release points and downstream boundaries:

| Metric | Answers |
|---|---|
| **active/in-flight** | How many permits are currently held? |
| **configured/current limit** | What is the current ceiling? |
| **waiting callers** | How many tasks are waiting on permits? |
| **permit wait duration** | How long are waits at p50/p95/p99? |
| **rejection counter** | How many requests were rejected by limits? |
| **downstream latency** | Is the underlying resource fast or slow? |
| **retry attempts** | How severe is retry amplification? |
| **timeout/cancel counts** | How many tasks breached deadlines? |
| **queue depth and age** | How long and old is the backlog? |
| **provider CPU/DB locks/connections** | Are real resources saturating? |

Illustrative metric names:

~~~text
downstream_inflight{service="order",dependency="payment"} 32
downstream_limit{service="order",dependency="payment"} 40
downstream_rejections_total{service="order",dependency="payment"} 125
downstream_permit_wait_seconds_bucket{service="order",dependency="payment",le="0.05"} 930
downstream_retry_attempts_total{service="order",dependency="payment"} 24
~~~

These metric names **are not automatically present** in every stack. Export them cleanly with bounded labels; never put `userId`/`orderId`/`traceId` into Prometheus labels.

**Effective limiting can raise rejection counters during backend incidents while saving the whole system from collapse.** Track end-to-end SLOs and recovery rather than treating every 503 as a reason to disable limiters.

## 30. Diagnosing Bottlenecks by Symptom

| Symptom | Primary Suspect | Investigation Path |
|---|---|---|
| High Order CPU, fast Payment | Caller CPU bottleneck | Profile, scale caller, optimize CPU |
| High Payment p99, in-flight near cap | Downstream overload | Payment threads/DB locks, trim retries/traffic |
| Rising Hikari pending, active near max | DB connection exhaustion | Query/transaction duration, pool budget |
| Growing queue depth, low active workers | Consumer/worker scheduling issue | Partitions, pauses, permit leaks |
| Rising rejects while backend sits idle | Overly tight gate or hotspot | Scope, traffic mix, min/max, load tests |
| Rising retries while backend returns 503 | Retry storm | Budgets, backoff, `Retry-After` policy |
| RAM climbs steadily with bursts | Unbounded queues/task creation | Queue caps, cancellation, admission |
| Low caller CPU, high latency | I/O/downstream waits | Traces, connection pools, networks |
| One tenant seizes all slots | Noisy neighbor | Quotas, fairness, priority classes |

Never act on a single metric alone. **Scale where the bottleneck resides**, rather than scaling callers that hammer an already saturated dependency.

## 31. Overload Testing and Failure Injection

| Scenario | Expected Behavior |
|---|---|
| 100 concurrent calls with cap 40 | At most 40 active calls at the gate |
| Payment slows 10x | In-flight stays ≤ cap; clear waits/rejections |
| Payment throws exceptions | Permits release exactly once |
| Requests canceled/timed out | No zombie permits/tasks leaked indefinitely |
| Async HTTP futures still running | Permits stay held until futures complete |
| Max 3 retries | Every attempt goes through admission within total budget |
| HPA scales 3 to 20 Pods | Provider/global caps protect downstream |
| Queue full | Fails fast; memory remains bounded |
| Backlog age exceeds SLA | Expired jobs handled per policy |
| Tenant A sends large burst | Tenant B keeps capacity per fairness policy |
| Payment outage | Order still serves independent routes |
| Kafka rebalances/redeliveries | Idempotent handlers prevent duplicate side effects |
| DB out of connections | Bounded timeouts, admission control, alerts |
| Adaptive metrics lost | Clear fallback/min-max bounds applied |
| Long streaming load test | Does not starve unary-call budgets |
| Rolling `maxSurge` adds Pods temporarily | Total concurrency stays within policy |

Test both **open-loop traffic** (arrivals independent of responses) and **closed-loop traffic** (clients wait for responses before sending again). Closed-loop generators slow down automatically when backends stall, hiding how real external arrivals behave.

Test in authorized environments with safe caps; never overload production partners against SLAs.

## 32. Safe Rollout Roadmap

1. **Measure first:** instrument active calls, latency, and per-dependency throughput.
2. **Define budgets:** derive from load tests, max replicas, and other callers.
3. **Add minimal bulkheads:** per critical dependency, with deadlines and fail-fast.
4. **Add bounded waits/queues if needed:** with max wait, max capacity, and cancellation.
5. **Coordinate retries/circuit breakers:** avoid retry storms, keep idempotency.
6. **Protect providers:** enforce admission near backends and connection budgets.
7. **Canary:** deploy limits to a subset of replicas/traffic.
8. **Monitor end-to-end:** p95/p99, accepted/rejected, queue age, error budgets, DB saturation.
9. **Iterate/review:** re-check budgets whenever traffic mixes or HPA `maxReplicas` change.
10. **Post-incident reviews:** distinguish outages prevented from unnecessary rejections.

Never allow an unpermissioned, unaudited feature flag to **disable all limits**; doing so during an incident can worsen collapse.

## 33. Anti-Patterns to Avoid

**1. Enlarging thread pools to fix every timeout.** Can multiply calls hitting a failing dependency.

**2. Rate limits alone.** When dependencies slow down, concurrency can still spike dangerously.

**3. Capping 100 per Pod without counting HPA.** 30 Pods can open 3,000 calls.

**4. Unbounded queues.** Trades overload for OOMs and prolonged timeouts.

**5. Retrying immediately on 503.** Triggers retry storms and amplifies outages.

**6. Holding DB transactions during slow external HTTP calls.** Ties up connections and locks far too long.

**7. Blocking semaphore waits on event loops.** Stalls reactive connections across the server.

**8. Releasing permits upon queueing async calls.** Eliminates real in-flight bounding.

**9. Failing to release permits on exceptions/cancellations.** Leaks permits until all requests fail.

**10. Sharing one bulkhead across all dependencies.** One slow service locks out unrelated features.

**11. Mixing long streams with unary calls.** Streams monopolize slots.

**12. Watching only caller CPU.** Downstream DB/Payment may already be saturated.

**13. Treating HPA as downstream protection.** Scaling callers never heals a saturated backend.

**14. Returning 202 for jobs held only in RAM.** Pod crashes drop accepted work.

**15. Guessing permit counts without re-measuring.** Traffic mixes and backend capacities evolve.

## 34. Pre-Deployment Checklist

1. Which dependency is protected: Payment, Inventory, DB, broker, or external API?
2. Did load testing establish throughput/latency saturation points?
3. Do limits apply **per request**, **per Pod**, **per client**, or **cluster-wide**?
4. Do budgets include **`maxReplicas`, `maxSurge`, and other callers**?
5. Are bulkheads separated by genuinely independent failure domains?
6. When permits exhaust, does the API reject, bounded-wait, queue, or degrade?
7. Do max wait and queue age fit inside request deadlines?
8. Do retries enforce idempotency, backoff+jitter, and total budgets?
9. Do async calls release permits properly on terminal/cancel signals?
10. Do event loops avoid blocking waits?
11. Do DB pools and HTTP connection/stream limits align with concurrency budgets?
12. Are fairness/priorities defined when tenants or workload classes compete?
13. Do streaming/long jobs have isolated budgets?
14. Do metrics track active, limit, wait, reject, queue, and provider saturation?
15. Tested slow dependencies, timeouts, crashes, broker redeliveries, and HPA scaling?
16. Can policies be canaried/rolled back with post-release error monitoring?

## 35. Combined Scenario: Order HPA Scales 4x While Payment Slows

Suppose:

- Order scales from 4 to 16 Pods.
- Payment throughput drops due to a slow database query.
- Clients keep sending 800 checkout requests/s.
- Each Order Pod holds a local semaphore of 20; Order's combined limit becomes **16 × 20 = 320** calls.
- Payment can currently handle at most 100 concurrent calls safely.

With only local semaphores of 20, **320 still exceeds 100**. Coordinated Payment-side admission/budgets are required, and Order must gracefully handle 503/429/deadlines.

A protective architecture:

~~~text
Clients (rate quotas + retry budgets)
          |
          v
Gateway (request admission)
          |
          v
Order (16 Pods)
  - deadline 2s
  - per dependency bulkheads
  - idempotency for payment
  - bounded wait and no retry storm
          |
          v
Payment Service
  - provider-side concurrency cap
  - fair queue/priority for operations
  - reject 503 when full
  - DB connection and transaction budgets
          |
          v
Payment DB / External provider
~~~

During the incident:

1. Gateway/Order stop forwarding unlimited attempts.
2. Payment keeps active in-flight calls below its live protective ceiling.
3. Excess requests fail fast or transition to async workflows where contracts allow.
4. Order continues serving routes independent of Payment.
5. Metrics explain why Payment rejected calls and prove latency/OOM containment.
6. As Payment recovers, limiters/queues admit load steadily without synchronized retry spikes.
7. The team investigates query plans, pool sizes, traffic patterns, and capacity budgets instead of blindly "scaling all replicas."

**The ultimate objective is preserving useful throughput and minimizing incident blast radius**, not eliminating every rejection while a dependency is past capacity.

## 36. Conclusion

**Concurrency limiting is a tool for managing capacity and blast radius across the microservices call chain.** It works only when combined with:

- **Quantification:** throughput, latency, in-flight load, SLOs, and dependency saturation.
- **Admission control:** appropriately scoped bulkheads/permits summed across replicas and callers.
- **Backpressure:** bounded queues, fail-fast rejections, deadlines, and clean cancellations.
- **Failure management:** timeouts, retry budgets, circuit breakers, and idempotency.
- **Operations:** metrics, load tests, canaries, capacity reviews, and recovery policies.

**Self-check question:** *If Order scales fourfold while Payment slows threefold, how high can total in-flight calls climb, who stops them before the database runs out of connections, what response do rejected requests receive, and how do you keep retries from worsening overload?*

A system that answers these with **quantitative bounds, clear policies, observability, and realistic testing** has far stronger control over cascading overload risks.

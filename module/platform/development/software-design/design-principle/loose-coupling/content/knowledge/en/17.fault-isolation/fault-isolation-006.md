# Using Circuit Breakers and Bulkheads at the Right Fault Scope

## Objectives

In distributed systems, a service may depend on multiple external services or resources. When one dependency responds slowly, fails repeatedly, or exhausts resources, the incident can spread to its callers. Long-waiting requests tie up threads, connections, and memory; queues grow; even healthy features can stop serving.

Circuit breakers and bulkheads are two fault-isolation mechanisms often used together, yet they solve two distinct problems:

- **Circuit breakers** stop sending new calls to a dependency showing signs of unhealthiness for a period of time, then allow controlled probing for recovery.
- **Bulkheads** limit the resources a group of tasks or a dependency may consume, so one slow group cannot exhaust capacity needed by other groups.

Choosing the right scope is critical. A circuit breaker scoped too broadly can block operations that are still healthy. A bulkhead shared across every dependency may fail to stop fault propagation. Conversely, creating too many fine-grained breakers or pools increases complexity, causes unnecessary request rejections, and complicates operations.

This lesson helps you define fault boundaries, choose breaker and bulkhead scopes, tune thresholds, design fallbacks, combine timeouts and retries, and test isolation capability.

After this lesson, you will be able to:

- Explain the difference between a circuit breaker and a bulkhead.
- Identify how slow failures, continuous errors, and resource exhaustion propagate across components.
- Select isolation scopes by dependency, operation, tenant, or resource group.
- Understand circuit breaker states and how to choose transition thresholds.
- Design bulkheads using concurrency limits, pools, and bounded queues.
- Combine timeouts, retries, fallbacks, and load limits without amplifying errors.
- Test state transitions, recovery, and independence across request groups.

## 1. Why Fault Isolation Is Needed

Suppose the Checkout service synchronously calls three dependencies: Pricing, Inventory, and Payment. Inventory starts responding slowly. Checkout requests hold threads while waiting on Inventory. Checkout's thread pool gradually exhausts; requests reading order history also run out of threads, even though that feature does not need Inventory.

An incident in one dependency has impacted another feature through shared resources.

~~~mermaid
flowchart LR
    U[Client requests] --> C[Checkout service]
    C --> I[Inventory service]
    C --> P[Payment service]
    C --> O[Order query]
    I -->|slow responses| C
    C -->|threads occupied| X[Shared worker pool exhausted]
    X --> O
~~~

Distinguish the failure shapes:

- **Fast failure:** dependency returns an error immediately, such as a rejection or HTTP 5xx.
- **Slow failure:** dependency fails to reply within expected time, causing callers to hold resources.
- **Connection loss:** DNS, socket, TLS, or network path fails.
- **Resource exhaustion:** connection pools, threads, queues, or service limits are fully consumed.
- **Partial failure:** some requests or operations fail while others continue working.

Circuit breakers and bulkheads complement each other. Breakers curb calls to a troubled dependency; bulkheads cap how much work can be impacted simultaneously. Both require timeouts and explicit error-handling policies.

## 2. Circuit Breakers Prevent Repeated Calls to Unhealthy Dependencies

A circuit breaker tracks call outcomes to a dependency or operation group. When error rates or latencies cross a threshold within an observation window, the breaker opens and rejects new calls for a period of time.

This pattern typically has three states:

~~~mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: failure threshold reached
    Open --> HalfOpen: wait duration elapsed
    HalfOpen --> Closed: probe succeeds
    HalfOpen --> Open: probe fails
~~~

- **Closed:** calls flow to the dependency; the breaker records outcomes and latency.
- **Open:** new calls are blocked immediately, avoiding further overload on the dependency.
- **Half-open:** after a wait period, the breaker allows a small number of probe calls to evaluate recovery.

If probes succeed per policy, the breaker returns to Closed. If probes fail, the breaker returns to Open and starts a new wait window.

A circuit breaker does not fix the dependency and does not guarantee request success. It protects callers from repeatedly waiting on an unresponsive dependency while giving the dependency breathing room to recover.

## 3. Selecting Signals and Thresholds to Trip the Circuit Breaker

A breaker must distinguish errors reflecting dependency health from normal business outcomes.

Common signals:

- Failure rate within a time or call window.
- Consecutive error count.
- Rate of calls exceeding a latency threshold.
- Minimum call volume before evaluating rates.
- Timeouts or connection errors.

Not every exception should count as a dependency failure. For example:

- Validation errors caused by bad input generally do not reflect external service health.
- HTTP 400 may indicate a caller request error.
- HTTP 429 may indicate rate limiting; handle per quota and `retry-after` policy.
- HTTP 5xx or timeouts are typically signals of dependency trouble.
- Business outcomes like insufficient stock are valid communication responses, even though the use case was declined.

If a breaker counts business errors, it can trip even when the dependency is healthy. If it counts only exceptions while ignoring timeouts or slow responses, it can miss problems exhausting caller resources.

Illustrative configuration example:

~~~yaml
circuitBreaker:
  failureRateThreshold: 50
  slowCallRateThreshold: 60
  slowCallDuration: 800ms
  minimumNumberOfCalls: 20
  slidingWindow: 30s
  openStateDuration: 10s
  halfOpenPermittedCalls: 3
~~~

These numbers are illustrative only, not universal defaults. Choose values based on normal latency, traffic volume, SLOs, operation criticality, and dependency recovery characteristics.

### 3.1. Observation Windows and Minimum Samples

Under low traffic, a single error can produce a 100% failure rate. Breakers need a minimum sample size before evaluating rates, or an appropriate consecutive-failure policy.

A window that is too short may react to transient blips. A window that is too long may detect incidents slowly. Choose time-based or count-based sliding windows depending on the library and traffic profile.

### 3.2. Fast Errors and Slow Calls

A dependency might not return errors at all and simply respond slowly. Callers are still hurt because threads and connections stay held. Tracking slow-call rates enables the breaker to catch this condition.

The slow-call threshold must align with timeouts and SLOs. If the caller's timeout is 1 second, setting a slow-call threshold at 5 seconds will not protect caller resources in time.

## 4. Choosing the Right Circuit Breaker Scope

A breaker can wrap a dependency, an endpoint, or a group of operations sharing failure characteristics. Scope must balance isolation against having enough call volume to observe health accurately.

For example, a service uses two APIs from the same provider:

- A status lookup API with low latency and high traffic.
- A transaction creation API with higher latency, separate quotas, and side effects.

If both share one breaker, failures in transaction creation can open the breaker and block healthy status lookups. Separate breakers per operation group may be warranted when characteristics and failure impact differ.

Consider:

1. Do the operations share the same endpoint or dependency failure domain?
2. Do they share the same SLO, timeout, and retry policy?
3. Could failures in one operation block other operations unnecessarily?
4. Does each group have enough traffic to evaluate health independently?
5. Will separate breakers create too many states and operational complexity?

Avoid creating per-user or per-request-key breakers when cardinality can grow unbounded. That creates high state cardinality, complicates monitoring, and leaves individual breakers with too few samples. A suitable scope is usually a dependency or operation group sharing a failure mode.

### 4.1. Breakers Typically Hold Per-Instance Local State

In many deployments, each service instance maintains its own breaker. When one instance opens its breaker, other instances may remain Closed and keep calling the dependency.

This is not necessarily wrong: each instance protects its own resources. However, during a widespread dependency outage, aggregate calls from many instances can still be substantial. Combine local breakers with concurrency limits, rate limiting, retry budgets, and dependency-side protections.

Do not assume a local breaker acts as a system-wide kill switch. If global coordination is needed, weigh the added latency, consistency trade-offs, and risk of introducing a central point of failure.

## 5. Bulkheads Isolate Resources Across Workload Groups

Bulkheads borrow their idea from watertight compartments on a ship: flooding one compartment does not sink the whole vessel. In software, bulkheads partition resources so one dependency or request group cannot consume all processing capacity.

Common implementations:

- **Dedicated thread pools:** a group of tasks gets its own worker pool.
- **Dedicated connection pools:** a dependency receives its own connection limit.
- **Semaphores:** cap concurrent calls to a dependency.
- **Bounded queues:** prevent queues from growing infinitely when consumers fall behind.
- **Per-tenant or priority quotas:** stop one tenant or request group from exhausting shared resources.

For example, Checkout enforces separate bounds:

~~~mermaid
flowchart TD
    R[Checkout requests] --> D[Dispatch]
    D -->|inventory calls| I[Inventory bulkhead]
    D -->|payment calls| P[Payment bulkhead]
    D -->|pricing calls| C[Pricing bulkhead]
    I --> IT[Limited inventory workers]
    P --> PT[Limited payment workers]
    C --> CT[Limited pricing workers]
~~~

If Inventory slows down and saturates its own worker pool, Payment and Pricing retain their processing capacity. Bulkheads do not speed up Inventory; they cap the blast radius of its failure.

## 6. Sizing Bulkheads by Capacity and SLO

Concurrency limits that are too high fail to protect the dependency or caller. Limits that are too low reject requests even when capacity remains.

When sizing, inspect:

- Average and peak traffic.
- Processing time under normal and heavy load.
- How many connections or threads the dependency can sustain.
- Caller SLOs and maximum acceptable wait time.
- Total instance resources: CPU, memory, threads, and connections.
- Number of instances in the fleet and total aggregate concurrency they generate.
- Ratio of priority requests to deferrable requests.

An initial estimate can use Little's Law:

\[
L = \lambda W
\]

Where:

- \(L\) is the average number of requests in the system.
- \(\lambda\) is average throughput (requests per second).
- \(W\) is average processing time in seconds.

For example, a dependency receiving 40 requests/second with an average latency of 0.2 seconds has roughly 8 concurrent requests on average. That is only an average; capacity planning must account for bursts, latency distributions, headroom, and downstream limits.

Do not treat averages as hard limits. Measure latency percentiles, queue depth, concurrency, and rejection rates under realistic conditions. Set limits so the system degrades cleanly when load exceeds capacity.

## 7. Queues Need Bounds and Full-Queue Policies

A pool with bounded workers but an unbounded queue can still accumulate thousands of waiting requests. Those requests tie up memory and may expire before ever executing.

Queues need bounds and explicit full behavior:

- Fail fast with an overload error retryable per guidance.
- Return a degraded result if business rules permit.
- Push work into a durable queue if asynchronous processing is valid.
- Prioritize critical requests and shed droppable work per policy.
- Use deadlines to discard requests that lost value before starting execution.

Never let a request wait in a queue longer than the caller's deadline. Once the caller has timed out, continuing to process obsolete work wastes resources and can create unwanted side effects.

Queue bounds, concurrency limits, and timeouts must be designed together.

## 8. Bulkheads by Dependency, Tenant, and Priority

Bulkhead scope should mirror failure domains or resource fairness goals.

### 8.1. By Dependency

Each dependency gets its own pool or semaphore. This is common when an external service can slow down or fail independently of others.

For example, the Payment pool does not share workers with the Recommendation pool. A Recommendation outage never consumes Payment resources.

### 8.2. By Tenant

In multi-tenant systems, one tenant with a traffic spike can monopolize resources. Use per-tenant quotas or semaphores combined with global limits to avoid creating too many pools.

You do not need a physical thread pool per tenant. Use admission control, token buckets, or keyed quotas inside a shared scheduler.

### 8.3. By Priority

Critical requests may require protected reserved capacity. For example, order confirmation commands carry higher priority than background report generation.

Priority classification must be transparent and fair. If every request is tagged high priority, the mechanism stops working. Cap total resources and enforce anti-starvation policies for lower-priority groups.

## 9. Combining Circuit Breakers and Bulkheads

The two mechanisms provide two different layers of protection:

| Mechanism | Primary question | Action |
|---|---|---|
| Circuit breaker | Is the dependency unhealthy enough to pause calling temporarily? | Open circuit and fail fast |
| Bulkhead | How much resource may this call group consume? | Cap concurrency, pool, or queue |
| Timeout | How long may a single call wait? | Cancel or stop waiting when deadline expires |
| Retry | Should a transient error be re-attempted? | Retry within bounds and with backoff |
| Rate limiter | Is request arrival rate exceeding quota? | Regulate input rate |

A call pipeline can be ordered conceptually as:

~~~mermaid
flowchart TD
    A[Incoming request] --> D[Deadline and timeout]
    D --> B[Circuit breaker]
    B -->|open| F[Fail fast or fallback]
    B -->|closed or probe allowed| H[Bulkhead admission]
    H -->|capacity available| C[Call dependency]
    H -->|capacity full| R[Reject or degrade]
    C --> S[Record result]
~~~

Actual ordering depends on library semantics and goals. For instance, if the bulkhead sits outside the breaker, a request might briefly acquire a bulkhead slot even while the breaker fast-fails. If the breaker sits outside the bulkhead, blocked calls avoid consuming bulkhead slots. Understand your library's semantics and measure impact.

With retries, individual attempts should not hold a concurrency slot during backoff waits. Release resources between attempts when the architecture permits, while bounding total duration across the entire operation.

## 10. Timeouts and Retries Must Have Budgets

A circuit breaker does not replace timeouts. If calls can hang indefinitely, callers still hold resources before the breaker gathers enough samples to open.

Timeouts must fit the end-to-end deadline. For example, if a request has a 2-second overall deadline, you cannot let sequential dependencies each wait 2 seconds. Allocate budgets per step, including internal processing and safety margin.

Retries can amplify load when a dependency is overloaded. If every request retries 3 times, traffic hitting the dependency multiplies precisely when it is weakest.

Principles:

- Retry only errors classified as transient.
- Cap retry count and total duration.
- Use exponential backoff and jitter so clients do not retry in lockstep.
- Enforce a retry budget per request or per dependency.
- Do not retry when the circuit is already open.
- Avoid nested retries across layers unless total attempts are bounded.
- Retry only idempotent operations or those carrying proper idempotency keys.

A payment operation that timed out may already have been processed by the provider. Never assume timeout equals non-execution.

## 11. Fallbacks Must Stay Faithful to Business Semantics

When a circuit opens or a bulkhead runs out of capacity, callers need an intentional response. Fallback does not always mean returning default data.

Options include:

- Return cached data with clear age if the business permits stale data.
- Display temporary status or ask the user to retry later.
- Omit a non-essential auxiliary feature.
- Enqueue work in a durable queue for later processing.
- Reject early if an exact current result is mandatory.
- Use an approved alternate provider with equivalent semantics.

For example, if Recommendation fails, the product page can show popular items or omit the recommendations block. But if Payment fails, you cannot return "paid" merely to preserve UX.

Fallbacks must clearly state:

- How stale can data be?
- Will the action run later or was it rejected?
- May the user safely retry?
- Is an idempotency key required to avoid duplicate actions?
- Does the consumer know the result is degraded?

Semantically wrong fallbacks can introduce silent data corruption worse than the original timeout.

## 12. Choosing Isolation Scope by Business Impact

Not every dependency requires the same level of protection. Classify by failure consequence:

| Dependency or feature | Failure impact | Appropriate protection scope |
|---|---|---|
| Recommendation | Missing suggestions; purchase flow can continue | Dedicated pool, breaker, and omit fallback |
| Payment authorization | Cannot safely confirm payment | Dedicated pool, breaker, timeout; fail closed |
| Inventory reservation | Cannot guarantee stock is held | Dedicated pool; never pretend stock exists |
| Audit logging | May affect compliance requirements | Explicit durability policy; never silently drop |
| Analytics export | Can tolerate delayed processing | Durable queue, bounded workers, budgeted retries |

Decisions must rest on business requirements, not technical convenience alone. For instance, audit logging may run asynchronously in some systems, whereas in others it must participate in the same transaction or carry durable persistence guarantees.

Distinguish essential dependencies from auxiliary ones. Never apply the same fallback across both.

## 13. Monitoring State and Avoiding Surprising Circuit Trips

Breakers and bulkheads must be observable so operations teams see what the system is isolating.

Useful metrics:

- Count of breakers in Closed, Open, and Half-open states.
- State transition counts and time spent in Open state.
- Requests fast-failed due to open breakers.
- Failure rates and slow-call rates.
- Used bulkhead slots versus maximum capacity.
- Queue depth, wait times, and rejected requests.
- Timeout, retry, and fallback counts.
- Success rate after circuit recovery.

Logs should include dependency, operation, breaker state, error type, and correlation ID. Avoid logging every single blocked request when a breaker is open; aggregate metrics and log state transitions to cut noise.

Alerts should distinguish brief circuit openings from prolonged outages. An open breaker can mean the protective mechanism is working as intended; what matters is SLO impact and whether the dependency is recovering.

## 14. Testing Circuit Breakers and Bulkheads

Isolation mechanisms must be tested under controlled timing, concurrency, and faults.

### 14.1. Testing Circuit Breaker States

- When dependency calls succeed, the breaker remains Closed.
- When error or slow-call thresholds are met, the breaker transitions to Open.
- While Open, new calls fail fast without invoking the dependency.
- After wait duration, Half-open allows only the configured number of probes.
- Successful probes return the breaker to Closed.
- Failed probes return the breaker to Open.
- Business errors are classified properly and do not trip the breaker erroneously.

Avoid long sleeps in unit tests when libraries support fake clocks or controllable schedulers. Virtual time keeps tests fast and deterministic.

### 14.2. Testing Bulkheads

- When concurrency is below the limit, calls are admitted.
- At the limit, new calls are rejected or queued per policy.
- When a call completes, its slot is released.
- Errors and timeouts still release slots.
- One congested dependency does not exhaust another dependency's pool.
- Queues stay bounded and expired-deadline requests stop consuming resources.

### 14.3. Integration Testing and Controlled Chaos

In integration or staging tests, simulate slow dependencies, connection failures, 5xx spikes, and recovery. Observe whether:

- Error rates stay confined to the affected group.
- Independent features keep serving.
- Fallbacks preserve proper semantics.
- Once the dependency recovers, probes return the breaker to Closed.
- Retries avoid excessive load amplification.
- Queues and pools return to baseline levels.

Do not check merely that a breaker changes state. The real goal is proving incidents stay localized and the system recovers in a controlled way.

## 15. Common Mistakes

**Using one global breaker for all dependencies.** One failing dependency can block unrelated healthy features. Scope by failure domain and operation group with similar profiles.

**Creating per-user or per-request breakers.** State fragments, samples run too low, and management breaks down. Pick scopes with sufficient traffic and controlled cardinality.

**Relying solely on error rates while ignoring slow calls.** Dependencies can tie up resources without returning errors. Track slow calls and set timeouts.

**Using a bulkhead with an unbounded queue.** Workers are capped, yet memory can still exhaust as waiting requests pile up. Bound queues and enforce deadlines.

**Sharing one pool across all dependencies.** One failing dependency still starves others. Split pools or semaphores by failure group.

**Retrying too aggressively or across multiple layers.** Load spikes when the dependency is weakest. Use retry budgets, backoff, jitter, and idempotency.

**Fake-success fallbacks.** Returning results misaligned with business truth causes data corruption. Fall back only via contract-approved options.

**Tripping breakers on normal business rejections.** Classify errors and valid rejections properly so circuits do not open erroneously.

**Skipping recovery tests.** A breaker may open cleanly yet never close due to misconfigured probes or settings. Test Open, Half-open, and Closed transitions.

**Picking limits by guesswork.** Capacity must come from measurements, SLOs, and fleet-wide totals. Observe and tune with evidence.

## 16. Process for Designing Circuit Breaker and Bulkhead Scope

When a dependency can propagate faults, follow these steps:

1. **Identify the dependency and failure mode:** fast errors, slowness, timeouts, connection exhaustion, or rate limits?
2. **Determine impact scope:** which requests, features, and resources are shared?
3. **Classify operations:** reads, writes, idempotent, critical, or degradable?
4. **Pick breaker scope:** per dependency or operation group with shared failure mode and enough traffic.
5. **Define counted failures:** timeouts, connection errors, 5xx, slow calls; exclude appropriate business errors.
6. **Choose windows and thresholds:** minimum calls, failure rate, slow-call threshold, and Open duration based on SLOs.
7. **Design bulkheads:** separate pools, semaphores, connections, or queues; define limits and full behavior.
8. **Set timeouts and retry budgets:** ensure total duration fits caller deadlines.
9. **Design fallbacks:** use only when semantically valid and observable as degraded.
10. **Test failure and recovery:** simulate slowness, sustained errors, high concurrency, and recovery.
11. **Monitor production:** track breaker states, queues, concurrency, fallbacks, and SLO impact.

Illustrative decision table:

| Scenario | Circuit breaker | Bulkhead | Fallback |
|---|---|---|---|
| Slow Recommendation | Track slow calls, open past threshold | Dedicated pool, concurrency limit | Omit suggestions section or use valid cache |
| Payment 5xx errors | Breaker per payment operation | Dedicated pool/connections | Fail closed, prompt user to retry |
| Inventory out of connections | Breaker per dependency | Cap connections and workers | Never confirm stock held without verification |
| Analytics backlog | Breaker if publisher/dependency fails persistently | Bounded workers and queue | Defer processing via durable queue |

## Conclusion

Circuit breakers and bulkheads are complementary mechanisms for localizing incidents. Circuit breakers pause calls to an unhealthy dependency; bulkheads bound resources so one workload cannot exhaust another workload's capacity. Effectiveness depends on choosing the right failure domains, classifying errors, setting SLO-driven timeouts and limits, and designing semantically honest fallbacks. Test both failures and recovery and monitor states in production. The goal is to constrain the blast radius so independent features keep operating when one dependency fails.

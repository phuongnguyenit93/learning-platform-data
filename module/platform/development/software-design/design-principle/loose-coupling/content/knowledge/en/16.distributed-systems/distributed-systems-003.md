# Coupling from Long Synchronous Call Chains and Latency Requirements

This lesson belongs to module `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`, in the **Distributed Systems** chapter. The module teaches how to design loosely coupled components to reduce ripple effects when implementations change, while maintaining clear collaboration contracts. Learners identify tight coupling, apply encapsulation, Dependency Inversion, dependency injection, and boundary testing to improve maintainability. This lesson analyzes how a long synchronous call chain creates temporal, availability, and latency coupling, and presents how to define latency budgets and choose appropriate collaboration mechanisms.

## 1. What Is a Long Synchronous Call Chain?

In a distributed system, a request often traverses multiple services before returning a result to the user. For example, when a customer confirms an order, the API may call profile, pricing, inventory, payment, and shipping services. If each step calls the next service synchronously and waits for a response, the steps form a call chain on the request's processing path.

```mermaid
flowchart LR
    U[Client] --> A[Order API]
    A --> B[Customer Service]
    B --> C[Pricing Service]
    C --> D[Inventory Service]
    D --> E[Payment Service]
    E --> F[Shipping Service]
    F --> U
```

In this model, the caller completes only when mandatory calls have returned results. Each service can be deployed independently, yet the business flow still depends on the response times and operational health of all services along the call path.

A long chain increases two forms of coupling:

- **Temporal coupling:** upstream components must wait for downstream components to finish or time out.
- **Availability coupling:** if a mandatory dependency does not respond, the end-to-end request can fail even when the remaining components are healthy.

Therefore, deployment independence does not automatically mean operational independence. Synchronous call contracts also include latency, timeouts, errors, retries, and availability at call time.

## 2. Why Does Latency Accumulate Along the Call Path?

When calls are made sequentially, each step's waiting time typically adds to the total completion time. For a chain of \(n\) dependencies, it can be estimated as:

\[
T_{total} = T_{local} + \sum_{i=1}^{n}(T_{network,i} + T_{service,i})
\]

Where:

- \(T_{local}\) is the processing time of the orchestrating service.
- \(T_{network,i}\) is the network transmission and wait time to the \(i\)-th dependency.
- \(T_{service,i}\) is the time that dependency takes to process and produce a response.

Suppose an API has four sequential calls, each taking an average of 80 ms of processing and 20 ms of network time. Waiting on the four dependencies alone is around 400 ms; local processing, serialization, queueing, and other steps push total latency higher.

This is only addition for a single sequential call path. In reality, there are also queueing, contention, garbage collection, retries, connection pools, and load fluctuations. Therefore, you should not simply measure the average processing time of each service and add them up to predict the exact end-to-end p95 or p99.

## 3. The Critical Path Determines Response Time

A request may call multiple dependencies across sequential and parallel branches. The critical path is the longest chain of work that must complete before the response can be returned.

```mermaid
flowchart TD
    A[Order API] --> B[Validate order]
    B --> C[Load customer]
    B --> D[Check inventory]
    C --> E[Calculate final price]
    D --> E
    E --> F[Authorize payment]
    F --> G[Return response]
```

In this example, loading the customer profile and checking inventory can run in parallel if they are independent. However, price calculation needs both results, so the critical path goes through whichever branch finishes slower. Payment remains a sequential step after price calculation.

With two independent tasks running in parallel, ideal wait time is close to that of the slower task:

\[
T_{parallel} \approx \max(T_A, T_B) + T_{join}
\]

This can reduce latency compared to \(T_A + T_B\), but only when the two tasks are truly independent, resources are sufficient for concurrent execution, and the system can aggregate results safely. Calling too many dependencies in parallel can trigger burst loads and queueing downstream.

## 4. Average Latency Does Not Fully Describe the Experience

Response times follow a distribution, not a fixed number. A service may answer most requests in 30 ms yet occasionally take 2 seconds due to queueing, cache misses, lock contention, or slow downstream calls.

Commonly used percentiles:

- **p50:** half of requests finish faster than or equal to this value.
- **p95:** 95% of requests finish faster than or equal to this value.
- **p99:** 99% of requests finish faster than or equal to this value.

In a multi-dependency chain, each component's tail latency can worsen end-to-end tail latency. If a response needs all dependencies, just one slow dependency on a specific request can delay the entire request.

For example, if five independent dependencies each have 99% of requests faster than their individual threshold, the probability that all five simultaneously fall within that 99% is roughly \(0.99^5 \approx 95.1\%\). This is a simple illustration assuming independence and identical distributions; it shows how composing multiple dependencies lowers the share of requests meeting an end-to-end threshold. In real systems, latencies across services can also be correlated due to shared load or shared infrastructure.

Hence, monitor p50, p95, p99, and the latency distribution of both end-to-end requests and each hop. A healthy average can conceal slow requests that users clearly notice.

## 5. Synchronous Call Chains Create Availability Coupling

If a request succeeds only when all mandatory dependencies work together, end-to-end availability can be lower than the availability of individual services.

With sequential dependencies, assuming each component is independent and must operate for the request to succeed:

\[
A_{end-to-end} \approx \prod_{i=1}^{n} A_i
\]

For instance, with three dependencies having availabilities of 99.9%, 99.95%, and 99.9%, the ideal availability of the chain is lower than each individual value. The formula is only an approximation; in practice you must also account for network failures, retries, caching, fallbacks, failure correlations, and alternative processing paths.

The architectural takeaway: when a caller must wait on a dependency, the caller is affected by that dependency's availability. If a dependency only supplies optional information, turning it into a mandatory synchronous call can degrade the availability of the entire flow.

## 6. Latency Budgets and Deadlines

A latency budget is the maximum time allocated to each step so that the overall request meets its response target. If an API has a p95 target under 500 ms, you cannot let each dependency use a 500 ms timeout and expect the end-to-end request to stay under 500 ms.

An illustrative allocation:

| Component | Budget |
| --- | ---: |
| Gateway and local processing | 70 ms |
| Customer lookup | 80 ms |
| Pricing | 90 ms |
| Inventory | 100 ms |
| Payment authorization | 120 ms |
| Serialization/network reserve | 40 ms |
| **Total** | **500 ms** |

This is an example design budget, not a default distribution. Each service needs to measure actual latency and allocate according to the critical path, criticality, and optimization headroom.

A **deadline** is the final point in time until which the entire operation is still allowed to continue. When a request's deadline is 500 ms and 350 ms have elapsed, downstream only has about 150 ms left, minus the time needed for processing and returning the response. Deadline propagation informs downstream services how much time remains for the request.

Timeouts and deadlines are related but distinct:

- A timeout limits the wait duration for a specific operation.
- A deadline limits the completion point in time for the entire flow or request.

If every hop sets an independent timeout without checking elapsed time, total waiting time can far exceed the caller's target.

## 7. Propagating Deadlines and Cancellation Across Services

A request should carry a deadline or remaining budget. Each service computes the remaining budget before calling the next dependency and does not create a timeout longer than the overall deadline.

TypeScript example illustrating remaining-time calculation:

```ts
class DeadlineExceededError extends Error {}

function remainingMs(deadlineAt: number, now = Date.now()): number {
  const remaining = deadlineAt - now;
  if (remaining <= 0) {
    throw new DeadlineExceededError("Request deadline exceeded");
  }
  return remaining;
}

async function callWithBudget<T>(
  deadlineAt: number,
  operation: (signal: AbortSignal) => Promise<T>,
): Promise<T> {
  const budget = remainingMs(deadlineAt);
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), budget);

  try {
    return await operation(controller.signal);
  } finally {
    clearTimeout(timer);
  }
}
```

This example illustrates creating a local timeout from the remaining deadline. In production, use an appropriate clock, handle `AbortError`, ensure HTTP/database clients actually respect `AbortSignal`, and avoid letting local timers extend the overall deadline. Across process boundaries, deadlines should be propagated via metadata/headers in an agreed format.

Cancellation matters because the caller may have timed out or the user may have canceled the operation. If a service continues performing expensive work after the caller no longer needs the result, the system wastes resources and may cause unwanted side effects. However, canceling a request does not automatically undo a committed side effect; the business requires separate semantics for cancellation and compensation.

## 8. Why Long Timeouts Can Spread Failures

When a downstream service slows down, upstream requests hold connections, threads, coroutines, memory, or connection pool slots longer. If load keeps arriving, queued requests accumulate. This can exhaust resources and slow down other services as well.

A failure cascade often unfolds as follows:

1. Service B slows down due to an overloaded database or queue.
2. Service A calls B synchronously and keeps requests open.
3. Concurrent requests in A rise, consuming connections and workers.
4. A slows down even for requests that do not need B.
5. Gateways or clients time out and retry, generating extra load.
6. The incident spreads to other components in the chain.

Too-long timeouts hold resources too long; too-short timeouts can abort valid operations. Choose timeouts based on latency budgets, actual distributions, and operation semantics. Timeouts should be intentional at each boundary rather than an arbitrary global value.

## 9. Retries Can Amplify Load

Retries are useful for transient errors, but synchronous retries can increase call volume against an already struggling downstream service. If multiple layers retry, one initial request can generate many attempts at each layer.

For example, the gateway tries up to 3 times, service A tries 3 times, and service B tries 3 times. In the worst case, a single logical operation can trigger up to \(3 \times 3 \times 3 = 27\) calls at the deepest layer, depending on how retries are nested.

Principles to apply:

- Only retry errors classified as transient and operations with safe repeat semantics.
- Set attempt limits and an overall deadline.
- Use exponential backoff and jitter where appropriate.
- Avoid simultaneous retries at every layer without a shared budget.
- Use idempotency keys for operations with side effects when supported by the provider.
- Monitor retry rates and attempts per request.

Do not retry validation, authorization, or invalid business state errors as if they were network glitches. On timeouts after sending a payment command, the outcome may be unknown; idempotency or reconciliation is needed before resending.

## 10. Circuit Breakers and Bulkheads

Two common patterns for limiting the impact of slow or failing dependencies:

**Circuit breaker** monitors a dependency's errors or timeouts. When thresholds are exceeded, it transitions to the open state and rejects calls for a period instead of continuing to send requests bound to fail. Afterward, the half-open state allows a few probes to check whether the dependency has recovered.

```mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: failure threshold reached
    Open --> HalfOpen: reset timeout elapsed
    HalfOpen --> Closed: probe succeeds
    HalfOpen --> Open: probe fails
```

**Bulkhead** limits resources allocated to each dependency or workload group. For example, concurrent requests to a reporting service are capped separately so it cannot exhaust workers or connections needed for payments.

Circuit breakers curb calls into failing dependencies; bulkheads prevent one dependency from monopolizing the caller's resources. They do not make dependencies faster, nor do they replace timeouts, deadlines, or fallbacks. Choose thresholds, measurement windows, and resource limits based on actual load.

## 11. When Should Calls Run in Parallel?

If multiple dependencies do not depend on each other's outputs, they can be called in parallel to shorten the critical path. For instance, loading a customer profile and shipping options can run concurrently when each operation is independent.

```ts
const [customer, shippingOptions] = await Promise.all([
  customerClient.get(customerId, { signal }),
  shippingClient.optionsFor(address, { signal }),
]);

return buildCheckoutView(customer, shippingOptions);
```

`Promise.all` returns results when all Promises resolve and rejects when one Promise rejects. Already-started calls are not automatically canceled when one branch fails; to stop remaining branches, use a cancellation signal and ensure the client supports it.

Parallel execution is valid only when:

- Operations do not require each other's results to begin.
- Side-effect ordering is not a business requirement.
- The system can sustain the added concurrency.
- Per-branch error handling and a shared deadline exist.

Do not parallelize steps with data dependencies or required commit order. For example, you cannot authorize payment before knowing the exact total if the total depends on pricing calculation results.

## 12. Fan-out/Fan-in and Aggregation Costs

Fan-out occurs when a service issues multiple calls to dependencies or partitions; fan-in is the step that aggregates results. This pattern can reduce wait times when branches are independent, yet total latency still depends on the slowest branch and aggregation overhead.

Risks:

- One slow branch forces the entire fan-in to wait.
- One failing branch can fail the entire request if all results are mandatory.
- Call counts grow with fan-out size, pressuring downstream services.
- Results can be temporally inconsistent if data is read from multiple sources.
- Per-branch retries can generate heavy load without a budget.

Set concurrency limits, per-branch deadlines, overall timeouts, and partial-result rules. If a branch is optional, return a degraded response with clear metadata rather than failing the whole request.

## 13. Moving Part of the Work to Asynchronous Processing

Not all work needs to finish before returning a response to the user. If a step does not affect the immediate decision, a command or event can be sent for later processing.

For example, after an order is successfully created:

- Sending a confirmation email.
- Updating a search index.
- Sending analytics data.
- Syncing data to a reporting system.

These tasks usually do not belong on the critical path of the order creation response. An `OrderCreated` event can be emitted after business changes commit, and consumers process it independently.

```mermaid
flowchart TD
    A[Checkout API] --> B[Create order transaction]
    B --> C[(Order DB + Outbox)]
    C --> D[Outbox publisher]
    D --> E[(Message broker)]
    E --> F[Email consumer]
    E --> G[Search index consumer]
    E --> H[Analytics consumer]
    B --> I[Return order confirmation]
```

The response can return after the order commits; email, indexing, and analytics continue afterward. Outbox stores order changes and messages to emit in the same local transaction, avoiding gaps between database commit and message dispatch. Consumers still need to handle duplicates and errors per contract.

## 14. Synchronous vs. Asynchronous Is a Semantic Choice

Moving a call to a queue is not simply a speed optimization. It changes how the caller observes outcomes and how the system handles failures.

| Aspect | Synchronous Call | Asynchronous Command/Event |
| --- | --- | --- |
| Result | Can be returned directly in the same request | Usually returns accepted or a command ID |
| Completion time | Caller waits for dependency | Consumer processes later |
| Errors | Can return errors immediately to caller | Errors appear later; needs status, retries, and dead-letter |
| Consistency | Can read result immediately after operation finishes | Often eventual consistency |
| Temporal coupling | Caller depends on response time | Producer depends less on when consumer processes |
| Operations | Fewer intermediate components | Needs broker, consumers, queue observability, and duplicate handling |

Choose asynchronous when the business tolerates delayed results, can represent pending states, and has ways to handle subsequent failures. Keep synchronous when the caller needs the outcome immediately to decide the next step, such as verifying credit limits before accepting a transaction.

## 15. Eventual Consistency and User Experience

When moving part of the work to asynchronous processing, data across systems may not update simultaneously. For example, an order is created while the search index does not yet have the new record; the confirmation email has not been sent; an admin screen may display a processing status.

To handle this well:

- Identify the authoritative source of truth.
- Publish intermediate states such as `pending`, `processing`, `completed`, or `failed`.
- Allow status lookup or notify upon completion.
- Design idempotent consumers with bounded retries.
- Define SLAs or expected timeframes for asynchronous tasks.
- Provide recovery procedures, manual retries, or reconciliation when stuck.

Do not move a critical decision rule to asynchronous execution if the caller needs the result before committing the transaction. For instance, if an order can only be confirmed once stock is successfully reserved, merely enqueuing a reservation command and returning `confirmed` can create a false commitment. You can return `pending` and finalize later, or keep the check/reservation step synchronous depending on business requirements.

## 16. Sagas for Multi-Step Workflows

A long distributed workflow can comprise multiple state-changing operations across services: creating an order, reserving stock, authorizing payment, and arranging shipping. Keeping all of them in a single synchronous call chain can create high latency and strong availability coupling.

A saga splits a workflow into stateful steps and compensating actions. Each step commits locally; if a later step fails, the workflow runs defined compensations rather than rolling back a single distributed transaction.

For example:

```mermaid
flowchart TD
    A[Create order: Pending] --> B[Reserve inventory]
    B --> C[Authorize payment]
    C --> D[Arrange shipment]
    D --> E[Confirm order]
    B -->|failure| X[Reject order]
    C -->|failure| Y[Release inventory]
    Y --> X
    D -->|failure| Z[Void payment]
    Z --> Y
```

Sagas can be coordinated by a workflow owner (orchestration) or coordinated via events (choreography). Both approaches require defining timeouts, retries, idempotency, states, and compensations. A compensation is a new business action, not a physical rollback of everything that happened; for example, a refund may not erase transaction history.

Sagas reduce the need to keep a synchronous request open across the entire workflow, but increase operational and observability complexity. Apply them only when the workflow truly spans independent steps and the business accepts intermediate states.

## 17. Caching and Reusable Read Data

If a dependency is frequently called for rarely changing data, caching can reduce call volume and latency. However, caching creates an additional copy of the data and requires consistency policies.

Define:

- TTL or invalidation conditions.
- Which data is cached and which requires fresh reads.
- Behavior on cache miss or cache unavailability.
- Whether serving stale data briefly is permitted.
- Whether keys are isolated by tenant/user/permission.
- Whether the cache is shared across instances or in-process only.

Caching fits read data that can tolerate freshness under an explicit contract. Do not cache decisions needing real-time state such as remaining credit limit or revoked access permissions unless the business permits stale data.

Another option is an asynchronously updated read model. It reduces synchronous query chains but introduces eventual consistency; callers need to know what point in time the data reflects.

## 18. Fallbacks and Degraded Mode

When an optional dependency is unavailable, a service can continue providing partial functionality with substitute data or by omitting parts of the information. This is degraded mode.

For instance, a product page can display basic details even if the product recommendation service temporarily fails. However, the system should not pretend payment succeeded if the payment provider does not respond.

Fallbacks need rules:

- Only use for data or features permitted to be absent.
- Clearly state data source and staleness when returning stale cache.
- Do not turn security or permission errors into permissive results.
- Track metrics on active fallback usage and duration.
- Avoid fallbacks that fabricate incorrect business outcomes or mask prolonged failures.

Do not use arbitrary default values just to force requests to succeed. A fallback is part of the contract and must be tested as a dedicated code path.

## 19. When Should Synchronous Calls Be Kept?

Not every call chain needs to become asynchronous. Synchronous calls are generally appropriate when:

- The caller needs the result to decide immediately within the same interaction.
- Dependencies are few, latency is stable, and everything fits within the budget.
- The operation is short with clear resource limits.
- Deferring would alter business semantics or create confusing UX.
- Appropriate timeouts, deadlines, circuit breakers, and fallbacks can be applied.

For example, checking permissions before returning sensitive data must occur before sending the response. Moving authorization checks to a post-response event would violate security boundaries.

Prioritize removing unnecessary hops, placing data with appropriate owners, batching related reads, and optimizing the critical path before introducing brokers or workflow engines. Asynchrony carries state, observability, and error-handling overhead; use it only when timing or fault-tolerance gains are substantial.

## 20. Measuring and Observing Call Chains

To improve latency, you must know where time is being spent. Common techniques:

- **Distributed tracing:** attach trace IDs/span IDs to follow a request across services.
- **Metrics:** measure request rate, error rate, duration histograms, p95/p99, timeouts, retries, and queue depth.
- **Structured logs:** log correlation IDs, dependency, outcome, and processing time without leaking sensitive data.
- **Service maps:** display dependencies and call counts between services.
- **Critical path analysis:** find the hop or branch dominating end-to-end latency.

A trace might show an API taking 900 ms, with Customer at 40 ms, Pricing at 70 ms, Inventory at 600 ms, and Payment at 100 ms. Optimizing Inventory or changing how Inventory is invoked delivers greater impact than optimizing steps taking only tens of milliseconds.

When measuring, distinguish service processing time from queue wait, network, connection pool, and retry times. A long span does not necessarily mean all time was spent on CPU work.

## 21. Testing Latency and Errors at Boundaries

Unit tests verify orchestration logic using fast, deterministic fakes, but do not prove real network or database latency. Combine multiple layers:

| Layer | Goal | How to Test |
| --- | --- | --- |
| Unit test | Logic handling results, timeouts, and fallbacks | Fake dependencies, fake clock |
| Contract test | Timeout, error, and payload semantics between caller/provider | Shared test suite for adapters or schemas |
| Integration test | Real timeouts, connection pools, retries, and serialization | Test dependencies or compatible environments |
| Load test | Latency distribution and throughput under load | Measure p50/p95/p99, saturation, and error rates |
| Resilience test | Behavior when dependencies are slow, failing, or disconnected | Controlled fault injection |

Important scenarios:

- Dependency responds fast, near timeout, and beyond deadline.
- One fan-out branch fails while others have completed.
- Retries run while budget remains and stop when the deadline expires.
- Circuit breaker opens and half-opens at thresholds.
- Caller cancels the request and downstream halts work where possible.
- Queue backlog grows and workers process slowly.
- Consumer receives duplicate messages without creating duplicate side effects.
- Fallbacks are invoked only for optional features.

Do not use a single load test to conclude the system is stable under all conditions. Test across load levels, data distributions, error rates, and burst shapes matching operational reality.

## 22. Process for Analyzing a Long Call Chain

When an API exhibits high latency or depends on many services, proceed in order:

1. **Draw the call graph:** list called services and classify calls as sequential, parallel, optional, or mandatory.
2. **Measure the critical path:** use traces to locate time-consuming hops and queue/network wait points.
3. **Define SLOs:** record target latency and percentiles required for end-to-end requests.
4. **Allocate latency budgets:** divide the budget across local work and each dependency on the critical path.
5. **Set deadlines/timeouts:** propagate remaining time instead of letting each hop consume unbounded budgets.
6. **Evaluate coupling:** which dependencies must be synchronous, and which can become commands/events or read models.
7. **Reduce hop count:** eliminate redundant calls, coalesce related data, or colocate logic near data owners.
8. **Protect resources:** apply bulkheads, circuit breakers, retry budgets, and cancellation.
9. **Evaluate consistency:** if moving asynchronously, define intermediate states, source of truth, and compensation.
10. **Test and observe:** run contract, integration, load, and resilience tests; monitor latency and errors after changes.

Each change should carry a measurable hypothesis, such as removing a mandatory hop from the critical path or capping Payment wait time at 120 ms. After deployment, use traces and metrics to confirm actual impact.

## 23. Common Mistakes

**Adding average latencies and treating the sum as end-to-end p95:** percentiles do not add linearly like averages. Measure distributions for both the full request and each hop.

**Setting identical timeouts at every layer:** per-hop timeouts can exceed the overall deadline. Propagate deadlines and allocate budgets along the critical path.

**Retrying at multiple layers:** call counts can multiply and further overload downstream services. Pick an authoritative retry layer and enforce a shared budget.

**Making everything asynchronous:** results arrive slower, state grows more complex, and eventual consistency applies. Extract only work not needing immediate results.

**Calling all dependencies in parallel:** wide fan-out increases load, causes saturation, and induces tail latency from the slowest branch. Cap concurrency and distinguish mandatory branches.

**Treating circuit breakers as a latency fix:** breakers stop calls during dependency failures, but do not make requests succeed without an appropriate fallback.

**Caching data requiring immediate accuracy:** stale data can drive wrong decisions. Specify freshness and authoritative sources.

**Ignoring side effects upon cancellation:** a client timeout does not mean the server did not execute the operation. Use idempotency and reconciliation for unknown outcomes.

**Evaluating services in isolation:** a service with a good p95 can still sit inside a chain with poor p99. Monitor end-to-end and critical paths.

## 24. Self-Assessment Checklist

When reviewing a distributed call flow, confirm:

- [ ] The call graph is mapped, distinguishing sequential from parallel calls.
- [ ] Mandatory and optional dependencies are identified.
- [ ] End-to-end and per-hop latencies are measured via tracing.
- [ ] SLOs use appropriate percentiles, not just averages.
- [ ] Latency budgets are allocated along the critical path.
- [ ] Deadlines are propagated or remaining budgets computed at each hop.
- [ ] Timeouts do not allow total time to exceed the end-to-end target.
- [ ] Retries have limits, backoff, jitter, and proper idempotency.
- [ ] Circuit breakers and bulkheads are configured for actual load and risk.
- [ ] Fan-out has concurrency limits and partial-result rules.
- [ ] Asynchronous work has states, retries, dead-letter handling, and result lookup.
- [ ] Events are emitted only when the business event genuinely occurred.
- [ ] Eventual consistency and compensation are accepted by the business.
- [ ] Caches have explicit freshness, invalidation, and tenant isolation.
- [ ] Unit, contract, integration, load, and resilience tests cover appropriate risks.

## 25. Conclusion

Long synchronous call chains accumulate latency on the critical path and make callers dependent on the response times, availability, and failure behavior of many dependencies. Separating services by deployment does not eliminate temporal coupling within a request. Latency budgets, deadline propagation, timeouts, retry budgets, circuit breakers, and bulkheads bound the impact of dependencies.

When work does not require an immediate result, asynchronous commands, events, queues, or workflows can move it off the critical path. In return, the system must manage intermediate state, idempotency, eventual consistency, and recovery. Good decisions rest on business semantics, tracing data, SLOs, and testing at the right boundaries; the goal is to keep truly necessary synchronous calls short, bounded, and backed by clear contracts.

# Reducing Impact When Dependent Services Are Slow or Disrupted

## Learning objectives

After this lesson, you will be able to:

- Classify dependencies by criticality to the use case and graceful degradation potential.
- Analyze how latency, timeouts, and failures in one service propagate through callers.
- Design timeouts, deadlines, and retry budgets aligned with end-to-end time budgets.
- Apply circuit breakers, bulkheads, bounded queues, and load shedding to isolate failures.
- Choose fallbacks, caching, or asynchronous processing without violating business invariants.
- Keep contracts stable when changing implementations and recovery policies.
- Test system behavior when dependencies are slow, disconnected, returning errors, or recovering.
- Monitor latency, error rates, and degradation levels with metrics, logs, and traces.

## 1. Scenario: Checkout depends on multiple services

A sales application has a checkout use case. When a customer confirms an order, the system must coordinate with several services:

- Pricing provides item prices and discount policies.
- Inventory checks and reserves stock.
- Payment executes payment or authorizes funds.
- Shipping estimates delivery methods and shipping fees.
- Recommendation supplies product suggestions.
- Notification sends confirmation to the customer.

Dependencies do not share the same criticality. Checkout cannot confirm an order with wrong prices or bypass inventory rules. However, if Recommendation is slow, the application can still complete checkout without displaying suggestions. Notification can be sent after the order has been persisted.

If all calls run sequentially with no time limits, a single slow service can hold threads, connections, and request contexts far too long. If every error fails the entire checkout, user experience suffers due to non-essential features.

The design goal is to keep collaboration contracts clear and limit the blast radius when a dependency degrades. The calling component must know what outcomes a dependency can return, how long it may take, which errors are retryable, and what states require follow-up handling.

~~~mermaid
flowchart TD
    U[Customer checkout request] --> C[Checkout application]
    C --> P[Pricing]
    C --> I[Inventory]
    C --> Pay[Payment]
    C --> S[Shipping quote]
    C --> R[Recommendation]
    C --> N[Notification]
    P --> C
    I --> C
    Pay --> C
    S --> C
    R --> C
    N --> C
~~~

The diagram depicts the use case's dependencies. In a real implementation, some steps may run in parallel or move into an asynchronous workflow. Decisions must be grounded in invariants and time budgets, not simply on the ability to spawn more threads.

## 2. Determine dependency criticality

Before selecting resilience patterns, identify what guarantees the use case requires from each dependency.

| Dependency | Role in checkout | Error handling |
| --- | --- | --- |
| Pricing | Supplies prices and applicability conditions | Never guess prices; use a valid quote if contract permits, otherwise halt checkout. |
| Inventory | Guarantees ability to reserve stock | Never confirm stock reserved without a result; may transition to a pending state. |
| Payment | Executes or confirms payment | Never mark paid when outcome is unknown; reconcile by attempt/key. |
| Shipping quote | Supplies delivery options and costs | May use a pre-approved default option if business rules allow. |
| Recommendation | Product suggestions | Omit suggestions and proceed with checkout. |
| Notification | Sends confirmation after order creation | Record delivery work and process in background; never roll back order because email is slow. |

### 2.1. Mandatory vs. optional dependencies

A dependency is mandatory for a decision when the use case cannot make a valid decision without the information or guarantee that dependency provides.

A dependency is optional for a flow when it can be skipped or replaced by a business-approved fallback without violating invariants.

Do not classify a service as optional merely because it is frequently slow. For instance, Pricing may have a cache, yet cached prices may only be used if the quote is still valid and the contract permits it. A stale price can cause the system to sell at the wrong price.

### 2.2. Classify by action on failure

Four categories can be used:

1. **Fail closed:** halt the action when critical conditions cannot be guaranteed.
2. **Degrade gracefully:** drop part of the functionality and proceed with the rest.
3. **Defer:** record the work to process later.
4. **Use bounded fallback:** use backup data or outcomes with explicit limits and clear rules.

Each dependency should have a published policy. Never let individual consumers invent their own interpretations of timeouts or errors.

## 3. Map latency propagation paths

A request may invoke dependencies sequentially or in parallel. Total response time depends on that coordination pattern.

### 3.1. Sequential calls

If Checkout calls Pricing, then Inventory, then Payment:

$$
T_{total} \approx T_{pricing} + T_{inventory} + T_{payment}
$$

If each dependency has high wait times, total latency easily exceeds the request's budget.

### 3.2. Parallel calls

If two independent dependencies can run concurrently:

$$
T_{parallel} \approx \max(T_1, T_2)
$$

This can reduce wait time, yet does not eliminate slow-dependency risk. The request must still wait for the slowest mandatory dependency in the group, and parallel calls can increase concurrent load on providers.

### 3.3. Fan-out increases the probability of encountering at least one failure

Suppose a request requires multiple independent dependencies, each with a small failure probability. As the number of mandatory dependencies grows, the probability that the overall request hits at least one error rises.

If each dependency's success probability is \(p_i\), assuming independence, the probability all succeed together is:

$$
P(success) = \prod_{i=1}^{n} p_i
$$

This is only an illustrative model. In practice, failures can be correlated via shared networks, regions, databases, or overload waves. Therefore, never simply multiply independent error rates to predict availability.

### 3.4. Document the dependency graph and time budget

For each request, record:

- Dependencies invoked.
- Sequential vs. parallel execution.
- Caller deadline.
- Timeout per dependency.
- Retries and backoff durations.
- Time reserved for internal processing and response serialization.
- Fallback or intermediate state on timeout.

This map helps spot when one dependency could consume the entire request budget before downstream steps even run.

## 4. Design timeouts and deadlines

A timeout caps how long an operation waits. A deadline is the absolute cutoff by which the entire use case must finish or transition to an appropriate state.

An HTTP-layer timeout alone does not guarantee total use case time is bounded. If each dependency has an individual timeout longer than the caller's remaining time, work may keep executing after the client has already given up.

### 4.1. Layered timeouts

Typically distinguish:

- Connection timeout: time to establish a connection.
- TLS/handshake timeout: time to complete security handshake if the client supports configuring it separately.
- Response/read timeout: time waiting for response data.
- Pool acquisition timeout: time waiting to borrow a connection from a pool.
- Overall deadline: total budget of the use case.

Setting timeouts too high holds resources indefinitely when dependencies hang. Setting them too low causes false failures while the system is still processing within normal bounds. Choose values from SLOs, latency percentiles, business requirements, and client expectations.

### 4.2. Propagate deadlines

When one service calls another, pass the deadline or remaining time if the protocol supports it. Downstream dependencies need to know how much time remains to process.

For example:

~~~java
Duration remaining = deadline.remainingTime();

if (remaining.isZero() || remaining.isNegative()) {
    throw new RequestDeadlineExceededException();
}

Duration dependencyTimeout = min(
    configuredPaymentTimeout,
    remaining.minus(internalResponseReserve)
);

paymentClient.authorize(request, dependencyTimeout);
~~~

This is illustrative pseudocode. How deadlines propagate depends on the HTTP client, RPC framework, or message protocol.

Do not set a dependency timeout equal to the entire deadline if the caller still needs time to process the response, commit state, and return a result.

### 4.3. Reserve time for internal work

Suppose a request has a 2-second deadline. Do not allocate all 2 seconds to Payment and then begin persisting state. Partition the budget across:

- Validation and internal reads.
- Pricing and Inventory.
- Payment.
- Saving state, emitting outbox events, and building the response.

Exact numbers must come from measurements and system SLOs. The table below is an example allocation:

| Stage | Illustrative budget |
| --- | ---: |
| Data reads and validation | 150 ms |
| Pricing | 250 ms |
| Inventory | 300 ms |
| Payment | 700 ms |
| Persist outcome and respond | 300 ms |
| Buffer | 300 ms |
| Total | 2,000 ms |

Do not treat retries as free time. Every attempt and backoff consumes from the same overall budget.

## 5. Bounded retries

Retries help when errors are transient and the operation can be safely repeated. Improper retries amplify outages.

### 5.1. Retry only appropriate errors

Consider retrying:

- Transient connection failures when the request is known not to have been received.
- Certain HTTP 429 responses respecting `Retry-After`.
- Certain 5xx errors when provider semantics allow.
- Transient transport or service discovery failures.

Never automatically retry:

- Validation errors.
- Business rejections.
- Unrecoverable authentication/authorization errors.
- Non-idempotent requests lacking duplicate protection.
- Unknown outcomes when a retry could trigger a second side effect.

### 5.2. Exponential backoff and jitter

Backoff increases the wait between attempts. Jitter adds randomness so multiple clients do not retry in lockstep.

Example formula:

$$
delay_k = random(0, \min(cap, base \times 2^k))
$$

Bound both attempt count and overall deadline. This formula is just one full-jitter variant; pick algorithms matching your libraries and system policies.

### 5.3. Retry budgets

A dependency policy should define:

- Maximum attempts.
- Maximum elapsed time.
- Retryable error classes.
- Backoff and jitter.
- Idempotency key.
- Behavior when budget is exhausted.

Do not let multiple layers retry independently. If the API gateway tries 3 times, the application tries 3 times, and the SDK tries 3 times, a single initial request can generate up to 27 calls at the leaf layer.

### 5.4. Idempotency

For operations with side effects such as capturing payment, reserving inventory, or creating shipments, retries require a stable identifier representing one intent.

The consumer creates or persists an idempotency key per payment attempt. Every retry of that attempt must reuse the exact same key and logical payload. The provider or adapter must ensure duplicate requests do not create new side effects, or provide an equivalent reconciliation flow.

Never reuse the same key for two distinct business intents. Never generate a new key merely because a response timed out.

## 6. Circuit breakers

A circuit breaker tracks dependency failures and temporarily stops new calls when the dependency shows signs of unhealthiness.

Three standard states:

- **Closed:** calls pass through; counters or sliding windows track errors.
- **Open:** calls fail fast for a configured duration.
- **Half-open:** a limited number of probes are permitted to assess whether the dependency has recovered.

~~~mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: errors exceed threshold
    Open --> HalfOpen: wait duration elapsed
    HalfOpen --> Closed: probes succeed
    HalfOpen --> Open: probes fail
~~~

### 6.1. What does a circuit breaker protect?

When Payment slows down, continuing to send requests can:

- Tie up threads and connections for extended periods.
- Increase in-flight request backlogs.
- Saturate queues and connection pools.
- Pile extra load onto a struggling provider, slowing recovery.

A circuit breaker prevents new requests from piling onto a failing dependency. It does not fix the dependency, does not replace timeouts, and does not determine whether previously dispatched calls succeeded or failed.

### 6.2. Choose appropriate thresholds

Thresholds can be based on:

- Error rate over a time or call window.
- Consecutive error count.
- Slow-call rate and slow-call duration threshold.
- Minimum call volume to avoid tripping on tiny samples.
- Open duration and probe count in Half-open.

Do not apply one uniform threshold to every dependency. A low-traffic service requires different settings than a high-traffic service.

### 6.3. Classify errors for the circuit breaker

Not every exception should count as a dependency failure:

- Business rejections are generally not infrastructure failures.
- Validation errors caused by invalid consumer input should not open the circuit.
- Timeouts and connection failures typically signal dependency degradation.
- Authentication failures may indicate misconfiguration requiring alerts and separate handling.

If a circuit breaker counts all errors identically, a spike in invalid user input can trip calls to a healthy provider.

## 7. Bulkheads and resource isolation

A bulkhead limits the resources that one dependency or task group can consume. The idea is that a failure in one compartment cannot exhaust resources needed by others.

Examples:

- Payment has its own connection pool.
- Recommendation runs on a dedicated executor with low concurrency.
- Notification has its own queue.
- A single tenant cannot monopolize all system workers.

### 7.1. Thread pool isolation

If Recommendation slows down while sharing an executor with Payment, recommendation tasks can consume all threads. Payment then stalls even when the payment provider is healthy.

Separating pools or bounding concurrency reduces cross-impact.

### 7.2. Connection pool isolation

A hung dependency can hold connections open. If all dependencies share one small pool, one broken service can starve connections for the rest.

Use dedicated pools or per-host connection limits while balancing total connection counts against infrastructure capacity.

### 7.3. Queues must be bounded

Unbounded queues do not eliminate overload; they convert overload into latency and memory growth. Use bounded queues, concurrency limits, and explicit rejection or deferral policies.

When a queue is full:

- Fail fast on non-essential tasks.
- Return a retryable status if callers can safely retry.
- Persist work durably if it must not be lost.
- Never silently drop a critical business transaction.

### 7.4. Bulkheads do not replace backpressure

Bulkheads cap resource consumption. Backpressure signals that a consumer cannot accept work at the current rate. For streams or message consumers, you can slow pull rates, pause partitions, or limit prefetch counts.

## 8. Graceful degradation and fallbacks

Graceful degradation lets the system preserve core functionality when an optional dependency fails.

Examples:

- Recommendation unavailable: omit suggestions.
- Notification slow: write to outbox and send later.
- Shipping quote slow: use a default shipping option only if business rules allow.
- Pricing slow: use a cached quote only if still valid and matching policy version; otherwise halt checkout.
- Payment outcome unknown: display processing state and reconcile, never assume failure.

### 8.1. Fallbacks must preserve semantics

A fallback must never return fabricated data just to make a request return success.

For example, if Recommendation fails, returning an empty list is valid because suggestions are optional. If Inventory fails, returning a default stock count of 100 is wrong because it makes an unfounded guarantee.

Determine:

- Is the fallback business-approved?
- Does the data have a validity window?
- Can real results and fallback results be distinguished?
- Should the degraded state be surfaced to the user?
- Does it affect invariants or customer entitlements?

### 8.2. Stale caches

Stale cache entries can sustain functionality when dependencies fail. However, stale data must have bounds:

- Maximum TTL.
- Data timestamp or version.
- Conditions permitting stale usage.
- Refresh mechanism upon recovery.
- Behavior once data exceeds TTL.

Never use stale data for decisions requiring strong consistency if the business forbids it.

### 8.3. Fallbacks must not hide incidents

If every error returns default data without metrics or logs, a dependency can remain broken unnoticed for a long time. Track fallback counts, data age, degradation duration, and affected request rates.

## 9. Offload work to asynchronous processing

Some tasks do not need to finish before returning a response to the user:

- Sending emails or SMS.
- Updating analytics.
- Generating reports.
- Syncing secondary systems.
- Dispatching webhooks.

Work can be recorded in an outbox or queue for background execution. The primary use case returns success only once core business state has committed.

~~~mermaid
flowchart TD
    A[Checkout request] --> B[Save order and outbox in one transaction]
    B --> C[Return order accepted]
    C --> D[Background publisher]
    D --> E[Message broker]
    E --> F[Notification worker]
    E --> G[Analytics worker]
~~~

### 9.1. Transactional outbox

If updating the Order and publishing a message are separate operations, you risk:

- Order commits while publishing fails.
- Message is published while the Order transaction rolls back.

An outbox writes the business change and message record in the same local transaction. A worker relays the message afterward. Because workers can publish duplicates, consumers need idempotency/inbox handling.

### 9.2. Queues and dead-letter handling

Failed messages can undergo bounded retries before moving to a dead-letter queue. Dead-letter entries need:

- Failure reason and attempt count.
- Event ID, correlation ID, and schema version.
- A workflow for inspection, data repair, or replay.
- Appropriate access controls and retention periods.

Never bulk-replay dead-letter messages without verifying side effects and consumer idempotency.

### 9.3. Publish workflow states explicitly

When work moves to the background, APIs should distinguish:

- Request accepted.
- Workflow in progress.
- Workflow completed.
- Workflow failed and requiring intervention.

Never return "email sent" when only an outbox record was written.

## 10. Keep contracts stable when dependencies change

Consumers should depend on ports expressing required capabilities and semantics:

~~~java
public interface ShippingQuoteProvider {
    ShippingQuote quote(ShippingRequest request, Deadline deadline);
}
~~~

Adapters are responsible for calling concrete providers and translating errors. If a new provider has a different API, consumers stay unaffected as long as contracts and semantics remain intact.

However, an adapter cannot conjure guarantees a provider lacks. If a new provider lacks required idempotency, consistency, or latency characteristics, adjust the workflow or contract explicitly.

### 10.1. Do not scatter resilience policies across consumers

If each use case picks its own timeouts, retries, and fallbacks, the same dependency can be invoked with conflicting policies. Place policies at the adapter/client boundary or in an owned resilience component.

Consumers still need business-level outcomes: `unavailable`, `pending`, `unknown`, or `fallback`. They do not necessarily need to know the HTTP client's internal retry count.

### 10.2. Do not hide critical limitations

Adapters must surface limitations that influence business decisions:

- A provider can return `Pending` instead of a final outcome.
- Outcomes may be unknown after a timeout.
- Data may be eventually consistent.
- Retries require idempotency keys.
- Certain errors must not be retried automatically.

Good abstractions hide transport mechanics while preserving the semantics consumers rely on.

## 11. Analysis scenario: slow Recommendation and flaky Payment

Consider two simultaneous incidents:

1. Recommendation responds in 4 seconds, while the checkout deadline is 2 seconds.
2. Payment occasionally times out after the request has already been sent.

### 11.1. Recommendation

Recommendation does not determine order validity. Therefore:

- Set a timeout shorter than the checkout deadline.
- Use a separate bulkhead so recommendation calls cannot exhaust checkout threads.
- On timeout, omit suggestions or use cached data within permitted TTL.
- Record metrics for fallbacks and latency.
- Do not perform multiple retries inside the checkout request.

Checkout proceeds with mandatory steps.

### 11.2. Payment

Payment carries financial side effects. A timeout does not reveal whether the transaction executed:

- Persist the payment attempt and idempotency key beforehand or within the proper orchestration step.
- On timeout after dispatch, transition to `PaymentOutcomeUnknown`.
- Do not create a new attempt with a new key just to retry.
- Query the provider, await webhooks, or run reconciliation.
- Mark `Paid` or `Declined` only upon reliable evidence.

If a circuit breaker is open, new calls may be blocked before dispatch. That state differs from a sent request whose response was lost; consumers must distinguish the two.

### 11.3. Decision matrix

| Incident | Action | Checkout response |
| --- | --- | --- |
| Recommendation timeout | Drop suggestions or use valid cache | Continue checkout |
| Pricing timeout, no valid quote | Halt price confirmation step | Report unable to complete yet |
| Inventory timeout after sending reserve | Check reservation by key; never assume reserved | Wait for verification or retry safely |
| Payment timeout after dispatch | Retain attempt and reconcile | Processing / outcome unknown |
| Notification queue slow | Retain outbox and retry in background | Order stays confirmed if business commit completed |

## 12. Observability: detecting dependency degradation

Resilience patterns are unhelpful if you cannot see when they trigger and how they affect traffic.

### 12.1. Metrics

Track per dependency:

- Request counts and success/error rates.
- p50, p95, and p99 latencies.
- Timeout counts.
- Retry attempts and retry exhaustion.
- Circuit breaker state transitions.
- Bulkhead rejected calls.
- Connection pool utilization.
- Queue depth and oldest message age.
- Fallback counts and stale data age.
- Workflows stuck in `pending`/`unknown` too long.

Do not look only at average latency. A dependency with healthy p50 yet terrible p99 can still push many requests past deadlines.

### 12.2. Logs and tracing

Log correlation IDs, dependency names, operations, attempt numbers, remaining timeout/deadline, and outcome categories. Avoid logging credentials, tokens, or sensitive payloads.

Distributed traces should reveal:

- Which span called which dependency.
- How long the dependency took.
- Whether the request was retried or blocked by a circuit breaker.
- Which fallback was taken.
- Which state the workflow transitioned to.

### 12.3. SLOs and error budgets

SLOs can cover:

- Percentage of checkouts completing within target latency.
- Request timeout rate.
- Outbox/message processing time.
- Maximum duration a payment attempt stays `unknown`.
- Fallback activation rate.

Alert on user and workflow impact, not solely on circuit breaker state changes. An optional dependency can fail while checkout stays healthy; conversely, prolonged `payment unknown` states require alerts even if the API returns quickly.

## 13. Test behavior when dependencies are slow or disrupted

Unit tests with fakes verify consumer reactions. Integration tests with mock servers or test environments verify timeouts, transport behavior, and mapping. Failure injection verifies behavior under live conditions.

### 13.1. Consumer unit tests

Verify:

- Recommendation timeout drops suggestions.
- Pricing lacking a valid quote halts checkout.
- `PaymentOutcomeUnknown` never marks `Paid` or `Declined`.
- Notification failure does not roll back a committed order.

### 13.2. Adapter tests with mock servers

Simulate:

- Responses slower than timeout.
- Connection resets.
- HTTP 429 with `Retry-After`.
- HTTP 5xx errors.
- JSON missing fields or new schema versions.
- Responses succeeding after a retry.

Verify the adapter classifies errors per contract and never leaks provider exceptions into consumers.

### 13.3. Test retries and deadlines

Use a fake clock or controllable scheduler:

- Total retries never exceed the deadline.
- Backoff is bounded.
- Jitter never breaches the budget.
- Exhausted budgets return the semantically right outcome.
- Retries for the same payment attempt preserve the idempotency key.

### 13.4. Test circuit breakers

- Sufficient failures open the circuit.
- Blocked requests do not invoke the provider.
- After open duration, probes are permitted.
- Success closes the circuit.
- Failure re-opens the circuit.
- Business rejections are not miscounted as infrastructure failures.

### 13.5. Test bulkheads and load shedding

- One slow dependency does not exhaust executors for other dependencies.
- Full queues trigger the defined rejection or deferral behavior.
- Connection pools are not starved by one provider.
- Critical requests retain resources within design bounds.

### 13.6. Failure injection in integration environments

Use proxies or fault-injection tools to:

- Inject latency.
- Drop packets or reset connections.
- Return controlled errors.
- Slow down or disconnect brokers.
- Kill and restart workers.

Execute in controlled environments with bounded blast radius and clear abort criteria. Verify the system recovers—not just that requests fail.

## 14. Design workflow for a new dependency

1. **Identify the capability:** what does the consumer need from the dependency?
2. **Classify criticality:** mandatory, optional, deferrable, or fallback-capable?
3. **Define the port:** inputs, outputs, errors, timing, and consistency semantics.
4. **Set the deadline:** determine end-to-end budget and internal processing reserve.
5. **Configure timeouts:** connection, response, pool acquisition, and overall deadline.
6. **Design retries:** retryable errors, attempt count, backoff, jitter, and idempotency.
7. **Isolate resources:** thread pools, connection pools, concurrency, and queue limits.
8. **Configure circuit breakers:** failure/slow-call thresholds, open duration, and probe policies.
9. **Define fallbacks:** which data can be stale, maximum TTL, and when to fail closed.
10. **Design recovery:** outbox, reconciliation, dead-letter handling, and manual intervention where needed.
11. **Write tests:** success, timeouts, connection drops, duplicates, recovery, and load shedding.
12. **Add observability:** metrics, traces, alerts, and workflow states.
13. **Rehearse failures:** verify impact and recovery time in a safe environment.

## 15. Common mistakes

**Omitting timeouts.** A hung dependency can hold threads and connections indefinitely. Set timeouts aligned with deadlines and SLOs.

**Setting identical timeouts everywhere.** Dependencies have different semantics and latency profiles. Budget according to role and remaining time.

**Unbounded retries.** Retries can push a struggling dependency deeper into overload. Use retry budgets, backoff, jitter, and deadlines.

**Retrying at multiple layers.** Call counts multiply exponentially. Pick one owner for retry policies and publish semantics.

**Retrying non-idempotent operations.** Can create duplicate transactions or side effects. Use stable keys or reconciliation.

**Opening circuits on business rejections.** Rejected inputs or business rules do not prove a provider is down. Classify exceptions properly.

**Using fake fallbacks for critical data.** Default prices or stock counts can violate invariants. Use only business-approved fallbacks.

**Using unbounded queues.** Overload converts into latency spikes and memory growth. Bound queues and apply backpressure.

**Running optional tasks on the same executor as critical tasks.** One slow dependency causes cross-impact. Use bulkheads and concurrency limits.

**Moving work to the background without durable persistence.** Process restarts lose work. Use an outbox or durable queue when required.

**Failing to observe fallbacks and circuit states.** Incidents stay hidden. Monitor fallback counts, lag, and degradation duration.

**Treating circuit breakers as the sole recovery mechanism.** They only block calls; the system still needs bounded retries, reconciliation, fallbacks, or resumption workflows.

## 16. Review checklist

- Does the dependency have a clear owner and port?
- Are mandatory and optional dependencies distinguished?
- Are invariants that must never be bypassed on failure identified?
- Are end-to-end deadlines propagated and respected?
- Do per-layer timeouts leave room for internal processing?
- Are retries bounded with backoff, jitter, and idempotency?
- Are redundant multi-layer retries avoided?
- Does the circuit breaker classify errors accurately?
- Do bulkheads protect resources of critical dependencies?
- Are queues bounded with backpressure?
- Are fallbacks business-approved with TTLs/versions?
- Do async tasks have appropriate outboxes, retries, and dead-letter handling?
- Do unknown outcomes have a reconciliation workflow?
- Do metrics, logs, and traces show user impact?
- Do tests cover timeouts, failures, recovery, and load shedding?

## Conclusion

A slow or disrupted dependency should affect only the scope of functionality that genuinely requires it. Achieving this requires ports with clear semantics, finite timeouts and deadlines, bounded retries, idempotency for side effects, and resource isolation. Circuit breakers, bulkheads, fallbacks, and asynchronous processing serve distinct purposes; select them based on invariants and dependency criticality. Failure testing and runtime observability verify that the system degrades gracefully, recovers safely, and keeps collaboration contracts stable when external implementations falter.

# Avoiding Multi-Layer Retries That Amplify Load

When an external service is slow or temporarily unavailable, retrying can help a request succeed without requiring the user to resubmit. However, if multiple layers in the same flow each retry independently, a small fault can generate vastly more requests than the original load. An overloaded backend must handle extra requests created by its own clients and services; response times climb, timeouts appear across multiple layers, and the system struggles to recover.

In loose coupling design, retry is a collaborative policy that requires a clear owner. Each layer must know which errors it can handle, how much deadline remains, and whether another layer has already performed retries. The goal is to preserve resilience against transient errors without turning retries into a load amplifier.

This lesson focuses on recognizing nested retries, assigning retry responsibility, propagating deadlines and retry budgets, and combining backoff, jitter, timeouts, circuit breakers, and bulkheads. Examples use HTTP flows and message consumers to illustrate bounding total calls.

## 1. How Multi-Layer Retries Operate

A request may pass through several layers: UI calls API, API calls application service, service calls adapter, adapter calls HTTP client and partner service. Each layer might add retries without knowing other layers are retrying as well.

Consider a request traversing four layers. Each layer allows up to three attempts (including the first call). If one attempt in an upper layer triggers the full chain underneath, total calls to the final service can reach:

\[
3 \times 3 \times 3 \times 3 = 81
\]

An operation triggered once by a user can generate up to 81 calls at the leaf layer in the worst case. If message redelivery or load balancer retries are also present, total load can be even higher.

~~~mermaid
flowchart TD
    U[Client: up to 3 attempts] --> A[API: up to 3 attempts]
    A --> S[Application Service: up to 3 attempts]
    S --> H[HTTP Adapter: up to 3 attempts]
    H --> D[Dependency]
    D -->|Failure| H
    H -->|Failure| S
    S -->|Failure| A
    A -->|Failure| U
~~~

The diagram shows how retry loops can nest. Each layer appears to be improving its own reliability, yet together they produce repeated executions. When the final service recovers slowly, layers simultaneously resend requests and create a new wave of load.

### Calculating Call Counts in Nested Scenarios

If layer $i$ permits $A_i$ total attempts and each attempt can trigger all lower layers, the maximum number of calls at the final layer is the product of attempts at each layer:

\[
N_{downstream} = \prod_{i=1}^{k} A_i
\]

If a configuration specifies "3 retries" in addition to the initial call, total attempts equal 4. Clearly distinguish "retries" from "attempts" when reading configs and computing limits.

Example:

| Layer | Max attempts | Cumulative calls to dependency |
| --- | ---: | ---: |
| Client | 3 | 3 |
| API | 3 per client call | 9 |
| Application service | 2 per API call | 18 |
| HTTP client | 3 per service call | 54 |

In this example, one user action can generate 54 calls to the dependency. Actual numbers depend on which layer fails, stopping policies, and error types, yet multiplying the limits demonstrates why nested retries must be evaluated system-wide.

## 2. Why Retries Can Worsen Incidents

Retries help only when an error is likely to clear shortly and the next attempt has a real chance of succeeding. While a dependency is overloaded, every retry consumes CPU, connections, threads, bandwidth, and processing slots.

A negative feedback loop can form:

1. The dependency slows down due to high load.
2. Clients hit timeouts and retry.
3. New requests add more load to the dependency.
4. Queues and connection pools lengthen, pushing latency higher.
5. Many other clients also time out and retry simultaneously.
6. The dependency struggles to drain its backlog and recover.

This is a retry storm. It can occur alongside cascading failures: a slow dependency causes dependent services to hold threads or connections until those services lose capacity to serve new requests as well.

Multi-layer retries cause additional problems:

- **Extended latency:** users wait through retry loops across multiple layers.
- **Prolonged resource holding:** requests, threads, connections, and memory remain occupied while waiting.
- **Duplicate effects:** non-idempotent operations may execute multiple times.
- **Difficult tracing:** logs record retries per layer without showing total attempts for a single operation.
- **Synchronized load spikes:** multiple instances retrying after a timeout can create bursts of traffic.
- **Masked failures:** excessive retries delay reporting real errors and prevent failing fast.

Retry is not a universal fix for every error. It is a resource-consuming action and must be bounded.

## 3. Choosing One Layer to Own Retries

A useful principle is selecting one layer with sufficient context to decide retries for a given operation type. That layer needs to know:

- Which errors are retryable.
- Whether the operation is safe to repeat or carries an idempotency key.
- The overall deadline and remaining time.
- How many attempts have occurred and remaining retry budget.
- Whether backoff, jitter, or honoring `Retry-After` is required.
- When to stop and return an error to the caller.

The entire system does not need a single retry location for everything. Different operation types can have different owners. For example:

- An HTTP client adapter owns retries for connection errors prior to sending the request, if callers have no higher-level policy.
- An application service owns retries for a multi-step business workflow when it understands workflow state and idempotency.
- A message consumer owns redelivery/retry per the message processing contract.
- Third-party provider SDKs may retry internally; inspect them and count those attempts against the overall budget.

What must be avoided is multiple layers retrying the same operation without coordination. Other layers may classify errors, attach context, propagate errors upward, or execute fallbacks, without starting a second unbounded retry loop.

### Sample Responsibility Assignment Table

| Layer | Appropriate responsibility | What to avoid |
| --- | --- | --- |
| UI/client | May safely retry a request with an idempotency key and clear new deadline | Auto-retrying all errors or resending side-effecting ops without a key |
| API/controller | Validate, enforce deadlines, and translate errors per contract | Re-invoking the application service when the service already retries |
| Application service | Decide retries by use-case semantics when needed | Blindly retrying every exception from adapters |
| Adapter/HTTP client | Map technical errors; very limited retries if explicitly delegated | Keeping default retries unaccounted for in the shared budget |
| Message consumer | Manage ACKs, redelivery, retry topics, and DLQs | Retrying many times internally while also asking broker for unlimited redelivery |
| Third-party SDK | Execute inspected and explicitly configured policy | Leaving default retries enabled without counting actual attempts |

## 4. Distinguishing Layer Retries from Work Retries

One layer may retry a technical call; a use case may need to retry an entire business job. These two are not identical.

For example, when saving an order and then calling a payment gateway:

- Retrying one HTTP call resends the same request to the payment gateway.
- Retrying the entire use case might create the order again, call payment again, and emit events again.

If the use case already completed some side effects, rerunning from the beginning can cause duplicates. When retrying multi-step workflows, persist progress state and determine which steps completed, which can rerun, and which require compensation.

Do not apply a single generic retry policy across all error types. Retrying a pre-send connection error differs from retrying a timeout with an unknown outcome after the server may have executed side effects.

## 5. Classifying Errors Before Retrying

Before retrying, verify whether the error is transient and whether the operation is safe to repeat.

| Error type | Examples | Handling approach |
| --- | --- | --- |
| Recoverable transient error | Connection reset before send, service returns 503, timed rate limit | Can retry within limits and with backoff |
| Timeout with unknown outcome | Client timed out but server may have committed | Look up status or retry with idempotency key |
| Input error | Malformed data, missing required fields | Do not retry; return contract error |
| Business error | Payment declined, invalid order state | Handle as business outcome, do not perform technical retry |
| Auth/permission error | Invalid credentials or revoked permissions | Do not retry continuously; fix configuration or permissions |
| Overload error | 429, 503 with `Retry-After`, queue saturation | Shed load, wait per guidance, and cap retries |
| Unknown error | Connection dropped after sending, unsure if op occurred | Check state, use idempotency key and recovery flow |

HTTP status codes alone are not always enough to conclude an operation is retryable. For instance, a 500 can occur after a transaction committed; a timeout also does not prove the server did not execute. Examine the API contract, operation type, and ability to query outcomes.

## 6. Using Deadlines Instead of Isolated Timeouts Only

A timeout limits wait duration for a single operation. A deadline bounds the total time a request is allowed to consume end-to-end.

Suppose an API has a 2-second deadline. It calls service A, which calls service B. If each layer sets an independent 2-second timeout, total time can exceed the user's deadline multiple times over. When a layer retries, remaining time shrinks further.

Propagate deadlines or timeout budgets across boundaries. Each layer computes remaining time and starts a new attempt only if enough time remains for both the operation and subsequent processing.

~~~java
public record RequestDeadline(Instant at) {
    public Duration remaining(Clock clock) {
        Duration duration = Duration.between(clock.instant(), at);
        return duration.isNegative() ? Duration.ZERO : duration;
    }

    public boolean hasTimeFor(Duration minimum, Clock clock) {
        return remaining(clock).compareTo(minimum) >= 0;
    }
}
~~~

Example application service calling a dependency only if time remains:

~~~java
public Result execute(Command command, RequestDeadline deadline) {
    Duration remaining = deadline.remaining(clock);
    if (remaining.compareTo(minimumAttemptTime) < 0) {
        throw new DeadlineExceededException();
    }

    return dependency.call(command, remaining);
}
~~~

In distributed environments, deadlines can be propagated via metadata or headers per internal contract. Avoid relying on timestamps from unsynchronized machines as exact measurements; if the framework supports timeout budgets or deadline propagation, prefer the mechanism built for that RPC stack.

Individual attempt timeouts must be less than or equal to remaining time. Do not start a retry if backoff wait plus expected attempt duration exceeds the deadline.

## 7. Bounding Retries with a Shared Budget

A retry budget caps the number of extra requests permitted within a time window or processing flow. For instance, a system may allow at most one retry per original request, or dedicate only a small percentage of successful requests as a retry budget.

Budgets can be enforced:

- Per original request: maximum extra attempts.
- Per dependency: cap total retries to a service within a time window.
- Per tenant or user: prevent one caller group from consuming all resources.
- Per process or cluster: protect dependencies when multiple instances retry concurrently.

Example simple policy:

~~~java
public record RetryPolicy(
        int maxAttempts,
        Duration baseDelay,
        Duration maxDelay
) {
    public RetryPolicy {
        if (maxAttempts < 1) {
            throw new IllegalArgumentException("maxAttempts must be positive");
        }
        if (baseDelay.isNegative() || maxDelay.compareTo(baseDelay) < 0) {
            throw new IllegalArgumentException("Invalid retry delay");
        }
    }
}
~~~

`maxAttempts` here includes the initial call. This convention must be documented clearly so "3 retries" is not misread as three total attempts.

A global retry budget must be updated safely across multiple threads or instances. In-memory counters protect a single process but do not bound cluster-wide load. Across multi-instance deployments, distributed quotas, gateway rate limiters, or dependency proxy limits may be needed.

## 8. Exponential Backoff and Jitter

If retries happen immediately, many failing clients resend simultaneously. Exponential backoff progressively increases wait duration:

\[
delay_n = \min(maxDelay,\ baseDelay \times 2^n)
\]

Jitter adds randomness to spread retry timing:

\[
actualDelay_n = random(0,\ delay_n)
\]

This is full jitter. Other variants randomize around the backoff value. Choose one formula, cap max delay, and test to avoid retrying too early or too late.

If the server returns `Retry-After`, clients must honor that wait period per contract while still checking deadlines, max delay, and retry budgets. Never retry earlier simply because local policy wants faster retries.

Example delay policy calculation:

~~~java
public Duration delayFor(
        int retryIndex,
        Duration baseDelay,
        Duration maxDelay,
        RandomGenerator random
) {
    long multiplier = 1L << Math.min(retryIndex, 30);
    Duration exponential = baseDelay.multipliedBy(multiplier);
    Duration capped = exponential.compareTo(maxDelay) > 0
            ? maxDelay
            : exponential;

    long upperMillis = Math.max(1L, capped.toMillis());
    return Duration.ofMillis(random.nextLong(upperMillis + 1));
}
~~~

This snippet illustrates full jitter only; production implementations must guard input bounds, integer overflow, and excessively large `Duration` values. `RandomGenerator` should be injected so tests can control outcomes deterministically.

## 9. Circuit Breakers to Stop Calling Failing Dependencies

Backoff slows down retries; circuit breakers stop new calls to a dependency when failure rates cross a threshold. Common states:

- **Closed:** allows requests through and records outcomes.
- **Open:** fails fast or uses a fallback for a duration.
- **Half-open:** allows a few probes to check whether the dependency has recovered.

~~~mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: Failure threshold reached
    Open --> HalfOpen: Wait duration elapsed
    HalfOpen --> Closed: Probe succeeds
    HalfOpen --> Open: Probe fails
~~~

Circuit breakers and retries solve two different problems. Retries re-attempt an operation likely to succeed after a transient error. Circuit breakers reduce requests to an unhealthy dependency. If a retry policy continues running while the breaker is open, it can trigger repeated fast rejections and waste upper-layer resources. Coordinate ordering: check the breaker before issuing an attempt; do not retry `CircuitOpen` errors as though they were transient network errors.

Fallbacks should be used only when substitute results make business sense. Never return stale data or fake results as success if doing so misleads caller decisions.

## 10. Bulkheads and Concurrency Limits

Bulkheads isolate resources so one slow dependency does not consume all threads, connections, or processing slots of the entire application. For example, cap concurrent calls to the reporting service at 20 and reserve a dedicated pool for payments.

Retries must respect concurrency limits. If every failed request spawns a new retry while old attempts are still running or awaiting timeout, concurrency can climb rapidly. Never release a slot solely because a caller timed out if background work may still be running unnoticed.

Mechanisms that can work together:

- Semaphores or bounded thread pools per dependency.
- Bounded connection pools.
- Queues with explicit capacity and backpressure.
- Rate limiters per dependency or tenant.
- Circuit breakers to stop calls when errors rise.
- Deadlines to drop work that no longer has value.

Bulkheads do not replace retry policies. They bound the resource impact of retries and let the rest of the system continue serving.

## 11. Example: Eliminating Nested Retries

Suppose a current flow has three layers:

~~~text
Order API:       3 attempts
Order Service:   3 attempts
Payment Client:  3 attempts
~~~

One operation can generate up to 27 calls to the Payment Provider. Refactor so the application service owns the retry policy for payment operations; the HTTP adapter executes exactly one attempt per call. The API does not repeat the use case. The whole flow shares a deadline and idempotency key.

~~~java
public final class PaymentClientAdapter implements PaymentPort {
    private final HttpClient client;

    public PaymentClientAdapter(HttpClient client) {
        this.client = client;
    }

    @Override
    public PaymentOutcome collect(
            PaymentCommand command,
            Duration timeout
    ) {
        // Single attempt only. Adapter maps response and errors.
        return client.send(command, timeout);
    }
}
~~~

The application service orchestrates retries:

~~~java
public final class CollectPaymentService {
    private final PaymentPort payment;
    private final Clock clock;
    private final RetryPolicy policy;
    private final RetryDelay delay;

    public PaymentOutcome collect(
            PaymentCommand command,
            RequestDeadline deadline
    ) {
        for (int attempt = 1; attempt <= policy.maxAttempts(); attempt++) {
            Duration remaining = deadline.remaining(clock);
            if (remaining.isZero()) {
                throw new DeadlineExceededException();
            }

            try {
                return payment.collect(command, remaining);
            } catch (RetryablePaymentException error) {
                if (attempt == policy.maxAttempts()) {
                    throw error;
                }

                Duration wait = delay.forAttempt(attempt);
                if (wait.plus(minimumAttemptTime).compareTo(remaining) > 0) {
                    throw new DeadlineExceededException();
                }

                delay.pause(wait);
            }
        }

        throw new IllegalStateException("Unreachable");
    }
}
~~~

This example centralizes retry policy in one place. In asynchronous applications or high-load servers, do not block request threads with `sleep`; use a scheduler or appropriate non-blocking retry mechanism instead. Every attempt must use the same idempotency key for the same payment intent. On a timeout with an unknown outcome, the service must query status or resend with a key the provider promises to honor.

The API simply forwards the deadline and contract result. It does not retry the entire use case for another round. If external clients also retry, the API contract must publish idempotency and limits; the server still protects dependencies with rate limits and retry budgets.

## 12. Retries in Message Consumers

Message brokers can redeliver messages when consumers do not ACK. If a consumer both retries many times inside its handler and withholds ACK so the broker redelivers, the two mechanisms multiply.

A clear policy might be:

- The consumer performs a small number of brief attempts for very short transient glitches, with a small deadline and budget.
- If still failing, route the message to a retry topic/queue with wait delays managed by the broker or scheduler.
- After maximum attempts, move it to a DLQ and raise an alert.
- The consumer ACKs the original message only after durably persisting retry state or successfully completing processing per broker contract.

Never ACK the original message and then fail to persist the retry message if the two actions are not atomic; crashing in between loses the message. Use broker transactions if supported, or store retry/outbox state in the database and relay it.

Retried messages must also preserve original event IDs and metadata. Generating a new ID on every retry prevents inbox deduplication from recognizing duplicates. Handlers must be idempotent because brokers can redeliver even if a consumer committed successfully before the ACK was lost.

## 13. Timeouts, Cancellation, and Ambiguous Outcomes

A timeout does not mean an operation failed. The caller only knows it did not receive a result within the allowed time. The server may have finished and committed.

On timeout:

- If the request was not yet sent, retrying is safer.
- If the request was sent and the outcome is unknown, look up by operation ID or idempotency key.
- If the server supports cancellation, send a cancel signal while still verifying final state.
- Never automatically create a new operation for the same intent merely because the first attempt timed out.

Cancellation must propagate across layers to stop work that is no longer needed. If a request's deadline has expired, lower layers must not continue retrying simply because local policy still has attempts left. Stop or transition to an explicit background state if the operation already started and cannot be safely cancelled.

## 14. Observing Total Attempts and Retry Amplification

To detect multi-layer retries, record telemetry linked to each original request:

- Correlation ID or trace ID across services.
- Attempt number at each layer.
- Local retry count and total attempts reaching dependencies.
- Retry reason, error category, and wait duration.
- Initial deadline and remaining time.
- States of circuit breakers, rate limiters, and bulkheads.
- Success rate after retries versus first-attempt success.

A useful metric is the retry ratio:

\[
retry\ ratio = \frac{retry\ attempts}{initial\ attempts}
\]

You can also track the amplification factor:

\[
amplification = \frac{downstream\ attempts}{original\ operations}
\]

If an average original request generates more downstream calls than expected, audit retry policies across all layers and SDKs. Logs must distinguish initial attempts from retry attempts; logging only "request failed" is insufficient to diagnose a retry storm.

Alerts can trigger on rapidly rising retry ratios, average attempts per operation exceeding thresholds, frequent circuit breaker openings, growing queue backlogs, or deadlines expiring before reaching dependencies.

## 15. Common Mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Every layer sets `maxAttempts` independently | Call count multiplies across layers | Designate a retry-owning layer per operation |
| Ignoring retries inside SDKs | Actual total attempts exceed app configuration | Audit and configure library retry settings |
| Retrying every exception | Retries input, permission, and business errors | Classify recoverable errors |
| Retrying timeouts without idempotency | Side effects may execute multiple times | Use idempotency keys or status lookups |
| Setting per-call timeouts only | Total latency exceeds caller tolerance | Propagate deadlines and budgets |
| Immediate retries | Many clients resend simultaneously | Exponential backoff and jitter |
| Retrying while circuit breaker is open | Generates wasted load and fast failures | Check breaker before each attempt |
| Holding threads in `sleep` under overload | Exhausts threads and connections | Asynchronous retries or scheduler |
| Consumer both retries and requests broker redelivery | Processing attempts grow unexpectedly | Pick one retry owner per stage |
| Not measuring attempts per original request | Amplification goes undetected | Correlation IDs and attempt metrics |

## 16. Process for Designing Controlled Retries

When reviewing a flow that includes retries, follow this sequence:

1. **Map the full call chain.** Document client, gateway, application service, adapter, SDK, broker, and dependency.
2. **List all existing retry policies.** Include hidden retries in HTTP clients, SDKs, service meshes, load balancers, and brokers.
3. **Compute maximum total attempts.** Distinguish retries from attempts; check for nested retry loops.
4. **Pick a retry owner.** Identify the layer with enough context about errors, idempotency, and deadlines.
5. **Classify errors.** Retry only recoverable transient errors; handle business and data errors per contract.
6. **Propagate deadlines and budgets.** Do not start attempts without sufficient time or budget left.
7. **Add backoff, jitter, and caps.** Honor `Retry-After` when present and avoid synchronized retries.
8. **Protect dependencies.** Combine circuit breakers, bulkheads, rate limits, and load shedding.
9. **Ensure repeat safety.** Use idempotency keys, inboxes, or status lookups for unknown-outcome operations.
10. **Test intentionally with faults.** Simulate timeouts, 429/503, crashes, nested retries, and slow dependency recovery.
11. **Observe production.** Monitor retry ratios, amplification factors, deadline exhaustion, and DLQ/backlog.

Review checklist:

- Do you know every place in the call chain that retries?
- Do any SDKs or proxies perform hidden retries?
- Have maximum total attempts been calculated end-to-end?
- Does each operation have a clear retry-owning layer?
- Are attempts distinguished from retries?
- Are retries restricted to appropriate errors and repeat-safe operations?
- Are deadlines and retry budgets propagated across boundaries?
- Are backoff, jitter, circuit breakers, and concurrency limits properly configured?
- Are clear policies defined for unknown-outcome timeouts and cancellation?
- Can metrics correlate attempts back to the original request?

## 17. Conclusion

Multi-layer retries can multiply calls to a dependency by the product of attempts at every layer. When a dependency is slow or overloaded, retry storms increase load, hold resources longer, and prolong incidents. Therefore, retry must be treated as a policy spanning the entire call chain rather than a local utility any layer can toggle arbitrarily.

Explicitly assign a retry-owning layer per operation type, account for hidden SDK and proxy retries, propagate deadlines alongside retry budgets, classify errors, and apply backoff with jitter. Circuit breakers, bulkheads, rate limits, and idempotency protect distinct boundaries. When these mechanisms are coordinated and observed per original request, the system can recover from transient faults without amplifying its own load.

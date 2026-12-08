# Bounded Retries, Exponential Backoff, and Jitter

## 1. Goals and Context

In distributed systems, a request can fail transiently due to flaky networks, a dependency restarting, reset connections, or temporary server overload. A **retry** is re-executing an operation after an error judged likely to recover. Retries are helpful when faults are short-lived; used indiscriminately, they increase latency, amplify load, and can even trigger duplicate side effects.

Three mechanisms should be combined:

- **Bounded retry:** cap both the number of attempts and total wait time.
- **Exponential backoff:** after each transient error, increase the wait interval exponentially up to a ceiling.
- **Jitter:** randomize the wait duration so multiple clients do not re-send simultaneously.

The goal of a retry policy is to increase the probability of safely completing an operation **within its allowed time budget**, while protecting backend systems.

### Intuitive Example

An order API calls an inventory check service. The inventory service returns HTTP 503 during a rolling deployment. Retrying after a short pause may succeed. However, if 2,000 requests all retry immediately, the recovering service gets hit by another massive wave of load. Backoff slows the call rate; jitter spreads those calls out over time.

## 2. Deciding Whether to Retry

Only retry when all of the following hold simultaneously:

1. **Recoverable error:** e.g., transient timeout, connection reset, 502/503/504, or 429 per API policy. Bad input data, missing permissions, or non-existent resources generally do not fix themselves.
2. **Safe-to-repeat operation:** either the operation is idempotent, or the server enforces duplicate-execution protection.
3. **Budget remaining:** attempts remain, the deadline has not passed, and enough time remains for the wait plus a meaningful attempt.
4. **No stop signal:** the caller has not canceled, the thread is not interrupted, the circuit breaker is not open, and the service has not signaled to stop.

Suggested guide for HTTP APIs (the specific API contract always takes precedence):

| Scenario | Retry? | Conditions / Explanation |
|---|---|---|
| HTTP 200–299 | No | Success, done |
| HTTP 400/401/403/404/422 | Usually no | Bad request, missing auth/permissions, or missing resource |
| HTTP 408 | Maybe | Request timeout; must consider idempotency and server-side processing state |
| HTTP 409 | Depends on API | Only retry if conflict is genuinely transient and a state-refresh strategy exists |
| HTTP 429 | Usually yes | Respect `Retry-After` and rate limits |
| HTTP 500 | Depends on API | May be a persistent internal error; do not blindly retry every 500 |
| HTTP 502/503/504 | Usually yes | Temporary upstream error, unavailability, or gateway timeout |
| Network timeout/reset | Maybe | Do not assume the server did not execute the request |
| Validation/business error | No | Fix the data or handle business logic instead of repeating |

With gRPC, codes like `UNAVAILABLE` and sometimes `RESOURCE_EXHAUSTED` may be retried per contract; `INVALID_ARGUMENT` and `PERMISSION_DENIED` generally should not. `DEADLINE_EXCEEDED` requires checking the overall time budget and the risk that the server already completed the operation.

**Key rule:** "Not receiving a response" does not mean "the server did not execute the operation." Timing out after sending a payment command is the classic scenario requiring deduplication protection.

## 3. Bounded Retries: Two Limits Must Go Together

A minimal policy requires these parameters:

| Parameter | Meaning | Example |
|---|---|---|
| `maxAttempts` | Total number of calls, **including the first attempt** | 4 attempts = 1 initial call + up to 3 retries |
| `baseDelay` | Base wait time after the first failure | 200 ms |
| `maxDelay` | Cap for a single backoff interval | 2 seconds |
| `totalBudget/deadline` | Total time for the whole operation, including calls and waits | 5 seconds |
| `perAttemptTimeout` | Maximum timeout for each individual call | 1 second |
| `retryablePredicate` | Function deciding which errors qualify for retry | Timeout, 503, eligible 429 |

Do not set `maxAttempts` alone. Four requests that can each hang for 30 seconds will far exceed a 5-second deadline. Conversely, having only a deadline without capping attempts can cause rapid-fire retries when errors return immediately.

For example, an endpoint must respond within 3 seconds. If the first attempt already spent 2.8 seconds, waiting for a 1-second backoff is pointless. End with a contextual error instead of blowing past the deadline. When the caller cancels the request, cancel any pending timers and retries too.

**Set the deadline at the business boundary:** HTTP requests, RPCs, queues, and sub-services must fit within the parent operation's budget; a sub-service must not start a fresh long budget on every retry.

## 4. Exponential Backoff

With `k` as the **retry index** starting at 1 (excluding the initial call), the deterministic delay before jitter is:

~~~text
cappedDelay(k) = min(maxDelay, baseDelay × 2^(k - 1))
~~~

If `baseDelay = 200 ms` and `maxDelay = 2,000 ms`:

| Call | State | Wait Before This Attempt (Before Jitter) |
|---|---|---|
| 1 | Initial call | 0 ms |
| 2 | Retry 1 | 200 ms |
| 3 | Retry 2 | 400 ms |
| 4 | Retry 3 | 800 ms |
| 5 | Retry 4 | 1,600 ms |
| 6 | Retry 5 | 2,000 ms (capped) |

Exponential backoff gives the target service time to recover and lowers request rate during sustained errors. **`maxDelay` is not a total-duration limit**: always check the deadline before every sleep and every call.

Technical notes:

- Double using bounded arithmetic to prevent integer overflow, especially when attempt counts are large.
- Do not compute an unbounded exponent before taking `min` if the numeric type can overflow.
- Use a monotonic clock to track elapsed budget, not wall-clock differences that can jump.
- Avoid infinite retries; even after delay hits the cap, attempt count and budget must still stop execution.

## 5. Jitter: Solving Synchronized Client Retries

If 1,000 clients all receive 503 at 10:00:00 and all apply a fixed 200 ms backoff, they will return almost simultaneously at 10:00:00.200. This synchronization is called a **thundering herd**; it can overload the recovering service again. Jitter randomizes send times so requests spread out.

Three common variants, where `d` is `cappedDelay(k)`:

| Variant | Wait Calculation | Characteristics |
|---|---|---|
| Full jitter | `random(0, d)` | Strong spread; average wait around `d/2` |
| Equal jitter | `d/2 + random(0, d/2)` | Preserves at least half the wait as a floor |
| Decorrelated jitter | `min(cap, random(base, previousDelay × 3))` | Delay depends on previous wait, less synchronized, higher variance |

Here `random(a, b)` means a uniform random draw in `[a, b]`; endpoint inclusivity depends on the library and does not alter the algorithm's essence.

**Good default for many clients:** capped exponential backoff with **full jitter**, combined with `maxAttempts` and a deadline. For rate-strict APIs or those returning `Retry-After`, prioritize the server's guidance.

Full jitter example with `d = 800 ms`: client A might wait 95 ms, B waits 510 ms, C waits 734 ms. All three share the same policy without creating a traffic spike right at 800 ms.

**Jitter does not solve all overload.** With millions of clients, you also need rate limiting, concurrency limits, queues, backpressure, and circuit breakers.

## 6. Idempotency: Ensuring Retries Do Not Cause Double Effects

An **idempotent** operation produces the same resulting state whether executed once or multiple times. In HTTP, `GET` is typically a read; `PUT` is designed with idempotent semantics; `POST` typically does not guarantee idempotency. However, verify the actual implementation: a `GET` with side effects or a `PUT` sending a notification each time still carries risk when repeated.

Dangerous example:

~~~text
Client -> POST /payments (100,000 VND)
Server -> records payment successfully
Response -> times out on the return path
Client -> retries POST /payments
Server -> may charge another 100,000 VND without deduplication
~~~

How to protect creation/payment operations:

1. The client generates an **idempotency key** for one business intent, e.g., a unique payment request ID.
2. Every retry of that same intent uses **the exact same key**, never generating a new key.
3. The server persists the key, request parameters, and outcome for a defined retention period; duplicates return the stored result or equivalent state.
4. The server handles concurrent races via unique constraints/transactions; keeping keys only in a volatile cache may not suffice.
5. When the same key arrives with a different payload, the server must reject it or apply explicit rules; publish the key retention TTL.

An idempotency key does not automatically provide exactly-once execution across every component. When a flow spans databases, message brokers, and other services, you may need unique constraints, transactional outboxes, deduplication, and idempotent consumers.

For operations that cannot be proven safe to repeat, query status by request ID or move to a reconciliation step instead of blindly retrying.

## 7. Java Implementation Example: Bounded Exponential Backoff with Full Jitter

The Java snippet below uses only the standard library and illustrates a synchronous retry executor. A sample policy allows 4 max attempts, 200 ms base, 2 s cap, and 5 s total budget. The function accepts a predicate so it **only retries transient errors recognized by the application**.

~~~java
import java.util.concurrent.Callable;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.function.Predicate;

public final class RetrySupport {
    private RetrySupport() {}

    public record Policy(
            int maxAttempts,
            long baseDelayMs,
            long maxDelayMs,
            long totalBudgetMs
    ) {
        public Policy {
            if (maxAttempts < 1 || baseDelayMs < 1
                    || maxDelayMs < baseDelayMs
                    || maxDelayMs > 60_000
                    || totalBudgetMs < 1) {
                throw new IllegalArgumentException("Invalid retry policy");
            }
        }
    }

    public static <T> T execute(
            Callable<T> operation,
            Predicate<Exception> isRetryable,
            Policy policy
    ) throws Exception {
        final long startedAt = System.nanoTime();
        final long budgetNanos =
                TimeUnit.MILLISECONDS.toNanos(policy.totalBudgetMs());
        long delayMs = policy.baseDelayMs();
        Exception lastError = null;

        for (int attempt = 1; attempt <= policy.maxAttempts(); attempt++) {
            if (System.nanoTime() - startedAt >= budgetNanos) {
                if (lastError != null) throw lastError;
                throw new TimeoutException("Retry budget exhausted");
            }

            try {
                return operation.call();
            } catch (Exception error) {
                if (error instanceof InterruptedException) {
                    Thread.currentThread().interrupt();
                    throw error;
                }
                if (!isRetryable.test(error)
                        || attempt == policy.maxAttempts()) {
                    throw error;
                }

                lastError = error;
                long remainingNanos =
                        budgetNanos - (System.nanoTime() - startedAt);
                if (remainingNanos <= 0) throw error;

                // Full jitter: uniform in [0, delayMs].
                long jitterMs = ThreadLocalRandom.current()
                        .nextLong(delayMs + 1);
                long waitNanos = TimeUnit.MILLISECONDS.toNanos(jitterMs);

                // Do not sleep if doing so would exhaust the budget.
                if (waitNanos >= remainingNanos) throw error;
                try {
                    TimeUnit.NANOSECONDS.sleep(waitNanos);
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    throw interrupted;
                }

                // Capped doubling, avoiding overflow.
                delayMs = delayMs > policy.maxDelayMs() / 2
                        ? policy.maxDelayMs()
                        : Math.min(policy.maxDelayMs(), delayMs * 2);
            }
        }
        throw new AssertionError("Unreachable");
    }
}
~~~

Illustrative usage:

~~~java
RetrySupport.Policy policy =
        new RetrySupport.Policy(4, 200, 2_000, 5_000);

Result result = RetrySupport.execute(
    () -> inventoryClient.readStock(productId),
    error -> error instanceof TransientInventoryException,
    policy
);
~~~

Here `Result`, `inventoryClient`, and `TransientInventoryException` are application components defined per project. **Do not retry all `Exception`s:** a `NullPointerException`, data-mapping bug, or authentication error should be fixed, not hidden behind retries.

Limitations of this example to understand before production use:

- This executor checks the budget **between** calls, but cannot interrupt a hanging operation. HTTP/RPC clients must configure per-attempt timeouts and propagate deadlines/cancellations where supported.
- The snippet does not parse `Retry-After` from HTTP 429/503; real applications must respect this guidance before deciding on a delay.
- This is a synchronous model using `sleep`; on high-concurrency servers, consider schedulers/asynchronous retries to avoid tying up threads while waiting.
- Telemetry, distinguishing root errors from budget-exhaustion errors, and per-endpoint policies should be added.
- If `baseDelay` exceeds the total budget or the operation has nearly exhausted the deadline, the policy stops early; that is intentional.

## 8. Handling `Retry-After` and Rate Limits

The **`Retry-After`** header may be sent by servers alongside 429 or 503. Its value can be a number of seconds or an HTTP-date timestamp. Clients should parse both valid formats, guard against absurdly large values, and account for clock skew on date values.

A useful rule:

~~~text
delayByPolicy = fullJitter(cappedExponentialDelay)
delayToUse = max(delayByPolicy, validRetryAfterDelay)
if delayToUse no longer fits within deadline:
    stop / return error to caller; do not retry
~~~

If the API defines `Retry-After` as the earliest time another attempt is permitted, **do not** use jitter to shorten that wait. To spread load further, add non-negative jitter *after* the `Retry-After` boundary, provided it stays within the deadline and API contract.

When a service is persistently rate-limited, the first optimization is to **reduce request generation rate** or introduce queueing rather than increasing retries. For a client with many concurrent threads, use a shared rate limiter or service-level retry budget so threads do not consume unlimited resources together.

## 9. Retries in a Microservices Architecture

### 9.1. Avoid Retrying at Every Layer

Suppose A calls B, B calls C, and every layer allows up to 3 attempts per failed request: in the worst case, C can receive **3 × 3 = 9** calls; adding a third retry layer can raise amplification to **27**. Therefore, explicitly designate which layer owns retries.

Recommendations:

- Retry at the layer that **has sufficient error context and business safety**; other layers should return classified errors.
- Propagate **the same deadline** across child RPCs; never refresh deadlines indefinitely.
- Enforce a service/client retry budget, e.g., capping the ratio of extra retry requests relative to original requests.
- Separate policies for reads, writes, background jobs, and third-party API calls.

### 9.2. Retries and Other Resilience Mechanisms

| Mechanism | Role | Relationship to Retries |
|---|---|---|
| Timeout/deadline | Caps overly slow operations | Mandatory stopping condition |
| Circuit breaker | Fails fast when a dependency is heavily degraded | Do not retry through an open breaker |
| Rate limiter | Caps outbound request rate | Applies to both fresh requests and retries |
| Bulkhead/concurrency limit | Isolates resources so one dependency cannot exhaust threads/connections | Prevents retries from saturating pools |
| Queue + DLQ | Buffers background work and parks items that exceed attempts | Separate job retries from HTTP retries |
| Idempotency/deduplication | Prevents duplicate side effects | Core prerequisite for write operations |

With message brokers, a redelivery is already a form of retry. Configure delivery limits, delays, dead-letter queues, and idempotent consumers; do not nest unbounded retry loops inside a handler while the broker also retries unboundedly outside.

### 9.3. Sizing Limits Against Real Resources

Retries increase total work. If original requests arrive at 100/s and each adds 3 retries, the system may see up to 400 calls/s during failures. Factor in total downstream traffic, connection pools, QPS quotas, queue depth, per-request billing costs, and multi-tenant fairness.

In high-load systems, retries can be bounded by a **token budget**: each original request deposits tokens, retries spend tokens, and when tokens run out, the system prioritizes new requests. This is an additional safeguard; `maxAttempts` and per-request deadlines are still required.

## 10. A Sample Decision Flow

~~~text
Start operation with deadline
    |
    v
Call dependency with per-attempt timeout
    |
    +-- Success -----------------------------> Return result
    |
    +-- Permanent error / non-idempotent ----> Return error, do not retry
    |
    +-- Transient error
          |
          +-- Caller canceled / out of attempts /
          |   deadline expired / breaker open -> Return appropriate error
          |
          v
     Compute capped backoff + jitter
     Apply Retry-After if present
          |
          +-- Wait would exceed deadline -------> Return error
          |
          v
     Cancellable wait -> retry
~~~

Example for an inventory lookup with `maxAttempts = 4`, `base = 200 ms`, `cap = 2 seconds`:

- Attempt 1: takes 120 ms, returns 503.
- Retry 1: full jitter picks 90 ms; attempt 2 takes 150 ms, still 503.
- Retry 2: full jitter picks 310 ms in the 0–400 ms range; attempt 3 takes 100 ms and returns 200.
- Total roughly 770 ms, 3 calls; attempt 4 is skipped because attempt 3 succeeded.

This is just one random trajectory to illustrate the algorithm; actual timings vary by request and scheduler.

## 11. Observability and Operations

Every retry should emit a trace/span or structured event containing: operation/dependency, `attemptIndex`, `maxAttempts`, `errorClass`/`statusCode`, `chosenDelayMs`, `elapsedMs`, `remainingBudgetMs`, and final outcome. **Never log tokens, payment details, or sensitive payloads** just to debug retries.

Track at minimum:

- Percentage of requests that retried and average/p95 retries per operation.
- First-attempt success rate vs. recovered-by-retry rate; exhausted-attempts and deadline-exceeded rates.
- End-to-end p50/p95/p99 latency, not just single-RPC latency.
- Actual QPS to the dependency, 429/503 counts, saturation, and queue depth.
- Rejections by circuit breaker, rate limiter, and retry budget.

A rising "recovered-by-retry" rate can indicate both that resilience is working and that a dependency is degrading. Retries must not hide the underlying error: preserve or attach the most recent root cause and classified error code in returned metadata.

When a dependency is already overloaded, the right action may be reducing concurrency, enabling load shedding, or temporarily pausing retries; raising `maxAttempts` usually worsens the incident.

## 12. Testing Retry Policies

Use a fake clock/fake sleeper and a controllable random number generator to test logic deterministically without waiting in real time. Test these scenarios:

| Scenario | Expected Result |
|---|---|
| Succeeds on first attempt | Exactly 1 call, no sleep |
| 2 transient errors then success | 3 calls, 2 valid wait intervals |
| Permanent error (e.g., 400) | Stops immediately, zero retries |
| Continuous transient errors | Stops at `maxAttempts`, no extra attempts |
| Deadline expires between attempts | Stops even if `maxAttempts` has not been reached |
| Backoff reaches `maxDelay` | Delays never exceed the cap |
| Full jitter across many clients | Delays lie in `[0, cappedDelay]` and spread across samples |
| Valid `Retry-After` present | Does not call before the server-specified time |
| Caller cancels or thread interrupted | Stops waiting and preserves cancellation/interrupt state |
| Timeout after successful write | No duplicate payment/order created |
| Retries at layers A, B, C | Does not multiply calls beyond the designed budget |

Supplement with fault injection via proxies/stubs generating timeouts, 429, 503, connection resets, and dependency recovery simulations. Under high load, inspect retry timestamp histograms to catch synchronized spikes. Never write tests that only assert "retried 3 times" while ignoring deadlines or idempotency.

## 13. Common Design Mistakes

1. **Unbounded retries:** exhaust connections, threads, and quotas; require `maxAttempts`, deadlines, and retry budgets.
2. **Immediate retries:** pile load onto a weakening dependency; add backoff.
3. **Backoff without jitter:** clients synchronize into traffic waves; add jitter.
4. **Retrying every exception:** masks programming, data, or auth bugs; classify errors explicitly.
5. **Retrying `POST` without deduplication:** causes duplicate transactions; use idempotency keys and server-side constraints.
6. **Ignoring `Retry-After`:** triggers repeated 429s and quota violations.
7. **Retrying at multiple layers:** multiplies requests exponentially; establish a single retry owner.
8. **Enforcing only per-attempt timeouts:** total duration blows past SLOs; enforce an end-to-end deadline.
9. **Blocking threads with `sleep` under high load:** drains worker pools; consider async schedulers.
10. **Not measuring extra requests:** retries silently push dependencies into overload; track metrics and centralize limits.

## 14. Pre-Production Design Checklist

- [ ] Listed retryable and non-retryable errors per dependency contract?
- [ ] Verified operations are idempotent or protected by durable deduplication?
- [ ] `maxAttempts` includes the first attempt and has an operation-wide deadline?
- [ ] Per-attempt timeouts, request cancellation, and interrupts propagate properly?
- [ ] Backoff grows exponentially with a cap and jitter?
- [ ] HTTP 429/503 `Retry-After` headers respected with proper timing?
- [ ] Chosen a single retry-owning layer and controlled total outbound traffic?
- [ ] Added rate limits, circuit breakers, or concurrency limits where needed?
- [ ] Metrics/traces distinguish `success-first-try`, `recovered-by-retry`, and `exhausted`?
- [ ] Tested transient errors, permanent errors, timeout-after-side-effect, concurrent load, and budget exhaustion?

## 15. Takeaways

**A good retry is justified, safe, bounded, and observable.** Exponential backoff gives systems time to recover; jitter keeps clients from piling up in lockstep; `maxAttempts` and deadlines protect user experience and resources. For writes, idempotency is inseparable from retrying. When errors persist or system load is climbing, knowing **when to stop retrying** is just as important as knowing how to retry.

Key terms to master: transient failure, bounded retries, per-attempt timeout, end-to-end deadline, capped exponential backoff, full/equal/decorrelated jitter, thundering herd, idempotency key, `Retry-After`, retry budget, circuit breaker, and backpressure.

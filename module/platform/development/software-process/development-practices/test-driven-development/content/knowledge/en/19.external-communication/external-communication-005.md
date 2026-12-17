# Testing Timeouts, Retries, and Duplicate Side Effects

When an application calls an external service, results do not always arrive immediately or unambiguously. The network may be slow, the server may be overloaded, the connection may drop, and the response may be lost. The application must decide when to stop waiting, which errors can be retried, and how to prevent executing the same effect multiple times.

These three concerns are closely intertwined:

- **Timeout:** the limit on how long the application waits for an external operation.
- **Retry:** re-executing an operation when encountering an error considered transient.
- **Idempotency:** ensuring multiple submissions of the same logical request do not produce unintended multiple business effects.

In Test-Driven Development (TDD), all three behaviors must be tested. A timeout can occur after the server has already completed the work while the response has not reached the client. If the client automatically resends a transaction-creation request, the system could charge the customer twice. Therefore, tests must verify not only call counts, but also business outcomes and how the system handles repeated requests.

Code examples use Java 17+ and JUnit 5; some domain or adapter types are defined nearby to keep focus on timeout, retry, and idempotency policies.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish connection timeout, response timeout, and total operation deadline.
- Design bounded timeout policies and test how the application behaves when time runs out.
- Determine which errors are retryable, which should not be retried, and the maximum attempt count.
- Test backoff, jitter, `Retry-After`, and stopping retries when a deadline expires.
- Explain why a timeout does not prove the server-side operation did not occur.
- Use idempotency keys to protect side-effecting operations against duplicate requests.
- Write JUnit tests with a fake clock, fake sleeper, stub transport, and stateful test doubles.
- Turn flaky errors into stable regression tests inside the Red–Green–Refactor cycle.

## 1. Why External Communication Needs Timeouts

An outbound call can be delayed by DNS, connection establishment, TLS handshake, network transit, server queuing, business processing, or response transmission. If the application waits indefinitely, threads, connections, or other resources can stay occupied for too long. When many requests stall together, the system can exhaust threads and connection pools and stop serving even healthy requests.

A timeout bounds waiting time and lets the application transition to a defined behavior: returning an error, using fallback data, canceling the work, or retrying if policy permits.

### Common Timeout Types

| Timeout Type | What It Limits | Example |
|---|---|---|
| Connection timeout | Time to establish a connection to the server | Cannot connect to the host within the allowed time |
| Read/response timeout | Time waiting for response data after connecting | Server receives the request but does not send a response in time |
| Request timeout | Maximum time for a single request per client API | HTTP client stops waiting when the request exceeds the limit |
| Total deadline | Total time allowed for the whole workflow, including multiple attempts and backoff | Checkout must finish or fail within 3 seconds |

Timeout names and behavior vary by library. Some clients have per-phase timeouts; others have an overall request timeout. Read your library's semantics carefully, because a `readTimeout` does not necessarily bound DNS resolution or connection pool wait time.

### Single-Attempt Timeout and Total Deadline Are Not the Same

Suppose an operation is allowed to run for at most 5 seconds, can try up to three times, and waits 500 ms between attempts. If each attempt is configured with a 5-second timeout, total elapsed time can far exceed 5 seconds.

The total deadline must account for:

- Preparation time and waiting for resources.
- Duration of each attempt.
- Backoff intervals between attempts.
- Result processing and cleanup time.

Each attempt should receive the remaining time budget from the deadline. Do not start a new attempt if remaining time is insufficient or the deadline has expired.

## 2. A Timeout Does Not Mean the Server-Side Operation Did Not Happen

This is the most critical point when testing communication with side effects. The client may send a request, the server executes it successfully, and the response is lost or arrives after the client's timeout expires.

Payment example:

1. Client sends a request to charge 250,000 VND.
2. Provider receives the request and records the transaction as successful.
3. Response is delayed or lost in transit.
4. Client hits its timeout and receives `PaymentTimeoutException`.
5. Client does not know whether the transaction succeeded.

If the client assumes a timeout means "the payment definitely did not happen" and sends a fresh request with a new identifier, the customer could be charged twice.

### Distinguishing Three Result States

| State | Meaning | Potentially Appropriate Handling |
|---|---|---|
| Confirmed success | Client received a valid success response | Record the result and do not resend the operation |
| Confirmed failure | Server returned a rejection or error with clear semantics | Handle by error type; usually do not retry business errors |
| Unknown outcome | Timeout or disconnect after the request may have reached the server | Query status or retry with the same idempotency key per contract |

A network error before the request is sent can indicate the operation never reached the server, though not every library provides enough evidence to distinguish this reliably. Design for the conservative case: if you do not know whether the server processed the request, treat the outcome as unknown.

## 3. Determining Which Errors May Be Retried

Retries help overcome transient failures, but retrying the wrong error type can amplify load, prolong outages, or duplicate a business effect. Policy must specify retryable conditions clearly.

### Typically Transient Errors

- Timeouts or dropped connections, if the operation can be retried safely.
- HTTP `429 Too Many Requests`, following `Retry-After` guidance and application limits.
- Certain `5xx` codes such as `502`, `503`, or `504`, depending on the provider contract.
- Explicitly classified transient database or message broker errors.
- Throttling or service-unavailable errors likely to recover on their own.

### Errors That Typically Should Not Be Retried Automatically

- Invalid input data (`400`, validation errors).
- Unauthenticated or unauthorized (`401`, `403`) if credentials are not refreshed.
- Resource not found (`404`) when it is a final business outcome.
- Business conflict (`409`) requiring the caller to change its decision.
- Explicit transaction declines such as insufficient funds or card declined.

HTTP codes are only hints; the provider's contract decides. A `404` can be transient in an eventual consistency system, and a `500` can be returned after an operation already committed. Do not infer retryability from status numbers alone without understanding semantics.

### Retry Decision Table

| Dependency Outcome | Retry by Default? | Conditions to Consider |
|---|---|---|
| Timeout, unknown outcome | Possibly | Operation must be idempotent or have a status-lookup mechanism |
| Connection failed before sending request | Possibly | Client must be sure the request was not processed or retry is safe |
| HTTP 429 | Possibly | Respect `Retry-After`, retry budget, and deadline |
| HTTP 503 | Possibly | Allowed by provider, bounded attempts and backoff |
| HTTP 400 due to bad data | No | Fix input before resending |
| HTTP 401 | Not in an unbounded loop | Refresh credentials per policy before considering a single retry |
| Explicit payment decline | No | Return the business result to the user |
| Unclassified error | Avoid by default | Verify contract and classify before retrying |

## 4. Bounding Attempts and Wait Times

Retries must be bounded. If every error spawns new calls without stopping, a failing dependency can overload the entire system.

A policy typically defines:

- Maximum attempts, specifying whether it includes the initial call or only retries.
- Retryable error types.
- Delay between attempts.
- Total deadline.
- Handling of `Retry-After` from the provider.
- Stopping conditions when the caller cancels or the request is no longer needed.

Define `maxAttempts` clearly as the total number of calls. For example, `maxAttempts = 3` means one initial call and at most two retries.

### Exponential Backoff

Exponential backoff multiplies the wait interval after each failure. For example, starting at 200 ms and capped at 2 seconds:

| Failed Attempt | Delay Before Next Attempt |
|---|---:|
| Attempt 1 | 200 ms |
| Attempt 2 | 400 ms |
| Attempt 3 | 800 ms |
| Attempt 4 | 1,600 ms |
| Subsequent attempts | Max 2,000 ms |

Backoff reduces request frequency while a service is degraded. It needs an upper cap so delays do not grow unboundedly.

### Jitter

If many clients retry with identical delays, they can all send requests at the same instant and create a new load spike (thundering herd). Jitter adds randomness to the backoff interval to spread out retry times.

A common approach is *full jitter*: randomly choosing a wait between 0 and the capped backoff value. When testing jitter, inject the randomness source so tests can control values; never let tests depend on a global RNG.

### Retry-After

Some servers send a `Retry-After` header as either a number of seconds to wait or an HTTP date/time indicating when to retry. The client should:

- Parse the format supported by the provider properly.
- Not retry earlier than requested if the contract requires honoring the header.
- Apply the application's maximum cap.
- Not exceed the total deadline.
- Handle malformed headers according to a defined policy.

Do not ignore `Retry-After` and retry immediately on internal backoff, especially when the provider is rate-limiting traffic.

## 5. Testing Timeouts by Controlling Time

A test should not wait several seconds via `Thread.sleep` just to prove a timeout works. That slows down the suite and causes flakiness under heavy CI load. Separate deadline decision logic from real waiting, and inject a clock or time collaborator that tests can control.

### Injecting a Monotonic Time Source for Deadlines

Java provides `Clock` for wall-clock time. However, deadlines measuring elapsed duration should rely on a monotonic clock, such as `System.nanoTime()`. System wall clocks can be adjusted backward or forward, making duration measurements inaccurate. We can wrap the nano-time source in a collaborator controlled by tests.

```java
import java.time.Duration;
import java.util.function.LongSupplier;

final class Deadline {
    private final LongSupplier nanoTime;
    private final long expiresAtNanos;

    Deadline(LongSupplier nanoTime, Duration budget) {
        if (budget.isNegative()) {
            throw new IllegalArgumentException("budget must not be negative");
        }
        this.nanoTime = nanoTime;
        this.expiresAtNanos = nanoTime.getAsLong() + budget.toNanos();
    }

    Duration remaining() {
        long remaining = expiresAtNanos - nanoTime.getAsLong();
        return remaining <= 0 ? Duration.ZERO : Duration.ofNanos(remaining);
    }

    boolean isExpired() {
        return remaining().isZero();
    }
}
```

Tests use a fake nano counter to advance time without actually waiting:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.Duration;
import java.util.concurrent.atomic.AtomicLong;
import org.junit.jupiter.api.Test;

class DeadlineTest {
    @Test
    void reportsRemainingBudgetAndExpiration() {
        AtomicLong nanos = new AtomicLong(0);
        Deadline deadline = new Deadline(nanos::get, Duration.ofSeconds(3));

        assertEquals(Duration.ofSeconds(3), deadline.remaining());

        nanos.set(Duration.ofSeconds(3).toNanos());
        assertEquals(Duration.ZERO, deadline.remaining());
        assertTrue(deadline.isExpired());
    }
}
```

In production, pass `System::nanoTime`; in tests, pass `AtomicLong::get` or an equivalent fake ticker. If you need to parse `Retry-After` as an HTTP date/time, use `Clock` to interpret the calendar timestamp and convert it into a delay; still use monotonic time when measuring deadlines.

### Separating the Timer from the HTTP Transport

An HTTP adapter should accept a timeout via configuration and map client errors to errors understood by the application layer. Unit tests can use a fake transport that throws `HttpTimeoutException` or `TimeoutException` to verify mapping.

```java
interface PaymentTransport {
    PaymentResponse send(PaymentRequest request, Duration timeout)
            throws java.util.concurrent.TimeoutException;
}

final class PaymentHttpAdapter {
    private final PaymentTransport transport;
    private final Duration requestTimeout;

    PaymentHttpAdapter(PaymentTransport transport, Duration requestTimeout) {
        this.transport = transport;
        this.requestTimeout = requestTimeout;
    }

    PaymentResponse charge(PaymentRequest request) {
        try {
            return transport.send(request, requestTimeout);
        } catch (java.util.concurrent.TimeoutException ex) {
            throw new PaymentTimeoutException(ex);
        }
    }
}
```

This is a simplified adapter example; a real transport must apply the timeout to the underlying HTTP API and distinguish timeouts from other failures. Unit tests can use a fake transport to throw a timeout immediately without waiting on the network.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.time.Duration;
import java.util.concurrent.TimeoutException;
import org.junit.jupiter.api.Test;

class PaymentHttpAdapterTest {
    @Test
    void mapsTransportTimeoutToPaymentTimeout() {
        PaymentTransport transport = (request, timeout) -> {
            assertEquals(Duration.ofSeconds(2), timeout);
            throw new TimeoutException("response deadline exceeded");
        };
        PaymentHttpAdapter adapter =
                new PaymentHttpAdapter(transport, Duration.ofSeconds(2));

        assertThrows(
                PaymentTimeoutException.class,
                () -> adapter.charge(new PaymentRequest("ORD-9", 25000, "KEY-9")));
    }
}
```

This unit test confirms the timeout configuration is passed to the transport and the failure is mapped properly. It does not prove the real HTTP client cancels requests on time. That requires an integration test with a test server that delays responses, verifying the adapter raises a timeout within a margin-aware bound.

## 6. Testing Retries with a Fake Sleeper

To test backoff without slowing down the suite, extract sleeping into a dependency. In production, `Sleeper` can use `Thread.sleep` or a scheduler mechanism; in tests, a fake simply records wait durations.

```java
import java.time.Duration;

@FunctionalInterface
interface Sleeper {
    void sleep(Duration duration) throws InterruptedException;
}
```

Shared types used in the next examples are abbreviated as follows:

```java
record PaymentRequest(String orderId, long amountInCents, String idempotencyKey) {}

enum PaymentResult {
    APPROVED,
    DECLINED
}

record PaymentResponse(PaymentResult result) {}

interface PaymentGateway {
    PaymentResult charge(PaymentRequest request);
}

class TransientPaymentException extends RuntimeException {
    TransientPaymentException() {
        super("Temporary payment failure");
    }

    TransientPaymentException(String message, Throwable cause) {
        super(message, cause);
    }
}

final class PaymentTimeoutException extends TransientPaymentException {
    PaymentTimeoutException() {
        super("Payment request timed out", null);
    }

    PaymentTimeoutException(Throwable cause) {
        super("Payment request timed out", cause);
    }
}

final class PaymentDeclinedException extends RuntimeException {}

final class RetryInterruptedException extends RuntimeException {
    RetryInterruptedException(Throwable cause) {
        super("Retry wait was interrupted", cause);
    }
}
```

In this example, timeout is treated as a transient error and may be retried per policy. For payment operations, this is only safe when requests carry a provider-supported idempotency key, or the application can look up the outcome before resending.

A simple backoff policy:

```java
import java.time.Duration;

record RetryPolicy(int maxAttempts, Duration initialDelay, Duration maxDelay) {
    RetryPolicy {
        if (maxAttempts < 1) {
            throw new IllegalArgumentException("maxAttempts must be at least one");
        }
        if (initialDelay.isNegative() || maxDelay.isNegative()
                || initialDelay.compareTo(maxDelay) > 0) {
            throw new IllegalArgumentException("Invalid retry delays");
        }
    }

    Duration delayBeforeRetry(int failedAttempt) {
        Duration delay = initialDelay;
        for (int i = 1; i < failedAttempt && delay.compareTo(maxDelay) < 0; i++) {
            if (delay.compareTo(maxDelay.dividedBy(2)) > 0) {
                return maxDelay;
            }
            delay = delay.multipliedBy(2);
        }
        return delay.compareTo(maxDelay) > 0 ? maxDelay : delay;
    }
}
```

`failedAttempt = 1` means the first call just failed and we are computing the delay before the second attempt. This policy illustrates exponential backoff without jitter; if production uses jitter, move jitter generation into a separate collaborator so tests can control it.

A bounded retrying service:

```java
final class RetryingPaymentService {
    private final PaymentGateway gateway;
    private final RetryPolicy policy;
    private final Sleeper sleeper;

    RetryingPaymentService(
            PaymentGateway gateway,
            RetryPolicy policy,
            Sleeper sleeper) {
        this.gateway = gateway;
        this.policy = policy;
        this.sleeper = sleeper;
    }

    PaymentResult charge(PaymentRequest request) {
        for (int attempt = 1; ; attempt++) {
            try {
                return gateway.charge(request);
            } catch (TransientPaymentException ex) {
                if (attempt >= policy.maxAttempts()) {
                    throw ex;
                }
                try {
                    sleeper.sleep(policy.delayBeforeRetry(attempt));
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    throw new RetryInterruptedException(interrupted);
                }
            }
        }
    }
}
```

The example retries only `TransientPaymentException`. Business errors or unclassified exceptions propagate immediately. When the thread is interrupted while waiting, the code restores the interrupt flag and stops retrying. Never swallow `InterruptedException` and keep calling the service.

### Fake Sleeper Recording Wait Intervals

```java
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;

final class RecordingSleeper implements Sleeper {
    private final List<Duration> delays = new ArrayList<>();

    @Override
    public void sleep(Duration duration) {
        delays.add(duration);
    }

    List<Duration> delays() {
        return List.copyOf(delays);
    }
}
```

This fake does not sleep for real. It lets tests verify the number of waits and backoff values.

### Testing Retry Success After Transient Failures

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Duration;
import java.util.ArrayDeque;
import java.util.List;
import java.util.Queue;
import org.junit.jupiter.api.Test;

class RetryingPaymentServiceTest {
    @Test
    void retriesTransientFailureWithBoundedBackoffThenSucceeds() {
        Queue<Object> outcomes = new ArrayDeque<>(List.of(
                new TransientPaymentException(),
                new TransientPaymentException(),
                PaymentResult.APPROVED));
        PaymentGateway gateway = request -> {
            Object outcome = outcomes.remove();
            if (outcome instanceof RuntimeException error) {
                throw error;
            }
            return (PaymentResult) outcome;
        };
        RecordingSleeper sleeper = new RecordingSleeper();
        RetryPolicy policy = new RetryPolicy(
                3, Duration.ofMillis(100), Duration.ofMillis(500));
        RetryingPaymentService service =
                new RetryingPaymentService(gateway, policy, sleeper);

        PaymentResult result = service.charge(
                new PaymentRequest("ORD-10", 25000, "IDEMP-10"));

        assertEquals(PaymentResult.APPROVED, result);
        assertEquals(
                List.of(Duration.ofMillis(100), Duration.ofMillis(200)),
                sleeper.delays());
        assertEquals(0, outcomes.size());
    }
}
```

The test confirms two transient failures are retried, delays increase per policy, and the third attempt succeeds. With zero real wait time, the test runs fast and deterministically.

### Testing Stopping After Maximum Attempts

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertEquals;

@Test
void stopsAfterConfiguredMaximumAttempts() {
    int[] calls = {0};
    PaymentGateway gateway = request -> {
        calls[0]++;
        throw new TransientPaymentException();
    };
    RecordingSleeper sleeper = new RecordingSleeper();
    RetryPolicy policy = new RetryPolicy(
            3, Duration.ofMillis(100), Duration.ofMillis(500));
    RetryingPaymentService service =
            new RetryingPaymentService(gateway, policy, sleeper);

    assertThrows(
            TransientPaymentException.class,
            () -> service.charge(new PaymentRequest("ORD-11", 30000, "IDEMP-11")));

    assertEquals(3, calls[0]);
    assertEquals(2, sleeper.delays().size());
}
```

`maxAttempts = 3` makes at most three calls and two sleeps. This test guards the upper limit and prevents infinite retries.

### Testing Not Retrying Business Errors

```java
@Test
void doesNotRetryPermanentDecline() {
    int[] calls = {0};
    PaymentGateway gateway = request -> {
        calls[0]++;
        throw new PaymentDeclinedException();
    };
    RecordingSleeper sleeper = new RecordingSleeper();
    RetryingPaymentService service = new RetryingPaymentService(
            gateway,
            new RetryPolicy(4, Duration.ofMillis(100), Duration.ofSeconds(1)),
            sleeper);

    assertThrows(
            PaymentDeclinedException.class,
            () -> service.charge(new PaymentRequest("ORD-12", 50000, "IDEMP-12")));

    assertEquals(1, calls[0]);
    assertEquals(List.of(), sleeper.delays());
}
```

The test confirms an explicit decline is not resent. If the application retried this error, it would only add load and risk unintended behavior.

## 7. Using the Same Idempotency Key to Prevent Duplicate Side Effects

For side-effecting operations such as charging money, creating orders, initiating transfers, or creating shipping labels, the client should use one **idempotency key** per logical operation. The server stores the result tied to that key and recognizes resubmissions.

If the first request was processed but the response was lost, the client resends the same key. The provider can return the stored result instead of applying the effect a second time.

### Idempotency Key Rules

- One business operation has one stable key.
- Every retry of the same operation must reuse that key.
- A new operation must have a new key.
- The same key must accompany the same business payload; never reuse a key for a different payload.
- The provider must store and check keys within a well-defined scope, such as merchant account or endpoint.
- Key retention duration must be long enough relative to retry windows and post-failure client resubmissions.
- If the same key arrives with a different payload, the provider should reject it rather than guessing intent.

An idempotency key is not a fresh UUID generated on every call. If you generate a key inside the retry loop, each attempt looks like a brand-new operation and deduplication breaks down.

Idempotency does not provide absolute "exactly-once" delivery over a network. It provides at-most-once-like behavior per key within the scope, retention window, and deduplication contract promised by the provider. If a provider does not support idempotency and the client cannot query transaction status, do not automatically resend a side-effecting operation after an ambiguous timeout; transition to a reconciliation-pending state or an appropriate manual handling workflow.

### Creating the Key Once Before Retrying

```java
String idempotencyKey = keyProvider.forOperation(orderId);
PaymentRequest request = new PaymentRequest(
        orderId,
        amountInCents,
        idempotencyKey);

PaymentResult result = retryingPaymentService.charge(request);
```

`PaymentRequest` is immutable and kept unchanged across all attempts. Do not call `keyProvider` inside the retry loop. If an operation can resume after a process restart, persist the key alongside the operation record before calling the provider, or derive a stable key from a protected business identifier.

## 8. Testing Timeouts After the Server Applied the Effect

This is a vital test proving why retries need idempotency. We simulate the provider applying the transaction while the client hits a timeout. The next call with the same key must return the old result without applying the charge a second time.

### Fake Provider with Deduplication

```java
import java.util.HashMap;
import java.util.Map;

final class IdempotentFakePaymentGateway implements PaymentGateway {
    private final Map<String, PaymentResult> resultsByKey = new HashMap<>();
    private int appliedCharges;
    private boolean timeoutAfterFirstEffect;

    IdempotentFakePaymentGateway(boolean timeoutAfterFirstEffect) {
        this.timeoutAfterFirstEffect = timeoutAfterFirstEffect;
    }

    @Override
    public PaymentResult charge(PaymentRequest request) {
        PaymentResult previous = resultsByKey.get(request.idempotencyKey());
        if (previous != null) {
            return previous;
        }

        appliedCharges++;
        PaymentResult result = PaymentResult.APPROVED;
        resultsByKey.put(request.idempotencyKey(), result);

        if (timeoutAfterFirstEffect) {
            timeoutAfterFirstEffect = false;
            throw new PaymentTimeoutException();
        }

        return result;
    }

    int appliedCharges() {
        return appliedCharges;
    }
}
```

This fake records the effect before throwing a timeout. A subsequent call with the same key returns the stored result. This is a simplified model of an idempotent provider; a real implementation must persist key and result atomically, handle concurrency, and enforce expiration policies.

### Test Proving the Effect Is Applied Only Once

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Duration;
import org.junit.jupiter.api.Test;

class PaymentIdempotencyTest {
    @Test
    void retryAfterResponseTimeoutDoesNotApplyChargeTwice() {
        IdempotentFakePaymentGateway provider =
                new IdempotentFakePaymentGateway(true);
        RecordingSleeper sleeper = new RecordingSleeper();
        RetryingPaymentService service = new RetryingPaymentService(
                provider,
                new RetryPolicy(2, Duration.ofMillis(50), Duration.ofMillis(100)),
                sleeper);
        PaymentRequest sameOperation =
                new PaymentRequest("ORD-20", 75000, "IDEMP-ORDER-20");

        PaymentResult result = service.charge(sameOperation);

        assertEquals(PaymentResult.APPROVED, result);
        assertEquals(1, provider.appliedCharges());
        assertEquals(1, sleeper.delays().size());
    }
}
```

The test models the tricky scenario: the server applied the effect, but the client thinks the request failed due to a timeout. The client retries with the same request and key; the provider returns the stored result. Applied charges remain one.

### What Happens If the Key Changes?

If the retry used a new key, the fake provider would treat it as a different transaction and increment `appliedCharges` to two. You can write an additional test on the fake provider itself to illustrate this, while the service's primary test protects the required behavior: the key must remain stable across a retry.

## 9. Server-Side Idempotency Must Be Atomic

Having the client send the same key is not enough. The provider must ensure two concurrent requests carrying the same key do not both execute the effect before detecting duplication.

A typical implementation flow:

1. Receive the key alongside the payload.
2. Create or lock an idempotency record scoped to the key.
3. If the key already completed with the same payload, return the stored result.
4. If the key is in progress, wait, return an in-progress status, or provide a lookup mechanism per contract.
5. If the key already exists with a different payload, return a conflict error.
6. If the key is new, execute the effect and save the result bound to the key within an appropriate transaction boundary.

With a database, a unique constraint on the key scope prevents two requests from creating duplicate idempotency records. However, keeping an external side effect and the key record consistent may require transactions, an outbox, or dedicated coordination.

### States of an Idempotency Key

| State | Behavior on Duplicate Request |
|---|---|
| Does not exist | Create record and begin processing |
| In progress | Wait or return in-progress status per contract |
| Completed | Return the stored result |
| Failed with final result | Return the final error or allow reprocessing per published policy |
| Same key, different payload | Reject with conflict |
| Key expired | Depends on retention policy; do not assume the provider remembers old operations |

Do not assume a provider retains keys forever. If a client might retry days later, understand the retention period and look up the transaction status before resending.

## 10. Testing Ordering and Side Effects During Retries

Retries can repeat multiple operations if boundaries are drawn poorly. For instance, a workflow might:

1. Charge payment.
2. Save the order.
3. Send a confirmation email.

If the entire workflow sits inside a single retry loop, a timeout while sending the email could cause the client to rerun the payment charge. Isolate side-effecting steps with separate idempotency per operation, or design a stateful workflow capable of resuming from the last completed step.

### Retrying at the Right Boundary

Retry only the operation experiencing a transient failure, while preserving the results of completed steps. If an entire workflow must be rerun, every step must be safe to repeat or the workflow must track which steps already finished.

### Checking Call Counts per Contract

Tests can verify:

- The payment gateway is called at most the configured number of times.
- All attempts use the same idempotency key.
- Email is sent only after the payment result is confirmed.
- Payment retries do not create extra orders or unintended messages.
- A final failure does not trigger further retries after the deadline expires.

Do not assert the exact order of every internal call. Lock down ordering only where it protects a business effect, such as not sending an email before saving the order.

## 11. Combining Deadlines with Retries

A retry policy must check remaining time before each attempt and before each backoff wait. If the total deadline has 100 ms left while backoff requires 500 ms, do not sleep and then send a new request.

A simple flow:

```text
deadline = now + totalBudget
attempt = 1

while attempt <= maxAttempts:
    remaining = deadline - now
    if remaining <= 0:
        return DeadlineExceeded

    requestTimeout = min(perAttemptTimeout, remaining)
    result = callDependency(requestTimeout)

    if success or permanentFailure:
        return result

    if attempt == maxAttempts:
        return lastTransientFailure

    delay = retryPolicy.delay(attempt)
    if delay >= deadline - now:
        return DeadlineExceeded

    sleep(delay)
    attempt += 1
```

This pseudocode illustrates the decision flow. A real implementation must account for connection acquisition time, canceling in-flight requests, `Retry-After`, jitter, and whether deadlines propagate across services.

### Deadlines Must Propagate Across Layers

If an API gateway has a 3-second deadline, yet the downstream service calling a database and HTTP client both configure 10-second timeouts, the system can keep working long after the caller gave up. Passing the deadline or remaining time budget across layers tells every dependency its actual limit.

Do not configure per-layer timeouts without considering total elapsed time. The sum of timeouts and backoffs must fit within the outer operation's budget.

## 12. Testing `Retry-After`, Jitter, and Backoff Policies

Delay-producing components should be controllable in tests. Instead of using a real RNG and real clock, inject `JitterSource`, `Clock`, or `Sleeper`.

Example jitter interface:

```java
import java.time.Duration;

@FunctionalInterface
interface JitterSource {
    Duration choose(Duration upperBound);
}
```

In production, an implementation can pick a random duration between 0 and `upperBound`. In tests, a fake returns a fixed value:

```java
JitterSource fixedJitter = upperBound -> upperBound.dividedBy(2);
```

Tests can verify the policy passes the right upper bound and that the final delay stays within bounds. If `Retry-After` is present, tests should verify the application does not retry before that timestamp while still respecting the maximum deadline.

### Cases to Test

| Case | Expected Outcome |
|---|---|
| No `Retry-After` | Uses internal backoff |
| Valid `Retry-After` | Waits per guidance, bounded by cap and deadline |
| Header exceeds remaining budget | Does not start a retry if it cannot finish before the deadline |
| Malformed header | Applies defined fallback without unexpected crashes |
| Jitter returns 0 | Retry adds no extra delay beyond deterministic backoff |
| Jitter returns upper bound | Delay does not exceed cap |
| Fixed-seed RNG/jitter | Tests reproduce the same choices under identical conditions |

There is no need to assert a specific sequence of random jitter values in business tests if proving values stay within bounds is enough. Property checks are usually more resilient than asserting exact magic numbers.

## 13. Canceling Requests and Stopping Retries

A caller may cancel an operation because the user navigated away, the incoming request closed, or the deadline expired. Retry loops must respect cancellation and interruption.

Rules to define:

- Should a new attempt start after the caller cancels?
- If sleeping in backoff, can the wait be canceled?
- If a request is in flight, does the transport support cancellation?
- If the server already executed the effect before cancellation, how is the outcome queried?
- How are resources like connections, streams, and futures released?

Client-side cancellation does not guarantee the server stops processing. For side-effecting operations, idempotency keys or status-lookup APIs are still required. Never retry when the thread has been interrupted; preserve the interrupt flag so upper layers can react.

## 14. Common Retry Design Mistakes

- **Retrying every exception:** validation errors or business declines get resent repeatedly. Retry only errors classified as transient.
- **Unbounded retries:** the system keeps generating load while a provider is broken. Enforce attempt limits and deadlines.
- **Missing backoff:** clients hammer the service continuously. Apply appropriate backoff and jitter.
- **Creating a new idempotency key per attempt:** the provider treats each attempt as a distinct operation. Create the key once and keep it unchanged across retries.
- **Treating timeout as definite failure:** the operation may have completed on the server. Handle unknown outcomes via lookup or idempotency.
- **Retrying an entire workflow:** completed steps may be executed again when a later step fails. Place retries at the right boundary or build a stateful workflow.
- **Ignoring `Retry-After`:** the client may violate the provider's throttling policy. Honor the header and deadline.
- **Ignoring total deadline:** multiple timeouts and backoffs make requests drag on too long. Propagate the remaining time budget.
- **Nested multi-layer retries:** each layer multiplies calls to the layer below, causing load amplification. Define a single retry owner or share a total budget.
- **Using `Thread.sleep` in unit tests:** tests become slow and flaky. Inject a fake sleeper or controllable scheduler.
- **Assuming idempotency keys live forever:** keys can expire. Understand retention windows and provide appropriate lookup mechanisms.
- **Not logging per-attempt context:** makes it hard to distinguish one logical operation from multiple retries. Log attempt, delay, outcome, and correlation ID without exposing sensitive data.

## 15. Logging and Observing Retries in Operations

Retries should be observable as part of system behavior. Useful logs and metrics can include:

- Dependency or operation name, without secrets.
- Current attempt number and maximum attempts.
- Error type that triggered the retry.
- Backoff duration and `Retry-After` source if present.
- Remaining deadline budget.
- Final outcome: success, final failure, deadline exceeded, or canceled.
- Correlation ID or operation ID to link logs across layers.

Never log tokens, card details, passwords, or full sensitive payloads. Idempotency keys must also follow system security and logging policies; if needed for tracing, log a truncated or hashed form.

Metrics can surface a degrading provider early: retry rate, average attempts, timeout rate, deadline-exceeded count, and `429/503` response counts. Rising retry rates can signal an incident even while overall success rates remain high.

## 16. TDD Workflow for Timeouts, Retries, and Side Effects

When adding an external integration, you can develop in this sequence:

1. **Describe happy-path behavior:** define the external effect and the result the user receives.
2. **Write timeout tests:** simulate a non-responsive dependency and assert the application returns a timeout outcome per contract.
3. **Write retry tests:** simulate transient failures followed by success; assert call counts and backoff.
4. **Write terminal failure tests:** simulate non-retryable failures or exceeding max attempts; assert the system stops.
5. **Write idempotency tests:** simulate the server applying the effect while the client times out; assert the retry uses the same key and does not duplicate the effect.
6. **Write deadline/cancellation tests:** assert no new attempts start when time expires or the caller cancels.
7. **Implement minimal code:** add timeouts, retry policy, and idempotency at appropriate boundaries.
8. **Test the real adapter:** use a test server or broker to verify timeouts and protocol wiring are configured properly.
9. **Refactor:** extract policy, transport, and time handling if needed; rerun all relevant tests.

### A Minimal Payment Test Set

| ID | Scenario | Behavior to Protect |
|---|---|---|
| PAY-01 | Provider responds with success | Return success result, no retry |
| PAY-02 | Provider explicitly declines | Return declined result, single call only |
| PAY-03 | Timeout before knowing outcome | Return timeout or look up status per contract |
| PAY-04 | Transient failure then success | Bounded retry with backoff |
| PAY-05 | Repeated transient failures | Stop at `maxAttempts` |
| PAY-06 | Server charged payment, response lost | Retry with same key, only one business effect |
| PAY-07 | Same key with different payload | Provider rejects with conflict |
| PAY-08 | Deadline expires during backoff | Send no further requests |
| PAY-09 | Caller cancels | Start no new retry and clean up resources |
| PAY-10 | Provider returns `Retry-After` | Honor requested wait within deadline bounds |

You do not need to write every test upfront in one change. Pick one small behavior, confirm Red, implement Green, and expand incrementally across risk scenarios.

## 17. External Communication Testing Checklist

Before finalizing an integration with timeouts or retries, verify:

- [ ] Connection and response timeouts are understood accurately for the library in use.
- [ ] A total deadline exists for the overall operation if business needs a time limit.
- [ ] Each attempt uses a timeout that does not exceed the remaining budget.
- [ ] Retryable and non-retryable errors are clearly classified.
- [ ] `maxAttempts` has a clear meaning and cannot cause an infinite loop.
- [ ] Backoff is capped; jitter is used when needed to reduce synchronized retries.
- [ ] `Retry-After` is handled per the provider contract.
- [ ] No retries occur after the deadline expires or the caller cancels.
- [ ] Thread interruption is preserved and never swallowed.
- [ ] Side-effecting operations use a stable idempotency key across all retries.
- [ ] Same key with a different payload is handled explicitly.
- [ ] The provider persists keys and results safely under concurrent requests.
- [ ] Tests cover the case where the server executed the effect but the response timed out.
- [ ] Unit tests use a fake clock/sleeper/transport instead of real waits.
- [ ] Integration tests verify the adapter enforces real timeouts and protocol behavior.
- [ ] Logs and metrics record attempts, delays, and outcomes without leaking secrets.

Timeouts, retries, and idempotency must be designed together. Timeouts bound wait time; retries recover from transient failures; idempotency protects business effects when the same request is sent multiple times. In TDD, control time and dependencies with test doubles, make retry policies explicit, simulate lost responses after server execution, and keep one idempotency key throughout the operation. These tests keep the application responsive within bounds, prevent duplicate effects, and maintain stable behavior when external communication is unreliable.

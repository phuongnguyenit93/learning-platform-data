# Testing Retries, Delays, and Attempt Limits

In asynchronous systems, a task may fail transiently because an external service is overloaded, a connection drops, or a resource is not yet ready. A retry mechanism allows re-executing the work after a delay. If the design does not bound the number of attempts and wait durations, the system can create infinite loops, overwhelm an already struggling service, or cause tests to depend on real time.

Test-Driven Development (TDD) helps describe retry policies using executable examples: which errors are retried, which failed attempts are permitted another try, how wait delays grow, and when to stop. To keep tests fast and deterministic, separate the retry policy from the real scheduler. Test the policy with pure values; test orchestration with a scheduler that records scheduled work and lets tests trigger callbacks on demand.

This lesson belongs to the **Asynchronous Processing** chapter of the `SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT` module. It focuses on defining attempt counts, distinguishing transient errors from permanent errors, calculating backoff, testing delays without `Thread.sleep()`, and verifying that tasks stop at the limit.

## Clarifying Attempts vs. Retries

Before writing code, agree on what "number of attempts" means. In this article, **maxAttempts is the total number of invocations of the task, including the first call**. Therefore:

- `maxAttempts = 1`: runs once only, no retries.
- `maxAttempts = 3`: at most three invocations; after the first call, at most two retries.
- If the third attempt still fails, the system reports the final failure and does not schedule a fourth attempt.

Some libraries or docs use `maxRetries` to mean the number of retries after the initial attempt. The two naming conventions are not identical. If an API uses `maxRetries = 3`, total invocations may be four. Document the definition clearly in property names, documentation, and tests to avoid off-by-one errors.

| Term | Meaning in this article | Example when limit is 3 |
|---|---|---:|
| Attempt | One invocation of the task, including the first | At most 3 |
| Retry | A re-invocation following a failed attempt | At most 2 |
| Failed attempt | An invocation that ended in an error | Attempt 1, 2, or 3 |
| Exhausted | All permitted invocations have been used | After attempt 3 fails |

Explicitly test boundaries in both success and failure cases. If the first attempt succeeds, there are no retries. If all invocations fail, total executions must not exceed `maxAttempts`.

## Retry Only Recoverable Errors

Not every error should be retried. A transient error may disappear after waiting; an error caused by invalid data or business rules rarely changes simply by calling again.

| Error category | Examples | Common handling approach |
|---|---|---|
| Transient | Timeout, connection reset, HTTP 503, temporary rate limit | May retry per policy and limits |
| Permanent due to input | Missing customer ID, malformed data, HTTP 400 | Do not retry unless input changes |
| Unauthorized | User lacks permission, HTTP 403 | Usually stop and return failure |
| Conflict needing special handling | Stale data version, optimistic lock conflict | May retry after re-reading and recomputing, per contract |
| Unknown outcome status | Timeout after sending a payment command, unclear whether recipient processed it | Requires idempotency or status lookup before resending |

Classification should rely on exception types, error codes, or stable business context, not on catching every `Exception` and retrying. Retrying an invalid-data request only adds load and delays error reporting.

In particular, a timeout does not always mean the operation never happened. For instance, a client sends a charge request and loses connection before receiving a response; the payment provider may already have charged successfully. Resending unconditionally can create duplicate transactions. Operations with side effects need an idempotency key, unique request ID, or status lookup before retrying.

## Choosing a Backoff Policy

If retries happen immediately, many tasks may keep hitting an overloaded service and worsen the outage. Delays give the service breathing room to recover. Common strategies include:

| Strategy | Calculation | Characteristics |
|---|---|---|
| Fixed delay | Same wait interval every time | Simple, predictable |
| Linear backoff | Wait interval grows linearly with failed attempts | Grows slowly and steadily |
| Exponential backoff | Wait interval grows exponentially | Reduces call frequency during prolonged outages |
| Bounded exponential backoff | Grows exponentially but capped at a maximum | Prevents wait times from growing unbounded |
| Backoff with jitter | Adds randomness to wait intervals | Reduces synchronized retry bursts from many clients |

With basic exponential backoff, if `initialDelay` is the wait after the first failure and the multiplier is 2, we have:

\[
d_n = \min(d_{max}, d_0 \times 2^{n-1})
\]

Where `n` is the 1-based index of the failure that just occurred, `d0` is the initial delay, and `dmax` is the maximum cap. For example, with 100 ms and a 500 ms cap, wait intervals are 100 ms, 200 ms, 400 ms, 500 ms, 500 ms, ...

Do not confuse delay duration with task execution duration. If the second invocation takes 300 ms and then waits 200 ms, total elapsed time from the first call to the third call also includes processing time and scheduler overhead. Policy tests only need to verify the requested wait duration; integration tests observe real scheduler execution over time.

## Isolating Retry Policy as an Independent Component

A policy should decide two things: whether the current error should be retried, and if so, how long to wait. It should not spawn threads or invoke timers itself.

Java example:

```java
import java.time.Duration;
import java.util.Objects;
import java.util.function.Predicate;

public final class RetryPolicy {
    private final int maxAttempts;
    private final Duration initialDelay;
    private final Duration maxDelay;
    private final Predicate<Exception> retryable;

    public RetryPolicy(
        int maxAttempts,
        Duration initialDelay,
        Duration maxDelay,
        Predicate<Exception> retryable
    ) {
        if (maxAttempts < 1) {
            throw new IllegalArgumentException("maxAttempts must be at least one");
        }
        if (initialDelay.isNegative() || maxDelay.isNegative()) {
            throw new IllegalArgumentException("delays must not be negative");
        }
        if (maxDelay.compareTo(initialDelay) < 0) {
            throw new IllegalArgumentException("maxDelay must be >= initialDelay");
        }

        this.maxAttempts = maxAttempts;
        this.initialDelay = initialDelay;
        this.maxDelay = maxDelay;
        this.retryable = Objects.requireNonNull(retryable);
    }

    public boolean shouldRetryAfter(int failedAttempt, Exception error) {
        if (failedAttempt < 1 || failedAttempt > maxAttempts) {
            throw new IllegalArgumentException("failedAttempt is outside the attempt range");
        }
        return failedAttempt < maxAttempts && retryable.test(error);
    }

    public Duration delayAfterFailure(int failedAttempt) {
        if (failedAttempt < 1) {
            throw new IllegalArgumentException("failedAttempt must be at least one");
        }

        int shift = Math.min(failedAttempt - 1, 30);
        long multiplier = 1L << shift;
        try {
            Duration calculated = initialDelay.multipliedBy(multiplier);
            return calculated.compareTo(maxDelay) > 0 ? maxDelay : calculated;
        } catch (ArithmeticException overflow) {
            return maxDelay;
        }
    }
}
```

`failedAttempt = 1` means the first invocation just failed; `delayAfterFailure(1)` returns the wait time before the second invocation. `shouldRetryAfter(3, error)` always returns `false` when `maxAttempts = 3`, even if the error is recoverable.

Example creating a policy that retries only I/O errors:

```java
RetryPolicy policy = new RetryPolicy(
    3,
    Duration.ofMillis(100),
    Duration.ofMillis(500),
    error -> error instanceof java.io.IOException
);
```

Injecting `Predicate<Exception>` keeps the policy from coupling directly to a specific HTTP or database library. In larger systems, the predicate can be replaced with a clearly named domain `RetryClassifier` supporting classification by error code, status code, or metadata.

## Testing the Policy with JUnit 5

Because `RetryPolicy` uses no scheduler, it can be tested directly without waiting for real time:

```java
import java.io.IOException;
import java.time.Duration;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

class RetryPolicyTest {
    private final RetryPolicy policy = new RetryPolicy(
        3,
        Duration.ofMillis(100),
        Duration.ofMillis(500),
        error -> error instanceof IOException
    );

    @Test
    void allowsRetryForTransientFailureWhileAttemptsRemain() {
        assertTrue(policy.shouldRetryAfter(1, new IOException("temporary")));
        assertTrue(policy.shouldRetryAfter(2, new IOException("temporary")));
    }

    @Test
    void stopsRetryingAfterMaximumAttempt() {
        assertFalse(policy.shouldRetryAfter(3, new IOException("temporary")));
    }

    @Test
    void doesNotRetryPermanentFailure() {
        assertFalse(policy.shouldRetryAfter(
            1, new IllegalArgumentException("invalid request")
        ));
    }

    @Test
    void increasesDelayExponentiallyAndCapsAtMaximum() {
        assertEquals(Duration.ofMillis(100), policy.delayAfterFailure(1));
        assertEquals(Duration.ofMillis(200), policy.delayAfterFailure(2));
        assertEquals(Duration.ofMillis(400), policy.delayAfterFailure(3));
        assertEquals(Duration.ofMillis(500), policy.delayAfterFailure(4));
    }

    @Test
    void rejectsAttemptNumberBelowOne() {
        assertThrows(IllegalArgumentException.class,
            () -> policy.delayAfterFailure(0));
    }
}
```

The fourth test intentionally calls `delayAfterFailure(4)` even though `maxAttempts` is 3: the delay function is an independent policy calculation, whereas whether a retry is allowed is decided by `shouldRetryAfter`. If you want the API to only compute delays within the allowed attempt count, you can bound the parameter; adjust the test example accordingly.

These tests verify calculations and limit rules. They do not prove a scheduler actually waits 100 ms or 200 ms. That is the scheduler adapter's responsibility and must be tested separately.

## Separating the Scheduler from the Coordinator

The orchestration component accepts a scheduler port. The scheduler is responsible for running a callback after a delay; the coordinator decides whether to retry and asks the scheduler to enqueue the task.

```java
import java.time.Duration;

@FunctionalInterface
public interface RetryScheduler {
    void schedule(Duration delay, Runnable task);
}
```

An illustrative coordinator uses `Callable` to perform an attempt, `Consumer` to report results, and the policy to decide retries:

```java
import java.util.Objects;
import java.util.concurrent.Callable;
import java.util.function.Consumer;

public final class RetryingExecutor {
    private final RetryPolicy policy;
    private final RetryScheduler scheduler;

    public RetryingExecutor(RetryPolicy policy, RetryScheduler scheduler) {
        this.policy = Objects.requireNonNull(policy);
        this.scheduler = Objects.requireNonNull(scheduler);
    }

    public <T> void execute(
        Callable<T> operation,
        Consumer<T> onSuccess,
        Consumer<Exception> onFailure
    ) {
        Objects.requireNonNull(operation);
        Objects.requireNonNull(onSuccess);
        Objects.requireNonNull(onFailure);
        runAttempt(operation, onSuccess, onFailure, 1);
    }

    private <T> void runAttempt(
        Callable<T> operation,
        Consumer<T> onSuccess,
        Consumer<Exception> onFailure,
        int attemptNumber
    ) {
        final T result;
        try {
            result = operation.call();
        } catch (Exception error) {
            if (policy.shouldRetryAfter(attemptNumber, error)) {
                var delay = policy.delayAfterFailure(attemptNumber);
                scheduler.schedule(
                    delay,
                    () -> runAttempt(
                        operation, onSuccess, onFailure, attemptNumber + 1
                    )
                );
            } else {
                onFailure.accept(error);
            }
            return;
        }

        onSuccess.accept(result);
    }
}
```

This coordinator runs the first attempt immediately when `execute` is called; subsequent attempts are triggered by the scheduler. Error catching wraps only `operation.call()`, not `onSuccess.accept(...)`. If the success callback throws due to its own bug, the coordinator must not mistake it for an operation error and re-run the business operation.

This example is a minimal coordinator illustrating boundaries. Production systems may also need handling for scheduler task rejection, retry cancellation, logging, tracing, overall deadlines, or context propagation. Those behaviors should be added to the contract and tested separately.

## Using a Recording Scheduler to Test Without Waiting

In unit tests, a fake scheduler stores wait durations and callbacks. The test decides when callbacks run:

```java
import java.time.Duration;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.List;
import java.util.Queue;

final class RecordingRetryScheduler implements RetryScheduler {
    private record Entry(Duration delay, Runnable task) {}

    private final Queue<Entry> pending = new ArrayDeque<>();
    private final List<Duration> recordedDelays = new ArrayList<>();

    @Override
    public void schedule(Duration delay, Runnable task) {
        recordedDelays.add(delay);
        pending.add(new Entry(delay, task));
    }

    List<Duration> recordedDelays() {
        return List.copyOf(recordedDelays);
    }

    int pendingCount() {
        return pending.size();
    }

    void runNext() {
        Entry entry = pending.poll();
        if (entry == null) {
            throw new IllegalStateException("no retry is scheduled");
        }
        entry.task().run();
    }
}
```

The fake scheduler does not measure real milliseconds. It records the wait intervals requested by the coordinator and runs callbacks only when the test calls `runNext()`. As a result, tests can verify state before and after retries without using `Thread.sleep()`.

## Testing Retry Success After Transient Failures

Suppose an operation fails twice with I/O errors and succeeds on the third attempt. Tests can verify invocation counts, wait intervals, and the final outcome:

```java
import java.io.IOException;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class RetryingExecutorTest {
    @Test
    void retriesTransientFailuresWithIncreasingDelaysThenSucceeds() {
        RetryPolicy policy = new RetryPolicy(
            3,
            Duration.ofMillis(100),
            Duration.ofMillis(500),
            error -> error instanceof IOException
        );
        RecordingRetryScheduler scheduler = new RecordingRetryScheduler();
        RetryingExecutor executor = new RetryingExecutor(policy, scheduler);
        AtomicInteger attempts = new AtomicInteger();
        List<String> successes = new ArrayList<>();
        List<Exception> failures = new ArrayList<>();

        executor.execute(
            () -> {
                int currentAttempt = attempts.incrementAndGet();
                if (currentAttempt < 3) {
                    throw new IOException("temporary failure");
                }
                return "completed";
            },
            successes::add,
            failures::add
        );

        assertEquals(1, attempts.get());
        assertEquals(List.of(Duration.ofMillis(100)), scheduler.recordedDelays());
        assertEquals(1, scheduler.pendingCount());
        assertTrue(successes.isEmpty());

        scheduler.runNext();

        assertEquals(2, attempts.get());
        assertEquals(
            List.of(Duration.ofMillis(100), Duration.ofMillis(200)),
            scheduler.recordedDelays()
        );

        scheduler.runNext();

        assertEquals(3, attempts.get());
        assertEquals(List.of("completed"), successes);
        assertTrue(failures.isEmpty());
        assertEquals(0, scheduler.pendingCount());
    }
}
```

The test confirms the first attempt runs immediately, the second runs only after the callback is triggered, and delays grow per policy. No real timer or background thread runs during the test. This is a deterministic test for coordinator and policy; the real scheduler adapter requires separate integration tests.

## Verifying the Attempt Limit When All Attempts Fail

A critical bug is retrying forever. Write a test proving total invocations never exceed the limit:

```java
import java.io.IOException;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class RetryLimitTest {
    @Test
    void stopsAfterMaximumNumberOfAttempts() {
        RetryPolicy policy = new RetryPolicy(
            3,
            Duration.ofMillis(50),
            Duration.ofMillis(200),
            error -> error instanceof IOException
        );
        RecordingRetryScheduler scheduler = new RecordingRetryScheduler();
        RetryingExecutor executor = new RetryingExecutor(policy, scheduler);
        AtomicInteger attempts = new AtomicInteger();
        List<Exception> failures = new ArrayList<>();

        executor.execute(
            () -> {
                attempts.incrementAndGet();
                throw new IOException("still unavailable");
            },
            ignored -> {},
            failures::add
        );

        assertEquals(1, attempts.get());
        assertEquals(1, scheduler.pendingCount());

        scheduler.runNext();
        assertEquals(2, attempts.get());
        assertEquals(1, scheduler.pendingCount());

        scheduler.runNext();
        assertEquals(3, attempts.get());
        assertEquals(0, scheduler.pendingCount());
        assertEquals(1, failures.size());
        assertTrue(failures.get(0) instanceof IOException);
    }
}
```

With `maxAttempts = 3`, the operation runs exactly three times: the initial attempt and two retries. After the final failure, the error callback is invoked once and no pending tasks remain. This test guards the limit more strongly than simply confirming one retry succeeds.

## Testing That Permanent Failures Are Not Retried

Errors that cannot be resolved by waiting must be passed to the error callback immediately after the first attempt:

```java
@Test
void doesNotRetryPermanentFailure() {
    RetryPolicy policy = new RetryPolicy(
        4,
        Duration.ofMillis(100),
        Duration.ofSeconds(1),
        error -> error instanceof IOException
    );
    RecordingRetryScheduler scheduler = new RecordingRetryScheduler();
    RetryingExecutor executor = new RetryingExecutor(policy, scheduler);
    List<Exception> failures = new ArrayList<>();

    executor.execute(
        () -> { throw new IllegalArgumentException("invalid order"); },
        ignored -> {},
        failures::add
    );

    assertEquals(1, failures.size());
    assertTrue(failures.get(0) instanceof IllegalArgumentException);
    assertEquals(0, scheduler.pendingCount());
}
```

If a test checks only that the error callback was invoked without confirming the scheduler has no pending tasks, permanent failures might still be retried unintentionally. Check both invocation counts and scheduled task counts.

## Testing Policy Edge Cases

Beyond normal success and failure flows, examine these cases:

- `maxAttempts = 1`: no retry may be scheduled.
- `initialDelay = 0`: does the policy allow immediate retry or must it reject the configuration?
- `maxDelay = initialDelay`: every retry has the same maximum wait.
- `maxDelay < initialDelay`: invalid configuration and should be rejected.
- `failedAttempt = 0` or negative: invalid argument.
- Large failure counts: backoff math must not overflow or produce negative durations.
- Non-retryable error: stop immediately.
- Final attempt succeeds: schedule no further retries.
- Final attempt fails: report the final error only once.

You can use parameterized tests to verify a table of wait durations:

```java
import java.time.Duration;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import static org.junit.jupiter.api.Assertions.assertEquals;

class RetryBackoffTest {
    private final RetryPolicy policy = new RetryPolicy(
        6,
        Duration.ofMillis(100),
        Duration.ofMillis(500),
        error -> true
    );

    @ParameterizedTest
    @CsvSource({
        "1, 100",
        "2, 200",
        "3, 400",
        "4, 500",
        "5, 500",
        "6, 500"
    })
    void capsExponentialDelay(int failedAttempt, long expectedMillis) {
        assertEquals(
            Duration.ofMillis(expectedMillis),
            policy.delayAfterFailure(failedAttempt)
        );
    }
}
```

Parameterized tests focus on the calculation. Separate coordinator tests confirm the policy is applied properly when executing tasks.

## Jitter and Controlled Randomness Testing

When many clients experience an outage together, exponential backoff without jitter can cause them all to retry at the exact same moment. Jitter adds randomness to wait durations to spread out load.

A simple approach is full jitter: before applying, compute the maximum backoff `cap`, then pick a random value between 0 and `cap`. For testing, do not invoke a global random generator directly. Inject a controllable random source or jitter strategy:

```java
@FunctionalInterface
interface JitterSource {
    double nextDouble();
}

final class FullJitter {
    private final JitterSource random;

    FullJitter(JitterSource random) {
        this.random = random;
    }

    Duration apply(Duration cap) {
        double sample = random.nextDouble();
        if (sample < 0.0 || sample >= 1.0) {
            throw new IllegalStateException("random sample must be in [0, 1)");
        }
        long upperBoundNanos = cap.toNanos();
        long delayNanos = (long) (sample * upperBoundNanos);
        return Duration.ofNanos(delayNanos);
    }
}
```

In tests, pass `() -> 0.5` so the result is always half the cap. In production, use an appropriate random source. The example above assumes `cap.toNanos()` does not overflow; in systems that must support very large durations, compute with overflow-safe units and numeric types.

Jitter is a separate policy. Test independently that results are non-negative, less than the cap, and vary with the injected source. Do not assert a specific random value when using a real source; control the source in unit tests.

## Handling Retry-After and Overall Deadlines

Some services return a wait hint, such as a `Retry-After` header. If the integration contract requires honoring that hint, separate parsing the header value from the scheduler and test these cases:

- Valid numeric seconds value.
- Valid HTTP-date value.
- Malformed or negative value.
- Suggested duration exceeding the system's allowed maximum.
- Server hint combined with internal retry limits.

Do not let a server-provided wait time exceed the request's overall deadline. For example, a task with only 300 ms remaining before its deadline should not schedule a retry 10 seconds later if that result will no longer be useful. Decide the policy: stop immediately, use the remaining time, or route work to another queue.

An overall deadline differs from `maxAttempts`. A task may still have attempts left yet run out of allowed time. Conversely, a task may exhaust its attempts before hitting the deadline. If the system needs both, test each limit separately as well as when both occur together.

## Idempotency Before Retrying Side Effects

A retry can repeat an operation that already succeeded on the receiving side while the response was lost. For payments, sending emails, creating orders, or issuing commands, consider idempotency:

- Use a stable idempotency key for the same business request.
- Store processed results or transaction IDs to recognize duplicate requests.
- On timeouts with unknown outcome, query status before resending if the protocol supports it.
- Distinguish retrying a safe read/idempotent operation from retrying an operation with non-repeatable side effects.
- Test that the same key never creates two unintended side effects.

A good retry test does not only count invocations. It also verifies that calling again is safe and does not corrupt business state. If the dependency supports idempotency, include the key in test data and verify the key stays unchanged across retries of the same request.

## Common Mistakes

- **Confusing maxAttempts with maxRetries:** total executions exceed the expected limit. State clearly whether the first invocation counts and test the exact total invocation count.
- **Retrying every exception:** invalid-data or permission errors are called again needlessly. Classify transient vs. permanent failures.
- **Unbounded retries:** tasks run forever and overload the system. Set an attempt limit and usually an overall deadline as well.
- **No backoff:** clients hammer a failing service in bursts. Use fixed delay or appropriate backoff, considering jitter.
- **Unbounded delay growth:** tasks wait far too long or arithmetic overflows. Set `maxDelay` and test edge cases.
- **Using `Thread.sleep()` in unit tests:** suite becomes slow and flaky. Use a recording scheduler and trigger callbacks manually.
- **Checking only the final result:** misses wrong invocation counts or wrong wait intervals. Assert attempt counts, schedule counts, and delays.
- **Not testing permanent failures:** a non-retryable error may still get rescheduled. Verify the scheduler has no pending tasks.
- **Not testing exhaustion:** tasks may schedule another attempt after the final one. Verify the error callback runs once and no retries remain.
- **Retrying non-idempotent side effects:** payments or orders get duplicated. Use idempotency keys and check status before resending.
- **Ignoring deadlines or Retry-After:** retries happen after requests lose value or contradict service guidance. Combine time bounds with retry policy.
- **Using a fake scheduler to conclude production timing is exact:** fakes only verify scheduling requests and callback order. Test the real scheduler adapter at the integration layer.

## TDD Workflow for Retries and Delays

Retry mechanisms can be developed in small cycles:

1. **Define the contract:** decide which errors are retried, how attempts are counted, delay levels, and stop conditions.
2. **Write limit tests:** verify `maxAttempts = 1` does not retry and higher limits do not exceed total allowed attempts.
3. **Red:** run tests and confirm the current policy does not satisfy them yet.
4. **Green:** implement minimal retry decision logic without real timers yet.
5. **Add backoff:** test delay values per failed attempt and the cap.
6. **Separate the scheduler:** inject a scheduler port and use a recording scheduler to verify delays and callbacks.
7. **Test failure and success paths:** test transient errors, permanent errors, success after retry, and failure after exhaustion.
8. **Add operational risks:** jitter, deadlines, Retry-After, cancellation, and idempotency if required.
9. **Refactor:** clarify names like `maxAttempts`, `failedAttempt`, `delayAfterFailure`; keep the policy independent of time adapters.

In code reviews, watch out for unbounded retry loops, `sleep()` in business logic, overly broad exception catches, uncapped delays, and side-effecting tasks lacking idempotency. These signs commonly lead to outages when external services become unstable.

## Review Checklist

- [ ] It is clearly defined whether `maxAttempts` includes the first invocation.
- [ ] Only errors classified as retryable are retried.
- [ ] Permanent failures are reported immediately with no retry scheduled.
- [ ] Wait delays are calculated according to the chosen policy.
- [ ] Backoff has a maximum cap and handles arithmetic overflow.
- [ ] Jitter is controlled via a replaceable random source if used.
- [ ] The scheduler is injected via an interface so tests do not wait for real time.
- [ ] Tests verify invocation counts, schedule counts, and wait intervals.
- [ ] Upon exhaustion, the final error is reported exactly once and no retry tasks remain.
- [ ] Side-effecting tasks have an appropriate idempotency mechanism.
- [ ] Overall deadlines and Retry-After are handled if part of the integration contract.
- [ ] Executors/schedulers and background resources have proper lifecycle management.
- [ ] Integration tests exist for the scheduler adapter or external services when needed.

## Conclusion

Testing retries must prove which errors are retried, that total invocations do not exceed limits, that delays follow policy, and that the system stops at the right time. Separating `RetryPolicy` from the scheduler lets you verify backoff and limits with JUnit 5 without waiting for real time; a recording scheduler lets tests trigger callbacks on demand to check orchestration flow. For transient errors, capped backoff with jitter reduces load; for side effects, idempotency prevents repeated operations from corrupting state. When these rules are described through small TDD examples, retry mechanisms become easier to understand, easier to control, and safer during service disruptions.

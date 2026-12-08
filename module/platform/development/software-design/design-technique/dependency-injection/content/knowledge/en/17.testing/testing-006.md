# Testing Errors, Timeouts, and Unavailable Dependencies

An object properly supplied with dependencies via its constructor can still encounter failures when using those dependencies. For example, `ShippingQuoteService` receives a valid `RateGateway`, yet the remote quoting service may **time out**, refuse connections, return invalid data, or go down mid-operation.

This is why **testing Dependency Injection (DI)** should not stop at proving “the constructor accepts the right interface.” Good DI design also lets us **replace a real collaborator with a fake exhibiting controlled failure behavior**, allowing us to verify that the service reacts properly in each abnormal scenario.

In the **Testing** chapter of the Dependency Injection module, this lesson focuses on three scenario groups:

1. **Errors:** invalid inputs, expected dependency errors, or programming bugs that must not be hidden.
2. **Timeouts:** a collaborator fails to finish within the time limit permitted by the application.
3. **Unavailable dependencies:** remote resources disconnect, refuse connections, report service unavailable, or infrastructure is not ready yet.

We will use **plain Java 17** to test with fakes without needing a DI container or mocking framework. The examples also separate **business failure decisions** from **deadline enforcement and resource management mechanisms**.

## 1. Classify Errors Before Deciding How to Handle Them

Not every exception carries the same meaning. In business applications, you should at minimum distinguish:

| Category | Example | Meaning | Typically Appropriate Response |
|---|---|---|---|
| **Invalid input** | `quantity <= 0`, missing order ID | Caller violated the input contract | Reject early; do not call remote dependencies |
| **Business data not found** | Missing product, nonexistent order | An expected business outcome | Return result or rejection per use-case contract |
| **Timeout** | Exceeded response wait limit | No timely answer; remote side may or may not have acted | Apply timeout policy; cancel/retry only if safe |
| **Unavailable dependency** | Connection refused, service unavailable | Collaborator cannot be used right now | Fail fast, return temporary error, or degrade deliberately |
| **Contract-violating response** | Negative fee, missing required field | Output from collaborator is invalid | Report integration/contract failure; do not treat as timeout |
| **Programming bug / invariant** | `NullPointerException`, corrupted internal state | Likely a bug or unprotected precondition | Preserve error signal; never catch and turn into success |

**A timeout does not prove the remote operation failed.** If a money transfer times out after sending, the server may have completed the transaction even though the client received no response. Therefore, never automatically retry every operation—especially those with side effects—without an idempotency key and reconciliation policy.

Conversely, not every error needs to bring down the whole application. A service merely showing an *estimated shipping quote* may return a **temporary estimate**, whereas a payment-charging or authorization system may need to **fail closed** and never assume success.

## 2. How Does DI Make Failure Scenarios Testable?

Without DI, a service might instantiate its own client or query a global registry:

```java
// Anti-pattern sketch: dependency created inside the use case.
final class ShippingQuoteService {
    Quote quote(QuoteRequest request) {
        RateGateway gateway = new HttpRateGateway(/* config */);
        return gateway.fetch(request);
    }
}
```

When simulating a timeout, tests would have to manipulate the network, mutate global config, or rely on a live server. Tests quickly become slow and unstable.

With constructor injection, the service knows only the contract:

```java
final class ShippingQuoteService {
    private final RateGateway gateway;

    ShippingQuoteService(RateGateway gateway) {
        this.gateway = Objects.requireNonNull(gateway, "gateway");
    }
}
```

Tests can inject different fakes:

```java
RateGateway healthy = request -> new RemoteRate(25_000L);

RateGateway timeout = request -> {
    throw new RateTimedOutException("simulated timeout");
};

RateGateway unavailable = request -> {
    throw new RateUnavailableException("simulated outage");
};
```

All three implement `RateGateway`. The variation lies in **how the collaborator responds**, not in how the service is constructed. The production composition root passes the real HTTP implementation, while tests pass lambdas or fakes.

Remember: **DI only enables swapping dependencies; the failure-handling policy still belongs in the use case or a dedicated collaborator.** A fake throwing an exception is not enough; tests must assert the result, exception, call count, and resource cleanup matching the contract.

## 3. Designing a Fallback Policy Without Masking Failures

In the example, shipping quotes have two result kinds:

- **Confirmed rate (`CONFIRMED`):** price received from `RateGateway`.
- **Estimated rate (`ESTIMATED_*`):** fallback price computed locally when the gateway times out or is unavailable.

This is a **conditional business decision**: an estimated result must be labeled as such and never presented as a confirmed rate. At final checkout, the system might require fetching a confirmed rate instead of relying on an estimate.

Expected behavior table:

| Scenario | Call Fallback? | Expected Outcome |
|---|---:|---|
| Gateway returns valid rate | No | `CONFIRMED`, exact rate from gateway |
| Gateway throws classified timeout | Yes | `ESTIMATED_TIMEOUT`, labeled as estimate |
| Gateway reports unavailable | Yes | `ESTIMATED_UNAVAILABLE`, labeled as estimate |
| Invalid request | No | Throws `IllegalArgumentException` before calling gateway |
| Gateway returns contract-violating data | Not by default | Report error instead of silently substituting another price |
| Unexpected bug inside service | No | Error must remain visible so it can be fixed |

If the fallback itself fails, never turn a failure into a fake success. For example, if the estimator returns a negative number, that is a bug in the fallback policy, not a valid quote.

**Never write `catch (Exception ignored)` or `catch (RuntimeException e)` to return a hardcoded number unconditionally.** That hides programming bugs, misconfigurations, thread interruptions, and unhandled contract changes.

## 4. Complete Java 17 Example: Classified Error Handling

Save the **entire** program below in `FailureHandlingDemo.java`. It includes the interfaces, meaningful exceptions, a service with an explicit fallback policy, and an adapter enforcing a wait deadline. No Spring, JUnit, or external libraries are needed.

```java
import java.util.Objects;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public final class FailureHandlingDemo {

    // Input data for a single quote request.
    record QuoteRequest(String zone, int weightKg) {
        QuoteRequest {
            if (!"LOCAL".equals(zone) && !"REMOTE".equals(zone)) {
                throw new IllegalArgumentException("Unknown zone");
            }
            if (weightKg <= 0) {
                throw new IllegalArgumentException(
                    "weightKg must be positive");
            }
        }
    }

    // Gateway response contract.
    record RemoteRate(long amountVnd) {
        RemoteRate {
            if (amountVnd < 0) {
                throw new IllegalArgumentException(
                    "Remote rate must not be negative");
            }
        }
    }

    enum QuoteKind {
        CONFIRMED,
        ESTIMATED_TIMEOUT,
        ESTIMATED_UNAVAILABLE
    }

    record Quote(long amountVnd, QuoteKind kind) {
        Quote {
            if (amountVnd < 0) {
                throw new IllegalArgumentException(
                    "Quote must not be negative");
            }
            Objects.requireNonNull(kind, "kind");
        }
    }

    // Infrastructure errors classified by the adapter.
    static final class RateTimedOutException extends RuntimeException {
        RateTimedOutException(String message) {
            super(message);
        }

        RateTimedOutException(String message, Throwable cause) {
            super(message, cause);
        }
    }

    static final class RateUnavailableException extends RuntimeException {
        RateUnavailableException(String message) {
            super(message);
        }

        RateUnavailableException(String message, Throwable cause) {
            super(message, cause);
        }
    }

    @FunctionalInterface
    interface RateGateway {
        RemoteRate fetch(QuoteRequest request);
    }

    @FunctionalInterface
    interface EstimatePolicy {
        long estimate(QuoteRequest request);
    }

    static final class ShippingQuoteService {
        private final RateGateway gateway;
        private final EstimatePolicy estimator;

        ShippingQuoteService(
                RateGateway gateway, EstimatePolicy estimator) {
            this.gateway = Objects.requireNonNull(gateway, "gateway");
            this.estimator = Objects.requireNonNull(
                estimator, "estimator");
        }

        Quote quote(QuoteRequest request) {
            Objects.requireNonNull(request, "request");

            try {
                RemoteRate rate = Objects.requireNonNull(
                    gateway.fetch(request),
                    "gateway must not return null");
                return new Quote(
                    rate.amountVnd(), QuoteKind.CONFIRMED);
            } catch (RateTimedOutException timeout) {
                return estimate(
                    request, QuoteKind.ESTIMATED_TIMEOUT);
            } catch (RateUnavailableException unavailable) {
                return estimate(
                    request, QuoteKind.ESTIMATED_UNAVAILABLE);
            }
        }

        private Quote estimate(
                QuoteRequest request, QuoteKind reason) {
            long amount = estimator.estimate(request);
            if (amount < 0) {
                throw new IllegalStateException(
                    "Estimator returned a negative amount");
            }
            return new Quote(amount, reason);
        }
    }

    // Adapter illustrating bounded waiting at the infrastructure boundary.
    static final class TimeoutRateGateway implements RateGateway {
        private final RateGateway delegate;
        private final ExecutorService executor;
        private final long timeoutMillis;

        TimeoutRateGateway(
                RateGateway delegate,
                ExecutorService executor,
                long timeoutMillis) {
            this.delegate = Objects.requireNonNull(
                delegate, "delegate");
            this.executor = Objects.requireNonNull(
                executor, "executor");
            if (timeoutMillis <= 0) {
                throw new IllegalArgumentException(
                    "timeoutMillis must be positive");
            }
            this.timeoutMillis = timeoutMillis;
        }

        @Override
        public RemoteRate fetch(QuoteRequest request) {
            final Future<RemoteRate> future;

            try {
                future = executor.submit(
                    () -> delegate.fetch(request));
            } catch (RejectedExecutionException rejected) {
                throw new RateUnavailableException(
                    "Rate executor is unavailable", rejected);
            }

            try {
                return future.get(
                    timeoutMillis, TimeUnit.MILLISECONDS);

            } catch (TimeoutException timeout) {
                future.cancel(true);
                throw new RateTimedOutException(
                    "Rate lookup exceeded " + timeoutMillis + " ms",
                    timeout);

            } catch (InterruptedException interrupted) {
                future.cancel(true);
                Thread.currentThread().interrupt();
                // Do not turn caller cancellation into a fallback quote.
                throw new IllegalStateException(
                    "Caller interrupted while waiting for rate",
                    interrupted);

            } catch (ExecutionException execution) {
                Throwable cause = execution.getCause();
                if (cause instanceof RuntimeException runtime) {
                    throw runtime;
                }
                if (cause instanceof Error fatal) {
                    throw fatal;
                }
                throw new RateUnavailableException(
                    "Unexpected checked gateway failure", cause);
            }
        }
    }

    public static void main(String[] args) {
        // Composition root: creates executor and supplies dependencies.
        ExecutorService ioExecutor = Executors.newFixedThreadPool(2);

        try {
            RateGateway remote = request ->
                new RemoteRate(
                    Math.addExact(
                        12_000L,
                        Math.multiplyExact(
                            request.weightKg(), 3_000L)));

            RateGateway limited = new TimeoutRateGateway(
                remote, ioExecutor, 500);

            EstimatePolicy localEstimate = request ->
                Math.addExact(
                    10_000L,
                    Math.multiplyExact(
                        request.weightKg(), 2_000L));

            ShippingQuoteService service =
                new ShippingQuoteService(
                    limited, localEstimate);

            System.out.println(
                service.quote(new QuoteRequest("LOCAL", 3)));

        } finally {
            // Demo: do not leave the thread pool alive after program exit.
            ioExecutor.shutdownNow();
        }
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac FailureHandlingDemo.java
java FailureHandlingDemo
```

Expected output when the gateway responds in time:

```text
Quote[amountVnd=21000, kind=CONFIRMED]
```

This shows the composition root choosing a concrete `RateGateway`, wrapping it with the timeout adapter, and passing both the adapter and `EstimatePolicy` to `ShippingQuoteService`. The service needs no knowledge of HTTP, executors, or connection setup.

### Reading the Responsibility Boundaries in the Example

`QuoteRequest` is **per-call input data**. Validating zone and weight has nothing to do with network calls, so it runs immediately when the request is constructed.

`RateGateway` is the **behavioral contract**. In production, an implementation can use a real HTTP client configured with connect/read timeouts. In tests, a lambda or fake can return a rate or throw a classified exception.

`TimeoutRateGateway` is an **infrastructure adapter** responsible for bounding wait time. It does not decide whether an estimate may be returned; that policy belongs to `ShippingQuoteService`.

`EstimatePolicy` is injected separately. Tests can swap it for a fake to verify **when the fallback is called**, rather than guessing where a returned number originated.

`QuoteKind` tells callers whether a rate is **confirmed** or an **estimate due to a failure**. The service never quietly substitutes a price while claiming it received a live response.

### Intentional Limitations of the Timeout Adapter

`Future.get(timeout, ...)` bounds **how long the calling thread waits for a result**, yet `future.cancel(true)` only sends an interrupt signal to the task. It **does not guarantee the underlying socket or I/O stops immediately** if the I/O code ignores cancellation or does not check interrupts. Therefore:

- For real HTTP clients, database drivers, or message clients, configure **timeouts on the client/transport itself** using its supported APIs.
- For an overall request deadline, you may need to coordinate connect timeout, read/request timeout, and remaining time budget; a single wrapper wait does not cap the entire pipeline on its own.
- Executors need policies for pool size, queue capacity, overload behavior, and shutdown. `newFixedThreadPool(2)` here has an unbounded queue; that is a **minimal illustrative choice**, not a production load-bearing default.
- `ExecutorService` is created in the composition root; `TimeoutRateGateway` merely **borrows** it, so the adapter does not close the shared executor.
- In practice, `shutdownNow()` is a best-effort cancellation request, not a guarantee that all tasks have terminated. Shutdown may need to wait with a deadline and report errors if resources fail to stop.

Crucially: **failure testing must not assume every timeout cleanly aborts the remote task**, and must not treat a timeout as proof that the remote side produced no side effect.

## 5. Testing with Fakes: Each Branch Has a Deterministic Outcome

Save `FailureHandlingCheck.java` next to the demo file. This program uses `main` and `AssertionError`, without JUnit. Tests deliberately configure fakes to throw exceptions so we can verify the **response policy** without relying on real network latency or schedulers.

```java
import java.util.concurrent.atomic.AtomicInteger;

public final class FailureHandlingCheck {
    public static void main(String[] args) {
        var request = new FailureHandlingDemo.QuoteRequest(
            "LOCAL", 2);

        AtomicInteger fallbackCalls = new AtomicInteger();
        FailureHandlingDemo.EstimatePolicy fakeEstimate = input -> {
            fallbackCalls.incrementAndGet();
            if (!"LOCAL".equals(input.zone())
                    || input.weightKg() != 2) {
                throw new AssertionError(
                    "Unexpected request passed to fallback");
            }
            return 15_000L;
        };

        // 1. Healthy path: fallback must not be called.
        AtomicInteger gatewayCalls = new AtomicInteger();
        FailureHandlingDemo.RateGateway healthy = input -> {
            gatewayCalls.incrementAndGet();
            return new FailureHandlingDemo.RemoteRate(21_000L);
        };

        var healthyService = new FailureHandlingDemo.ShippingQuoteService(
            healthy, fakeEstimate);

        var confirmed = healthyService.quote(request);
        if (confirmed.amountVnd() != 21_000L
                || confirmed.kind()
                    != FailureHandlingDemo.QuoteKind.CONFIRMED
                || gatewayCalls.get() != 1
                || fallbackCalls.get() != 0) {
            throw new AssertionError(
                "Healthy path used fallback or wrong amount");
        }

        // 2. Timeout: estimate permitted, must be labeled.
        FailureHandlingDemo.RateGateway timedOut = input -> {
            throw new FailureHandlingDemo.RateTimedOutException(
                "simulated deadline");
        };

        var timeoutService = new FailureHandlingDemo.ShippingQuoteService(
            timedOut, fakeEstimate);
        var timeoutResult = timeoutService.quote(request);

        if (timeoutResult.amountVnd() != 15_000L
                || timeoutResult.kind()
                    != FailureHandlingDemo.QuoteKind.ESTIMATED_TIMEOUT
                || fallbackCalls.get() != 1) {
            throw new AssertionError(
                "Timeout policy was not applied");
        }

        // 3. Unavailable dependency: reason must be distinct from timeout.
        FailureHandlingDemo.RateGateway unavailable = input -> {
            throw new FailureHandlingDemo.RateUnavailableException(
                "simulated outage");
        };

        var unavailableService =
            new FailureHandlingDemo.ShippingQuoteService(
                unavailable, fakeEstimate);
        var unavailableResult = unavailableService.quote(request);

        if (unavailableResult.amountVnd() != 15_000L
                || unavailableResult.kind()
                    != FailureHandlingDemo.QuoteKind.ESTIMATED_UNAVAILABLE
                || fallbackCalls.get() != 2) {
            throw new AssertionError(
                "Unavailable policy was not applied");
        }

        // 4. Bug outside allowed fallback categories.
        FailureHandlingDemo.RateGateway buggy = input -> {
            throw new IllegalStateException("programming bug");
        };

        boolean bugPropagated = false;
        try {
            new FailureHandlingDemo.ShippingQuoteService(
                buggy, fakeEstimate).quote(request);
        } catch (IllegalStateException expected) {
            bugPropagated =
                "programming bug".equals(expected.getMessage());
        }

        if (!bugPropagated || fallbackCalls.get() != 2) {
            throw new AssertionError(
                "Unexpected exception was hidden");
        }

        // 5. Invalid request must be rejected on creation,
        // never turned into a gateway failure.
        boolean invalidRejected = false;
        try {
            new FailureHandlingDemo.QuoteRequest(
                "LOCAL", 0);
        } catch (IllegalArgumentException expected) {
            invalidRejected = true;
        }
        if (!invalidRejected) {
            throw new AssertionError("Invalid request was accepted");
        }

        // 6. Broken fallback must not turn into a bogus quote.
        FailureHandlingDemo.EstimatePolicy brokenEstimate =
            input -> -1L;

        boolean badEstimateRejected = false;
        try {
            new FailureHandlingDemo.ShippingQuoteService(
                timedOut, brokenEstimate).quote(request);
        } catch (IllegalStateException expected) {
            badEstimateRejected = expected.getMessage()
                .contains("negative amount");
        }
        if (!badEstimateRejected) {
            throw new AssertionError(
                "Invalid fallback price was accepted");
        }

        System.out.println("PASS");
    }
}
```

Run:

```bash
javac FailureHandlingDemo.java FailureHandlingCheck.java
java FailureHandlingCheck
```

Expected output: `PASS`.

This test proves all at once:

1. The healthy path **never calls fallback**.
2. Timeout and unavailable produce **distinct labeled result kinds**.
3. Programming bugs are not accidentally caught and turned into valid quotes.
4. Invalid inputs are rejected by the data contract before any infrastructure call.
5. The fallback must satisfy its own invariants.

In a professional test suite, these same conditions can be expressed with JUnit, AssertJ, or a mocking framework, while **constructor injection** remains the foundation enabling collaborator substitution.

## 6. Testing Timeouts Without Writing Slow, Flaky Tests

An unstable way to test timeouts is making a fake run `Thread.sleep(1000)` and guessing the call should time out after a few tens of milliseconds. Results then depend on CPU load, OS scheduler behavior, CI runner speed, and thread interruptions.

**Separate two kinds of tests:**

| Test Kind | What to Prove | Appropriate Technique |
|---|---|---|
| **Timeout policy unit test** | Service catches `RateTimedOutException` and applies the defined fallback | Fake throws the exception immediately, no wall-clock waiting |
| **Adapter deadline test** | Does the adapter actually enforce the wait limit and trigger cancellation? | Fake can block on a `CountDownLatch` with explicit synchronization and safe timeout margins |
| **Transport integration test** | Do real HTTP/database client connect/read timeouts and cancellation work? | Controlled test server or test infrastructure with overall timeout bounds |
| **End-to-end under load** | How does the system behave under outages and resource exhaustion? | Overload, queue, thread-pool, and resource-monitoring tests |

With `Clock` or an abstract time source, logic involving **business deadlines** can be tested via fixed or controllable clocks. However, **real I/O wait timeouts** cannot be replaced simply by swapping `Clock`: `Future.get` and transport clients rely on their own timers and execution schedules. Avoid tying policy unit tests to real wall-clock waiting when unnecessary.

### Notes on Cancellation and Interruption

In the example adapter, `InterruptedException` is handled as follows:

```java
future.cancel(true);
Thread.currentThread().interrupt();
throw new IllegalStateException(
    "Caller interrupted while waiting for rate", interrupted);
```

We **restore the interrupt flag** so upper layers can observe that the call was interrupted. The service only catches `RateTimedOutException` and `RateUnavailableException`, so it does not treat caller cancellation as a reason to return an estimated rate.

In asynchronous systems, cancellation may be surfaced via `CancellationException`, a cancellation token, a canceled future, or framework-specific signals. Specific semantics must be documented in the contract and tested; avoid catching all errors and continuing business work that has already been canceled.

## 7. Testing Dependency Unavailability at Different Stages

A dependency can be unavailable **before wiring the graph**, **during startup**, or **after the application is already serving requests**.

### Case A — Missing Dependency at Wiring Time

`ShippingQuoteService` requires two mandatory collaborators:

```java
new ShippingQuoteService(null, estimator);
```

The constructor rejects `null` via `Objects.requireNonNull`. That is a **wiring/configuration error**, not “remote unavailable.” Never allow an invalid service to be constructed and fall back on the first call.

A DI container may report missing registrations at startup or upon resolution, depending on configuration and eager vs. lazy initialization. How early errors are caught must be verified against the specific container.

### Case B — Infrastructure Unavailable at Startup

The composition root can run readiness checks before opening listeners or workers:

```text
Read configuration
     │
     ▼
Create RateGateway, EstimatePolicy, ShippingQuoteService
     │
     ▼
Check dependencies required before accepting work
     │
     ├── mandatory check fails → refuse to open for traffic; clean up created resources
     │
     └── passes → open for requests/queue consumption
```

Some systems allow degraded operation right from startup; others must refuse traffic if the primary database cannot be reached. **How mandatory a dependency is is a business decision**, independent of whether an interface is injected.

A passing readiness check only reflects status **at check time**. It does not guarantee the dependency stays available 10 seconds later. At runtime, the service must still handle failures at the point of use.

### Case C — Losing Connectivity Mid-Request

Even after a valid graph is assembled, `RateGateway.fetch(...)` can time out or refuse connections. That is why we need unit tests for failure branches in `ShippingQuoteService` and integration tests for adapters and network clients.

If the dependency is a mandatory transaction store, the application can return a temporary failure and mark itself not ready—**never fabricate a successful outcome**. If the dependency is supplementary information, the system may skip it with a degraded label per policy. Such decisions must be documented and tested explicitly.

## 8. Retries: Retrying Is Not the Default Reaction to Every Failure

Retries can help with **transient** errors, yet carry serious risks:

- Amplifying load on an already struggling system.
- Extending latency and blowing through the caller's request deadline.
- Repeating operations that have side effects.
- Obscuring permanent configuration errors as transient glitches.

A retry policy needs at least:

1. **Retryable conditions:** timeouts/unavailability may be retried when business semantics and transport allow; input errors must not be retried.
2. **Attempt count and time budget:** cap retries, enforce an overall deadline, and apply backoff.
3. **Idempotency:** if requests cause side effects, confirm whether retrying is safe.
4. **Observability:** logs/metrics recording attempt counts and final outcomes.
5. **Cancellation:** when the caller cancels or the overall budget expires, stop retrying immediately.

Diagram:

```text
Caller request
      │
      ▼
Validate input
      │
      ▼
Call dependency
      │
      ├── succeeds ──────────────────► return real result
      │
      ├── non-retryable error ───────► report error / apply dedicated policy
      │
      └── transient error
              │
              ├── budget left + safe to retry
              │          │
              │          └── backoff → call again
              │
              └── budget exhausted ──► fallback or explicit error
```

If adding retries to the quote example, consider a `RetryingRateGateway` wrapping `RateGateway` in the **infrastructure layer**. `ShippingQuoteService` remains focused on the final business decision: returning a confirmed rate or a labeled estimate. Choosing the adapter and retry policy happens at the **composition root**.

Do not wrap the entire `ShippingQuoteService.quote(...)` in blind retries if doing so could repeat business logic or persistence calls unintentionally.

## 9. Fallbacks, Circuit Breakers, and Degraded Modes

Timeouts and unavailability often appear alongside other resilience patterns, though these concepts are not interchangeable:

| Mechanism | Role | What to Test |
|---|---|---|
| **Timeout/deadline** | Bounds waiting time | Returns proper error on expiry; does not leak threads/resources indefinitely |
| **Retry** | Re-attempts eligible transient errors | Max attempts, backoff, no retries on input errors or cancellation |
| **Circuit breaker** | Temporarily short-circuits calls to a heavily failing dependency | Open threshold, recovery wait, half-open probing, and metrics |
| **Fallback** | Supplies business-approved alternative behavior | Triggers only on permitted error kinds; labels output; never hides bugs |
| **Bulkhead** | Caps a dependency's impact on shared resources | Pool/queue bounds, overload rejection, slot release |
| **Readiness** | Determines ability to keep accepting work | Degraded mode, stopping/resuming admission as conditions change |

Never pile on every mechanism just to make an app feel “more resilient.” Each brings its own state, deadlines, and failure modes. An open circuit breaker may reject calls *without ever touching the network*; the application must decide whether that rejection maps to unavailable.

For shipping quotes, fallback produces an **estimate**, not a final charge. For authorization, permissions, or payments, fallbacks may be forbidden. **Fault-tolerance policies must match the business consequences of an inaccurate result.**

## 10. Testing Interactions and Resources When Dependencies Fail

Beyond return values, verify **secondary behaviors**:

- Does the service call the gateway **once**, or accidentally multiple times?
- When the gateway succeeds, is the estimator skipped?
- When the gateway throws, does the service leave resources, locks, or threads unclosed?
- When a call is canceled, are subsequent steps prevented from running?
- On shutdown, who stops requests/workers first and who closes shared clients/executors afterward?

If a collaborator holds short-lived sessions, wrap it with `AutoCloseable`:

```java
interface RateSession extends AutoCloseable {
    long fetchAmount(String zone);

    @Override
    void close();
}

interface RateSessionFactory {
    RateSession open();
}

final class SessionBasedRateGateway {
    private final RateSessionFactory sessions;

    SessionBasedRateGateway(RateSessionFactory sessions) {
        this.sessions = Objects.requireNonNull(sessions);
    }

    long fetchAmount(String zone) {
        try (RateSession session = sessions.open()) {
            return session.fetchAmount(zone);
        }
    }
}
```

*This snippet illustrates structure assuming `import java.util.Objects;`; it is not part of the main demo file.*

A fake session can increment `open`, `fetch`, and `close` counters. To simulate a failure, have `fetchAmount(...)` throw an exception. Tests must verify `close()` still runs once. `try-with-resources` enforces that; if `close()` also throws, the close error is attached as a `suppressed` exception.

If `sessions.open()` fails **before returning a session**, the factory is responsible for cleaning up partially allocated resources. If a client or executor is **application-wide shared**, a single request must not close it upon timeout; closing belongs to the composition root/container at shutdown after dependent work stops.

## 11. Test Case Matrix Applicable to Any Dependency

A small matrix prevents testing only the “happy path”:

| ID | Condition Programmed into Fake | Primary Expectation | Secondary Expectation |
|---|---|---|---|
| T1 | Returns valid result | Returns confirmed result | Fallback not called |
| T2 | Throws classified timeout | Error or permitted fallback | Labeled as timeout, not masked |
| T3 | Throws unavailable | Error or policy-compliant degraded mode | Labeled as unavailable |
| T4 | Throws unexpected error | Does not claim success | Error preserved and observable |
| T5 | Returns contract-violating data | Rejects data | Does not turn bad data into valid result |
| T6 | Invalid input | Rejected before remote call | Gateway not called |
| T7 | Fallback fails | Reports fallback error | Does not mask with arbitrary default |
| T8 | In-flight retry canceled | Stops per cancellation policy | Does not keep retrying indefinitely |
| T9 | Task times out while transport fails to abort | Returns deadline error; bounded resources | Does not exhaust threads/queue after repeated errors |
| T10 | Startup readiness fails | Does not open for traffic | Cleans up already-created resources |
| T11 | Request fails mid-session | Request/session closed by proper owner | Does not close app-wide shared resources |

Not every row belongs in a **single** unit test. Put policy tests in the business layer, deadline tests in adapters, and resource/lifecycle tests at the composition boundary. This split gives thorough coverage while minimizing tests tied to real networks or wall-clock time.

## 12. Common Misconceptions

| Misconception or Bad Practice | Consequence | Improvement |
|---|---|---|
| “If dependencies are injected, no failure testing is needed” | Misses runtime outages and timeouts | Test failure branches with fakes and adapters |
| Long `Thread.sleep` in every timeout unit test | Slow, flaky CI suites | Fake throws timeout immediately for policy checks; test timers separately |
| Catching all `RuntimeException` to return fallback | Masks bugs and contract mismatches | Catch only errors with explicit handling policies |
| Timeout guarantees remote side did not act | Retrying duplicates side effects | Use idempotency/reconciliation for side-effecting calls |
| `Future.cancel(true)` always stops I/O | Tasks keep holding sockets/threads | Configure transport timeouts, real cancellation, and bounded pools |
| Each request creates a new executor | Wastes threads, hard to shut down | Inject root-owned executor or dedicated client |
| Unlimited retries on every error | Amplifies load and latency | Bound attempts, deadline, backoff, and retryable error types |
| Always falling back on auth or payments | Wrong outcomes with severe impact | Fail closed when business demands it |
| Tests only check “no exception thrown” | Misses mislabeled fallback results | Assert value, kind, call counts, and side effects |
| Treating startup readiness as permanent availability | Infrastructure can still fail later | Handle errors at call sites and monitor health |
| Service queries container to grab fakes | Hides dependencies, complicates test setup | Explicit constructor injection |
| Forgetting to close sessions after timeouts/errors | Resource leaks | Design ownership and test `close()` on error paths |

## 13. Hands-On Exercises

**Exercise 1 — Do not call fallback on success.** Starting from `FailureHandlingCheck`, create a fake gateway returning 0 VND and a fake estimator incrementing a counter. Verify the result is `CONFIRMED` and the estimator counter stays 0. Explain why 0 is valid under the example contract, even if a production system might require positive prices.

**Exercise 2 — Contract-violating response.** Make a `RateGateway` return `null`. Verify `ShippingQuoteService.quote(...)` reports an error instead of returning an estimate. Explain why invalid data differs from a timeout and must not trigger fallback by default.

**Exercise 3 — Distinguishing timeout from unavailable.** Write one fake throwing `RateTimedOutException` and another throwing `RateUnavailableException`. Assert the two distinct `QuoteKind` values. To display user-facing messages, write a presentation helper accepting `QuoteKind` instead of having the use case print directly.

**Exercise 4 — Interruption handling.** Write a test for the adapter where work blocks and the caller thread is interrupted. Verify the interrupt flag is restored and the service does not turn cancellation into `ESTIMATED_TIMEOUT`. Use synchronization such as `CountDownLatch` to know the task started, avoiding `Thread.sleep`.

**Exercise 5 — Bounded retries.** Write a `RetryingRateGateway` wrapping a `RateGateway`, allowing at most two attempts and retrying only retryable unavailable errors. Use a counting fake to test succeeding on the second attempt, failing both attempts, and request cancellation. Real backoff is unnecessary in unit tests; inject a fake `Sleeper` or abstract scheduler.

**Exercise 6 — Resource cleanup.** Add a session factory and a fake session with a `close` counter. Have `fetch` throw a timeout. Verify the session closes while the shared executor remains owned by the application root.

**Exercise 7 — Business discussion.** Compare two features: displaying an **estimated shipping fee** vs. executing a **bank transfer**. Which may use a fallback? Which needs idempotency on retries? Specify how to keep users from mistaking a temporary estimate for a final amount.

### Self-Check

1. How does DI make testing unavailable dependencies possible?
2. Why don't timeout policy unit tests need to wait on a slow network?
3. How does a timeout differ from unavailability, and can every business feature treat them identically?
4. Why distinguish `CONFIRMED` from `ESTIMATED_TIMEOUT`?
5. If a caller is interrupted while waiting on `Future.get`, should an estimate be returned silently?
6. Why does retrying a side-effecting call after a timeout risk duplicate execution?
7. Who is responsible for closing a shared executor vs. a per-request session?
8. Does a DI container that wires constructors automatically replace timeout and cleanup testing?

**Hints:** (1) inject fakes programmed with failure behavior; (2) fakes throw immediately to test policy while timers are tested separately; (3) timeout means no timely answer while unavailable means the dependency cannot be used, with policies depending on domain impact; (4) callers must know rate reliability; (5) not by default—cancellation must be respected; (6) the remote side may have processed it; (7) application owner and request owner respectively; (8) no.

## Key Takeaways

- **Constructor injection makes error testing repeatable:** swap collaborators with fakes that succeed, time out, report unavailable, or raise unexpected errors.
- **Classify errors before deciding how to handle them.** Invalid inputs, timeouts, unavailability, and bugs belong in different buckets; fall back only when business policy permits.
- **A timeout does not prove remote failure.** Cancellation, retries, and idempotency must match real side effects.
- **Separate policy unit tests from deadline/transport tests.** Fakes throw errors to verify business reaction; waiting, cancellation, and pool limits belong in adapter or integration tests.
- **Scope and ownership still matter under failures:** requests close per-request resources, while the composition root/container manages shared clients and executors.
- **Plain Java suffices to practice testable DI:** use constructor injection, fakes, interaction counters, labeled outputs, and failure-branch tests before moving to a DI container.

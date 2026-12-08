# Avoiding Unnecessary Detail Leaks from Logging, Caching, or Retry Infrastructure

## 1. The Problem: Combining Techniques Without Leaking Infrastructure Details

In **Dependency Injection (DI)**, a component receives its dependencies from outside instead of creating them itself. **Inversion of Control (IoC)** shifts implementation selection and assembly to the **composition root**. With **constructor injection**, the dependencies truly needed for a class's job appear directly in its constructor, enabling plain-Java substitution before adopting a DI container.

As applications grow, we routinely need **logging**, **caching**, and **retries**. These are infrastructure or *cross-cutting concerns*. Dropping them arbitrarily into business classes turns code into:

```java
// Illustrative anti-pattern; not a standalone runnable snippet.
final class PriceService {
    private final RemotePriceClient client;
    private final Logger logger;
    private final CacheManager cache;
    private final RetryTemplate retryTemplate;

    long getPrice(String tenantId, String sku) {
        logger.info("Calling price API for " + tenantId + "/" + sku);
        String key = tenantId + ":" + sku;
        Long hit = cache.get(key);
        if (hit != null) {
            return hit;
        }

        long value = retryTemplate.execute(
                () -> client.fetchPrice(tenantId, sku));
        cache.put(key, value);
        return value;
    }
}
```

Here the class simultaneously decides **which price to look up** and knows the cache API, logger, key format, remote client, and retry logic. Consequences include:

- Changing the logging, caching, or retry library forces edits to business code.
- Pricing rules become hard to test independently because the class requires setting up multiple infrastructure tools.
- It is easy to accidentally log tenant IDs, customer data, tokens, or entire requests.
- Wrong cache keys risk exposing one tenant's data to another tenant.
- Retries can repeat side-effecting operations, causing double charges or double inventory deductions.
- When multiple layers retry independently, outbound network calls can multiply exponentially.
- Scope and ownership of clients/caches/executors become unclear—who creates them and who closes them?

**The goal of this lesson is not to “forbid logging, caching, or retries in every class.”** The goal is preserving **clear boundaries of responsibility**: business logic knows the business concepts it genuinely needs, while adapter, cache-policy, retry-policy, telemetry, and lifecycle decisions live in the right places.

By the end of this lesson, you will be able to:

1. Distinguish technical logging from mandatory business/audit events.
2. Combine **Decorator** with constructor injection to add logging, caching, and retries without editing the service.
3. Place decorators in the composition root and explain the effects of **wrapping order**.
4. Identify caching risks (keys, scope, stale data, invalidation) and retry risks (transient errors, idempotency, timeouts, backoff).
5. Write and test an object graph in plain Java before considering interceptors, AOP, or a DI container.

## 2. Defining the Boundary: What Business Logic Needs vs. What Infrastructure Provides

Suppose `PriceService` needs a product's unit price to calculate an order total. The contract used by business logic can be very small:

```java
interface PriceLookup {
    long priceVnd(PriceKey key);
}
```

`PriceService` only needs `PriceLookup`. It does not need to know whether data comes from HTTP, a database, a cache, or a test fake; nor does it need to know logging or retry libraries.

```text
                       Composition Root
                      selects / wires
                             |
                             v
                 TracingPriceLookup
                             |
                             v
                 CachingPriceLookup
                             |
                             v
                 RetryingPriceLookup
                             |
                             v
                 RemotePriceAdapter
                             |
                             v
                    (external system)

                  PriceService
                       |
                 PriceLookup
               (business contract)
```

`TracingPriceLookup`, `CachingPriceLookup`, `RetryingPriceLookup`, and `RemotePriceAdapter` all implement **the same `PriceLookup` contract**. The composition root wires them together and injects **one** `PriceLookup` into `PriceService`.

This combines:

- **Dependency Inversion Principle (DIP):** business logic depends on a fitting contract, not concrete HTTP/cache/log classes.
- **Decorator:** adds behavior before/after calls via a class sharing the same interface.
- **Constructor injection:** passes dependencies explicitly, avoiding hidden lookups through a registry/container.
- **Composition root:** picks implementations and decorator order at the startup boundary.

### 2.1. Not Every Infrastructure Concern Needs a Custom Interface

A business class does not have to define an interface for every tiny operation or library. If logging is purely for internal diagnostics, it can live in an adapter, a decorator, or instrumentation at the appropriate boundary.

Conversely, if an operation like **recording a confirmed payment event** is a mandatory business requirement, it may need an explicit business contract such as `PaymentAuditRecorder`. Never drop a required audit step casually just by labeling it “technical logging.” The difference is:

| Aspect | Technical logging | Mandatory business/audit event |
| --- | --- | --- |
| Purpose | Diagnostics, observing latency, dependency call errors. | Recording events required by business rules or regulations. |
| Examples | `price.lookup.failed`, API call duration. | `PAYMENT_CAPTURED`, `ORDER_APPROVED`. |
| Must it appear in use case? | Usually fits in a decorator/adapter. | May be a mandatory step of the business flow. |
| If recording fails | Should typically not silently alter business outcome; needs a proper observability policy. | Can affect correctness, transactions, or business state. |
| Data in event | Restricted to allowlisted metadata. | Governed by audit contract and security/retention rules. |

Thus, **never use “hide everything in a decorator” to disguise a mandatory business side effect**. Know what belongs to business policy and what is purely an implementation mechanism.

## 3. Choosing the Technique: Decorator, Adapter, Factory, or Interceptor?

| Technique | Responsibility | Use when |
| --- | --- | --- |
| **Adapter** | Translates an application interface to a specific SDK/HTTP/SQL API. | Connecting infrastructure while keeping library details out of business classes. |
| **Decorator** | Wraps an interface to add behaviors like caching, retries, or tracing. | Adding features via composition without modifying the consumer class. |
| **Factory/Provider** | Supplies instances based on timing, config, or scope. | Dependencies need lazy creation, per-request/task isolation, or config-driven instantiation. |
| **Interceptor/AOP** | Inserts behavior at framework-supported join points. | Many components need uniform instrumentation and the team accepts framework coupling. |
| **Composition root** | Decides which implementations to use and wires the above pieces. | At bootstrap or a controlled assembly boundary. |

Do not stack all four mechanisms for a small use case. In plain Java, **Decorator + constructor injection + a clear composition root** is usually enough to learn and verify boundaries.

### 3.1. Benefits and Limits of Decorators

Decorators let the consumer see only `PriceLookup`, yet they **do not automatically solve**:

- Proper cache keys across tenants, pricing regions, currencies, or permissions;
- Invalidation/TTL/memory bounds;
- Safe retry conditions and time budgets;
- Keeping secrets out of logs;
- Thread safety, lifecycle, or shutdown ordering.

Each decorator must have an **explicit contract and policy**, tested as its own component. If a decorator hides complex behavior without clear ownership or documentation, architecture becomes harder to understand too.

## 4. Plain-Java Example: A Service Unaware of Logging, Caching, and Retries

We build a tenant-aware product price lookup. `PriceService` takes only `PriceLookup`; the composition root constructs three decorators to attach behaviors.

**Example assumptions:**

- `PriceLookup.priceVnd(...)` is a **read** operation causing no external state mutation and is safe to retry on transient failures per this illustrative contract.
- The fixed price `125,000 VND` is dummy data. The adapter makes no real HTTP calls.
- The `HashMap`-based cache is strictly **single-threaded**, with no TTL or size bound; do not copy it as-is into a production server.
- Tracing records only **fixed event codes**, omitting tenant IDs, SKUs, credentials, or exception messages.
- `RetryPause` is an injection seam to observe retry attempts, **not sleeping/waiting itself**. Production needs backoff, deadlines, and controlled cancellation.

Save the code below into `InfrastructureDecoratorDemo.java`:

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

// Immutable key value: cache must account for both tenant and product.
final class PriceKey {
    final String tenantId;
    final String sku;

    PriceKey(String tenantId, String sku) {
        if (tenantId == null || tenantId.trim().isEmpty()
                || sku == null || sku.trim().isEmpty()) {
            throw new IllegalArgumentException("INVALID_PRICE_KEY");
        }
        this.tenantId = tenantId;
        this.sku = sku;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) {
            return true;
        }
        if (!(other instanceof PriceKey)) {
            return false;
        }
        PriceKey that = (PriceKey) other;
        return tenantId.equals(that.tenantId)
                && sku.equals(that.sku);
    }

    @Override
    public int hashCode() {
        return Objects.hash(tenantId, sku);
    }

    @Override
    public String toString() {
        return "PriceKey{[REDACTED]}";
    }
}

// Application contract. Exposes no HTTP, cache, or logging libraries.
interface PriceLookup {
    long priceVnd(PriceKey key);
}

final class PriceService {
    private final PriceLookup lookup;

    PriceService(PriceLookup lookup) {
        this.lookup = Objects.requireNonNull(lookup, "lookup");
    }

    long totalVnd(PriceKey key, int quantity) {
        Objects.requireNonNull(key, "key");
        if (quantity <= 0) {
            throw new IllegalArgumentException("INVALID_QUANTITY");
        }
        return Math.multiplyExact(lookup.priceVnd(key), quantity);
    }
}

// Only transient failures are eligible for retry in this example.
final class TransientPriceFailure extends RuntimeException {
    TransientPriceFailure() {
        super("PRICE_SOURCE_TEMPORARILY_UNAVAILABLE");
    }
}

// Simulated adapter: fails an initial number of calls, then returns a price.
final class FlakyPriceAdapter implements PriceLookup {
    private int failuresRemaining;
    int calls;

    FlakyPriceAdapter(int failuresBeforeSuccess) {
        if (failuresBeforeSuccess < 0) {
            throw new IllegalArgumentException("INVALID_FAILURE_COUNT");
        }
        this.failuresRemaining = failuresBeforeSuccess;
    }

    @Override
    public long priceVnd(PriceKey key) {
        Objects.requireNonNull(key, "key");
        calls++;
        if (failuresRemaining > 0) {
            failuresRemaining--;
            throw new TransientPriceFailure();
        }
        return 125_000L;
    }
}

// Keeps scheduler/Thread.sleep out of business logic.
interface RetryPause {
    void beforeRetry(int nextAttempt);
}

// Decorator: retries only allowed error types and caps total attempts.
final class RetryingPriceLookup implements PriceLookup {
    private final PriceLookup delegate;
    private final int maxAttempts;
    private final RetryPause pause;

    RetryingPriceLookup(PriceLookup delegate, int maxAttempts,
                        RetryPause pause) {
        this.delegate = Objects.requireNonNull(delegate, "delegate");
        this.pause = Objects.requireNonNull(pause, "pause");
        if (maxAttempts < 1) {
            throw new IllegalArgumentException("INVALID_MAX_ATTEMPTS");
        }
        this.maxAttempts = maxAttempts;
    }

    @Override
    public long priceVnd(PriceKey key) {
        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            try {
                return delegate.priceVnd(key);
            } catch (TransientPriceFailure transientFailure) {
                if (attempt == maxAttempts) {
                    throw transientFailure;
                }
                pause.beforeRetry(attempt + 1);
            }
        }
        throw new AssertionError("UNREACHABLE");
    }
}

// Decorator: caches ONLY successful return values.
// Single-threaded demo, NO TTL, NO size bound.
final class CachingPriceLookup implements PriceLookup {
    private final PriceLookup delegate;
    private final Map<PriceKey, Long> cache = new HashMap<>();

    CachingPriceLookup(PriceLookup delegate) {
        this.delegate = Objects.requireNonNull(delegate, "delegate");
    }

    @Override
    public long priceVnd(PriceKey key) {
        Objects.requireNonNull(key, "key");
        Long cached = cache.get(key);
        if (cached != null) {
            return cached;
        }

        long price = delegate.priceVnd(key);
        cache.put(key, price);
        return price;
    }
}

// Trace contract accepts ONLY EVENT CODES, never business inputs.
interface TraceSink {
    void event(String eventCode);
}

final class TracingPriceLookup implements PriceLookup {
    private final PriceLookup delegate;
    private final TraceSink trace;

    TracingPriceLookup(PriceLookup delegate, TraceSink trace) {
        this.delegate = Objects.requireNonNull(delegate, "delegate");
        this.trace = Objects.requireNonNull(trace, "trace");
    }

    @Override
    public long priceVnd(PriceKey key) {
        trace.event("price.lookup.started");
        try {
            long price = delegate.priceVnd(key);
            trace.event("price.lookup.succeeded");
            return price;
        } catch (RuntimeException failure) {
            trace.event("price.lookup.failed");
            throw failure;
        }
    }
}

public class InfrastructureDecoratorDemo {
    public static void main(String[] args) {
        // Composition root: decides implementations, order, policies.
        FlakyPriceAdapter remote = new FlakyPriceAdapter(2);
        List<Integer> retryAttempts = new ArrayList<>();

        RetryPause pause = nextAttempt -> retryAttempts.add(nextAttempt);
        TraceSink trace = code -> System.out.println("TRACE " + code);

        PriceLookup source = new TracingPriceLookup(
                new CachingPriceLookup(
                        new RetryingPriceLookup(remote, 3, pause)),
                trace);

        PriceService service = new PriceService(source);
        PriceKey key = new PriceKey("tenant-A", "SKU-42");

        System.out.println("Total 1: " + service.totalVnd(key, 2));
        System.out.println("Total 2: " + service.totalVnd(key, 1));
        System.out.println("Adapter calls: " + remote.calls);
        System.out.println("Retry attempts: " + retryAttempts);
    }
}
```

Compile and run with the JDK:

```bash
javac InfrastructureDecoratorDemo.java
java InfrastructureDecoratorDemo
```

Expected output:

```text
TRACE price.lookup.started
TRACE price.lookup.succeeded
Total 1: 250000
TRACE price.lookup.started
TRACE price.lookup.succeeded
Total 2: 125000
Adapter calls: 3
Retry attempts: [2, 3]
```

**Explanation:**

1. The first `totalVnd` misses the cache and calls the adapter. The adapter throws a transient failure twice; the retry decorator retries attempt 2 and 3; attempt 3 succeeds with `125,000`.
2. `CachingPriceLookup` caches **only successful results**, so the second lookup for the same `PriceKey` does not call the adapter again.
3. `TracingPriceLookup` sits **outermost**, recording one event pair for **each service lookup call**, even though the first call made three adapter attempts.
4. `PriceService` knows nothing about retries, cache hits, logging, or library names. It simply calls `PriceLookup` and multiplies by quantity.
5. Neither `tenant-A` nor `SKU-42` appears in the `TRACE` output; `PriceKey.toString()` redacts its values in case the object is accidentally printed.

**Security limitation:** `PriceKey.toString()` hiding tenant/SKU does **not** mean those values are absent from memory, heap dumps, or caches. If those values are sensitive, proper access control, retention, telemetry, and lifecycle policies are still required.

## 5. Does Decorator Order Change Behavior?

**Yes.** All decorators implement the same interface, yet their position in the object graph changes observable outcomes.

### 5.1. Tracing Outside Cache, Retry Inside Cache

```text
Service
  -> Tracing
       -> Cache
            -> Retry
                 -> Remote
```

- Every `PriceLookup` call from the service is traced, including cache hits.
- Cache hits bypass both the adapter and retry completely.
- Retry operates only when fetching fresh data; inner attempts roll up into one logical call from the outer trace's perspective.
- To observe **actual backend attempts**, instrument the adapter or retry decorator itself rather than counting `price.lookup.started`.

This is the example's order and usually fits tracing at the **logical operation** level; however, it is not the only valid choice.

### 5.2. Cache Outside Tracing

```text
Service
  -> Cache
       -> Tracing
            -> Retry
                 -> Remote
```

On a cache hit, the call finishes before reaching tracing, so `price.lookup.started` **does not appear**. This setup can be appropriate when the goal is recording backend accesses rather than use-case price lookups.

### 5.3. Retry Outside Cache

```text
Service
  -> Retry
       -> Cache
            -> Remote
```

Cache lookup, delegation, and cache population could all be re-executed on failure. There are valid cases, yet you must distinguish failures in the backend, the cache itself, or serialization. Data errors or cache configuration errors usually **should not be retried unconditionally**.

For many systems, retries sit **close to the outbound adapter** to selectively catch transient network errors the adapter understands. Still, if underlying clients or frameworks already retry automatically, adding an outer retry decorator can inflate actual call counts excessively.

### 5.4. Never Assume Decorators Commute

For two decorators `A` and `B`, `A(B(x))` is typically **not equivalent** to `B(A(x))`. Differences appear in:

- Number of log entries, metrics, or tracing spans;
- Measured duration (including retries vs. single attempt);
- Number of adapter calls;
- Whether the cache stores the final retry result or a failed attempt;
- When exceptions are emitted;
- Resource cleanup order.

**The composition root should make ordering easy to read and have tests verifying key invariants**, rather than relying on unguaranteed framework interceptor ordering.

## 6. Logging and Tracing: Keep Infrastructure Details Out of Business Code

### 6.1. Record Only Data Truly Needed

Having a logger directly inside a service is not always wrong. However, once the service must know a tracing SDK, span formats, metric labels, or internal HTTP statuses, boundaries have started to blur.

A clean separation:

- **Service:** returns results, throws business-contract exceptions, optionally emits significant domain events through an explicit port.
- **Tracing decorator:** records permitted technical milestones such as start/success/failure, duration, or attempt counts.
- **Adapter:** translates external SDK exceptions into boundary-appropriate errors and attaches vetted metadata.
- **Composition root:** selects the `TraceSink` and environment-appropriate logging policy.

In the demo, `TraceSink` accepts only event codes, never `PriceKey` or exceptions. That limits the risk of accidentally concatenating tokens, URLs, or customer parameters into logs.

In production, you may want a correlation ID. When doing so, define **which IDs may be logged**, keeping user tokens, session cookies, authorization headers, and personal data out of events and metric labels.

### 6.2. Never Swallow or Distort Business Errors Just to Log

A common mistake:

```java
// Pattern to avoid: loses error semantics and leaks details in logs.
try {
    return remote.call();
} catch (Exception ex) {
    logger.error("Failed: " + ex.getMessage());
    return 0; // A fake price may continue downstream as if real.
}
```

`remote` and `logger` are hypothetical objects. This both risks logging messages containing secrets and turns a system outage into a seemingly valid price of `0`. If business rules allow a fallback, model that fallback as an **intentional, separately tested policy**, not a convenient placeholder value.

In the Java example, `TracingPriceLookup` **rethrows the same `RuntimeException`**. Yet if `TraceSink.event(...)` itself throws an exception, it can still change the outcome or mask the root error. A production system must specify its policy when telemetry fails (isolate impact, drop/buffer events with monitoring, or treat as mandatory failure per contract). Never assume every logging framework is completely error-free.

### 6.3. Technical Logging Does Not Replace Reliable Auditing

A `price.lookup.succeeded` event does not prove a business transaction was durably recorded. If mandatory auditing is required for payments or permission changes, build a dedicated use case/port and address transactions, consistency, retention, and access control. Decorator logging is purely technical observation under its chosen contract.

## 7. Caching: Optimization Must Respect Data Semantics

Caching can speed up reads, yet **wrong cached data is more dangerous than no cache**. Before adding `CachingPriceLookup`, clarify:

### 7.1. Cache Keys Must Capture Full Context

The example uses `PriceKey(tenantId, sku)` and implements `equals/hashCode` over **both fields**. Using only `sku` could expose tenant A's prices to tenant B whenever pricing is tenant-specific.

In real applications, keys may also need currency, pricing region, customer segment, discount policy, config version, or read permissions. Every factor that **actually affects the result** must be factored into the key strategy.

Avoid concatenating arbitrary strings as `tenant + ":" + sku` without explicit escaping/canonicalization; two distinct pairs can collide into the same string key. An immutable key type with proper `equals/hashCode` is usually easier to test.

**Yet a “complete key” does not automatically grant permission to retain data.** Tenant IDs or SKUs can still be sensitive data; caches require appropriate access controls and retention policies.

### 7.2. Expiration, Invalidation, and Correctness

The `HashMap` in the demo **has no TTL, no capacity limit, and no invalidation**. It illustrates decorator placement only. Production usually requires:

- Defining when a price is stale and how long stale prices may be served.
- Invalidating or refreshing cached entries when prices change.
- Bounding entry count/memory, eviction policies, and hit/miss monitoring.
- Handling concurrent cache misses (*cache stampede*).
- Avoiding caching personalized responses under overly broad keys.
- Defining policies for errors, empty results, and rejections: by default, the demo **does not cache exceptions**.

When a price governs real payment capture, you may need to re-verify the price or price-list version at checkout commitment time. **Caching does not automatically guarantee consistency with the source of truth.**

### 7.3. Scope and Thread Safety

`HashMap` in the example is not thread-safe under concurrent reads and writes. If the wrapper is shared across web-server threads, use a cache implementation suited for concurrency, key/TTL policies, and lifecycle. Switching to `ConcurrentHashMap` is a mechanical step that **does not by itself solve** cache stampedes, TTL, versioning, sensitive data, or consistency.

A per-request cache has a different boundary than an application-wide cache; retaining user data across subsequent requests can violate isolation requirements. The composition root or scope boundary must pick the right cache lifetime; a `Map` cannot choose its own scope.

## 8. Retry: Only Repeat Safe Operations for the Right Errors

Retries are one of the easiest places to cause severe business bugs when applied indiscriminately.

### 8.1. Which Errors Are Worth Retrying?

Potentially transient failures:

- Brief timeouts or network drops;
- Throttling/busy responses carrying retry signals per contract;
- Temporarily unavailable backends.

Failures **never to retry blindly**:

- Invalid input, missing permissions, bad tokens, or configuration errors;
- Permanent business errors like “product does not exist” unless the contract states it may resolve immediately;
- Programming bugs such as `NullPointerException` or invariant violations.

In the demo, `RetryingPriceLookup` catches only `TransientPriceFailure`. `IllegalArgumentException` is not retried. A real adapter must **classify errors at the boundary** and understand external API semantics; never catch every `RuntimeException` and retry.

### 8.2. Idempotency and Side Effects

Reading a price in the example is assumed safe to repeat. That assumption **does not apply to every operation**.

If you retry `PaymentGateway.capture(...)`, the earlier request may have succeeded on the backend while the response was lost. Retrying can double-charge the customer if the backend lacks idempotency guarantees.

A flow with side effects should only retry when **idempotency contracts and mechanisms** are clear (e.g., a stable idempotency key honored by the receiver, transactions, or deduplicating protocols). Adding a retry decorator alone creates none of those guarantees.

### 8.3. Total Attempts and Backoff

In the example, `maxAttempts = 3` means **at most three calls total**, not “one initial call plus three retries.” The list `[2, 3]` records transitions into attempt two and attempt three.

Production typically needs:

- **Exponential backoff with jitter** or policies honoring `Retry-After`, avoiding synchronized retry storms.
- **Overall timeout/deadline** for the logical call, not just per attempt.
- Cancellation handling and respecting thread interruption while waiting.
- Bounded attempt counts and circuit-breaking when a backend suffers sustained outages.
- Observability separating **logical call count** from **backend attempt count**.
- Avoiding uncoordinated retries across multiple layers.

For instance, a client retrying 3 attempts wrapped by an outer decorator retrying 3 attempts can trigger **up to 9 backend calls** for one logical request, before counting other proxies. More retries do not automatically make a system more resilient.

**`RetryPause` in the demo deliberately does not sleep so tests remain deterministic.** It is a seam for plugging in wait strategies, not a complete production retry policy.

## 9. Testing with Fakes: Proving Decorators Do Not Leak Details

Unit tests can assemble the object graph with fakes and spies, requiring no DI container, network, or mocking library. Create `InfrastructureDecoratorTest.java` alongside `InfrastructureDecoratorDemo.java`:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

final class RecordingTraceSink implements TraceSink {
    final List<String> events = new ArrayList<>();

    @Override
    public void event(String code) {
        events.add(code);
    }
}

final class RecordingRetryPause implements RetryPause {
    final List<Integer> nextAttempts = new ArrayList<>();

    @Override
    public void beforeRetry(int nextAttempt) {
        nextAttempts.add(nextAttempt);
    }
}

final class PermanentFailurePriceAdapter implements PriceLookup {
    int calls;

    @Override
    public long priceVnd(PriceKey key) {
        calls++;
        throw new IllegalArgumentException("PERMANENT_PRICE_ERROR");
    }
}

public class InfrastructureDecoratorTest {
    static void check(boolean condition, String description) {
        if (!condition) {
            throw new AssertionError(description);
        }
    }

    public static void main(String[] args) {
        // Wire test graph: fake adapter + real decorators.
        FlakyPriceAdapter flaky = new FlakyPriceAdapter(2);
        RecordingTraceSink traces = new RecordingTraceSink();
        RecordingRetryPause retries = new RecordingRetryPause();

        PriceLookup graph = new TracingPriceLookup(
                new CachingPriceLookup(
                        new RetryingPriceLookup(flaky, 3, retries)),
                traces);
        PriceService service = new PriceService(graph);

        PriceKey tenantA = new PriceKey("tenant-A", "SKU-42");
        check(service.totalVnd(tenantA, 2) == 250_000L,
                "Wrong total on first lookup");
        check(service.totalVnd(new PriceKey(
                "tenant-A", "SKU-42"), 1) == 125_000L,
                "Wrong price on second lookup");

        // Cache hit: no extra adapter call, no extra retries.
        check(flaky.calls == 3,
                "Cache hit still called backend");
        check(retries.nextAttempts.equals(Arrays.asList(2, 3)),
                "Incorrect retry attempt count");
        check(traces.events.equals(Arrays.asList(
                "price.lookup.started", "price.lookup.succeeded",
                "price.lookup.started", "price.lookup.succeeded")),
                "Incorrect logical call trace");

        // Key must include tenant: different tenant causes cache miss.
        check(service.totalVnd(
                new PriceKey("tenant-B", "SKU-42"), 1) == 125_000L,
                "Wrong price for another tenant");
        check(flaky.calls == 4,
                "Cache key collided across tenants");

        // Verify logs never print raw keys.
        for (String event : traces.events) {
            check(!event.contains("tenant-A")
                    && !event.contains("tenant-B")
                    && !event.contains("SKU-42"),
                    "Trace leaked request data");
        }

        // Permanent failure is neither retried nor cached.
        PermanentFailurePriceAdapter permanent =
                new PermanentFailurePriceAdapter();
        RecordingRetryPause noRetry = new RecordingRetryPause();
        RecordingTraceSink failureTrace = new RecordingTraceSink();

        PriceLookup permanentGraph = new TracingPriceLookup(
                new CachingPriceLookup(
                        new RetryingPriceLookup(permanent, 3, noRetry)),
                failureTrace);
        boolean rejected = false;
        try {
            new PriceService(permanentGraph).totalVnd(
                    new PriceKey("tenant-A", "SKU-X"), 1);
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }
        check(rejected, "Permanent failure was swallowed");
        check(permanent.calls == 1 && noRetry.nextAttempts.isEmpty(),
                "Retried a non-retryable error");
        check(failureTrace.events.equals(Arrays.asList(
                "price.lookup.started", "price.lookup.failed")),
                "Did not report exactly one logical failure");

        // Transient failure exceeding attempt cap must be thrown.
        FlakyPriceAdapter unavailable = new FlakyPriceAdapter(10);
        RecordingRetryPause exhaustedRetry = new RecordingRetryPause();
        PriceLookup limited = new RetryingPriceLookup(
                unavailable, 3, exhaustedRetry);
        boolean exhausted = false;
        try {
            limited.priceVnd(new PriceKey("tenant-A", "SKU-Y"));
        } catch (TransientPriceFailure expected) {
            exhausted = true;
        }
        check(exhausted && unavailable.calls == 3,
                "Failed to cap attempts");
        check(exhaustedRetry.nextAttempts.equals(Arrays.asList(2, 3)),
                "Retry attempts exceeded cap");

        // Validation runs before calling adapter.
        int callsBeforeInvalid = flaky.calls;
        boolean invalidQuantityRejected = false;
        try {
            service.totalVnd(tenantA, 0);
        } catch (IllegalArgumentException expected) {
            invalidQuantityRejected = true;
        }
        check(invalidQuantityRejected
                        && flaky.calls == callsBeforeInvalid,
                "Validation failed to block backend call");

        System.out.println("PASS");
    }
}
```

Run:

```bash
javac InfrastructureDecoratorDemo.java InfrastructureDecoratorTest.java
java InfrastructureDecoratorTest
```

Expected output: `PASS`.

### 9.1. What Do the Tests Prove?

- `PriceService` computes totals from **the price provided by its dependency**; it has no knowledge of caching or retries.
- For the same tenant/SKU, successful results are cached; two logical calls took three backend attempts total because the first failed twice before succeeding.
- Changing tenant produces a cache miss; results are not shared solely by SKU.
- Traces record **logical milestones** without injecting real inputs into events.
- Permanent errors are thrown immediately without retries; transient errors stop at the attempt limit.
- Service validation rejects invalid quantity **before** invoking lookup.

**Limitations:** the tests do not prove cache thread safety, production price accuracy, network timeouts, payment API idempotency, or real logging/tracing backends. Those properties need integration tests, concurrency tests, and adapter tests against safe environments.

### 9.2. Additional Tests to Add for Real Systems

| Risk | How to verify |
| --- | --- |
| Price changes, stale cache | Fake clock or TTL/invalidation tests with versioned price source. |
| Concurrent cache misses | Concurrency test checking cache stampede and backend call bounds. |
| Diverse infrastructure failures | Stub timeouts, 401, 429, 5xx; verify only permitted errors retry. |
| Exceeded deadlines | Fake clock/scheduler verifying total duration and retry cancellation. |
| Telemetry failure | Have `TraceSink` throw; verify defined policy on business impact. |
| Tokens/PII in exceptions | Use canary markers to check logs, cause chains, trace attributes, and response mappers. |
| Layered retries | Instrument real adapter to count outbound attempts. |
| Premature resource close | Test lifecycle/shutdown while requests are in flight. |

## 10. Scope, Lifecycle, and Ownership When Chaining Multiple Decorators

A decorator **holds a reference** to its delegate. Holding a reference does not mean owning the right to close that resource.

In the demo:

- `PriceService` *borrows* `PriceLookup`; it never calls `close()`.
- `TracingPriceLookup` references `TraceSink`; it neither initializes nor manages the tracing system's lifecycle.
- `CachingPriceLookup` owns its illustrative map, not shared infrastructure resources.
- `RetryingPriceLookup` holds `RetryPause`; a production version may need a scheduler/executor owned at a defined scope.
- `FlakyPriceAdapter` holds no real connections. If replaced with a real HTTP client/pool, the composition root or lifecycle manager must close resources cleanly after stopping new requests and finishing dependent in-flight requests.

### 10.1. Do Not Mix Request Scope into Shared Decorators

An application-shared `CachingPriceLookup` may hold entries for multiple tenants. That is only safe if cache keys, authorization, retention, and concurrency are properly designed. Never pass a specific `RequestContext` into a singleton decorator and retain it application-wide.

If lookup depends on the current user/permissions, pass context data via appropriate parameters, or create request-scoped graphs with exact scope. A factory/provider can help create short-lived dependencies, provided ownership is contracted and it does not turn into a Service Locator.

### 10.2. Which Components Must Be Thread-Safe?

If multiple requests share the same graph:

- `PriceService` itself has no mutable fields after construction, yet concurrent safety still depends on its delegate.
- `CachingPriceLookup` uses a mutable `HashMap`, **not thread-safe**.
- `FlakyPriceAdapter` holds mutable counters and remaining failure counts, strictly for single-threaded demos.
- `TracingPriceLookup` stores no per-request state, yet `TraceSink` must support concurrent usage per contract.
- Production `RetryPause` must obey concurrency, interruption/cancellation, and deadline rules.

DI/containers do not automatically make injected objects thread-safe. Singleton scope makes it even more likely that calls share instances, so concurrency requirements must be stated explicitly.

### 10.3. Closing Order Differs from Wrapping Order

At graph construction time, the root may wrap `RemotePriceAdapter` with retry, cache, and tracing. At shutdown, look at **which resource still depends on which other resource to finish cleanup**, rather than mechanically reversing the wrapper order.

For HTTP clients, metrics exporters, and caches with background schedulers, specify who owns `close()` and avoid double-closing the same resource because multiple decorators hold references to it. Drain active work before closing shared dependencies.

## 11. When Are Decorators Unnecessary, and When Can Frameworks Help?

Not every logging, caching, or retry behavior deserves its own decorator:

- A local log statement explaining a business decision can live inside the service if it avoids unnecessary infrastructure coupling and data leaks.
- **Purely internal algorithmic caching** such as memoizing a value computation does not necessarily need an infrastructure interface.
- An SDK client with reliable, properly configured built-in retries may not need an extra retry decorator.
- A framework may support interceptors/AOP, filters, cache annotations, or resilience policies. These are useful when managed centrally and tested for actual ordering and scope.

However, when using a framework:

1. **Never inject a global container into a service** to look up loggers, caches, or retry handlers itself.
2. **Verify proxy mechanics:** self-invocation, unintercepted methods, interceptor ordering, and exception mapping can alter behavior depending on the framework.
3. **Distinguish annotations carrying technical policy from those carrying business semantics.** A caching annotation on a tenant-scoped query must never overlook cache keys and scope.
4. **Audit retries across every layer:** SDK, client, service, proxy, queue, and gateway; bound total attempts.
5. **Measure real performance and failure modes**, rather than assuming configuration guarantees correctness.

Plain Java is especially helpful for demonstrating that a DI container **is not a prerequisite for DI**, and that design responsibility rests in contracts and assembly.

## 12. Refactoring Workflow for a Service Mixing Logging, Caching, and Retries

Suppose an `InventoryService` directly imports an HTTP client, cache manager, and retry SDK. Refactor step by step:

1. **Identify the business behavior:** does the service need inventory data or does it need to manage networking itself? Define an `InventoryReader` port with fitting input/output types.
2. **Create the infrastructure adapter:** `HttpInventoryReader` implements the port, encapsulating HTTP status codes, auth, timeouts, and SDK exception translation.
3. **Choose boundary techniques:** add `CachingInventoryReader` if needed, `RetryingInventoryReader` if retries are safe, and `TracingInventoryReader` if tracing is needed.
4. **Lock down contracts:** cache keys by tenant/warehouse/product, TTL/invalidation, retryable errors, attempt caps, deadlines, allowlisted log fields, ownership, and scope.
5. **Assemble in the composition root:** inject the chosen chain into `InventoryService`; remove unused infrastructure imports from the service.
6. **Test in layers:** business unit tests with fake `InventoryReader`; decorator tests with fakes/clocks; integration tests for the real HTTP adapter and retry/cache configuration.
7. **Monitor post-deployment:** separate logical calls from backend attempts, track cache hit/miss rates, latency, retry exhaustion, and cleanup errors. Tune policies from real metrics.

Do not turn extracting decorators into a goal for its own sake. If a class accumulates too many dependencies or conflicting policies, revisit service responsibilities and business boundaries before adding more abstractions.

## 13. Hands-On Exercise: Quoting and Payment Capture

**Context:** an application has `QuoteService` to read reference prices and `PaymentService` to create payment transactions. `QuoteService` calls a timeout-prone price-reading API; `PaymentService` calls a side-effecting API that supports an idempotency key. Pricing depends on tenant, currency, and price-list version.

Complete the following:

1. **Design contracts:** define `QuoteReader` and `PaymentGateway` in business terms. Specify which classes are allowed to know raw HTTP statuses or SDK exceptions.
2. **Assemble the quote graph:** create `HttpQuoteReader`, `RetryingQuoteReader`, `CachingQuoteReader`, and `TracingQuoteReader`. Sketch your chosen order and explain how it affects hit/miss rates, attempt counts, and traces.
3. **Design the cache key:** include at least tenant, currency, product, and price-list version. Specify TTL, invalidation, capacity, and handling price updates.
4. **Pick a retry policy:** specify retryable error classes, total attempts, timeout/deadline, backoff, and how to measure real backend calls. List non-retryable cases.
5. **Protect telemetry data:** define event codes and permitted metadata; explain why dumping raw tokens/requests/exceptions is unsafe.
6. **Analyze payments:** can you reuse `RetryingQuoteReader`'s strategy directly on `PaymentGateway.capture`? What idempotency guarantees are needed, and what tests are needed when the request succeeds but the response is lost?
7. **Write plain-Java tests:** fake adapter fails twice then succeeds; assert attempt count, cache hits, keys across tenants/currencies, event logs, and terminal failure.
8. **Manage lifecycle:** who creates/closes the HTTP client, cache scheduler, and metrics exporter? How do you prevent shutdown from closing clients while requests are running?
9. **Framework considerations:** if DI container/AOP provides cache and retry annotations, how do you verify interception order, self-invocation, and scope compatibility?

**Reference hints:** `QuoteService` sees only `QuoteReader`, while the composition root selects adapters/decorators. Cache keys must include every factor affecting price and access permissions; retries apply only to operations safe under their contract. Side-effecting payments require an idempotency key honored by the receiver, status-verification mechanisms, and lost-response tests; you cannot rely on a naive `catch(timeout) { retry(); }`. Telemetry restricts fields via an allowlist; integration tests remain necessary to verify real HTTP calls, status mapping, timeouts, and resource cleanup.

**Key takeaway:** Combining logging, caching, and retries with DI is how you **move infrastructure mechanisms out of business logic**, not hide everything inside a container. Keep contracts small and consumer-driven, wire adapters and decorators at the composition root, specify explicit cache/retry/logging policies, test in plain Java, and manage scope and lifecycles. Only after understanding those boundaries should you adopt a DI container or interceptors to reduce repetitive wiring.

# Lazy Initialization and When Errors Surface

## 1. Why Does Dependency Creation Timing Affect Reliability?

In **Dependency Injection (DI)**, a class receives the objects it needs from the outside instead of instantiating them itself. This is one way to implement **Inversion of Control (IoC)**: the composition root decides how to create, configure, and wire objects. **Constructor injection** makes mandatory dependencies visible in the constructor signature, yet it **does not require every dependency to be instantiated right when the application starts**.

For example, `ReportService` needs a `ReportSource` to fetch report data. If the composition root creates `RemoteReportSource` at startup, errors during data-source creation have a chance to appear **before the application begins accepting work**. If the root passes a **provider/factory** and creates `RemoteReportSource` only on first access, the same error may appear only **when a real request hits that feature**.

This distinction is called **eager initialization** vs. **lazy initialization**. Laziness is a decision about *when initialization occurs*, whereas DI is a decision about *who supplies the dependency*. They can work together, but they are not synonymous.

After this lesson, you can:

- Distinguish eager initialization, one-time lazy initialization, and creating a new instance per provider call.
- Explain when configuration/initialization errors surface at startup, on first use, or during a later request.
- Design explicit factories/providers in plain Java while keeping application services independent of dependency creation details.
- Test creation counts, error timing, retry policies, and `close()` behavior of lazily initialized dependencies.
- Assess concurrency, scope, ownership, and application readiness risks before moving to a DI container.

## 2. Eager and Lazy Within the Same Dependency Graph

Suppose an application graph needs a report source:

```text
ReportController
       |
       v
  ReportService
       |
       v
   ReportSource <------- RemoteReportSource
   (contract)            (concrete adapter)
```

Both wiring approaches can use constructor injection:

**Eager:** the composition root creates `RemoteReportSource`, then passes the created instance into `ReportService`.

```java
// Pseudocode: concrete types are not declared here.
RemoteReportSource source = new RemoteReportSource(config);
ReportService service = new ReportService(source);
```

**Lazy:** the composition root creates a deferring object or provider. The service still receives `ReportSource`, yet the internal implementation creates the remote adapter only when truly needed.

```java
// Pseudocode: LazyReportSource acts as ReportSource.
ReportSource source = new LazyReportSource(
        () -> new RemoteReportSource(config));
ReportService service = new ReportService(source);
```

Both examples shift implementation selection to the **composition root**. The difference is how the root **schedules the creation** of an expensive or failure-prone adapter.

### 2.1. Timeline of Errors

```text
EAGER
  startup ---- create source ---- READY ---- request ---- use source
                  |
                  +-- creation error: can block READY

LAZY
  startup ---- create provider ---- READY ---- request ---- first get()
                                            |
                                            +-- creation error: request fails

WARMED-UP LAZY
  startup ---- create provider ---- warmUp() ---- READY ---- request
                                      |
                                      +-- warm-up error: can block READY
```

**Core point:** laziness can **shift when an error surfaces**, not eliminate the error. An application can start successfully, report itself ready, and yet fail on a rarely called feature's first invocation due to a bad token, unreachable DNS, or missing configuration.

Conversely, eager initialization **does not guarantee all errors will be caught at startup**. A constructor may not test the actual connection, credentials may expire later, and any network call can still fail while serving traffic. Catching issues before READY requires an **actual readiness check that verifies critical conditions**, not just calling `new`.

## 3. Distinguishing Creation Timing, Instance Count, and Sharing Scope

Three properties are easily conflated:

| Question | Example decision |
| --- | --- |
| **Created when?** | At bootstrap, on first access, or whenever a request starts. |
| **How many instances?** | One cached instance, one instance per call, or one instance per scope. |
| **How long does it live?** | Application lifetime, within one request/task, or until a session ends. |

`Supplier<T>` in Java is simply a contract that **returns a value when `get()` is called**. It does not inherently promise a lazy singleton, caching, or automatic resource closing.

```java
// Means only creating a new instance each time get() is called:
java.util.function.Supplier<Worker> factory = Worker::new;

// Means only always returning an existing instance:
Worker shared = new Worker();
java.util.function.Supplier<Worker> provider = () -> shared;
```

The snippet above only illustrates semantics; `Worker` is a hypothetical class. To achieve **one-time lazy initialization**, you must design an instance-caching mechanism and concurrency policy on top. A container can offer similar scopes, yet the exact meaning of `Provider.get()`, `@Lazy`, singleton, and prototype depends on the specific framework and configuration.

### 3.1. Comparison Table

| Creation approach | When initialization work runs | Typical creation count | Where constructor errors appear |
| --- | --- | --- | --- |
| Eager at composition root | Before the application is ready. | Once for root-created instances, or per configuration. | At bootstrap. |
| Lazy cached single instance | First access needing the value. | Once if successful and cached. | On first access. |
| Fresh-creating factory | Each time the factory is called. | Every call, unless the factory manages its own cache. | On any call. |
| Request-scoped provider | When needed during a request, reusable within the same request. | One instance per request if the contract specifies it. | Inside the request where it is created. |
| Warmed-up lazy before READY | When `warmUp` runs during bootstrap. | Typically once if caching succeeds. | During warm-up, before READY. |

Creating *per call* is not necessarily request scope; one request can call a provider multiple times. If you want the same request to share the same instance, caching must be bound to that request's identity and lifecycle.

## 4. Runnable Example: Factory, Lazy Decorator, and Service Keeping Its Constructor Unchanged

We build a program without a DI container. `ReportService` always receives `ReportSource` via constructor. The composition root tests both eager and lazy modes using an event-tracking adapter.

To focus on creation timing, `TrackedReportSource` only simulates opening a data source. It does not perform real HTTP or database work. A `LazyReportSource` **implements the same business contract**, holds a factory, and initializes the adapter on the first `load` call.

Put the following code in `LazyInitializationDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.function.Supplier;

// Contract used by the service.
interface ReportSource {
    String load(String reportId);
}

// Adapter simulating an expensive, closeable resource.
final class TrackedReportSource implements ReportSource, AutoCloseable {
    private final List<String> events;
    private boolean closed;

    TrackedReportSource(List<String> events, boolean failToCreate) {
        this.events = Objects.requireNonNull(events, "events");
        events.add("source:create");

        if (failToCreate) {
            events.add("source:failed");
            // Example assumes no resource was allocated before throwing.
            throw new IllegalStateException("Unable to initialize source");
        }

        events.add("source:ready");
    }

    @Override
    public String load(String reportId) {
        if (closed) {
            throw new IllegalStateException("Source already closed");
        }
        events.add("source:load:" + reportId);
        return "data:" + reportId;
    }

    @Override
    public void close() {
        if (!closed) {
            closed = true;
            events.add("source:close");
        }
    }
}

// A lazy decorator: creates and caches the source on first use.
// This code is for SEQUENTIAL demo execution, not thread-safe.
final class LazyReportSource implements ReportSource, AutoCloseable {
    private final Supplier<TrackedReportSource> factory;
    private TrackedReportSource instance;
    private boolean closed;

    LazyReportSource(Supplier<TrackedReportSource> factory) {
        this.factory = Objects.requireNonNull(factory, "factory");
    }

    private TrackedReportSource getOrCreate() {
        if (closed) {
            throw new IllegalStateException("Lazy source already closed");
        }
        if (instance == null) {
            instance = Objects.requireNonNull(
                    factory.get(), "Factory returned null");
        }
        return instance;
    }

    // Can be used when readiness must be verified before serving traffic.
    void warmUp() {
        getOrCreate();
    }

    @Override
    public String load(String reportId) {
        return getOrCreate().load(reportId);
    }

    @Override
    public void close() {
        if (closed) {
            return;
        }
        closed = true;
        if (instance != null) {
            instance.close();
        }
    }
}

// Unaware of whether the dependency was created eagerly or lazily.
final class ReportService {
    private final ReportSource source;

    ReportService(ReportSource source) {
        this.source = Objects.requireNonNull(source, "source");
    }

    String export(String reportId) {
        if (reportId == null || reportId.trim().isEmpty()) {
            throw new IllegalArgumentException("Invalid report ID");
        }
        return "EXPORT[" + source.load(reportId) + "]";
    }
}

public class LazyInitializationDemo {
    public static void main(String[] args) {
        List<String> eagerEvents = new ArrayList<>();

        // EAGER: adapter is created before announcing app ready.
        try (TrackedReportSource source =
                     new TrackedReportSource(eagerEvents, false)) {
            ReportService service = new ReportService(source);
            eagerEvents.add("app:ready");
            eagerEvents.add(service.export("E1"));
        }
        System.out.println("EAGER = " + eagerEvents);

        List<String> lazyEvents = new ArrayList<>();

        // LAZY: wrapper created first; real adapter not created yet.
        try (LazyReportSource source = new LazyReportSource(
                () -> new TrackedReportSource(lazyEvents, false))) {
            ReportService service = new ReportService(source);
            lazyEvents.add("app:ready");
            lazyEvents.add(service.export("L1"));
            lazyEvents.add(service.export("L2"));
        }
        System.out.println("LAZY  = " + lazyEvents);
    }
}
```

Compile and run:

```bash
javac LazyInitializationDemo.java
java LazyInitializationDemo
```

Expected output (the event sequence is what to observe):

```text
EAGER = [source:create, source:ready, app:ready, source:load:E1, EXPORT[data:E1], source:close]
LAZY  = [app:ready, source:create, source:ready, source:load:L1, EXPORT[data:L1], source:load:L2, EXPORT[data:L2], source:close]
```

### 4.1. What the Example Proves

- With **eager**, `source:create` appears before `app:ready`; an error thrown in the source's constructor prevents reaching the example's READY step.
- With **lazy**, `app:ready` appears before `source:create`. Merely creating `LazyReportSource` does not create the real source yet.
- Two `export` calls in the lazy branch produce only **one** `source:create` event. `LazyReportSource` caches the instance after successful initialization.
- `ReportService` does not change; its dependency remains `ReportSource`. Initialization style is decided at the **composition root**, true to DI/IoC.
- `LazyReportSource` owns the adapter created by the factory; when the wrapper closes, the adapter closes if it was created. The eager branch is owned directly by the root via `try-with-resources`.

**Limitation:** `getOrCreate` and `close` mutate fields without synchronization; the example is safe only for **sequential** execution. Do not inject this implementation as-is as a singleton serving concurrent requests in a web server.

### 4.2. Lazy Does Not Mean Moving Creation Control Into the Service

One anti-pattern is letting `ReportService` pick the concrete adapter itself:

```java
// Illustrative code to avoid if you want explicit DI:
final class HiddenCreationReportService {
    private ReportSource source;

    String export(String id) {
        if (source == null) {
            source = new RemoteReportSource(); // Infrastructure detail inside service.
        }
        return source.load(id);
    }
}
```

`RemoteReportSource` here is a hypothetical class. Even though creation is deferred, `HiddenCreationReportService` still bears responsibility for choosing the implementation and managing initialization. **Lazy initialization does not by itself create DI.** Move the choice back to the composition root, inject an appropriate factory or wrapper, and manage ownership explicitly.

## 5. Testing Error Timing: Startup vs. First Use

The most important difference is not line count, but **where the observable error surfaces**. Save the following plain Java test into `LazyInitializationTest.java`, in the same directory as the demo file.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public class LazyInitializationTest {
    static void assertEvents(
            List<String> actual, String... expected) {
        List<String> expectedList = Arrays.asList(expected);
        if (!expectedList.equals(actual)) {
            throw new AssertionError(
                    "Expected: " + expectedList + ", actual: " + actual);
        }
    }

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        // EAGER: initialization error occurs right at bootstrap.
        List<String> eagerFailed = new ArrayList<>();
        boolean startupRejected = false;
        try {
            new TrackedReportSource(eagerFailed, true);
        } catch (IllegalStateException expected) {
            startupRejected = true;
        }
        check(startupRejected, "Eager must fail when creating source");
        assertEvents(eagerFailed, "source:create", "source:failed");

        // LAZY: wrapper constructs successfully, error appears on use.
        List<String> lazyFailed = new ArrayList<>();
        boolean firstUseRejected = false;
        try (LazyReportSource lazy = new LazyReportSource(
                () -> new TrackedReportSource(lazyFailed, true))) {
            ReportService service = new ReportService(lazy);
            lazyFailed.add("app:ready");
            try {
                service.export("L1");
            } catch (IllegalStateException expected) {
                firstUseRejected = true;
            }
        }
        check(firstUseRejected, "Lazy must fail on first use");
        assertEvents(lazyFailed,
                "app:ready", "source:create", "source:failed");

        // LAZY: if unused, real source is neither created nor closed.
        List<String> unused = new ArrayList<>();
        try (LazyReportSource lazy = new LazyReportSource(
                () -> new TrackedReportSource(unused, false))) {
            check(unused.isEmpty(), "Creating wrapper must not initialize source");
        }
        check(unused.isEmpty(), "Unused wrapper must not create source");

        // LAZY: second use reuses the successful instance.
        List<String> used = new ArrayList<>();
        LazyReportSource lazy = new LazyReportSource(
                () -> new TrackedReportSource(used, false));
        ReportService service = new ReportService(lazy);
        check("EXPORT[data:A]".equals(service.export("A")),
                "Wrong result A");
        check("EXPORT[data:B]".equals(service.export("B")),
                "Wrong result B");
        lazy.close();
        lazy.close(); // Must not close adapter a second time.
        assertEvents(used,
                "source:create", "source:ready",
                "source:load:A", "source:load:B",
                "source:close");

        boolean rejectedAfterClose = false;
        try {
            service.export("C");
        } catch (IllegalStateException expected) {
            rejectedAfterClose = true;
        }
        check(rejectedAfterClose, "Closed source must reject usage");

        // When warmUp actively checks, error surfaces early.
        List<String> warmupFailed = new ArrayList<>();
        boolean warmupRejected = false;
        try (LazyReportSource warmup = new LazyReportSource(
                () -> new TrackedReportSource(warmupFailed, true))) {
            warmup.warmUp();
        } catch (IllegalStateException expected) {
            warmupRejected = true;
        }
        check(warmupRejected, "Warm-up failed to report error");
        assertEvents(warmupFailed, "source:create", "source:failed");

        System.out.println("PASS");
    }
}
```

Run:

```bash
javac LazyInitializationDemo.java LazyInitializationTest.java
java LazyInitializationTest
```

Expected output: `PASS`.

The tests verify:

1. **Eager fails at creation** and emits no `app:ready` event.
2. **Lazy can announce READY first** before the source fails on first access.
3. If unused, **it does not initialize** the source, nor call `close` on a nonexistent instance.
4. Two successful uses share **one** source; the wrapper closes the source exactly once per the example's contract.
5. Attempting to use it after closing must be rejected.
6. Calling `warmUp` makes the source creation error appear **during the proactive check**, before announcing READY if the composition root orders it that way.

This test verifies **lazy semantics and error timing in a single-threaded model**. It does not prove a real remote adapter can connect, nor does it prove thread safety or system correctness when connection errors happen after READY.

## 6. Initialization Errors Differ from Usage-Time Errors

At least three error categories should be distinguished:

| Error category | Example | How does Eager/Lazy affect it? |
| --- | --- | --- |
| **Configuration/initialization error** | Missing credentials, malformed URI, constructor throws exception. | Eager can detect at startup; lazy defers until the factory is invoked. |
| **Readiness check error** | Cannot obtain a test connection, cannot read secret from config system. | Detected only if startup/warm-up actually checks that condition. |
| **Usage-time error** | Network drop, timeout, credentials expiring hours later, invalid data. | Can happen on any call, even after eager initialization and a passing health check. |

An object-creation error can also be deferred further by the adapter's own design. For instance, an HTTP client constructor might merely store the URL, while DNS lookup happens on the first `send`. Even if the object graph is created eagerly, connection errors may still surface after READY.

### 6.1. Fail-Fast and User Experience

For dependencies **mandatory on the core execution path**, deferring errors until the first request can create an unstable experience: the app starts and reports healthy, yet real requests fail. Eager initialization or a **readiness check** can be appropriate if the check is reliable enough and its cost is acceptable.

For features that are **rarely used, optional, or resource-heavy**, laziness can reduce startup time and avoid creating unused objects. However, you must accept that the first request may pay initialization latency and encounter an error there. The system must have timeouts, error observability, and appropriate handling for that case.

There is no rule that "eager is always better" or "lazy is always optimal". The decision depends on **dependency criticality**, **creation cost**, **availability at startup**, and **acceptable failure-surfacing point**.

### 6.2. Warm-Up Is a Configuration Decision

If `LazyReportSource.warmUp()` exists, the composition root can invoke it proactively:

```java
// Bootstrap illustration; source and service are created as in the example.
LazyReportSource source = new LazyReportSource(
        () -> new TrackedReportSource(events, false));

source.warmUp();         // Creation errors will surface here.
events.add("app:ready");
ReportService service = new ReportService(source);
```

When warm-up creates the source successfully, subsequent uses reuse the cached instance. With that configuration, **source creation errors detectable by warm-up** surface before READY. In exchange, the app pays the initialization cost at startup, losing that portion of deferral benefit. Failures occurring during later usage can still arise.

## 7. If Lazy Initialization Fails, Should It Retry?

`LazyReportSource` in section 4 **assigns `instance` only after `factory.get()` succeeds**. When the factory throws an exception, `instance` remains `null`; the next access will try creating again.

That is an **implicit retry policy** of the example, not a mandatory property of lazy initialization. Another implementation might cache the first error and rethrow it on every subsequent call.

| Policy on creation error | Behavior | Risks/considerations |
| --- | --- | --- |
| **Retry on next `get`** | Every call may retry initialization. | Can cause connection storms, repeated resource creation, and mask unrecoverable config errors. |
| **Cache the error** | First error is saved; subsequent calls rethrow it. | A transient glitch renders the component unrecoverable without reset/restart. |
| **Controlled retry** | Applies backoff, retry limits, timeout, or circuit breaker. | Needs an explicit state machine, observability, concurrency, and shutdown rules. |
| **Fail-fast at startup** | Calls mandatory warm-up/validation before READY. | May slow startup or block startup when an optional system is down. |

Choose the policy **explicitly**. If a factory fails **after partially opening resources**, the factory/adapter itself must clean up what it opened before throwing. A lazy wrapper cannot close an instance it never received.

For instance, when creating a connection involves two steps ("open socket → authenticate"), an authentication error must close the opened socket. Never assume an outer `try-with-resources` around `new RemoteClient(...)` will close an object whose constructor never returned.

**Required test:** use a counter-driven or fake factory that fails on the first call and succeeds on the second; verify call counts match the chosen policy. If you choose error caching, verify the factory is not called again. For retry with backoff, test schedules with a controllable clock/scheduler rather than sleeping for real.

## 8. Concurrent First Use: Multiple Threads Triggering Dependency Creation

In a web application, two requests may hit a lazy singleton for the first time simultaneously. Checking `if (instance == null)` without synchronization lets **both threads create an instance** or observe an unsafely published object. This violates the create-once goal, can leak resources, and produces hard-to-reproduce bugs.

One way to implement safe one-time **initialization** in Java is:

```java
// Partial caching illustration; assumes T and factory are declared.
private T instance;
private final java.util.function.Supplier<T> factory;

synchronized T getOrCreate() {
    if (instance == null) {
        instance = java.util.Objects.requireNonNull(
                factory.get(), "factory returned null");
    }
    return instance;
}
```

This is **pseudocode inside a generic class**, not a standalone file. `synchronized` ensures threads calling the same method do not run initialization concurrently along this path, and safely publishes the instance under that lock. However:

- **It does not make `T` itself thread-safe**: all business calls on the shared instance must still obey `T`'s concurrency contract.
- **It does not fully handle the `close()` lifecycle**: if one thread retrieves the instance and starts using it while another thread immediately closes it, the in-flight call can fail.
- **It does not handle dependency cycles or a factory calling back into the provider**: a lazy mechanism may need reentrancy detection to fail cleanly instead of recursing infinitely.
- **It does not decide initialization-failure handling**: when the factory throws, this synchronized method lets subsequent calls retry unless state is tracked.
- **It can pile load onto first requests**: slow initialization makes competing requests wait on the same lock.

In production, design an explicit **state machine** such as `NEW`, `INITIALIZING`, `READY`, `FAILED`, `CLOSING`, `CLOSED`, with rules for waiting, cancellation, retry, and closing while serving. Or take the simpler path: create the dependency eagerly at bootstrap or let a DI container manage it in a supported scope.

## 9. Where Should Providers/Factories Live in the Architecture?

When a service directly accepts `Supplier<ReportSource>`, it can call `get()` on every processing pass. Then the service must understand **when to create**, **whether it may retain the instance**, and possibly lifecycle rules. Sometimes that is a legitimate responsibility—such as creating a new `UnitOfWork` per task—but it should not be the default for shared dependencies.

There are three common approaches:

### 9.1. Inject a Pre-Wired Instance (Preferred for Mandatory, Stable Dependencies)

```java
ReportService service = new ReportService(new CachedReportSource(...));
```

`CachedReportSource` is an illustrative name for a concrete implementation. The service receives `ReportSource` and knows nothing about how it was created. The composition root retains full control.

### 9.2. Inject a Lazy Decorator Implementing the Same Business Interface

```java
ReportSource source = new LazyReportSource(
        () -> new TrackedReportSource(events, false));
ReportService service = new ReportService(source);
```

This is the approach in section 4: the service still sees only `ReportSource`, while the decorator manages deferred creation and caching. The composition root defines who closes the wrapper, thereby closing the instance if initialized.

### 9.3. Inject a Factory When Business Logic Truly Needs a New Instance Per Task

```java
interface UnitOfWork extends AutoCloseable {
    void commit();
    @Override
    void close();
}

interface UnitOfWorkFactory {
    UnitOfWork open();
}

final class ImportService {
    private final UnitOfWorkFactory workFactory;

    ImportService(UnitOfWorkFactory workFactory) {
        this.workFactory = java.util.Objects.requireNonNull(
                workFactory, "workFactory");
    }

    void importOne() {
        try (UnitOfWork work = workFactory.open()) {
            // Perform business logic within one unit of work.
            work.commit();
        }
    }
}
```

This snippet illustrates the interface and import method; a real adapter must define data operations, rollback, commit, and close according to contract. Here **creating fresh per task is the intent of the use case**, so injecting a factory is the natural choice. The factory is selected at the composition root; `ImportService` owns the unit of work returned from `open()` within the method's scope, if the contract specifies so.

**Do not use a Service Locator** from business classes:

```java
// Anti-pattern illustration:
ReportSource source = GlobalContainer.get(ReportSource.class);
```

Here dependencies become hidden, the business class depends on a global container API, and tests must set up an implicit registry. A provider passed explicitly via constructor means something very different from reaching out for a provider anywhere.

## 10. Scope and Ownership Under Lazy Initialization

**Laziness does not define scope.** A wrapper can live for the whole application, live within a request, or be recreated per task. What must be specified is the lifetime of the wrapper, the real instance, and the resources the real instance owns.

| Configuration | Appropriate use | What must be controlled |
| --- | --- | --- |
| Application lazy singleton | Expensive, rarely used adapter that can be shared safely. | First-use concurrency, cold-start latency, closing after draining. |
| Request-scoped lazy | A dependency needed only in certain branches of a request. | Same instance within a request, cleanup even on failure, never retained to the next request. |
| Task-scoped factory | A separate transaction, temp file, or unit of work per job. | Each task opens/closes its resource properly, safe cancellation/retry. |
| Session-scoped lazy | Component needed across multiple requests in a session. | Concurrent requests, expiration, storage, and allowed retained data. |

### 10.1. Closing When Never Created

A lazy wrapper may go through its entire lifecycle without ever calling the factory. On `close()`, it must **not initialize a new resource just to close it**, and must mark the wrapper closed to reject future uses. `LazyReportSource` in the example does this.

### 10.2. Closing After Creation

If the wrapper **owns the instance** created by the factory, it must close the instance when the scope ends per contract. If the factory returns a shared instance **owned elsewhere by the composition root**, the wrapper must usually not close that instance itself. There is no rule that "whoever calls `get()` gets to `close()`"; ownership must be agreed upon in the design.

### 10.3. In-Flight Initialization and Concurrent Shutdown

A request may be creating a lazy dependency just as the application receives a shutdown signal. The system must pick a rule: wait for initialization to finish and then close, cancel initialization if possible, or reject new creations once shutdown has started. Never enter `CLOSED` state and still let the factory create a new resource with no owner left to close it.

A typical suitable shutdown order is: **stop accepting new work → drain remaining work → close request/task scopes → close application dependencies**. Note that the demo code only illustrates a single-threaded sequence; multi-threaded environments require dedicated synchronization and draining policies.

## 11. Deciding Between Eager and Lazy: Questions to Answer

A system can use eager creation for core features and lazy creation for secondary ones. Before choosing, check:

1. **Is the dependency mandatory to report READY?** If core functionality fails without it, use fail-fast or an appropriate readiness check.
2. **What is the creation cost?** Measure actual time, connections, memory, and startup impact; do not optimize on the assumption "lazy is always faster".
3. **How many requests will suffer first-use latency?** A rare request may tolerate cold start; the first request on a critical path may not.
4. **What is the failure policy?** Retry, error caching, timeouts, or startup failure must be explicitly defined, especially for remote dependencies.
5. **Who owns the instance and when does it close?** Does the factory create new objects or return shared ones? If creation fails partway, who cleans up?
6. **What is the concurrency level?** Can two first accesses and shutdown happen simultaneously? Is the created instance thread-safe?
7. **What do tests verify?** Include eager bootstrap failure, lazy first-use failure, creation count, caching, retry/close, and failures after READY.

**Design takeaway:** for mandatory, lightweight dependencies, constructor injection with eager wiring is usually easy to reason about. For expensive or rarely used dependencies, laziness can be worth considering once **first-use errors, concurrency, and ownership** are intentionally designed.

## 12. Practical Exercise: Choosing Error-Surfacing Points for Features

**Context:** a system has `PaymentGateway` for core checkout payments, `RecommendationClient` for product recommendations, and `ExportClient` for a rarely run data-export job.

Do the following:

1. Draw the object graph for `CheckoutService`, `RecommendationService`, and `ExportJob`. Mark where the composition root creates instances and where providers/factories are injected.
2. For `PaymentGateway`, decide whether to initialize eagerly, warm up, or lazily; state what real condition must hold before the system declares itself READY.
3. For `RecommendationClient`, propose a handling policy when the adapter fails on first initialization. If recommendations are optional, how should that be expressed without hiding errors in mandatory features?
4. For `ExportClient`, choose between creating once or per job; state where resources close, how retries are handled, and what happens if a job is canceled.
5. Use a `Supplier` with a counter to write a test verifying the source is created only when needed, created the exact number of times, and never created after `close()`.
6. Make a factory fail on the first call and succeed on the second; describe the outcome under retry, error caching, or fail-fast.
7. Suppose two concurrent requests call a lazy source simultaneously; explain why `if (instance == null)` alone is insufficient and design an appropriate concurrency test.
8. List at least two reasons why **a succeeding constructor** still does not guarantee a dependency can serve real requests.

**Reference hints:** `PaymentGateway` on the core payment path generally needs verified readiness before taking traffic, though no check eliminates all runtime failures. `RecommendationClient` can be lazy if a graceful degradation policy for optional features is clearly defined. `ExportClient` can be created in task scope if it holds per-job resources; a provider does not automatically create the right scope without a contract. Every option must separate *creation timing*, *instance count*, *sharing scope*, and *resource ownership*.

**Key takeaway:** Lazy initialization in DI shifts **when a dependency is created** and can shift **when errors surface** from startup to first use. Factories/providers help defer or scope creation, yet do not automatically solve caching, retry, thread safety, or lifecycle. Wire explicitly at the composition root, verify in plain Java, and only use a DI container to automate after you clearly understand these rules.

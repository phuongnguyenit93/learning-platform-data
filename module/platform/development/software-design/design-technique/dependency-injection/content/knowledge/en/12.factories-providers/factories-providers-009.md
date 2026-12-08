# Testing Creation Count, Identity, and Lifecycle of Returned Objects

In the **Factory and Provider** chapter of the **Dependency Injection (DI)** module, calling `factory.open()` or `provider.get()` is not enough to conclude how many objects were created, which calls share the same instance, and who must close resources when they are no longer used.

Two similar-looking code snippets can build completely different object graphs:

```java
// Each open() is expected to create an independent session:
ReportSession first = factory.open();
ReportSession second = factory.open();

// Each get() within the same scope is expected to return a shared object:
ReportWriter a = provider.get();
ReportWriter b = provider.get();
```

If the contract is "new every time", we must verify `first != second`. If the contract is "shared within a scope", we must verify `a == b`. When sessions hold files, connections, or buffers, we must also verify **closing the exact number of times, at the right time, and by the right owner**.

This lesson explains how to write **plain Java** checks, without needing JUnit, mocking frameworks, or a DI container. These skills help control **constructor injection**, the **composition root**, **scope**, and **lifecycle**, before handing wiring over to a container.

## 1. Three Properties to Test Are Three Separate Questions

| Property | Question | Primary measurement |
| --- | --- | --- |
| **Creation count** | How many new instances were actually constructed? | Counter at the factory or object constructor |
| **Identity** | Do two dependency retrievals point to the exact same instance? | Reference comparison using `==` and `!=` |
| **Lifecycle** | When is the object created, used, and closed; who closes it? | Recording `create`, `use`, `close` events and checking order |

These three properties must be examined independently. A factory can be **called twice** while creating **only one instance** if it caches. Two distinct objects can hold **identical values**. An object may still be referenced after `close()` even though its internal resource has expired.

### 1.1. Distinguishing Call Count from Creation Count

Consider:

```java
ReportWriter first = provider.get();
ReportWriter second = provider.get();
```

There are **two `get()` calls**. Yet it could:

- Create two distinct instances on the two calls;
- Create one instance on the first call and return the cached instance on the next;
- Return a pre-created instance on both calls;
- Return only a proxy and construct the target object later when a method is invoked.

Therefore, placing a counter only inside `get()` does not prove how many instances were constructed. When testing, record **creation events at the exact place where the constructor is invoked or the resource is built**, while separately tracking how often the provisioning method is called.

### 1.2. Identity Is Not Value Equality

In Java:

```java
String first = new String("A");
String second = new String("A");

System.out.println(first.equals(second)); // true: equal content
System.out.println(first == second);      // false: different instances
```

For dependencies like services, sessions, or clients, the question "do they share the same object?" requires comparing with **`==`**. `equals()` can be overridden by value and does not represent reference identity. `System.identityHashCode` is also not a strictly unique ID: two distinct objects can share the same hash code. Do not use hash codes as sole proof of sharing.

### 1.3. Closing Responsibility Does Not Transfer with a Reference

Passing an object via constructor or returning it from `get()` only transfers **a reference value**. Java does not automatically transfer ownership. The contract must state clearly whether the recipient is:

- **Owning** the received resource and obligated to close it after use;
- **Borrowing** a shared object within a scope and forbidden from closing it;
- Or receiving a **factory** to create short-lived resources itself and manage each new resource.

This determines how lifecycle tests are written and how the composition root is structured.

## 2. Factories and Providers Must Have Explicit Contracts

Names like `Factory`, `Provider`, `Supplier`, `get`, `create`, and `open` do not enforce scopes by Java rules. An API named "factory" can still cache, and a provider can still create fresh instances on every call. **The properties to test must come from the designed contract**, not guesswork from names alone.

In this lesson, we deliberately choose **two distinct contracts**:

| Contract in the example | How objects are returned | Who owns the returned object? | When is it closed? |
| --- | --- | --- | --- |
| `ReportSessionFactory.open()` | Creates a **new session** on each successful call | Caller of `open()` | After each operation, using `try-with-resources` |
| `ReportWriterProvider.get()` | Returns **the same writer** throughout the provider's lifetime | The provider itself | When the provider/scope is closed |

These are conventions of the example, not universal rules of every framework.

To separate **usage** capability from **closing** capability, we define:

```java
interface ReportWriter {
    void write(String value);
}

interface ReportSession extends ReportWriter, AutoCloseable {
    @Override
    void close();
}
```

Callers of the factory receive `ReportSession`, so they have the `close()` API and closing responsibility. Callers of the provider receive only `ReportWriter`, the API surface for writing data; `close()` is excluded from that usage contract. The provider holds the real resource and closes it itself when the scope ends.

**Note:** narrowing the interface helps express ownership intent, yet Java has no static ownership checker. If a caller casts down to a concrete implementation, it can break the convention. Contract documentation and tests remain necessary.

## 3. Complete Example: Measuring Creation Count, Identity, and Closing Events

Create `FactoryProviderLifecycleDemo.java`. This is a plain Java program that both simulates dependencies and contains verification checks, allowing learners to observe every event.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public class FactoryProviderLifecycleDemo {

    // Exposes usage capability only.
    interface ReportWriter {
        void write(String value);
    }

    // Resource that can be closed after use.
    interface ReportSession extends ReportWriter, AutoCloseable {
        @Override
        void close();
    }

    // Lesson contract: each successful open() creates a NEW session.
    interface ReportSessionFactory {
        ReportSession open();
    }

    // Lesson contract: the same provider returns the same writer within scope.
    interface ReportWriterProvider extends AutoCloseable {
        ReportWriter get();

        @Override
        void close();
    }

    // Simulated session, recording events to a List for inspection.
    static final class RecordingSession implements ReportSession {
        final int id;
        private final List<String> events;
        boolean closed;
        int closeCalls;

        RecordingSession(int id, List<String> events) {
            this.id = id;
            this.events = Objects.requireNonNull(events, "events");
        }

        @Override
        public void write(String value) {
            if (closed) {
                throw new IllegalStateException("Session already closed");
            }
            events.add("write:" + id + ":" + value);

            // Simulated error case to test finally/close.
            if ("FAIL".equals(value)) {
                throw new IllegalStateException("Simulated write failure");
            }
        }

        @Override
        public void close() {
            closeCalls++;
            closed = true;
            events.add("close:" + id);
        }
    }

    // Counts INSTANCES CREATED at the creation point, not get() calls.
    static final class CountingSessionFactory
            implements ReportSessionFactory {

        private final List<String> events;
        private final List<RecordingSession> created = new ArrayList<>();

        CountingSessionFactory(List<String> events) {
            this.events = Objects.requireNonNull(events, "events");
        }

        @Override
        public ReportSession open() {
            int id = created.size() + 1;
            RecordingSession session = new RecordingSession(id, events);
            created.add(session);
            events.add("create:" + id);
            return session;
        }

        int creationCount() {
            return created.size();
        }

        RecordingSession createdAt(int index) {
            return created.get(index);
        }
    }

    // Caching provider; it OWNS the session created on first use.
    static final class CachedWriterProvider implements ReportWriterProvider {
        private final ReportSessionFactory factory;
        private ReportSession cached;
        private boolean closed;
        private int getCalls;

        CachedWriterProvider(ReportSessionFactory factory) {
            this.factory = Objects.requireNonNull(factory, "factory");
        }

        @Override
        public synchronized ReportWriter get() {
            if (closed) {
                throw new IllegalStateException("Provider already closed");
            }
            getCalls++;

            if (cached == null) {
                cached = Objects.requireNonNull(
                        factory.open(), "Factory returned null");
            }
            return cached;
        }

        int getCallCount() {
            return getCalls;
        }

        @Override
        public synchronized void close() {
            if (closed) {
                return;
            }
            closed = true;

            if (cached != null) {
                cached.close();
            }
        }
    }

    // Consumer A receives a FACTORY, creating resources per operation.
    static final class ReportJob {
        private final ReportSessionFactory factory;

        ReportJob(ReportSessionFactory factory) {
            this.factory = Objects.requireNonNull(factory, "factory");
        }

        void run(String value) {
            // Per factory contract, job owns the returned session.
            try (ReportSession session = factory.open()) {
                session.write(value);
            }
        }
    }

    // Consumer B receives a pre-created WRITER; does not close it.
    static final class SummaryService {
        private final ReportWriter writer;

        SummaryService(ReportWriter writer) {
            this.writer = Objects.requireNonNull(writer, "writer");
        }

        void publish(String value) {
            writer.write(value);
        }
    }

    static void require(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    // Tests the fresh-per-call factory case.
    static void testNewPerCall() {
        List<String> events = new ArrayList<>();
        CountingSessionFactory factory = new CountingSessionFactory(events);
        ReportJob job = new ReportJob(factory);

        require(factory.creationCount() == 0,
                "Factory must be initially empty");

        job.run("A");
        job.run("B");

        require(factory.creationCount() == 2,
                "Expected two constructed sessions");
        require(factory.createdAt(0) != factory.createdAt(1),
                "Each open() must return a different instance");
        require(factory.createdAt(0).closed
                        && factory.createdAt(1).closed,
                "Both operation sessions must be closed");
        require(factory.createdAt(0).closeCalls == 1
                        && factory.createdAt(1).closeCalls == 1,
                "Each session must be closed exactly once");

        require(events.equals(List.of(
                        "create:1", "write:1:A", "close:1",
                        "create:2", "write:2:B", "close:2")),
                "Wrong lifecycle order: " + events);
    }

    // Tests that the resource is still closed when the operation fails.
    static void testCloseOnFailure() {
        List<String> events = new ArrayList<>();
        CountingSessionFactory factory = new CountingSessionFactory(events);
        ReportJob job = new ReportJob(factory);

        boolean failed = false;
        try {
            job.run("FAIL");
        } catch (IllegalStateException expected) {
            failed = true;
        }

        require(failed, "Expected simulated write failure");
        require(factory.creationCount() == 1,
                "Exactly one session should have been created");
        require(factory.createdAt(0).closeCalls == 1,
                "try-with-resources must close after failure");
        require(events.equals(List.of(
                        "create:1", "write:1:FAIL", "close:1")),
                "Unexpected failure lifecycle: " + events);
    }

    // Tests lazy, cached provider and ownership.
    static void testCachedProvider() {
        List<String> events = new ArrayList<>();
        CountingSessionFactory factory = new CountingSessionFactory(events);
        CachedWriterProvider provider = new CachedWriterProvider(factory);

        require(factory.creationCount() == 0,
                "Provider construction must be lazy");

        ReportWriter first = provider.get();
        ReportWriter second = provider.get();

        require(provider.getCallCount() == 2,
                "get() should have been called twice");
        require(factory.creationCount() == 1,
                "Two gets must construct only one instance");
        require(first == second,
                "The same provider must return the same instance");

        SummaryService service = new SummaryService(first);
        service.publish("SUMMARY");

        require(factory.createdAt(0).closeCalls == 0,
                "Borrowing consumer must not close shared writer");

        provider.close();
        provider.close(); // Repeated provider closing must be safe per contract.

        require(factory.createdAt(0).closeCalls == 1,
                "Provider must close its session exactly once");

        boolean rejected = false;
        try {
            provider.get();
        } catch (IllegalStateException expected) {
            rejected = true;
        }
        require(rejected, "Closed provider must reject get()");
        require(factory.creationCount() == 1,
                "Closed provider must not create more sessions");

        require(events.equals(List.of(
                        "create:1", "write:1:SUMMARY", "close:1")),
                "Unexpected cached provider lifecycle: " + events);
    }

    // Unused provider closes without opening any resource.
    static void testCloseBeforeFirstGet() {
        CountingSessionFactory factory =
                new CountingSessionFactory(new ArrayList<>());

        try (CachedWriterProvider unused =
                new CachedWriterProvider(factory)) {
            require(factory.creationCount() == 0,
                    "Creating provider must not create session");
        }

        require(factory.creationCount() == 0,
                "Closing unused provider must not create session");
    }

    // Each provider represents a scope: shared within scope,
    // not shared across two scopes.
    static void testTwoScopes() {
        CountingSessionFactory factory =
                new CountingSessionFactory(new ArrayList<>());

        try (CachedWriterProvider scopeOne =
                    new CachedWriterProvider(factory);
             CachedWriterProvider scopeTwo =
                    new CachedWriterProvider(factory)) {

            ReportWriter oneA = scopeOne.get();
            ReportWriter oneB = scopeOne.get();
            ReportWriter twoA = scopeTwo.get();

            require(oneA == oneB, "Same scope should reuse instance");
            require(oneA != twoA, "Different scopes need different instances");
            require(factory.creationCount() == 2,
                    "One instance must be created per used scope");
        }

        require(factory.createdAt(0).closeCalls == 1
                        && factory.createdAt(1).closeCalls == 1,
                "Each scope must close its own session once");
    }

    public static void main(String[] args) {
        testNewPerCall();
        testCloseOnFailure();
        testCachedProvider();
        testCloseBeforeFirstGet();
        testTwoScopes();
        System.out.println("PASS: creation, identity, lifecycle, scopes");
    }
}
```

Run with **JDK 11 or later**:

```bash
javac FactoryProviderLifecycleDemo.java
java FactoryProviderLifecycleDemo
```

Expected output:

```text
PASS: creation, identity, lifecycle, scopes
```

If any condition fails, the program throws an `AssertionError` with a message indicating the violated property.

### 3.1. Why Does This Test Suite Measure Creation Events Accurately?

`CountingSessionFactory.creationCount()` reflects the size of the `created` list, which grows **right when a new `RecordingSession` is instantiated in `open()`**. Meanwhile, `CachedWriterProvider.getCallCount()` increments by the number of `get()` calls.

Thus:

```text
provider.get() call 1 -> factory.open() -> create session#1
provider.get() call 2 -> return session#1
provider.get() call 3 -> return session#1

getCallCount = 3
creationCount = 1
```

If a counter were placed only in `get()`, the test would record 3 and might falsely conclude three sessions were constructed. With real caching factories or proxy layers, place the counter at **the exact instance creation boundary being measured**, not just on the public method called.

### 3.2. Why Use `==` and `!=`?

`testNewPerCall` asserts:

```java
factory.createdAt(0) != factory.createdAt(1)
```

Both elements are references to the two `RecordingSession` objects created by the factory. The `!=` check proves they are **two distinct instances**, regardless of whether their internal values happen to match.

`testCachedProvider` asserts:

```java
first == second
```

This confirms two calls to the same provider return the exact **same object**. If you need to track states of multiple objects in a tracer, you can use `IdentityHashMap<Object, String>` to label objects without relying on `equals()`.

### 3.3. Why Check Both Close Count and Order?

`closeCalls == 1` verifies the resource was closed **exactly once**. Yet it does not by itself prove closing happened **after the last use**. Therefore the test also checks the event sequence:

```text
create:1
write:1:A
close:1
```

A sequence like `create → close → write` is a lifecycle bug even though both creation count and close count equal one. A closed resource can still be referenced by a service; a `dependency != null` check fails to detect that problem.

For the shared provider, the test confirms the service only **borrows** the writer, the resource remains open while the service uses it, and the provider closes it when the scope ends.

## 4. Object Graph and Ownership Across Two Wiring Styles

### 4.1. Per-Operation Factory

```mermaid
flowchart TB
    Root["Composition root"]
    Job["ReportJob"]
    Factory["CountingSessionFactory"]
    S1["session#1"]
    S2["session#2"]

    Root -->|"injects factory"| Job
    Job -->|"field factory"| Factory
    Factory -.->|"open 1st time: creates"| S1
    Factory -.->|"open 2nd time: creates"| S2
    Job -->|"owns during operation, then closes"| S1
    Job -->|"owns during operation, then closes"| S2
```

In this diagram, `ReportJob` **owns each session returned under the `open()` contract** and closes it when the operation finishes. The arrows to the sessions here indicate **temporary per-call usage**, not that the job holds two sessions simultaneously in fields. The factory is a longer-lived dependency, injected via constructor and reusable across multiple operations.

### 4.2. Shared Provider Within a Scope

```mermaid
flowchart TB
    Root["Composition root / scope owner"]
    Provider["CachedWriterProvider"]
    Factory["CountingSessionFactory"]
    Shared["session#1"]
    A["SummaryService A"]
    B["SummaryService B"]

    Root -->|"creates and closes"| Provider
    Provider -->|"field factory"| Factory
    Provider -->|"lazy create + cache + close"| Shared
    A -->|"ReportWriter (borrowed)"| Shared
    B -->|"ReportWriter (borrowed)"| Shared
```

`SummaryService` receives only `ReportWriter` and never calls `close()` itself. The provider holds the resource and is responsible for ending its lifecycle. If two providers are created independently from the same factory, each provider has its own cache and can create a separate session when first called. That is what `testTwoScopes` verifies.

**The runtime graph varies over time:** before the first `get()`, the provider exists yet no session has been created. After `get()`, a session node and cache edge appear. After `close()`, the cached reference may still exist, yet the resource is no longer valid to use.

## 5. Testing Failure Variants of Factories and Providers

A test suite should pinpoint **the exact bug** if an implementation is mistakenly altered.

| Accidental implementation bug | Catching test | Symptom |
| --- | --- | --- |
| Factory caches a session instead of creating new | `testNewPerCall` | `creationCount != 2` or two references equal |
| Provider creates a new one on every `get()` | `testCachedProvider` | `creationCount != 1` and `first != second` |
| Provider creates eagerly inside its constructor | `testCachedProvider`, `testCloseBeforeFirstGet` | Creation count > 0 before `get()` |
| Consumer closes the shared session | `testCachedProvider` | `closeCalls` non-zero before provider closes |
| Provider forgets to close cached session | `testCachedProvider` | `closeCalls == 0` when scope ends |
| Provider closes twice on repeated `close()` | `testCachedProvider` | `closeCalls == 2` |
| Factory/session not closed when `write` throws | `testCloseOnFailure` | Missing `close:1` in trace |
| Two scopes accidentally share a global cache | `testTwoScopes` | `oneA == twoA` or wrong creation count |
| Provider still creates/issues resources after close | `testCachedProvider` | `get()` fails to throw after `close()` |

**Test limitation:** `RecordingSession` is only a fake resource. These measurements verify the creation/caching/closing logic of the code under test, not that real JDBC connections, HTTP clients, or files will behave identically. For real adapters, add integration tests covering the resource contract and underlying error handling.

### 5.1. Testing Errors Occurring Right Inside `open()`

`try-with-resources` can only close an object **if the resource-creation expression returned successfully**. If `factory.open()` throws an exception before returning a session, the caller never received a `ReportSession` to close.

When a factory creates multiple underlying resources, **the factory itself must clean up partially opened resources** if a subsequent initialization step fails.

```java
// Sketch inside a factory: suppose opening a data source and a writer.
Connection connection = openConnection();
try {
    Writer writer = openWriter(connection);
    return new CombinedSession(connection, writer);
} catch (RuntimeException | IOException error) {
    try {
        connection.close();
    } catch (Exception closeError) {
        error.addSuppressed(closeError);
    }
    throw error;
}
```

This snippet illustrates the cleanup policy and **is not part of the standalone runnable Java file in section 3**; `Connection`, `Writer`, `CombinedSession`, and `openConnection/openWriter` represent real resources that must be defined and have `throws` signatures adjusted to real APIs. What needs to be tested is: **when step two of initialization fails, step one's resource is closed**, and the root cause is not masked.

If a factory returns a fully created resource and later usage code fails, closing responsibility follows **the ownership contract of the returned value**. Those two failure points require separate tests.

### 5.2. Testing a Provider When No Resource Was Ever Created

For a lazy provider, the following sequence is valid:

```text
create provider
close provider
```

No session was created, so there is no session to close. `testCloseBeforeFirstGet` guards this behavior. If a provider called `factory.open()` inside `close()` just to have something to close, the implementation would break lazy semantics and perform unnecessary work.

### 5.3. Testing Failed Cache Initialization

Suppose `get()` calls the factory and the factory throws an exception. You must define the **retry contract**:

- Does the provider allow calling `get()` again to retry?
- Does it remember the failed state and always rethrow the same error?
- If resources were partially created, who cleans them up?
- Is turning an initialization error into `null` allowed to proceed?

In the example's `CachedWriterProvider`, if `factory.open()` throws an exception, `cached` remains `null`, the provider is not closed yet, and a subsequent `get()` call **can retry**. That is an outcome of how it is written; if the product requires another policy, document it explicitly and add tests. Never assume every error is retryable.

## 6. Desired Instance Count Depends on Scope

The same factory can serve multiple scopes:

| Intended scope | Required identity relationship | Ownership/lifecycle |
| --- | --- | --- |
| **Per operation** | Each `open()` returns a new instance | Operation closes after use |
| **One request** | Consumers in the same request receive one instance; different requests receive different instances | Request scope closes when request ends |
| **One working session** | Shared within one session, isolated across sessions | Session owner is responsible |
| **Application-wide** | Consumers in the corresponding root/container share one instance | Root/container closes at shutdown |
| **Stateless/non-resource transient helper** | Created fresh on request; may not need `close()` | Focus on testing identity and behavior |

Scope names are design models. A DI container may support `singleton`, `request`, `prototype`, or `transient` with its own conventions. Never assume "provider" always means singleton or "factory" always means transient. Tests must derive from the application's concrete scope.

### 6.1. Testing Same Scope vs. Different Scope

In `testTwoScopes`:

```java
ReportWriter oneA = scopeOne.get();
ReportWriter oneB = scopeOne.get();
ReportWriter twoA = scopeTwo.get();

require(oneA == oneB, "Same scope should reuse instance");
require(oneA != twoA, "Different scopes need different instances");
```

Those are two distinct invariants:

1. **Reuse within the same scope**.
2. **Instance isolation across scopes**.

A test checking only the first invariant would miss a global cache shared across requests. Conversely, a test checking only that different requests get different instances could miss creating redundant resources within the same request.

### 6.2. Captive Dependency: Using an Object Outside Its Lifecycle

Suppose an application-lived service holds a reference to a writer provisioned only for one request. When the request ends, the provider closes the writer, yet the service keeps the reference. `writer != null` is still true then, while calling `write` can fail.

Invariant to verify: **every usage of a dependency must stay within the window where that dependency is valid**. If a dependency lives per request, pass it per request or inject a factory/provider able to resolve the right scope. Avoid letting singletons directly hold request-scoped objects.

In an environment with containers and proxies, comparing `==` on a proxy does not necessarily reveal the identity of the real target per request. Be clear about **whether the object being measured is the injected proxy or the target instance created by the provider**; when testing scopes, prefer container inspection APIs and verifiable behaviors under the container's contract.

## 7. What Is the Composition Root Responsible for Creating and Destroying?

In plain Java, the root can pick the factory, create the provider, and pass the writer to the service:

```java
// Illustrative wiring model: realFactory is supplied by bootstrap.
try (CachedWriterProvider provider = new CachedWriterProvider(realFactory)) {
    ReportWriter writer = provider.get();
    SummaryService service = new SummaryService(writer);
    service.publish("Report completed");
} // Root/scope closes provider; provider closes cached session.
```

*This snippet is illustrative; `realFactory` is not defined in a standalone program.*

On the operation branch:

```java
ReportJob job = new ReportJob(realFactory);
job.run("Report 1");
job.run("Report 2");
```

The root owns the **factory** or the factory's resources by contract; each time `ReportJob.run` calls `open`, the job owns the **returned session** and closes it. A factory and the products it creates **do not necessarily share the same owner**.

Responsibility map:

```text
Composition root
  ├─ creates/supplies factory
  ├─ creates/supplies provider; closes provider at end of scope
  │    └─ provider creates/caches session and closes its own session
  └─ creates ReportJob, injects factory
       └─ each run() creates a separate session and closes it after run finishes
```

Thanks to constructor injection, consumers receive the exact dependencies they need: `ReportJob` receives a factory, `SummaryService` receives a writer. Neither consumer chooses infrastructure implementations or fetches dependencies from a global registry.

### 7.1. Why Not Inject a Short-Lived Session Into a Long-Lived Service?

If `ReportJob` is long-lived yet processes individual reports briefly, injecting a one-time `ReportSession` into its constructor and holding it forever is usually inappropriate. Injecting `ReportSessionFactory` ensures each run creates the right resource for that operation and closes it right when done.

Conversely, if multiple services need the same writer set up for a scope, creating a caching provider for that scope and passing `ReportWriter` to consumers makes more sense. The difference lies in **lifecycle and usage contract**, not merely whether code uses the word `get` or `open`.

## 8. Testing Thread Safety Under Concurrency

The `CachedWriterProvider.get()` example uses `synchronized` to stop two threads from both passing `cached == null` and creating two sessions. Yet distinguish:

- **Initialization/cache safety:** threads calling `get()` will not simultaneously construct multiple instances under normal conditions.
- **Usage safety:** `RecordingSession.write` uses `ArrayList`, which is not designed for concurrent writes. A provider returning the same writer does not make the writer thread-safe.
- **Closing safety:** a thread calling `close()` while another thread is calling `write` can still cause a lifecycle conflict. The lock on `get()/close()` does not synchronize external `write()` calls outside the provider.

If multi-threading is required, explicitly define when closing is allowed, active user tracking, and resource synchronization policies. Concurrency tests can use `CountDownLatch` or `CyclicBarrier` to align start times, rather than relying on `Thread.sleep` and hoping a race occurs. Even so, concurrency tests only increase confidence; they do not replace reasoning about synchronization and ownership.

In this lesson, all checks are **sequential and deterministic** to clarify count, identity, and lifecycle before adding concurrency.

## 9. Designing Tests to Depend Less on Implementation Details

A good test binds to **important contracts**, while avoiding asserting unpromised internal details.

For example:

- If a port promises "each `open` creates a new session", checking `!=` is appropriate.
- If a port promises "shared within the same scope", checking `==` within the scope is appropriate.
- If a port only promises "returns a working writer", mandating `==` across every `get` may **impose an extra constraint outside the contract**.
- If an adapter promises to close resources at scope end, checking `closeCalls == 1` and ordering is helpful.
- If `close()` is designed to be idempotent, checking that repeated calls do not close the resource twice is valuable.

**You do not need to inspect the entire heap** to verify the graph is right. In this lesson, the factory keeps a list of created products solely for measurement. In a real application, you can use fake factories/spies, creation-point metrics, container inspection APIs, or lifecycle hooks without exposing private fields of services.

One risk of relying solely on a counter: if code increments the counter without actually creating the resource, numbers can look "right" artificially. Therefore, tests should simultaneously retain **references to created objects**, confirm via identity, and observe **behavior or close events**.

## 10. Verification Checklist When Changing a Factory/Provider

When modifying wiring, ask:

| Question | How to verify |
| --- | --- |
| Does it genuinely create fresh instances per contract? | Record counts right at the creation point and compare product identities |
| Does it cache, and in which scope? | Call `get` multiple times within one scope and across two scopes |
| Is the provider lazy or eager? | Measure creation count before the first `get` |
| Does the recipient have closing rights? | Check API surface, ownership contract, and close count |
| Do usage errors leak resources? | Make `write` throw an error and verify `close` |
| Does closing an unused provider create a resource? | `close` before `get`, creation count stays 0 |
| Can resources be fetched after the scope closes? | Call `get` after `close` and verify rejection |
| Do two consumers share the right instance? | Compare with `==` or use a fake recording which target received calls |
| Are creation and closing in the right order? | Event trace `create → use → close` |
| Are multi-threaded operations safe? | Review synchronization design, then write suitable concurrency tests |

Do not tie identity checks to concrete infrastructure types when all you need to know is whether two callers share a resource. Constructor injection makes supplying fakes easy: the test's composition root constructs `CountingSessionFactory`, passes it to `ReportJob` or `CachedWriterProvider`, and observes outcomes without connecting to real services.

## 11. Practical Exercises

**Exercise 1 — Introduce a caching bug in the factory.** Modify `CountingSessionFactory.open()` to always return the first session once one exists. Predict which assertion in `testNewPerCall` fails and why `==` adds information beyond creation count.

**Exercise 2 — Introduce a transient bug in the provider.** Modify `CachedWriterProvider.get()` to always call `factory.open()` and return a new session. Re-run `testCachedProvider`; analyze the resource leak risk if the provider closes only the last session.

**Exercise 3 — Observe an error during an operation.** Remove `try-with-resources` in `ReportJob.run` while keeping write behavior. Explain why two normal runs might still write content, yet `testCloseOnFailure` and lifecycle checks detect the bug.

**Exercise 4 — Per-request scope.** Suppose each request creates a `CachedWriterProvider`, and each request has two services receiving a writer via `get()`. Draw the graph for two concurrent requests, marking shared edges within a request and isolation between requests. Write matching `==`/`!=` tests.

**Exercise 5 — Close after consumers finish.** Add a fake consumer recording `read` or `write` events. Arrange for the root to call the consumer and then close the provider. Verify in the trace that the consumer's last event precedes `close`; after closing, calling again must error per contract.

**Exercise 6 — Mid-creation failure.** Write a factory simulating opening two resources: resource A succeeds, resource B throws an error. Record events and verify A is closed even though `open()` did not return an object; preserve the causal exception or add suppressed exceptions when cleanup also fails.

## 12. Remember

**Testing factories/providers requires measuring three separate things:** *how many objects are actually created*, *whether callers receive the same instance*, and *whether objects are used and closed in the right place and at the right time*. The number of `get()` calls does not dictate creation count; `equals()` does not replace identity checks with `==`; holding a reference does not prove a resource is still open.

In **DI and IoC**, the composition root decides how dependencies are created and shared, while **constructor injection** lets consumers declare required factories/providers or objects explicitly. By testing in plain Java with counting factories, event-recording objects, and lifecycle invariants, you validate critical commitments before adopting a DI container and automatic scoping systems.

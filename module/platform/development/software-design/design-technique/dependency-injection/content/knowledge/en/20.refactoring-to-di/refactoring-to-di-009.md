# Transferring Lifecycle and Resource Closing Ownership Without Changing Behavior

When refactoring Java code to **Dependency Injection (DI)**, a common step is moving `new SomeClient(...)` out of a service and passing `SomeClient` into its constructor. Structurally, the service now receives its collaborator from outside. Yet if the old service **both created and closed the client**, and the refactored service accepts an injected client while still calling `client.close()`, that change causes a serious bug: one service accidentally closes a resource other services are still using.

Conversely, if after refactoring **nobody closes the client anymore**, the program can leak sockets, connection pools, file descriptors, or threads. The same business calculation may return correct results in a simple test while breaking the application after a few requests or during shutdown.

This lesson in the **Refactoring to DI** chapter focuses on a concrete goal:

> **Transfer resource creation, ownership, and release responsibility to the proper lifecycle boundary while preserving observable use-case behavior and existing resource guarantees.**

We will practice in plain Java 17 using **constructor injection**, a **composition root**, `AutoCloseable`, `try-with-resources`, and an event-recording fake. Afterward we connect these ideas to scope and lifecycle management in DI containers.

## 1. Why replacing `new` with constructor injection alone is not enough

Suppose `ReportExporter` writes reports to a storage system. The legacy version instantiates its own client:

```java
// Sketch of code before refactoring.
final class ReportExporter implements AutoCloseable {
    private final StorageClient client;

    ReportExporter(StorageSettings settings) {
        this.client = new StorageClient(settings);
    }

    void export(Report report) {
        try (StorageSession session = client.openSession()) {
            session.write(report);
        }
    }

    @Override
    public void close() {
        client.close();
    }
}
```

In the legacy version, the service plays **two roles**:

- **Consumer:** uses `StorageClient` to open sessions and export reports.
- **Owner:** creates `StorageClient` and is responsible for calling `close()` at the end.

An easy mistake during a half-finished refactoring:

```java
// Counterexample: client is injected yet the service still closes it.
final class ReportExporter implements AutoCloseable {
    private final StorageClient client;

    ReportExporter(StorageClient client) {
        this.client = Objects.requireNonNull(client);
    }

    void export(Report report) {
        // Uses client...
    }

    @Override
    public void close() {
        client.close(); // Who guaranteed the service owns this client?
    }
}
```

If the composition root supplies **the same client** to both `ReportExporter` and `AuditWriter`, closing the exporter cuts off the audit writer's connection. Another dangerous variant removes `close()` from the exporter while the composition root forgets to close the client. Both alter operational behavior even though report-export logic did not change.

**DI does not automatically transfer ownership.** Constructor injection only states that the service receives a collaborator; who has the authority to close a resource must be defined by an explicit contract.

## 2. Distinguishing owner, consumer, borrower, and scope

| Concept | Primary responsibility | Example |
|---|---|---|
| **Owner** | Manages the resource's entire lifetime; closes it at expiration and cleans up if startup fails | Composition root creates and closes storage client |
| **Consumer** | Invokes methods on the received collaborator; does not automatically own closing it | `ReportExporter` calls `client.openSession()` |
| **Borrower** | Uses a resource within a granted span; obeys return/release rules | A transaction borrowing a connection from a pool |
| **Scope** | Governs how long an instance is shared and when it ends | Application, request, transaction |
| **Lifecycle boundary** | Coordinates creation, readiness, stopping intake, and release | `main`, startup coordinator, request boundary |

At every refactoring point, ask **two separate questions**:

1. **Which object needs the resource to perform business work?** That is the consumer, and the relationship belongs in a constructor or method.
2. **Who guarantees the resource is released exactly once at the right moment?** That is the owner by contract or scope manager.

A single service can **own a session it opens during one call** while merely **borrowing an injected shared client**. There is no contradiction: ownership can differ across resource tiers.

## 3. Table of invariants to preserve before and after refactoring

"Without changing behavior" needs concrete definition. Comparing return values alone is insufficient.

| Invariant to preserve | Verification question |
|---|---|
| **Business outcomes** | Do identical inputs yield identical results or errors per existing contract? |
| **Side effects** | Did the number of writes/sends/updates or their ordering change? |
| **Resource allocation timing** | Is the client still created once per app session rather than accidentally per request? |
| **Session scope** | Does each operation still open its own session and close it promptly? |
| **Closing order** | Do consumers stop using the dependency before it is closed? |
| **Errors and cleanup** | When writing fails, does the session still close; when startup fails, are opened clients cleaned up? |
| **No closing shared resources prematurely** | Does one consumer finishing deprive another consumer of the client? |
| **Thread safety** | Does new sharing expose mutable state across concurrent requests? |
| **API compatibility** | Must callers that used to invoke `close()` or `try-with-resources` be migrated properly? |

These form **characterization tests**: checks recording existing behavior as a baseline for refactoring. They do not prove all old behavior was ideal or bug-free. If legacy code leaked resources, fixing the leak is an intentional change that should be documented and tested separately rather than claimed as "zero behavioral change."

### Before and after diagrams

```text
Before:

main
  └── LegacyReportExporter
          ├── self-instantiates StorageClient [owner]
          ├── opens StorageSession              [session owner]
          └── closes StorageClient


After:

main / composition root            [client owner]
  ├── new StorageClient
  ├── new ReportExporter(client)    [client consumer]
  │       └── opens StorageSession  [per-call session owner]
  └── closes StorageClient when application ends
```

A proper refactoring does not merely relocate `new`; it transfers **authority and responsibility for closing the client** to the composition root while **keeping sessions as per-call resources**.

## 4. Safe step-by-step refactoring workflow

Instead of altering the whole graph in one pass, make small incremental steps.

### Step 1 — Map resources and `close()` call sites

Read the existing code and build a table:

| Resource | Where created? | Who uses it? | Who closes it now? | Actual scope |
|---|---|---|---|---|
| `StorageClient` | Exporter constructor | Exporter | `Exporter.close()` | One exporter session |
| `StorageSession` | Inside `export(...)` | One export call | `try-with-resources` | Single call |
| `ExecutorService` if any | `main` or factory | Multiple clients/workers | Startup/shutdown coordinator | Application |
| Connection borrowed from pool | `DataSource.getConnection()` | Transaction | Transaction scope | One unit of work |

Confirm whether the old client was **created per request, per service instance, or once per application**. If you simultaneously switch from "one client per service" to "services sharing one client," that is a new scope and concurrency decision requiring independent testing.

### Step 2 — Record existing behavior

Capture:

- Input APIs, outputs, and error types.
- Order `client.open` → `session.open` → `write` → `session.close` → `client.close` on the happy path.
- Error path when `write` throws an exception.
- Open/close counts across multiple calls.
- What breaks if a resource closes while another consumer still uses it.

Prefer fakes/event logs over requiring real network I/O so tests remain fast and reliable.

### Step 3 — Separate use from creation

Replace the constructor taking settings and calling `new` on the client with one accepting `StorageClient`:

```java
final class ReportExporter {
    private final StorageClient client;

    ReportExporter(StorageClient client) {
        this.client = Objects.requireNonNull(client, "client");
    }

    // Business operations still use client as before.
}
```

Do not alter the report-export algorithm at the same time. Change only **how the collaborator is supplied**.

### Step 4 — Move client closing authority to the new owner

The composition root or an `Application` created by the root owns the client:

```java
StorageClient client = createStorageClient(settings);
ReportExporter exporter = new ReportExporter(client);

// At application shutdown: first stop all calls to exporter,
// then the new owner invokes client.close().
```

The object injected into the exporter is a **borrowed dependency**. The exporter must not close the client. If external callers previously called `exporter.close()`, plan how to move closing to the **new owner** or keep a compatibility facade during transition.

### Step 5 — Preserve per-call session scope

```java
String export(String reportId) {
    try (StorageSession session = client.openSession()) {
        session.write(reportId);
        return "EXPORTED " + reportId;
    }
}
```

The session is created during processing, not when constructing the exporter. `try-with-resources` closes the session even if `write(...)` throws an exception.

### Step 6 — Guard against startup failure

If the root creates a client and then fails while constructing another service, it must close the client already created. If a client factory opens a socket halfway and **never returns a client**, the factory is responsible for cleaning up its own partial allocation.

### Step 7 — Compare behavior via tests before expanding the graph

Once both versions return the same results and produce the same required event sequences, consider optimizations like client sharing, pooling, tuning timeouts, adding retries, or adopting a DI container. Those changes **can alter behavior** and should not be mixed into structural ownership refactoring.

## 5. Complete Java 17 example: transferring owner while preserving behavior

The example builds a simulated client recording an event trace. It has two resource tiers:

- `StorageClient` lives for an entire application session.
- `StorageSession` opens and closes **per report export**.

Two wiring styles share identical export logic:

- `LegacyReportExporter` instantiates and owns the client (before refactoring).
- `ReportExporter` receives the client via constructor; `Application` owns and closes the client (after refactoring).

Save the full code below as `OwnershipRefactorDemo.java` (Java 17 or later):

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class OwnershipRefactorDemo {

    // Fake recording event order; this example runs sequentially.
    static final class Trace {
        private final List<String> events = new ArrayList<>();

        void add(String event) {
            events.add(event);
        }

        List<String> snapshot() {
            return List.copyOf(events);
        }
    }

    interface StorageSession extends AutoCloseable {
        void write(String reportId);

        @Override
        void close();
    }

    interface StorageClient extends AutoCloseable {
        StorageSession openSession();

        @Override
        void close();
    }

    static final class TracedStorageClient implements StorageClient {
        private final Trace trace;
        private final boolean failOnWrite;
        private boolean closed;

        TracedStorageClient(Trace trace, boolean failOnWrite) {
            this.trace = Objects.requireNonNull(trace, "trace");
            this.failOnWrite = failOnWrite;
            trace.add("client.open");
        }

        @Override
        public StorageSession openSession() {
            if (closed) {
                throw new IllegalStateException("client is closed");
            }
            trace.add("session.open");

            return new StorageSession() {
                private boolean sessionClosed;

                @Override
                public void write(String reportId) {
                    if (sessionClosed) {
                        throw new IllegalStateException(
                            "session is closed");
                    }

                    trace.add("write " + reportId);
                    if (failOnWrite) {
                        throw new IllegalStateException("write failed");
                    }
                }

                @Override
                public void close() {
                    if (!sessionClosed) {
                        sessionClosed = true;
                        trace.add("session.close");
                    }
                }
            };
        }

        @Override
        public void close() {
            if (!closed) {
                closed = true;
                trace.add("client.close");
            }
        }
    }

    // Export logic kept identical across both branches.
    static String writeReport(
            StorageClient client, String reportId) {
        Objects.requireNonNull(client, "client");
        if (reportId == null || reportId.isBlank()) {
            throw new IllegalArgumentException(
                "reportId must not be blank");
        }

        try (StorageSession session = client.openSession()) {
            session.write(reportId);
            return "EXPORTED " + reportId;
        }
    }

    // Before: exporter instantiates and closes its own client.
    static final class LegacyReportExporter implements AutoCloseable {
        private final StorageClient ownedClient;

        LegacyReportExporter(Trace trace, boolean failOnWrite) {
            this.ownedClient = new TracedStorageClient(
                trace, failOnWrite);
        }

        String export(String reportId) {
            return writeReport(ownedClient, reportId);
        }

        @Override
        public void close() {
            ownedClient.close();
        }
    }

    // After: exporter accepts a borrowed client and NEVER closes it.
    static final class ReportExporter {
        private final StorageClient client;

        ReportExporter(StorageClient client) {
            this.client = Objects.requireNonNull(
                client, "client");
        }

        String export(String reportId) {
            return writeReport(client, reportId);
        }
    }

    // Application-level owner.
    static final class Application implements AutoCloseable {
        private final ReportExporter exporter;
        private final StorageClient ownedClient;
        private boolean closed;

        Application(
                ReportExporter exporter,
                StorageClient ownedClient) {
            this.exporter = Objects.requireNonNull(exporter);
            this.ownedClient = Objects.requireNonNull(ownedClient);
        }

        String export(String reportId) {
            // Client rejects calls after it has been closed.
            return exporter.export(reportId);
        }

        @Override
        public void close() {
            if (!closed) {
                closed = true;
                ownedClient.close();
            }
        }
    }

    // Composition root: creates, wires, and hands over ownership.
    static Application bootstrap(
            Trace trace,
            boolean failOnWrite,
            boolean failAfterClientCreation) {

        StorageClient client =
            new TracedStorageClient(trace, failOnWrite);

        try {
            // Simulate failure while wiring the next part of the graph.
            if (failAfterClientCreation) {
                throw new IllegalStateException("startup failed");
            }

            ReportExporter exporter = new ReportExporter(client);
            return new Application(exporter, client);

        } catch (RuntimeException | Error startupFailure) {
            // Root remains owner if handover did not complete.
            try {
                client.close();
            } catch (RuntimeException | Error cleanupFailure) {
                if (cleanupFailure != startupFailure) {
                    startupFailure.addSuppressed(cleanupFailure);
                }
            }
            throw startupFailure;
        }
    }

    public static void main(String[] args) {
        Trace before = new Trace();
        String oldResult;

        try (LegacyReportExporter exporter =
                 new LegacyReportExporter(before, false)) {
            oldResult = exporter.export("REP-7");
        }

        Trace after = new Trace();
        String newResult;

        try (Application app =
                 bootstrap(after, false, false)) {
            newResult = app.export("REP-7");
        }

        System.out.println("old=" + oldResult);
        System.out.println("new=" + newResult);
        System.out.println(
            "same-events=" +
            before.snapshot().equals(after.snapshot()));
        System.out.println("events=" + after.snapshot());
    }
}
```

Compile and run:

```bash
javac OwnershipRefactorDemo.java
java OwnershipRefactorDemo
```

Expected output:

```text
old=EXPORTED REP-7
new=EXPORTED REP-7
same-events=true
events=[client.open, session.open, write REP-7, session.close, client.close]
```

The output shows that transferring ownership **need not alter business outcomes or session closing timing**. By the end of both runs, the client is closed exactly once.

### What precisely changed?

In `LegacyReportExporter`, the constructor created `TracedStorageClient`, and the exporter's `close()` closed the client directly. Hence **the exporter was both consumer and owner**.

In the new version, `ReportExporter` receives `StorageClient` via constructor and **has no `close()` method**. `bootstrap(...)` creates the client and hands management off to `Application`. `Application.close()` closes the client.

Crucially, after refactoring, **none of the following changed**:

- `writeReport(...)` still validates `reportId` before opening a session.
- Each `export(...)` still opens exactly one session and closes it upon completion.
- `write failed` errors still propagate to callers.
- The client still lives from exporter/app creation until its owner closes it.

The example intentionally shares **one `writeReport(...)` helper** between both versions to isolate the ownership change. In real code, use characterization tests to compare existing paths instead of rewriting business logic simultaneously.

### What may *not* be concluded from this example?

`TracedStorageClient` is a fake; it holds no real sockets or pools. Identical event traces across both runs **do not prove** a production SDK is safe to share across threads or tolerates closing while requests are in flight.

`Trace` uses `ArrayList` and `boolean` flags for readability; the program runs sequentially. For applications handling concurrent requests, design proper synchronization and shutdown/draining before changing client sharing scope.

## 6. Testing before/after behavior on error paths too

A "happy path" check only proves one export succeeded. Ownership refactoring must also test **error paths, repeated calls, and startup failures**.

Save the program below as `OwnershipRefactorCheck.java` next to the demo file:

```java
import java.util.List;

public final class OwnershipRefactorCheck {

    private static void expect(
            List<String> actual, List<String> expected) {
        if (!actual.equals(expected)) {
            throw new AssertionError(
                "Expected " + expected + " but got " + actual);
        }
    }

    public static void main(String[] args) {
        // 1. Happy path: before and after share identical event order.
        var before = new OwnershipRefactorDemo.Trace();
        String oldResult;

        try (var old = new OwnershipRefactorDemo
                .LegacyReportExporter(before, false)) {
            oldResult = old.export("R1");
        }

        var after = new OwnershipRefactorDemo.Trace();
        String newResult;

        try (var app = OwnershipRefactorDemo
                .bootstrap(after, false, false)) {
            newResult = app.export("R1");
        }

        if (!oldResult.equals(newResult)) {
            throw new AssertionError("Business result changed");
        }

        List<String> success = List.of(
            "client.open",
            "session.open",
            "write R1",
            "session.close",
            "client.close"
        );

        expect(before.snapshot(), success);
        expect(after.snapshot(), success);

        // 2. When write fails, session and client still close.
        var oldFailure = new OwnershipRefactorDemo.Trace();
        boolean oldFailed = false;

        try (var old = new OwnershipRefactorDemo
                .LegacyReportExporter(oldFailure, true)) {
            old.export("R2");
        } catch (IllegalStateException expected) {
            oldFailed = "write failed".equals(
                expected.getMessage());
        }

        var newFailure = new OwnershipRefactorDemo.Trace();
        boolean newFailed = false;

        try (var app = OwnershipRefactorDemo
                .bootstrap(newFailure, true, false)) {
            app.export("R2");
        } catch (IllegalStateException expected) {
            newFailed = "write failed".equals(
                expected.getMessage());
        }

        if (!oldFailed || !newFailed) {
            throw new AssertionError(
                "Write failure was changed or swallowed");
        }

        List<String> error = List.of(
            "client.open",
            "session.open",
            "write R2",
            "session.close",
            "client.close"
        );
        expect(oldFailure.snapshot(), error);
        expect(newFailure.snapshot(), error);

        // 3. Two calls share client while keeping sessions separate.
        var multiple = new OwnershipRefactorDemo.Trace();

        var app = OwnershipRefactorDemo
            .bootstrap(multiple, false, false);

        try {
            if (!"EXPORTED R3".equals(app.export("R3"))
                    || !"EXPORTED R4".equals(app.export("R4"))) {
                throw new AssertionError("Wrong result");
            }
        } finally {
            app.close();
        }
        app.close(); // Idempotent contract of sample Application.

        expect(multiple.snapshot(), List.of(
            "client.open",
            "session.open",
            "write R3",
            "session.close",
            "session.open",
            "write R4",
            "session.close",
            "client.close"
        ));

        // 4. Refactoring must not drop cleanup on startup failure.
        var startup = new OwnershipRefactorDemo.Trace();
        boolean startupFailed = false;

        try {
            OwnershipRefactorDemo.bootstrap(startup, false, true);
        } catch (IllegalStateException expected) {
            startupFailed = "startup failed".equals(
                expected.getMessage());
        }

        if (!startupFailed) {
            throw new AssertionError(
                "Expected startup failure");
        }
        expect(startup.snapshot(), List.of(
            "client.open", "client.close"));

        // 5. Invalid input must not open a session.
        var invalid = new OwnershipRefactorDemo.Trace();

        try (var validApp = OwnershipRefactorDemo
                .bootstrap(invalid, false, false)) {
            try {
                validApp.export(" ");
                throw new AssertionError(
                    "Invalid report ID was accepted");
            } catch (IllegalArgumentException expected) {
                // Invalid input rejected before opening session.
            }
        }

        expect(invalid.snapshot(), List.of(
            "client.open", "client.close"));

        System.out.println("PASS");
    }
}
```

Run:

```bash
javac OwnershipRefactorDemo.java OwnershipRefactorCheck.java
java OwnershipRefactorCheck
```

Expected output: `PASS`.

The tests isolate key requirements of a safe refactoring:

1. **Identical outcomes and side-effect order** on the happy path.
2. **Business errors** are not swallowed and resources still close.
3. **One long-lived client, multiple short-lived sessions** preserve proper boundaries.
4. **Startup failure after opening the client** cleans up before throwing.
5. **Invalid input** causes no unnecessary I/O.

Note: This is a verification program using fakes and event traces, not a blanket proof of equivalence for every behavior. Add integration tests when the client is HTTP, JDBC, SMTP, or an SDK with its own lifecycle.

## 7. Transferring ownership without changing the caller API

In the demo, legacy callers wrote:

```java
try (LegacyReportExporter exporter = new LegacyReportExporter(...)) {
    exporter.export("R1");
}
```

After refactoring, callers write:

```java
try (Application app = bootstrap(...)) {
    app.export("R1");
}
```

That changes the **lifecycle management API**, even though business outputs remain identical. In real applications with many callers, you cannot assume every site updates simultaneously.

A staged migration path:

- **Phase A — keep a compatibility facade:** create a wrapper still implementing `AutoCloseable` that **truly owns** both the client and the new service. Old callers continue invoking `close()` on the wrapper.
- **Phase B — migrate callers to the new root/scope:** startup code owns the client and passes the non-owning service to consumers.
- **Phase C — remove the old API when no callers remain:** only once tests and call-site audits confirm the old path is replaced.

Transition facade example:

```java
// Standalone illustration: wrapper is OWNER, service only BORROWS.
final class LegacyExporterFacade implements AutoCloseable {
    private final StorageClient ownedClient;
    private final ReportExporter exporter;

    LegacyExporterFacade(StorageSettings settings) {
        this.ownedClient = createClient(settings);
        this.exporter = new ReportExporter(ownedClient);
    }

    String export(String reportId) {
        return exporter.export(reportId);
    }

    @Override
    public void close() {
        ownedClient.close();
    }
}
```

This is **pseudocode** because `StorageSettings` and `createClient(...)` are real-app components not defined in the demo file. Whenever the facade constructor has steps that can fail after `createClient(...)`, add `try`/`catch` to clean up the already opened client.

A facade is a temporary measure when compatibility is required. **Never let both legacy code and new code own the same client**: two independent owners risk double-closing or closing prematurely.

## 8. Do not simultaneously alter sharing scope

A refactoring billed as "moving the client to DI" often gets conflated with "registering the client as an application-wide singleton." Those two decisions are independent:

```text
Before:
  Exporter A → Client A
  Exporter B → Client B

After, ownership transfer only (scope preserved):
  Root → Client A → Exporter A
  Root → Client B → Exporter B

A different change requiring separate evaluation:
  Root → Shared Client → Exporter A
                      └→ Exporter B
```

Merging two clients into one can alter:

- Number of open connections or pools.
- State such as cookies, sessions, authentication, or caches.
- Thread safety when two consumers run concurrently.
- Shutdown ordering and close authority.
- Rate limits, retry budgets, or throughput.
- Fault isolation between consumers.

Therefore, when intending only to **move creation/closing responsibility**, keep **the same cardinality and lifetime** first; sharing optimizations belong in a subsequent step with load and integration testing.

Conversely, if a client used to be a global singleton and switches to a per-request factory, the app may multiply connection counts and alter performance. DI does not prescribe fixed transient, singleton, or request scopes; scope must match the resource's contract and desired behavior.

## 9. When a provider returns short-lived resources

A use case often spans two resource tiers:

```text
ApplicationRoot
   └── Shared StorageClient
         ├── export(R1) → StorageSession #1 → close
         ├── export(R2) → StorageSession #2 → close
         └── shutdown                       → client.close
```

Never inject a request-scoped `StorageSession` into a singleton exporter:

```java
// Wrong scope if a session is valid for only one request.
final class BadExporter {
    private final StorageSession session;

    BadExporter(StorageSession session) {
        this.session = session;
    }
}
```

If sessions must be opened at call time, inject `StorageClient` exposing `openSession()` as in the example, or inject a **narrowly contracted factory/provider**:

```java
@FunctionalInterface
interface StorageSessionFactory {
    StorageSession open();
}

final class SessionBasedExporter {
    private final StorageSessionFactory sessions;

    SessionBasedExporter(StorageSessionFactory sessions) {
        this.sessions = Objects.requireNonNull(sessions);
    }

    void export(String reportId) {
        try (StorageSession session = sessions.open()) {
            session.write(reportId);
        }
    }
}
```

This is a design sketch assuming `StorageSession` exists and `Objects` is imported. The factory does not close the session itself: the caller receiving the session must fulfill that contract. If `sessions.open()` fails **before returning a session**, the factory must clean up any internally allocated resources.

When a client sits in front of a connection pool, `StorageSession.close()` or `Connection.close()` may mean **returning the resource to the pool** rather than closing a physical socket. Never infer what `close()` does from API names alone; check the library's contract.

## 10. Closing order along the dependency graph

When a graph has multiple layers:

```text
QueueWorker → ReportExporter → StorageClient → ConnectionPool
```

creation order normally runs from underlying dependencies outward to consumers:

```text
ConnectionPool → StorageClient → ReportExporter → QueueWorker
```

and stop/close order normally runs in reverse:

```text
QueueWorker → ReportExporter (stops using client)
            → StorageClient → ConnectionPool
```

**Primary condition:** when closing a dependency, no consumers may still be using it. If an async worker still runs callbacks, calling `worker.close()` without waiting for completion may not suffice.

A practical shutdown sequence typically includes:

1. **Stop accepting new work** at listeners/queue consumers.
2. **Drain or cancel in-flight work** in a controlled manner within a deadline.
3. **Finish sessions/transactions** still belonging to active requests.
4. **Stop background consumers** using clients/pools.
5. **Close shared resources** in reverse dependency order.

Graphs with multiple branches must ensure shared resources close **once** after **all** consumers have stopped using them. With a DI container, inspect destroy hook ordering, lazy/scope behaviors, and how the framework handles shutdown errors. Containers cannot automatically know when custom application callbacks have finished.

## 11. Handling exceptions during release and startup failures

`try-with-resources` guarantees calling `close()` on a successfully opened resource upon leaving the block, even when the body throws an exception. If both the body and `close()` fail, Java preserves the body's exception as the primary failure and attaches the closing failure as a **suppressed exception**.

```java
try (AutoCloseable session = () -> {
        throw new IllegalStateException("close failed");
    }) {
    throw new IllegalArgumentException("write failed");
} catch (IllegalArgumentException failure) {
    System.out.println(failure.getMessage()); // write failed
    System.out.println(
        failure.getSuppressed()[0].getMessage()); // close failed
}
```

In the demo's `bootstrap(...)`, if startup fails, the client closes before rethrowing the original error. If cleanup also throws `RuntimeException` or `Error`, the code attaches cleanup errors as suppressed. This preserves the **root cause of startup failure** without losing cleanup failure signals.

If constructing a resource fails **before returning an instance**, the composition root has nothing to close. The factory/constructor is responsible for cleaning up partial allocations—such as a socket opened successfully whose TLS handshake failed.

A useful discipline when managing multiple resources is **registering ownership immediately after successful creation**, then releasing in reverse order. However, a LIFO stack only works when creation order matches dependencies and ownership is clear; branched sharing or asynchronous lifecycles may need a fuller coordinator.

## 12. Distinguishing behavioral refactoring from intentional operational improvements

Two goals are commonly conflated:

**Goal A — structural refactoring preserving promised behavior.** Move `new Client` and `client.close()` from the service to the composition root; keep session opening timing, outputs, errors, call counts, and resource scopes unchanged.

**Goal B — operational improvements.** Share pools, add retries/timeouts, lazy-init, health checks, adjust shutdown deadlines, or improve error handling.

Goal B can be valuable yet **changes behavior**. For instance:

| Additional change | Behavior that may differ |
|---|---|
| Merging two clients into one shared client | Concurrency, cache/session state, connection count |
| Switching from eager client creation to lazy creation | When configuration/connection errors surface |
| Adding retries | Call counts and side effects; total timeout |
| Adding fallback on client failure | Business outcome on errors |
| Changing request scope to singleton | State visibility and data leak risks |
| Reordering close calls | Missed flushes or consumers hitting closed resources |
| Turning `close()` into a no-op | Resource leaks if ownership did not truly move |

Separate those changes into distinct commits/PRs or rollout steps with tests and rollback plans. Changing ownership and pooling simultaneously makes diagnosing production incidents much harder.

## 13. What when moving to a DI container?

In plain Java, the composition root manages clients as `bootstrap(...)` demonstrated. Moving to a DI container lets the container construct and manage an application-scoped client, inject it into multiple services, and invoke destroy hooks when the application context closes.

Still, the core questions remain identical:

- **Does the container actually own the instance?** An instance created externally and registered with the container may follow different disposal rules than one the container instantiated.
- **What is the scope?** Singleton typically means one instance per application context/registration, not JVM-wide.
- **Who closes transient resources?** Never assume every container tracks every `AutoCloseable` instance identically.
- **Does a consumer retain a reference after scope closes?** Avoid captive dependencies.
- **Shutdown ordering?** Does the container know async consumers must drain before closing the client?
- **What if wiring part of the graph fails?** How are already-created beans/resources cleaned up?

Avoid injecting the entire container into `ReportExporter` and calling `getBean(StorageClient.class)` in every method. That is the **Service Locator** pattern, obscuring dependencies. Consumers should keep explicit constructor injection; the container handles only configured composition and lifecycles.

**Important:** annotations like `@PreDestroy` or framework destroy interfaces can assist closing, yet exact mechanics and ordering vary by framework and version. Transfer ownership to a container only after confirming its disposal contract and testing shutdown.

## 14. Pre-acceptance checklist for the refactoring

Use this table in code reviews or PR descriptions:

| Item | Verification question |
|---|---|
| **Dependency supply path** | Does the service accept the client via constructor instead of creating it itself? |
| **Single clear owner** | Does the client have exactly one place responsible for final closing? |
| **No double-close** | Does the consumer avoid closing an injected shared client? |
| **No leaks** | Does the owner close the client on success, startup failure, and shutdown? |
| **Proper scope** | Does the client live as long as before; do sessions live strictly per call? |
| **Proper ordering** | Do workers/listeners stop before underlying resources close? |
| **Happy path** | Did outputs and side effects remain unchanged unless planned? |
| **Error paths** | Are exceptions and cleanup still observed properly? |
| **Invalid input** | Is invalid input still rejected before I/O? |
| **API compatibility** | Were callers of legacy `close()` migrated or covered by a facade? |
| **Concurrency** | Was a non-thread-safe client accidentally shared? |
| **Observability** | Are logs/metrics sufficient to catch resource leaks or failed shutdowns? |
| **Rollback** | Can you revert to old wiring if deployment hits issues? |

Not every item demands a separate test, yet every critical item requires evidence: unit/characterization tests, integration tests, lifecycle observation, or library contract analysis.

## 15. Common mistakes

| Mistake | Consequence | Better practice |
|---|---|---|
| Changing `new` to a constructor parameter while keeping `client.close()` in the service | Consumer accidentally closes a shared dependency | Separate owner from consumer |
| Removing `close()` from the service without adding a new owner | Leaks pools, threads, sockets | Composition root or scope owns closing |
| Merging separate clients into a singleton in the same refactoring | Untested state/concurrency shifts | Preserve lifetime first; optimize sharing later |
| Passing a short-lived session to a singleton constructor | Reuses session across requests or after closure | Inject client/factory and open session per operation |
| Closing a pool right when one request finishes | Other active requests using the pool fail | Root/container owns shared pools |
| Dropping cleanup when a bootstrap step fails | Leaks already-created resources | `try`/`catch` and close under owner |
| Calling `close()` on a factory result when creation failed | Valid instance may not exist | Factory cleans up its own partial allocation |
| Tests comparing only return values | Misses leaks, double-closes, wrong side-effect order | Trace open/use/close across error paths too |
| Mixing retry, timeout, and pooling changes with ownership transfer | Hard to prove behavior stayed unchanged | Split into independent rollout steps |
| Assuming a DI container automatically guarantees clean shutdown | Callbacks/workers keep running after bean disposal | Design stop/drain/dispose explicitly |

## 16. Practice exercises

**Exercise 1 — Identifying the current owner.** A service instantiates `HttpClient` in its constructor and creates a request object per method. It implements `AutoCloseable` to close the client. Sketch the current ownership graph and propose where the client should be created/closed after refactoring, without changing instance counts or scope yet.

**Exercise 2 — Preserving resource ordering.** Using `OwnershipRefactorDemo`, call `export(...)` twice before closing the app. Write the expected event list. Why is there only one `client.open` and one `client.close`, yet two pairs of `session.open` / `session.close`?

**Exercise 3 — Checking error paths.** Configure `TracedStorageClient` to throw `IllegalStateException("write failed")` inside `write(...)`. Verify `session.close` and `client.close` still occur; the original exception must reach the caller rather than becoming `EXPORTED ...`.

**Exercise 4 — Migrating legacy callers.** A module uses `try (LegacyReportExporter e = ...)`. Design an `AutoCloseable` compatibility facade still providing `export(...)` and `close()`, delegating internally to a non-owning `ReportExporter`. Who is the owner during the transition phase?

**Exercise 5 — Catching startup failures.** Add a `MetricsCollector` creation step after `StorageClient` in `bootstrap(...)`, then simulate that step failing. Ensure the created client still closes. If `MetricsCollector` starts a thread halfway before throwing, who is responsible for cleaning up that unhanded thread?

**Exercise 6 — Distinguishing refactoring from optimization.** After successfully transferring ownership, you want two exporters to share one client. List the new tests required: thread safety, request isolation, shutdown ordering, connection counts, and failure when one exporter stops while the other continues.

**Exercise 7 — Verifying with a DI container.** When converting the client to a singleton bean, determine whether the container instantiates the bean or receives a caller-provided instance. Read its disposal contract; write an integration test closing the context after stopping workers and verify the real resource closes exactly once.

### Self-check questions

1. Does receiving a client via constructor mean the service owns that client?
2. Why isn't a correct business return value enough to prove refactoring preserved behavior?
3. If each service previously had its own client, is switching to one shared singleton a pure refactoring?
4. When `export(...)` opens a session from an injected client, who closes the session and who closes the client?
5. If a client is created successfully yet a subsequent graph-wiring step fails, who is responsible for cleanup?
6. If a factory fails before returning a resource, why can't the composition root close the unreceived instance?
7. Why must workers stop before closing a pool they use?
8. When legacy callers rely on `close()`, how can a compatibility facade help?
9. If a close call fails while handling an initial error, why are suppressed exceptions needed?
10. Does a DI container eliminate the need to define ownership?

**Hints:** (1) No; (2) side effects, scopes, ordering, and cleanup also matter; (3) no, concurrency/lifetimes shift; (4) caller/scope of session and owner of client; (5) composition root; (6) factory must clean up partial allocations; (7) avoid hitting closed dependencies; (8) wrapper owns the new client and delegates to the service; (9) preserves original failure without losing cleanup diagnostics; (10) no.

## Key takeaways

- **Refactoring to DI is more than swapping `new` for constructor parameters.** Explicitly move resource creation and closing authority to the proper owner.
- **Consumers are not owners by default:** services using an injected client do not close shared clients themselves; per-call sessions still close within their call scope.
- **Prove behavior preservation with evidence:** compare results, errors, open/write/close counts, event ordering, and startup failure handling.
- **Do not mix scope changes with ownership transfer:** keep lifetimes and cardinality identical first, then optimize sharing or pooling in a separate step.
- **Close in dependency order:** stop consumers and drain work before closing underlying resources; handle cleanup errors and suppressed exceptions.
- **Both composition roots and DI containers need clear ownership contracts**, even when a container manages bean lifecycles. Constructor injection keeps business services easy to test in plain Java.

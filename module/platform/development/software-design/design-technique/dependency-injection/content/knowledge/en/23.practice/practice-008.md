# Detecting and Fixing Captive Dependencies (Short-Lived Dependencies Held by Long-Lived Objects)

A subtle **Dependency Injection (DI)** bug occurs when code uses constructor injection properly, has no `new` inside business classes, yet still uses a resource with the **wrong lifetime**. For instance, an application-scoped service retains a `RequestSession` valid only for a single request. The request ends and closes the session; the service still holds the reference, so a later request hits "session closed," reads the previous user's context, or accesses expired state.

This phenomenon is called a **captive dependency**: a **longer-lived** object holds onto a **shorter-lived** dependency, causing the dependency to be used outside its valid lifetime. It is a **scope, ownership, and graph-wiring** bug that putting an interface in a constructor does not fix.

This lesson belongs to the **Practice** chapter of the **DEPENDENCY_INJECTION** module. You will learn to spot the defect, reproduce it under control, fix it with **factory injection** or **method injection**, and verify lifecycles in plain Java before moving to a DI container.

## 1. Practice Goals

After this lesson, you will be able to:

- Recognize signs that a singleton or long-lived service is retaining a short-lived session/context/transaction.
- Draw an **object graph** and **timeline** showing when a resource is closed while the consumer still holds a reference.
- Distinguish the **lifetime of a reference** from the **valid lifetime of the underlying resource**.
- Fix the bug by injecting a **factory/provider with an explicit scope contract**, or passing a short-lived session per operation.
- Identify who **creates**, who **borrows**, and who **closes** a resource, avoiding premature closing or double-closing.
- Verify behavior using fakes/spies, identity `==`, `open → append → close` traces, and a deferred executor.
- Recognize similar limitations in DI containers, request scopes, proxies, and asynchronous tasks.

## 2. How Does the Bug Appear?

Suppose an application must write audit logs for each request. `AuditSession` holds the request context and a closeable resource.

Business and technical rules:

- Each request needs **an audit session belonging specifically to that request**.
- A session is valid only from when the request opens its scope until that scope ends.
- Two requests **must not share the same session**.
- One coordinating service may be shared if it holds no per-request state.
- When a request or operation fails, the session must still be closed.

A broken wiring snippet:

```java
// Wrong: create request A's session at bootstrap and inject it into a singleton.
AuditSession firstRequestSession = sessionFactory.open("request-A");

LongLivedAuditService service =
        new LongLivedAuditService(firstRequestSession);

// Request A finishes and closes its session.
firstRequestSession.close();

// Service still holds a reference to session A.
service.record("request-B-work"); // Wrong scope: may throw.
```

The snippet above is a sketch; standalone runnable types are defined in Section 4.

Notice: `LongLivedAuditService` **uses constructor injection**, yet the wiring is still broken because **the injected object is too short-lived for the consumer**.

### 2.1. Broken Reference Graph

```mermaid
flowchart TD
    Root["Composition root<br/>lives for app lifetime"]
    Service["LongLivedAuditService#1<br/>long-lived"]
    Session["AuditSession#1<br/>request A, short-lived"]
    RequestB["Request B<br/>arrives later"]

    Root -->|"creates and retains"| Service
    Root -->|"opens for request A"| Session
    Service -->|"field session"| Session
    RequestB -->|"calls"| Service
```

In the diagram, the `Service → Session` edge persists even after the session has closed. **The garbage collector does not clear that reference**, and checking `session != null` still returns `true`.

### 2.2. Timeline of the Bug

```mermaid
sequenceDiagram
    participant Root as Bootstrap
    participant Service as Long-lived service
    participant Scope as AuditSession A
    participant A as Request A
    participant B as Request B

    Root->>Scope: open("A")
    Root->>Service: new Service(session A)
    A->>Service: record("created")
    Service->>Scope: append("created")
    A-->>Scope: Request A ends
    Scope->>Scope: close()
    B->>Service: record("updated")
    Service->>Scope: append("updated")
    Note over Service,Scope: Bug: reference remains, session is closed
```

There are two risky variants:

1. **Closed session:** a later request calls into the old session and fails.
2. **Unclosed session:** a later request writes into the **previous request's context**, corrupting data, tenant, audit identity, or transactions. Delaying `close()` is not a fix.

**The root cause is a mismatch between usage span and valid lifetime**, not merely forgetting to call `close()`.

## 3. Distinguishing Lifetime, Scope, and Ownership

| Concept | Question | Example |
| --- | --- | --- |
| **Lifetime** | From when to when is an instance valid? | Audit session valid only during one request |
| **Scope** | Which consumers/calls share the same instance? | Two steps of one request share a session |
| **Ownership** | Who is responsible for closing the resource? | Handler that opens the session closes it |
| **Borrowing** | Who only receives the resource temporarily for use? | Service accepts session via method, does not close it |
| **Identity** | Is it the exact same object? | `sessionA == sessionB` is `false` |

A practical guideline:

> A consumer should only **retain** a dependency for its own lifetime when that dependency is guaranteed to remain **valid at least as long as the consumer can use it**.

This rule is about **validity during use**, not just how long an object remains on the heap. A client can still be referenced after closing or after its token/transaction expires.

Not every "singleton calling a request-scoped dependency" relationship is broken. A singleton can hold a long-lived **factory** or a **proxy** that resolves the current scope's target; in that case, it **does not directly retain one fixed request session**. Verify actual behavior rather than guessing from scope names.

## 4. Plain-Java Example: Reproducing the Bug and Fixing via Factory

We will use **Java 11 or later** with no external libraries. The example uses a fake audit session appending events to a `List`, without touching a database or HTTP. Checks run **sequentially and deterministically**, so a standard event list suffices. For real multithreading, redesign trackers and adapters for concurrency.

Create `CaptiveDependencyDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public class CaptiveDependencyDemo {

    // Port to record audit entries inside a short scope.
    interface AuditSession extends AutoCloseable {
        void append(String action);

        @Override
        void close();
    }

    // Session creation port; contract: each successful open()
    // returns a NEW session belonging to the given request.
    interface AuditSessionFactory {
        AuditSession open(String requestId);
    }

    // Simulated adapter tracking open/closed state for tests.
    static final class RecordingAuditSession implements AuditSession {
        final String requestId;
        final int sequence;
        private final List<String> events;
        boolean closed;
        int closeCalls;

        RecordingAuditSession(
                String requestId, int sequence, List<String> events) {
            this.requestId = Objects.requireNonNull(requestId);
            this.sequence = sequence;
            this.events = Objects.requireNonNull(events);
        }

        @Override
        public void append(String action) {
            if (closed) {
                throw new IllegalStateException(
                        "Audit session already closed: " + requestId);
            }
            if (action == null || action.isBlank()) {
                throw new IllegalArgumentException("Invalid action");
            }

            events.add(
                    "append:" + requestId + ":" + sequence + ":" + action);

            // Simulate a failure while writing an audit entry.
            if ("FAIL".equals(action)) {
                throw new IllegalStateException(
                        "Simulated audit write failure");
            }
        }

        @Override
        public void close() {
            closeCalls++;
            if (!closed) {
                closed = true;
                events.add("close:" + requestId + ":" + sequence);
            }
        }
    }

    // Observable factory. Sequential use only in this lesson.
    static final class TrackingAuditSessionFactory
            implements AuditSessionFactory {

        private final List<String> events;
        private final List<RecordingAuditSession> opened =
                new ArrayList<>();

        TrackingAuditSessionFactory(List<String> events) {
            this.events = Objects.requireNonNull(events);
        }

        @Override
        public AuditSession open(String requestId) {
            if (requestId == null || requestId.isBlank()) {
                throw new IllegalArgumentException(
                        "Request ID must not be blank");
            }

            int sequence = opened.size() + 1;
            RecordingAuditSession session =
                    new RecordingAuditSession(requestId, sequence, events);

            opened.add(session);
            events.add("open:" + requestId + ":" + sequence);
            return session;
        }

        int openCount() {
            return opened.size();
        }

        List<RecordingAuditSession> openedSnapshot() {
            return List.copyOf(opened);
        }
    }

    // BROKEN DESIGN: long-lived service retains a short-lived session.
    static final class BadLongLivedAuditService {
        private final AuditSession capturedSession;

        BadLongLivedAuditService(AuditSession capturedSession) {
            this.capturedSession =
                    Objects.requireNonNull(capturedSession);
        }

        void record(String action) {
            capturedSession.append(action);
        }
    }

    // FIX A: long-lived service holds a long-lived FACTORY.
    // Each operation creates and closes its own session.
    static final class GoodLongLivedAuditService {
        private final AuditSessionFactory factory;

        GoodLongLivedAuditService(AuditSessionFactory factory) {
            this.factory = Objects.requireNonNull(factory);
        }

        void recordForRequest(String requestId, String action) {
            if (action == null || action.isBlank()) {
                throw new IllegalArgumentException("Invalid action");
            }

            // Service owns the session CREATED BY THIS CALL.
            try (AuditSession session = factory.open(requestId)) {
                session.append(action);
            }
        }
    }

    // FIX B: service only borrows a session for a single call.
    // It does not store it in a field, nor close it.
    static final class ScopedAuditService {
        void record(AuditSession session, String action) {
            Objects.requireNonNull(session, "session").append(action);
        }
    }

    // Handler opens and closes scope, lending session temporarily to service.
    static final class RequestHandler {
        private final AuditSessionFactory factory;
        private final ScopedAuditService service;

        RequestHandler(
                AuditSessionFactory factory,
                ScopedAuditService service) {
            this.factory = Objects.requireNonNull(factory);
            this.service = Objects.requireNonNull(service);
        }

        void handle(String requestId, String action) {
            // Handler is the OWNER of the session.
            try (AuditSession session = factory.open(requestId)) {
                service.record(session, action);
            }
        }
    }

    public static void main(String[] args) {
        // 1. Reproduce captive dependency.
        List<String> badEvents = new ArrayList<>();
        TrackingAuditSessionFactory badFactory =
                new TrackingAuditSessionFactory(badEvents);

        AuditSession requestA = badFactory.open("A");
        BadLongLivedAuditService bad =
                new BadLongLivedAuditService(requestA);

        try (AuditSession scope = requestA) {
            bad.record("created");
        } // Request A ends; session A is closed.

        boolean failed = false;
        try {
            bad.record("B-work");
        } catch (IllegalStateException expected) {
            failed = true;
        }

        if (!failed) {
            throw new AssertionError("Expected captive dependency failure");
        }

        System.out.println("BAD: " + badEvents);

        // 2. Fix via factory injection.
        List<String> goodEvents = new ArrayList<>();
        TrackingAuditSessionFactory goodFactory =
                new TrackingAuditSessionFactory(goodEvents);

        GoodLongLivedAuditService good =
                new GoodLongLivedAuditService(goodFactory);

        good.recordForRequest("A", "created");
        good.recordForRequest("B", "updated");

        if (goodFactory.openCount() != 2
                || goodFactory.openedSnapshot().get(0)
                        == goodFactory.openedSnapshot().get(1)) {
            throw new AssertionError("Expected separate request sessions");
        }

        System.out.println("FIXED: " + goodEvents);
    }
}
```

Compile and run:

```bash
javac CaptiveDependencyDemo.java
java CaptiveDependencyDemo
```

Expected output:

```text
BAD: [open:A:1, append:A:1:created, close:A:1]
FIXED: [open:A:1, append:A:1:created, close:A:1, open:B:2, append:B:2:updated, close:B:2]
```

**Why is there no `append:B...` in the BAD branch?** Calling `bad.record("B-work")` throws an exception before recording an event because session A is already closed. In the demo, the exception is caught so the program can continue demonstrating the fix; in a real application, request B failing like that is a bug.

### 4.1. Spotting the Bug From the Constructor

```java
BadLongLivedAuditService(AuditSession capturedSession) {
    this.capturedSession = capturedSession;
}
```

The constructor accepts an **already-created session**, then stores it in a field for the service's lifetime. If the service is created at application scope while the session comes from request scope, the lifetimes are **incompatible**.

The compiler does not know the constraint "session lives only per request." The `AuditSession` interface itself carries no scope metadata, so the program still compiles cleanly.

### 4.2. Fixing by Changing *What Is Injected*, Not Just Moving `new`

```java
GoodLongLivedAuditService(AuditSessionFactory factory) {
    this.factory = Objects.requireNonNull(factory);
}
```

The service holds a **factory valid for the entire lifetime of the service**. On each execution, it runs:

```java
try (AuditSession session = factory.open(requestId)) {
    session.append(action);
}
```

Here, the service uses a short-lived dependency **without retaining it after the operation ends**. This works because `AuditSessionFactory.open`'s contract is to create a **new session** per call.

Crucial point: **merely changing the constructor type to a factory is not enough** if the factory still keeps returning the same stale request session. You must test both the **fresh-creation contract** and **closing ownership**.

### 4.3. Object Graph After Fixing

```mermaid
flowchart TD
    Root["Composition root"]
    Service["GoodLongLivedAuditService#1<br/>long-lived"]
    Factory["AuditSessionFactory#1<br/>long-lived"]
    A["AuditSession A#1<br/>lives during op A"]
    B["AuditSession B#2<br/>lives during op B"]

    Root -->|"creates/injects"| Service
    Service -->|"field factory"| Factory
    Factory -.->|"open A"| A
    Factory -.->|"open B"| B
    Service -.->|"borrows briefly then closes"| A
    Service -.->|"borrows briefly then closes"| B
```

The `Service → Factory` edge is a **long-lived field reference**. Edges to sessions are dashed to emphasize **temporary usage within a call**, with no `session` field retained on the service.

## 5. Alternative Fix: Method Injection Owned by the Request Handler

A service should not always open a new session per method call. If **multiple steps within the same request must share one transaction or audit session**, opening a new session on every call breaks that requirement.

In that case, let the request boundary create the session, then **pass the session into each step that needs it**.

```java
// Summary of two classes already included in the standalone example.
static final class ScopedAuditService {
    void record(AuditSession session, String action) {
        Objects.requireNonNull(session).append(action);
    }
}

static final class RequestHandler {
    private final AuditSessionFactory factory;
    private final ScopedAuditService service;

    void handle(String requestId, String action) {
        try (AuditSession session = factory.open(requestId)) {
            service.record(session, action);
            // Can pass the same session to other steps
            // in the same request if the contract permits.
        }
    }
}
```

*The snippet above is abbreviated, omitting `RequestHandler`'s constructor; the complete definition is in `CaptiveDependencyDemo.java`.*

**The two fixes have different ownership:**

| Design | Who Opens Session | Who Uses Session | Who Closes Session |
| --- | --- | --- | --- |
| `GoodLongLivedAuditService.recordForRequest` | The service method via factory | The service within the same call | The service via `try-with-resources` |
| `RequestHandler.handle` + `ScopedAuditService.record` | The per-request handler | Scoped service borrowing via parameter | The handler via `try-with-resources` |

If a service **only borrows**, it must not close a resource managed by the handler. If the handler **owns**, it must not pass the session to a task that may outlive the request without extending scope or changing design.

**Note:** method injection suits dependencies clearly tied to a single operation. Do not pass a generic container into every method to pull arbitrary dependencies, as that turns DI into a **service locator**.

## 6. Test Suite: Proving the Bug and Proving the Fix

Create `CaptiveDependencyTest.java` in the same directory as the demo. The tests reuse the main example's fakes, with no network or database access.

Checks performed:

1. A session retained too long throws when used after the request ends.
2. If closing is forgotten, request B can even be recorded under **A's identity**.
3. The factory creates **two distinct instances** for two requests and closes each exactly once.
4. If writing an audit entry throws, `try-with-resources` still closes the session.
5. The handler is the owner and the borrowing service does not close early.
6. A deferred executor reproduces async capture bugs, then verifies the fix.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Executor;

public class CaptiveDependencyTest {

    private static void check(boolean ok, String message) {
        if (!ok) {
            throw new AssertionError(message);
        }
    }

    static void testOldSessionIsClosedButStillCaptured() {
        List<String> events = new ArrayList<>();
        var factory =
                new CaptiveDependencyDemo.TrackingAuditSessionFactory(
                        events);

        CaptiveDependencyDemo.AuditSession shortLived =
                factory.open("A");
        var bad = new CaptiveDependencyDemo.BadLongLivedAuditService(
                shortLived);

        try (CaptiveDependencyDemo.AuditSession scope = shortLived) {
            bad.record("first");
        }

        boolean failed = false;
        try {
            bad.record("second-request");
        } catch (IllegalStateException expected) {
            failed = true;
        }

        check(failed, "Captured closed session must reject later use");
        check(events.equals(List.of(
                        "open:A:1",
                        "append:A:1:first",
                        "close:A:1")),
                "Unexpected OLD trace: " + events);
    }

    static void testOldSessionCanMisattributeDataWhenNotClosed() {
        List<String> events = new ArrayList<>();
        var factory =
                new CaptiveDependencyDemo.TrackingAuditSessionFactory(
                        events);

        CaptiveDependencyDemo.AuditSession captured =
                factory.open("A");
        var bad = new CaptiveDependencyDemo.BadLongLivedAuditService(
                captured);

        // Suppose request A ended yet the resource was never closed.
        // Task B still writes into the session bound to requestId A.
        bad.record("B-work");

        check(events.equals(List.of(
                        "open:A:1",
                        "append:A:1:B-work")),
                "Expected request B data to be misattributed to A");

        captured.close();
    }

    static void testFactoryCreatesAndClosesSeparateSessions() {
        List<String> events = new ArrayList<>();
        var factory =
                new CaptiveDependencyDemo.TrackingAuditSessionFactory(
                        events);

        var service =
                new CaptiveDependencyDemo.GoodLongLivedAuditService(
                        factory);

        service.recordForRequest("A", "created");
        service.recordForRequest("B", "updated");

        var sessions = factory.openedSnapshot();
        check(factory.openCount() == 2 && sessions.size() == 2,
                "Expected exactly two sessions");
        check(sessions.get(0) != sessions.get(1),
                "Requests must not share an AuditSession");
        check("A".equals(sessions.get(0).requestId)
                        && "B".equals(sessions.get(1).requestId),
                "Session context must match each request");
        check(sessions.get(0).closed && sessions.get(1).closed,
                "Both scopes must close");
        check(sessions.get(0).closeCalls == 1
                        && sessions.get(1).closeCalls == 1,
                "Each scope must close exactly once");

        check(events.equals(List.of(
                        "open:A:1",
                        "append:A:1:created",
                        "close:A:1",
                        "open:B:2",
                        "append:B:2:updated",
                        "close:B:2")),
                "Unexpected FIXED trace: " + events);
    }

    static void testExceptionDoesNotLeakSession() {
        List<String> events = new ArrayList<>();
        var factory =
                new CaptiveDependencyDemo.TrackingAuditSessionFactory(
                        events);
        var service =
                new CaptiveDependencyDemo.GoodLongLivedAuditService(
                        factory);

        boolean failed = false;
        try {
            service.recordForRequest("A", "FAIL");
        } catch (IllegalStateException expected) {
            failed = true;
        }

        check(failed, "Expected simulated write error");
        check(factory.openCount() == 1, "Expected one opened scope");
        var session = factory.openedSnapshot().get(0);
        check(session.closed && session.closeCalls == 1,
                "Failure path must close session once");

        check(events.equals(List.of(
                        "open:A:1",
                        "append:A:1:FAIL",
                        "close:A:1")),
                "Wrong cleanup order: " + events);
    }

    static void testHandlerOwnsBorrowedSession() {
        List<String> events = new ArrayList<>();
        var factory =
                new CaptiveDependencyDemo.TrackingAuditSessionFactory(
                        events);

        var borrowed =
                new CaptiveDependencyDemo.ScopedAuditService();
        var handler = new CaptiveDependencyDemo.RequestHandler(
                factory, borrowed);

        handler.handle("H", "one");

        var session = factory.openedSnapshot().get(0);
        check(session.closed && session.closeCalls == 1,
                "Handler must close its session once");

        check(events.equals(List.of(
                        "open:H:1",
                        "append:H:1:one",
                        "close:H:1")),
                "Borrowed service must not close session early");
    }

    static void testAsyncCapturedSessionFailsAfterRequest() {
        List<String> events = new ArrayList<>();
        var factory =
                new CaptiveDependencyDemo.TrackingAuditSessionFactory(
                        events);
        var borrowed =
                new CaptiveDependencyDemo.ScopedAuditService();

        List<Runnable> pending = new ArrayList<>();
        Executor paused = pending::add;

        // WRONG: lambda captures reference to the request's session.
        try (CaptiveDependencyDemo.AuditSession session =
                factory.open("ASYNC-A")) {
            paused.execute(() -> borrowed.record(session, "late"));
        }

        check(pending.size() == 1, "Expected one queued task");

        boolean failed = false;
        try {
            pending.remove(0).run();
        } catch (IllegalStateException expected) {
            failed = true;
        }
        check(failed, "Async task must see closed captured session");
        check(events.equals(List.of(
                        "open:ASYNC-A:1",
                        "close:ASYNC-A:1")),
                "Unexpected captured-task timeline");
    }

    static void testAsyncTaskOpensItsOwnScope() {
        List<String> events = new ArrayList<>();
        var factory =
                new CaptiveDependencyDemo.TrackingAuditSessionFactory(
                        events);
        var service =
                new CaptiveDependencyDemo.GoodLongLivedAuditService(
                        factory);

        List<Runnable> pending = new ArrayList<>();
        Executor paused = pending::add;

        // RIGHT: pass immutable snapshot, open session when task runs.
        String idSnapshot = "ASYNC-B";
        paused.execute(() ->
                service.recordForRequest(idSnapshot, "late"));

        check(factory.openCount() == 0,
                "No resource should be opened before task starts");

        pending.remove(0).run();

        check(events.equals(List.of(
                        "open:ASYNC-B:1",
                        "append:ASYNC-B:1:late",
                        "close:ASYNC-B:1")),
                "Task must create and close its own scope");
    }

    public static void main(String[] args) {
        testOldSessionIsClosedButStillCaptured();
        testOldSessionCanMisattributeDataWhenNotClosed();
        testFactoryCreatesAndClosesSeparateSessions();
        testExceptionDoesNotLeakSession();
        testHandlerOwnsBorrowedSession();
        testAsyncCapturedSessionFailsAfterRequest();
        testAsyncTaskOpensItsOwnScope();

        System.out.println("PASS: captive dependency and scoped fixes");
    }
}
```

Compile and run:

```bash
javac CaptiveDependencyDemo.java CaptiveDependencyTest.java
java CaptiveDependencyTest
```

Expected output:

```text
PASS: captive dependency and scoped fixes
```

The test suite intentionally creates the bug in cases starting with `testOld...` and `testAsyncCaptured...`. **A test passes when it proves the bug fails as expected**, not because the broken wiring has become valid design.

### 6.1. Why Must You Assert Identity?

A **one new session per request** contract needs to verify:

```java
sessions.get(0) != sessions.get(1)
```

`!=` compares **reference identity**. Two distinct sessions may hold identical data or have `equals()` return `true` by content; that does not make them the same instance.

Conversely, if two steps in the **same request** must share a session, the appropriate check is that both receive `==` the same instance **within that scope**. There is no rule saying "dependencies must always be different instances"; always start from the scope contract.

### 6.2. Why Count Closes and Inspect the Trace?

Checking only `session.closed == true` does not tell you whether the session closed **before or after use**. Checking only `closeCalls == 1` does not guarantee the write actually ran properly.

In the example, the sequence:

```text
open:A:1
append:A:1:created
close:A:1
```

proves **open → use → close** in the intended order.

In `RecordingAuditSession.close()`, a second `close` call logs no extra event, yet **`closeCalls` still increments**. That lets tests catch multiple owners closing the same session, even when an implementation allows idempotent closing without throwing.

### 6.3. Why Does the Async Test Use a Deferred Executor?

Using `Thread.sleep(100)` hoping a task runs after a request closes produces a **non-deterministic test**. A faster or slower machine can behave differently.

`Executor paused = pending::add` simply queues the `Runnable` without running it yet. The test controls the exact sequence:

1. Request opens session.
2. Task is queued.
3. Request finishes and closes session.
4. Test calls `Runnable.run()`.
5. Task attempts to use the old session and receives an error.

The fix is **not passing a request-scoped resource to a task that can outlive the scope**. The task carries only an immutable `idSnapshot` and calls the factory to open a **new session** at execution time.

This test proves **lifecycle and ordering** without claiming actual multithreaded execution. For production systems, still test executors, cancellation, and adapter synchronization.

## 7. Fixing Wiring in the Composition Root

The **composition root** should wire long-lived dependencies at bootstrap, then create short scopes on demand.

Broken wiring:

```java
// WRONG: bootstrap retains request A's session inside a singleton service.
AuditSession sessionA = factory.open("A");
BadLongLivedAuditService singleton =
        new BadLongLivedAuditService(sessionA);
```

Fixed wiring with factory injection:

```java
// RIGHT: factory and service are long-lived; short-lived sessions open per operation.
AuditSessionFactory factory =
        new TrackingAuditSessionFactory(events);
GoodLongLivedAuditService singleton =
        new GoodLongLivedAuditService(factory);

singleton.recordForRequest("A", "created");
singleton.recordForRequest("B", "updated");
```

Fixed wiring with a request handler:

```java
// RIGHT: root wires factory/handler/service; handler manages scope.
AuditSessionFactory factory =
        new TrackingAuditSessionFactory(events);
ScopedAuditService business = new ScopedAuditService();
RequestHandler handler = new RequestHandler(factory, business);

handler.handle("A", "created");
handler.handle("B", "updated");
```

*These three snippets use nested types from `CaptiveDependencyDemo`; outside that class, qualify with `CaptiveDependencyDemo.` or split into separate classes/packages. `events` is the list created at bootstrap.*

You do not need a DI container to achieve proper scoping: **where and when `open` is called, where references are held, and where `close` is called determine actual lifetimes**.

### 7.1. The Two Fixes Differ on Transaction Boundaries

If every `recordForRequest` call creates a new session, two sequential business steps will get **two separate sessions**. If both steps must belong to the same transaction, that approach is wrong.

For example:

```text
Request A:
  write audit step 1
  update data step 2
  write audit step 3
  commit together
```

If all three steps must share one transaction, there should be an **operation/request-level scope owner** creating the transaction/session and passing it to the participating collaborators. Consumers borrow the resource for the operation; the owner decides commit/rollback/close.

Factory injection fits when each operation is **genuinely independent**. Method injection or an explicit unit-of-work fits when multiple steps **must share one scope**.

## 8. Signs of Captive Dependency in Code Reviews

| Sign | Why Dangerous | How to Check |
| --- | --- | --- |
| Singleton service has `RequestContext` field | May retain stale request context | Trace where the field is created and when scope ends |
| Singleton constructor receives one-off `Connection`/`Session` | Connection may close or leave transaction | Compare owner vs. consumer lifetimes |
| Static cache stores sessions or transactions | Retains resources past scope, leaks across requests | Inspect insertion/eviction and ownership |
| Factory returns a single cached session | "Factory" in name only, still captive | Test `open("A") != open("B")` when required by contract |
| Handler submits lambda capturing `requestSession` | Task may run after request finishes | Test with a deferred executor |
| Service calls `close()` on a shared client | Closes resource while other consumers still use it | Identify owner and trace close calls |
| Singleton holds adapter with mutable request ID field | Mixes data across users/tasks | Check input immutability/scope and thread safety |
| Proxy injected into singleton | Not necessarily wrong; target may resolve per request | Verify target resolution, active scope, and contract |
| Test exercises only one request | Fails to catch A-to-B transition bugs | Test two consecutive requests including closed session |
| Test builds singleton using immortal fakes | Masks production lifecycle constraints | Write wiring/lifecycle tests with `close()`-aware fakes |

When reviewing, do not just grep for `@Singleton` or `@RequestScoped`. In manual DI, a local variable in `main` passed into services and reused is **effectively a singleton**, even with zero annotations.

### 8.1. Quick Questions to Trace the Bug

For any suspicious dependency, ask:

1. **Who creates this object?** Root, request handler, factory, or an external library?
2. **Until when is it valid?** End of request, transaction, operation, or shutdown?
3. **Who holds a reference?** Singleton field, shared collection, task closure, or local variable?
4. **Who closes it and when?** Can it be closed while another caller still uses it?
5. **Do any references or tasks outlive the owner?**
6. **Can data from two requests/tenants/users mix?**
7. **Is a proxy/provider mediating access?** If so, which target does it select and how does it behave when no scope is active?
8. **Do existing tests run at least two distinct scopes and a failure case?**

Only after answering these questions should you decide whether to fix at the **composition root, factory, handler, or async boundary**.

## 9. Merely Adding a Provider Is Not Automatically a Fix

A factory or provider solves captive dependency only if **it honors the scope contract itself**.

Subtle broken example:

```java
// WRONG: fake factory just returns a previously opened session.
AuditSession alreadyOpened = someFactory.open("A");

AuditSessionFactory badFactory = requestId -> alreadyOpened;

GoodLongLivedAuditService service =
        new GoodLongLivedAuditService(badFactory);

// Even though the constructor takes a factory, both calls still use session A.
service.recordForRequest("A", "first");
service.recordForRequest("B", "second");
```

*This is an abbreviated example; `someFactory` and related classes must be created in application context. In a real run, the second call fails because session A closed during the first.*

Clarify:

- Does `open(requestId)` **create a new instance** or return a cached one?
- If cached, **what scope owns the cache**?
- Can an already-closed session be returned?
- If the factory opens partial resources and then throws, **who cleans up what was opened**?
- If returning an object via a proxy, does the **target** change per request?
- Does the consumer own or merely borrow the returned object?

Never deduce behavior from the words "Factory," "Provider," or "Singleton." Names alone do not guarantee lifecycles.

### 9.1. A Long-Lived Factory Producing Short-Lived Objects

In Fix A, `TrackingAuditSessionFactory` lives for the application's duration in the example, whereas the `RecordingAuditSession` instances it creates live only within each `recordForRequest` call.

There is **no contradiction**. A singleton factory can safely create independent sessions if its implementation supports concurrent access when required. In our example, the factory keeps an `ArrayList` for observation and is **designed only for sequential tests**. Putting this list-recording factory into a multithreaded server without synchronization introduces a different bug.

## 10. DI Containers, Scoped Proxies, and Missing Request Scopes

Some DI containers can inject a long-lived **proxy** into a singleton; each method call on the proxy delegates to the **target** belonging to the current request. That can be a valid design when supported by the framework and when calls occur inside an active scope.

Conceptual diagram:

```mermaid
flowchart LR
    Singleton["Singleton service"]
    Proxy["Scoped proxy<br/>long-lived reference"]
    Context["Current request scope"]
    TargetA["Session target A"]
    TargetB["Session target B"]

    Singleton -->|"field"| Proxy
    Proxy -->|"resolves target by scope"| Context
    Context -.->|"request A"| TargetA
    Context -.->|"request B"| TargetB
```

However, important limitations apply:

- `singleton.proxy == singleton.proxy` does not prove two requests use the same **target**.
- Calling the proxy when **no request scope is active** causes the framework to fail.
- If an async task runs after the scope ends, the proxy may fail to find a valid target.
- Context propagation across threads, lazy resolution, and cleanup depend on the specific DI container; never assume they work automatically in every API.
- If a proxy retains the wrong target or targets are not closed with the scope, the bug remains.

This lesson uses plain Java because **the principles of lifetime and ownership must be understood first**. When using a container, verify the framework's exact documentation and scope mechanisms instead of trusting annotations blindly.

## 11. Asynchrony Makes the Bug Harder to Spot

A synchronous request normally follows:

```text
request begin
  → open session
  → process
  → close session
request end
```

When adding an async task:

```text
request begin
  → open session
  → submit task capturing session
  → close session
request end
...
task starts and uses the already-closed session
```

**Short-lived dependencies held by long-lived objects** do not appear only in fields. A `Runnable`, `CompletableFuture`, or callback queued to run later can also hold a reference **beyond its valid scope**.

### 11.1. Do Not Capture Mutable Request Contexts in Callbacks

A common fix:

1. Copy the **minimal, immutable, necessary data** from the request (such as an ID or immutable command DTO).
2. Pass that data to the task, **never passing the opened session/transaction**.
3. Have the task use an appropriate factory to open resources inside the **task's own scope**.
4. Have the task process work and close resources in `try-with-resources`.
5. Address error policies, retries, idempotency, and concurrency limits per product requirements.

Do not assume `ThreadLocal` or an HTTP server's request context automatically transfers to an executor. Thread pools reuse threads; context may be absent or left over from an earlier request if mismanaged.

### 11.2. Cancellation Must Be Designed Explicitly

`CompletableFuture.cancel(...)` does not guarantee that in-flight inner operations stop immediately or all resources close. If a task performs I/O, it needs timeouts, cooperative cancellation, and cleanup where the resource is actually owned.

In this lesson's test, a deferred executor **proves** use-after-close deterministically without relying on timing. Real systems also need tests for failure paths, shutdown, and concurrent operations.

## 12. When the Bug Involves Database Transactions or EntityManager

Situations prone to captive dependencies:

- Injecting a single-transaction **database connection** into a singleton and reusing it across requests.
- Holding a concrete **EntityManager/session** inside a long-lived service after the original transaction ends.
- Caching a **request-scoped repository** carrying transaction context in a static variable.
- Opening a transaction in a handler and submitting a task that passes the same transaction/session to another thread.

Not every repository object is short-lived. A **stateless** repository adapter designed around a thread-safe connection pool can be long-lived. Distinguish:

| Object | Typical Scope | What to Verify |
| --- | --- | --- |
| `DataSource` or connection pool | Application | Thread safety, owner, shutdown |
| Stateless repository using a pool | Can be application scope | Holds no per-request connection/transaction in fields |
| Connection borrowed from pool | One operation/transaction | Closed or returned to pool promptly |
| Concrete EntityManager/session | Transaction/request depending on framework | Never used after close, never shared across threads |
| Transaction context | One transaction | Commit/rollback and resources stay scoped properly |
| Session-creating factory | Can be long-lived | Produced instances get right scope, cleanup on failure |

These scopes **are not uniform rules across all frameworks**. For example, a managed `EntityManager` proxy can be injected into a long-lived scope while routing calls to the current transaction's entity manager. Check the specific container mechanism and verify execution flow.

## 13. Practical Workflow for Fixing an Existing Project Bug

If you receive a bug report saying "first request works, second request says session closed," follow this sequence:

1. **Gather symptoms:** which request opened the session, which used it, when it closed, and the exact failure. Avoid logging secrets or sensitive data unnecessarily.
2. **Locate where references are held:** constructor fields, singletons, caches, task closures, or service locators.
3. **Draw the graph and timeline:** mark which instances are long-lived and which are opened/closed per request.
4. **Write a two-request reproduction test:** close request A, then invoke request B; check for use-after-close or wrong request ID.
5. **Identify the intended owner:** should the task own a fresh resource, or does a request handler own one resource across multiple steps?
6. **Replace the bad dependency edge:** inject a sufficiently long-lived factory/provider or pass the short-lived dependency via method parameters inside a valid scope.
7. **Verify the factory contract:** creates the right count of instances, right identity, right request ID, and never returns closed resources.
8. **Verify cleanup on errors:** force writes/saves to throw, assert `close` executes within the right scope.
9. **Verify async/concurrency** if the app queues background tasks or runs parallel requests.
10. **Audit the composition root/container:** ensure no binding quietly creates a session at bootstrap and reuses it; real and test profiles use proper wiring.

### Before/After Evidence Table

| Criterion | Before | After |
| --- | --- | --- |
| Long-lived service field | Holds `AuditSession A` | Holds `AuditSessionFactory` or no session |
| Request B audit write | Uses A or throws | Uses session B |
| Identity across A/B | Same session when captured | Separate sessions per contract |
| Open timing | Bootstrap / request A | When scope A or B starts |
| Close timing | Potentially before B uses it | After each scope finishes |
| Write failure | Risk of leak or wrong owner | Closed via `try-with-resources` |
| Unit testability | Coupled to stale session | Easy to fake factory or scoped session |

The goal is fixing the **lifetime relationship**, not merely adding `if (!closed)` or keeping sessions alive forever.

## 14. Common Bad Fixes

### 14.1. Stop Closing the Session

Removing `close()` can make "already closed" disappear temporarily, yet creates **resource leaks** and cross-request context pollution. With transactions, it can also hold locks or inconsistent state.

### 14.2. Recreate the Session Inside the Singleton Whenever It Errors

A Band-Aid like "if closed then `new Session()`" inside the service couples it to infrastructure details, races under concurrent requests, and swaps sessions mid-flight with no clear owner.

If per-operation creation is needed, inject a **contracted factory** and manage the session within an explicit scope.

### 14.3. Using a Fake Singleton Holding the Current Context

A singleton with a mutable `currentRequestId` or `currentTransaction` field updated per request causes races and data corruption, even if it no longer holds a closed session. Never replace a captive dependency with **global mutable state**.

### 14.4. Closing in Both the Handler and the Service

Two places both claiming ownership leads to double-closing or premature closing. Choose **one owner** per contract: either the service owns resources it opens, or the handler owns resources it lends to the service.

### 14.5. Using a Provider That Caches at the Wrong Scope

A provider returning the same session forever fixes nothing. Tests must assert `open`'s output per scope, not merely that the constructor received an interface named `Factory`.

### 14.6. Running Only One Request in Tests

One happy-path request rarely exposes captive dependencies. Always test **A → close A → B**, a case **without closing A where B writes into the wrong context**, and error/async paths.

## 15. Practice Exercises

**Exercise 1 — Reproduce:** run `CaptiveDependencyDemo` and explain why `bad.record("B-work")` throws. Inspect which field keeps the service holding session A.

**Exercise 2 — Unclosed yet still broken:** in `testOldSessionCanMisattributeDataWhenNotClosed`, change `"B-work"` to `"payment-approved"`. Why is logging under request A still wrong even with no exception?

**Exercise 3 — Factory fix:** replace `GoodLongLivedAuditService` with a version that calls `new RecordingAuditSession` directly in its method. Analyze why that couples the service to implementation/trace formatting and complicates ownership compared to injecting `AuditSessionFactory`.

**Exercise 4 — Two steps sharing one scope:** use `RequestHandler` to open one session and call `ScopedAuditService.record` twice. Verify there is **only one open and one close**, with the same request ID, in the right order. Why does calling `GoodLongLivedAuditService.recordForRequest` twice not produce equivalent identity?

**Exercise 5 — Contract-breaking factory:** write an `AuditSessionFactory` returning the same `RecordingAuditSession` across two `open` calls. Test two requests. When does double-closing occur? When does request B get the wrong ID?

**Exercise 6 — Write failure:** make `RecordingAuditSession.append("FAIL")` throw. Confirm `closeCalls == 1` and that `close` appears after `append` in the trace.

**Exercise 7 — Async:** modify `testAsyncTaskOpensItsOwnScope` so the task captures an already-opened session. Use the deferred executor to demonstrate the resource closing before the task runs. Then revert to capturing only `idSnapshot` and opening the session inside the task.

**Exercise 8 — Container scope:** suppose a singleton is injected with a request-scoped proxy. Explain why comparing `==` on the proxy is insufficient to verify target identity. Propose a test across two active request scopes confirming targets are not inadvertently shared.

**Exercise 9 — Production review:** in a web service, a singleton repository holds a `Connection connection` field acquired from a pool at startup. Evaluate the risks and propose using a long-lived DataSource/pool while acquiring/returning connections per transaction. State where the pool closes on shutdown.

## 16. Checklist Before Concluding the Fix Is Complete

- [ ] Long-lived services no longer **directly** retain short-lived sessions/contexts outside contract.
- [ ] You can point to the owner that creates and closes each resource.
- [ ] Different requests receive instances/sessions with the designed identity.
- [ ] Sessions are no longer used after closing.
- [ ] Operation failures still trigger proper cleanup.
- [ ] When multiple steps must share a transaction, their shared scope is preserved.
- [ ] Factories/providers do not silently cache sessions at the wrong scope.
- [ ] Mutable request context has not been placed into singletons as a workaround.
- [ ] Async tasks do not capture sessions from ended scopes.
- [ ] Tests cover at least two requests and one failure path.
- [ ] Thread safety of shared factories/resources is evaluated when concurrency exists.
- [ ] If using a DI container/proxy, target scope and out-of-scope behavior are tested.

This checklist is for reviewing and testing **this specific bug**, not a mandate to add interfaces or factories for small non-resource objects.

## 17. Key Takeaways

**The essence of captive dependency is a long-lived reference holding a dependency valid only in a shorter scope.** Constructor injection alone does not solve it; it simply makes it visible which object is supplied where.

Two common fixes are **injecting a sufficiently long-lived factory/provider to open and close resources per operation**, or **having the request/operation scope own the resource and lend it to services via method injection**. Which to choose depends on transaction sharing, ownership, and task lifetime requirements.

The composition root determines wiring, while plain Java using `open → use → close` recording fakes, identity checks, and a deferred executor is enough to prove the bug and verify the fix. When using a DI container, scopes and proxies can automate target selection, but **never replace understanding lifetimes, preventing context leaks, and closing resources at the right boundary**.

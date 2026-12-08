# Verifying Lifecycle Across Application Startup, Serving, and Shutdown

## 1. Why Verify Lifecycle Instead of Only Type-Correct Wiring?

**Dependency Injection (DI)** separates *using* a dependency from *creating and wiring* it. With **constructor injection**, business classes receive collaborators through constructors; the **composition root** selects implementations, constructs the object graph, and decides where resources are owned. This is one way to implement **Inversion of Control (IoC)** in plain Java before needing a DI container.

Yet an object graph that compiles cleanly can still fail at runtime:

- The application accepts requests before a client or repository finishes initializing.
- Startup fails after opening a connection pool, leaving the pool unclosed.
- Every request creates an expensive client even though it was designed to be shared.
- A request retains a resource after sending a response, or a singleton captures the first request's state.
- On shutdown, resources are closed before in-flight processing completes.
- Multiple components treat the same resource as theirs and all call `close()`.

Therefore, learning **lifecycle and scopes** requires verifying **when objects are created, allowed to be used, stopped from accepting work, and released**. These conditions matter just as much as injecting dependencies via constructors.

**After this lesson, you will be able to:**

1. Describe the phases **starting → ready → serving → stopping → draining → closing → stopped**.
2. Define scope and ownership rules for resources living per application, request, task, or session.
3. Write a composition root capable of reclaiming resources if initialization fails partway through.
4. Use plain Java and event-recording fakes to verify open/close order, cleanup on failure, and rejection of use after `close()`.
5. Distinguish a single-threaded lifecycle test from real shutdown testing in a concurrent server.

## 2. Lifecycle Model of an Application

A simple model can be represented as follows:

```text
             STARTING
     load config, build dependencies
                 |
          creation succeeded?
           /           \
         no            yes
          |              |
    clean opened       READY
          |              |
       FAILED        SERVING
                  serve requests/tasks
                      |
                 stop requested
                      |
                  STOPPING
            stop accepting new work
                      |
                   DRAINING
             finish/cancel remaining work
                      |
                   CLOSING
           close owned dependencies
                      |
                   STOPPED
```

`DRAINING` is a phase deserving special attention in applications with concurrent processing or background workers. For a sequential CLI program, there may be no work in flight at closing time, so this phase does not manifest as a waiting window.

### 2.1. Invariants to Verify

| Phase | What must hold true | Typical bug |
| --- | --- | --- |
| **STARTING** | Mandatory dependencies have valid config; built in dependency order; successfully created resources have an owner. | Pool opens, mail client creation fails, pool is left behind. |
| **READY** | Required object graph is wired; only now is work accepted. | HTTP port already receives requests while an adapter is not ready yet. |
| **SERVING** | Each request/task has proper context, scope, and cleanup; shared dependencies stay alive. | Singleton holds `RequestContext`; request uses a closed connection. |
| **STOPPING/DRAINING** | No new work accepted; remaining work handled per chosen policy. | Database pool closes while requests have not finished. |
| **CLOSING** | Only the owner releases resources; dependent resources close in sensible order; a close failure does not skip remaining cleanup. | Closing a foundational dependency before an object that still needs it to clean up. |
| **STOPPED** | No business operations execute through the closed graph; no resources held beyond allowed boundaries. | Still accepting requests or running jobs on a closed client. |

A system may have additional states such as `DEGRADED`, `RESTARTING`, or `UNHEALTHY`; those are specific operational policies. The core rule is **never advertise READY before meeting defined readiness conditions**.

### 2.2. “Created” Does Not Mean “Ready”

An adapter's constructor might only store configuration, opening the real connection later. Conversely, a constructor might actively open a socket or read resources. Thus, `new Client(...)` succeeding does not by itself prove the real endpoint is reachable.

The composition root must define a meaningful **readiness contract** for the application: for example, validating config, initializing the pool, and completing required connectivity checks. Readiness differs from liveness: an application that is still running is not necessarily ready to serve.

## 3. Scope, Ownership, and Closing Order

**Scope** answers “which usages share the same instance?”. **Ownership** answers “who is responsible for closing this instance or resource?”. **Lifecycle** answers “when is the instance valid to use and when does it end?”.

| Scope | Examples | Lifecycle rules |
| --- | --- | --- |
| **Application** | Immutable config, shared HTTP client, connection pool, application services without request state. | Created at bootstrap or controlled lazy init; used throughout the app; closed after dependent work stops. |
| **Request** | Request context, transaction, unit of work, stream opened for one request. | Created at request start or when needed; cleaned up on success, exception, or cancellation. |
| **Task / job** | Job context, per-message resource, batch temporary file. | Each task has its own cleanup boundary; retries must create/restore state per contract. |
| **Session** | Shopping cart, authenticated session, or state needed across multiple requests. | Spans multiple requests; expires on logout/timeout/invalidation; must not retain expired request resources. |

Long-lived objects **must not directly hold shorter-lived instances** and use them after the short scope ends. An application-scoped service can accept `RequestContext` as a *method parameter* without storing it, or receive an appropriate factory/provider to create dependencies for the active scope.

### 3.1. Whoever Creates Is Not Necessarily Whoever Owns

For example, `OrderService` receives `OrderRepository` via its constructor. It **uses** the repository without necessarily calling `repository.close()`; the composition root may own the repository and pass the same instance to multiple services.

Document the convention clearly:

- The **composition root** typically owns clients, pools, and application adapters it creates.
- The **request boundary** typically owns per-request transactions, units of work, or streams.
- The **task boundary** typically owns per-job resources.
- Objects **borrowed** from another scope only use them per contract and never close shared resources themselves.

If resource A needs resource B during initialization and cleanup, a safe default order is **create B before A, close A before B**. This rule does not override library-specific contracts, yet it is a sound starting point when wiring a graph.

### 3.2. What Does `AutoCloseable` Solve?

Java provides `AutoCloseable` to express a `close()` operation; `try-with-resources` automatically invokes `close()` when leaving scope, even when an exception occurs inside the block. For example:

```java
// UnitOfWork is a hypothetical type implementing AutoCloseable.
try (UnitOfWork work = unitOfWorkFactory.open()) {
    work.execute();
}
```

This guarantees `close()` is *called* on block exit, yet **does not guarantee** rollback/commit happens properly, cleanup always succeeds, or the entire object graph is released. Those depend on the implementation and business policy.

A pure usage interface like `OrderRepository` does not necessarily need to `extends AutoCloseable`. The composition root can hold a concrete adapter that implements both `OrderRepository` and `AutoCloseable`, separating two roles: one role injected for usage, and one role retained to manage lifecycle.

## 4. Plain Java Example: Starting, Serving, and Closing in Order

The following example uses fake adapters that log events into a list. It intentionally **opens no real network or database**, so lifecycle ordering can be verified deterministically.

The program runs sequentially; it does not yet simulate concurrent requests or a server executing graceful shutdown.

Save the entire snippet below to `LifecycleDemo.java`:

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.List;
import java.util.Objects;

interface OrderRepository {
    void save(String orderId);
}

interface ReceiptSender {
    void send(String orderId);
}

// Illustrative application-scoped resource.
final class TrackedRepository implements OrderRepository, AutoCloseable {
    private final List<String> events;
    private boolean closed;

    TrackedRepository(List<String> events) {
        this.events = Objects.requireNonNull(events, "events");
        events.add("repo:open");
    }

    @Override
    public void save(String orderId) {
        if (closed) {
            throw new IllegalStateException("Repository is closed");
        }
        events.add("repo:save:" + orderId);
    }

    @Override
    public void close() {
        if (!closed) {
            closed = true;
            events.add("repo:close");
        }
    }
}

final class TrackedSender implements ReceiptSender, AutoCloseable {
    private final List<String> events;
    private boolean closed;

    TrackedSender(List<String> events, boolean failOnOpen) {
        this.events = Objects.requireNonNull(events, "events");
        events.add("sender:open");
        if (failOnOpen) {
            events.add("sender:failed");
            // Assumes constructor has not acquired resources when throwing.
            throw new IllegalStateException("Failed to initialize sender");
        }
    }

    @Override
    public void send(String orderId) {
        if (closed) {
            throw new IllegalStateException("Sender is closed");
        }
        events.add("sender:send:" + orderId);
    }

    @Override
    public void close() {
        if (!closed) {
            closed = true;
            events.add("sender:close");
        }
    }
}

// Short-lived resource: one instance per request.
final class RequestScope implements AutoCloseable {
    private final String requestId;
    private final List<String> events;
    private boolean closed;

    RequestScope(String requestId, List<String> events) {
        this.requestId = Objects.requireNonNull(requestId, "requestId");
        this.events = Objects.requireNonNull(events, "events");
        events.add("request:" + requestId + ":open");
    }

    void assertActive() {
        if (closed) {
            throw new IllegalStateException("Request scope is closed");
        }
    }

    @Override
    public void close() {
        if (!closed) {
            closed = true;
            events.add("request:" + requestId + ":close");
        }
    }
}

// Business logic only receives and uses dependencies.
final class OrderService {
    private final OrderRepository repository;
    private final ReceiptSender sender;

    OrderService(OrderRepository repository, ReceiptSender sender) {
        this.repository = Objects.requireNonNull(repository, "repository");
        this.sender = Objects.requireNonNull(sender, "sender");
    }

    void confirm(String orderId, RequestScope request) {
        Objects.requireNonNull(orderId, "orderId");
        request.assertActive();

        repository.save(orderId);
        sender.send(orderId);
    }
}

// Represents the fully wired object graph.
// Owns application-scoped resources in a Deque.
final class AppRuntime implements AutoCloseable {
    private final OrderService orders;
    private final Deque<AutoCloseable> owned;
    private final List<String> events;
    private boolean closed;

    AppRuntime(OrderService orders,
               Deque<AutoCloseable> owned,
               List<String> events) {
        this.orders = Objects.requireNonNull(orders, "orders");
        this.owned = Objects.requireNonNull(owned, "owned");
        this.events = Objects.requireNonNull(events, "events");
    }

    void serve(String requestId) {
        if (closed) {
            throw new IllegalStateException("Application is stopped");
        }
        // try-with-resources closes request scope even if processing throws.
        try (RequestScope request = new RequestScope(requestId, events)) {
            orders.confirm(requestId, request);
        }
    }

    @Override
    public void close() {
        if (closed) {
            return; // Idempotent in this single-threaded model.
        }
        closed = true;
        events.add("app:stopping");

        RuntimeException problem = null;
        while (!owned.isEmpty()) {
            try {
                owned.pop().close(); // Closes in reverse order of push.
            } catch (Exception failure) {
                if (problem == null) {
                    problem = new IllegalStateException(
                            "Failed to close all resources", failure);
                } else {
                    problem.addSuppressed(failure);
                }
            }
        }
        events.add("app:stopped");
        if (problem != null) {
            throw problem;
        }
    }
}

public class LifecycleDemo {
    // Composition root: creates, wires, and transfers resource ownership.
    static AppRuntime start(List<String> events, boolean failSender) {
        Deque<AutoCloseable> owned = new ArrayDeque<>();

        try {
            TrackedRepository repository = new TrackedRepository(events);
            owned.push(repository);

            TrackedSender sender = new TrackedSender(events, failSender);
            owned.push(sender);

            OrderService service = new OrderService(repository, sender);
            AppRuntime runtime = new AppRuntime(service, owned, events);
            events.add("app:ready");
            return runtime;
        } catch (RuntimeException | Error failure) {
            // Startup failed: close only resources created so far.
            while (!owned.isEmpty()) {
                try {
                    owned.pop().close();
                } catch (Exception cleanupFailure) {
                    failure.addSuppressed(cleanupFailure);
                }
            }
            throw failure;
        }
    }

    public static void main(String[] args) {
        List<String> events = new ArrayList<>();

        // AppRuntime owns application resources until leaving try.
        try (AppRuntime runtime = start(events, false)) {
            runtime.serve("R1");
            runtime.serve("R2");
        }

        for (String event : events) {
            System.out.println(event);
        }
    }
}
```

Run:

```bash
javac LifecycleDemo.java
java LifecycleDemo
```

Expected output:

```text
repo:open
sender:open
app:ready
request:R1:open
repo:save:R1
sender:send:R1
request:R1:close
request:R2:open
repo:save:R2
sender:send:R2
request:R2:close
app:stopping
sender:close
repo:close
app:stopped
```

### 4.1. From the Trace, What Have We Verified?

- **Startup:** `repo:open`, `sender:open` appear before `app:ready`. `OrderService` is used only after receiving both dependencies.
- **Serving:** each `serve` call creates a `RequestScope`, does work, and closes the request scope. Two requests have **separate scopes**, while repository and sender are shared.
- **Shutdown:** `app:stopping` appears before close events; sender and repository are closed **in reverse order of registration** in `owned`.
- **Ownership:** `OrderService` does not call `close()` on repository/sender; `AppRuntime` acts as owner of application resources.
- **Reject use after close:** `AppRuntime.serve` rejects new requests if `closed == true`; concrete adapters also check state before operating.

**Model limitations:** the `boolean closed` flags and `ArrayDeque` in the example are unsynchronized. They illustrate a **single-threaded** lifecycle; do not treat this as a concurrent shutdown solution for a real web server.

### 4.2. What If Startup Fails Partway Through?

Call:

```java
List<String> events = new ArrayList<>();
try {
    LifecycleDemo.start(events, true);
} catch (IllegalStateException expected) {
    // Sender failed to start; repository must be closed.
}
```

Resulting event list:

```text
repo:open
sender:open
sender:failed
repo:close
```

There is no `app:ready`. The successfully created repository is released; the sender failed **inside its constructor** so it was never pushed onto the ownership stack. The example assumes the sender **had not acquired resources** before throwing; a real adapter that allocates parts inside its constructor must clean up partial allocations itself or use a factory with explicit initialization and rollback steps.

Once startup succeeds, `owned` is handed over to `AppRuntime`; from then on the running application root is responsible for closing. When startup fails, `start` itself closes the resources it already finished creating. This ownership handoff prevents both leaks and double-closing.

## 5. Framework-Independent Lifecycle Tests

You do not need a DI container or mocking library to test lifecycle *order*, *counts*, and *milestones*. Fakes recording events into a list suffice for single-threaded tests.

Save the code below to `LifecycleDemoTest.java` in the same directory as `LifecycleDemo.java`:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public class LifecycleDemoTest {
    static void assertEvents(List<String> expected, List<String> actual) {
        if (!expected.equals(actual)) {
            throw new AssertionError(
                    "Expected: " + expected + "\nActual: " + actual);
        }
    }

    static void assertTrue(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        List<String> good = new ArrayList<>();
        AppRuntime app = LifecycleDemo.start(good, false);

        app.serve("R1");
        app.serve("R2");
        app.close();
        app.close(); // Calling a second time does not close resources again.

        boolean rejectedAfterClose = false;
        try {
            app.serve("R3");
        } catch (IllegalStateException expected) {
            rejectedAfterClose = true;
        }
        assertTrue(rejectedAfterClose, "Still accepted work after shutdown");

        assertEvents(Arrays.asList(
                "repo:open",
                "sender:open",
                "app:ready",
                "request:R1:open",
                "repo:save:R1",
                "sender:send:R1",
                "request:R1:close",
                "request:R2:open",
                "repo:save:R2",
                "sender:send:R2",
                "request:R2:close",
                "app:stopping",
                "sender:close",
                "repo:close",
                "app:stopped"), good);

        // Test rollback when bootstrap fails.
        List<String> failed = new ArrayList<>();
        boolean startupFailed = false;
        try {
            LifecycleDemo.start(failed, true);
        } catch (IllegalStateException expected) {
            startupFailed = true;
        }
        assertTrue(startupFailed, "Startup must report failure");
        assertEvents(Arrays.asList(
                "repo:open",
                "sender:open",
                "sender:failed",
                "repo:close"), failed);

        // try-with-resources closes request scope even when the block throws.
        List<String> requestFailed = new ArrayList<>();
        boolean workFailed = false;
        try (RequestScope request =
                     new RequestScope("FAIL", requestFailed)) {
            request.assertActive();
            throw new IllegalStateException("Simulated processing error");
        } catch (IllegalStateException expected) {
            workFailed = true;
        }
        assertTrue(workFailed, "Processing error was not recorded");
        assertEvents(Arrays.asList(
                "request:FAIL:open",
                "request:FAIL:close"), requestFailed);

        System.out.println("PASS");
    }
}
```

Run:

```bash
javac LifecycleDemo.java LifecycleDemoTest.java
java LifecycleDemoTest
```

Expected output: `PASS`.

The test clearly verifies **lifecycle invariants**: ready only after graph creation completes; each request is cleaned up; application resources close in reverse order; a second `close()` does not double-close; use after close is rejected; failed startup rolls back; failing request blocks still trigger cleanup.

This is a **unit test of the lifecycle model**; it does not prove a real web server drains concurrent requests, a JDBC pool closes properly, or shutdown hooks always run. Those require integration tests, stress tests, or controlled testing in a real runtime environment.

## 6. Verifying While Serving: Avoiding Scope Bugs

In a server application, different components typically have different scopes:

```text
APPLICATION SCOPE
  DataSource / HTTP client / OrderService (if thread-safe)
       |
       +---- REQUEST A ---- RequestContext A, UnitOfWork A
       |
       +---- REQUEST B ---- RequestContext B, UnitOfWork B
       |
       +---- TASK T ------- TaskContext T, Job resources T
```

Three basic checks apply:

1. **Identity:** two requests must receive separate contexts if the contract says request-scoped; requests needing the same application client must receive the shared instance.
2. **No reference leaks:** long-lived application objects must not save a specific `RequestContext` or transaction across requests.
3. **Cleanup even on error:** per-request transactions, temporary files, or resources are cleaned up in `finally` or `try-with-resources`, even if business logic throws an exception.

**Bad example:**

```java
// Do not inject a concrete RequestContext into a singleton.
final class SharedService {
    private final RequestContext firstRequest;

    SharedService(RequestContext firstRequest) {
        this.firstRequest = firstRequest;
    }
}
```

If `SharedService` lives for the entire process, it can retain user data from the first request. For shared services, pass request data via method parameters or use a factory/provider accessing the active request scope. Simply changing a container annotation is not enough if code still holds the wrong reference.

**Session case:** a session may span multiple requests, yet it still requires expiration, invalidation, memory bounds, and concurrent-request handling. Mutable session state is not automatically thread-safe; an HTTP request context does not become session-scoped merely by being saved in a session field.

## 7. Verifying at Shutdown: Shutdown Order in Concurrent Applications

Real web or worker applications may have hundreds of requests/jobs in flight when receiving a stop signal. **Closing a pool immediately upon receiving the shutdown signal is unsafe** if active tasks still need that pool.

A generally sound sequence:

1. **Stop accepting new work:** remove the app from traffic-serving flow per deployment mechanism; stop scheduling new jobs and consuming new messages.
2. **Drain in-flight work:** wait for current requests/jobs to finish within a configured deadline; if exceeded, apply a cancellation, rollback, or durable retry policy.
3. **Close short-lived scopes:** ensure all open request/task contexts, transactions, and streams are cleaned up once their corresponding work finishes or is canceled.
4. **Close shared resources:** close clients, producers, connection pools, and executors in an order respecting dependency relationships.
5. **Record the outcome:** mark shutdown complete or clearly report cleanup failures needing attention.

```text
STOP SIGNAL
    |
    v
Stop accepting new work
    |
    v
Drain/cancel in-flight requests and jobs
    |
    v
Close remaining request/task scopes
    |
    v
Close application resources in dependency-safe order
    |
    v
STOPPED
```

Appropriate timeouts, wait durations, or cancellation mechanics cannot be guessed without knowing the server, queue, transactions, and reliability requirements. `AppRuntime` above has only a **single-threaded** `close()` method, not a graceful shutdown algorithm usable as-is in production.

### 7.1. What If `close()` Throws an Exception?

One resource may fail to close, yet remaining resources should still be given a chance to close. In the demo code, the loop keeps closing other resources and collects errors via `addSuppressed`. This avoids skipping repository cleanup simply because the sender threw while closing.

General rules:

- **Do not swallow operational errors:** log cleanup failures for observability or surface errors in the lifecycle management layer.
- **Do not stop cleanup prematurely:** if independent and safe, keep attempting to close remaining resources.
- **Do not double-close recklessly:** `close()` can be designed idempotently, yet not every library guarantees idempotence; respect each resource's contract.
- **Distinguish cleanup failures from business failures:** do not let cleanup errors mask the original cause; `try-with-resources` records cleanup errors as suppressed exceptions.

### 7.2. Do Not Rely Solely on Shutdown Hooks

Java supports `Runtime.addShutdownHook(...)` to coordinate cleanup in certain orderly JVM shutdown scenarios. However, shutdown hooks are not guaranteed to run when a process receives `kill -9`, loses power, or stops abruptly. Hook timing and execution guarantees also do not replace framework/server lifecycle management.

Thus, critical resources need proper cleanup, timeouts, crash recovery mechanisms, and operational observability. Do not rely on “the JVM will automatically call `close()`” when no explicit management code exists.

## 8. How Far Do DI Containers Support Lifecycle?

Once lifecycle is understood in plain Java, a DI container can automate:

- Building the graph from bindings/configurations and injecting dependencies.
- Managing scopes (such as singleton/application and request) according to framework capabilities.
- Invoking lifecycle callbacks or destroy hooks for certain container-owned beans.
- Reporting missing bindings, dependency cycles, or invalid configurations at appropriate times.

However, **not every container has the same scope and lifecycle semantics**. Specifically:

- An instance created manually by the application and registered in the container may **not** be owned by the container for closing.
- Prototype/transient objects may not be tracked by the container for automatic destroy callbacks.
- Request scope may exist only while handling a framework-managed request.
- Singletons are not automatically thread-safe; injecting a request-scoped instance into a singleton still requires a proxy/provider or proper design.
- Shutdown callbacks are not guaranteed to execute if the process terminates ungracefully.

Therefore, when moving from manual DI to a container, preserve **your ownership table, READY criteria, and lifecycle tests**. An application starting without exceptions is only part of verification.

## 9. Lifecycle Observation and Testing Checklist

You can use this checklist when designing or reviewing a DI module:

| Question | Suggested verification |
| --- | --- |
| Are mandatory dependencies fully injected before accepting work? | Test root initialization and verify fail-fast on missing config. |
| Does mid-startup failure clean up already-created resources? | Fake throws an exception while opening the second resource; verify close event on the first resource. |
| Are application resources created the expected number of times? | Count `open` calls and check identity across multiple requests. |
| Do request/task resources have independent scopes? | Run two requests/jobs and compare instances and event ordering. |
| Are short-lived resources cleaned up when business logic throws? | Test `try-with-resources`, `finally`, or framework callbacks. |
| Can new requests slip in once shutdown starts? | Test state transitions and entry-point rejection. |
| Do in-flight jobs finish/cancel per policy before pools close? | Integration/concurrency tests with tasks that can be blocked and released under control. |
| Are resources closed in the right order and right number of times? | Fake records `close`; test repeated shutdown calls if the API requires idempotence. |
| If one `close` fails, are remaining cleanups still attempted? | Fake intentionally throws on close; verify remaining dependencies are released. |
| When JVM/server stops abnormally, how does the app recover? | Test recovery, retries, idempotency, and out-of-process cleanup as required. |

**Prefer observing verifiable conditions** (`open/ready/serve/close` events, instance counts, scope states) rather than merely asserting an internal method was called. Tests should verify the lifecycle contract the real system must uphold.

## 10. Exercise: Designing Lifecycle for a Report Export Service

**Context:** an HTTP application receives report export requests using `ReportService`, `ReportRepository`, `ReportSender`, a database pool, and background workers. Some reports run immediately inside the request; others are queued.

Perform the following:

1. **Draw the object graph** and label resources belonging to application, request, and task scopes. Explain whether the database pool should be shared and whether transactions should be shared.
2. **Define startup phases:** reading config, creating pool, creating sender, wiring `ReportService`, opening the request listener. Indicate when READY can be advertised.
3. **Build startup-failure rollback:** suppose creating the pool succeeds while connecting the sender fails. Who closes the pool, and how is the root error cause preserved?
4. **Handle request failure:** describe where the unit of work opens and closes; verify `close()` happens even if `ReportService` throws an exception.
5. **Handle shutdown while sending reports:** propose a sequence to stop accepting work, drain/cancel remaining jobs, and close resources; state which data must be persisted durably to enable retries.
6. **Write at least three tests with fakes:** verify READY ordering, reverse-init closing order, and no serving after shutdown. Add a rollback test on startup failure.
7. **State limits of single-threaded tests:** what concurrency tests must be added to prove in-flight requests/jobs do not have their resources closed prematurely?

**Comparison hints:** a shared pool can belong to application scope if the implementation supports it; transactions usually belong to a request or task. Entry points accept work only after mandatory dependencies are ready. When startup fails, the composition root cleans up successfully created resources. On shutdown, stop accepting work and handle in-flight tasks before closing pools/clients. Fakes verify lifecycle ordering; integration and concurrency tests are necessary to confirm real behavior of the server, queue, pool, and adapters.

**Key point to remember:** Proper DI design encompasses **both the dependency graph and its lifecycle**. The composition root must clarify resource ownership, constructor injection builds objects with mandatory dependencies, and scope defines sharing boundaries. Verify through observable events across **startup, serving, and shutdown**, including error paths; only then delegate wiring and lifecycle automation to a DI container.

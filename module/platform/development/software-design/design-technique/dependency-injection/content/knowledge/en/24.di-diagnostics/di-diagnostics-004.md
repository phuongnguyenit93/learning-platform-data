# Scope Missing or Already Closed When the Object Is Used

A service may be successfully wired by **Dependency Injection (DI)** yet fail when handling a specific request. For example, a controller can use a dependency during an HTTP request, while a task run by an `ExecutorService` reports there is no request scope; or a job holds a reference to a session, yet an asynchronous callback runs only after the session has closed. In both cases, inspecting the constructor alone may reveal nothing wrong.

This is a very important category of bugs in **DI diagnostics**: **the scope does not exist at the time the dependency is retrieved**, or **the scope/resource already ended before the time of use**. They differ from missing bindings, circular dependencies, and internal business errors inside a service, even though error messages sometimes appear together.

This lesson belongs to the **DEPENDENCY_INJECTION / Inversion of Control (IoC)** module. We approach it using **constructor injection, composition root, scope, and lifecycle in plain Java**, then connect to how DI containers and frameworks may use providers, scoped proxies, request/job contexts, and lifecycle callbacks. The focus is on **pinpointing the exact boundaries of time, thread, and ownership**, rather than just adding annotations or changing scopes to silence exceptions.

After this lesson, you will be able to:

- Distinguish **no active scope**, **closed scope**, **unresolved dependency**, and **closed resource**.
- Trace the timeline of creating the consumer, obtaining the target, calling methods, and closing the scope to find the root cause.
- Explain why a **scoped proxy** or **provider** can be injected successfully yet fail at runtime.
- Diagnose request context loss when switching from an HTTP thread to an executor/background task.
- Distinguish **passing immutable data** from **extending the lifetime of a session/transaction/request context**.
- Write plain Java 17 reproducing both failures deterministically, then test handling them with snapshots and job-specific scopes.
- Evaluate appropriate fixes: passing parameters, creating valid scopes, transferring ownership, or coordinating task completion.

## 1. Scope Determines *When and Where* an Instance Is Valid

**Scope** is the boundary within which a dependency instance is created, looked up, and/or reused. **Lifecycle** describes the stages of creating, initializing, using, and destroying a resource. The two concepts are related but not identical.

| Scope | Example Objects | Boundary to Identify |
| --- | --- | --- |
| **Application/singleton** | Immutable configuration, properly designed shared clients | From runtime initialization until application shutdown |
| **Request** | Request context, data bound to an HTTP request | From when the framework activates the request until it ends |
| **Job/unit of work** | Operation context, tracked entities, per-job session | From opening the work until commit/discard/close |
| **Transaction** | Transaction manager object, enlisted connection/session | Within a transaction with clear start/end points |
| **Prototype/transient** | A collaborator needing fresh creation on resolve | Creation rules; disposal responsibility may belong to the caller |

Scope names and implementations vary by framework. In particular, **thread**, **request**, **transaction**, and **unit of work are not inherently the same thing**. One HTTP request may spawn multiple jobs; a job may run after the response has been returned; a thread pool may reuse one worker across many tasks.

Suppose `InvoiceService` is a singleton, while `CurrentRequest` is valid only during request A. If the service needs to read the tenant ID, a suitable design may pass a **data value from A** into the method, or use a scoped provider/proxy **only while request A remains active**.

A scoped dependency is not a permanent resource merely because the container knows its registration.

## 2. Classifying Four Failures with Similar Symptoms

When encountering "scope not active", "no context bound", "session closed", or "resource already closed", separate **obtaining the object** from **using the object**.

| Failure Category | What Happened | Typical Failure Moment | What to Check |
| --- | --- | --- | --- |
| **Scope missing/inactive** | Code tries to resolve a request/job-scoped target with no current scope | Provider `get()` or proxy method | Which thread/context activates the scope? |
| **Scope already closed** | Code still holds a context or target of a closed job/request | Method reading context after callback/job runs | Who closed the scope? Has the task finished? |
| **Resource inside scope closed** | Scope/owner closed session, connection, or stream before final user finished | Performing I/O, queries, lazy loads | Which owner holds the resource? Is a task still using it? |
| **Missing binding or miswiring** | Container has no idea what dependency to provide | Bootstrap/resolve | Are implementation, qualifier, and scope registered right? |

The fourth category is often misdiagnosed. **Missing a binding** differs from **having a request-scoped binding whose request scope is not yet activated**. With a scoped proxy, the constructor can receive a valid proxy even when the target is not ready; the error surfaces only when **the proxy tries to find the actual target**.

### Two Independent Axes: Context Reachability and Liveness

You can frame this around two questions:

1. Is executing code **inside an active scope** that can be accessed?
2. Is the **needed object/resource** still alive?

| Current Context | Resource Alive | Possible Outcome |
| --- | --- | --- |
| Appropriate scope exists | Yes | Likely usable, assuming other contracts hold |
| No appropriate scope exists | Yes | Scoped lookup may fail: no current scope |
| Holds reference to old scope | No | May report closed/detached/expired even though reference is non-`null` |
| No scope | No | May hit either failure depending on which execution path triggers first |

**A Java reference still existing on the heap does not mean the object still belongs to a valid scope.** Avoid using `!= null` as proof that a request/session is still permitted for use.

## 3. Why Does Constructor Injection Succeed Yet Runtime Fails?

With manual DI:

~~~java
ReportService report = new ReportService(repository, requestContext);
~~~

If the constructor receives an **actual request-scoped target**, we must verify whether `requestContext` remains valid throughout `report`'s entire lifetime. However, a framework may inject a **proxy** instead of the target.

~~~mermaid
flowchart LR
    Root["Container bootstrap"] --> Service["Singleton ReportService"]
    Service --> Proxy["RequestContext proxy"]
    Proxy -->|"on each call"| Resolver["Scope resolver"]
    Resolver -->|"request A active"| TargetA["Target A"]
    Resolver -->|"no active scope"| Error["Scope error"]
~~~

A **proxy** is an intermediary object that can hold a stable reference; the **target** behind it is resolved by scope at call time. Therefore:

- Bootstrap can construct the service and proxy before any HTTP request exists.
- When the service calls the proxy inside a valid request, the target is resolved.
- When the service calls the proxy in a background thread with no request scope, lookup can fail.
- Comparing two proxies with `==` does not prove the underlying target is the same instance.
- If code extracts the **real target** from request A and stores it in a singleton, request B may accidentally use stale state even when request B is active.

Similarly, `Provider<RequestContext>` or `Supplier<RequestContext>` can be injected successfully while `get()` has not yet been called. When `get()` runs outside the scope, the error occurs then. **A provider does not create a scope itself**, nor does it guarantee each `get()` creates a new object.

### When Does the Container Detect the Error?

This depends on the container, scope, and injection style. Directly injecting a short-lived dependency into a singleton may be rejected at startup, or resolved once and retained. Injecting a scoped proxy/provider may defer lookup until the first call. Hence, "the application started successfully" is **not enough** to conclude every scoped dependency can be used on every execution path.

## 4. Scenario A: No Request Scope in a Background Task

Suppose a controller handles request A and offloads report generation to an executor:

~~~java
// Conceptual code, not a standalone program.
final class ReportController {
    private final ReportService reports;
    private final Executor executor;

    ReportController(ReportService reports, Executor executor) {
        this.reports = reports;
        this.executor = executor;
    }

    void requestReport() {
        executor.execute(reports::generate);
    }
}
~~~

If `reports.generate()` reads `CurrentRequest` through a request-scoped proxy, the call on the worker may not see the HTTP thread's request scope.

~~~mermaid
sequenceDiagram
    participant H as HTTP thread
    participant C as Controller
    participant Q as Executor queue
    participant W as Worker thread
    participant P as Scoped proxy
    H->>C: Handle request A (scope active)
    C->>Q: enqueue generate()
    C-->>H: Return response
    Note over H: Request A ends
    Q->>W: Run generate()
    W->>P: Get CurrentRequest
    P-->>W: No request scope in worker
~~~

**Two distinct causes can coexist:**

1. **Context is not propagated:** even if the HTTP request has not finished, the worker may have no request scope bound to it.
2. **Scope already ended:** when the worker starts, the request may already be finished and resources closed.

Merely placing a `ThreadLocal` on the HTTP thread does not guarantee another worker sees it. `InheritableThreadLocal` is also not a general solution for thread pools: workers may be pre-created, reused across many requests, and easily carry stale data.

### Easy-to-Spot Signs

- Calling `reports.generate()` synchronously in the controller succeeds.
- Switching to `@Async`, `CompletableFuture`, or `ExecutorService` triggers a scope error.
- The error only happens in callbacks, schedulers, listeners, or jobs running outside an HTTP request.
- Single-threaded tests may pass because they accidentally run immediately within the current scope; real executor tests fail.

## 5. Scenario B: Scope Already Closed Before the Task Uses the Dependency

Even without thread-bound scoping, failure still happens if a task captures a context that is closed too early:

~~~java
// Illustrating failure ordering; WorkUnit and process are hypothetical types.
CompletableFuture<Void> work;
try (WorkUnit unit = openUnit()) {
    work = CompletableFuture.runAsync(
            () -> process(unit), executor);
}
// try-with-resources has already closed unit here.
work.join(); // The task may not have finished when unit closed.
~~~

**The bug lies in ownership and lifecycle ordering.** The `unit` object is still captured by reference in the lambda, yet `unit.close()` has executed. If the task keeps using a repository/session inside the unit, it may encounter "closed", "detached", "session unavailable", or another business error.

~~~mermaid
flowchart TD
    Open["Create unit A"] --> Submit["Submit task using unit A"]
    Submit --> Close["Owner closes unit A"]
    Close --> Run["Task runs or continues"]
    Run --> Fail["Uses already-closed context"]
~~~

This differs from an inactive scope: the task **holds a direct reference to `unit`**, yet it has expired. Being "able to pass an object to another thread" does not guarantee `unit` can be used after `close()` or is thread-safe.

### Do Not "Fix" by Removing `close()`

Removing `close()` may make the exception disappear in the short term, while leaking connections, sessions, file descriptors, memory, or stale data. The right approach is to **tie the resource lifetime to the lifetime of the work that owns it** or **avoid carrying the resource across the async boundary**.

One option is letting the worker create and close **its own job unit**:

~~~java
// Pseudocode expressing ownership, not standalone Java.
CompletableFuture<Result> future = CompletableFuture.supplyAsync(
    () -> {
        try (WorkUnit unit = unitFactory.open()) {
            Result result = process(unit, command);
            unit.commit();
            return result;
        }
    },
    executor
);
~~~

This works only if each job truly owns an independent unit and the factory is configured with the right scope. **Transactions, auth contexts, and request data are not automatically copied to the new unit.** The worker must receive authorized data and enforce permission checks at the appropriate boundary.

## 6. Diagnosing via Timeline Rather Than Only Reading the Stack Trace

When encountering a scope error, first construct a timeline:

~~~text
T0  Application starts, container creates singletons + scoped proxies
T1  HTTP request A begins, request scope is activated
T2  Service A calls provider/proxy successfully inside request A
T3  Controller enqueues an asynchronous task
T4  HTTP request A finishes, framework closes request scope
T5  Worker executes the task and calls provider/proxy
T6  Scope is inactive, or old target is already closed -> exception
~~~

Find **T5** and compare it with T1/T4, rather than only asking "was the bean injected?". The four key milestones are: **creation**, **target lookup**, **usage**, **closing**.

A quick diagnostic checklist:

1. **Which dependency failed?** Identify the interface/bean, not just the class throwing the exception.
2. **At what moment did it fail?** Constructor, `provider.get()`, proxy method, I/O, or cleanup?
3. **What is the dependency's scope?** Singleton, request, session, transaction, job, or custom?
4. **How long does the consumer live?** Does a singleton store a request target in a field?
5. **Which thread/context runs the call?** HTTP thread, pool worker, scheduler, event listener, callback?
6. **Who opens the scope?** Request dispatcher, job coordinator, test fixture, or manual code?
7. **Who closes the scope and when?** HTTP response, `try-with-resources`, transaction completion, cancellation?
8. **Is there an async boundary?** `CompletableFuture`, reactive callback, executor, message handler?
9. **Is the object in use a proxy or a target?** Does the proxy re-resolve the current target, or was an old target captured?
10. **Can it be reproduced with deterministic scheduling?** Force the task to run after the scope closes to expose the bug clearly.

### Useful Event Table Template During Investigation

| Time | Thread/Entry Point | Event | Scope/Target |
| --- | --- | --- | --- |
| T1 | HTTP-12 | Request A starts | A active |
| T2 | HTTP-12 | Call service through proxy | Resolve target A |
| T3 | HTTP-12 | Enqueue job J | Job not yet running |
| T4 | HTTP-12 | Response completes | A closed |
| T5 | pool-3 | Job J calls scoped provider | No A in worker |
| T6 | pool-3 | Error raised | Missing scope |

Operational logs should use **log-safe** correlation IDs/job IDs, never logging tokens, passwords, or sensitive data. If an error message prints a proxy class name, trace back to the **bean/contract being resolved** and its real scope, avoiding fixes aimed solely at the proxy layer.

## 7. The Right Fix Depends on Business Needs

There is no single annotation fix for every situation.

| Actual Need | Preferred Approach | Warning |
| --- | --- | --- |
| Worker only needs tenant ID, report ID, locale | Pass a **minimal immutable snapshot** in a job command | Do not carry stale tokens or privileges into jobs outside security policy |
| Worker needs a repository/session to save results | Worker creates its **own unit of work**, with commit/close | Define transaction and ownership in the worker |
| Task must finish while HTTP request is alive | Coordinate completion before ending scope, if appropriate | Blocking may not fit performance requirements |
| Singleton consumer uses request data during synchronous call | Pass request data via parameters, or scoped provider/proxy within boundary | Never cache request targets in a singleton |
| Framework supports context propagation | Use official wrapper/executor per framework docs | Propagation **does not extend** an already-closed request/resource |
| Test directly calls a bean needing request scope | Activate the scope in an appropriate fixture/harness | Do not change the bean to singleton just to pass tests |
| Shared resource closed when one request ends | Move `close()` to application-scope owner | Do not let a consumer close resources it does not own |
| Callback runs outside transaction | Open transaction at actual business boundary | A transaction is not a request scope and does not fix all scope bugs |

**Two key principles:**

- **Passing data ≠ passing scope.** Capturing an immutable `record JobCommand(...)` may be right for deferred work, but does not mean the worker may reuse old sessions/transactions/auth contexts.
- **Propagating context ≠ extending lifecycle.** A wrapper can let a task see the current context per framework mechanics; if the context has expired, the wrapper cannot "resurrect" the resource.

## 8. Java 17 Practice: Reproducing "No Scope" and "Closed" Errors

We will write a **plain Java 17** program with no Spring/Jakarta DI, database, or HTTP server. The goal is to observe two distinct failure paths:

1. **No active scope:** the service receives a `Supplier<JobData>` acting like a provider/scoped resolver. A task is enqueued **inside a scope** yet runs **outside the scope**, so the provider cannot find a current context.
2. **Scope closed:** a task holds a direct reference to `JobScope`, but the owner closes it before the task executes.

Then we fix it using an **immutable snapshot** holding only the data the task needs. Snapshots are safe in the example because they carry only test identifiers, holding no session or credentials.

### Component Design

~~~mermaid
flowchart TD
    Root["Composition root / Main"] --> Scope["JobScope (AutoCloseable)"]
    Root --> Queue["QueuedExecutor"]
    Root --> Resolver["ScopedReportGenerator"]
    Resolver --> Provider["Supplier<JobData>"]
    Provider --> Current["CurrentJob: lookup current scope"]
    Queue --> Unsafe["Task calls ScopedReportGenerator late"]
    Queue --> Safe["Task receives JobData snapshot"]
    Scope -.->|"close before another task runs"| Expired["Closed scope"]
~~~

`CurrentJob` uses `ThreadLocal` **solely to simulate a thread-bound scope context**. This is **not a Service Locator recommended for production business code**: the injected provider is concretely typed, whereas request data in a real app should be passed explicitly or managed by the framework under proper contracts.

`QueuedExecutor` simply queues tasks and runs them in controlled order. It **spawns no new threads**. Thus, tests control the exact timing of losing context/closing scope without scheduler nondeterminism; a later section adds a real thread pool.

Save the following into `Main.java`:

~~~java
import java.util.ArrayDeque;
import java.util.Objects;
import java.util.Queue;
import java.util.concurrent.Executor;
import java.util.function.Supplier;

// Snapshot chỉ chứa dữ liệu cần thiết của một job.
record JobData(String jobId, String tenantId) {
    JobData {
        if (jobId == null || jobId.isBlank()) {
            throw new IllegalArgumentException("Invalid job id");
        }
        if (tenantId == null || tenantId.isBlank()) {
            throw new IllegalArgumentException("Invalid tenant id");
        }
    }
}

// Scope có lifecycle rõ. Trong ví dụ chỉ sử dụng tuần tự.
final class JobScope implements AutoCloseable {
    private final JobData data;
    private boolean closed;

    JobScope(JobData data) {
        this.data = Objects.requireNonNull(data, "data");
    }

    JobData data() {
        if (closed) {
            throw new IllegalStateException("Job scope is closed");
        }
        return data;
    }

    @Override
    public void close() {
        closed = true;
    }
}

// Mô phỏng cơ chế ràng buộc scope vào thread hiện tại.
final class CurrentJob {
    private static final ThreadLocal<JobScope> CURRENT =
            new ThreadLocal<>();

    private CurrentJob() {}

    static JobData data() {
        JobScope scope = CURRENT.get();
        if (scope == null) {
            throw new IllegalStateException("No active job scope");
        }
        return scope.data(); // Cũng kiểm tra scope còn mở.
    }

    static <T> T within(JobScope scope, Supplier<T> action) {
        Objects.requireNonNull(scope, "scope");
        Objects.requireNonNull(action, "action");
        scope.data(); // Từ chối scope đã đóng trước khi bind.

        JobScope previous = CURRENT.get();
        CURRENT.set(scope);
        try {
            return action.get();
        } finally {
            if (previous == null) {
                CURRENT.remove();
            } else {
                CURRENT.set(previous);
            }
        }
    }
}

// Executor thử nghiệm: cho phép task chạy sau khi scope kết thúc.
final class QueuedExecutor implements Executor {
    private final Queue<Runnable> tasks = new ArrayDeque<>();

    @Override
    public void execute(Runnable command) {
        tasks.add(Objects.requireNonNull(command, "command"));
    }

    void runAll() {
        while (!tasks.isEmpty()) {
            tasks.remove().run();
        }
    }
}

// Service giữ provider, không giữ một JobScope cụ thể.
final class ScopedReportGenerator {
    private final Supplier<JobData> currentJob;

    ScopedReportGenerator(Supplier<JobData> currentJob) {
        this.currentJob =
                Objects.requireNonNull(currentJob, "currentJob");
    }

    String generate() {
        JobData data = Objects.requireNonNull(
                currentJob.get(), "currentJob.get()");
        return "report(" + data.jobId()
                + "," + data.tenantId() + ")";
    }
}

// Service dùng giá trị request/job được truyền rõ.
final class SnapshotReportGenerator {
    String generate(JobData data) {
        Objects.requireNonNull(data, "data");
        return "report(" + data.jobId()
                + "," + data.tenantId() + ")";
    }
}

public class Main {
    public static void main(String[] args) {
        QueuedExecutor queue = new QueuedExecutor();
        ScopedReportGenerator scoped =
                new ScopedReportGenerator(CurrentJob::data);
        SnapshotReportGenerator snapshotGenerator =
                new SnapshotReportGenerator();

        try (JobScope scope = new JobScope(
                new JobData("JOB-1", "TENANT-A"))) {
            // Trong scope: provider resolve được JobData.
            String inside = CurrentJob.within(
                    scope, scoped::generate);
            System.out.println("Within: " + inside);

            // Chỉ enqueue trong scope. Task chạy sau khi
            // ThreadLocal binding đã được dọn.
            CurrentJob.within(scope, () -> {
                queue.execute(() -> {
                    try {
                        scoped.generate();
                    } catch (IllegalStateException expected) {
                        System.out.println(
                                "No scope: " + expected.getMessage());
                    }
                });
                return null;
            });
            queue.runAll();

            // Snapshot được lấy khi scope còn hợp lệ.
            JobData snapshot = CurrentJob.within(
                    scope, CurrentJob::data);
            queue.execute(() -> System.out.println(
                    "Snapshot: " + snapshotGenerator.generate(snapshot)));
            queue.runAll();
        }

        // Đường lỗi khác: có reference nhưng scope đã đóng.
        JobScope expired = new JobScope(
                new JobData("JOB-2", "TENANT-B"));
        queue.execute(() -> {
            try {
                expired.data();
            } catch (IllegalStateException expected) {
                System.out.println(
                        "Expired: " + expected.getMessage());
            }
        });
        expired.close(); // Owner đóng trước khi task được chạy.
        queue.runAll();
    }
}
~~~

Compile and run:

~~~bash
javac Main.java
java Main
~~~

Expected output:

~~~text
Within: report(JOB-1,TENANT-A)
No scope: No active job scope
Snapshot: report(JOB-1,TENANT-A)
Expired: Job scope is closed
~~~

### Explaining Each Output Line

**`Within`:** code executes inside `CurrentJob.within(...)`. The provider `CurrentJob::data` finds the current `JobScope`, so it returns `JobData`.

**`No scope`:** enqueuing happened while the scope was active, but `QueuedExecutor.runAll()` runs only **after `within` has restored/removed the ThreadLocal binding**. The provider sees no active scope, even though the `scope` object in the `try` block has not yet closed at this moment.

**`Snapshot`:** we extract `JobData`, an immutable record, before invoking the task. It needs no ThreadLocal lookup when used; in the example, the job only needs IDs to format a report string.

**`Expired`:** the task holds a direct reference to `JobScope`. The owner called `close()` before the task reads `data()`. The error occurs **because the lifecycle ended**, not because a binding is missing in a registry.

**Important limitation:** `JobScope` in the example **is not designed for concurrent access from multiple threads**; the `closed` field has no synchronization. We use it purely sequentially to demonstrate time boundaries. If a production job context must be shared across threads, dedicated thread-safety, ownership, and close-coordination mechanisms are required. `QueuedExecutor` is also not a real multithreaded executor.

## 9. Controlled Tests and Real Executor Tests

Place the file `ScopeDiagnosticsTest.java` in the same directory as `Main.java`.

The test suite verifies five groups of behaviors:

1. Provider works inside scope, rejects lookup outside scope.
2. Enqueuing inside scope does not mean the task has scope when running later.
3. A closed scope rejects reads even if a reference remains.
4. An immutable snapshot detached from the scope remains usable after `close()` **under the example's contract**.
5. A real worker thread in `ExecutorService` does not automatically inherit the calling thread's `ThreadLocal`, and cleans up properly.

~~~java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public class ScopeDiagnosticsTest {
    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    private static void expectNoScope(Runnable action) {
        try {
            action.run();
            throw new AssertionError("Expected missing scope");
        } catch (IllegalStateException expected) {
            check("No active job scope".equals(expected.getMessage()),
                    "Unexpected missing-scope message");
        }
    }

    private static void expectClosed(Runnable action) {
        try {
            action.run();
            throw new AssertionError("Expected closed scope");
        } catch (IllegalStateException expected) {
            check("Job scope is closed".equals(expected.getMessage()),
                    "Unexpected closed-scope message");
        }
    }

    private static void testLookupAndExpiry() {
        ScopedReportGenerator scoped =
                new ScopedReportGenerator(CurrentJob::data);

        expectNoScope(scoped::generate);

        JobData snapshot;
        QueuedExecutor queue = new QueuedExecutor();
        final String[] delayedFailure = {null};

        try (JobScope job = new JobScope(
                new JobData("TEST-A", "TENANT-A"))) {
            String inside = CurrentJob.within(job, scoped::generate);
            check("report(TEST-A,TENANT-A)".equals(inside),
                    "Provider must resolve inside active scope");

            snapshot = CurrentJob.within(job, CurrentJob::data);

            CurrentJob.within(job, () -> {
                queue.execute(() -> {
                    try {
                        scoped.generate();
                    } catch (IllegalStateException expected) {
                        delayedFailure[0] = expected.getMessage();
                    }
                });
                return null;
            });

            // Scope object vẫn mở nhưng không còn bound vào thread.
            queue.runAll();
            check("No active job scope".equals(delayedFailure[0]),
                    "Delayed task must not inherit thread binding");
        }

        // Scope đã đóng, snapshot dữ liệu vẫn có thể dùng trong ví dụ.
        String output = new SnapshotReportGenerator().generate(snapshot);
        check("report(TEST-A,TENANT-A)".equals(output),
                "Immutable job snapshot should remain usable");

        JobScope expired = new JobScope(
                new JobData("TEST-B", "TENANT-B"));
        expired.close();
        expectClosed(expired::data);
        expectClosed(() -> CurrentJob.within(
                expired, CurrentJob::data));

        expectNoScope(CurrentJob::data);
    }

    private static void testNestedScopeAndCleanup() {
        try (JobScope outer = new JobScope(
                    new JobData("OUTER", "TENANT-1"));
             JobScope inner = new JobScope(
                    new JobData("INNER", "TENANT-2"))) {
            String restored = CurrentJob.within(outer, () -> {
                check("OUTER".equals(CurrentJob.data().jobId()),
                        "Outer scope must be active");

                String innerId = CurrentJob.within(
                        inner, () -> CurrentJob.data().jobId());
                check("INNER".equals(innerId),
                        "Nested scope must see inner job");
                return CurrentJob.data().jobId();
            });

            check("OUTER".equals(restored),
                    "Nested scope must restore outer binding");
        }
        expectNoScope(CurrentJob::data);

        try (JobScope failed = new JobScope(
                new JobData("FAIL", "TENANT-3"))) {
            boolean observed = false;
            try {
                CurrentJob.within(failed, () -> {
                    throw new IllegalArgumentException("Task failed");
                });
            } catch (IllegalArgumentException expected) {
                observed = true;
            }
            check(observed, "Exception from action must propagate");
        }
        expectNoScope(CurrentJob::data);
    }

    private static void testRealExecutorDoesNotInheritScope()
            throws Exception {
        ExecutorService pool = Executors.newSingleThreadExecutor();
        ScopedReportGenerator scoped =
                new ScopedReportGenerator(CurrentJob::data);

        try {
            try (JobScope job = new JobScope(
                    new JobData("REAL", "TENANT-REAL"))) {
                Future<String> task = CurrentJob.within(job,
                        () -> pool.submit(scoped::generate));

                boolean failedWithoutScope = false;
                try {
                    task.get(5, TimeUnit.SECONDS);
                } catch (ExecutionException expected) {
                    failedWithoutScope =
                            expected.getCause()
                                    instanceof IllegalStateException;
                }
                check(failedWithoutScope,
                        "Worker must not silently inherit caller scope");
            }
        } finally {
            pool.shutdownNow();
            check(pool.awaitTermination(5, TimeUnit.SECONDS),
                    "Executor must terminate");
        }
    }

    public static void main(String[] args) throws Exception {
        testLookupAndExpiry();
        testNestedScopeAndCleanup();
        testRealExecutorDoesNotInheritScope();
        System.out.println("PASS");
    }
}
~~~

Run:

~~~bash
javac Main.java ScopeDiagnosticsTest.java
java ScopeDiagnosticsTest
~~~

Expected output line: `PASS`.

The test uses `QueuedExecutor` to reproduce *time* boundaries deterministically, and uses a real `ExecutorService` to check *thread context*. It does not pretend that a plain Java test can verify Spring's request scope or an ORM's transaction/persistence context. Those behaviors require **integration tests on the real container**.

### When Tests Produce Unexpected Results

- **The "No scope" test does not fail:** check whether the callback is executing immediately inside `CurrentJob.within(...)`. Enqueuing is not running.
- **Task uses stale context after request:** check whether code captured a target or leftover `ThreadLocal` instead of resolving per current request.
- **Pool test fails to reproduce the error:** check whether the executor runs tasks on the calling thread (direct executor); `newSingleThreadExecutor()` creates an independent worker.
- **Test hangs:** use `Future.get(timeout, unit)`, guarantee pool shutdown in `finally`, and avoid deadlocking by waiting on a task on the sole thread executing that task.

## 10. How to Transition from Request-Scoped Context to an Independent Job

A background task is usually **no longer an extension of the HTTP request**. It may need a job ID, tenant ID, inputs, and its own unit of work. Instead of passing an entire `HttpServletRequest`, persistence session, or request-scoped bean to a worker, convert it into an **immutable job command** containing only the minimal data permitted across the boundary.

~~~java
// Design illustration. Repository, transaction, and command
// are defined by the actual application.
record ExportCommand(String jobId, String tenantId, String documentId) {}

final class ExportJobHandler {
    private final ExportRepositoryFactory repositories;

    ExportJobHandler(ExportRepositoryFactory repositories) {
        this.repositories = repositories;
    }

    void handle(ExportCommand command) {
        try (ExportRepositoryUnit unit =
                repositories.openFor(command.tenantId())) {
            unit.export(command.documentId());
            unit.commit();
        }
    }
}
~~~

The code above is **design code**, not standalone compilable because `ExportRepositoryFactory` and `ExportRepositoryUnit` are not defined. Key points:

- The constructor-injected factory has a **clear contract for creating a unit for the job**.
- The worker **owns and closes the unit** upon completion or failure.
- `tenantId` in the command is identifying data, **not a substitute for authentication/authorization**. The worker must rely on an appropriate permission model at its boundary.
- Do not pass a mutable repository/session belonging to the HTTP request into the job.
- When retries exist, consider transactions, idempotency, and duplicate handling; DI does not provide those guarantees automatically.

### Do Not Simply Change Scope to Singleton

If a request scope error occurs because code runs inside a job, changing `RequestContext` to singleton may make the lookup error vanish while **leaking data across jobs**. That is a very dangerous symptom-masking fix: multiple users may now share a mutable object that should have belonged strictly to each request.

Also avoid creating a **global fake request** or setting a context via `ThreadLocal` and forgetting `remove()`. Thread pools reuse workers; the next task could read the tenant or user of the previous task.

## 11. When Context Must Be Propagated Across Async Boundaries

Some frameworks provide **context propagation** mechanisms: executor wrappers, managed tasks, context snapshots, request/security context strategies, or per-job scope activation. These help when code needs framework-specific policies, yet you must distinguish:

- **Propagation:** transferring a value or contextual link to another execution site.
- **Activation:** creating/marking an active scope on the current thread/context.
- **Lifetime extension:** keeping a resource alive long enough for the task to use it.
- **Ownership/cleanup:** who closes, rolls back, or disposes of resources once no longer used.

These four things **do not automatically happen together**. A wrapper that copies only a correlation ID cannot reopen a committed transaction. A wrapper propagating a security context does not mean the worker may keep using a database connection from an already-ended request.

When using `ThreadLocal` manually, every binding must be **cleaned/restored in `try/finally`**, even if the callback throws an exception. With nested scopes, restore the outer scope value rather than blindly clearing. In the `CurrentJob.within` example, we do this explicitly.

**Avoid propagating unnecessary sensitive data:** old tokens, sessions, or principals may expire or have permissions revoked before the job executes. The authorization model for background jobs should be designed specifically, not blindly inherited from an ended request.

## 12. When the DI Framework Reports Errors: Read the Right Cause Layer

Specific messages vary by framework and version. For example:

| Symptom Pattern | Interpretation to Check | Do Not Jump to Conclusions |
| --- | --- | --- |
| "Scope … is not active for the current thread" | Binding/scoped target exists, but current scope is not activated | Bean is unregistered or DI is completely broken |
| "No thread-bound request" or similar | Code tries to use request context on an unbound thread | Just adding `@Async`/proxy will automatically create a request |
| "Session is closed" / "EntityManager is closed" | Persistence resource may have closed before use | Certainly missing request scope |
| "Could not initialize proxy — no Session" or lazy load error | Entity/proxy needs a session that is no longer valid | Just turn all entities into singletons |
| "Bean not found" / "No qualifying bean" | May be missing binding/qualifier | Same as active-scope error without checking |
| "Cannot obtain target object" | Proxy/provider cannot obtain target in context | Every proxy is broken or target was destroyed |

With Spring, request scope can be declared via `@RequestScope` or equivalent config, while `ObjectProvider<T>` can defer resolution; with CDI, there are contextual instances and active contexts. **Exception names, messages, and failure moments vary** by container, proxy mode, and configuration, so examine the *root cause* alongside the actual timeline.

### Distinguishing Framework Scopes from ORM Resources

An active HTTP request scope **does not prove** a database transaction is still active. Conversely, a transaction or session can be managed inside a job with no HTTP request. **Open Session in View** and mechanisms keeping sessions open longer carry their own trade-offs; do not enable them merely to mask a service using entities outside valid boundaries.

## 13. Integration Testing Along the Real Path

When using a real framework, beyond plain Java unit tests, you should have tests exercising **the actual entry point and actual scope boundaries**:

| Scenario to Test | Test Setup | Expectation |
| --- | --- | --- |
| Call scoped service in HTTP request | Valid request test harness/container | Resolves right target for request |
| Call from scheduler without request | Background worker without faking HTTP scope | Detects missing scope or uses job-specific context design |
| Two independent requests | Two separate request scopes | No mixing of A and B instances/state |
| Task runs after response | Executor deliberately allowed to run slowly | Does not use resources of ended request |
| One job with two steps | Shared work scope created at job boundary | Same context within job if contract requires |
| Two separate jobs | Two independent work scopes | No unintended sharing of mutable state |
| Mid-execution cancel/timeout | Coordinate cancellation and cleanup | No continued use of closed resources |
| App shutdown with active tasks | Stop intake, quiesce/await, close in order | Do not close datasource/executor before tasks finish needing them |

To reproduce scheduling races, prefer **controlled executors, latches, or barriers with timeouts** over `Thread.sleep(...)`. Stress tests can supplement but do not replace a deterministic counterexample.

In particular, **a passing synchronous controller test is not proof that an asynchronous job will pass**. Both the path through the scoped proxy/provider and the path where a worker receives a separate command must be tested.

## 14. Fixes That Make Bugs Harder to Detect

| "Quick Fix" | Why Is It Dangerous? | Replace With |
| --- | --- | --- |
| Change request-scoped bean to singleton | Request data can be retained and shared across users | Separate snapshot/parameter from singleton; keep right scope |
| Put context into a static variable | Hides dependencies, leaks data across jobs/tests | Constructor DI, explicit parameters, composition root |
| Use `ThreadLocal` without cleanup | Worker reuses stale context | `try/finally`, restore outer scope, or pass data |
| Capture `EntityManager`/session into future | Session may close before future runs | Each job opens its own unit/session or coordinates lifetime properly |
| Remove `close()` or keep requests forever | Resource leaks, stale data, hard shutdown | Design exact owner and closing time |
| Catch and ignore scope exceptions | Lost functionality, can hide tenant/security bugs | Fail clearly, fix boundary, add tests |
| Call `provider.get()` in constructor to "fail fast" | Scoped dependency may lack scope during bootstrap | Resolve at valid boundary; use dedicated config validation |
| Run worker under a fake HTTP request | Ties job to a lifecycle that does not belong to it | Job command + job-owned scope/resources |
| Check only `!= null` before calling object | Object may be expired despite remaining reference | Check lifecycle/ownership, do not reuse after close |
| Use proxy to "extend" target lifetime | Proxy only selects/delegates target; does not revive old scope | Create new target in valid scope or use snapshot |

A warning sign is **fixing bugs by extending the lifetime of everything**. Keeping connections, transactions, request objects, and user data alive longer than necessary can increase memory leaks, data locks, and security risks.

## 15. Practical Diagnostic Workflow in Order

When receiving a scope error report, process it in this order:

1. **Record the exception and root cause.** Identify whether the failing operation is resolve, proxy call, session query, or close.
2. **Identify the entry point.** HTTP handler, scheduler, message listener, CLI command, test, or async callback?
3. **Build the timeline.** Mark scope start, dependency retrieval/capture, enqueue, response/commit, task run, and close.
4. **Draw the dependency graph.** Distinguish consumer, proxy, provider, and target; locate where direct references are held.
5. **Annotate lifetimes on each edge.** Does a singleton hold a request target? Does a job use another request's session?
6. **Cross-check thread/context.** On which thread is the scope active; where does the task run; who propagates context?
7. **Verify ownership.** Who has authority to close the resource; is a task still using it during close?
8. **Pick a fix with business meaning.** Pass an immutable command, open a job-owned unit, coordinate completion, or use official scope activation.
9. **Reproduce with deterministic tests.** Force the task to run **outside scope** or **after close**; verify exact failure and post-fix behavior.
10. **Test on a real DI container.** Verify scope/proxy/lifecycle config, transactions, and thread propagation with real entry points.
11. **Test failure paths.** Timeouts, cancellation, exceptions in callbacks, retries, and shutdown.
12. **Monitor with safe metadata.** Job ID/request ID and lifecycle events; avoid logging credentials, tokens, or sensitive data.

### Self-Check Questions

**Scenario A:** A singleton successfully injects `RequestContext` via a scoped proxy at startup. When a background job calls the proxy, the framework reports request scope is inactive. Is there a contradiction?

**No.** Creating the proxy and finding the target happen at two different times. A background job does not automatically have a request scope for the proxy to resolve a target.

**Scenario B:** A `CompletableFuture` captures `WorkUnit` inside a request, then runs after `try-with-resources` closes the unit. Will adding `volatile` to the `closed` field make the unit valid again?

**No.** `volatile` concerns state visibility, not extending lifecycle. You must change ownership/timeline or avoid crossing the async boundary with the unit.

**Scenario C:** A task only needs `reportId` and `tenantId` to schedule a job. Should the whole `HttpServletRequest` or database session be passed to the executor?

**Usually not.** Capture a minimal immutable command, apply dedicated authentication/authorization policies at the worker, and open job-owned resources when needed.

**Scenario D:** A wrapper automatically propagates MDC/correlation ID to the worker. Does that guarantee the HTTP request's database transaction is also propagated and still open?

**No.** Context propagation, scope activation, and transaction lifetime are separate mechanisms and cannot be inferred from propagating an ID.

**Scenario E:** Tests calling the service in a request pass, while calling from a scheduler fails. Should the scheduler test be disabled?

**No.** The scheduler is a different entry point with a different lifecycle. The test is exposing a call path requiring job-specific design or a valid scope.

**Scenario F:** `JobScope` has closed yet a Java variable still points to it. If calling a data-reading method raises no error, can we conclude it is safe to use?

**No.** A few methods skipping state checks does not mean all post-close behavior is permitted. The lifecycle contract must be explicit; best to avoid passing managed objects outside their owning scope.

**Scenario G:** Should we "solve" missing request scope by enabling a dummy scope on every thread pool worker?

**Not as a default solution.** Workers need their own work boundaries and ownership, not a global fake HTTP request. Attaching the wrong context easily mixes data and makes cleanup hard to control.

## Key Takeaways

**Missing scope** means no valid context exists at resolution time; **closed scope** means a reference or resource is used after its lifecycle ends. Both can happen even when constructor injection and bootstrap succeed, especially with scoped proxies, providers, and asynchronous tasks. Diagnose via a **create–resolve–use–close timeline**, distinguish proxy from target, and align scopes to exact **requests/jobs/units of work**. In plain Java, easily testable fixes are usually **passing immutable data via parameters** or **having the job create and close its own unit**; a DI container only automates part of supplying and managing dependencies, and cannot fix flawed ownership or async boundaries.

# Dependency Lifecycle When Work Continues After a Request Ends

In the **Concurrency and Asynchrony** chapter of the **Dependency Injection** module, a subtle bug arises when a task is launched during an HTTP request yet **continues running after the request ends**. The code may look valid because all dependencies were passed via constructor, yet a dependency that **lives only for the request** is no longer valid when the background task uses it.

For example: a request receives a car rental booking, the application offloads saving/auditing to an `ExecutorService`, and returns the response. The task later accesses `RequestContext`, a transaction, an entity manager, or a stream belonging to the request that the framework has already closed. The outcome can be a "session closed" error, missing security context, wrong-request data, or a failure occurring too late to report to the client.

**Dependency Injection (DI)** and **Inversion of Control (IoC)** clarify *who provides dependencies*; **scope, ownership, and lifecycle** answer *how long a dependency remains usable*. **Constructor injection** does not extend a session's lifetime merely because a service holds it in a `final` field. The **composition root** or runtime must organize long-lived resources, while each task must manage the short-lived resources it opens.

After this lesson, you will be able to:

- Distinguish the lifecycles of **HTTP requests**, **background tasks**, **transactions/sessions**, **thread pools**, and the **application**.
- Spot bugs where a lambda or `CompletableFuture` accidentally captures an out-of-scope dependency.
- Choose among **awaiting task completion**, **capturing immutable data and creating a new scope**, or a **durable queue** depending on business commitments.
- Design an immutable `JobCommand` and a factory that opens an isolated session per task.
- Test with **plain Java 11** to force a task to run *after* the request closes, without `Thread.sleep()` or a server/container.
- Reason about async errors, cancellation, timeouts, context propagation, idempotency, and shutdown.

## 1. Why does work keep running after a request ends?

A request typically follows a sequence like:

```text
Request-handling thread:
  receive HTTP request
      -> authenticate / open request scope
      -> call application service
      -> submit task to executor
      -> return response
      -> close request scope / transaction per framework

Background thread (may run later):
      -> take task from queue
      -> execute processing
      -> use dependencies captured by the lambda
      -> complete or report failure
```

The two threads do not necessarily finish together. A call like `executor.execute(task)` or `CompletableFuture.runAsync(task, executor)` **only submits work to the executor**; it does not mean the work finishes before the method returns.

```mermaid
sequenceDiagram
    participant HTTP as HTTP request
    participant App as Application service
    participant Queue as Executor queue
    participant Task as Background task
    participant Scope as Task-owned session

    HTTP->>App: submit(request)
    App->>App: Capture immutable JobCommand
    App->>Queue: Enqueue command processing
    App-->>HTTP: Return receipt / response
    Note over HTTP: Request scope ends
    Queue->>Task: Run after response
    Task->>Scope: open()
    Task->>Scope: save / commit per contract
    Scope-->>Task: Complete
    Task->>Scope: close()
    Note over Task: Complete Future / report result
```

This diagram shows **an intentional execution path**. With Java servlets or frameworks supporting asynchronous HTTP processing, exactly when the request scope is retained or terminated depends on APIs and configuration; you cannot assume every framework always closes scope immediately after the initial handler method. What is mandatory is **defining the exact lifetime boundary of every dependency** and never accessing it past that boundary.

### 1.1. Do not confuse a service's lifetime with the resources it uses

| Component | Typical lifetime | Safe for a task to keep using after response? |
| --- | --- | --- |
| `BookingService` with no per-request state | Can live with the application | Potentially yes, if internal dependencies and behavior are also suitable |
| Immutable `PricingPolicy` | Shareable | Usually yes, if contract and implementation allow |
| `RequestContext` / HTTP request object | Per request or corresponding async request scope | **Not by default**; verify framework lifecycle |
| JDBC `Connection` / transaction / ORM session | Per transaction or unit of work | Never carry a finished session into a background task |
| `InputStream` reading an upload body | Usually belongs to the request or stream-opening operation | Do not read after the owner closes it; extract/persist data beforehand |
| Shared `ExecutorService` | Application runtime | Tasks may use it while running, but shutdown must be managed |
| Shared HTTP client or connection pool | Runtime/container if designed that way | Can be borrowed while open; tasks must not close shared resources |
| Immutable `JobCommand` holding IDs and parameters | Lives with the job | Yes, if data is copied and does not depend on expired objects |

**An object reference still existing in Java does not prove a resource is still valid.** GC may not have collected the object yet, while the transaction has already committed/rolled back, the connection has returned to the pool, the security context has been cleared, or the request body stream has closed.

## 2. Common mistake: a lambda captures a request dependency

Example of a handler receiving an object valid only during the request:

```java
// Illustrates a hazardous design only; not a standalone program.
void handle(BookingRequest request, java.util.concurrent.Executor executor) {
    executor.execute(() -> {
        // Lambda captures reference to request.
        String bookingId = request.bookingId();
        // May run after request has been closed.
        process(bookingId);
    });
    // Handler returns; framework may end the request scope.
}
```

This snippet is not syntactically wrong and may not fail when running quickly. The task may be executed by the executor **before** the request finishes, hiding the bug in development while surfacing under load when queues back up.

A more dangerous form:

```java
// Do not hand the current transaction's session to a background task.
executor.execute(() -> entityManager.persist(entity));
// EntityManager / transaction may belong to the request and become invalid.
```

In JPA, `EntityManager` is tied to a persistence context/transaction and should not be shared casually across threads. Likewise, a JDBC connection or request-bound session typically cannot be used concurrently or after the transaction ends. A `CompletableFuture` holding that object will not extend its lifetime.

### 2.1. Three failure modes often confused with each other

| Issue | Symptom | Root cause |
| --- | --- | --- |
| **Use after close** | `IllegalStateException`, session closed, stream closed | Task uses resource after the owner reclaimed it |
| **Wrong scope / stale data** | Wrong tenant written, previous request context used | Reference or `ThreadLocal` retained/reused across wrong lifetime |
| **Missing async outcome handling** | Response reports success while task later fails | Caller does not wait, does not observe Future, lacks status tracking/retries |

Hiding `entityManager` behind a `BookingRepository` interface conceals infrastructure details, yet **does not fix the problem** if the repository implementation still holds a request-scoped session. You must inspect both the **runtime object graph** and ownership.

## 3. Rule of survival: dependencies must stay valid throughout their usage window

Consider a task `T` that starts after request `R` ends:

- If resource `D` is valid only inside `R`, task `T` **cannot keep relying on that instance `D`**.
- If the task needs database access, it should **open a new unit of work** or call a port/adapter designed to manage sessions for the task itself.
- If the task needs values from the request, **capture the necessary data before the request closes** into an independent message/command.
- If the action must survive process death, an in-memory `ExecutorService` alone is **not enough**.

Ownership relationships must be clear:

```mermaid
flowchart TB
    Root["Application composition root"]
    Executor["ExecutorService<br/>lives with runtime"]
    Service["BookingSubmissionService<br/>holds no request"]
    Worker["BookingWorker<br/>holds no request session"]
    Request["RequestScope<br/>closes after response"]
    Command["BookingJob<br/>immutable snapshot"]
    Factory["JobSessionFactory<br/>wired at root"]
    Session["JobSession<br/>scoped to one task"]
    Root --> Executor
    Root --> Service
    Root --> Worker
    Root --> Factory
    Request -->|"snapshot before closing"| Command
    Service -->|"receives request and creates"| Command
    Service -->|"submit"| Executor
    Executor -->|"runs"| Worker
    Worker -->|"opens"| Factory
    Factory -->|"grants ownership"| Session
    Worker -->|"try-with-resources / close"| Session
    Worker -->|"processes"| Command
```

The graph contains multiple edge types: **uses dependency**, **submits task**, **owns resource**. Not every edge is a field reference. The crucial point is that `BookingWorker` receives a session factory, **not an already-open `JobSession` from the request**.

## 4. Three solutions matching business commitments

There is no one-size-fits-all solution for async tasks. First clarify **what the API response promises**.

| Goal | Design approach | Key caveats |
| --- | --- | --- |
| Response must reflect task completion | **Wait/join** all required work before ending scope | Never return success if mandatory work failed; needs timeouts and error handling |
| Accept work, process in the same process after response | **Immutable command snapshot** + task opens its own resources | Must track status and failures; losing the process can lose jobs |
| Must survive restarts, retries, multi-instance scaling | **Durable queue / outbox** + independent worker | Delivery guarantees, idempotency, retries, deduplication, transactions, monitoring |

### 4.1. Waiting when the task truly belongs to the request

When the result is mandatory before returning the HTTP response, wait on `CompletableFuture`:

```java
// Illustrative: executor and helper functions are defined in the real app.
CompletableFuture<Result> work =
        CompletableFuture.supplyAsync(() -> calculateQuote(input), executor);
Result result = work.join(); // Wait before responding.
```

`join()` blocks the calling thread until completion; frameworks supporting async requests can attach the Future to response completion instead of blocking a thread. Even then, **dependency scopes must be kept active by the framework** if the task uses them. Waiting on a Future does not automatically propagate transactions or thread-bound objects properly.

If multiple subtasks must finish before the request ends, track all of them, aggregate failures, and decide whether to cancel on error. `CompletableFuture.allOf(...)` is a Java 11 tool; it does not automatically manage ownership or stop running tasks when one fails.

### 4.2. Command snapshot and task-owned resources in the worker

When the response only confirms **the request was accepted**, transfer an independent set of data:

```java
final class BookingJob {
    final String bookingId;
    final String tenantId;
    final String traceId;

    BookingJob(String bookingId, String tenantId, String traceId) {
        this.bookingId = java.util.Objects.requireNonNull(bookingId);
        this.tenantId = java.util.Objects.requireNonNull(tenantId);
        this.traceId = java.util.Objects.requireNonNull(traceId);
    }
}
```

A genuine **snapshot** is not merely a wrapper holding `HttpServletRequest`, `EntityManager`, or a mutable `Map` shared with the handler. It must copy and validate **only the needed values**. If the payload includes mutable lists/maps, use defensive copies or immutable structures; `final` fields only fix references and do not deep-copy.

The worker opens its own session per task:

```java
// Illustrative contract; complete runnable example in Section 6.
try (JobSession session = sessionFactory.open()) {
    session.save(command);
}
```

`JobSessionFactory` may use a pool owned by the application root. **The task owns the opened session and must close it**; the task never closes the pool after each job. This applies both **narrowly scoped factories** and **resource ownership**.

### 4.3. Moving work to a durable queue

If the car rental customer requires a guarantee that the job executes **even if the service restarts** or the network drops, an in-memory executor is insufficient. One architectural pattern:

```text
HTTP request
  -> validate / authorize
  -> write booking + outbox event in the same transaction (if applicable)
  -> commit
  -> return appropriate accepted status

Outbox publisher
  -> publish to broker, retry on failure

Independent background worker
  -> receive BookingJob
  -> open worker's own transaction/session
  -> process idempotently
  -> ack / retry / dead-letter per policy
```

The **transactional outbox** pattern bridges the gap between committing database state and publishing a message to a broker; implementation details depend on the system. Queues often **redeliver messages**, so processing needs an **idempotency key** or deduplication strategy. Never claim "exactly once" simply because a queue is used.

HTTP `202 Accepted` is often appropriate when the server accepts work that is not yet complete; **it does not mean the task succeeded**. The API must provide status lookup, outcome notifications, and contractually defined error/retry semantics.

## 5. Distinguishing request data from request resources

Some values cross the boundary safely; others must be reopened inside the worker.

| Item from request | Pass directly to job? | Appropriate approach |
| --- | --- | --- |
| Validated `bookingId`, `tenantId` | Yes, when business logic truly needs them | Store immutable values; enforce authorization at proper boundaries |
| `traceId` / correlation ID | Usually yes, if free of sensitive data | Copy length-bounded string; start a new trace span in the worker |
| Validated booking payload | Possible | Capture immutable DTO keeping only needed fields |
| `HttpServletRequest`, servlet response | No for tasks outliving the request | Extract needed values before handoff |
| Upload body `InputStream` | Do not pass a stream that closes after request | Read/copy beforehand, or persist payload and pass a durable reference |
| `EntityManager`, JDBC connection, transaction handle | Never cross boundary after scope ends | Worker opens a new unit of work/transaction |
| Lazy-loaded ORM entity tied to session | Do not rely on lazy getters after session closes | Pass IDs/snapshot; worker re-queries in a new session |
| Mutable `SecurityContext` / principal | Do not copy whole object out of habit | Pass minimal ID or re-authenticate/re-authorize in worker |
| Handler thread's `ThreadLocal`/MDC | Does not propagate automatically across pools | Pass metadata deliberately and set/clear around the task |

In particular, **a `tenantId` taken from a request is not automatically trustworthy**. It must be matched against verified identity/authorization when accepting the request, and the worker needs a least-privilege execution model or re-verification for permissions that may have changed. Never put access tokens or passwords into a queue unless truly needed; persisted jobs can live long and be read by multiple subsystems.

## 6. Self-contained Java 11 example: task running after the request closes

We will build a **single-threaded, completely deterministic plain Java example**. A `ManualExecutor` holds tasks in a queue without **running them immediately**; the program closes the request first and only then calls `drain()` to simulate background delay. Thus, the test never depends on CPU speed or `Thread.sleep()`.

Object graph used:

- `RequestScope` simulates a request-bound object with a close point; after `close()`, access calls are rejected.
- `BookingJob` is immutable data holding three validated strings; it lives independently of the request.
- `BookingSubmissionService` receives `Executor` and `BookingWorker` via constructor; it captures the command **before** submitting the task.
- `BookingWorker` opens a `JobSession` **inside the task**, closing it with `try-with-resources` even when saving fails.
- `InMemoryJobSessionFactory` simulates a storage adapter tracking opened/closed session counts. It is a test fake, not a real JDBC transaction.
- `Clock.fixed(...)` makes processing timestamps deterministic for assertions.

Save as `AsyncRequestLifetimeDemo.java` and run with **Java 11 or later**:

```bash
javac AsyncRequestLifetimeDemo.java
java AsyncRequestLifetimeDemo
```

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.Executor;

public final class AsyncRequestLifetimeDemo {
    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    static String required(String value, String label) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(label + " is required");
        }
        return value;
    }

    // 1. Request-bound object: valid only before close().
    static final class RequestScope implements AutoCloseable {
        private final String bookingId;
        private final String tenantId;
        private final String traceId;
        private boolean closed;

        RequestScope(String bookingId, String tenantId, String traceId) {
            this.bookingId = required(bookingId, "bookingId");
            this.tenantId = required(tenantId, "tenantId");
            this.traceId = required(traceId, "traceId");
        }

        String bookingId() {
            ensureOpen();
            return bookingId;
        }

        BookingJob snapshot() {
            ensureOpen();
            // Copy immutable String values; do not pass RequestScope.
            return new BookingJob(bookingId, tenantId, traceId);
        }

        private void ensureOpen() {
            if (closed) {
                throw new IllegalStateException("Request scope closed");
            }
        }

        boolean isClosed() {
            return closed;
        }

        @Override
        public void close() {
            closed = true;
        }
    }

    // 2. Independent data that can outlive the request.
    static final class BookingJob {
        final String bookingId;
        final String tenantId;
        final String traceId;

        BookingJob(String bookingId, String tenantId, String traceId) {
            this.bookingId = required(bookingId, "bookingId");
            this.tenantId = required(tenantId, "tenantId");
            this.traceId = required(traceId, "traceId");
        }
    }

    static final class SavedBooking {
        final BookingJob job;
        final Instant processedAt;

        SavedBooking(BookingJob job, Instant processedAt) {
            this.job = Objects.requireNonNull(job);
            this.processedAt = Objects.requireNonNull(processedAt);
        }
    }

    // 3. Each task opens its own session; caller owns and must close it.
    interface JobSession extends AutoCloseable {
        void save(BookingJob job, Instant processedAt);

        @Override
        void close();
    }

    @FunctionalInterface
    interface JobSessionFactory {
        JobSession open();
    }

    // 4. Storage fake for verifying scope; does not simulate JDBC/ACID.
    static final class InMemoryJobSessionFactory implements JobSessionFactory {
        private final Map<String, SavedBooking> saved = new HashMap<>();
        private int opened;
        private int closed;
        private int active;

        @Override
        public synchronized JobSession open() {
            opened++;
            active++;
            return new MemoryJobSession(this);
        }

        private synchronized void save(BookingJob job, Instant processedAt) {
            if ("BK-FAIL".equals(job.bookingId)) {
                throw new IllegalStateException("Simulated storage failure");
            }
            if (saved.containsKey(job.bookingId)) {
                throw new IllegalStateException("Duplicate booking");
            }
            saved.put(job.bookingId, new SavedBooking(job, processedAt));
        }

        private synchronized void release() {
            if (active < 1) {
                throw new IllegalStateException("No active session");
            }
            active--;
            closed++;
        }

        synchronized SavedBooking find(String bookingId) {
            return saved.get(bookingId);
        }

        synchronized int openedCount() {
            return opened;
        }

        synchronized int closedCount() {
            return closed;
        }

        synchronized int activeCount() {
            return active;
        }
    }

    static final class MemoryJobSession implements JobSession {
        private final InMemoryJobSessionFactory owner;
        private boolean closed;

        MemoryJobSession(InMemoryJobSessionFactory owner) {
            this.owner = Objects.requireNonNull(owner);
        }

        @Override
        public void save(BookingJob job, Instant processedAt) {
            if (closed) {
                throw new IllegalStateException("Job session already closed");
            }
            owner.save(
                    Objects.requireNonNull(job),
                    Objects.requireNonNull(processedAt));
        }

        @Override
        public void close() {
            if (!closed) {
                closed = true;
                owner.release();
            }
        }
    }

    // 5. Worker has application lifetime; session has single-task lifetime.
    static final class BookingWorker {
        private final JobSessionFactory sessionFactory;
        private final Clock clock;

        BookingWorker(JobSessionFactory sessionFactory, Clock clock) {
            this.sessionFactory = Objects.requireNonNull(sessionFactory);
            this.clock = Objects.requireNonNull(clock);
        }

        void process(BookingJob job) {
            try (JobSession session = sessionFactory.open()) {
                session.save(job, clock.instant());
            }
        }
    }

    // 6. Consumer does not keep RequestScope in fields or lambdas.
    static final class BookingSubmissionService {
        private final BookingWorker worker;
        private final Executor executor;

        BookingSubmissionService(BookingWorker worker, Executor executor) {
            this.worker = Objects.requireNonNull(worker);
            this.executor = Objects.requireNonNull(executor);
        }

        CompletableFuture<Void> submit(RequestScope request) {
            BookingJob job = Objects.requireNonNull(request).snapshot();
            // Lambda captures only the immutable command and long-lived worker.
            return CompletableFuture.runAsync(
                    () -> worker.process(job), executor);
        }
    }

    // 7. Test executor: accepts immediately, runs when the test decides.
    static final class ManualExecutor implements Executor {
        private final List<Runnable> queued = new ArrayList<>();

        @Override
        public void execute(Runnable task) {
            queued.add(Objects.requireNonNull(task));
        }

        int pendingCount() {
            return queued.size();
        }

        void drain() {
            while (!queued.isEmpty()) {
                queued.remove(0).run();
            }
        }
    }

    public static void main(String[] args) {
        Instant fixedTime = Instant.parse("2026-01-15T08:00:00Z");
        Clock clock = Clock.fixed(fixedTime, ZoneOffset.UTC);
        InMemoryJobSessionFactory sessions = new InMemoryJobSessionFactory();
        ManualExecutor executor = new ManualExecutor();
        BookingWorker worker = new BookingWorker(sessions, clock);
        BookingSubmissionService service =
                new BookingSubmissionService(worker, executor);

        // 8. Valid handoff: close request before task executes.
        RequestScope request =
                new RequestScope("BK-001", "TENANT-7", "TRACE-42");
        CompletableFuture<Void> accepted;
        try (RequestScope scope = request) {
            accepted = service.submit(scope);
            check(executor.pendingCount() == 1, "Task must be queued");
            check(sessions.find("BK-001") == null, "Task must not run yet");
        }
        check(request.isClosed(), "Request must already be closed");
        executor.drain(); // Execution begins only after simulated response ends.
        accepted.join();

        SavedBooking result = sessions.find("BK-001");
        check(result != null, "Booking must be stored");
        check("TENANT-7".equals(result.job.tenantId), "Tenant snapshot");
        check("TRACE-42".equals(result.job.traceId), "Trace snapshot");
        check(result.processedAt.equals(fixedTime), "Clock snapshot");
        check(sessions.openedCount() == 1
                && sessions.closedCount() == 1
                && sessions.activeCount() == 0, "Session must be released");
        System.out.println("Saved after request: BK-001");

        // 9. Failing task: Future fails, yet per-task session still closes.
        RequestScope failedRequest =
                new RequestScope("BK-FAIL", "TENANT-7", "TRACE-43");
        CompletableFuture<Void> failed;
        try (RequestScope scope = failedRequest) {
            failed = service.submit(scope);
        }
        executor.drain();
        try {
            failed.join();
            throw new AssertionError("Expected storage failure");
        } catch (CompletionException error) {
            Throwable cause = error.getCause();
            check(cause instanceof IllegalStateException
                    && "Simulated storage failure".equals(cause.getMessage()),
                    "Unexpected async failure");
        }
        check(sessions.openedCount() == 2
                && sessions.closedCount() == 2
                && sessions.activeCount() == 0, "Failed task leaked session");
        check(sessions.find("BK-FAIL") == null, "Failed job must not be saved");
        System.out.println("Task failed, session closed: PASS");

        // 10. Anti-pattern: lambda captures RequestScope that will expire.
        RequestScope unsafe =
                new RequestScope("BK-UNSAFE", "TENANT-7", "TRACE-44");
        CompletableFuture<Void> broken =
                CompletableFuture.runAsync(() -> unsafe.bookingId(), executor);
        unsafe.close();
        executor.drain();
        try {
            broken.join();
            throw new AssertionError("Expected request-scope failure");
        } catch (CompletionException error) {
            check(error.getCause() instanceof IllegalStateException
                    && "Request scope closed".equals(
                            error.getCause().getMessage()), "Wrong error");
        }
        System.out.println("Captured closed request: detected");
        System.out.println("Plain Java check: PASS");
    }
}
```

Expected output:

```text
Saved after request: BK-001
Task failed, session closed: PASS
Captured closed request: detected
Plain Java check: PASS
```

There is no real background scheduler; `ManualExecutor` merely simulates the delay between **submit** and **execute**. The test verifies the order:

1. `submit(...)` captures the command while the request is still open.
2. The request closes; at this point **no booking has been saved yet**.
3. `drain()` runs the task, the worker opens its own session, saves the booking, and closes the session.
4. When saving throws, `CompletableFuture` holds the exception; `try-with-resources` still releases the session.
5. The final block intentionally captures `RequestScope` in a lambda to show the error appearing after the request closes.

**This is a test model**, not a real request-management library. `RequestScope` defines its own `close()` to reproduce the lifecycle boundary; real frameworks manage request scopes differently. `InMemoryJobSessionFactory` uses a `HashMap` with synchronized methods for the demo and **does not simulate transactions, connection pools, or crash recovery**.

### 6.1. Why does the test not use `Thread.sleep()`?

A test using `Thread.sleep(100)` to "hope" a task runs after the request ends depends on the OS scheduler. Different machine speeds or CI loads can flip the outcome. `ManualExecutor` makes the order **close request first, run task second** a deterministic choice of the test, not luck.

This proves correctness of **lifecycle management logic under this scenario**, yet does not prove concurrency safety of production adapters. Testing real race conditions requires integration/concurrency tests with real executors and proper thread-safety contracts.

### 6.2. Why does the worker take a factory rather than a session?

`BookingWorker` can live as long as the application, whereas `JobSession` should live only for a single operation. If the worker's constructor took a `JobSession` opened during the request, it would retain that resource far too long. Injecting `JobSessionFactory` into the exact consumer **needing to open a scope**, combined with `try-with-resources` inside each `process(...)`, clarifies both **creation time** and **closing authority**.

Meanwhile, `BookingSubmissionService` **does not need the factory**; it only needs a wired `BookingWorker` and an `Executor` to submit work. The factory stays right where sessions are created rather than spreading across every layer.

## 7. Async errors do not disappear just by using `CompletableFuture`

A `CompletableFuture<Void>` lets you observe success or failure when a task runs. Yet if a handler returns a response and **ignores the Future**, errors can sit inside the Future unhandled by business logic.

Cases to distinguish:

| Failure moment | Example | Impact |
| --- | --- | --- |
| Before handoff | Input/authorization validation failure | Can return synchronous error; no job created |
| At submission | Executor shutting down or queue full; `RejectedExecutionException` | Job may not be accepted; requires explicit error or retry/backpressure |
| After submission, before execution | Application crash, process killed | Tasks in RAM queue can be lost permanently |
| Inside task | Database/network error, session open failure | Future completes exceptionally; earlier response cannot be "taken back" |
| Task completes but external outcome uncertain | Timeout after calling payment API | May require status lookup/idempotency to avoid duplicate processing |

In the example, `failed.join()` throws `CompletionException` with the storage failure cause. In production, you need job status persistence, metrics, logs/correlation IDs, and timeouts/retries per requirements. Never default to `exceptionally(error -> null)` just to hide failures and treat the job as succeeded.

### 7.1. Timeout does not necessarily cancel running work

When a caller uses a timeout to stop waiting, **the task may still be running**. In Java 11, `CompletableFuture.orTimeout(...)` marks the Future exceptionally completed after the timeout, yet does not guarantee background work stopped. Similarly, `CompletableFuture.cancel(true)` makes no guarantee of immediately interrupting a background task started with `runAsync`.

If a job needs cancellation, you must define an explicit cancellation/cooperative interruption contract, cancellation checkpoints, and policies for partial commits. Never treat a timeout as a transaction rollback.

### 7.2. Accepted tasks might not run during shutdown

If `shutdown()` is called on an executor, it stops accepting new tasks while already-submitted tasks may continue per executor policy. `shutdownNow()` attempts to stop running tasks and returns unstarted ones, yet does not guarantee running jobs stop immediately.

For systems required to process every accepted job, choose a draining mechanism or durable queue and clear completion criteria. Merely "submitting to an executor" **is not equivalent** to a durable work-storage guarantee.

## 8. Propagating trace and security context across threads

Many frameworks place correlation IDs, tenant contexts, or principals into the HTTP thread's `ThreadLocal`. A background task typically runs on a **different thread**; you cannot expect the request's `ThreadLocal` to appear automatically.

When logging metadata must be carried across, capture a safe value and install it around the task:

```java
// Plain Java example illustrating ThreadLocal cleanup around a task.
ThreadLocal<String> traceContext = new ThreadLocal<>();
String capturedTraceId = "TRACE-42"; // Validated from request.

executor.execute(() -> {
    String previous = traceContext.get();
    try {
        traceContext.set(capturedTraceId);
        processWithoutRequestContext();
    } finally {
        if (previous == null) {
            traceContext.remove();
        } else {
            traceContext.set(previous);
        }
    }
});
```

The snippet above is illustrative; `executor` and `processWithoutRequestContext()` belong to a real application, not the demo file. **Cleaning up `ThreadLocal` in `finally` is mandatory** when thread pools reuse threads, preventing context from leaking to the next task.

Do not copy entire `SecurityContext` objects or auth tokens to another thread out of reflex. If a worker needs permissions, define an authorization model: what the job may do, who requested it, whether permissions could be revoked between submission and execution, and how it is audited. Frameworks may provide context propagation mechanisms, yet you must understand the lifecycle and scope of propagated data.

### 8.1. Immutable data can still hold sensitive information

Designing `BookingJob` as immutable does not mean every field is safe to retain long-term, log, or send through a broker. Avoid putting passwords, access tokens, card data, or full HTTP bodies into jobs unless needed. Use identifiers and re-fetch data under worker permissions where appropriate; protect queues and logs with proper access control, retention, and encryption.

## 9. Dependency scope and resource ownership

**Scope** decides how long an instance lives; **ownership** decides who closes it; **concurrency** decides how many threads may use it. All three must align.

| Dependency | Typically suitable scope | Who supplies/closes? | Mistake to avoid |
| --- | --- | --- | --- |
| `BookingSubmissionService` holding no request state | Application | Composition root/container | Storing `RequestScope` in a singleton field |
| `BookingWorker` stateless aside from factory/clock | Application | Composition root/container | Taking a short-lived session in its constructor |
| Pooled `JobSessionFactory` | Application | Root owns pool; worker only opens leases | Closing the pool after each job |
| `JobSession` | Single job/transaction | Worker opens and closes via `try-with-resources` | Reusing after close or across tasks |
| `ExecutorService` | Application runtime | Runtime shuts down and awaits tasks per policy | Handler calling shutdown on shared pool |
| Immutable `BookingJob` | Single job | Handoff creates and job retains | Capturing request object or mutable payload |
| Thread-local trace | Execution of one task | Adapter/worker sets and clears in `finally` | Leaking trace/tenant across tasks |

Even if `BookingWorker` uses `private final` fields, the `JobSessionFactory` implementation must be safe when multiple worker threads call `open()` concurrently. Per-request/per-transaction stateful objects must not be shared arbitrarily across tasks. Avoid singletons holding a single shared `EntityManager` or JDBC `Connection` for all operations.

### 9.1. Shutting down in the right order

For background tasks using databases and network clients, an application should:

1. **Stop accepting new requests** or stop submitting jobs to the executor.
2. **Stop accepting new tasks** into the executor per policy.
3. **Await/drain or cancel in a controlled manner** accepted tasks; handle timeouts and unfinished work.
4. **Close connection pools/clients only after** confirming tasks depending on them have stopped or been handed off.
5. Record failures, incomplete jobs, and cleanup errors for monitoring.

`ExecutorService.shutdown()` does not mean all tasks have completed; `awaitTermination(...)` waits up to a limit. If waiting times out, there must be a clear application policy (reject shutdown, alert, hand off jobs, controlled cancellation). Never close dependencies still in use by tasks merely because `shutdown()` was called.

### 9.2. Do not mechanically "rescue" bad scope with a provider

A `Supplier<RequestContext>` or scoped proxy can defer retrieving context, yet **does not guarantee** a task has a valid request context when running after the response. Providers help only when they return a proper **new scope** that the worker actually owns, such as `JobSessionFactory.open()` creating a per-task session. Never use lazy/proxy tricks merely to bypass a "request scope not active" error.

## 10. Choosing tests to uncover real bugs

| Test scope | What to prove | Approach |
| --- | --- | --- |
| Handoff and lifetime | Task holds only snapshot; running after request closes still works | Manual executor, close request before `drain()` |
| Resource ownership | Session opened/closed per job, including on failure | Fake session factory counting open/close |
| Error handling | Future or job status records failure | Fake repository throwing exception on process |
| Tenant/context isolation | Does not use previous request's tenant/trace | Run multiple jobs with distinct metadata, inspect outputs |
| Thread safety | No races when running multiple real tasks | Real executor, concurrency tests, suitable adapters |
| Framework scope | Request scope/transaction/proxy behaves right per framework | Context/integration tests with real configuration |
| Delivery after restart | Jobs not lost when process or broker fails | Integration/failure-recovery tests with durable queue/outbox |
| Shutdown | Does not close pool before tasks; does not drop jobs silently | Lifecycle tests checking drain, timeouts, failure policy |

A **unit test running with `ManualExecutor`** is great for controlling order, yet does not verify real thread-pool liveness. An **integration test with a real executor** does not prove persistence across crashes. Do not conflate guarantees or infer more than a test actually observes.

## 11. Common mistakes

| Mistake | Why it is dangerous | Improvement |
| --- | --- | --- |
| Lambda captures `HttpServletRequest` or request-scoped bean | Task running after close accesses expired object | Capture immutable DTO during the request |
| Passing raw `EntityManager`/transaction to executor | Wrong thread/scope; connection may be closed | Worker opens its own transaction/session |
| Singleton holds `RequestContext` in a `final` field | Retains old request data; wrong lifetime | Pass data per operation or create new scope |
| Assuming `CompletableFuture.runAsync` means work succeeded | Task may not have run yet or may fail after response | Track Future/job status and define accurate responses |
| Calling `Thread.sleep` to test "delayed task execution" | Non-deterministic, flaky tests | Manual executor or controllable scheduler |
| Using handler's `ThreadLocal` without propagating | Worker lacks context | Copy minimal metadata; set/remove around task |
| Failing to clear MDC/ThreadLocal after task | Metadata leaks to another task on reused thread | Restore/remove in `finally`; test for scope leaks |
| Treating `cancel(true)` as a rollback | Task may keep running or have committed | Cooperative cancellation and idempotency |
| Returning "completed" before the job runs | Wrong API contract; late failures | Return accepted/pending status and tracking endpoint |
| Using RAM executor for jobs that must survive crashes | Jobs lost when process stops | Durable queue/outbox and retries |
| Handler calling `executor.shutdown()` or closing client | Breaks other requests/running tasks | Root/runtime owns resource lifetimes |
| Copying full security context/token into job | Data exposure; permissions may expire | Least-privilege job identity and authorization checks |

## 12. Self-assessment exercises

**Exercise 1 — Bad capture.** `BookingController` calls `CompletableFuture.runAsync(() -> uploadInputStream.read(), executor)` and returns the response. What can go wrong?

*Hint:* The request-owned stream may be closed before the task reads it. Read/persist the content before handoff or pass a durable reference to the data; the worker opens its own stream when processing.

**Exercise 2 — Is `final` enough?** A singleton `BookingWorker` holds `private final EntityManager manager` created from the first request. Since the field never changes, is using it in later requests safe?

*Hint:* No. `final` only fixes the reference; sessions/transactions are short-lived and may not be thread-safe. The worker should open its own unit of work per task.

**Exercise 3 — Designing handoff.** A job needs booking ID, tenant, and trace ID. Should you pass the full `HttpServletRequest` or an immutable command?

*Hint:* Capture a command with minimal validated values while the request is still active. Do not pass sessions, input streams, or unnecessary tokens.

**Exercise 4 — Post-response test.** Design a test ensuring a background task runs only after the request closes, without `Thread.sleep`.

*Hint:* Use a queued `ManualExecutor`, call `submit` inside the request scope, close the scope, then `drain` and verify the task finishes using the snapshot.

**Exercise 5 — Failed task.** A worker opens a session and `save` throws an exception. Who must close the session, and how is the error observed?

*Hint:* The worker owns the session and uses `try-with-resources`. `CompletableFuture` completes exceptionally; the caller or job tracker observes the error and applies retries per contract.

**Exercise 6 — Premature response.** An API returns `200 OK` saying "booking saved" right after `runAsync` registers the task, before the database is written. What is the problem?

*Hint:* The response claims success prematurely. If only accepting work, use an accepted/pending status and supply a receipt/tracking handle; if it must finish before responding, await and confirm the result.

**Exercise 7 — Timeout.** `CompletableFuture.orTimeout(...)` fires while the job is still calling an external API. Is it guaranteed the job was canceled and wrote no data?

*Hint:* No. Timeout marks the Future's result per API policy, yet does not guarantee stopping the background task or rolling back side effects. Separate cancellation/idempotency mechanisms are required.

**Exercise 8 — Thread-local.** A pool thread serves tenant A, then tenant B. If MDC/`ThreadLocal` is not cleared after tenant A, what can happen?

*Hint:* Logs or business logic may pick up stale context, mixing tenants. Set context explicitly and clean up in `finally`.

**Exercise 9 — Survival across restarts.** A job must send an invoice even if the server restarts mid-flight. Is `ExecutorService` alone enough?

*Hint:* No. Choose a durable queue/outbox, processing state tracking, retries, and idempotency. Design the worker with its own session and no dependency on request scope.

## 13. Checklist when implementing work that outlives a request

- Have you clearly identified **where the request ends** and whether the framework extends an async request scope?
- Is the task **capturing short-lived request objects, sessions, connections, lazy entities, or input streams**?
- Has data needed later been **captured and validated** into an immutable command containing no mutable/request-bound references?
- Does the worker **open and close per-task resources itself** via an appropriate factory/port?
- Do singletons/background workers avoid holding request-scoped or transaction-scoped dependencies?
- When responding before task completion, does the API clearly indicate **accepted/pending** and provide a way to track results?
- Have you separated **submission errors, in-task errors, timeouts, and cancellation**?
- If jobs must survive crashes/restarts, are durable queues/outbox, retries, and idempotency in place?
- Are trace/tenant/security contexts propagated under least-privilege principles and cleaned up after the task?
- Does the composition root/runtime manage executors, pools, and network clients with a safe shutdown order?
- Do unit tests force tasks to run **after closing the request** without sleep, and do integration tests verify real multithreaded behavior where needed?

**A dependency's lifetime must span its actual usage window.** When work continues past the response, never assume request scope tags along with the task. Pick the right commitment: await the task, hand off an immutable command and open a new scope, or use a durable job-processing system. **Constructor injection** makes dependencies explicit, the **composition root** manages long-lived resources, and each worker takes responsibility for its own short-lived resources. Designing this way allows testing in plain Java before scaling to a DI container without compromising correctness under asynchrony.

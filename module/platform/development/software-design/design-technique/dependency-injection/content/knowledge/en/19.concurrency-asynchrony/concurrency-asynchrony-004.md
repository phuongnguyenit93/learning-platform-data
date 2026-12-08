# Request Scope and Context Data When Handing Off to Background Tasks

In Java applications using **Dependency Injection (DI)**, an HTTP request can create many short-lived objects: user details, current tenant, request ID, transaction, request-scoped objects, or an active connection. During synchronous processing, these objects usually remain valid for the duration of the request. However, if a service hands work off to an `Executor`, `CompletableFuture`, or background task queue, **the request may already have ended before the work starts**.

A common mistake is passing the entire `HttpServletRequest`, mutable `RequestContext`, request-scoped bean, or `ThreadLocal` to the worker and assuming they stay valid. The result can be missing context, reading another request's data, using a closed resource, or leaking sensitive data.

This lesson belongs to the **Concurrency and Asynchrony** chapter of the **DEPENDENCY_INJECTION** module. We learn how to define the **request scope** boundary, pass **minimal context data** to background tasks via immutable objects, manage executor scope and lifecycle through the **composition root**, and test with **plain Java** before relying on a DI container's context propagation mechanisms.

## 1. Where does request scope end?

**Scope** describes the lifetime and reuse rules of an object as defined by the application or container. With request scope, an instance is typically tied to a single request or its corresponding request-processing context. Once the request ends, dependencies valid only in that scope should not continue to be used by a background task without an appropriate new lifecycle mechanism.

Consider this sequence:

```mermaid
sequenceDiagram
    participant HTTP as HTTP request thread
    participant Service as BookingService
    participant Queue as Executor queue
    participant Worker as Background worker
    HTTP->>Service: confirm("BK-101")
    Service->>Queue: submit(backgroundTask)
    Service-->>HTTP: return / acknowledge
    Note over HTTP: Request context is closed
    Queue->>Worker: execute task later
    Note over Worker: Original request-scoped objects may be invalid
```

Key point: **calling `submit(...)` does not extend the request's lifetime**. A returned future may still be incomplete when the request has already been closed; the worker may run on another thread or after a delay.

### 1.1. Distinguishing scope, thread, and task

| Concept | Meaning | Note when handing off to a worker |
| --- | --- | --- |
| Request scope | Lifetime tied to the active request/context | Not guaranteed to remain active after the request returns a response |
| Thread | Java thread executing a piece of code | A pool may reuse one thread across many requests |
| `ThreadLocal<T>` | Data attached to a **specific thread** | Does not automatically appear on another thread; can leak to the next task if not cleared |
| Task context | Minimal data needed for a single task | Can be copied into a value object independent of the request |
| DI scope | Container rule for supplying instances within a context | Do not infer that scope propagates across every executor |
| Transaction/connection | Resource or unit of work with its own lifecycle | Do not transfer an open transaction between tasks |

**Request scope is not synonymous with thread scope.** An HTTP request may span multiple asynchronous steps, while a thread pool may serve many sequential requests. A framework mechanism may support context propagation according to its own rules, yet you must not assume all request-scoped objects, transactions, and security permissions transfer properly merely because a DI container is running.

## 2. Classifying information before handoff

Good design does not ask "how do I pass the entire request to the worker?" but asks: **what exact data does the worker need to do its job, and how long does that data remain valid?**

For example, a background task recording a booking confirmation audit trail might only need:

- `requestId`: to correlate logs/events with the originating request;
- `tenantId`: to identify the data partition to process;
- `bookingId`: the job identifier.

There is no need to pass cookies, login tokens, the HTTP session, the original request object, the transaction, or the entire user profile.

| Data group | Examples | Appropriate handling |
| --- | --- | --- |
| Essential immutable values | `requestId`, `tenantId`, `bookingId` | Copy into an explicit `TaskContext` |
| Large or mutable data | Request `Map`, entity being edited | Extract only needed fields; consider passing IDs so the worker reloads them |
| Request-scoped beans | Request-scoped resolver, request context object | Do not retain directly across the boundary; capture needed values while scope is active |
| `ThreadLocal`/MDC | Thread-bound correlation ID | Pass values explicitly; re-install MDC under strict control if needed and always clean up |
| Security principal/token | User identity, permissions, credentials | Minimize; check permissions at the right boundary, never copy secrets arbitrarily |
| Transaction/ORM session | `Connection`, `EntityManager`, unit of work | Do not share open transactions; worker creates its own transaction boundary |
| Shared logic collaborators | Immutable policy, thread-safe client | Can be injected into the worker at the proper scope, managed by its owner |

### 2.1. Capturing a snapshot is not copying the whole object graph

A **snapshot** can be an immutable Java object holding a few validated strings/IDs. It should not hold hidden references to `HttpServletRequest` or a mutable `RequestContext`. If a snapshot includes a `List`, `Map`, or mutable type, make a defensive copy and avoid exposing references that could be mutated after enqueueing.

There is no rule that "every field of the request must be forwarded." The less data you carry, the less the background task is coupled to the request's lifetime, reducing leak risks and easing testing.

### 2.2. A tenant ID does not replace authorization checks

A worker may need `tenantId` to select a data partition, yet merely placing an ID in a message **does not prove the caller is allowed to act on that tenant**. Business rules may require checking permissions before enqueueing, re-checking at execution time, or both—especially for long-queued jobs, retries, or cross-process execution.

Do not pass short-lived tokens or the whole `SecurityContext` and treat it as permanent authorization. Security data and authorization decisions must follow system policies, expirations, and sensitivity levels.

## 3. Error-prone approaches

### 3.1. Directly capturing a request-scoped object

```java
// COUNTEREXAMPLE, illustrating a design bug only:
void submitBad(RequestData request, Executor executor) {
    executor.execute(() -> {
        // The lambda retains request on the heap, yet does not extend its valid scope.
        audit.write(request.getTenantId(), request.getRequestId());
    });
}
```

`RequestData` and `audit` are hypothetical types/variables, not part of the runnable program in Section 5. If the request has already closed, `getTenantId()` may fail or return unreliable state. Having the lambda keep a Java reference **does not** mean underlying resources are still open.

### 3.2. Relying on `ThreadLocal` as if context follows the task

```java
static final ThreadLocal<String> CURRENT_TENANT = new ThreadLocal<>();

// Request-handling thread:
CURRENT_TENANT.set("tenant-a");
executor.execute(() -> {
    String tenant = CURRENT_TENANT.get(); // May be null on the worker.
});
CURRENT_TENANT.remove();
```

`ThreadLocal` is bound to the **current thread**, not automatically copied to pool threads. Even when an environment supports context propagation, you must understand its usage and cleanup mechanisms. With thread pools, forgetting `remove()` when setting worker context can expose the previous task's data to the next task on the same thread.

`InheritableThreadLocal` is also not a general solution for pools: threads are typically created and reused outside the request lifecycle, so inherited values may not reflect the active request. Avoid relying on ambient context for business logic that demands strict tenant/user control.

### 3.3. Passing an open transaction or connection to a background task

A transaction typically has commit/rollback boundaries and may be bound to a thread or request by the library in use. If the request returns while the worker is still using the connection, the caller may close or return the connection to the pool first. When the worker runs later, it may touch an invalid resource.

Instead of passing the transaction, pass the **data/IDs to process** so the worker opens a new transaction per the adapter's contract, commits/rolls back, and ends its lifecycle inside the worker. Never assume an `EntityManager`, ORM session, or connection can be accessed concurrently from two threads.

## 4. Safe wiring design: snapshot first, process later

A design aligned with **constructor injection** works as follows:

1. The active request layer reads required data and creates an immutable `TaskContext`.
2. The coordinator invokes `BackgroundBookingService.schedule(context, bookingId)`.
3. `BackgroundBookingService` uses an `Executor` injected from the composition root rather than creating threads per request.
4. The worker receives **TaskContext by value**, holding no request-scoped beans.
5. Adapters used by the worker have suitable scope and thread safety; short-lived resources are opened and closed within the worker's execution scope.
6. The executor's owner shuts it down when the application stops, following a policy to stop accepting work and drain remaining tasks.

```mermaid
flowchart LR
    Req["Active RequestScope"] -->|"capture()"| Snapshot["Immutable TaskContext"]
    Snapshot --> Controller["BookingEndpoint"]
    Controller --> Service["BackgroundBookingService"]
    Root["Composition root"] --> Executor["Executor"]
    Root --> Trail["AuditTrail adapter"]
    Executor --> Service
    Trail --> Service
    Service -->|"schedule(TaskContext, bookingId)"| Task["Worker task"]
    Task --> Trail
```

**Separate dependency creation from dependency use:** the controller does not need to know the executor type, the worker never fetches `HttpServletRequest`, and the composition root chooses the executor and adapter. When upgrading to a DI container, these plain Java contracts and tests carry straight over.

## 5. Complete Java 11 example: passing a snapshot to the worker

The following example uses a **plain-Java simulated `RequestScope`**. It is not the request scope of Servlets, Jakarta CDI, or Spring; its purpose is to clarify **expiration after `close()`**. An immutable `TaskContext` is created while the request is active and remains usable independently afterward.

`BackgroundBookingService` receives `Executor` and `AuditTrail` via its constructor. `CompletableFuture.runAsync(...)` submits work to the executor; execution failures surface through the future. `BookingEndpoint` acts as the request layer: it only captures the snapshot and hands it to the service.

Save the code in **`RequestAsyncExample.java`**:

```java
import java.util.List;
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public final class RequestAsyncExample {
    private RequestAsyncExample() {}

    private static String required(String value, String name) {
        Objects.requireNonNull(value, name);
        String text = value.trim();
        if (text.isEmpty()) {
            throw new IllegalArgumentException(name + " must not be blank");
        }
        return text;
    }

    // Simulates an object valid only while the request is active.
    public static final class RequestScope implements AutoCloseable {
        private final String requestId;
        private final String tenantId;
        private boolean open = true;

        public RequestScope(String requestId, String tenantId) {
            this.requestId = required(requestId, "requestId");
            this.tenantId = required(tenantId, "tenantId");
        }

        public TaskContext capture() {
            if (!open) {
                throw new IllegalStateException("Request scope is closed");
            }
            return new TaskContext(requestId, tenantId);
        }

        @Override
        public void close() {
            open = false;
        }
    }

    // Holds only essential, immutable task data.
    public static final class TaskContext {
        private final String requestId;
        private final String tenantId;

        public TaskContext(String requestId, String tenantId) {
            this.requestId = required(requestId, "requestId");
            this.tenantId = required(tenantId, "tenantId");
        }

        public String requestId() {
            return requestId;
        }

        public String tenantId() {
            return tenantId;
        }
    }

    public interface AuditTrail {
        void record(TaskContext context, String bookingId);
    }

    // Illustrative adapter supporting concurrent appends from multiple workers.
    public static final class InMemoryAuditTrail implements AuditTrail {
        private final List<String> events = new CopyOnWriteArrayList<>();

        @Override
        public void record(TaskContext context, String bookingId) {
            events.add(
                context.tenantId() + "|" + context.requestId() + "|" + bookingId);
        }

        public List<String> events() {
            return List.copyOf(events);
        }
    }

    public static final class BackgroundBookingService {
        private final Executor executor;
        private final AuditTrail auditTrail;

        public BackgroundBookingService(Executor executor, AuditTrail auditTrail) {
            this.executor = Objects.requireNonNull(executor, "executor");
            this.auditTrail = Objects.requireNonNull(auditTrail, "auditTrail");
        }

        public CompletableFuture<Void> schedule(
                TaskContext context, String bookingId) {
            TaskContext snapshot = Objects.requireNonNull(context, "context");
            String id = required(bookingId, "bookingId");

            return CompletableFuture.runAsync(
                () -> auditTrail.record(snapshot, id),
                executor
            );
        }
    }

    public static final class BookingEndpoint {
        private final BackgroundBookingService background;

        public BookingEndpoint(BackgroundBookingService background) {
            this.background = Objects.requireNonNull(background, "background");
        }

        public CompletableFuture<Void> confirm(
                RequestScope request, String bookingId) {
            Objects.requireNonNull(request, "request");
            // Capture snapshot before leaving the request scope.
            return background.schedule(request.capture(), bookingId);
        }
    }

    public static void main(String[] args) throws Exception {
        // Composition root owns the executor and is responsible for shutdown.
        ExecutorService executor = Executors.newSingleThreadExecutor();
        try {
            InMemoryAuditTrail auditTrail = new InMemoryAuditTrail();
            BackgroundBookingService background =
                new BackgroundBookingService(executor, auditTrail);
            BookingEndpoint endpoint = new BookingEndpoint(background);

            CompletableFuture<Void> completion;
            try (RequestScope request =
                    new RequestScope("req-101", "tenant-a")) {
                completion = endpoint.confirm(request, "BK-101");
            } // Request scope is now closed.

            // main() awaits completion only for deterministic demo output.
            completion.get(3, TimeUnit.SECONDS);
            System.out.println(auditTrail.events());
        } finally {
            executor.shutdown();
            if (!executor.awaitTermination(3, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        }
    }
}
```

Run with JDK 11 or later:

```bash
javac RequestAsyncExample.java
java RequestAsyncExample
```

Expected output:

```text
[tenant-a|req-101|BK-101]
```

What matters is not `newSingleThreadExecutor()`, but that **the worker holds only `TaskContext`**. The request closed before `main()` awaited future completion; regardless of whether the executor processes early or late, the worker never needs `RequestScope`. `CopyOnWriteArrayList` provides suitable concurrency for appending/reading events in this small example; it is not the optimal choice for high-frequency writes.

### 5.1. Do not confuse "enqueued" with "completed"

`endpoint.confirm(...)` returns `CompletableFuture<Void>` once work is scheduled; that **does not guarantee the audit write has finished**. If the executor rejects the task (e.g., during shutdown), the call can throw `RejectedExecutionException` immediately upon submission. If the adapter throws **at runtime**, the future completes exceptionally; callers must observe it per policy.

In this example, `completion.get(...)` is used in `main()` so the program does not exit before producing output. In a real async HTTP service, you might return an accepted response and track progress by ID. **Do not claim a task succeeded merely because it was handed to an executor.**

### 5.2. Executor lifetime belongs to the composition root

`BackgroundBookingService` receives an already-created `Executor`; it **does not** call `shutdown()` after each request. In the model above, `main()` owns the `ExecutorService` and closes it after use. If multiple services share an executor, one service closing the pool breaks the others.

This example uses a simple executor to teach DI. Server applications must choose pool sizing, queue bounds, rejection policies, shutdown, and waiting behavior suited to actual load. `Executors.newSingleThreadExecutor()` is not a recommended default for every workload; an unbounded queue can grow without limit if submission outpaces processing.

## 6. Testing asynchrony without `sleep()` or a server

Unit tests do not need real threads just to verify **context handoff**. We can inject a test `Executor` that **queues `Runnable`s**, then explicitly run the work after the request has closed. Execution timing is thus completely deterministic and independent of OS scheduling.

Create **`RequestAsyncCheck.java`** alongside the example above:

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.Queue;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;

public final class RequestAsyncCheck {
    // Test double for Executor: runs only when the test calls runNext().
    static final class QueuedExecutor implements Executor {
        private final Queue<Runnable> tasks = new ArrayDeque<>();

        @Override
        public void execute(Runnable command) {
            tasks.add(Objects.requireNonNull(command, "command"));
        }

        int pending() {
            return tasks.size();
        }

        void runNext() {
            tasks.remove().run();
        }
    }

    private static RequestAsyncExample.BookingEndpoint endpoint(
            Executor executor, RequestAsyncExample.AuditTrail audit) {
        return new RequestAsyncExample.BookingEndpoint(
            new RequestAsyncExample.BackgroundBookingService(
                executor, audit));
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    private static void snapshotSurvivesRequestEnd() {
        QueuedExecutor executor = new QueuedExecutor();
        RequestAsyncExample.InMemoryAuditTrail audit =
            new RequestAsyncExample.InMemoryAuditTrail();
        RequestAsyncExample.BookingEndpoint endpoint =
            endpoint(executor, audit);

        CompletableFuture<Void> future;
        try (RequestAsyncExample.RequestScope request =
                new RequestAsyncExample.RequestScope("req-1", "tenant-a")) {
            future = endpoint.confirm(request, "BK-1");
            check(executor.pending() == 1 && !future.isDone(),
                "Work should be queued, not executed");
        }

        // Request is now closed; execute the task afterward.
        executor.runNext();
        future.join();
        check(audit.events().equals(List.of("tenant-a|req-1|BK-1")),
            "Worker must use the captured values");
    }

    private static void closedRequestCannotBeCaptured() {
        QueuedExecutor executor = new QueuedExecutor();
        RequestAsyncExample.BookingEndpoint endpoint =
            endpoint(executor, (context, id) -> {});
        RequestAsyncExample.RequestScope request =
            new RequestAsyncExample.RequestScope("req-2", "tenant-a");
        request.close();

        boolean rejected = false;
        try {
            endpoint.confirm(request, "BK-2");
        } catch (IllegalStateException expected) {
            rejected = "Request scope is closed".equals(
                expected.getMessage());
        }
        check(rejected && executor.pending() == 0,
            "Closed request must not submit work");
    }

    private static void differentRequestsRemainIsolated() {
        QueuedExecutor executor = new QueuedExecutor();
        RequestAsyncExample.InMemoryAuditTrail audit =
            new RequestAsyncExample.InMemoryAuditTrail();
        RequestAsyncExample.BookingEndpoint endpoint =
            endpoint(executor, audit);

        CompletableFuture<Void> first;
        CompletableFuture<Void> second;
        try (RequestAsyncExample.RequestScope request =
                new RequestAsyncExample.RequestScope("req-a", "tenant-a")) {
            first = endpoint.confirm(request, "BK-A");
        }
        try (RequestAsyncExample.RequestScope request =
                new RequestAsyncExample.RequestScope("req-b", "tenant-b")) {
            second = endpoint.confirm(request, "BK-B");
        }

        check(executor.pending() == 2, "Both tasks must be queued");
        executor.runNext();
        executor.runNext();
        first.join();
        second.join();
        check(audit.events().equals(List.of(
            "tenant-a|req-a|BK-A",
            "tenant-b|req-b|BK-B")),
            "Task context must not leak across requests");
    }

    private static void invalidIdIsRejectedBeforeEnqueue() {
        QueuedExecutor executor = new QueuedExecutor();
        RequestAsyncExample.BookingEndpoint endpoint =
            endpoint(executor, (context, id) -> {});
        boolean rejected = false;
        try (RequestAsyncExample.RequestScope request =
                new RequestAsyncExample.RequestScope("req-3", "tenant-a")) {
            try {
                endpoint.confirm(request, " ");
            } catch (IllegalArgumentException expected) {
                rejected = "bookingId must not be blank".equals(
                    expected.getMessage());
            }
        }
        check(rejected && executor.pending() == 0,
            "Invalid input must not enqueue work");
    }

    private static void failureIsVisibleThroughFuture() {
        QueuedExecutor executor = new QueuedExecutor();
        RequestAsyncExample.BookingEndpoint endpoint =
            endpoint(executor, (context, id) -> {
                throw new IllegalStateException("Audit unavailable");
            });
        CompletableFuture<Void> future;
        try (RequestAsyncExample.RequestScope request =
                new RequestAsyncExample.RequestScope("req-4", "tenant-a")) {
            future = endpoint.confirm(request, "BK-4");
        }

        executor.runNext();
        boolean failed = false;
        try {
            future.join();
        } catch (CompletionException expected) {
            Throwable cause = expected.getCause();
            failed = cause instanceof IllegalStateException
                && "Audit unavailable".equals(cause.getMessage());
        }
        check(failed, "Background failure must remain observable");
    }

    private static void backgroundDoesNotNeedAmbientThreadLocal() {
        QueuedExecutor executor = new QueuedExecutor();
        ThreadLocal<String> ambient = new ThreadLocal<>();
        List<String> seen = new ArrayList<>();
        RequestAsyncExample.BookingEndpoint endpoint =
            endpoint(executor, (context, id) -> {
                // Executing when the request's ThreadLocal is gone.
                check(ambient.get() == null,
                    "Worker must not depend on ambient request state");
                seen.add(context.tenantId() + ":" + id);
            });

        ambient.set("temporary-request-value");
        CompletableFuture<Void> future;
        try {
            try (RequestAsyncExample.RequestScope request =
                    new RequestAsyncExample.RequestScope(
                        "req-5", "tenant-a")) {
                future = endpoint.confirm(request, "BK-5");
            }
        } finally {
            ambient.remove();
        }

        executor.runNext();
        future.join();
        check(seen.equals(List.of("tenant-a:BK-5")),
            "Explicit snapshot must work without ThreadLocal");
    }

    private static void rejectedExecutorIsObservable() {
        Executor rejected = command -> {
            throw new RejectedExecutionException("Queue is full");
        };
        RequestAsyncExample.BookingEndpoint endpoint =
            endpoint(rejected, (context, id) -> {});

        boolean failed = false;
        try (RequestAsyncExample.RequestScope request =
                new RequestAsyncExample.RequestScope("req-6", "tenant-a")) {
            try {
                endpoint.confirm(request, "BK-6");
            } catch (RejectedExecutionException expected) {
                failed = "Queue is full".equals(expected.getMessage());
            }
        }
        check(failed, "Submission rejection must not be hidden");
    }

    public static void main(String[] args) {
        snapshotSurvivesRequestEnd();
        closedRequestCannotBeCaptured();
        differentRequestsRemainIsolated();
        invalidIdIsRejectedBeforeEnqueue();
        failureIsVisibleThroughFuture();
        backgroundDoesNotNeedAmbientThreadLocal();
        rejectedExecutorIsObservable();
        System.out.println("PASS: 7 request-context async checks");
    }
}
```

Compile and run:

```bash
javac RequestAsyncExample.java RequestAsyncCheck.java
java RequestAsyncCheck
```

Expected output:

```text
PASS: 7 request-context async checks
```

### 6.1. Meaning of each check

| Check | What is proven | Limitation |
| --- | --- | --- |
| `snapshotSurvivesRequestEnd` | Task running **after** request closes still uses the snapshot | Does not prove worker runs on a different thread in this test |
| `closedRequestCannotBeCaptured` | Closed scope cannot be used to spawn new work | Specific to the simulated `RequestScope` rule |
| `differentRequestsRemainIsolated` | Two tasks keep distinct tenant/request IDs | Does not replace authorization testing |
| `invalidIdIsRejectedBeforeEnqueue` | Bad input does not consume queue capacity | Does not validate all business rules |
| `failureIsVisibleThroughFuture` | Adapter error surfaces on the future | Production callers still need monitoring/retry policies |
| `backgroundDoesNotNeedAmbientThreadLocal` | After `ThreadLocal` cleanup, worker still has all data | Not an automated test for framework propagation |
| `rejectedExecutorIsObservable` | When executor rejects, caller learns work was not accepted | Does not fully simulate real overload |

Here `QueuedExecutor` spawns no new threads because the unit test's goal is to **control execution timing and context contents**, not benchmark performance or test the JDK scheduler. This is the advantage of injecting `Executor` via constructor instead of calling `Executors.new...` directly inside `BookingEndpoint`.

The checks explicitly throw `AssertionError` via `check(...)`, so `-ea` is not needed. The example calls `CompletableFuture.join()` on futures already completed by `runNext()`, avoiding hanging tests or `Thread.sleep(...)`.

## 7. DI, scope, and ownership when work runs on an executor

DI does not only choose the **executor type**, it must also define **who owns the executor and the dependencies used by workers**.

| Dependency | Appropriate scope in the example | Who creates/closes? |
| --- | --- | --- |
| `RequestScope` | Single request | Request layer creates/closes after handling the request |
| `TaskContext` | Single enqueue/task | Immutable snapshot, no `close()` needed |
| `BookingEndpoint` | Reusable if stateless per request | Managed by composition root/container |
| `BackgroundBookingService` | Shareable if collaborators satisfy concurrency rules | Supplied by composition root/container |
| `ExecutorService` | Usually shared per workload group | Application owner creates, bounds load, and shuts down |
| `AuditTrail` | Depends on adapter; shareable if thread-safe | Application owner/container manages clients/resources |
| Worker's connection/transaction | Per job/transaction | Worker or transaction layer manages per contract |

### 7.1. Do not turn a singleton into storage for request state

A shared service can be safe if it only holds suitable dependencies such as an executor, thread-safe adapters, and immutable policies. Conversely, if a service has a mutable `currentTenant` field overwritten on each request, concurrent requests overwrite one another.

```java
// COUNTEREXAMPLE: shared service, tenant mutated per request.
final class UnsafeBackgroundService {
    private String currentTenant;

    void accept(String tenantId) {
        currentTenant = tenantId;
    }
}
```

This snippet only illustrates the hazard of mutable state, not a full program. Instead of keeping request state in a singleton field, pass `TaskContext` as a **per-call parameter** and capture it in the task's runnable. Even that does not automatically make all adapters thread-safe: shared resources still require concurrency verification.

### 7.2. Worker lifetime is independent of HTTP request lifetime

Once a snapshot is extracted, the worker can run after the request returns a response. Still, the application must decide how to handle queued jobs during shutdown. A task running inside a process-local `ExecutorService` **has no durability guarantee if the process stops or crashes**.

If the business requires "once accepted, it must still complete even if the server restarts," consider **durable queues, outbox patterns, job stores, and retry/idempotency mechanisms**. In-memory Java tasks suit demos or workloads where losing in-flight jobs is acceptable by policy. Never treat a successful `execute(...)` call as proof that data is durably persisted.

## 8. Automatic context propagation: when is it useful, and when is it insufficient?

Some frameworks/runtimes provide mechanisms to propagate parts of context across framework-managed executors—such as trace/correlation metadata, security context, or request-related context. Yet **actual coverage must be verified per context type, runtime, and task creation method**.

Avoid blanket assumptions:

- Jakarta CDI having `@RequestScoped` does not mean every `CompletableFuture.runAsync(...)` automatically maintains request context. If a worker needs contextual beans, that context must be active/valid per runtime rules; extracting needed data beforehand is better whenever possible.
- In Spring, request scope or security context may be tied to the request/thread via proxies/holders. Hopping to a custom executor without configured propagation does not guarantee workers see the same context.
- `ThreadLocal` and MDC mainly attach metadata to threads. If logging context must be restored, set it inside a `try/finally` scope and restore/clear afterward so it never leaks to the next task.
- Even when a trace ID propagates successfully, that **does not mean** transactions, HTTP sessions, or access permissions were transferred and remain valid.

### 8.1. When MDC is needed for logging

You can write an adapter at the executor boundary: receive an immutable `TaskContext`, install correlation metadata before running the task, and clean up afterward. The code below is **pseudocode**, not Java SE:

```text
submit(taskContext, action):
    enqueue(() -> {
        previous = captureLoggingContext()
        try:
            installLoggingContext(taskContext.requestId)
            action()
        finally:
            restoreLoggingContext(previous)
    })
```

Do not pass the whole `HttpServletRequest` into this adapter. Keep logging context to **minimal data**, never logging tokens or sensitive details. If your system already has a suitable context propagation library, use it instead of rolling your own, while still testing cleanup and runtime behavior.

### 8.2. Distributed systems should carry context explicitly in messages

When a task runs in another process, no per-request Java objects can be passed directly. Messages should carry the job identifier, trace/correlation ID, tenant, or required business data under a versioned schema. Do not serialize a DI container's object graph into messages, and never treat the presence of a tenant ID as verified authorization.

Message payloads must be validated on the receiving side; permissions or booking state may need re-verification. If messages can be redelivered due to retries, workers need idempotency or deduplication strategies aligned with the delivery guarantees.

## 9. Errors and overload: enqueue-time choices differ from execution-time choices

Distinguish two failure moments:

1. **At task submission:** validate the request, capture context, and attempt to submit the runnable to the executor. May be rejected due to shutdown or load-limiting policies.
2. **At execution:** the worker calls the adapter and may fail due to business errors or external resources.

In the `CompletableFuture.runAsync(...)` example, runtime failures are recorded on the future; they do not automatically appear to the HTTP client if the caller already sent a response and discarded the future. Real applications need mechanisms to observe completion, emit metrics/logs appropriately, update job state, retry, or notify callers per protocol.

| Risk | Design countermeasure |
| --- | --- |
| Request ends before worker runs | Immutable snapshot before enqueue; hold no request-scoped beans |
| Thread pool reuses threads and leaks `ThreadLocal` | Do not rely on ambient context; clean up in `finally` if required |
| Context holds overly broad secrets | Pass only needed IDs/fields; enforce authorization at proper boundaries |
| Queue overload | Bound task count, rejection/backpressure policies, clear metrics |
| Task throws exception unobserved by caller | Monitor future or maintain job state/error channel |
| Worker re-runs on retry | Define idempotency and duplicate handling |
| Request transaction already closed | Worker uses an independent transaction with owner-managed commit/rollback |
| Shutdown while tasks remain running | Define draining, timeouts, cancellation, and cleanup |
| Job must survive restarts | Use durable job storage rather than an in-memory executor alone |

A note on **cancellation**: `CompletableFuture.cancel(...)` must not be assumed to automatically halt ongoing I/O tasks; actual stopping behavior depends on the implementation, interruption handling, and adapter contract. If the system needs job cancellation, build an explicit cooperative cancellation protocol.

## 10. Workflow for applying this in DI projects

1. **Identify request and worker boundaries.** Can the worker start after the response is sent? Could it run on another thread or process?
2. **List required data.** Keep only IDs and minimal values; never retain requests/sessions/transactions directly.
3. **Capture immutable `TaskContext` while the request is valid.** Validate types and consider security checks before queueing.
4. **Define the worker contract.** For example, `schedule(TaskContext, bookingId)` returning a future or job ID per business needs.
5. **Inject the executor and adapters via constructor.** Composition root/container decides pool type, scope, thread safety, and owner.
6. **Manage resources in the worker's scope.** Short-lived transactions/connections are opened and closed in the right place; never borrow expired request resources.
7. **Separate enqueue failures from execution failures.** Design rejection policies, completion tracking, retries, and accurate HTTP responses.
8. **Test in plain Java with a controllable executor.** Close the request before running tasks; assert no context leaks, future errors, input validation, and submission rejection.
9. **Add framework integration tests when using context propagation.** Confirm the exact context types and cleanup on a real runtime/worker pool.
10. **Determine required durability.** If jobs cannot be lost across restarts, use durable queues/job stores and idempotency.

### Practice exercise

A booking application has a controller receiving HTTP requests and injecting `@RequestScoped BookingRequestContext`, which holds `tenantId`, `requestId`, and an open transaction connection. The controller wants to send a confirmation email via `CompletableFuture.runAsync(...)` and return `202 Accepted` immediately.

Redesign it according to these questions:

1. **Which fields should be captured into a snapshot?** Should you pass the `BookingRequestContext` bean or connection directly?
2. **Who owns the executor?** If `EmailService` and `AuditService` share the pool, should they call `shutdown()` after each invocation?
3. **Does the worker need a new database transaction**, or can it keep using the request's closed transaction?
4. **When the executor rejects the enqueue**, should the HTTP response report "accepted" or report a task-acceptance failure per the defined protocol?
5. **If sending email fails after HTTP returns `202`**, how will the client or operators learn the outcome?
6. **If the server restarts right after `202`**, is the job guaranteed to survive? If required, what mechanism must be added?
7. **What framework-free unit test** proves that a task running after the request closes still has the correct tenant and request ID?

One solution direction: the controller validates preconditions, builds an immutable `TaskContext(tenantId, requestId)`, and passes the booking ID; the worker receives the proper sender/repository via DI and manages its own per-job transaction. The composition root owns the executor and decides shutdown. If durable delivery is required, use an outbox/job queue instead of keeping Runnables in memory; track job status and errors. Unit tests use a controllable queued executor; integration tests verify framework context propagation/transactions and real adapters.

**Key takeaway:** **Finishing an HTTP request does not mean background tasks have finished, and injecting a dependency does not keep its request scope alive forever.** Pass **minimal, immutable, validated context data** to workers; keep transactions and short-lived resources within the worker's own scope; supply executors and adapters through constructors from the composition root. Thus, Dependency Injection continues separating creation from usage even when execution crosses thread, request, or process boundaries.

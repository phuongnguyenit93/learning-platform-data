# Explicit Context Passing and the Limits of Thread-Bound State

## 1. A single request can span multiple threads

In a Java application, a request may travel from an HTTP handler to a service, get dispatched to an `ExecutorService`, continue across `CompletableFuture` stages, and finish on a different thread. Throughout that journey, components frequently need information such as **request ID**, **correlation ID**, **authenticated user**, or **processing deadline**.

A familiar shortcut is storing those values in a `ThreadLocal` to avoid passing them through method parameters. That shortcut is only safe under very specific conditions: data is bound to **a thread**, not automatically bound to **a request**. Once work moves onto a thread pool, callback, or async pipeline, the "one request = one thread" assumption usually breaks down.

In the **Concurrency and Asynchrony** chapter of the **Dependency Injection (DI)** module, we learn **explicit context passing** to ensure data travels with the work rather than accidentally riding along with whichever thread happens to run it. The core remains **Inversion of Control (IoC)**: services receive required dependencies via constructors, while **per-operation context** is passed as parameters at the execution boundary. This lesson practices in plain Java, combining composition root, scope/lifecycle management, and testing before adopting a DI container.

After this lesson, you will be able to:

1. Distinguish **object dependencies** from **per-operation context**.
2. Explain why `ThreadLocal` and `InheritableThreadLocal` do not automatically propagate context accurately across executors and async chains.
3. Design an immutable `RequestContext` and pass it across functions, lambdas, and `CompletableFuture`s.
4. Manage `ThreadLocal` cleanup, per-request resources, executor shutdown, and multithreaded sharing.
5. Test context passing using fakes and a synchronous executor, without a DI container or `sleep`.

## 2. Three distinct things: dependency, context, and thread state

Suppose an `OrderService` records orders and handles a request with ID `req-42`. There are three categories of information:

| Category | Examples | Lifetime and appropriate provisioning |
| --- | --- | --- |
| **Dependency** | `OrderRepository`, `AuditSink`, `Executor` | Created/supplied by composition root via constructor; can outlive many requests |
| **Request/operation context** | `requestId`, `actorId`, `startedAt` | Created at the request boundary and passed into each relevant operation |
| **Thread state** | Values stored in `ThreadLocal`, thread name, interrupt flag | Bound to the executing thread; does not automatically follow request logic across thread hops |

The word "inject" can be misleading: **constructor injection** supplies the collaborators a service needs throughout its lifetime. **Explicit context passing** usually happens via method parameters because context changes with every request.

```java
final class OrderService {
    private final OrderRepository repository; // stable dependency

    OrderService(OrderRepository repository) {
        this.repository = java.util.Objects.requireNonNull(repository);
    }

    void place(RequestContext context, String orderId) {
        repository.save(context, orderId);
    }
}
```

This snippet is an **API sketch**; `OrderRepository` and `RequestContext` will be defined completely in Section 5. The key structure is: the repository is injected in the constructor, whereas the context accompanies each `place(...)` call. That prevents a singleton service from holding onto the first request's ID and accidentally reusing it on later requests.

### 2.1. Context is not a "bag for everything"

A good `RequestContext` holds only the information needed across the steps of **one operation**, with clear semantics. Do not turn it into a `Map<String, Object>` used to pass every repository, HTTP client, connection, callback, and mutable object. Doing so hides dependencies and obscures resource ownership boundaries.

In this lesson, the context carries `requestId`, `actorId`, and `startedAt`. These values are fixed at the start of the request. They are not a "complete security context"; sensitive data and permissions must be verified by trusted authentication/authorization mechanisms.

## 3. How `ThreadLocal` works and where its limits lie

`ThreadLocal<T>` provides a separate slot for each thread accessing the same `ThreadLocal` instance. If Thread A calls `set("A")` and Thread B calls `set("B")`, each thread's `get()` sees its respective value. This is **per-thread isolation**, not a parameter-passing mechanism or per-request scope.

### 3.1. Values do not automatically move to worker threads

The following example uses standard `ThreadLocal` (not `InheritableThreadLocal`):

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public final class ThreadLocalDemo {
    private static final ThreadLocal<String> REQUEST_ID = new ThreadLocal<>();

    public static void main(String[] args) throws Exception {
        ExecutorService worker = Executors.newSingleThreadExecutor();
        try {
            REQUEST_ID.set("req-42"); // Written on the main thread.
            try {
                String seen = worker.submit(() -> {
                    return REQUEST_ID.get();
                }).get();
                System.out.println("main: " + REQUEST_ID.get());
                System.out.println("worker: " + seen);
            } finally {
                REQUEST_ID.remove();
            }
        } finally {
            worker.shutdown();
        }
    }
}
```

Typical output of this program:

```text
main: req-42
worker: null
```

**Reason:** the worker is a different thread that never called `REQUEST_ID.set("req-42")`. Calling `submit` dispatches **work** to the executor without automatically copying ordinary `ThreadLocal` values.

If the worker previously processed a request and failed to clear `ThreadLocal`, `get()` could return **a stale value** instead of `null`. That case is even worse: logs, traces, or business logic can get attributed to the wrong request.

### 3.2. Thread pool reuse: cross-request data leaks

A thread pool worker can execute:

```text
Thread "worker-1":
  Task A: REQUEST_ID.set("req-A"); finishes but forgets remove()
  Task B: does not set REQUEST_ID; REQUEST_ID.get() -> "req-A"
```

This is **context contamination**. Request B has nothing to do with Request A, yet inherits its value because the worker thread was reused.

If you genuinely must use `ThreadLocal` within a synchronous execution scope, manage it at minimum with this pattern:

```java
private static final ThreadLocal<String> REQUEST_ID = new ThreadLocal<>();

static void handleOnCurrentThread(String requestId, Runnable work) {
    REQUEST_ID.set(requestId);
    try {
        work.run();
    } finally {
        REQUEST_ID.remove();
    }
}
```

The snippet above is a fragment inside a class. `finally` runs even if `work.run()` throws an exception, clearing the value before the thread picks up the next task. However, **clearing in `finally` does not propagate context across other threads**. Whenever there is an async handoff, context must be handled explicitly at the work-transfer boundary.

If code has nested `ThreadLocal` scopes, calling `remove()` unconditionally can wipe out an outer scope's value. When nesting intentionally, you must **save and restore the previous value** per contract—which makes implicit context passing even more complex.

### 3.3. `InheritableThreadLocal` does not solve thread pools either

`InheritableThreadLocal` can copy values from a parent thread to a child thread **when the child thread is created**, per Java's inheritance mechanism. It does not ensure context snapshots are refreshed **each time a task is submitted**. In thread pools, workers are typically created once and reused:

- New tasks may run on a thread created long before.
- Inherited values may reflect **values from thread creation time**, not the current request.
- Another task might overwrite local state and fail to restore it.

Even where a thread-per-task model fits, implicit inheritance makes data flow hard to trace. Do not use `InheritableThreadLocal` as a default request-context mechanism for executors.

### 3.4. `CompletableFuture` does not guarantee execution on a fixed thread

`CompletableFuture` methods have differing scheduling rules:

- `supplyAsync(task, executor)` dispatches the task to the specified executor.
- `thenApply(...)` without the `Async` suffix may run on the thread that completed the previous stage or another thread participating in completion per `CompletableFuture` rules; never rely on a specific thread.
- `thenApplyAsync(fn)` without an executor typically uses the default asynchronous execution facility (often `ForkJoinPool.commonPool()` under standard conditions).
- `thenApplyAsync(fn, executor)` dispatches that stage to the specified executor.

Consequently, setting a value in an HTTP thread's `ThreadLocal` does not mean any of these stages will see it. **Every asynchronous boundary must be inspected**, especially when frameworks or libraries schedule callbacks.

## 4. Explicit context passing: design principles

Instead of letting inner code read a hidden variable:

```java
// Should not be the sole way to identify the current request:
String requestId = RequestIds.CURRENT.get();
```

accept context via the API:

```java
void audit(RequestContext context, String event) {
    auditSink.record(context, event);
}
```

**Context travels with the call**, independent of threads. When creating an async task, the lambda can capture a reference to the request's **immutable** context object:

```java
CompletableFuture.supplyAsync(
    () -> repository.save(context, orderId),
    executor
);
```

The lambda captures `context` and `orderId` when the task is constructed. Even if the executor dispatches the task to another thread, both references travel with the lambda as ordinary Java data. **Capturing a reference does not deep-copy**: if the context holds mutable objects, races remain possible. An **immutable snapshot** is therefore much easier to reason about.

### 4.1. Choosing fields with clear semantics

| Field | Purpose | Notes |
| --- | --- | --- |
| `requestId` / `correlationId` | Correlate steps/logs of an operation | Assigned at ingress; never treat as authorization proof |
| `actorId` | Identify the authenticated principal | Must originate from a trusted source; never trust arbitrary client parameters |
| `startedAt` / `deadline` | Observe start time, enforce time budgets | Use immutable time types; handle timeouts/cancellation explicitly |
| `locale` | Format content per request | Never store as mutable global state |
| `traceId` | Link operations in distributed tracing | May require a tracing library to propagate across external boundaries |

Not every field belongs in every context. Keep only what the workflow actually needs; avoid placing tokens, passwords, sensitive data, or references to short-lived resources into objects that outlive the request.

### 4.2. Immutable context does not mean everything inside is thread-safe

A class with `final String` and `final Instant` fields is easy to share safely because those values are immutable. Yet `final List<String>` fixes only the reference to the list, **not** preventing mutations to list contents. If lists or maps are needed in context, capture an immutable copy at the boundary (`List.copyOf`/`Map.copyOf` on suitable Java versions) and ensure elements themselves are safe.

## 5. Complete example: context flowing across two async stages

We build a simulated order-processing app. `AsyncOrderService` has three dependencies:

- `OrderProcessor` handles business logic.
- `AuditSink` records observability events.
- `Executor` decides where work runs.

These three dependencies belong to the service's lifetime and are **injected via constructor**. `RequestContext` is created **per request** and passed into `submit(...)`.

### 5.1. Object graph and execution flow

```mermaid
flowchart TB
    Root["Composition root"]
    Executor["ExecutorService: owner = root"]
    Processor["OrderProcessor"]
    Audit["AuditSink"]
    Service["AsyncOrderService"]
    Context["Immutable RequestContext"]
    A["Stage A: process(context, orderId)"]
    B["Stage B: audit(context, result)"]

    Root -->|"creates"| Executor
    Root -->|"creates"| Processor
    Root -->|"creates"| Audit
    Root -->|"constructor injection"| Service
    Service -.->|"uses"| Executor
    Service -.->|"uses"| Processor
    Service -.->|"uses"| Audit
    Root -->|"passes to submit()"| Context
    Context --> A
    Context --> B
    Service --> A
    A -->|"CompletableFuture"| B
```

**Note:** context does not go into the service's constructor. One `AsyncOrderService` instance can handle many independent requests; each `submit` receives its own context.

### 5.2. `App.java` running on Java 11+

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

// Per-request data: immutable and holds no closeable resources.
final class RequestContext {
    private final String requestId;
    private final String actorId;
    private final Instant startedAt;

    RequestContext(String requestId, String actorId, Instant startedAt) {
        this.requestId = requireText(requestId, "requestId");
        this.actorId = requireText(actorId, "actorId");
        this.startedAt = Objects.requireNonNull(startedAt, "startedAt");
    }

    String requestId() {
        return requestId;
    }

    String actorId() {
        return actorId;
    }

    Instant startedAt() {
        return startedAt;
    }

    private static String requireText(String value, String name) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(name + " must not be blank");
        }
        return value;
    }
}

// Business collaborator: context is passed explicitly.
interface OrderProcessor {
    String process(RequestContext context, String orderId);
}

final class DemoOrderProcessor implements OrderProcessor {
    @Override
    public String process(RequestContext context, String orderId) {
        return "accepted:" + orderId + " by " + context.actorId()
             + " (" + context.requestId() + ")";
    }
}

interface AuditSink {
    void record(RequestContext context, String event);
}

final class AsyncOrderService {
    private final OrderProcessor processor;
    private final AuditSink audit;
    private final Executor executor;

    AsyncOrderService(
            OrderProcessor processor,
            AuditSink audit,
            Executor executor) {
        this.processor = Objects.requireNonNull(processor, "processor");
        this.audit = Objects.requireNonNull(audit, "audit");
        this.executor = Objects.requireNonNull(executor, "executor");
    }

    CompletableFuture<String> submit(RequestContext context, String orderId) {
        Objects.requireNonNull(context, "context");
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("orderId must not be blank");
        }

        // Stage 1 runs on executor; lambda captures this call's context.
        CompletableFuture<String> processed = CompletableFuture.supplyAsync(
            () -> {
                audit.record(context, "order.start:" + orderId);
                return processor.process(context, orderId);
            },
            executor
        );

        // Stage 2 may run on another thread, yet still receives the right context.
        return processed.thenApplyAsync(result -> {
            audit.record(context, "order.success:" + orderId);
            return result;
        }, executor);
    }
}

public final class App {
    public static void main(String[] args) throws InterruptedException {
        // Composition root owns the executor and long-lived dependencies.
        ExecutorService workers = Executors.newFixedThreadPool(2);
        try {
            OrderProcessor processor = new DemoOrderProcessor();
            AuditSink audit = (context, event) ->
                System.out.println(context.requestId() + " | " + event
                    + " | thread=" + Thread.currentThread().getName());
            AsyncOrderService service =
                new AsyncOrderService(processor, audit, workers);

            Clock clock = Clock.systemUTC();
            RequestContext first = new RequestContext(
                "req-101", "user-A", Instant.now(clock));
            RequestContext second = new RequestContext(
                "req-102", "user-B", Instant.now(clock));

            CompletableFuture<String> a = service.submit(first, "O-101");
            CompletableFuture<String> b = service.submit(second, "O-102");

            // Owner waits for tasks to finish before closing the executor.
            CompletableFuture.allOf(a, b).join();
            System.out.println(a.join());
            System.out.println(b.join());
        } finally {
            workers.shutdown();
            if (!workers.awaitTermination(10, TimeUnit.SECONDS)) {
                workers.shutdownNow();
            }
        }
    }
}
```

Compile and run:

```bash
javac App.java
java App
```

Output may look like:

```text
req-101 | order.start:O-101 | thread=pool-1-thread-1
req-102 | order.start:O-102 | thread=pool-1-thread-2
req-101 | order.success:O-101 | thread=pool-1-thread-2
req-102 | order.success:O-102 | thread=pool-1-thread-1
accepted:O-101 by user-A (req-101)
accepted:O-102 by user-B (req-102)
```

Thread names and **the order of audit lines can vary** between runs; never write tests depending on a specific scheduling order. Nevertheless, every event always uses **the corresponding context's `requestId`** because the context is a captured parameter, not a lookup from the worker's `ThreadLocal`.

### 5.3. Identifying exactly where DI and context passing occur

1. `App.main` creates `ExecutorService`, `OrderProcessor`, and `AuditSink`: this is **dependency wiring**.
2. `new AsyncOrderService(processor, audit, workers)` is **constructor injection**; the service never creates its own thread pool or queries a container.
3. `new RequestContext(...)` happens **per call**; two distinct requests get two distinct contexts.
4. `submit(context, orderId)` passes the context data into both lambdas; whichever thread executes them, each lambda holds the right reference.
5. `App.main` waits for `CompletableFuture.allOf(...).join()` before shutting down the executor to avoid closing it while tasks still need it.

**Important contract:** the example considers `process` successful when it returns a `String`, then records a success audit. If `process` throws an exception, the `thenApplyAsync` stage **does not run** and the future completes exceptionally. Failure auditing, cancellation, retries, or timeouts are additional requirements that must be designed explicitly; the example does not implicitly claim to handle them.

## 6. Context and resource lifecycles in async processing

Do not interpret "passing context" as "everything in the request is allowed to live forever." Values like `String requestId` and `Instant startedAt` can live in an immutable snapshot to run later; resources like `Connection`, `InputStream`, or transactions generally **cannot** be held arbitrarily after the request finishes.

```text
T0: HTTP handler opens transaction/request scope
T1: handler submits async task; task captures RequestContext
T2: handler returns; transaction or request scope closes
T3: task runs and uses RequestContext -> valid if context holds only durable data
T4: task uses old Connection from context -> potential use-after-close
```

Therefore:

- **Pass only necessary data** across async boundaries; prefer immutable data or snapshots.
- **Never stuff request-scoped resources into long-lived contexts.** If a task truly needs a connection, create or borrow one within the task's own scope per contract.
- **Define the executor's owner.** In the example, the composition root creates and shuts down `ExecutorService`; `AsyncOrderService` only borrows `Executor` and never calls `shutdown()`.
- **Coordinate shutdown.** Stop accepting new tasks, wait for or cancel running tasks per policy, then close the dependencies they use.
- **Enforce deadlines explicitly.** A deadline is just data; checking the deadline and executing cancellation/timeouts are separate behaviors that do not happen automatically just because a context has a `deadline` field.

### 6.1. Note: `shutdownNow()` does not guarantee all tasks stop immediately

`ExecutorService.shutdownNow()` attempts to interrupt running tasks and returns tasks that have not started; if a task ignores interrupts or is inside a library call that does not respond to interrupts, it may keep running. `App` only illustrates basic shutdown. A real server needs timeout policies, completion tracking, and proper resource lifetimes rather than assuming calling `shutdownNow()` safely released everything.

### 6.2. Security context: explicit yet trustworthy

Passing `actorId` in an informational object **does not authenticate the principal**. In a real system, the ingress layer must authenticate and construct a trusted context; business services still must authorize sensitive operations. Never treat arbitrary client-sent IDs as authorization proof, and never print tokens/credentials into audit logs "just to pass them along."

In particular, when a task runs asynchronously after the HTTP request ends, a framework security context tied to the request/thread may no longer be valid. Pass **minimal verified information** appropriate for the task, or re-establish security context via a framework-supported mechanism and check permissions at the proper boundary.

## 7. Testing context passing without a real thread pool

Because `Executor` is injected via constructor, we can supply an executor that runs directly on the test thread:

```java
Executor direct = Runnable::run;
```

This executes `supplyAsync(..., direct)` and `thenApplyAsync(..., direct)` immediately upon submission, making unit tests **deterministic** without `sleep` or scheduling races. We still verify the context-passing API contract, while real thread scheduling is verified in separate integration tests if needed.

Create **`AppTest.java`** in the same directory as `App.java`:

```java
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletionException;
import java.util.concurrent.Executor;

public final class AppTest {
    public static void main(String[] args) {
        testExplicitContextAndOrder();
        testFailureSkipsSuccessStage();
        System.out.println("PASS");
    }

    static void testExplicitContextAndOrder() {
        List<String> calls = new ArrayList<>();
        Executor direct = Runnable::run;

        OrderProcessor fake = (context, orderId) -> {
            calls.add("process:" + context.requestId()
                    + ":" + context.actorId() + ":" + orderId);
            return "accepted:" + orderId;
        };
        AuditSink audit = (context, event) ->
            calls.add("audit:" + context.requestId() + ":" + event);
        AsyncOrderService service = new AsyncOrderService(fake, audit, direct);

        RequestContext first = new RequestContext(
            "req-A", "actor-A", Instant.parse("2025-01-01T00:00:00Z"));
        RequestContext second = new RequestContext(
            "req-B", "actor-B", Instant.parse("2025-01-01T00:00:01Z"));

        check("accepted:O-1".equals(service.submit(first, "O-1").join()),
              "wrong first result");
        check("accepted:O-2".equals(service.submit(second, "O-2").join()),
              "wrong second result");

        List<String> expected = List.of(
            "audit:req-A:order.start:O-1",
            "process:req-A:actor-A:O-1",
            "audit:req-A:order.success:O-1",
            "audit:req-B:order.start:O-2",
            "process:req-B:actor-B:O-2",
            "audit:req-B:order.success:O-2"
        );
        check(calls.equals(expected), "wrong context/order: " + calls);
    }

    static void testFailureSkipsSuccessStage() {
        List<String> events = new ArrayList<>();
        OrderProcessor failing = (context, orderId) -> {
            throw new IllegalStateException("simulated failure");
        };
        AuditSink audit = (context, event) -> events.add(event);
        AsyncOrderService service =
            new AsyncOrderService(failing, audit, Runnable::run);
        RequestContext context = new RequestContext(
            "req-C", "actor-C", Instant.parse("2025-01-01T00:00:02Z"));

        try {
            service.submit(context, "O-3").join();
            throw new AssertionError("expected exceptional completion");
        } catch (CompletionException expected) {
            check(expected.getCause() instanceof IllegalStateException,
                  "wrong failure cause");
        }
        check(events.equals(List.of("order.start:O-3")),
              "success stage ran after failure: " + events);
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
```

Run:

```bash
javac App.java AppTest.java
java AppTest
```

Expected output:

```text
PASS
```

This is a unit test for the **context-handling contract**; it does not prove real worker threads switch, cancel, or preserve resources properly at shutdown. Those properties need separate tests (such as integration tests with test-created controlled executors using barriers/latches instead of sleep).

### 7.1. What else to test when using a thread pool?

| Goal | Suggested testing approach |
| --- | --- |
| Two concurrent requests do not mix context | Submit two tasks with distinct contexts; record events keyed by requestId |
| No dependence on caller's `ThreadLocal` | Set different values on caller and worker; assert output still matches parameters |
| `ThreadLocal` cleanup in legacy adapter code | Run two sequential tasks on the same worker; assert the second sees no stale value |
| Shutdown does not close dependencies prematurely | Use `CountDownLatch` to coordinate an active task and teardown order |
| Failures propagate through futures | Fake processor throws exception; verify cause and skipped success stages |
| Cancellation/timeout honors contract | Separately test the gap between future cancellation, task interruption, and real background work state |

Avoid `Thread.sleep(100)` to "wait for threads to run": scheduling timings vary across machines and CI. `CountDownLatch`, `CyclicBarrier`, or fake executors control execution schedules more deterministically.

## 8. When forced to work with a library's `ThreadLocal`/MDC

In practice, a logging library may use **MDC (Mapped Diagnostic Context)** to attach request IDs to log lines, or a framework may use thread-bound transaction/security contexts. You cannot always modify library APIs to pass everything explicitly.

In that case, build an **adapter at the async boundary**:

1. Capture a **snapshot** of values needing transfer at submission time.
2. Inside the worker, set thread-local state from the snapshot before invoking the task.
3. Run the task inside `try`.
4. Inside `finally`, **restore the previous thread-local state** or remove it per contract, even if the task throws.
5. Never use MDC values as business data or authorization proof; primary data should still be passed explicitly wherever possible.

### 8.1. Example wrapper for a specific `ThreadLocal`

This helper illustrates bridging legacy code using `ThreadLocal<String>`. It **does not replace** passing `RequestContext` through APIs, and does not automatically apply to any other `ThreadLocal`.

```java
import java.util.Objects;

final class LegacyRequestId {
    static final ThreadLocal<String> CURRENT = new ThreadLocal<>();

    static Runnable wrap(Runnable task, String requestId) {
        Objects.requireNonNull(task, "task");
        Objects.requireNonNull(requestId, "requestId");

        return () -> {
            String previous = CURRENT.get();
            CURRENT.set(requestId);
            try {
                task.run();
            } finally {
                if (previous == null) {
                    CURRENT.remove();
                } else {
                    CURRENT.set(previous);
                }
            }
        };
    }
}
```

When submitting:

```java
executor.execute(
    LegacyRequestId.wrap(
        () -> legacyLibraryCall(),
        context.requestId()
    )
);
```

These two snippets are fragments: `executor`, `context`, and `legacyLibraryCall()` are supplied by the caller. Context must be captured **before** the task crosses the boundary. The wrapper establishes a temporary scope and restores the prior value on the worker, avoiding clobbering state managed by outer code.

**Important limitation:** the wrapper covers only **the wrapped task**. If `legacyLibraryCall()` spawns another future or submits to a different executor without wrapping, context is lost again. In apps with MDC, transactions, and security contexts, each has its own lifecycle/propagation rules; do not write a "copy all ThreadLocals" wrapper without understanding which data is valid and safe to transfer.

### 8.2. Thread-bound transactions cannot be "transferred" just by re-setting an ID

A real transaction is tied to a connection and framework-specific state, not just a request ID in a `ThreadLocal`. Copying an ID to a worker does not enlist that worker in the same transaction. Passing an open connection/transaction directly to an async task can also violate thread confinement or resource scoping. Design proper transaction boundaries (such as starting a new transaction inside the task if business logic allows) rather than faking propagation.

## 9. Alternatives and when to use them

| Mechanism | Useful when | Limitations to remember |
| --- | --- | --- |
| **Explicit `RequestContext` parameter** | Multi-step business flows needing consistent context | Longer method signatures; keep context small and meaningful |
| **Constructor injection** | Supplying `Repository`, `Executor`, `AuditSink` across many calls | Do not inject request context into a singleton |
| **`ThreadLocal`** | Synchronous scope tightly bound to one thread/library adapter | Does not follow async tasks automatically; must clear in `finally` |
| **`InheritableThreadLocal`** | Narrow cases spawning fresh child threads with clear inheritance contract | Unsuitable as per-submission context propagation for pools |
| **Executor wrapper/context decorator** | Bridging thread-bound libraries like MDC | Must capture/restore properly; does not cover nested async automatically |
| **Framework context propagation** | Apps integrating logging/tracing/reactive stacks | Depends on framework, version, and execution boundaries |
| **Scoped/structured concurrency mechanisms** | Projects on JDKs/frameworks supporting structured scopes | Semantics, availability, and propagation vary; does not replace ownership |

Reactive platforms may offer **per-signal-chain contexts** instead of thread-bound ones. That solves part of metadata propagation, yet still requires clear boundaries, data validation, and lifecycle control. Likewise, tracing tools propagate trace context across APIs or protocols, which does not mean all business data propagates automatically.

## 10. Common design mistakes

| Symptom | Cause/risk | Fix |
| --- | --- | --- |
| Singleton service stores `currentRequestId` in a mutable field | Concurrent requests overwrite each other | Pass context via parameters; keep service stateless |
| Setting `ThreadLocal` on HTTP thread then calling `supplyAsync` | Worker runs on another thread and misses context | Capture immutable context in task or use explicit propagation adapter |
| Forgetting `remove()` after task finishes | Worker reuses stale request data | `try/finally`, restore previous value for nested scopes |
| Using `InheritableThreadLocal` to "fix" an executor | Copies at thread creation, not per task | Pass per task or use framework mechanism with proper contract |
| Assuming `thenApply` runs on the previous stage's thread | No fixed-thread guarantee | Pass data via parameters; supply explicit executor if needed |
| Capturing a mutable `HashMap` context | Races, inconsistent snapshots | Create immutable object/snapshot before submitting |
| Putting DB connection/transaction into context for later async use | Resource may be closed or non-thread-safe | Isolate task scope; open appropriate resources inside task |
| Injecting `RequestContext` directly into singleton | Retains one request's context across requests | Constructor-inject stable dependencies; pass context to methods |
| Service calls `Executors.newFixedThreadPool` and never shuts down | Hidden ownership, thread leaks | Root supplies executor and manages lifecycle |
| Testing async with `sleep` | Flaky and timing-dependent | Direct executor, latches/barriers, fakes |
| Logging raw tokens/PII inside context | Sensitive data exposure | Pass/log only required metadata and enforce access control |
| Copying MDC and assuming transactions transferred too | Thread-bound contexts have distinct semantics | Handle each type per library/framework contract |

## 11. Self-check exercises

**Exercise 1 — Trace by thread.** A servlet filter calls `CURRENT_USER.set(userId)`, then a controller submits a task to a fixed thread pool. The task calls `CURRENT_USER.get()`. Under what circumstances is the result `null`, the wrong user, or the right user?

*Hint:* It depends on the state of the **worker thread**, not the caller's user. `null` if the worker never set it, a stale value if the worker retained state, and the right value only if an explicit mechanism set it on the worker. Getting the right result by accident is no guarantee.

**Exercise 2 — Fix the API.** Given `InvoiceService.process(String invoiceId)` internally reading `RequestContextHolder.current()`, change the signature so the caller passes context while keeping `InvoiceRepository` via constructor.

*Hint:* `InvoiceService(InvoiceRepository repo)` and `process(RequestContext context, String invoiceId)`. Do not put request context into a field on the singleton service.

**Exercise 3 — Two stages.** `CompletableFuture.supplyAsync` runs a processor, then `thenApplyAsync` writes audit on a different executor. How do you ensure both steps share the same correlation ID?

*Hint:* Capture an immutable context object in both lambdas. If the audit adapter requires MDC, wrap separately at the appropriate executor boundary.

**Exercise 4 — Clearing `ThreadLocal`.** A task throws an exception before calling `CURRENT.remove()`; the thread later serves another request. Rewrite the code so no value leaks.

*Hint:* Wrap the work in `try/finally`; if nested scopes exist, save and restore the prior value.

**Exercise 5 — Expired resource.** A handler opens a per-request connection and captures it in a `CompletableFuture` lambda; the handler exits before the lambda uses it. Identify the cause and a new ownership plan.

*Hint:* Pass metadata/snapshot instead of a borrowed connection; open the resource within the task's scope, or restructure to wait for completion before closing the owner.

**Exercise 6 — Deterministic test.** Write a test for `AsyncOrderService` passing two contexts with distinct request IDs, verifying each processor and audit call without sleep.

*Hint:* Inject `Runnable::run` as an `Executor` in the unit test, then assert the ordered list of recorded events deterministically.

**Exercise 7 — Tracing vs. authorization.** A request carries `X-Actor-Id` and `X-Trace-Id` headers. Can both values be treated the same way in business processing?

*Hint:* Trace ID is observability metadata needing validation/abuse prevention; actor ID for authorization must come from a trusted authentication mechanism, never verbatim from arbitrary client headers.

## 12. Checklist before introducing asynchronous processing

1. **Which dependencies are stable?** Are repositories, executors, and loggers injected via constructor?
2. **Which context is per-request?** Are needed fields passed explicitly via parameters?
3. **Is the context immutable?** Does it hold any mutable `Map` or request-scoped resource?
4. **Has every async boundary been checked?** `supplyAsync`, `thenApplyAsync`, framework callbacks, nested tasks?
5. **Is there any `ThreadLocal` reliance?** If so, what code sets/restores/removes it, and is it scoped to the task?
6. **Do MDC/tracing/security propagation match contracts?** Are logging metadata and authorization proof kept strictly separate?
7. **Does scope/ownership span task execution time?** Could a connection close or executor shut down too early?
8. **Have failure/cancellation/timeout been designed?** Do success, failure, and cancellation trigger appropriate cleanup and auditing?
9. **Are there explicit tests using fakes/direct executors?** Do tests avoid relying on random scheduling?
10. **Are thread-hopping integration tests added when needed?** Use latches/barriers instead of sleep to control races.

## 13. Key takeaways

**`ThreadLocal` is bound to a thread; request context is bound to work.** In thread pools and async processing, those two scopes are not identical. Cross-stage communication becomes clearer and safer when carrying **a small, immutable `RequestContext` passed via parameters**, rather than relying on hidden thread state.

**Constructor injection** still serves stable dependencies such as processors, audit sinks, and executors; the **composition root** creates and manages their lifecycles. Per-request context is created at ingress and passed through async functions/lambdas. Whenever working with MDC or legacy `ThreadLocal`-based APIs, isolate it in an adapter with explicit capture/restore rules and `finally` cleanup.

These principles form the foundation of DI and IoC in concurrent Java systems: **separate using dependencies from creating/wiring objects**, and separate **the data of an operation** from **the thread that happens to execute it**. When moving to a DI container or async framework, scope boundaries, ownership, concurrency, and testing must still be designed explicitly.

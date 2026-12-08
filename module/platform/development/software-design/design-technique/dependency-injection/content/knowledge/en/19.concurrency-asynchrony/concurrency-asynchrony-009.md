# Testing State Leaks Across Requests and Concurrent Tasks

In **Dependency Injection (DI)**, a service may receive repositories, HTTP clients, or task processors via constructor and be managed by the composition root or DI container as a **singleton**. This avoids repeated infrastructure setup, yet does not mean the service may store **data belonging to one request** in a field and reuse it across requests.

Imagine two requests arriving close together: Request A belongs to tenant A, Request B to tenant B. The service receives A, writes `currentTenant = "A"` into a field, and creates an async task. Before Task A runs, the service receives B and changes the field to `"B"`. When Task A reads the field, it can pick up tenant B. This bug is not fixed merely by constructor injection or letting a container manage the service's lifecycle.

This lesson belongs to the **Concurrency and Asynchrony** chapter of the **Dependency Injection / Inversion of Control (IoC)** module. The focus is **tests that reliably expose state leaks across requests, jobs, and concurrent tasks**, rather than hoping a stress test randomly hits the faulty interleaving. We use **plain Java 17**, then connect to request scope, providers, executors, and lifecycles in DI containers.

After this lesson, you will be able to:

- Distinguish **legitimately shared state** from **per-request-only state**.
- Identify leak paths: singleton fields, async closures reading mutable fields, uncleaned `ThreadLocal`s, and scope mismatches.
- Write tests with **controlled execution order** to reproduce leaks without `Thread.sleep()`.
- Use `ExecutorService`, `CompletableFuture`, and timeouts to test concurrent tasks realistically without hanging forever.
- Verify scope boundaries, `ThreadLocal` cleanup, and resource ownership after tasks finish.
- Redesign with immutable request data, explicit parameters, constructor injection, and an appropriate composition root.
- Explain test limitations: passing once does not prove a program is completely thread-safe.

## 1. What does a state leak mean?

In this context, a **state leak** happens when data intended to affect only request/task A is read, written, or used by request/task B outside permitted boundaries.

Examples of data that normally must stay isolated:

- `tenantId` or data-partitioning key of each request.
- Authentication details, permissions, and current user.
- Request ID, correlation ID, locale, or timezone of a request.
- Result buffers, error lists, and processing progress of individual jobs.
- Units of work, sessions, or contexts managing mutable entities.
- Temporary configuration applying only to a single execution.

**Not all sharing is wrong.** A `DataSource` or thread-safe HTTP client can be shared; immutable configuration can be injected into many services. The problem occurs when a shared object holds and mutates data **whose ownership boundary is shorter** than its own.

| Object/state | Usually appropriate scope | Notes |
| --- | --- | --- |
| Immutable application config | Application scope | Contains no per-request mutable data |
| HTTP client with shareable API | Application scope | Verify implementation thread safety and shutdown |
| `RequestContext` holding tenant/request ID | Per request or passed by value | Never retain an old request's target in a singleton |
| `WorkUnit` holding mutating entities | Per unit of work | Clear commit/discard rules; do not share arbitrarily across tasks |
| Result buffer for a single report export | Per job/invocation | Never place in a singleton field written by multiple jobs |
| `ExecutorService` | Usually owned by application runtime | Consumers use it; owner handles shutdown |

**DI scope governs how long a dependency instance is reused.** It does not automatically decide which data may be stored in fields. Even if a singleton has a `final` field pointing to a mutable object, that object's contents can still be modified across calls.

## 2. Common leak path: a shared field across requests

Consider a service with async processing:

~~~java
// Illustrates a faulty design, not a standalone program.
final class UnsafeHandler {
    private final Executor executor;
    private String currentTenant;

    UnsafeHandler(Executor executor) {
        this.executor = executor;
    }

    CompletableFuture<String> handle(Request request) {
        currentTenant = request.tenantId();

        return CompletableFuture.supplyAsync(
                () -> "Tenant: " + currentTenant, executor);
    }
}
~~~

`currentTenant` is state for **the current call** yet is stored on **the service instance**. If that instance is shared, another call can overwrite it before the lambda executes.

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant S as Singleton service
    participant Q as Executor queue
    participant B as Request B
    A->>S: handle(A)
    S->>S: currentTenant = A
    S->>Q: enqueue task A
    B->>S: handle(B)
    S->>S: currentTenant = B
    S->>Q: enqueue task B
    Q->>S: task A reads currentTenant
    Note over S: May read B instead of A
    Q->>S: task B reads currentTenant
~~~

In Java, tasks may run **early, late, or concurrently** depending on the executor. Thus the bug easily "disappears" in a debugger or when tests send only one request at a time.

### Why don't `volatile` or `synchronized` necessarily solve the root issue?

- Making `currentTenant` `volatile` addresses part of **cross-thread visibility**, yet does not turn a shared field into per-request data. Once B overwrites it, A can still read B.
- `AtomicReference<String>` ensures reference operations follow atomicity/visibility rules, yet **provides no per-request isolation**.
- `synchronized` around only the field assignment is also insufficient if the lambda reads the field **after releasing the lock**.
- Locking across the entire processing chain (including waiting for tasks) serializes requests, kills concurrency, and risks deadlocks. It is not the default cure for a flawed scope design.

**Better fix** when tenant ID is just input data: pass or capture it as an **immutable local variable per task**, so the lambda never reads a shared field again.

~~~java
// Illustrates safer data boundaries.
CompletableFuture<String> handle(Request request) {
    String tenantId = request.tenantId();
    return CompletableFuture.supplyAsync(
            () -> "Tenant: " + tenantId, executor);
}
~~~

The `tenantId` variable is captured for this call. It does not change when the service receives another request. However, if the lambda captures a **mutable object** that another request mutates, leaks can still occur; verify immutability and ownership of all captured data.

## 3. Testing race conditions: control the schedule, don't rely on luck

A typical test spawns many threads for thousands of iterations and checks outcomes. It can find bugs, yet has limitations:

- If scheduling misses the faulty overlap, the test passes despite the bug.
- Using `Thread.sleep(100)` makes outcomes depend on machine speed, CPU, debugger, and CI.
- A bug appearing once in thousands of runs is hard to reproduce.
- Without test timeouts, a stuck task can hang the pipeline.

Combine two groups:

1. **Targeted interleaving tests:** force the order A writes → B writes → Task A reads. A manually controlled queued executor or `CountDownLatch`/`CyclicBarrier` creates the desired schedule.
2. **Real concurrency tests:** use `ExecutorService` to run many tasks, verify results, enforce timeouts, and shut down resources. This complements rather than replaces deterministic schedule tests.

### One schedule is enough to prove a bug

~~~text
Step 1: handle(A) updates field = "TENANT-A" and queues Task A.
Step 2: handle(B) updates field = "TENANT-B" and queues Task B.
Step 3: Executor finally executes Task A.
Step 4: Task A reads field = "TENANT-B"  -> LEAK.
~~~

We do not need to "hope" two threads race at just the right instant. Proving **one valid schedule exists** that violates the contract is enough. Controlled tests should deliberately construct that schedule.

For true memory/visibility bugs, specialized concurrency testing tools and techniques are still necessary. A manual executor reproduces **wrong-time state access bugs**, yet **does not simulate multi-thread memory models**.

## 4. Java 17 practice: deterministically reproducing an async leak

The program below runs on **Java 17+** with no frameworks or external libraries. It contains:

- `TenantRequest` and `TenantResponse` as immutable `record`s.
- `LeakyAsyncHandler` — a service with an overwritten `currentTenant` field.
- `IsolatedAsyncHandler` — holds no per-request state in fields.
- `QueuedExecutor` — queues tasks and runs them only on demand; this tool **demonstrates execution schedules**, without spawning multiple threads.
- `TenantScope` — demonstrates setting and clearing `ThreadLocal` context when bridging to thread-bound APIs is genuinely required.

Save the entire code into `Main.java`:

~~~java
import java.util.ArrayDeque;
import java.util.Objects;
import java.util.Queue;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.function.Supplier;

record TenantRequest(String requestId, String tenantId) {
    TenantRequest {
        if (requestId == null || requestId.isBlank()) {
            throw new IllegalArgumentException("Invalid requestId");
        }
        if (tenantId == null || tenantId.isBlank()) {
            throw new IllegalArgumentException("Invalid tenantId");
        }
    }
}

record TenantResponse(String requestId, String tenantId) {}

// Shared contract for both buggy and correct implementations.
interface AsyncTenantHandler {
    CompletableFuture<TenantResponse> handle(TenantRequest request);
}

// For testing only: stores tasks, controls when they run.
final class QueuedExecutor implements Executor {
    private final Queue<Runnable> queued = new ArrayDeque<>();

    @Override
    public void execute(Runnable command) {
        queued.add(Objects.requireNonNull(command, "command"));
    }

    void runAll() {
        while (!queued.isEmpty()) {
            queued.remove().run();
        }
    }
}

// Wrong: request data is held in a shared field.
final class LeakyAsyncHandler implements AsyncTenantHandler {
    private final Executor executor;
    private String currentTenant;

    LeakyAsyncHandler(Executor executor) {
        this.executor = Objects.requireNonNull(executor, "executor");
    }

    @Override
    public CompletableFuture<TenantResponse> handle(TenantRequest request) {
        Objects.requireNonNull(request, "request");
        currentTenant = request.tenantId();

        return CompletableFuture.supplyAsync(
                () -> new TenantResponse(
                        request.requestId(), currentTenant),
                executor);
    }
}

// Correct for this problem: each task reads its own request's data.
final class IsolatedAsyncHandler implements AsyncTenantHandler {
    private final Executor executor;

    IsolatedAsyncHandler(Executor executor) {
        this.executor = Objects.requireNonNull(executor, "executor");
    }

    @Override
    public CompletableFuture<TenantResponse> handle(TenantRequest request) {
        TenantRequest snapshot =
                Objects.requireNonNull(request, "request");

        return CompletableFuture.supplyAsync(
                () -> new TenantResponse(
                        snapshot.requestId(), snapshot.tenantId()),
                executor);
    }
}

// Thread-bound context: use only with strict justification and cleanup.
final class TenantScope {
    private static final ThreadLocal<String> CURRENT = new ThreadLocal<>();

    private TenantScope() {}

    static String current() {
        return CURRENT.get();
    }

    static <T> T run(String tenantId, Supplier<T> action) {
        if (tenantId == null || tenantId.isBlank()) {
            throw new IllegalArgumentException("Invalid tenantId");
        }
        Objects.requireNonNull(action, "action");

        String previous = CURRENT.get();
        CURRENT.set(tenantId);
        try {
            return action.get();
        } finally {
            // Supports nested scopes; outer scope is restored.
            if (previous == null) {
                CURRENT.remove();
            } else {
                CURRENT.set(previous);
            }
        }
    }
}

// Composition root for the demo program.
public class Main {
    public static void main(String[] args) {
        TenantRequest a = new TenantRequest("REQ-A", "TENANT-A");
        TenantRequest b = new TenantRequest("REQ-B", "TENANT-B");

        QueuedExecutor queue = new QueuedExecutor();
        AsyncTenantHandler unsafe = new LeakyAsyncHandler(queue);

        CompletableFuture<TenantResponse> unsafeA = unsafe.handle(a);
        CompletableFuture<TenantResponse> unsafeB = unsafe.handle(b);

        // Both A and B are accepted before any task executes.
        queue.runAll();

        System.out.println("Unsafe A: " + unsafeA.join().tenantId());
        System.out.println("Unsafe B: " + unsafeB.join().tenantId());

        AsyncTenantHandler safe = new IsolatedAsyncHandler(queue);

        CompletableFuture<TenantResponse> safeA = safe.handle(a);
        CompletableFuture<TenantResponse> safeB = safe.handle(b);
        queue.runAll();

        System.out.println("Safe A: " + safeA.join().tenantId());
        System.out.println("Safe B: " + safeB.join().tenantId());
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
Unsafe A: TENANT-B
Unsafe B: TENANT-B
Safe A: TENANT-A
Safe B: TENANT-B
~~~

### Reading the experiment accurately

1. The composition root injects the same `QueuedExecutor` into both handlers to explicitly control execution timing.
2. `LeakyAsyncHandler.handle(a)` writes `currentTenant = "TENANT-A"` and returns an incomplete future.
3. `handle(b)` overwrites `currentTenant = "TENANT-B"` before Task A runs.
4. When `runAll()` executes the queued tasks, both lambdas in the buggy handler read the current field value, `"TENANT-B"`.
5. The safe handler captures a separate immutable `TenantRequest` per call. When Task A runs, it reads A's data rather than a shared field.

**Important:** `QueuedExecutor` runs on the thread calling `runAll()`, so this is **deterministic async interleaving testing**, not concurrent execution across two CPUs. We add real thread-pool tests in the following sections.

### Why can a single singleton handler be safe?

`IsolatedAsyncHandler` holds only `executor` in a `final` field. The executor is a shared collaborator owned by the composition root; request data is passed as immutable values. Hence many requests can share **the same handler instance** without needing a separate handler per request, provided collaborators are thread-safe and used per contract.

**Constructor injection does not automatically make a service thread-safe.** It only makes dependencies and ownership explicit. Decisions to store state in fields, caches, static variables, or contexts must be evaluated separately.

## 5. Real concurrency testing with `ExecutorService` and `Future`

A next step is using a multi-worker pool to test the service under concurrent load **with bounded wait times**. For the safe handler, submit many requests with distinct tenants and verify each outcome matches its corresponding request's tenant.

Key rules when writing tests:

- The pool must have enough threads so tasks needing concurrent progress do not starve.
- Each request has an independent ID, and results are matched by ID/tenant rather than completion order.
- Use `CompletableFuture.allOf(...).get(timeout, unit)` or `Future.get(timeout, unit)` so tests cannot hang indefinitely.
- **Never claim a test passing once proves no data races exist anywhere.** Combine deterministic schedule tests with stress tests and production observability.
- Use `finally` to call `shutdownNow()` or a proper stop routine, and assert workers terminated; never leave thread pools alive after tests.

For leaks reproducible by a schedule, queued tests are **stronger than luck-based stress tests** because they exercise the exact violating case. For thread safety of shared structures (maps/caches/counters), real concurrency tests and JMM/happens-before analysis are needed.

## 6. `ThreadLocal`: threads are not requests

`ThreadLocal<T>` provides a separate slot **per thread**, not automatically one per request or per task. On a server with a thread pool, the same worker thread can process Request A and then Request B.

~~~text
Worker-1:
  Task A -> TenantContext.set("TENANT-A")
  Task A finishes but forgets remove()
  Task B -> TenantContext.get() = "TENANT-A"  (stale context leak)
~~~

If `Task B` does not set its context before reading, it can pick up Task A's data. This is a **thread-reuse leak**, distinct from singleton fields earlier yet carrying the same consequence: mixing data across requests.

### Cleanup via `try/finally` and nested scope support

`TenantScope.run(...)` in the full Java program does three things:

1. Saves the current value on the thread (if any).
2. Sets the task's tenant and executes the callback.
3. **In `finally`**, restores the outer value if a nested scope is active; otherwise calls `remove()`.

This handles cleanup **on the same thread**. It does not propagate context across threads. If code inside `TenantScope.run(...)` calls `CompletableFuture.supplyAsync(...)`, the callback may run on another worker where `TenantScope.current()` is unset. Conversely, setting on a worker without `remove()` leaks the value to the next task.

### Prefer explicit data passing whenever possible

~~~java
// Separate request data from ambient state.
record RequestContext(String requestId, String tenantId) {}

CompletableFuture<Result> submit(
        RequestContext context,
        Executor executor) {
    return CompletableFuture.supplyAsync(
            () -> process(context), executor);
}
~~~

This snippet is illustrative (`Result` and `process` are not defined). The idea is **capturing explicitly supplied immutable data** rather than relying on an ambient `ThreadLocal` everywhere.

Parameter passing is especially effective for tenants, authorization contexts, and correlation IDs. If a framework propagates security/request context automatically, learn its **exact propagation mechanism**, async boundaries, and cleanup timing; never assume HTTP thread context follows every future or executor automatically.

## 7. Combined test suite: interleaving, thread pool, and cleanup

Create `StateIsolationTest.java` alongside `Main.java` from Section 4. The test uses three techniques:

- A controlled queue to **prove the buggy handler leaks** and the safe handler does not under the same schedule.
- A four-worker pool to **verify outcomes across many real concurrent tasks**.
- A single-worker pool to **demonstrate uncleaned `ThreadLocal` reuse**, then verify the proper cleanup wrapper.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.Future;

public class StateIsolationTest {
    private static void check(boolean ok, String message) {
        if (!ok) {
            throw new AssertionError(message);
        }
    }

    private static void controlledInterleaving() {
        TenantRequest a = new TenantRequest("A", "TENANT-A");
        TenantRequest b = new TenantRequest("B", "TENANT-B");
        QueuedExecutor queue = new QueuedExecutor();

        LeakyAsyncHandler broken = new LeakyAsyncHandler(queue);
        CompletableFuture<TenantResponse> badA = broken.handle(a);
        CompletableFuture<TenantResponse> badB = broken.handle(b);
        queue.runAll();

        check(badA.join().tenantId().equals("TENANT-B"),
                "Broken handler must expose the forced interleaving");
        check(badB.join().tenantId().equals("TENANT-B"),
                "Second request has set the shared field");

        IsolatedAsyncHandler safe = new IsolatedAsyncHandler(queue);
        CompletableFuture<TenantResponse> goodA = safe.handle(a);
        CompletableFuture<TenantResponse> goodB = safe.handle(b);
        queue.runAll();

        check(goodA.join().tenantId().equals("TENANT-A"),
                "Safe handler must preserve A context");
        check(goodB.join().tenantId().equals("TENANT-B"),
                "Safe handler must preserve B context");
    }

    private static void realConcurrentTasks() throws Exception {
        ExecutorService pool = Executors.newFixedThreadPool(4);
        try {
            IsolatedAsyncHandler handler = new IsolatedAsyncHandler(pool);
            List<CompletableFuture<TenantResponse>> tasks =
                    new ArrayList<>();

            for (int i = 0; i < 200; i++) {
                TenantRequest expected = new TenantRequest(
                        "REQUEST-" + i, "TENANT-" + (i % 7));

                CompletableFuture<TenantResponse> checked =
                        handler.handle(expected).thenApply(actual -> {
                            check(actual.requestId().equals(
                                    expected.requestId()),
                                    "Request ID changed");
                            check(actual.tenantId().equals(
                                    expected.tenantId()),
                                    "Tenant leaked across tasks");
                            return actual;
                        });
                tasks.add(checked);
            }

            CompletableFuture.allOf(
                    tasks.toArray(new CompletableFuture<?>[0]))
                    .get(10, TimeUnit.SECONDS);
        } finally {
            pool.shutdownNow();
            check(pool.awaitTermination(10, TimeUnit.SECONDS),
                    "Pool must terminate");
        }
    }

    private static void threadLocalReuse() throws Exception {
        // Single worker ensures the second task reuses the same thread.
        ExecutorService one = Executors.newSingleThreadExecutor();
        ThreadLocal<String> forgotten = new ThreadLocal<>();

        try {
            one.submit(() -> {
                forgotten.set("TENANT-OLD");
            }).get(10, TimeUnit.SECONDS);

            Future<String> leaked = one.submit(forgotten::get);
            check("TENANT-OLD".equals(
                    leaked.get(10, TimeUnit.SECONDS)),
                    "Undeleted ThreadLocal must be visible in next task");

            // Test cleans up the intentionally leaked context above.
            one.submit(forgotten::remove)
                    .get(10, TimeUnit.SECONDS);

            Future<String> inside = one.submit(
                    () -> TenantScope.run(
                            "TENANT-NEW", TenantScope::current));
            check("TENANT-NEW".equals(
                    inside.get(10, TimeUnit.SECONDS)),
                    "Scoped value is not visible inside task");

            Future<String> outside = one.submit(TenantScope::current);
            check(outside.get(10, TimeUnit.SECONDS) == null,
                    "TenantScope must remove value after task");

            Future<String> nested = one.submit(
                    () -> TenantScope.run("OUTER", () -> {
                        String inner = TenantScope.run(
                                "INNER", TenantScope::current);
                        check("INNER".equals(inner),
                                "Nested scope must see INNER");
                        return TenantScope.current();
                    }));
            check("OUTER".equals(
                    nested.get(10, TimeUnit.SECONDS)),
                    "Nested scope must restore outer value");

            Future<String> afterNested = one.submit(TenantScope::current);
            check(afterNested.get(10, TimeUnit.SECONDS) == null,
                    "Outer scope must be removed when complete");
        } finally {
            one.shutdownNow();
            check(one.awaitTermination(10, TimeUnit.SECONDS),
                    "Single-thread pool must terminate");
        }
    }

    public static void main(String[] args) throws Exception {
        controlledInterleaving();
        realConcurrentTasks();
        threadLocalReuse();
        System.out.println("PASS");
    }
}
~~~

Run:

~~~bash
javac Main.java StateIsolationTest.java
java StateIsolationTest
~~~

Expected final output: `PASS`. The test intentionally exercises a buggy handler **as a counterexample proof**; the test passing does not mean `LeakyAsyncHandler` was fixed. It means the controlled schedule exposed the buggy behavior as expected, while `IsolatedAsyncHandler` passed the checked scenarios.

### Why does the `ThreadLocal` test use a single-thread pool?

If you use a multi-thread pool hoping Worker B reuses A's thread, the test might run on a **different thread** and miss the bug despite missing cleanup. `Executors.newSingleThreadExecutor()` ensures tasks execute sequentially on the same worker under normal operation; for this non-failing example where the worker is not replaced, we cleanly observe the leftover value from the prior task.

### Why use `get(timeout)`?

If a task hits a deadlock or a callback fails to complete, `get(timeout, TimeUnit.SECONDS)` bounds how long the test waits. On expiration, an exception fails the test instead of hanging indefinitely. `finally` requests stopping the pool; in real implementations you also need to verify **whether tasks respond to interrupts** and whether any resources require explicit closing.

**Do not treat this test as production proof of tenant security.** It verifies specific Java behavior and selected schedules; it does not cover full authorization, tenant-scoped DB queries, framework context propagation, or multi-process isolation.

## 8. Testing with latches/barriers when true concurrency is required

`QueuedExecutor` excels at scheduling async tasks, yet some bugs occur only when two threads **execute code simultaneously**. In those cases, use:

- `CountDownLatch`: wait for a designated event/order (e.g., Task A loaded data, Task B mutated state).
- `CyclicBarrier` or `Phaser`: make multiple workers reach a point together before proceeding.
- `ExecutorService`: execute on real threads, collecting `Future`s and task exceptions.
- Atomic primitives and concurrent structures: synchronize properly, while still verifying business isolation.

Example of a controlled schedule with two latches:

~~~java
// Condensed Java pseudocode; assumes shared has begin/finish
// and both methods operate on a currentTenant field (faulty design).
CountDownLatch aStarted = new CountDownLatch(1);
CountDownLatch bOverwrote = new CountDownLatch(1);

// Worker A:
shared.begin(requestA);      // currentTenant = A
aStarted.countDown();
bOverwrote.await();          // wait for B to overwrite
Result resultA = shared.finish(requestA); // may read B

// Worker B:
aStarted.await();
shared.begin(requestB);      // currentTenant = B
bOverwrote.countDown();
~~~

This is **step-illustration code**, not a standalone Java file. In real tests, use `await(timeout, unit)` to avoid hangs and propagate worker exceptions back to the test thread. Latches establish the required *happens-before* ordering for the test; they do not make a shared field request-scoped.

### When should tests not assert completion order?

Under parallel execution, Task B finishing before A may be completely valid. Proper tests verify:

- Every response retains its matching request ID and tenant ID.
- Side effects are written to the right data partition.
- No session/context is used after closing.
- Resource open/close counts satisfy the contract.
- No context or state leaks from one job to another.

Assert **completion order** only when business requirements or the executor contract explicitly promise that order. Avoid failing tests over valid schedules unrelated to state leaks.

## 9. Request scope, singletons, and providers in DI containers

In DI frameworks, common scopes include singleton, request, session, job, or custom scopes. Containers help manage dependency lifecycles along those boundaries, yet choosing the wrong scope still causes bugs.

| Configuration | Consequence | How to verify |
| --- | --- | --- |
| Stateless singleton accepting request data via parameters | Usually fits multi-request usage | Check no mutable fields store request data |
| Singleton holding a `RequestContext` target from Request A | Leaks data or uses expired context | Two consecutive requests must not observe each other's state |
| Singleton holding a **scoped proxy** to request context | Proxy can resolve target per active scope | Test requests A/B through the container, verify valid scope |
| Singleton holding a provider creating a new context per `get()` | May create multiple contexts within one job | Test context identity within **one** unit of work |
| Request-scoped service spawning tasks outliving the request | Tasks may access expired dependencies | Test completion/cancellation and resource ownership |
| `ThreadLocal` propagated to executor by framework | Depends on propagation and cleanup mechanism | Test pool worker reuse and failure paths |

**Provider does not equal request scope.** A `Supplier<T>` or `Provider<T>` is just a way to obtain a dependency; whether `get()` creates a fresh instance or reuses one must be defined in the binding and contract. If two steps of the same unit of work need one context identity, the composition root should create the unit once and pass that instance, or use a scoped provider with equivalent guarantees.

**Scoped proxies do not make targets live forever.** A singleton can hold a stable proxy, while the underlying request target changes on every request. Caching the target after resolving through the proxy breaks scope boundaries.

## 10. Asynchrony and lifecycle: never close context while a task is still running

Another bug does not leak to another tenant, yet **uses a resource after its scope ends**:

~~~java
// Illustrates timing bug: task may run after scope closes.
CompletableFuture<Void> future;
try (WorkContext context = openWorkContext()) {
    future = CompletableFuture.runAsync(
            () -> process(context), executor);
}
// context is already closed; future might not be done yet!
future.join();
~~~

This snippet omits declarations of `WorkContext`, `openWorkContext`, and `process`; its goal is illustrating lifecycle ordering. Resources owned by `context` closed at the end of `try`, while the task can still touch them.

When work needs a context alive throughout async processing, a more controllable design has the **work's owner** wait for completion (or cancel and finish cleanup) before closing:

~~~java
try (WorkContext context = openWorkContext()) {
    CompletableFuture<Void> future = CompletableFuture.runAsync(
            () -> process(context), executor);

    future.join(); // Ensure task finishes before close.
}
~~~

This remains a conceptual example. In real systems, handle exceptions, timeouts, interrupts, cancellation, and child tasks (*structured concurrency* or equivalent coordination) before closing resources. Merely calling `cancel(true)` does not prove the worker stopped or stopped using the context.

Alternatively, an application can pass an **immutable snapshot of needed data** to the task and never retain session/request context past scope. For many problems, this reduces coupling and eliminates lifecycle bugs much more cleanly.

### Shutting down executors is also a wiring responsibility

If an executor is created at the composition root and shared across services, consuming services usually **do not call `shutdown()`** after each request. The application owner must:

1. Stop accepting new work.
2. Wait for running tasks or apply a controlled cancellation policy.
3. Close scopes, sessions, or resources once no tasks use them anymore.
4. Shut down executors and related resources in proper order.

If Job A is canceled yet its callback still runs after Context A is reused or closed, hard-to-reproduce bugs can follow. Keep shutdown and timeout tests separate from standard business unit tests.

## 11. Designing contracts and testing tenant isolation

When requests have tenants or users, state-leak testing must inspect **inputs, outputs, and side effects**. A response showing the right tenant ID does not prove the DB query was scoped to that tenant.

Consider an `OrderRepository` contract:

~~~java
interface TenantOrderRepository {
    void save(String tenantId, String orderId);
    boolean exists(String tenantId, String orderId);
}
~~~

With the same `orderId` across two tenants, the contract may require neither tenant observes the other's data. Tests write into `TENANT-A` and `TENANT-B`, then assert both return values and where data was persisted.

**Test inputs must be sufficiently distinct.** If two requests accidentally share the same tenant, permissions, and outputs, a context-swap bug can go undetected. Use distinct request IDs, tenant IDs, and payloads per case.

A useful test matrix:

| Scenario | What must be proven |
| --- | --- |
| A then B sequentially on one singleton | No state from A lingers when processing B |
| A and B overlapping through executor | Each response uses its own request's context |
| A and B with the same business key but different tenants | No cross-partition reads/writes |
| Task A fails mid-way | Cleanup runs and Task B receives no leftover data |
| Task A canceled or timed out | Context/resources are not used after scope ends |
| Thread pool reuse | `ThreadLocal` is properly cleared/restored |
| Single unit of work with multiple steps | Steps within the **same unit** share the right context |
| Two independent units of work | No mutable state shared when contract demands isolation |
| Request context handed to async callbacks | Explicit context propagation policy, not relying on current thread |
| Shutdown while jobs remain | Shared dependencies are not closed prematurely |

For sensitive data, do not print real tokens or secrets in test logs. Clear synthetic IDs suffice to detect misrouted data; test environments must also avoid connecting to production resources accidentally.

## 12. Common misconceptions

| Misconception | Why it is wrong | Instead |
| --- | --- | --- |
| "Service injected as singleton means all internal state is safe." | Singleton covers lifetime only, not isolation/thread safety | Keep services stateless or synchronize per contract |
| "`final` fields make request state immutable." | `final` fixes the reference, not freezing referenced mutable objects | Prefer immutable request snapshots and clear ownership |
| "`volatile` fixes tenant leaks." | Visibility does not turn a shared field into per-request state | Never store current tenant in a singleton field |
| "`ThreadLocal` binds to a request." | Pools reuse threads; async tasks can hop threads | Clean up in `finally` or pass context explicitly |
| "`CompletableFuture` propagates security context automatically." | Propagation depends on framework/wrappers/executors | Design and test real context propagation |
| "Using a provider always gives a fresh instance." | `get()` can return a singleton or scoped instance | Document binding, scope, and identity contracts |
| "Passing 100,000 times proves it's thread-safe." | Tests may simply miss the dangerous interleaving | Deterministic interleaving tests + real concurrency tests |
| "`Thread.sleep` stabilizes concurrency tests." | Depends on machine speed and scheduler | Latches, barriers, controlled queues, and timeouts |
| "Future completion means side effects rolled back on failure." | Async completion carries no transaction guarantees | Design transactions, retries, and idempotency explicitly |
| "Closing request scope doesn't matter if tasks are still running." | Tasks can touch expired dependencies | Owners must coordinate task completion and cleanup |

Some tests must run **at the real container level**. Plain Java tests verify our classes and schedules; they cannot verify whether a framework configured request scopes, security propagation, proxies, and lifecycle callbacks properly in production.

## 13. Workflow for detecting and fixing state leaks

1. **Sketch the object graph and mark lifetimes:** which dependencies are singleton, per-request, per-job, per-unit-of-work? Who creates and closes them?
2. **List scope-private data:** tenant ID, auth context, request ID, temporary buffers, mutating entities, transactions/sessions.
3. **Audit mutable fields in long-lived objects:** look for `currentUser`, `currentTenant`, `lastRequest`, mutable collections, and unpartitioned singleton caches.
4. **Audit async boundaries:** do lambdas capture fields or snapshots? Which executor runs futures? Can callbacks outlive scope?
5. **Audit `ThreadLocal` and context propagation:** is `remove()`/restore called in `finally`? Are worker threads reused?
6. **Write deterministic counterexamples:** use a controlled executor or latches to force A/B overlap and assert exact contexts.
7. **Fix the root cause:** pass immutable request data via parameters, keep services stateless, scope contexts per job, or use providers/scoped proxies with matching contracts.
8. **Test both behavior and side effects:** not just responses, also record partitions/tenants, events, caches, and infrastructure effects.
9. **Add timed concurrency tests:** ensure pool shutdown, propagate task exceptions, and test many independent requests.
10. **Test cleanup and lifecycle on failure paths:** exceptions, timeouts, cancellation, async callbacks, application shutdown.
11. **Run wiring/integration tests with the real DI container when using a framework:** verify scopes, proxies, context propagation, and transactions under real config.
12. **Monitor production carefully:** log correlation IDs and permitted synthetic/safe tenant IDs, track scope-error metrics; never expose credentials or sensitive data.

### Self-check

**Scenario A:** A singleton `PaymentService` has a `String currentTenant` field updated on each call and read in a future. Can it be fixed using `volatile` alone?

**No.** `volatile` helps visibility, yet A can still read the tenant B just wrote. Pass/capture each request's tenant separately; never use a shared field for short-lived data.

**Scenario B:** A test sends 500 concurrent requests and passes. Does that prove no state leaks are possible?

**No.** Another schedule can still expose a bug. Combine targeted interleaving tests, scope/ownership design reviews, and realistic testing.

**Scenario C:** Two jobs share the same `ExecutorService` while each passes an immutable `TenantRequest` into a stateless handler. Does sharing the executor automatically leak tenants?

**Not automatically.** Sharing an executor is normal when lifecycle and thread safety are managed. Leaks happen when implicit/shared state is misused or thread-bound context is mishandled.

**Scenario D:** A task sets a `ThreadLocal` and forgets `remove()`. The next task on the same worker does not set a new context. Can it see the old context?

**Yes.** `ThreadLocal` binds to the thread, and worker threads serve many tasks. Set/clean up via `try/finally` or pass context explicitly to keep boundaries clear.

**Scenario E:** Request A starts an async task and closes `WorkContext` as soon as the controller returns a response, while the task still needs that context's repository. Is that safe?

**There is no guarantee.** The task may touch dependencies past their scope. Extend ownership to the task's lifetime, await task completion before closing, or pass a context-free snapshot.

**Scenario F:** A singleton holds a scoped proxy to the request context. Can you conclude the proxy and target are the same instance on every request?

**No.** The injected proxy may be stable, yet the target it resolves changes per request. Tests must verify per-request data through actual invocations rather than comparing proxy identity.

## Key takeaways

**Testing for state leaks** is not just spawning many threads—it is **proving independent requests/tasks cannot observe or corrupt each other's state**. Start with a deterministic schedule to expose singletons holding request data, use thread-pool tests for concurrent tasks, and test worker reuse to catch uncleaned `ThreadLocal`s. Keep shared services **free of per-request state**, pass immutable data via parameters or snapshots, scope contexts accurately, and let the composition root manage executor and resource lifecycles. **DI and DI containers supply dependencies; correctness around isolation, concurrency, and asynchrony remains the responsibility of design and testing.**

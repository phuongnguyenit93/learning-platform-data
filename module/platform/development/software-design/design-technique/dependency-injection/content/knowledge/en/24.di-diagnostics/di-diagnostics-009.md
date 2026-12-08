# Resource or State Leaks Caused by Incorrect Lifecycle Management

In the **DI Diagnostics** chapter of the **Dependency Injection** module, an application can be wired with completely valid types, every constructor receiving all parameters, yet after running for a while exhibit symptoms such as: database connection exhaustion, growing thread counts, uncollected memory, previous request data appearing in later requests, or background tasks reporting a closed session.

This is not necessarily a bug in business algorithms. Many cases stem from **dependency lifetime errors** and **resource ownership errors**. **Dependency Injection (DI)** and **Inversion of Control (IoC)** separate where a dependency is used from where it is created and wired; yet you still must answer: **who creates, who borrows, who retains references, who closes, and when does the object become invalid?**

**Constructor injection** makes mandatory dependencies explicit. The **composition root** or runtime it creates orchestrates long-lived resources like connection pools, network clients, and executors. Each request/transaction/task manages its corresponding short-lived resources. A **DI container** can assist with scopes and lifecycle callbacks, yet cannot automatically guarantee the app does not retain references too long, close shared pools by mistake, or forget to release leases.

After this lesson, you will be able to:

- Distinguish **resource leaks**, **unintended memory retention**, **cross-request state leaks**, and **use-after-scope / use-after-close**.
- Diagnose causes via reference graphs, scopes, owner/borrower roles, connection pools, thread pools, task queues, and `ThreadLocal`.
- Understand why a `final` field, singleton, proxy, annotation, or garbage collector does not automatically fix lifecycle bugs.
- Write plain Java 11 with a **simulated connection lease**, open/close counters, and tests running tasks after request close.
- Return resource-closing authority to the composition root/runtime and use `try-with-resources` for short-lived sessions/leases.
- Design an investigation workflow from symptoms, reproduction, measurement, and reference-path identification to fixing and regression testing.

## 1. Four Failure Modes Commonly Grouped Under "Leak"

When diagnosing DI, the first step is identifying **what is actually leaking**. Symptoms can look alike while mechanisms and fixes differ drastically.

| Failure Mode | Signs | Common Causes | What to Verify |
| --- | --- | --- | --- |
| **Resource leak** | Pool runs out of connections, unclosed sockets/files, threads alive post-shutdown | Opening resource without `close()`/returning lease; not shutting down executor | Active/borrowed/returned counts, actual owner, cleanup paths on exceptions |
| **Memory retention / heap leak** | Live heap grows, GC fails to reclaim unneeded objects | Singletons/static collections/caches/listeners/task queues retaining long-lived refs | GC roots, dominator/retained size, expected object lifetime |
| **Cross-request state leak** | Tenant, trace ID, or previous request data appears in next request | Singleton holding mutable state; uncleaned `ThreadLocal`/MDC | State read/write scope, thread reuse, cross-request isolation |
| **Use-after-scope / use-after-close** | Session closed, context inactive, stream closed, errors in delayed tasks | Task captures dependency valid only within request/transaction | Time of scope close vs. time of callback execution |

An incident can belong to multiple categories. For instance, a long-queued task capturing an entire `HttpServletRequest` is both **retaining references** blocking GC and risking **using the request after its scope ended**. Conversely, a borrowed connection never returned can exhaust a pool even when live Java heap objects are small.

**Precise terminology locates the exact fix.** "Many objects exist" does not prove a memory leak; "reference cycle exists" does not prove Java GC cannot collect it; "bean is in the container" does not prove the bean's resource is still valid.

### 1.1. Existing References Differ from Open Resources

The Java garbage collector reclaims objects no longer **reachable** from GC roots, including groups of objects referencing one another in cycles. However, GC **does not guarantee** calling `close()` promptly to return JDBC connections, close sockets, cancel tasks, or stop threads. Those resources typically require explicit API cleanup.

For example, calling `Connection.close()` on a **logical connection borrowed from a pool** usually means **returning the connection to the pool**, not necessarily closing the physical connection. The **pool** itself closes when its owner reaches end-of-life. All details must be confirmed against the specific `DataSource` and pool library implementation.

### 1.2. "State Leaks" Do Not Necessarily Increase Memory

Suppose a singleton service uses a mutable field:

```java
// Illustrative anti-pattern: per-request state held inside a singleton.
final class BadTenantService {
    private String currentTenant;

    void handle(String tenantId) {
        currentTenant = tenantId;
        // Another request may overwrite before the operation finishes.
    }
}
```

Even with stable heap usage, two requests sharing `currentTenant` can run operations on the wrong tenant. This is a **state-isolation and thread-safety bug**, not necessarily a byte-count leak. The fix is usually moving `tenantId` to a **method parameter or immutable command**, rather than trying to turn a singleton into a "request store."

## 2. Reading Two Graphs: Dependencies and Ownership

A DI diagram showing only `BookingService → BookingRepository` is insufficient to diagnose leaks. You must add **ownership** and **resource borrowing** relationships.

```mermaid
flowchart TB
    Root["Composition root / AppRuntime"]
    Executor["ExecutorService<br/>application lifetime"]
    Pool["Connection pool<br/>application lifetime"]
    Service["BookingSubmissionService<br/>shared consumer"]
    Worker["BookingWorker<br/>shared consumer"]
    Repo["BookingRepository<br/>adapter"]
    Task["BookingJob<br/>per task"]
    Lease["Connection lease<br/>per operation"]
    Req["RequestContext<br/>per request"]

    Root -->|"owner: shutdown"| Executor
    Root -->|"owner: close"| Pool
    Root -->|"inject"| Service
    Root -->|"inject"| Worker
    Worker -->|"inject"| Repo
    Repo -->|"borrows"| Pool
    Pool -->|"temporarily lends"| Lease
    Service -->|"submits"| Executor
    Service -->|"snapshots"| Task
    Req -.->|"do not pass raw object"| Task
    Executor -->|"runs task"| Worker
    Worker -->|"processes"| Task
    Repo -->|"try-with-resources: returns lease"| Lease
```

In the diagram, the **owner** decides when to close, while a **consumer/borrower** may only use the resource per contract. `BookingRepository` can use the root-supplied pool yet **must not close the pool after each operation**. `BookingWorker` can use `Executor` yet **must not shut down the shared executor itself**. `RequestContext` can supply input data for a command, yet **must not pass an entire request-bound object** into a task that may run later.

### 2.1. Three Questions Before Editing Code

1. **Which object lives longer than expected?** A connection lease, listener, request context, task, or cache entry?
2. **Who retains it?** A singleton field, `ThreadLocal` on a thread pool, static registry, callback, queue, transaction manager, or pool?
3. **Who is responsible for cleanup and at what boundary?** Resource-borrowing method, transaction, background task, runtime module, or entire application?

You cannot deduce ownership merely from a class having `private final DatabaseClient client`. `final` locks the reference, **not who is permitted to call `client.close()`**. Contracts should state clearly whether something is "lent for use," "borrowed and returned," or "ownership transferred to caller."

## 3. Diagnosing Connection or Session Leaks

### 3.1. Design Smell: Borrowed Without Returning

```java
// Anti-pattern: missing try-with-resources.
void store(Booking booking) throws java.sql.SQLException {
    java.sql.Connection connection = dataSource.getConnection();
    java.sql.PreparedStatement statement =
            connection.prepareStatement("INSERT INTO bookings(id) VALUES (?)");
    statement.setString(1, booking.id());
    statement.executeUpdate();
    // If close is omitted or an exception throws, logical connection may not return to pool.
}
```

Here, constructor-injecting `DataSource` follows DI nicely, yet **resource ownership of the borrowed connection** is broken. Fix by bounding lifetime within the operation or transaction:

```java
void store(Booking booking) throws java.sql.SQLException {
    String sql = "INSERT INTO bookings(id) VALUES (?)";
    try (java.sql.Connection connection = dataSource.getConnection();
         java.sql.PreparedStatement statement =
                 connection.prepareStatement(sql)) {
        statement.setString(1, booking.id());
        statement.executeUpdate();
    }
}
```

These two snippets are **standalone JDBC illustrations** using `Booking` and `dataSource` from real applications, not part of the self-contained Java file in section 6. In a multi-step transaction spanning repositories, do not open/close connections per method if that breaks the **transaction boundary**. In that case, the transaction owner holds the connection across the unit of work and returns it to the pool once on commit/rollback.

### 3.2. Pool Metrics to Observe

| Metric | Interpretation During Diagnosis |
| --- | --- |
| `active/borrowed connections` | Connections currently borrowed by tasks; sustained growth may indicate load, slow SQL, or unreturned leases |
| `idle connections` | Available connections in pool; compare against min/max pool size |
| `pending/waiting borrowers` | Many callers waiting for connections; can indicate pool exhaustion or slow SQL |
| `acquisition timeout` | Failed to acquire connection within deadline; this is a symptom, not proof of a leak |
| `borrow duration / transaction duration` | Transactions hold connections too long, even if code eventually calls `close()` |
| `leak detection / allocation trace` | Pool tools can pinpoint unreturned borrows past a threshold; distinguish legitimately slow operations |

For example, **active connections not dropping** after a test finishes all operations is evidence worth investigating. However, if real requests are still running or transactions are awaiting I/O, that may be **long retention** rather than **forgetting to return**. Do not simply raise `maximumPoolSize` to mask the cause: doing so can push pressure onto the database.

## 4. State Leaks via Singletons, `ThreadLocal`, and Task Queues

### 4.1. Singletons Holding Request Data

A singleton bean lives across many requests. If it stores `requestId`, `tenantId`, `SecurityContext`, or mutable request DTOs in fields, requests can see information belonging to others. Making the field `private final` fixes nothing when the dependency itself is a request-scoped object retained too long.

Move short-lived data to **method parameters** or an **immutable command**. If a worker needs its own session/transaction, inject a **session factory** for the worker and open per task; never pre-inject a request session into a singleton.

### 4.2. `ThreadLocal` and Thread Pool Reuse

`ThreadLocal` binds a value to the **current thread**, not automatically to an HTTP request. Thread pools normally **reuse worker threads**, so a tenant/trace value set in an earlier task without removal can appear in the next task:

```java
// Anti-pattern: missing cleanup in pool worker.
tenantContext.set("TENANT-A");
doWork();
// Missing remove(): the thread handling the next job may still see TENANT-A.
```

A better pattern sets context within the execution scope and cleans up inside `finally`:

```java
String previous = tenantContext.get();
try {
    tenantContext.set(validatedTenantId);
    doWork();
} finally {
    if (previous == null) {
        tenantContext.remove();
    } else {
        tenantContext.set(previous);
    }
}
```

If stale values already leaked from an earlier task, **restoring previous** restores that stale value too: first fix the site that omitted cleanup. For an executor designed solely for independent tasks **not needing nested contexts**, a consistent set-then-remove policy across every task can be used.

In particular, **never copy raw security contexts or access tokens into long-lived jobs** just to bypass `ThreadLocal`. Workers need authentication/authorization models suited to their execution lifetime, capable of re-checking permissions, carrying only validated minimal identifiers/metadata.

### 4.3. Queues Retaining References Longer Than Requests

A lambda like `() -> send(request)` makes the task retain a reference to `request` while queued. If the request holds large bodies, streams, entities, or contexts, a growing executor queue can retain an entire object graph. This is **queue-backlog memory retention**, even with no static cache.

`Executors.newFixedThreadPool(n)` bounds worker threads yet uses an **unbounded queue by default**; it provides no backpressure to stop backlogs from consuming heap. In production, bound pending work, define rejection policies, and handle submission failures. For work that must survive restarts, use a durable queue/outbox rather than relying on an in-RAM queue.

## 5. Investigation Workflow: From Symptom to the Exact Graph Edge

Diagnosing leaks should not begin with "add `@Scope`", "turn on lazy", "use weak references", or "increase heap." A verifiable workflow:

### Step 1 — Isolate the Symptom

Identify which **resource** is climbing: heap, native memory, thread count, active pool connections, file descriptors, queued tasks, or leaked context data. Compare **idle** vs. **steady load**; monitor error rates, transaction durations, and deployment timestamps.

### Step 2 — Reproduce Deterministically

Write a test or script repeating the same operation multiple times and awaiting all completed Futures/transactions. Once no work remains, per-request leases must return to baseline. To reproduce use-after-close, **close the scope before running the callback** using a controllable executor, not unreliable `Thread.sleep`.

### Step 3 — Map Dependencies and Ownership

Trace from composition root/container to service, repository, pool, and task. Annotate **owner**, **borrower**, **scope**, and **cleanup points**. Inspect things easily retained outside constructors: static fields, listener registrations, callbacks, `ThreadLocal`, queues, timers, caches, sessions, and streams.

### Step 4 — Instrument Boundaries

Count `borrow`/`return`, `open`/`close`, accepted/completed/failed tasks, queue length, and lease hold duration. For real adapters, use library metrics/tracing rather than inserting logs around every SQL statement. Focus on **post-operation balance**, not just a single snapshot during peak traffic.

### Step 5 — Confirm the Reference Retention Path

When suspecting heap retention, use heap dumps and **paths to GC roots**, **dominator trees**, or retained-size analysis. When suspecting off-heap/external resources, inspect pool metrics, thread counts, socket/file descriptors, and acquisition histories. In Java, **Java Flight Recorder (JFR)**, profilers, and application telemetry can help observe allocations, threads, and I/O depending on runtime capabilities.

Never attach heap dumps or logs containing tokens, request bodies, or PII to public issues. Comply with access permissions and security policies when collecting production data.

### Step 6 — Fix at the Right Boundary

If returning a lease was missed, fix with `try-with-resources`/`finally` at the right owner. If a singleton holds request state, move data into parameters/immutable commands and open fresh scopes in workers. If task queues retain too many objects, bound backlogs, shrink captured payloads, and apply backpressure. If thread pools are not shut down, move closing responsibility to the runtime.

### Step 7 — Regression Testing and Post-Deploy Verification

Test **success**, **exception**, **timeout**, **cancellation**, and **shutdown** paths. Confirm zero active leases remain after jobs finish, contexts are cleared, and long-lived resources close only when their owner shuts down. After deploy, monitor the same metrics used in diagnosis rather than relying solely on unit tests.

## 6. Plain Java 11 Example: Lease Leak, Closed-Scope Use, and Tenant Leak

The full example below intentionally produces **three bugs** and then demonstrates the valid path:

1. A repository **borrows a connection lease without returning it**, making the simulated pool report an active lease.
2. A callback **captures `RequestScope`** and runs after scope close, causing the Future to fail.
3. A task **forgets to clean up `ThreadLocal`**, causing the next task to see the old tenant.
4. The proper approach **snapshots an immutable `BookingJob`**, runs after request close, borrows/returns leases inside the repository, cleans tenant context via `finally`, and lets `AppRuntime` own the executor/pool.

`MeteredPool` merely **simulates** a connection pool using counters; it opens no JDBC, sockets, or files. `ManualExecutor` executes tasks on command on the same thread, so the thread-local case **simulates reusing one worker** rather than testing concurrency. This makes tests deterministic with no database, server, external dependencies, or `Thread.sleep`.

Save as `DiLifecycleLeakDemo.java` and use **Java 11 or later**:

```bash
javac DiLifecycleLeakDemo.java
java DiLifecycleLeakDemo
```

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public final class DiLifecycleLeakDemo {
    static void check(boolean condition, String description) {
        if (!condition) {
            throw new AssertionError(description);
        }
    }

    static String required(String value, String name) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(name + " is required");
        }
        return value;
    }

    // 1. Command bất biến: không giữ object gắn với HTTP request.
    static final class BookingJob {
        final String bookingId;
        final String tenantId;

        BookingJob(String bookingId, String tenantId) {
            this.bookingId = required(bookingId, "bookingId");
            this.tenantId = required(tenantId, "tenantId");
        }
    }

    // 2. Giả lập request-scoped object: không được dùng sau close().
    static final class RequestScope implements AutoCloseable {
        private final String bookingId;
        private final String tenantId;
        private boolean closed;

        RequestScope(String bookingId, String tenantId) {
            this.bookingId = required(bookingId, "bookingId");
            this.tenantId = required(tenantId, "tenantId");
        }

        BookingJob snapshot() {
            ensureOpen();
            return new BookingJob(bookingId, tenantId);
        }

        String tenantId() {
            ensureOpen();
            return tenantId;
        }

        private void ensureOpen() {
            if (closed) {
                throw new IllegalStateException("Request scope closed");
            }
        }

        @Override
        public void close() {
            closed = true;
        }
    }

    // 3. Pool giả có bộ đếm mượn/trả: owner đóng pool, borrower đóng lease.
    static final class MeteredPool implements AutoCloseable {
        private int borrowed;
        private int returned;
        private int active;
        private boolean closed;

        synchronized Lease borrow() {
            ensureOpen();
            borrowed++;
            active++;
            return new Lease(this);
        }

        synchronized void ensureOpen() {
            if (closed) {
                throw new IllegalStateException("Pool closed");
            }
        }

        synchronized void release() {
            if (active < 1) {
                throw new IllegalStateException("No active lease");
            }
            active--;
            returned++;
        }

        synchronized int active() {
            return active;
        }

        synchronized int borrowed() {
            return borrowed;
        }

        synchronized int returned() {
            return returned;
        }

        synchronized boolean isClosed() {
            return closed;
        }

        @Override
        public synchronized void close() {
            if (active != 0) {
                throw new IllegalStateException(
                        "Leases still active: " + active);
            }
            closed = true;
        }
    }

    static final class Lease implements AutoCloseable {
        private final MeteredPool pool;
        private boolean closed;

        Lease(MeteredPool pool) {
            this.pool = Objects.requireNonNull(pool);
        }

        void use() {
            if (closed) {
                throw new IllegalStateException("Lease already closed");
            }
            pool.ensureOpen();
        }

        @Override
        public void close() {
            if (!closed) {
                closed = true;
                pool.release();
            }
        }
    }

    interface BookingRepository {
        void save(BookingJob job);
    }

    // 4. Adapter đúng: mỗi operation mượn và trả một lease.
    static final class PoolBackedRepository implements BookingRepository {
        private final MeteredPool pool;
        private final Map<String, BookingJob> stored =
                new ConcurrentHashMap<>();

        PoolBackedRepository(MeteredPool pool) {
            this.pool = Objects.requireNonNull(pool);
        }

        @Override
        public void save(BookingJob job) {
            Objects.requireNonNull(job);
            try (Lease lease = pool.borrow()) {
                lease.use();
                if ("BK-FAIL".equals(job.bookingId)) {
                    throw new IllegalStateException("Simulated save failure");
                }
                if (stored.putIfAbsent(job.bookingId, job) != null) {
                    throw new IllegalStateException("Duplicate booking ID");
                }
            }
        }

        BookingJob find(String bookingId) {
            return stored.get(bookingId);
        }
    }

    // 5. Anti-pattern được giữ lại chỉ để chứng minh leak.
    static final class LeakyRepository implements BookingRepository {
        private final MeteredPool pool;
        private final List<Lease> forgotten = new ArrayList<>();

        LeakyRepository(MeteredPool pool) {
            this.pool = Objects.requireNonNull(pool);
        }

        @Override
        public void save(BookingJob job) {
            Lease lease = pool.borrow();
            lease.use();
            forgotten.add(lease); // Không close: cố tình vi phạm hợp đồng.
        }

        void releaseForDemoOnly() {
            for (Lease lease : forgotten) {
                lease.close();
            }
            forgotten.clear();
        }
    }

    // 6. ThreadLocal: mô phỏng truyền tenant context sang worker.
    static final class TenantContext {
        private static final ThreadLocal<String> CURRENT =
                new ThreadLocal<>();

        static String current() {
            return CURRENT.get();
        }

        static void setUnsafeForDemo(String tenantId) {
            CURRENT.set(tenantId); // Chỉ dùng trong bài test anti-pattern.
        }

        static void clear() {
            CURRENT.remove();
        }

        static void runWith(String tenantId, Runnable action) {
            required(tenantId, "tenantId");
            Objects.requireNonNull(action);
            String previous = CURRENT.get();
            try {
                CURRENT.set(tenantId);
                action.run();
            } finally {
                if (previous == null) {
                    CURRENT.remove();
                } else {
                    CURRENT.set(previous);
                }
            }
        }
    }

    // 7. Worker sống cùng runtime, không giữ RequestScope hoặc lease.
    static final class BookingWorker {
        private final BookingRepository repository;

        BookingWorker(BookingRepository repository) {
            this.repository = Objects.requireNonNull(repository);
        }

        void process(BookingJob job) {
            TenantContext.runWith(job.tenantId, () -> {
                check(job.tenantId.equals(TenantContext.current()),
                        "Wrong task tenant");
                repository.save(job);
            });
        }
    }

    static final class BookingIntake {
        private final BookingWorker worker;
        private final Executor executor;

        BookingIntake(BookingWorker worker, Executor executor) {
            this.worker = Objects.requireNonNull(worker);
            this.executor = Objects.requireNonNull(executor);
        }

        CompletableFuture<Void> submit(RequestScope request) {
            BookingJob job = Objects.requireNonNull(request).snapshot();
            return CompletableFuture.runAsync(
                    () -> worker.process(job), executor);
        }
    }

    // 8. Chạy task theo lệnh test, không dùng thời gian hoặc thread thật.
    static final class ManualExecutor implements Executor {
        private final List<Runnable> pending = new ArrayList<>();

        @Override
        public void execute(Runnable command) {
            pending.add(Objects.requireNonNull(command));
        }

        int pendingCount() {
            return pending.size();
        }

        void drain() {
            while (!pending.isEmpty()) {
                pending.remove(0).run();
            }
        }
    }

    // 9. Composition root chuyển ownership pool và executor cho runtime.
    static final class AppRuntime implements AutoCloseable {
        final MeteredPool pool;
        final ExecutorService executor;
        final PoolBackedRepository repository;
        final BookingIntake intake;
        private boolean closed;

        AppRuntime() {
            pool = new MeteredPool();
            executor = Executors.newFixedThreadPool(2);
            repository = new PoolBackedRepository(pool);
            intake = new BookingIntake(new BookingWorker(repository), executor);
        }

        @Override
        public synchronized void close() {
            if (closed) {
                return;
            }
            executor.shutdown();
            try {
                if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                    executor.shutdownNow();
                    if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                        throw new IllegalStateException(
                                "Tasks still running; pool remains open");
                    }
                }
            } catch (InterruptedException failure) {
                executor.shutdownNow();
                Thread.currentThread().interrupt();
                throw new IllegalStateException(
                        "Interrupted during shutdown; pool remains open",
                        failure);
            }
            pool.close();
            closed = true;
        }
    }

    static void testLeakedLease() {
        MeteredPool pool = new MeteredPool();
        LeakyRepository broken = new LeakyRepository(pool);
        broken.save(new BookingJob("BK-LEAK", "TENANT-A"));
        check(pool.borrowed() == 1 && pool.returned() == 0
                && pool.active() == 1, "Leak was not detected");

        try {
            pool.close();
            throw new AssertionError("Expected active lease warning");
        } catch (IllegalStateException expected) {
            check("Leases still active: 1".equals(expected.getMessage()),
                    "Unexpected leak diagnostic");
        }
        // Chỉ cleanup cho demo; sửa đúng là try-with-resources trong save().
        broken.releaseForDemoOnly();
        pool.close();
        check(pool.isClosed() && pool.active() == 0
                && pool.borrowed() == pool.returned(), "Lease not returned");
        System.out.println("Roi ri connection lease: detected");
    }

    static void testCapturedClosedRequest() {
        ManualExecutor executor = new ManualExecutor();
        RequestScope request = new RequestScope("BK-OLD", "TENANT-A");
        CompletableFuture<Void> broken = CompletableFuture.runAsync(
                () -> request.tenantId(), executor);
        request.close(); // Task chưa được chạy.
        executor.drain();

        try {
            broken.join();
            throw new AssertionError("Expected closed request failure");
        } catch (CompletionException expected) {
            check(expected.getCause() instanceof IllegalStateException
                    && "Request scope closed".equals(
                            expected.getCause().getMessage()),
                    "Unexpected request-scope error");
        }
        System.out.println("Request het scope trong task: detected");
    }

    static void testThreadLocalLeak() {
        ManualExecutor executor = new ManualExecutor();
        List<String> seen = new ArrayList<>();
        executor.execute(() ->
                TenantContext.setUnsafeForDemo("TENANT-A"));
        executor.execute(() -> seen.add(TenantContext.current()));
        executor.drain(); // Cùng thread test mô phỏng worker được tái sử dụng.
        check(seen.equals(List.of("TENANT-A")),
                "Stale tenant context was not observed");
        TenantContext.clear(); // Dọn lỗi demo trước khi test cách đúng.

        executor.execute(() ->
                TenantContext.runWith("TENANT-B", () ->
                        check("TENANT-B".equals(TenantContext.current()),
                                "Wrong scoped tenant")));
        executor.drain();
        check(TenantContext.current() == null,
                "Tenant context was not cleaned");
        System.out.println("Tenant ThreadLocal bi giu: detected");
    }

    static void testSafeHandoffAndFailure() {
        MeteredPool pool = new MeteredPool();
        PoolBackedRepository repository = new PoolBackedRepository(pool);
        ManualExecutor executor = new ManualExecutor();
        BookingIntake intake =
                new BookingIntake(new BookingWorker(repository), executor);

        RequestScope request = new RequestScope("BK-OK", "TENANT-B");
        CompletableFuture<Void> saved;
        try (RequestScope scope = request) {
            saved = intake.submit(scope);
            check(executor.pendingCount() == 1, "Job not queued");
            check(repository.find("BK-OK") == null, "Job ran too early");
        }
        executor.drain(); // Chạy sau khi request đã đóng.
        saved.join();
        check(repository.find("BK-OK") != null
                && pool.active() == 0 && pool.borrowed() == 1
                && pool.returned() == 1, "Safe job leaked a lease");
        check(TenantContext.current() == null, "Context leaked after task");

        CompletableFuture<Void> failed;
        try (RequestScope scope =
                new RequestScope("BK-FAIL", "TENANT-C")) {
            failed = intake.submit(scope);
        }
        executor.drain();
        try {
            failed.join();
            throw new AssertionError("Expected save failure");
        } catch (CompletionException expected) {
            check(expected.getCause() instanceof IllegalStateException
                    && "Simulated save failure".equals(
                            expected.getCause().getMessage()),
                    "Unexpected failure");
        }
        check(pool.active() == 0 && pool.borrowed() == 2
                && pool.returned() == 2, "Failed job leaked lease");
        check(TenantContext.current() == null,
                "Failed job leaked tenant context");
        pool.close();
        check(pool.isClosed(), "Pool was not closed");
        System.out.println("Handoff va xu ly loi: lease/context da dong");
    }

    static void testRuntimeOwnership() {
        AppRuntime runtime = new AppRuntime();
        try (AppRuntime app = runtime) {
            CompletableFuture<Void> job;
            try (RequestScope scope =
                    new RequestScope("BK-RUNTIME", "TENANT-D")) {
                job = app.intake.submit(scope);
            }
            job.join();
            check(app.pool.active() == 0, "Runtime job leaked lease");
        }
        check(runtime.executor.isTerminated()
                && runtime.pool.isClosed(),
                "Runtime resources not closed");
        System.out.println("Runtime shutdown: executor/pool da dong");
    }

    public static void main(String[] args) {
        testLeakedLease();
        testCapturedClosedRequest();
        testThreadLocalLeak();
        testSafeHandoffAndFailure();
        testRuntimeOwnership();
        System.out.println("Kiem thu Java thuan: PASS");
    }
}
```

Expected output:

```text
Roi ri connection lease: detected
Request het scope trong task: detected
Tenant ThreadLocal bi giu: detected
Handoff va xu ly loi: lease/context da dong
Runtime shutdown: executor/pool da dong
Kiem thu Java thuan: PASS
```

### 6.1. Explaining the Checks

| Test | Broken Path Observed | Fixed Path Confirmed |
| --- | --- | --- |
| `testLeakedLease()` | Borrowed 1, returned 0, active 1; pool refuses to close | Test releases lease to avoid leaving dirty state; good code uses `try-with-resources` |
| `testCapturedClosedRequest()` | Task runs after request closes and Future completes exceptionally | Do not pass request objects into long-lived lambdas |
| `testThreadLocalLeak()` | Second task sees tenant from previous task | `TenantContext.runWith(...)` cleans up in `finally` |
| `testSafeHandoffAndFailure()` | No error when job runs after request; fake save can throw | Lease and tenant context are cleaned on both success and failure paths |
| `testRuntimeOwnership()` | Service uses injected pool and executor | Runtime shuts down executor, awaits tasks, then closes pool |

`ManualExecutor` lets the test deterministically enforce **request closes first, task runs later**. It avoids `Thread.sleep` and does not depend on OS scheduling order. Meanwhile, `AppRuntime` uses a real `ExecutorService`, showing the long-lived owner must wait for tasks to finish before closing the pool. **This is not a multithreaded safety stress test**; tests with real adapters and real pools are still needed per production requirements.

### 6.2. What the Example Does Not Simulate

- `MeteredPool` only counts leases, without holding real physical connections, borrow timeouts, or transactions.
- `PoolBackedRepository` writes to a `ConcurrentHashMap`, providing no ACID properties or crash recovery.
- `RequestScope` is a lesson-managed simulation, not a substitute for Spring/CDI/Servlet request scope semantics.
- `TenantContext` holds simple metadata only and **is not** a security authentication/authorization mechanism.
- `AppRuntime.close()` uses an illustrative timeout. If tasks fail to terminate after waiting, it throws and **does not close the pool that tasks might still be using**. Production needs proper shutdown failure governance, logging, alerting, and job preservation policies.
- Borrow/return counters verify **the demo's behavior**, not replacing metrics/leak detection of real JDBC pools.

## 7. Valid DI Graphs Can Still Have Wrong Lifetimes

A DI container can resolve every bean properly by type. Yet the **scope** relationships below still require scrutiny:

| Consumer | Dependency | Why Is It Dangerous? | Appropriate Design |
| --- | --- | --- | --- |
| Singleton service | Mutable `RequestContext` retained directly | Stale request state may be reused | Pass data via methods; use a proper scoped provider when needed |
| Background worker | Transaction/session from HTTP request | Task running after request expires the session | Worker opens its own transaction via factory/port |
| Singleton repository | A JDBC `Connection` stored in a field | Wrong transactions, premature close, concurrency contention | Inject pool/`DataSource`; borrow per operation |
| Thread pool worker | `ThreadLocal` holding tenant/trace | Values leak into later tasks | Set and remove/restore in `finally` |
| Application runtime | Unclosed HTTP client / executor | Threads/sockets survive past end of serving | Root owns and shuts down in order |
| Singleton cache | Unbounded listener/request list | Retained heap grows with request volume | Unsubscribe, bounded cache/eviction, explicit lifecycle |

### 7.1. A Proxy or Provider Does Not Automatically Solve the Problem

A container can provide a **scoped proxy**: the singleton holds the proxy, and the proxy routes calls to the current request's object. However, if a background task runs **outside request scope**, the proxy cannot find a valid instance. Merely switching to `Provider<RequestContext>` without an active request will not help the task obtain the right context either.

Conversely, if the worker needs a fresh session for the task itself, a `JobSessionFactory.open()` factory makes sense because it **creates a new scope** and hands session-closing responsibility to the worker. Always check the real provider/factory contract; never assume `get()` always creates new instances or keeps singletons.

### 7.2. Do Not Use `WeakReference` as a Default Solution

Weak references help only when **usage semantics allow objects to disappear whenever GC decides**, such as certain auxiliary caches. They do not replace closing sockets/connections, do not replace timely listener unsubscription, and do not protect transactions. If a cache must retain data for a guaranteed duration, weak references can make behavior unpredictable.

For memory retention, first find **which strong references are holding the object**. For resource leaks, find **who has the duty to close/release**. Match the tool to the exact leak type.

## 8. When Does a Pool Exhaust Connections Without a Leak?

Not every "high active pool count" symptom is a forgotten `close()`:

- **Slow SQL, locks, or deadlocks** hold transactions long, keeping connections unreturned despite proper cleanup.
- **Pool too small** relative to real concurrency causes many requests to wait.
- **Large task queues** spawn bursts of concurrent transactions or hold connections while waiting on other I/O.
- **Overly broad transaction boundaries** hold connections across slow unnecessary network calls.
- **Dead connections** from timeouts/network require pool-library validation and eviction policies.

Inspect **borrow duration**, active/idle/pending counts, SQL latency, lock waits, and concurrent request volume before concluding. Pool leak detection usually sets a time threshold; a legitimate long-running transaction may trigger false-positive leak warnings.

### 8.1. Do Not Return Connections Before the Transaction Actually Finishes

The opposite of forgetting to close is **closing too early**. For example, a multi-step use case needs the same transaction; if a repository opens and closes a connection per method outside transaction manager control, the steps may not share the same transaction. The owner should be the **unit of work/transaction boundary**, not necessarily a lone `save` method.

This is a trade-off between **short resource lifetime** and **transactional consistency**. Connection hold time must match the contract, and cannot be arbitrarily shrunk in ways that break business invariants.

## 9. Listeners, Caches, and Callbacks Have Lifecycles Too

DI often makes long-lived services accessible to many components. If a request registers a callback onto a singleton event bus without unsubscribing, the bus retains the listener and everything the listener captures:

```java
// Conceptual anti-pattern:
eventBus.subscribe(event -> handleWith(requestContext, event));
// Never unsubscribed when request ends.
```

Diagnostic checkpoints:

1. **Who owns the subscription?** Request, session, UI screen, or an application-lived module?
2. **Does the API return a closeable registration/handle?** If so, the owner closes it in `finally`, `close()`, or matching lifecycle callbacks.
3. **What does the callback capture?** `this`, large request bodies, security contexts, or an entity graph?
4. **Is the subscription intentionally application-wide?** If so, callbacks should be stateless or manage state explicitly.

Caches also require size bounds, eviction policies, TTLs, and invalidation management. An unbounded singleton cache holding every request result does not necessarily leak via missing `close()`, yet causes **unbounded retention**. Diagnostic findings should describe the exact mechanism rather than blaming every case on a GC bug.

## 10. From Plain Java to a DI Container: What Must Still Be Checked?

When moving an application to Spring, CDI, or another container, ownership principles remain identical:

- **Registration/resolution** answers which bean is supplied to a constructor. It does not automatically prove the bean's scope fits the consumer.
- **Singleton** is an instance-sharing scope; it is not a guarantee of thread safety or lack of request state.
- **Request scope / transaction scope** has start/end timestamps; delayed callbacks may no longer have an active scope.
- **Destroy callbacks** are invoked per container rules only on objects it truly manages; never assume externally created and injected resources are closed properly automatically.
- **Provider/lazy/proxy** can change resolution timing and scope behavior yet cannot fix bad responsibility boundaries or task queue leaks.
- **Wiring tests** catch missing/ambiguous beans; **lifecycle/integration tests** observe connection returns, executor shutdown, request context cleanup, and listener unsubscription.

You do not need to force every adapter to implement `AutoCloseable` if it merely **borrows** a runtime-owned resource. For example, `BookingRepository` using `DataSource` should not close the whole pool at the end of a method. Conversely, an adapter creating its own files/sockets holds independent ownership and needs a clear cleanup contract.

### 10.1. Placing Tests at the Right Boundaries

| Test Type | What Must Be Proven | Example |
| --- | --- | --- |
| Ownership unit test | Every borrow has a return, even on exceptions | Fake pool asserting `borrowed == returned` |
| State isolation unit test | Next task never sees old tenant | Submit two sequential tasks on fake executor |
| Use-after-close unit test | Post-response task cannot access request object | Manual executor closing scope before `drain()` |
| Wiring test | Container wires right scopes and implementations | Boot context with real configuration |
| JDBC integration test | Logical connection returns to pool, transaction finishes | Pool metrics + test database |
| Load/soak test | No unbounded growth in active leases/retained heap under steady load | Run many iterations, observe post-drain baseline |
| Shutdown test | Executor/client/pool close in right order | Await in-flight jobs, verify pool closes |

Do not treat a unit test using `HashMap` as proof that the real driver does not leak. It verifies only the **code-level ownership rules** simulated by the test. Conversely, you do not need to boot Spring and a database merely to check whether a callback cleans `ThreadLocal` in `finally`.

## 11. Common Wrong Fixes

| Approach | Why Insufficient or Dangerous | Proper Handling |
| --- | --- | --- |
| Raise `maxPoolSize` when pool exhausts | Shifts pressure to DB, hides leaks/slow SQL | Measure borrow duration, return leases properly, bound concurrency |
| Raise heap when live memory grows | Delays OOM without removing reference retention sources | Find GC roots/retained size and fix caches/listeners/queues |
| Schedule `System.gc()` to "fix leaks" | Does not close resources per contract, does not remove strong refs | Fix owners and explicit cleanup |
| Use `WeakReference` for all references | Does not fix sockets, transactions, or listener semantics | Identify retention paths and true weak-cache needs |
| Switch singleton to prototype without analysis | Increases allocations and opens extra clients/pools | Identify which state must be separate vs. shared resources |
| Enable lazy/proxy to dodge scope errors | Post-request tasks may still lack valid contexts | Snapshot data, create per-task scopes |
| Store connection in repository `final` field | Does not make sessions thread-safe and can retain wrong lifetimes | Inject pool/factory, borrow/return per transaction |
| Ignore `CompletableFuture` because response sent | Late task failures go unhandled; queues retain data | Track status/exceptions, retries, and cleanup |
| Call `ThreadLocal.remove()` only on happy path | Exceptions leave stale tenant on worker thread | Always clean up in `finally` |
| Close pool right after `executor.shutdown()` | Running tasks still use the pool | Await/drain tasks before closing dependencies |
| Create new HTTP client or executor per request | Leaks threads/sockets, repeats startup/cleanup | Root owns shared resources per demand |
| Tweak annotations while static field holds request | Runtime still retains strong references | Find all reference paths including statics/caches/listeners |

## 12. Self-Assessment Exercises

**Exercise 1 — Connection or pool?** `BookingRepository` is injected with `DataSource`; on each `save`, it calls `getConnection()` without closing the connection. After a few hundred requests, active connections rise. Who is responsible for fixing this?

*Hint:* The connection-borrowing path/transaction owner must return the logical connection per contract, typically via `try-with-resources` or the transaction manager. The runtime/container closes the pool on app shutdown; do not close the pool after each `save`.

**Exercise 2 — Are reference cycles leaks?** A `Parent` holds `Child`, and `Child` points back to `Parent`. When no GC root references either of them, must Java keep them forever?

*Hint:* No. Java GC can collect entire unreachable object graphs even with circular references. Leaks caused by strong references from GC roots or unclosed off-heap resources are separate issues.

**Exercise 3 — Singleton with `final` field.** Singleton `BookingService` holds `private final RequestContext context` created from the first request. Is this safe for later requests?

*Hint:* No. `final` neither extends valid scope nor isolates tenants; pass request data or use a properly contracted scoped dependency.

**Exercise 4 — Delayed tasks.** A lambda captures `HttpServletRequest` and runs on an executor after the response. How do you write a deterministic test reproducing this failure?

*Hint:* Use a manual executor, create a simulated request/scope, submit, close scope, and then `drain()`. Hand off safely with an immutable command; let the worker open its own resources.

**Exercise 5 — Dirty thread-local.** A worker pool processes tenant A and then tenant B. Why can tenant B see the old trace/tenant even when the service has no mutable fields?

*Hint:* `ThreadLocal` lives per reused thread, not per request. Set values around the task and remove/restore in `finally`; test failure paths as well.

**Exercise 6 — Leak or slow transaction?** Metrics show high active connections and waiting requests, yet transactions eventually return connections. Should you immediately conclude a leak?

*Hint:* Not yet. Measure borrow duration, SQL latency, lock waits, concurrency, and pool capacity. Long retention can be a performance/transaction-boundary issue even without missing closes.

**Exercise 7 — Listeners.** A request-scoped service registers a callback on a singleton event bus and finishes without unsubscribing. What can be retained?

*Hint:* The event bus can retain the callback and any objects captured by it, including request contexts or large payloads. Registration handles and lifecycle cleanup, or subscription redesign, are needed.

**Exercise 8 — Shutdown.** The runtime calls `executor.shutdown()` and immediately closes the pool while tasks are still writing to the database. What is wrong?

*Hint:* `shutdown()` stops new submissions without awaiting running tasks. Coordinate stopping ingress, awaiting/draining tasks, and only then closing the pool.

**Exercise 9 — Regression testing.** After fixing the code, active leases equal 0 in a single-threaded unit test. Is that enough to guarantee production won't leak?

*Hint:* No. Integration tests with real pools and monitoring metrics under load/exceptions/shutdown are needed; the unit test only verifies one logical scenario.

## 13. Checklist When Facing Resource or State Leaks

- Identified the **leak category**: unreturned resources, heap retention, cross-request state, or use-after-close?
- Documented **owner, borrower, and scope expiration** for connections, sessions, executors, clients, listeners, and tasks?
- Do borrow/open operations have **cleanup on all paths**, including exceptions, timeouts, and cancellations?
- Do any singletons/statics/caches/listeners/queues hold per-request objects or large payloads too long?
- Are `ThreadLocal`/MDC values set and removed/restored inside `finally` for every task?
- Do asynchronous workers receive **immutable commands** instead of short-lived requests/sessions/streams?
- Do background tasks open **their own sessions/transactions** and close them under the right owner?
- Are connection pools and executors shared at reasonable scopes, with appropriate bounds/backpressure?
- Diagnosing with **active/idle/pending counts, borrow duration, thread count, queue length, live heap, and retained paths** instead of total heap alone?
- Distinguished **connections held long by slow SQL** from **forgotten connection returns**?
- Tested when requests finish before tasks, when adapters throw, and when the app shuts down?
- Verified how the container manages scopes/destroy callbacks for resources **truly under its ownership**?
- Monitored post-deploy to confirm active leases, memory, and thread baselines return to expected levels?

**DI diagnostics do not stop at checking whether the container injected all beans.** When a dependency lives too long, is retained too tightly, or closes too early, the application can still leak resources, mix state, and fail asynchronously. **Constructor injection** shows what the service needs, the **composition root/runtime** manages long-lived resources, while requests/transactions/workers own short-lived leases and states. Using plain Java to reproduce and count open/close events, then measuring actual resources in the real runtime, catches and fixes lifecycle bugs before scaling out with a DI container.

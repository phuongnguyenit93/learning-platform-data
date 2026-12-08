# Managing Resource Initialization and Shutdown in Manual Wiring

## 1. Manual DI is not just passing parameters to constructors

**Dependency Injection (DI)** separates *consuming dependencies* from *creating and wiring* them. In plain Java, we can create objects with `new` at the **composition root** (the wiring point near application startup) and pass them into services that need them via constructors.

When a dependency is a pure calculation object, wiring is usually straightforward. But for lifecycle-managed resources such as files, sockets, connected clients, executors, transactions, or connection pools, three additional questions must be answered:

1. **When and in what order are they initialized?** Which object must exist first to construct the next object?
2. **Who owns the resource?** Which component is responsible for closing the resource and ensuring it stays alive while in use?
3. **When, in what order, and how are errors handled on shutdown?** If initialization succeeds halfway and then fails, are already-opened resources cleaned up?

A DI container can assist with parts of this, yet **scope and lifecycle remain design decisions even without a framework**. The composition root is the place with enough visibility to make those decisions.

An insufficiently safe example:

~~~java
final class OrderService {
    private final FileOrderStore store = new FileOrderStore(/* path */);
    // The business service has to know how to create the resource.
    // Unclear who closes the store and when.
}
~~~

The snippet above is sketch code, not standalone compilable. It illustrates a responsibility risk: the order-processing class chooses the file resource itself, opens it, and must deal with closing the file itself. When the service is shared, tested, or partially initialized, responsibilities become hard to control.

Instead, a business class should receive a **usage contract** from outside. The wiring point creates the resource, supplies it to the business class, and takes responsibility for releasing it.

## 2. Distinguishing plain objects, resources, and ownership

Not every injected object needs `close()` called on it:

| Dependency | Usually needs closing? | Lifecycle decision |
| --- | --- | --- |
| Immutable calculator or formatter | No | Can be shared across services if thread-safe |
| In-memory collection-backed repository | Usually no | Depends on whether data lives per application or per task |
| `BufferedWriter`, `InputStream`, socket | Yes | Close when the owning scope ends |
| `ExecutorService` | Requires `shutdown()`/`awaitTermination()` | Stop accepting tasks, finish active tasks, then release |
| Pooled connection | Calling `close()` returns connection to pool | Must be returned promptly; pool has its own lifecycle |
| HTTP or database client | Depends on library and connection management | Read API contract; if it owns resources, close at shutdown |

Two kinds of relationships must be distinguished:

- **Owning:** the component opens/creates a resource or explicitly accepts management responsibility; when its lifecycle ends, it must close the resource.
- **Borrowing:** the component receives a reference to invoke methods; it does not unilaterally close it because the resource may still be used elsewhere.

In manual DI, a useful rule of thumb is that **the composition root—or a lifecycle-managing object created at the composition root—owns wired resources**. Services receiving references generally only borrow them for use.

For example, a shared `OrderService` using `FileOrderStore` and `FileAuditLog` **should not call `close()` itself** after every order. Resources shared across the application must remain alive until the application stops accepting work.

### Lifecycle contracts must be explicit

Simply having a `close()` method on a type is not enough to tell a recipient whether it is allowed to close it. Express ownership through program structure, API documentation, or method names like `open()`, `acquire()`, and `borrow()`. If a caller owns a resource, provide an actual code path guaranteeing it is closed even when exceptions occur.

## 3. Initialization and shutdown order: opposite directions along the dependency graph

An example has these components:

- `FileOrderStore` opens the order storage file.
- `FileAuditLog` opens the event log file.
- `OrderService` receives the two usage contracts and owns neither file.
- `ApplicationGraph` creates, wires, and holds ownership of both resources.

~~~mermaid
flowchart TD
    Root["ApplicationGraph / composition root"]
    Store["FileOrderStore (resource: orders.csv)"]
    Audit["FileAuditLog (resource: audit.log)"]
    Service["OrderService (business)"]
    Root -->|"1. opens"| Store
    Root -->|"2. opens"| Audit
    Root -->|"3. constructs"| Service
    Service -->|"borrows OrderStore"| Store
    Service -->|"borrows AuditLog"| Audit
~~~

**Initialization:** open store → open audit → create service. **Shutdown:** stop work using the service → close audit → close store.

Closing in **reverse order of opening** is a common rule, especially when a later-created resource holds a reference to an earlier-created one. Most importantly, shutdown order must **actually respect the dependency graph**: never close a resource while another component still needs to use it.

If opening `audit` fails after `store` has already opened, `store` must be closed immediately. This is called **cleanup on partial initialization failure**. Writing `try-with-resources` only around the main execution flow while forgetting failure points during graph construction can still leak resources.

## 4. Complete plain Java example: wiring and lifecycle ownership

The following example uses Java 11 or later; no Spring, annotations, or DI container are required. It writes orders to `orders.csv` and events to `audit.log` inside the `manual-di-output` directory.

Save everything into `ManualDiLifecycleDemo.java`:

~~~java
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.nio.file.StandardOpenOption;
import java.util.Objects;

public final class ManualDiLifecycleDemo {

    // Business contracts. Do not require the service to close dependencies itself.
    public interface OrderStore {
        void save(String orderId, long amountVnd) throws IOException;
    }

    public interface AuditLog {
        void record(String event) throws IOException;
    }

    // Adapter owning a concrete BufferedWriter.
    public static final class FileOrderStore
            implements OrderStore, AutoCloseable {
        private final BufferedWriter writer;

        public FileOrderStore(Path path) throws IOException {
            this.writer = Files.newBufferedWriter(
                    Objects.requireNonNull(path, "path"),
                    StandardCharsets.UTF_8,
                    StandardOpenOption.CREATE,
                    StandardOpenOption.APPEND);
        }

        @Override
        public void save(String orderId, long amountVnd) throws IOException {
            writer.write(orderId + "," + amountVnd);
            writer.newLine();
            writer.flush();
        }

        @Override
        public void close() throws IOException {
            writer.close();
        }
    }

    public static final class FileAuditLog
            implements AuditLog, AutoCloseable {
        private final BufferedWriter writer;

        public FileAuditLog(Path path) throws IOException {
            this.writer = Files.newBufferedWriter(
                    Objects.requireNonNull(path, "path"),
                    StandardCharsets.UTF_8,
                    StandardOpenOption.CREATE,
                    StandardOpenOption.APPEND);
        }

        @Override
        public void record(String event) throws IOException {
            writer.write(event);
            writer.newLine();
            writer.flush();
        }

        @Override
        public void close() throws IOException {
            writer.close();
        }
    }

    public static final class OrderService {
        private final OrderStore orders;
        private final AuditLog audit;

        public OrderService(OrderStore orders, AuditLog audit) {
            this.orders = Objects.requireNonNull(orders, "orders");
            this.audit = Objects.requireNonNull(audit, "audit");
        }

        public void placeOrder(String orderId, long amountVnd)
                throws IOException {
            if (orderId == null || !orderId.matches("[A-Z0-9-]+")) {
                throw new IllegalArgumentException("Invalid order ID");
            }
            if (amountVnd <= 0) {
                throw new IllegalArgumentException("Amount must be positive");
            }

            orders.save(orderId, amountVnd);
            audit.record("ORDER_SAVED:" + orderId);
        }

        // No close(): the service only borrows both dependencies.
    }

    // Owns resources opened at the composition root.
    public static final class ApplicationGraph implements AutoCloseable {
        private final FileOrderStore store;
        private final FileAuditLog audit;
        private final OrderService service;
        private boolean closed;

        private ApplicationGraph(FileOrderStore store, FileAuditLog audit) {
            this.store = store;
            this.audit = audit;
            this.service = new OrderService(store, audit);
        }

        public static ApplicationGraph open(Path directory)
                throws IOException {
            Files.createDirectories(
                    Objects.requireNonNull(directory, "directory"));

            FileOrderStore store = null;
            FileAuditLog audit = null;

            try {
                store = new FileOrderStore(
                        directory.resolve("orders.csv"));
                audit = new FileAuditLog(
                        directory.resolve("audit.log"));

                return new ApplicationGraph(store, audit);
            } catch (IOException | RuntimeException failure) {
                // Reverse open order; preserve original error and attach close errors.
                closeAfterStartFailure(audit, failure);
                closeAfterStartFailure(store, failure);
                throw failure;
            }
        }

        private static void closeAfterStartFailure(
                AutoCloseable resource, Exception failure) {
            if (resource == null) {
                return;
            }
            try {
                resource.close();
            } catch (Exception closeError) {
                failure.addSuppressed(closeError);
            }
        }

        public OrderService service() {
            if (closed) {
                throw new IllegalStateException("Graph is closed");
            }
            return service;
        }

        @Override
        public void close() throws IOException {
            if (closed) {
                return;
            }
            closed = true;

            IOException firstFailure = null;
            try {
                audit.close(); // Opened later, so close first.
            } catch (IOException failure) {
                firstFailure = failure;
            }

            try {
                store.close(); // Still close even if audit.close() failed.
            } catch (IOException failure) {
                if (firstFailure == null) {
                    firstFailure = failure;
                } else {
                    firstFailure.addSuppressed(failure);
                }
            }

            if (firstFailure != null) {
                throw firstFailure;
            }
        }
    }

    public static void main(String[] args) throws IOException {
        Path directory = Paths.get("manual-di-output");

        try (ApplicationGraph graph = ApplicationGraph.open(directory)) {
            graph.service().placeOrder("ORDER-001", 120_000);
            graph.service().placeOrder("ORDER-002", 250_000);
        } // graph.close() is always called on exiting the block.
    }
}
~~~

Run in the directory containing the source file:

~~~bash
javac ManualDiLifecycleDemo.java
java ManualDiLifecycleDemo
~~~

After a successful run, you can inspect the two files created inside `manual-di-output`:

~~~text
manual-di-output/
├── orders.csv
└── audit.log
~~~

`orders.csv` will contain two lines `ORDER-001,120000` and `ORDER-002,250000`. `audit.log` will contain the two corresponding events. Running the program again will **append** due to `StandardOpenOption.APPEND`; this is a learning example and does not handle preventing duplicate order saves.

### Why is this design manual DI?

`OrderService` only accepts the two contracts `OrderStore` and `AuditLog` via its constructor. It does not know whether data is saved to files or a database, knows no path, opens no files, and does not decide when to close writers.

`ApplicationGraph.open()` is actual wiring code: it creates two adapters, supplies them to the service, and retains references to manage their lifecycle. It is a **composition root with a lifecycle-managing object**, implemented entirely in plain Java.

The `OrderStore` and `AuditLog` interfaces are helpful at storage and event-logging boundaries where I/O happens. However, using DI **does not require every dependency to be an interface**; a pure calculator can be injected directly by concrete class.

### Why must `OrderService` not call `close()`?

The service only **borrows** the two dependencies to perform business work. If it closed `orders` after placing the first order, the second order would fail. If multiple services share an adapter, one service has no authority to destroy another service's resource. Resource ownership is kept centralized in `ApplicationGraph`.

## 5. Handling partial initialization failures and close exceptions

Two points are frequently overlooked in manual DI:

**Case A — opening the first resource succeeds, opening a subsequent resource fails.**

Suppose `orders.csv` opens successfully, but opening `audit.log` throws `IOException` due to missing write permissions. If `open()` simply exits, the first writer can be left unclosed. In the example, the `catch` block closes `audit` if non-null, then closes `store` if non-null, before rethrowing the initialization exception.

**Case B — closing the first resource fails.**

Suppose `audit.close()` throws `IOException`. We must still attempt to close `store`. If both fail, keep the first exception and attach the later one with `addSuppressed()`. Never let a failure while closing one resource cause all remaining resources to be skipped.

### What does `try-with-resources` handle?

When a scope simply needs to open a resource, perform work, and close it immediately, `try-with-resources` is the cleanest approach:

~~~java
import java.io.BufferedWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

try (BufferedWriter writer = Files.newBufferedWriter(
        Path.of("result.txt"), StandardCharsets.UTF_8)) {
    writer.write("Hello");
}
~~~

`try-with-resources` automatically closes the resource on block exit, even if code inside the block throws an exception. With multiple resources declared left-to-right, Java closes them **right-to-left**; if errors occur while closing, Java preserves additional errors as suppressed exceptions.

In the `ApplicationGraph` example, `try-with-resources` in `main` ensures **the graph is closed**. `ApplicationGraph.open()` itself still must handle **not having finished creating the graph**. There is no complete graph object to close if a constructor or factory throws before returning.

### Why preserve suppressed exceptions?

Suppose the primary operation fails due to rejected data, and then closing also fails. If you keep only the exception from closing, you lose the original root cause. `Throwable.addSuppressed()` preserves both the primary error and errors arising during cleanup. You can inspect them via `exception.getSuppressed()` or the full stack trace.

This feature is particularly useful when a composition root initializes multiple resources whose steps can fail differently.

## 6. Scope determines who uses a resource and until when

**Scope** is the boundary over which an instance is shared. **Lifecycle** is the progression from creation → usage → closing. In manual DI, both are implemented by your own code.

| Scope | Where initialized? | When ended? | Examples |
| --- | --- | --- | --- |
| Application-wide | Startup / composition root | After stopping new work and finishing in-flight work, before process exit | Shared clients, connection pools, request-stateless services |
| Per request / per task | Start of request or job | In `finally`/`try-with-resources` when request/job finishes | Task-specific transactions, streams, or sessions |
| Per method | Right before the I/O operation | When the operation block exits | Reading one file or loading temporary data |
| Per dedicated object | Factory at the moment needed | According to the owning object's contract | An independent working session |

A common design uses **long-lived app-scoped resources**, while business services may be long-lived or created per request. Even if a fresh `OrderService` is created for each request while receiving the same shared `OrderStore`, you must still wait for all active requests to finish before closing the store.

Conversely, passing a connection valid for a single transaction into an application-lifetime service can lead to **scope mismatch**: the service retains a reference to an expired resource, or multiple requests share a connection never designed for concurrent sharing.

### Shared resources and thread safety

In the example, `ApplicationGraph` uses two `BufferedWriter` instances for **sequential** execution in `main`. Do not assume those two adapters can safely handle concurrent writes from multiple requests and still produce valid, un-interleaved lines. Moving to a multithreaded server requires proper synchronization, write queues, or an appropriate storage solution.

`ApplicationGraph.closed` is likewise only for single-threaded use in the lesson. It **does not guarantee thread-safe shutdown**. For a server, you must coordinate stopping incoming requests, waiting for running tasks to complete, and preventing new tasks from starting before closing resources. Merely marking a flag `volatile` does not replace that coordination workflow.

## 7. Shutdown sequence for long-running applications

In short command-line tools, wrapping the entire run in `try-with-resources` is clear enough. Long-running web applications, queue consumers, or workers usually require **graceful shutdown**:

1. **Stop accepting new work:** accept no more requests, messages, or jobs.
2. **Wait for or controllably cancel in-flight work:** respect timeouts and business policies. Do not close resources while tasks are still writing.
3. **Close application-owned resources in the proper order:** consumers/workers, sessions, clients, pools... according to dependency relationships.
4. **Record close failures and complete:** if one resource fails to close, still attempt to close remaining ones; route errors to logs/monitoring.

A server may use OS or framework shutdown hooks or lifecycle callbacks, while avoiding two shutdown paths racing to close the same resources. In production operations, the shutdown path should be consistent and tolerate being invoked more than once.

A factory or composition root can expose `ApplicationGraph.close()` to the shutdown coordinator, rather than letting individual services register shutdown hooks themselves. For executors, use the APIs to stop accepting tasks, await completion, and force cancellation when necessary—do not equate that with `close()` on arbitrary resources.

### Is `AutoCloseable` always idempotent?

No. **The `AutoCloseable` interface does not guarantee that every implementation can be closed multiple times without side effects.** If you want a graph manager to allow repeated `close()` calls, design and test that behavior explicitly. In the example, `ApplicationGraph` sets a `closed` flag to avoid attempting to close the writers twice in a single-threaded context, yet that behavior is an explicit decision of `ApplicationGraph`.

## 8. Testing wiring and resource cleanup in plain Java

DI enables testing business logic without opening real files. At the same time, wiring tests must confirm resources are opened, used, and closed at the right times. The two test types protect two different responsibilities.

### 8.1. Testing business logic with non-resource-holding fakes

Create `ManualDiLifecycleDemoTest.java` in the same directory as the main program:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

public final class ManualDiLifecycleDemoTest {
    static final class InMemoryStore
            implements ManualDiLifecycleDemo.OrderStore {
        int saves;
        String lastId;

        @Override
        public void save(String orderId, long amountVnd) {
            saves++;
            lastId = orderId;
        }
    }

    static final class InMemoryAudit
            implements ManualDiLifecycleDemo.AuditLog {
        int records;

        @Override
        public void record(String event) {
            records++;
        }
    }

    static void check(boolean value, String message) {
        if (!value) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) throws IOException {
        InMemoryStore store = new InMemoryStore();
        InMemoryAudit audit = new InMemoryAudit();
        ManualDiLifecycleDemo.OrderService service =
                new ManualDiLifecycleDemo.OrderService(store, audit);

        service.placeOrder("ORDER-123", 75_000);
        check(store.saves == 1, "Must save exactly one order");
        check("ORDER-123".equals(store.lastId), "Wrong order ID");
        check(audit.records == 1, "Must record exactly one event");

        try {
            service.placeOrder("invalid id", 1_000);
            throw new AssertionError("Must reject invalid order ID");
        } catch (IllegalArgumentException expected) {
            check(store.saves == 1, "Must not save invalid order");
            check(audit.records == 1, "Must not log invalid order");
        }

        // Real verification: graph creates, writes, and closes files in the right scope.
        Path temporary = Files.createTempDirectory("manual-di-test-");
        try {
            try (ManualDiLifecycleDemo.ApplicationGraph graph =
                    ManualDiLifecycleDemo.ApplicationGraph.open(temporary)) {
                graph.service().placeOrder("ORDER-456", 60_000);
            }

            List<String> orders = Files.readAllLines(
                    temporary.resolve("orders.csv"),
                    StandardCharsets.UTF_8);
            List<String> events = Files.readAllLines(
                    temporary.resolve("audit.log"),
                    StandardCharsets.UTF_8);

            check(orders.size() == 1, "Must have one order line");
            check("ORDER-456,60000".equals(orders.get(0)),
                    "Incorrect order content");
            check(events.size() == 1, "Must have one event");
            check("ORDER_SAVED:ORDER-456".equals(events.get(0)),
                    "Incorrect event content");
        } finally {
            Files.deleteIfExists(temporary.resolve("audit.log"));
            Files.deleteIfExists(temporary.resolve("orders.csv"));
            Files.deleteIfExists(temporary);
        }

        System.out.println("All tests passed.");
    }
}
~~~

Run:

~~~bash
javac ManualDiLifecycleDemo.java ManualDiLifecycleDemoTest.java
java ManualDiLifecycleDemoTest
~~~

The business test uses fakes so it needs no file environment. The wiring test uses a temporary directory, verifies data is written and readable after `try-with-resources` closes the graph, and cleans up temporary files.

### 8.2. Lifecycle scenarios that should have dedicated tests in real projects

| Scenario | What to verify |
| --- | --- |
| Opening the second resource fails | The first resource was already closed |
| One resource throws in `close()` | Other resources are still attempted to be closed |
| Calling `close()` again | Behavior matches your documented idempotency contract |
| Service uses a resource after shutdown | Usage is blocked or returns a clear error |
| In-flight request during shutdown | Waiting, cancellation, and release respect timeouts |
| Shared resource receives concurrent calls | Data does not race or break consistency |

The main lesson example does not simulate close failures because `BufferedWriter` does not offer a simple, deterministic way to force failures in a learning environment. In production code, you can pass an abstraction managing `AutoCloseable` into the lifecycle-owning class to inject fakes that throw on demand. Do not rely on random filesystem failures to test this path.

## 9. Common mistakes when managing resources in manual DI

| Practice | Risk | Fix |
| --- | --- | --- |
| Service calls `new` to open a connection and holds it privately | Creation is scattered; hard to know where to close | Move resource creation and ownership to the composition root or a clearly contracted factory |
| Service receives a shared client and calls `close()` after each request | Other services/requests lose the resource | Distinguish borrowing from ownership |
| Initializing multiple resources sequentially without cleanup `catch` | Leaks when an intermediate step fails | Clean up already-opened resources in reverse order |
| First `close()` throws, skipping remaining resources | Leaks additional resources | Attempt to close all, using suppressed exceptions |
| Supplying a request-scoped connection to a singleton service | Reuses closed connections or shares across wrong scopes | Align lifetimes or use a per-request factory |
| Closing a pool while tasks are still accessing data | Requests fail during shutdown | Stop accepting work and drain requests before closing the pool |
| Assuming every `close()` is idempotent | Repeated closes can fail | Design an explicit closing contract |
| Holding mutable per-request state in a singleton | Race conditions, mixed data across requests | Choose suitable scope and minimize shared mutable state |
| Opening/closing a database connection per operation by recreating the whole pool | Huge overhead and potential resource exhaustion | Use an app-level pool; acquire/release connections per task scope |
| Assuming opening a file and writing a log are one transaction | Order saved successfully while logging fails | Have a business consistency strategy, retries, or outbox where needed |

In particular, **technical lifecycle is not the same as business atomicity**. In the example, if `orders.save` completes but `audit.record` fails, the order may already be saved. Even when the graph closes cleanly, the application still needs an appropriate mechanism to handle that state. DI helps separate responsibilities and test; it does not replace transactions.

## 10. When is a DI container needed and what knowledge still applies?

A handwritten composition root works well when the number of dependencies is moderate, configuration is easy to follow, and resource lifetimes can be expressed directly. Centralized `new` code at startup is easy to locate, easy to control, and requires no framework.

When a system has many modules, multiple per-environment implementations, multiple scopes, or complex lifecycle relationships, a DI container can help construct the object graph, detect missing dependencies, manage scopes, and invoke shutdown callbacks per each framework's mechanism.

Yet even with a container, you still must decide:

- Which dependencies are required and what are the right abstractions?
- Which components are singleton, request-scoped, or transient?
- Who owns connections, pools, and threads? When must they close?
- Does shutdown wait for tasks to finish?
- If initialization fails partway through, what cleanup mechanism does the framework have, and what must your adapter code guarantee?

**A framework automates wiring; it does not automatically understand ownership or business constraints outside configuration contracts.** Learning lifecycle management in plain Java helps you read and configure containers accurately.

## 11. Practice exercises

**Exercise 1 — Add a third resource.** Add a `FileMetricsSink` opening `metrics.log` to `ApplicationGraph`. Adjust opening and closing order. If opening metrics fails, which resources must be closed? Write a table listing each failure scenario and which handles must be released.

**Exercise 2 — Simulate close failures.** Create a `TrackedResource implements AutoCloseable` accepting a name and an event list. When `close()` is called, it records `closed:<name>` into the list. Wire two resources with `try-with-resources` to demonstrate Java closes right-to-left. Have the first-closed resource throw an exception and observe `getSuppressed()` when an operation inside the block also throws.

**Exercise 3 — Design scopes.** Suppose a service handles 100 concurrent requests, where the connection pool lives for the entire application lifetime while each request needs its own transaction. Sketch where the pool is initialized, where connections are acquired/closed, when commit/rollback happens, and the graceful shutdown order.

**Exercise 4 — Analyze ownership.** Two services share one HTTP client supplied by the composition root. One service wants to close the client inside `process()` to “save resources.” Explain why this can be wrong and propose proper lifecycle management.

To test yourself, trace an object from creation to closing and answer: **Who opens it? Who is using it? Who has the authority to close it? If initialization fails partway through, who cleans up? If closing fails, what happens to the remaining resources?** Once you can answer these questions, you have mastered a crucial part of **manual Dependency Injection** before moving on to a DI container.

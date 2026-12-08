# Connections, Thread Pools, and Network Clients in the Dependency Graph

In the **Resource Ownership** chapter of the **Dependency Injection (DI)** module, wiring objects through constructors is only half the job. If an object depends on a **database connection**, **thread pool**, or **network client**, you also need to know **who creates it, who may use it, who closes it, and at what point it is closed**. A dependency graph can be type-correct and still lifecycle-broken: a connection closed too early, threads running after a client has closed, or resources never reclaimed when the application stops.

DI and **Inversion of Control (IoC)** separate *where dependencies are used* from *where they are created and wired*. For stateful resources, an additional concept is required: **lifecycle ownership** (*resource ownership*). The **composition root** or the runtime it constructs usually owns long-lived resources; business classes receive the contracts they need via **constructor injection** and do not decide on their own when those resources are closed. This lesson presents these principles in plain Java before using a DI container.

After this lesson, you will be able to:

- Distinguish the **creator**, **owner**, and **borrower/user** of a resource in an object graph.
- Choose appropriate lifecycles for JDBC connections, connection pools, `ExecutorService`, and HTTP/network clients.
- Explain why `AutoCloseable`, `final`, singletons, or interfaces **do not by themselves decide** who may call `close()`.
- Design a composition root with startup, shutdown, and rollback paths when startup fails.
- Test connection return, thread pool shutdown, and client closing in plain Java, without a real database or network.
- Recognize risky cases where asynchronous tasks still use dependencies while the application is shutting down.

## 1. Ownership Differs from Dependency Relationships

Suppose `BookingService` is injected with `BookingRepository` and `NotificationSender`. It needs these objects to fulfill a request, yet **does not necessarily own** the underlying resources. `BookingRepository` may borrow a connection from a pool; `NotificationSender` may use a shared HTTP client and executor.

The following three roles are typically distinct:

| Role | Question to Answer | Example |
| --- | --- | --- |
| **Creator** | Who calls the constructor or factory to obtain the instance? | `ApplicationRoot` creates the connection pool |
| **Owner** | Who decides when the instance's lifecycle ends and is responsible for reclaiming it? | `AppRuntime.close()` closes the pool when the whole application stops |
| **User / borrower** | Who is only permitted to invoke behavior or use the resource for a bounded duration? | Repository borrows a connection from the pool for a single transaction |

The creator is typically the initial owner, yet **ownership can be transferred**: the composition root creates the resources and returns an `AppRuntime implements AutoCloseable`, from which point the runtime takes responsibility for closing. A user should not close a shared resource just because it holds a reference to it.

### 1.1. Example of a Graph with Two Kinds of Edges

```mermaid
flowchart TB
    Root["ApplicationRoot<br/>creates and transfers ownership"]
    Runtime["AppRuntime<br/>lifecycle owner"]
    Service["BookingService<br/>consumer"]
    Repository["BookingRepository<br/>data persistence port"]
    Notifier["NotificationSender<br/>notification port"]
    Pool["Connection Pool<br/>shared resource"]
    Executor["ExecutorService<br/>thread pool"]
    Client["Network Client<br/>shared resource"]
    Conn["Connection Lease<br/>borrowed per operation"]

    Root -->|"creates"| Runtime
    Runtime -->|"owns / closes"| Pool
    Runtime -->|"owns / shuts down"| Executor
    Runtime -->|"owns / closes if supported"| Client
    Runtime -->|"provides for use"| Service
    Service -->|"calls"| Repository
    Service -->|"calls"| Notifier
    Service -->|"submits task"| Executor
    Repository -->|"borrow()"| Pool
    Pool -->|"temporarily grants"| Conn
    Notifier -->|"sends via"| Client
```

The diagram distinguishes **dependency usage edges** from **resource ownership edges**. They may overlap, but that should not be assumed by default. For example, `BookingService` uses the executor, while the runtime holds the authority to call `shutdown()`.

### 1.2. Starting Rule

**A component given a resource to use does not automatically gain the right to close it.** The contract must specify whether the resource is **transferred in ownership** or merely **lent**. If an API is unclear, establish ownership right at the composition root and express it through a wrapper or clearly named methods.

`AutoCloseable` indicates that an object has a closing mechanism; implementing `AutoCloseable` **does not prove** that just any consumer may close it at will. Similarly, `private final HttpClient client` only holds a stable reference; it does not manage shutdown on its own.

## 2. Different Lifecycles of Three Resource Groups

| Resource Type | Common Usage Pattern | Who Owns/Reclaims It? | Design Mistake to Avoid |
| --- | --- | --- | --- |
| **JDBC `Connection`** | Acquired for a transaction or single operation, used, then closed | The borrowing method is responsible for `close()`, usually to return the logical connection to the pool | Holding a single connection in a singleton and sharing it across multiple requests |
| **Connection pool / concrete `DataSource`** | Creates and supplies connections throughout application uptime | Runtime/composition root closes the pool on shutdown | Closing the pool on every repository call, or failing to close it on shutdown |
| **`ExecutorService`** | Accepts and runs tasks on a shared thread group | The runtime manager calls `shutdown()`, awaits completion, and enforces a timeout policy | Creating an unclosed pool per request; consumer arbitrarily calling `shutdownNow()` on a shared pool |
| **Network/HTTP client** | Sends requests to an external service, potentially reusable | Per specific API: root closes a closeable client, or manages related resources | Creating an expensive client per call, or closing while requests are still running |
| **InputStream/Socket/Response body** | Created during each request/response | The opening/borrowing operation must close per the API contract | Forgetting streams/bodies, leaving connections or buffers unreleased |

**Lifecycle policy must be grounded in the specific library's contract.** For instance, `javax.sql.DataSource` does not guarantee that all implementations have a `close()` method; a concrete pool library usually provides its own shutdown API. With `java.net.http.HttpClient` in **Java 11**, you also cannot assume you can use `try-with-resources` directly on `HttpClient`, because the API in that version does not yet implement `AutoCloseable`. Other JDK versions or HTTP libraries may provide dedicated shutdown APIs.

### 2.1. A Connection and a Connection Pool Are Not the Same Thing

In a pooled system, `DataSource.getConnection()` usually returns a **logical connection** (a managed handle), while the pool holds the underlying physical connections. Calling `Connection.close()` on a logical connection typically **returns it to the pool**; it does not mean closing the entire physical pool.

A repository using JDBC in this style:

```java
// Standalone illustration; requires a suitable DataSource, SQL, and schema in a real project.
final class JdbcBookingRepository {
    private final javax.sql.DataSource dataSource;

    JdbcBookingRepository(javax.sql.DataSource dataSource) {
        this.dataSource = java.util.Objects.requireNonNull(dataSource);
    }

    void save(String bookingId) throws java.sql.SQLException {
        String sql = "INSERT INTO bookings (booking_id) VALUES (?)";
        try (java.sql.Connection connection = dataSource.getConnection();
             java.sql.PreparedStatement statement =
                     connection.prepareStatement(sql)) {
            statement.setString(1, bookingId);
            statement.executeUpdate();
        } // Closes statement; closes logical connection to return it to the pool.
    }
}
```

The crucial requirement is that the repo **does not call shutdown on the pool**. The pool is still needed for subsequent bookings. For transactions spanning multiple operations, the connection/transaction may be managed at a boundary wider than a single repository method; in that case, you should not arbitrarily grab a new connection for each SQL statement if doing so breaks the transaction.

### 2.2. Thread Pools and Tasks Have Two Lifecycles

A shared `ExecutorService` may live for the application's lifetime. However, **each `Runnable` or `Callable` only lives for one piece of work**. Code submitting a task to the pool does not mean the task has finished when the method returns.

```java
// executor belongs to runtime; consumer should only be given Executor if it only needs to submit.
java.util.concurrent.CompletableFuture<Void> work =
        java.util.concurrent.CompletableFuture.runAsync(
                () -> notificationSender.send("BOOKED"), executor);
// work.join() waits for the work to finish and reports errors via CompletionException.
```

If the client is closed **before the task finishes**, the task may fail or lose the notification. The shutdown procedure must stop accepting new work, await/control already-accepted work, and only then close the resources they use.

`ExecutorService.shutdown()` stops accepting new tasks, but **does not wait** for already-submitted tasks to finish. `awaitTermination(...)` is the waiting operation. `shutdownNow()` only **attempts** to cancel running tasks (typically via interrupt), without guaranteeing immediate termination. Tasks that block or ignore interrupts may keep running.

### 2.3. Network Clients Need an Explicit Shutdown Contract

An HTTP client often owns connection management, buffers, or internal threads, or uses an externally supplied executor. You should create and reuse the client at an appropriate scope, configure explicit timeouts and retry policies, and close it using the library's exact API.

Example creating an HTTP client in Java 11:

```java
// Standalone illustration; no need to send a real request.
java.util.concurrent.ExecutorService ioExecutor =
        java.util.concurrent.Executors.newFixedThreadPool(4);
java.net.http.HttpClient httpClient = java.net.http.HttpClient.newBuilder()
        .executor(ioExecutor)
        .connectTimeout(java.time.Duration.ofSeconds(5))
        .build();

// ioExecutor is managed by its creator/owner, not shut down by individual services.
// On stop: ensure HTTP tasks have finished, then shut down ioExecutor.
```

Note that `connectTimeout` only governs **the connection phase**; a deadline for completing a request may need to be set separately (for instance on `HttpRequest.Builder.timeout(...)`). When supplying your own executor to an HTTP client, coordinate shutdown with in-flight requests within the constraints of Java and the library used. The snippet above illustrates configuration; it **lacks a complete shutdown path** because it neither constructs a runtime nor sends requests. The next section provides a self-contained example managing lifecycle.

## 3. Why Must Dependencies Not Be Closed Directly Inside a Business Service?

An error-prone design:

```java
final class FragileBookingService {
    private final java.util.concurrent.ExecutorService executor;

    FragileBookingService(java.util.concurrent.ExecutorService executor) {
        this.executor = executor;
    }

    void booked(String id) {
        executor.submit(() -> System.out.println("Confirmed " + id));
        executor.shutdown(); // Wrong if the executor is shared across multiple services.
    }
}
```

If other services also use this executor, calling `shutdown()` causes new requests to be rejected with `RejectedExecutionException`. `FragileBookingService` was only granted **the right to submit tasks**, not **lifecycle management authority**.

A better design can supply the **`Executor`** type instead of `ExecutorService`:

```java
final class BookingService {
    private final java.util.concurrent.Executor notificationsExecutor;

    BookingService(java.util.concurrent.Executor notificationsExecutor) {
        this.notificationsExecutor =
                java.util.Objects.requireNonNull(notificationsExecutor);
    }
}
```

`Executor` only exposes `execute(Runnable)` and has no `shutdown()` method. Narrowing the type helps reflect the exact capability the consumer needs, even though it is not a security measure. The root still retains the real `ExecutorService` reference to manage shutdown. This aligns with **Interface Segregation**: the consumer does not need authority to manage the entire pool.

Likewise, `BookingService` should receive `BookingRepository` rather than receiving the pool directly and closing it itself; and receive `NotificationSender` rather than receiving a complex HTTP client just to send a notification.

## 4. Plain Java Example: Wiring and Reclaiming Resources

The following complete example opens no real database and makes no real network calls. It creates a **simulated pool and connection lease**, a **simulated network client with `close()`**, and a **real `ExecutorService`** to demonstrate ownership and reclamation order. This simulation lets you run and test with Java 11 without installing external libraries.

Responsibility convention:

- `BookingService` is injected with a repository, sender, and `Executor`. It uses those contracts and **never calls `close()` or `shutdown()`**.
- `PooledBookingRepository` borrows a connection per operation using `try-with-resources`; closing the lease **returns it to the pool**.
- `ApplicationRoot` creates the resources and transfers ownership to `AppRuntime`.
- `AppRuntime.close()` asks the executor to stop accepting new tasks and **waits for tasks to finish**, then closes the network client and the pool.

Save the full listing to `ResourceOwnershipDemo.java` and use Java 11 or higher:

```bash
javac ResourceOwnershipDemo.java
java ResourceOwnershipDemo
```

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public final class ResourceOwnershipDemo {
    // 1. Application ports: do not expose resource-closing authority.
    interface BookingRepository {
        void save(String bookingId);
    }

    interface NotificationSender {
        void send(String bookingId);
    }

    // 2. Pool simulation: owns the record list and leases.
    // This is not a JDBC or production pool implementation.
    static final class DemoConnectionPool implements AutoCloseable {
        private final List<String> saved = new ArrayList<>();
        private int activeLeases;
        private boolean closed;

        synchronized ConnectionLease borrow() {
            if (closed) {
                throw new IllegalStateException("Pool is closed");
            }
            activeLeases++;
            return new ConnectionLease(this);
        }

        synchronized void insert(String id) {
            if (closed) {
                throw new IllegalStateException("Pool is closed");
            }
            saved.add(Objects.requireNonNull(id));
        }

        synchronized void release() {
            if (activeLeases < 1) {
                throw new IllegalStateException("No active lease");
            }
            activeLeases--;
        }

        synchronized int savedCount() {
            return saved.size();
        }

        synchronized int activeLeases() {
            return activeLeases;
        }

        synchronized boolean isClosed() {
            return closed;
        }

        @Override
        public synchronized void close() {
            if (activeLeases != 0) {
                throw new IllegalStateException("Leases still active");
            }
            closed = true;
        }
    }

    // Borrower only returns the lease; does not have authority to close the whole pool.
    static final class ConnectionLease implements AutoCloseable {
        private final DemoConnectionPool owner;
        private boolean released;

        ConnectionLease(DemoConnectionPool owner) {
            this.owner = Objects.requireNonNull(owner);
        }

        void insert(String bookingId) {
            if (released) {
                throw new IllegalStateException("Lease already released");
            }
            owner.insert(bookingId);
        }

        @Override
        public void close() {
            if (!released) {
                released = true;
                owner.release();
            }
        }
    }

    static final class PooledBookingRepository implements BookingRepository {
        private final DemoConnectionPool pool;

        PooledBookingRepository(DemoConnectionPool pool) {
            this.pool = Objects.requireNonNull(pool);
        }

        @Override
        public void save(String bookingId) {
            try (ConnectionLease connection = pool.borrow()) {
                connection.insert(bookingId);
            } // Closes the lease and returns it to the pool; pool remains open.
        }
    }

    // 3. Simulated network client with an explicit lifecycle.
    static final class SimulatedNetworkClient
            implements NotificationSender, AutoCloseable {
        private final List<String> messages = new ArrayList<>();
        private boolean closed;

        @Override
        public synchronized void send(String bookingId) {
            if (closed) {
                throw new IllegalStateException("Network client closed");
            }
            messages.add(Objects.requireNonNull(bookingId));
            System.out.println("Notification sent: " + bookingId);
        }

        synchronized int sentCount() {
            return messages.size();
        }

        synchronized boolean isClosed() {
            return closed;
        }

        @Override
        public synchronized void close() {
            closed = true;
        }
    }

    // 4. Application service: only receives usage rights, does not own pool/client.
    static final class BookingService {
        private final BookingRepository repository;
        private final NotificationSender sender;
        private final Executor notificationsExecutor;

        BookingService(
                BookingRepository repository,
                NotificationSender sender,
                Executor notificationsExecutor) {
            this.repository = Objects.requireNonNull(repository);
            this.sender = Objects.requireNonNull(sender);
            this.notificationsExecutor =
                    Objects.requireNonNull(notificationsExecutor);
        }

        CompletableFuture<Void> book(String bookingId) {
            if (bookingId == null || bookingId.isBlank()) {
                throw new IllegalArgumentException("Booking ID is required");
            }
            repository.save(bookingId);
            return CompletableFuture.runAsync(
                    () -> sender.send(bookingId), notificationsExecutor);
        }
    }

    // 5. Runtime owning the long-lived resources.
    static final class AppRuntime implements AutoCloseable {
        final DemoConnectionPool pool;
        final SimulatedNetworkClient client;
        final ExecutorService executor;
        final BookingService bookings;

        AppRuntime(
                DemoConnectionPool pool,
                SimulatedNetworkClient client,
                ExecutorService executor,
                BookingService bookings) {
            this.pool = Objects.requireNonNull(pool);
            this.client = Objects.requireNonNull(client);
            this.executor = Objects.requireNonNull(executor);
            this.bookings = Objects.requireNonNull(bookings);
        }

        @Override
        public void close() {
            // Step 1: stop accepting new tasks, wait for existing tasks to finish.
            executor.shutdown();
            try {
                if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                    executor.shutdownNow(); // Only attempts to cancel running tasks.
                    if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                        throw new IllegalStateException(
                                "Tasks still running; dependent resources remain open");
                    }
                }
            } catch (InterruptedException failure) {
                executor.shutdownNow();
                Thread.currentThread().interrupt();
                throw new IllegalStateException(
                        "Interrupted while waiting for executor", failure);
            }

            // Step 2: once confirmed no tasks are running, close dependencies.
            try {
                client.close();
            } finally {
                pool.close();
            }
        }
    }

    // 6. Composition root decides and wires the entire object graph.
    static final class ApplicationRoot {
        static AppRuntime start() {
            DemoConnectionPool pool = new DemoConnectionPool();
            ExecutorService executor = null;
            SimulatedNetworkClient client = null;
            try {
                executor = Executors.newFixedThreadPool(2);
                client = new SimulatedNetworkClient();
                BookingRepository repository = new PooledBookingRepository(pool);
                BookingService bookings =
                        new BookingService(repository, client, executor);
                return new AppRuntime(pool, client, executor, bookings);
            } catch (RuntimeException | Error failure) {
                // Startup failure: root still owns and must reclaim created resources.
                if (executor != null) {
                    try {
                        executor.shutdownNow();
                    } catch (RuntimeException closeFailure) {
                        failure.addSuppressed(closeFailure);
                    }
                }
                if (client != null) {
                    try {
                        client.close();
                    } catch (RuntimeException closeFailure) {
                        failure.addSuppressed(closeFailure);
                    }
                }
                try {
                    pool.close();
                } catch (RuntimeException closeFailure) {
                    failure.addSuppressed(closeFailure);
                }
                throw failure;
            }
        }
    }

    public static void main(String[] args) {
        AppRuntime app = ApplicationRoot.start();
        try (AppRuntime runtime = app) {
            // join() lets main observe async completion before shutdown.
            runtime.bookings.book("BK-001").join();
            if (runtime.pool.savedCount() != 1
                    || runtime.pool.activeLeases() != 0
                    || runtime.client.sentCount() != 1) {
                throw new AssertionError("Resources were used incorrectly");
            }
            System.out.println("Active leases: "
                    + runtime.pool.activeLeases());
        }
        if (!app.pool.isClosed()
                || !app.client.isClosed()
                || !app.executor.isTerminated()) {
            throw new AssertionError("Resources were not closed");
        }
        System.out.println("Closed pool, client, and executor");

        testWithoutContainer();
    }

    static void testWithoutContainer() {
        List<String> stored = new ArrayList<>();
        List<String> notified = new ArrayList<>();
        BookingRepository fakeRepository = stored::add;
        NotificationSender fakeSender = notified::add;
        Executor directExecutor = Runnable::run;

        // Test consumer with simple dependencies; creates no threads/network/DB.
        BookingService service =
                new BookingService(fakeRepository, fakeSender, directExecutor);
        service.book("TEST-01").join();
        if (stored.size() != 1
                || notified.size() != 1
                || !"TEST-01".equals(stored.get(0))
                || !"TEST-01".equals(notified.get(0))) {
            throw new AssertionError("Unexpected booking flow");
        }
        System.out.println("Plain Java test: PASS");
    }
}
```

Expected output:

```text
Notification sent: BK-001
Active leases: 0
Closed pool, client, and executor
Plain Java test: PASS
```

Pay attention to the key decisions in the example:

1. `PooledBookingRepository.save` borrows a `ConnectionLease` and returns it with `try-with-resources`. `DemoConnectionPool` remains open after saving, ready for other requests.
2. `BookingService` only sees `BookingRepository`, `NotificationSender`, and `Executor`. It has no API to close the pool, close the client, or shut down the executor.
3. `CompletableFuture` represents asynchronous notification delivery. `join()` in the learning program helps inspect the result; production code requires dedicated tracking, timeout, and retry policies.
4. `AppRuntime` owns the shared resources. On close, it **drains the executor first**, and only then closes the client and pool.
5. When `ApplicationRoot.start()` encounters an initialization error, the root has not transferred ownership yet, so it must release the already-created resources; additional close errors are attached to the original error via `addSuppressed`.
6. Testing with `Runnable::run` executes immediately on the same thread, verifying consumer behavior without needing a complex `ExecutorService` fake.

**Limitations of the model:** `DemoConnectionPool` and `SimulatedNetworkClient` only write to RAM; they do not replace a production JDBC pool or HTTP client. The timed shutdown illustrates a safe decision: if tasks still have not stopped after `shutdownNow()`, the code **throws an error and refrains from closing resources those tasks might still be using**. Real systems need strategies for monitoring, stopping ingress, canceling work, alerting, or process termination per operational SLAs. There is no single timeout suitable for every application.

## 5. Resource Ownership and Closing Order

An acyclic dependency graph usually helps determine the **initialization order**: create foundational resources first, then adapters and services that use them. On shutdown, you must consider **the reverse order relative to dependencies that are still active**:

```text
Startup:
  1. Read and validate configuration
  2. Open connection pool
  3. Create thread pool, network client, and adapters
  4. Create services via constructor injection
  5. Begin accepting requests

Shutdown:
  1. Stop accepting requests / stop creating new tasks
  2. Wait for or handle running tasks
  3. Close network clients and adapters that own resources
  4. Close connection pool, executor, and remaining root resources
```

These steps are a **way of reasoning**, not a rigid sequence. If an HTTP client uses a thread pool provided by the root, you cannot shut down the executor before requests needing it finish. If a transaction is using a connection, you cannot close the pool before the transaction ends either. A safe approach is to build the **runtime usage dependency graph**, identify which components still use which resources, and stop them before reclaiming those resources.

### 5.1. Closeable Resources Must Have a Clear Owner

| Scenario | Approach |
| --- | --- |
| Runtime creates a pool and shares it across multiple repositories | Runtime owns the pool; repositories only borrow connections |
| A method opens a file for a one-time read | That method uses `try-with-resources` if closing authority belongs to it |
| A module provides one HTTP client to two services | Root/runtime module owns the client; the two services must not close it arbitrarily |
| A factory returns a one-time session | Factory API explicitly states the caller receives ownership and must `close()` |
| A service is injected with a client from outside | Treat the client by default as a provided-for-use dependency; confirm the ownership contract before closing |

**Do not infer ownership solely from variable names.** A `getConnection()` method may return a connection the caller must close; a `getClient()` method may return a shared client that must not be closed. The contract must state this explicitly, especially in multi-module internal APIs.

### 5.2. Releasing Resources When Startup Fails

The composition root may have already opened a pool before discovering an invalid API token. If the root simply throws an exception, the pool may continue holding threads or sockets. Use **try/catch with cleanup**, or design a builder/runtime handle with rollback:

```java
// Conceptual pattern: any resource created successfully is cleaned up if a later step fails.
try {
    // createPool();
    // createClient();
    // createServices();
    // transferOwnershipToRuntime();
} catch (RuntimeException failure) {
    // shut down created parts in a safe order;
    // cleanup errors should be recorded/suppressed, preserving the original failure.
    throw failure;
}
```

In large systems, a dedicated cleanup helper can be useful; the important point is still having **a single place coordinating responsibility**. Do not rely on the garbage collector to invoke `close()` in time: GC manages memory, and does not guarantee when connections, threads, sockets, or file descriptors are released.

## 6. Consumer Scope and Lifetime Must Be Compatible with Dependencies

Scope answers **the boundary within which an instance is created/shared**; ownership answers **who is allowed to close it**. Both decisions must be evaluated together:

| Consumer | Dependency | Valid Relationship | Risk |
| --- | --- | --- | --- |
| Singleton booking service | Stateless pricing policy | Can be shared if the policy is concurrency-safe | Policy secretly stores request data |
| Singleton repository | Connection pool | Repository borrows a connection per operation | Holding a single `Connection` in a singleton field |
| Request handler | Request-specific transaction | Transaction lives per request/transaction | Letting the transaction escape after the request ends |
| Shared notification service | Shared HTTP client | Client lives with the runtime; service only uses it | Closing the client after each notification |
| Background worker | Scoped context/database session | Create scope per task, close after task | Reusing a session from an already-ended request |
| Shared application service | `Executor` from runtime | Only submits work; root manages shutdown | Service shuts down the pool, breaking other consumers |

A **captive dependency** occurs when a long-lived object holds a reference to an object that should only live within a short scope, such as a singleton holding a request-bound session. `private final` keeps the reference unchanged, but **does not make this relationship safe**. A DI container may have tools to detect mismatched scopes, yet in plain Java you still must analyze this manually.

### 6.1. Thread Safety Does Not Appear Because of `final`

A well-managed `ExecutorService` does not make every object used by tasks thread-safe. A shared `HashMap` or `ArrayList` without synchronization can cause race conditions. In the example, the fake pool and client were synchronized for the needed operations; with real adapters, you must verify the library's thread-safety guarantees, transaction boundaries, and each class's mutable state.

Thread pools also do not safely propagate request `ThreadLocal` values automatically. If logic depends on request context (trace ID, security context), you must have an explicit context-passing mechanism and clean it up after each task to avoid leaking data between jobs.

### 6.2. Thread and Connection Counts Are Bounded Resources

Pools are created with limits so the application does not create unbounded connections or threads. `Executors.newFixedThreadPool(n)` limits the number of worker threads, but uses an unbounded work queue by default, so **it does not automatically bound the number of waiting tasks**. If load grows continuously, the queue can consume substantial memory; in production, consider `ThreadPoolExecutor` with a bounded queue, rejection policies, backpressure, and metrics.

Similarly, a database pool needs connection limits and connection-wait timeouts. A service calling the DB from background tasks must account for the relationship between executor size and connection pool size so many tasks do not end up waiting indefinitely together.

## 7. Asynchronous Tasks and Failures After a Method Returns

When `BookingService.book(...)` saves a booking and returns a `CompletableFuture` for notification, you need to recognize the failure points:

1. Saving the booking fails inside the method: no success notification should be sent.
2. Saving succeeds, but **submitting the task to the executor is rejected** due to shutdown or overload: the method may throw `RejectedExecutionException` after the booking has already been saved.
3. The task was accepted, but the network client fails to send: `CompletableFuture` completes exceptionally; if the caller ignores the future, the error may go unhandled.
4. The task ran, yet the outcome is unknown due to timeout or lost response: retries require an **idempotency** contract or status checking mechanism to prevent duplicate sends or writes.

**DI does not provide atomicity** between the database and the network. When business requirements must guarantee "save the booking and reliably send the event," explore transactional outbox, durable queues, retries, and idempotency rather than relying on a single service holding two `final` references.

### 7.1. Why Not Fire-and-Forget Arbitrarily?

```java
// Flawed in error accountability if the caller needs certainty the notification was sent:
executor.execute(() -> sender.send("BOOKED"));
return; // No handle left to track status, errors, or completion.
```

If running work in the background intentionally, you need at least a mechanism to **track completion, handle exceptions, and coordinate shutdown**. `CompletableFuture` is one way to represent a task in plain Java, yet by itself it brings neither retries, durability, nor transactional guarantees.

### 7.2. Shutdown Must Stop Ingress Before Draining

The sample code calls `join()` before closing the runtime to keep the example deterministic. A real server handling concurrent requests must **stop accepting new requests** before calling `ExecutorService.shutdown()`. If a handler can still call `BookingService.book`, it might save a booking and then hit `RejectedExecutionException` when submitting the task. You must coordinate between the ingress layer, active-request tracking, and shared resources.

## 8. Applying with a DI Container Without Losing Ownership Principles

When moving from plain Java to Spring, CDI, or another container, you usually declare objects via providers/factories, scopes, and lifecycle hooks. The container can invoke cleanup for objects **it manages and that have appropriate destruction configuration**; dependencies created externally and injected in might not be automatically closed by the container.

The governing principles do not change:

- Determine **who owns the connection pool, executor, and network client** before registering beans/providers.
- Distinguish singleton services from per-request connections/transactions.
- Only let the container close resources belonging to the container's lifecycle under a clear contract.
- Do not allow consumers to call `close()`/`shutdown()` on shared dependencies.
- Verify startup/shutdown, scope configuration, background tasks, and timeout handling with integration tests when real infrastructure is present.

In a multi-module application, you may place factories creating pools or clients in an infrastructure module, yet **the application-level composition root** must still coordinate relationships and ensure the overall closing path. Avoid each module creating its own global singleton or shutting down resources that other modules still use.

## 9. Common Mistakes and How to Fix Them

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Singleton repository holds a JDBC `Connection` in a field | Easy transaction corruption, concurrent sharing errors, wrong connection scope | Inject pool/`DataSource`; borrow connection per transaction and return via `close()` |
| Service calls `executor.shutdown()` after one request | Other consumers cannot submit tasks | Inject `Executor`; runtime owns `ExecutorService` |
| Creating an executor on every call without closing it | Thread growth, leaked memory and resources | Shared pool as needed, managed from the root |
| Closing HTTP client while async requests are still running | Task failures, possible lost responses | Stop ingress, await/drain tasks, then close client |
| Failing to close response bodies or streams | Holds connections/buffers longer than needed | Use properly scoped closing APIs, typically `try-with-resources` |
| Assuming `final` or singleton means thread-safe | Race conditions when dependencies have mutable state | Evaluate state and synchronization for each adapter |
| Assuming GC will reclaim sockets/connections in time | Exhausted pool, sockets, file descriptors | Explicit ownership and shutdown |
| Closing the pool on every repository call | Subsequent requests cannot borrow connections | Close only the **lease/connection**; let runtime close the pool |
| Root startup fails and ignores already-opened resources | Leaked threads/sockets, lingering connections | Controlled rollback and reclamation, preserving original error |
| Registering singleton clients and executors in unrelated modules, each closing on its own | Ownership conflicts, non-deterministic shutdown | One place coordinating ownership and close order |
| Only running unit tests, never testing shutdown with real adapters | Real timeouts/connection leaks go undetected | Add integration tests targeting the specific runtime and library |

## 10. Self-Check Exercises

**Exercise 1 — Borrow or own?** `BookingRepository` receives a `DataSource` from the root. Each time `save` runs, it calls `getConnection()` and uses `try-with-resources` to close the connection. Should the repository call `pool.close()` before returning?

*Hint:* No. The repository only borrows the connection for the operation; the pool owner is the root/runtime, closing it when the application stops or when the pool is intentionally replaced.

**Exercise 2 — Wrong scope.** A singleton `PaymentService` holds a `Connection` carrying transaction state in a `private final` field. When two requests pay concurrently, what can happen?

*Hint:* Transaction state may mix, or the connection may be used concurrently in invalid ways or already be closed. `final` only fixes the reference. Use a pool and obtain a connection per transaction/request; define transaction boundaries clearly.

**Exercise 3 — Who closes the executor?** Two services share the same `ExecutorService`. `EmailService` calls `shutdownNow()` after sending one email. What is the impact and how do you fix it?

*Hint:* Tasks from the other service are rejected or interrupted. Provide `Executor` to consumers if they only need to submit tasks, and keep `ExecutorService` at the runtime to shut down once when appropriate.

**Exercise 4 — Shutdown order.** Email-sending tasks run on the pool and use the network client. The runtime closes the client immediately and only then waits for the executor. Fix the order.

*Hint:* Stop accepting new work, await or cancel tasks per policy, confirm tasks are no longer using the client, and only then close the client and underlying pool/resources.

**Exercise 5 — Java 11 HTTP client.** Can you write `try (HttpClient client = HttpClient.newHttpClient())` and expect it to compile on Java 11?

*Hint:* No. Java 11's `java.net.http.HttpClient` does not implement `AutoCloseable`. Check the API of the JDK version in use; manage resources tied to the client, such as an application-supplied executor, with an explicit lifecycle.

**Exercise 6 — Testing ownership.** In `ResourceOwnershipDemo`, if the repository forgets to close `ConnectionLease`, what happens when `AppRuntime.close()` calls `pool.close()`?

*Hint:* `activeLeases` remains greater than 0 and the fake pool throws `IllegalStateException`. This is a check designed to catch unreturned connections. With a real pool, monitor active connections and configure timeouts/leak detection per the library.

**Exercise 7 — Uncertain notification.** The booking was saved, but submitting the notification task was rejected because the executor is shutting down. Can DI automatically roll back the database?

*Hint:* No. You must design transaction boundaries and error/retry/outbox handling per business requirements, and stop accepting new requests while the runtime is stopping.

## 11. Checklist Before Finalizing the Dependency Graph

- Have you listed every resource requiring **close or shutdown** in the object graph?
- For each resource, have you identified the **creator, owner, and borrower**, including when ownership transfers from root to runtime?
- Do consumers receive only the **capabilities they need** (such as `Executor` or a repository port) rather than full shutdown APIs?
- Are **short-lived connections/transactions** separated from **long-lived pools**?
- Is `try-with-resources` used where ownership of a closeable stream, lease, or response is acquired?
- Have you established the order **stop ingress → drain/cancel tasks → close client/pool** based on real runtime dependencies?
- Does a mid-startup failure reclaim already-created resources and preserve the original error?
- Are the scopes of services, connections, executors, HTTP clients, and per-request state compatible?
- Do asynchronous tasks have policies for timeouts, backpressure, exception tracking, and idempotency?
- Can it be verified in **plain Java** with fake connection/network clients, followed by integration tests against real infrastructure where needed?

In Dependency Injection, the **object graph** not only shows *who calls whom*, but must also answer *who holds, who borrows, and who ends the resource's lifecycle*. **Constructor injection** reveals the required dependencies, while the **composition root/runtime** creates and owns connection pools, thread pools, and network clients under explicit contracts. Designing ownership and shutdown order right from plain Java prevents hard-to-detect bugs when the application scales up to a DI container.

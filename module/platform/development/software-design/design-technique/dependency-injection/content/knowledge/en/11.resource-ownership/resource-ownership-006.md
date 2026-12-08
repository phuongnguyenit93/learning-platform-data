# Cleaning Up When Partial Graph Initialization Fails

## 1. The Problem: Graph Assembly Fails While Resources Are Already Open

In **Dependency Injection (DI)**, an application typically initializes dependencies in order: creating a client or connection pool, creating a repository that uses it, creating a service that receives the repository via constructor, and passing the service to a controller. This process forms an **object graph**.

Suppose the first step opens a connection pool and the next step creates an HTTP client, but creating the third service or adapter fails. The application has not received a single request yet, yet **the resources in the already-created portion of the graph may still be open**. If bootstrap code simply throws the exception and ignores them, connections, file descriptors, threads, or listener registrations may remain held unintentionally.

In the **Resource Ownership** section of the **DEPENDENCY_INJECTION** module, we need to answer:

> When assembling the graph fails at any step, who is responsible for cleaning up the resources that were already initialized successfully?

This is a key part of learning **Dependency Injection** and **Inversion of Control (IoC)**: separating **using dependencies** from **creating and wiring them**, practicing **constructor injection**, **composition root**, managing **scope/lifecycle**, and testing in plain Java before using a DI container.

One principle you can apply immediately:

**Whoever has accepted ownership of a resource must ensure it is closed if ownership cannot be transferred successfully.** If assembly completes, ownership transfers to the component managing the running graph's lifecycle; if assembly fails, the party building the graph must clean up.

### Example Initialization Chain

```mermaid
flowchart TD
    START["Composition root: start building"]
    POOL["1. Open connection pool"]
    CLIENT["2. Open notification client"]
    REPO["3. Create repository"]
    SVC["4. Create BookingService"]
    ROOT["5. Publish application graph"]
    FAIL["Failure at any step"]
    CLEAN["Close already-owned parts in reverse order"]

    START --> POOL --> CLIENT --> REPO --> SVC --> ROOT
    POOL -. "on error" .-> FAIL
    CLIENT -. "on error" .-> FAIL
    REPO -. "on error" .-> FAIL
    SVC -. "on error" .-> FAIL
    FAIL --> CLEAN
```

A graph does not necessarily contain all of the classes above; the diagram depicts the creation sequence and how to handle **when a portion has already initialized successfully**. Any resource never created has nothing to close. Resources already opened successfully must be cleaned up at the right ownership level.

## 2. Distinguishing Dependencies, Resources, and Ownership

Not every injected object is a resource that must be `close()`d. A `BookingService` that only holds references and opens no resources itself may not need closing. Conversely, an adapter using a thread pool, sockets, a connection manager, or files may need closing at the right time.

| Object | Might Need Cleanup? | Who Should Own It? |
| --- | --- | --- |
| `BookingService` handling only business logic | Usually has no `close()` of its own if it holds no resources. | Composition root wires it, yet may not need separate cleanup for the service. |
| `DatabasePool` created once for the application | Yes; the pool needs closing after consumers stop using it. | Application lifecycle manager, typically established from the composition root. |
| `BookingRepository` using an externally provided pool | Only closes resources **it owns itself**; does not close the shared pool itself. | Repository owns what it creates and receives via explicit transfer. |
| `NotificationClient` with sockets or an executor | Usually yes, depending on the client API. | Whoever created it and received closing authority, possibly the application root. |
| `Clock` or an immutable value object | Usually no. | No need to establish a close mechanism. |
| Per-request object | May hold a session, transaction, or buffer needing cleanup. | Request scope; not retained after the request ends. |

**Sharing a reference does not mean sharing closing authority.** Two services may receive the same connection pool. If one service calls `close()` on the pool itself after its call, the other service may fail. Therefore you must distinguish:

- **Consumer:** uses the dependency to perform business work.
- **Owner:** is responsible for cleanup and deciding the resource's lifecycle.
- **Borrower:** is granted a reference to use within a scope, yet must **not** terminate the owner's resource on its own.

DI only defines how dependencies are provided. It **does not automatically establish** ownership when wiring in plain Java. A constructor receiving an `AutoCloseable` does not mean the consumer is automatically allowed to close it.

## 3. Why Does Naive Wiring Code Leak Resources?

Consider the following pattern (illustrative classes only):

```java
DatabasePool pool = new DatabasePool();      // Pool is already open.
NotificationClient client = new NotificationClient(); // Client is already open.

BookingRepository repository = new JdbcBookingRepository(pool);
BookingService service = new BookingService(repository, client);

// If repository's or service's constructor throws an error,
// who closes pool and client?
```

If any constructor in the middle throws an exception, control flow skips the remaining steps. The two initial resources do not close automatically just because the method exited via an exception.

Another insufficiently safe approach:

```java
DatabasePool pool = new DatabasePool();
NotificationClient client = new NotificationClient();

try {
    return buildApplication(pool, client);
} catch (Exception failure) {
    pool.close();
    client.close();
    throw failure;
}
```

This snippet still has problems:

1. If creating `NotificationClient` fails, execution **has not entered the `try` block**, so `pool` may be left open.
2. If `pool.close()` throws an exception, the subsequent `client.close()` call may not run.
3. An exception from the close operation can mask the original initialization error.
4. It is unclear who closes the resources after a successful build, which can lead to **double closing** or **closing right before use**.

You must manage resources **from the moment they are created**, have a mechanism to clean up owned parts on every error path, and **transfer ownership at the right moment**.

## 4. Two Ownership States: Building and Running

You can view assembly as a simple ownership transfer protocol:

```mermaid
stateDiagram-v2
    [*] --> Building: Start composition
    Building --> Building: Create and register new resource
    Building --> Failed: Any initialization step fails
    Failed --> Closed: Close registered resources
    Building --> Running: Graph complete, transfer ownership
    Running --> Closed: Shutdown / scope ends
    Closed --> [*]
```

During **Building**, the graph-building code is responsible for the resources it has acquired. During **Running**, an `ApplicationGraph` or lifecycle manager has received ownership and will close them when the application ends. If **Failed**, the builder cleans up what it has; no complete graph is ever exposed to the caller.

| Milestone | Who Currently Owns the Resources? | Condition to Proceed |
| --- | --- | --- |
| After creating `Store` | Builder/composition root | Store is registered for cleanup if a later step fails. |
| After creating `Sender` | Builder/composition root | Sender is also registered for cleanup. |
| After creating `Service` | Builder/composition root | Required service invariants have been established. |
| After completing `ApplicationGraph` | Running graph | Builder **transfers ownership** after the graph is built successfully. |
| When the graph ends | Graph/lifecycle manager | Close in appropriate order and prevent further consumer use. |

**Do not transfer ownership before the graph is truly ready.** If you mark the builder as having handed off right before a step that can still throw an exception, a failure at that step will leave resources with nobody responsible for closing them.

### Closing in Reverse Creation Order

If `NotificationClient` is created **after** `DatabasePool` and depends on the pool, close the client **before** the pool. In general, when resource A uses resource B, stop/close A before closing B. This order typically corresponds to **reverse creation order** when resources are created along dependency order.

This is a practical rule, not the sole algorithm for every graph. For independent resources, order may not matter; with callbacks, background threads, or multi-consumer sharing, you must **stop new activity, wait for in-flight work to finish, and then close dependencies** according to the system's contract.

## 5. Plain Java Example: Cleanup Both on Build Failure and on Successful Run

The example below demonstrates **a controlled ownership protocol**. Each resource is registered immediately after creation. If a later step fails, `BuildScope.close()` closes what has been registered. If all steps succeed, the builder transfers ownership to `RunningApp`. When `RunningApp` finishes, it closes its resources using `try-with-resources`.

The code runs on **JDK 11 or higher**, with no DI libraries required. Save as `Main.java`:

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.List;
import java.util.Objects;

public class Main {
    interface BookingStore {
        void save(String bookingId);
    }

    interface ConfirmationSender {
        void send(String bookingId);
    }

    // Resource simulating a repository with its own lifecycle.
    static final class DemoStore implements BookingStore, AutoCloseable {
        private final List<String> events;
        private boolean closed;

        DemoStore(List<String> events) {
            this.events = Objects.requireNonNull(events, "events");
            events.add("OPEN store");
        }

        @Override
        public void save(String bookingId) {
            if (closed) {
                throw new IllegalStateException("Store is closed");
            }
            events.add("STORE " + bookingId);
        }

        @Override
        public void close() {
            if (!closed) {
                closed = true;
                events.add("CLOSE store");
            }
        }
    }

    // Resource simulating a notification client.
    static final class DemoSender
            implements ConfirmationSender, AutoCloseable {
        private final List<String> events;
        private boolean closed;

        DemoSender(List<String> events) {
            this.events = Objects.requireNonNull(events, "events");
            events.add("OPEN sender");
        }

        @Override
        public void send(String bookingId) {
            if (closed) {
                throw new IllegalStateException("Sender is closed");
            }
            events.add("SEND " + bookingId);
        }

        @Override
        public void close() {
            if (!closed) {
                closed = true;
                events.add("CLOSE sender");
            }
        }
    }

    // Consumer uses dependencies via contracts; does not own closing authority.
    static final class BookingService {
        private final BookingStore store;
        private final ConfirmationSender sender;

        BookingService(BookingStore store, ConfirmationSender sender) {
            this.store = Objects.requireNonNull(store, "store");
            this.sender = Objects.requireNonNull(sender, "sender");
        }

        void confirm(String bookingId) {
            if (bookingId == null || bookingId.isBlank()) {
                throw new IllegalArgumentException("bookingId is invalid");
            }
            store.save(bookingId);
            sender.send(bookingId);
        }
    }

    // Temporary owner while building a partial graph.
    static final class BuildScope implements AutoCloseable {
        private final Deque<AutoCloseable> owned = new ArrayDeque<>();
        private boolean transferred;

        <T extends AutoCloseable> T own(T resource) {
            if (transferred) {
                throw new IllegalStateException("Scope already transferred");
            }
            owned.push(Objects.requireNonNull(resource, "resource"));
            return resource;
        }

        // Call only after RunningApp is completely built.
        void transferOwnership() {
            transferred = true;
            owned.clear();
        }

        @Override
        public void close() throws Exception {
            if (transferred) {
                return; // RunningApp will manage these resources.
            }

            Exception firstFailure = null;

            // pop() retrieves the most recently registered resource first.
            while (!owned.isEmpty()) {
                AutoCloseable resource = owned.pop();
                try {
                    resource.close();
                } catch (Exception closeFailure) {
                    if (firstFailure == null) {
                        firstFailure = closeFailure;
                    } else {
                        firstFailure.addSuppressed(closeFailure);
                    }
                }
            }

            if (firstFailure != null) {
                throw firstFailure;
            }
        }
    }

    // Owner of the graph after a successful build.
    static final class RunningApp implements AutoCloseable {
        private final BookingService service;
        private final DemoStore store;
        private final DemoSender sender;

        RunningApp(BookingService service,
                   DemoStore store,
                   DemoSender sender) {
            this.service = Objects.requireNonNull(service, "service");
            this.store = Objects.requireNonNull(store, "store");
            this.sender = Objects.requireNonNull(sender, "sender");
        }

        void run(String bookingId) {
            service.confirm(bookingId);
        }

        @Override
        public void close() {
            // Declare store before sender so sender closes first.
            try (DemoStore ownedStore = store;
                 DemoSender ownedSender = sender) {
                // No body operations needed.
            }
        }
    }

    // Composition root: creates, registers, and transfers resources.
    static RunningApp build(String failAfter, List<String> events)
            throws Exception {
        Objects.requireNonNull(events, "events");

        if (!List.of("ok", "after-store", "after-sender",
                     "after-service").contains(failAfter)) {
            throw new IllegalArgumentException("Invalid scenario");
        }

        try (BuildScope scope = new BuildScope()) {
            DemoStore store = scope.own(new DemoStore(events));
            failIfRequested(failAfter, "after-store");

            DemoSender sender = scope.own(new DemoSender(events));
            failIfRequested(failAfter, "after-sender");

            BookingService service = new BookingService(store, sender);
            events.add("CREATE service");
            failIfRequested(failAfter, "after-service");

            RunningApp graph = new RunningApp(service, store, sender);
            scope.transferOwnership(); // Graph is now complete.
            return graph;
        }
    }

    private static void failIfRequested(String requested, String step) {
        if (requested.equals(step)) {
            throw new IllegalStateException("Simulated failure: " + step);
        }
    }

    public static void main(String[] args) {
        String scenario = args.length == 0 ? "ok" : args[0];
        List<String> events = new ArrayList<>();

        try (RunningApp graph = build(scenario, events)) {
            graph.run("B-101");
        } catch (Exception failure) {
            events.add("FAIL: " + failure.getMessage());
        }

        for (String event : events) {
            System.out.println(event);
        }
    }
}
```

### Reading the Success Path

Run:

```bash
javac -encoding UTF-8 Main.java
java Main ok
```

Expected output:

```text
OPEN store
OPEN sender
CREATE service
STORE B-101
SEND B-101
CLOSE sender
CLOSE store
```

When `build(...)` succeeds, `BuildScope` **does not close** the two resources because it transferred ownership to `RunningApp`. They remain usable during `graph.run(...)`; afterward `try (RunningApp graph = ...)` closes the graph, with **sender before store**.

Notice that `BookingService` does not call `close()` on either dependency. The service only uses the `BookingStore` and `ConfirmationSender` contracts; cleanup responsibility belongs to the component holding the graph's lifecycle.

### Reading the Failure Paths

**Case 1 — failure right after creating store:**

```bash
java Main after-store
```

```text
OPEN store
CLOSE store
FAIL: Simulated failure: after-store
```

At that point, sender had not been created at all. `BuildScope` closes only **the registered store**, without trying to close a non-existent object.

**Case 2 — failure after creating sender:**

```bash
java Main after-sender
```

```text
OPEN store
OPEN sender
CLOSE sender
CLOSE store
FAIL: Simulated failure: after-sender
```

Both resources were created, so both are closed; the cleanup order is **reverse of registration order**.

**Case 3 — failure after creating service:**

```bash
java Main after-service
```

```text
OPEN store
OPEN sender
CREATE service
CLOSE sender
CLOSE store
FAIL: Simulated failure: after-service
```

A `BookingService` was created, yet `RunningApp` was never published. Because the service does not own the resources, the builder closes the registered resources. No ownership transfer takes place on this failure path.

### Why Does `BuildScope` Have `transferOwnership()`?

If you only used:

```java
// Wrong example: build returns the graph, yet resources close right upon return.
try (DemoStore store = new DemoStore(events);
     DemoSender sender = new DemoSender(events)) {
    BookingService service = new BookingService(store, sender);
    return new RunningApp(service, store, sender);
}
```

`try-with-resources` would close sender and store **before the caller receives the graph**. When the caller invokes the service, both resources are already closed. `BuildScope` in the main example holds ownership during the incomplete stage, then **stops closing once handoff succeeds**.

The snippet above only illustrates the mistake; you do not need to merge it into `Main.java` to run again.

## 6. Verifying in Plain Java: Every Failure Branch Cleans Up Properly

To test both **failure behavior** and **closing order**, you can use the event list already present in the example; no network, database, or DI container is needed.

Add the following class **outside `Main`**, at the end of `Main.java`:

```java
class GraphCleanupTest {
    static void verify(String scenario,
                       boolean expectFailure,
                       java.util.List<String> expectedEvents)
            throws Exception {
        java.util.List<String> events = new java.util.ArrayList<>();
        boolean failed = false;

        try (Main.RunningApp graph = Main.build(scenario, events)) {
            graph.run("B-101");
        } catch (IllegalStateException expected) {
            failed = true;
        }

        if (failed != expectFailure) {
            throw new AssertionError("Wrong failure outcome: " + scenario);
        }
        if (!expectedEvents.equals(events)) {
            throw new AssertionError(
                    "Wrong resource order: " + scenario + " -> " + events);
        }
    }

    public static void main(String[] args) throws Exception {
        verify("after-store", true, java.util.List.of(
                "OPEN store",
                "CLOSE store"));

        verify("after-sender", true, java.util.List.of(
                "OPEN store",
                "OPEN sender",
                "CLOSE sender",
                "CLOSE store"));

        verify("after-service", true, java.util.List.of(
                "OPEN store",
                "OPEN sender",
                "CREATE service",
                "CLOSE sender",
                "CLOSE store"));

        verify("ok", false, java.util.List.of(
                "OPEN store",
                "OPEN sender",
                "CREATE service",
                "STORE B-101",
                "SEND B-101",
                "CLOSE sender",
                "CLOSE store"));

        System.out.println("PASS: cleanup works across all demo branches");
    }
}
```

Run:

```bash
javac -encoding UTF-8 Main.java
java GraphCleanupTest
```

Output:

```text
PASS: cleanup works across all demo branches
```

This test verifies failure branches **after resources have been registered**, the cleanup sequence, and that resources remain usable after ownership transfer. It does not test exceptions thrown **directly inside a resource's constructor**, errors during `close()`, or behavior when multiple threads create/close graphs concurrently. Those cases require separate analysis.

## 7. Dangerous Gap: Constructor Opens a Resource and Fails Internally

`BuildScope.own(new DemoSender(events))` can only receive a reference **if `new DemoSender(...)` succeeded**. Suppose a real adapter's constructor:

1. Opens a socket or file.
2. Performs registration/configuration.
3. Throws an exception during registration before the constructor returns.

In that case, the builder **never received an object to register**. Only the **constructor or factory creating the adapter** knows which internal resources were opened. Therefore, the resource creation boundary must **clean up what it already opened before throwing the error**.

A plain Java factory illustrating the idea using `BufferedWriter`:

```java
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static BufferedWriter openPreparedWriter(Path path) throws IOException {
    BufferedWriter writer = Files.newBufferedWriter(path);

    try {
        // Configuration work may throw IOException after opening the file.
        writer.write("HEADER");
        writer.newLine();

        // Only return once preparation finishes: caller assumes ownership.
        return writer;
    } catch (IOException | RuntimeException failure) {
        try {
            writer.close();
        } catch (IOException closeFailure) {
            failure.addSuppressed(closeFailure);
        }
        throw failure;
    }
}
```

This is **a standalone illustrative method**, not placed directly after the `import`s already in `Main.java` from section 5. When using it in a real class, place the method inside a class and add the necessary imports.

The takeaway is not about file formatting. It is about the **handoff boundary**:

- If `Files.newBufferedWriter(...)` **succeeds**, the factory currently holds the resource.
- If preparing the writer **fails**, the factory closes the writer before throwing.
- If preparing the writer **succeeds**, the factory returns the writer to the caller and **the caller assumes closing responsibility**.
- If `close()` also fails, the cleanup error is added as a **suppressed exception**, preserving the root cause.

You cannot expect the graph builder to close a resource the builder **never received**. This also applies to constructors that start threads, register callbacks, open connections, or create multiple internal sub-resources.

### Register Immediately After Successful Creation

A good pattern in the builder is:

```java
DemoStore store = scope.own(new DemoStore(events));
```

As soon as the constructor returns a valid object, the builder registers it in the ownership list before proceeding to the next initialization step that might fail.

If an adapter has two phases, "create" then "start," register it **before calling `start()`**, so an error in `start()` still causes the builder to close the adapter. For a step that opens additional internal resources and fails mid-way, that method must still ensure cleanup of any internal resources it has not yet handed over.

## 8. When the `close()` Operation Itself Fails

Resources can throw exceptions while closing. A reliable cleanup implementation must:

- Attempt to close **all** remaining owned resources, without stopping at the first failing resource.
- Preserve the **primary build error** so debugging is not misled.
- Record cleanup failures so operations know some resources might not have been fully released.

### `try-with-resources` and Suppressed Exceptions

Java has built-in support for body failures combined with close failures:

```java
class FailingClose implements AutoCloseable {
    private final String name;

    FailingClose(String name) {
        this.name = name;
    }

    @Override
    public void close() throws Exception {
        throw new Exception("close " + name);
    }
}

// Illustrative snippet inside a method:
try (FailingClose first = new FailingClose("first");
     FailingClose second = new FailingClose("second")) {
    throw new IllegalStateException("build failed");
} catch (IllegalStateException primary) {
    System.out.println(primary.getMessage()); // build failed
    for (Throwable suppressed : primary.getSuppressed()) {
        System.out.println(suppressed.getMessage());
    }
}
```

Key output:

```text
build failed
close second
close first
```

In this output:

- `IllegalStateException("build failed")` remains the **primary exception**.
- Both `close` errors are added to `primary.getSuppressed()` in closing order: `second` then `first`.
- Java still attempts to close `first` even when closing `second` fails.

`BuildScope.close()` in section 5 similarly attempts to close every registered object and collects cleanup errors. When `BuildScope.close()` throws an exception **while the `try-with-resources` body is throwing an initialization error**, Java attaches the cleanup exception to the initialization error's **suppressed** list. When only closing fails while the body succeeded, the close error is thrown directly.

**Do not lose the initial error** with patterns like:

```java
catch (Exception buildFailure) {
    resource.close(); // May throw a new error and mask buildFailure.
    throw buildFailure;
}
```

If catching errors manually, handle close errors and use `addSuppressed` or an equivalent mechanism. Of course, do not swallow cleanup errors and pretend everything is fine if operations need to know a resource failed to close.

### Practical Limitations

`AutoCloseable.close()` may be non-idempotent or non-thread-safe depending on the library. Some resources, once `close()` fails, enter an indeterminate state; calling `close()` again is not automatically safe. The sample `DemoStore`/`DemoSender` deliberately made `close()` idempotent for easy observation, yet that **is not a general guarantee in Java**.

## 9. Closing Order in a Graph with Shared Dependencies

The small example has two independent resources, so we closed them in reverse creation order. In real systems, components may share resources:

```mermaid
flowchart TD
    GRAPH["ApplicationGraph: owner"]
    SERVICE["BookingService: consumer"]
    REPO["JdbcBookingRepository"]
    SENDER["EmailConfirmationSender"]
    POOL["DatabasePool"]
    HTTP["HttpClient"]
    GRAPH --> SERVICE
    GRAPH --> REPO
    GRAPH --> SENDER
    GRAPH --> POOL
    GRAPH --> HTTP
    SERVICE -->|"uses"| REPO
    SERVICE -->|"uses"| SENDER
    REPO -->|"borrow"| POOL
    SENDER -->|"borrow"| HTTP
```

If `JdbcBookingRepository` only **borrows** the pool and `EmailConfirmationSender` only **borrows** the HTTP client, neither adapter should close the shared clients itself. The owner can manage shutdown in this sequence:

1. Stop accepting new work and let running work finish per shutdown policy.
2. Stop/close components with their own lifecycles that depend on the pool/client.
3. Close the pool and HTTP client after no users remain.
4. Record cleanup failures and handle them at the application level.

This does not mean `BookingService` always needs to implement `AutoCloseable`. If the service only holds references, shutdown can be coordinated by the owner to close the resources that are genuinely owned. **Closing order should follow real dependency and runtime usage relationships**, rather than blindly reversing lines of `new` in complex graphs.

### Ownership Means "One Place Bearing Final Responsibility"

For shared resources, agree on one owner bearing final closing responsibility. If multiple places believe they own closing authority, **double close** or closing while others are still using it becomes likely. If nobody takes responsibility, **leaks** become likely.

When transferring ownership, make the transfer point explicit as well as the cleanup mechanism if the transfer fails. For Java APIs with specific contracts, follow the library's own rules on closing authority and lifecycle management.

## 10. Scope, Eager/Lazy, and Special Cases

Cleaning up a partially failed graph initialization must always be considered by **scope**:

| Scope | Who Is the Appropriate Owner? | If Mid-Initialization Fails |
| --- | --- | --- |
| **Application scope** | Bootstrap/`ApplicationGraph` or lifecycle manager. | Close already-created application resources before exiting startup or returning a startup error. |
| **Request scope** | Request/transaction manager. | Clean up sessions, transactions, and streams opened in the request; do not close shared singletons. |
| **Transient instance** | Factory/caller receiving the instance, per contract. | Factory cleans up un-handed-over parts; caller manages received resources. |
| **Lazy resource** | Wrapper/lifecycle manager retaining ownership after first successful creation. | If first creation fails, clean up opened internal resources; if never created, do not close a hypothetical object. |

### Eager: Failures Are Usually Easy to Spot During Bootstrap

When multiple resources are initialized right at startup, a failure at step N occurs when earlier steps have already succeeded. This is a clear case requiring **cleanup of already-created parts**. However, eager object creation **does not guarantee** the underlying infrastructure has been health-checked; an adapter might only actually open a connection on its first call.

### Lazy: Failure Can Happen After the Application Is Running

A lazy wrapper might not have created the real client when the graph is published. When the first use opens the client and fails, **the factory/lazy wrapper** must clean up what it opened internally; the lifecycle manager should not attempt to close a resource that never existed. Once created successfully, the owner must track it to close when the scope ends.

If multiple threads trigger lazy initialization simultaneously, resource creation/publication and cleanup must be properly synchronized to prevent duplicates, double close, or closing while in use. Constructor injection does not automatically solve those race conditions.

### Failure Does Not Equal Business Rollback

`close()` releases **resources** such as files, sockets, or pools. It **does not automatically undo** a collected payment, a database record already committed, or an email already sent. If initialization affects external systems (creating tables, registering subscriptions, sending events), you need corresponding compensation policies, transactions, or idempotency. Do not confuse resource cleanup with rolling back business side effects.

## 11. When Using a DI Container, Who Is Responsible?

A DI container can instantiate beans/instances, manage certain scopes, and invoke lifecycle hooks on termination. That **does not mean every container guarantees automatic cleanup of every open resource if graph initialization fails mid-way**.

Each container has its own mechanisms for:

- Beans completely created and registered in the lifecycle;
- Objects or resources opened **inside a constructor/factory that has not finished registration**;
- Resources with singleton/request/prototype or custom scopes;
- Order of destruction callbacks and error handling inside callbacks;
- Resources created outside the container or passed in as borrowed references.

When moving from plain Java to a container, read **the specific framework's lifecycle contract**. Taking responsibility for cleaning up internal resources when a constructor/factory fails remains a safe principle; never assume the container sees a resource that was never returned to it.

In plain Java, the composition root can use `try-with-resources`, a `BuildScope` with explicit handoff rules, or an equivalently designed builder/factory. The container automates wiring, not understanding ownership.

## 12. Common Mistakes in Partial Graph Cleanup

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Only registering cleanup after the whole graph is created. | Mid-way failures leave earlier opened resources behind. | Register each resource immediately after successful initialization. |
| Constructor opens a resource and fails without closing it itself. | Builder receives no object to clean up. | Constructor/factory closes un-handed-over internal resources itself. |
| Wrapping the returned graph in `try-with-resources` without transferring ownership. | Graph is returned after its resources are already closed. | Transfer ownership before the temporary scope ends or use a separate owner for the graph. |
| Transferring ownership **before** a step that can fail. | If the later step throws, no owner remains to clean up resources. | Transfer only when the graph is successfully built and ready for handoff. |
| First resource fails to close and remaining resources are skipped. | Multiple resources may stay open. | Continue closing the rest; aggregate cleanup errors. |
| `close()` error masks the graph-building error. | Hard to find the root cause. | Preserve the original exception and attach suppressed exceptions. |
| Consumer closes a shared dependency itself. | Other consumers using the resource break. | Place closing authority on the scope owner. |
| Double closing a client when both adapter and root think they own it. | Errors or premature shutdown depending on library. | Clarify owned/borrowed and the handoff point. |
| Closing the connection pool before workers stop using it. | Running requests fail. | Shut down in dependency order with a drain phase. |
| Assuming close automatically undoes sending emails or writing to the database. | External side effects remain after failure. | Design separate transactions/compensation/idempotency. |
| Assuming `final` or a DI container automatically guarantees cleanup. | Resources can still leak on initialization failures. | Manage lifecycles, scopes, and owners explicitly. |

## 13. Checklist for Composition Roots and Factories

When adding a resource to the graph, check in sequence:

1. **Where is the resource created?** Can the creation site register cleanup right after successful creation?
2. **Who owns it after each step?** The builder, running graph, request scope, or an internal factory?
3. **If step N fails, which steps have already created resources?** Is there a list or scope to close all of them?
4. **If a constructor/factory opens a resource and throws, who can close it?** Do not expect the caller to close an object never returned.
5. **Is ownership transferred at the right time?** Avoid premature handoff or returning a graph holding closed resources.
6. **Are there shared dependencies?** Clarify owned/borrowed to prevent double close.
7. **Are they closed in a sound order?** Stop using before closing underlying dependencies.
8. **What if `close()` fails?** Are other resources still attempted? Is the original error preserved?
9. **What if a lazy resource was never created?** Could shutdown accidentally trigger initialization only to close it?
10. **Is resource cleanup separated from business rollback?** External side effects need dedicated handling protocols.

## 14. Practice Exercises and Self-Check Hints

### Exercise 1 — Predict the Closing Order

Suppose bootstrap creates `DataSource`, then `MessageClient`, then `EventListener`; all three need `close()`. The `Controller` creation step fails. Draw the already-created resources and write a sound cleanup order if the listener needs the message client, and the message client needs the datasource.

### Exercise 2 — Find the Ownership Bug

Look at this snippet:

```java
try (DemoStore store = new DemoStore(events);
     DemoSender sender = new DemoSender(events)) {
    BookingService service = new BookingService(store, sender);
    return new RunningApp(service, store, sender);
}
```

Explain why the returned graph may break as soon as the caller uses it. Propose how to use `BuildScope` or another owner to guarantee closing on build failure while keeping resources open after a successful build.

### Exercise 3 — Extend the Test with a Close Failure

Replace `DemoSender.close()` in the example with an implementation that can throw a simulated exception. Determine whether `DemoStore.close()` is still attempted when the build fails at `after-sender`. Observe suppressed exceptions and why the graph-building error must stay the primary exception.

### Exercise 4 — Distinguish Creation Failures at Two Points

Compare the case where `new DemoSender(...)` throws an exception **before returning an instance** with the case where the `DemoSender` object was already constructed and registered with `BuildScope`, but its `start()` method throws an exception. In each situation, who has sufficient information to clean up?

### Exercise 5 — Scope and Sharing

Two services share one `HttpClient` created by the application root. One service fails inside its constructor; the remaining services have not been published yet. Who closes the client? If the graph is already running and a service handling a request fails, should that service close the client itself? Explain in terms of ownership and transfer timing.

### Self-Check Hints

- **Exercise 1:** if all resources were created and owned, stop/close `EventListener` before `MessageClient`, then `DataSource` last. The order should match actual dependency relationships.
- **Exercise 2:** `try-with-resources` closes sender/store upon exiting the block, including on `return`. You need a mechanism to transfer ownership to `RunningApp` after building completes; the builder only closes resources on the failure path.
- **Exercise 3:** `BuildScope.close()` continues popping remaining resources even if the first close throws. If the body already threw a build error, `try-with-resources` places the cleanup error into `getSuppressed()` of the primary exception.
- **Exercise 4:** when a constructor has not returned an object yet, it/its factory owns cleaning up the **internal** resources it opened. Once the object is registered with the builder, the builder can close it if `start()` fails; `start()` must still manage any un-handed-over resources it opened itself.
- **Exercise 5:** if not transferred yet, the builder/root must clean up the client. Once the graph is running, closing a shared client belongs to the application owner at shutdown, not to a single service merely because one of its requests failed.

**Key takeaway:** when building an object graph with manual DI, **every resource must have a clear owner throughout initialization**. The builder owns created resources **until successful handoff**; if the graph fails mid-way, the builder closes what has been registered. Factories clean up resources they opened but have not handed over. After running successfully, the lifecycle owner closes in the proper order and preserves cleanup failure details. These principles help build solid composition roots, scopes, and plain Java tests before adopting a DI container.

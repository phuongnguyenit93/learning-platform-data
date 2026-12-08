# Who Creates, Who Uses, and Who Is Responsible for Closing Resources

> **Chapter:** Resource Ownership  
> **Scope:** Dependency Injection (DI), Inversion of Control (IoC), constructor injection, composition root, and scope/lifecycle management in plain Java before extending to a DI container.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish between **creating**, **using**, **owning**, and **closing** a resource in an object graph.
2. Explain why a service that receives a dependency via its constructor should usually **not close** that dependency itself.
3. Establish clear ownership rules at the **composition root**, using `AutoCloseable` and `try-with-resources` where appropriate.
4. Handle cases where multiple services share a single client, per-request resources, and partial application initialization failures.
5. Know how to test the rule "services only use, the owner closes" in **plain Java**.
6. Recognize the risks of premature closing, forgetting to close, closing multiple times, and misusing dependencies across different scopes.

## 2. How Does a Resource Differ from an Ordinary Java Object?

In a Java application, not every object requires a close action. An `Order` or `Money` that only holds data can typically be reclaimed once it is no longer referenced. By contrast, some objects represent **resources with an explicit lifecycle**:

- File read/write streams (`InputStream`, `OutputStream`), file descriptors.
- Database connections or transaction sessions (`Connection`, session).
- HTTP clients or connection pools, depending on the API and implementation.
- Executors/thread pools that need to be shut down.
- Subscriptions, listeners, locks/leases, or resources provided by external libraries, depending on the usage contract.

The garbage collector manages **the memory of collectable Java objects**, but it is not a mechanism that guarantees external resources will be closed **at the right time**. For example, waiting for garbage collection to hope that files or connections get released can cause the application to exhaust resources before collection ever happens.

**Resource ownership** is the convention that determines which component is responsible for managing the lifecycle, especially deciding **when to close**. This ownership is part of the **contract** between components, not a conclusion drawn merely from the fact that an object holds a reference to a resource.

### 2.1. Four Actions to Keep Distinct

| Action | Meaning | Example |
| --- | --- | --- |
| **Create** | Instantiating a client, connection, or adapter; may allocate resources outside the JVM. | `new ManagedEventSink()`, `dataSource.getConnection()`. |
| **Use** | Calling methods to perform a task. | `service.record(...)` calls `sink.publish(...)`. |
| **Own** | Taking responsibility for managing the entire lifecycle by contract, including cleanup. | Bootstrap holds the resource from creation until application shutdown. |
| **Close / release** | Ending usage rights to the resource and returning or releasing it according to the API. | Calling `close()`, `shutdown()`, or the appropriate release API. |

Usually, the component that **creates a resource holds initial ownership** and needs to close it. However, **ownership can be transferred** via an explicit contract. Therefore, you cannot mechanically apply "whoever calls `new` must always call `close`" across every API.

An object receiving a dependency via its constructor may simply be a **borrower**: permitted to invoke business operations, but not owning the right to close the provided object.

## 3. Why Does DI Make Resource Ownership Important?

Without DI, a service might create a client inside itself. When applying **constructor injection**, the place where the client is created moves outside, while the service only receives the already-prepared client:

```java
final class EventService {
    private final EventSink sink;

    EventService(EventSink sink) {
        this.sink = java.util.Objects.requireNonNull(sink);
    }

    void record(String event) {
        sink.publish(event);
    }
}
```

`EventSink` is a hypothetical contract for event publishing. Who will close the implementation's resources? **You cannot conclude that from the constructor signature alone.** You must clearly define how the object graph is created and what the ownership rules are.

In the common wiring pattern:

1. The **composition root** (startup code) chooses the implementation and creates the shared resource.
2. The composition root **injects** the resource or its interface into the service.
3. The service **uses** the dependency without closing or replacing it on its own.
4. When the appropriate scope ends, the **owner** closes the resource once as planned.

This is a manifestation of **Inversion of Control (IoC)**: dependency creation and management are moved out to the assembly boundary. The service can focus on business logic, while the bootstrap code manages configuration and lifecycle.

```mermaid
flowchart TD
    Root["Main / composition root<br/>(owner)"]
    Sink["ManagedEventSink<br/>(resource)"]
    A["EventService A<br/>(borrower)"]
    B["EventService B<br/>(borrower)"]

    Root -->|"creates and owns"| Sink
    Root -->|"creates, injects"| A
    Root -->|"creates, injects"| B
    A -->|"publish()"| Sink
    B -->|"publish()"| Sink
    Root -.->|"close() when scope ends"| Sink
```

> **Practical rule:** If a dependency is injected from outside and may be used by multiple consumers, **treat the consumer as a borrower by default**. Only grant closing rights to the consumer when there is an explicit **ownership transfer contract**.

## 4. Plain Java Example: Root Owns, Services Only Use

This example intentionally places two services to share **a single** adapter. If the first service closes the adapter after doing its work, the second service will no longer be able to use it.

Create `Main.java`:

```java
import java.util.Objects;

// Only describes event publishing capability; consumers do not need to know close().
interface EventSink {
    void publish(String message);
}

// Adapter owned by the composition root.
final class ManagedEventSink implements EventSink, AutoCloseable {
    private boolean closed;

    @Override
    public void publish(String message) {
        if (closed) {
            throw new IllegalStateException("EventSink is already closed");
        }
        System.out.println("PUBLISH " + message);
    }

    @Override
    public void close() {
        if (!closed) {
            closed = true;
            System.out.println("CLOSE sink");
        }
    }
}

// Consumer: only receives the EventSink interface and uses it.
final class EventService {
    private final EventSink sink;

    EventService(EventSink sink) {
        this.sink = Objects.requireNonNull(sink, "sink");
    }

    void record(String event) {
        if (event == null || event.trim().isEmpty()) {
            throw new IllegalArgumentException("event must not be blank");
        }
        sink.publish("event=" + event.trim());
    }
}

public class Main {
    public static void main(String[] args) {
        // Composition root creates, owns, and closes the resource.
        try (ManagedEventSink ownedSink = new ManagedEventSink()) {
            EventService orders = new EventService(ownedSink);
            EventService audit = new EventService(ownedSink);

            orders.record("order-confirmed");
            audit.record("audit-created");
        } // close() is called automatically here, even if an exception occurs.
    }
}
```

Compile and run with the JDK, without needing any DI library:

```bash
javac -encoding UTF-8 Main.java
java Main
```

Expected output:

```text
PUBLISH event=order-confirmed
PUBLISH event=audit-created
CLOSE sink
```

Meaning of each part:

- **`EventSink`** is the contract for consumers. It does not need to extend `AutoCloseable` just because one implementation owns a resource that needs closing.
- **`ManagedEventSink`** is the concrete implementation. It simulates an "open/closed" state and implements `AutoCloseable`.
- **`EventService`** holds the dependency received from its constructor, calls `publish`, and **contains neither `close()` nor `new ManagedEventSink()`**.
- **`Main.main`** is the composition root. It creates the instance, passes it to both consumers, and uses `try-with-resources` to end that instance's lifecycle.

The illustrative code above does not open a real socket or connection. The `CLOSE sink` line is an observable signal for learning ownership rules, not confirmation that the application has released an operating system resource.

### 4.1. Why Doesn't the Consumer Interface Need `close()`?

An interface that exposes only **the operations a caller is allowed to use** helps define boundaries of authority:

```java
interface EventSink {
    void publish(String message);
}
```

The consumer receives type `EventSink`, so **it has no `close()` method to call directly**. The owner retains a reference of type `ManagedEventSink`, where closing capability resides. This is one way to express "the consumer is lent usage rights" through the API.

This is not an absolute security barrier: code can still cast or invoke other methods if it knows the implementation. Ownership must be upheld in both the **design contract** and **usage discipline**, not solely in the type system.

If an interface is required to include `close()` because the contract itself is "open a session and close that session yourself," then the consumer may be the owner of its **own session**, rather than necessarily the owner of a **shared client/pool**. You should distinguish those two levels during design.

## 5. Three Common Resource Ownership Patterns

### 5.1. Owner Creates, Uses, and Closes Within a Short Scope

Example with a file:

```java
import java.io.BufferedReader;
import java.nio.file.Files;
import java.nio.file.Path;

// Standalone example, can be placed in FilePreview.java.
final class FilePreview {
    static String readFirstLine(Path path) throws java.io.IOException {
        try (BufferedReader reader = Files.newBufferedReader(path)) {
            return reader.readLine();
        }
    }
}
```

The `readFirstLine` method creates `reader` and takes responsibility for closing it within that same method scope. If the file is empty, `readLine()` may return `null`; closing still happens.

### 5.2. Bootstrap Owns a Shared Resource

An HTTP client or connection pool may be designed for multiple services to use throughout the application's lifetime. In that case:

- Bootstrap creates **one instance** and injects it into the services that need it.
- Services borrow usage rights; they do not shut down or close the client after every request.
- The owner closes the client/pool according to the application's shutdown procedure.

Only share a resource if both the resource and its API **support safe concurrent usage**. Creating an instance at the root does not automatically make it thread-safe.

### 5.3. Factory/Pool Owns the Infrastructure, Caller Owns the Session/Lease

A `DataSource` may be long-lived, while each request calls `getConnection()` to obtain its own `Connection`. In many connection pools, `connection.close()` **returns the connection to the pool** rather than closing the physical socket. However, that semantics is defined by the implementation/pool.

Example:

```java
// Illustration: "dataSource" is already created and managed by bootstrap.
try (java.sql.Connection connection = dataSource.getConnection()) {
    // Work with the connection within a unit of work.
} // Close the lease/connection according to the JDBC and pool contract.
```

Here there are **two distinct lifecycles**: the lifecycle of the pool (`DataSource` or pool implementation) and the lifecycle of the borrowed connection. The recipient of the connection is responsible for closing the **lease**; bootstrap code is responsible for shutting down the **pool** when no more requests use it.

| Resource | Who Usually Creates/Provides It | Who Uses It | Who Ends Its Lifecycle? |
| --- | --- | --- | --- |
| File reading stream inside a function | The file-reading function | That same function | That function using `try-with-resources`. |
| Shared HTTP client/pool | Bootstrap | Multiple services | Bootstrap/lifecycle manager, per the client API. |
| Connection borrowed from a pool | `DataSource` provides it | Request/repository/unit of work | The lease recipient calls `close()`; the pool is managed by the pool owner. |
| Per-request session | Factory/scope manager | Operations belonging to the request | Owner of the request scope or session manager. |
| Adapter injected from root | Composition root | One or more consumers | Composition root or a designated owner. |

**Do not infer ownership from the `AutoCloseable` type alone.** An object having `close()` only states that the API *is capable* of closing. Who *is permitted* to call it and *when* still requires an ownership contract.

## 6. `try-with-resources` and Resource Closing Rules

In Java, `AutoCloseable` is the interface representing a resource with a `close()` method. The `try-with-resources` statement invokes `close()` automatically when the block ends, even if the block throws an exception.

```java
try (Resource resource = openResource()) {
    use(resource);
}
```

`Resource`, `openResource()`, and `use(...)` in this snippet are illustrative names. The rule applies to real implementations of `AutoCloseable`.

### 6.1. Multiple Resources: Closed in Reverse Order

```java
// ResourceA and ResourceB are illustrative AutoCloseable types.
try (ResourceA first = openFirst();
     ResourceB second = openSecond(first)) {
    runApplication(first, second);
}
```

Resources are **initialized from left to right** and **closed from right to left**. As a result, `second`, which may depend on `first`, is typically closed before `first`.

If opening `first` succeeds but initializing `second` fails, `try-with-resources` still closes `first`. This is important for bootstrapping: a startup failure must not leave already-opened resources without cleanup.

### 6.2. What If Both the Main Operation and `close()` Fail?

`try-with-resources` keeps the exception from the `try` body as the **primary exception**. Any exception thrown by `close()` is recorded as a **suppressed exception**, accessible via `Throwable.getSuppressed()`.

This prevents losing the business error's root cause just because cleanup also failed. When writing complex shutdown code, do not silently swallow all exceptions without recording information; you need to know which resource failed to close.

### 6.3. Is `close()` Always Idempotent?

**Do not assume so.** In the `ManagedEventSink` example, `close()` was implemented so that multiple calls only print `CLOSE sink` once. That is **a decision of the sample implementation**, not a general guarantee for every `AutoCloseable`.

Design so that **one owner** is responsible for closing at one clear point in time. If an API needs to support repeated close calls, specify and test that property in the concrete contract.

## 7. Counterexample: A Service Borrows a Dependency and Closes Itself

Suppose two services are injected with the same resource, but the first service calls `close()` itself:

```java
// COUNTEREXAMPLE: the service is not the owner of the shared sink.
final class WrongEventService {
    private final ManagedEventSink sink;

    WrongEventService(ManagedEventSink sink) {
        this.sink = sink;
    }

    void recordAndClose(String event) {
        sink.publish(event);
        sink.close(); // Closes a resource still used by another borrower.
    }
}
```

After `recordAndClose`, another service holding the same `sink` will hit an `IllegalStateException` when calling `publish`, while the composition root may still think the application is running normally.

The mistake here is **violating the ownership contract**: the fact that a consumer holds a reference to a resource does not mean the consumer has the right to end its lifecycle.

The case where a service **truly owns** the resource is different: for example, a service creates its own resource and the contract states it manages closing, or the caller **transfers ownership** to the service. In that case, the service can implement `AutoCloseable` and close its dependency inside its own `close()`. What matters is that ownership is **explicit**, avoiding two owners both closing or nobody closing.

## 8. Testing Ownership Rules in Plain Java

A good test checks not only that the service invokes the expected behavior, but also that **consumers do not close the resource themselves** and **the root closes it at the right time**.

Keep `Main.java` from section 4 and create `ResourceOwnershipTest.java` in the same directory:

```java
final class RecordingSink implements EventSink, AutoCloseable {
    int publishedCount;
    int closeCount;
    boolean closed;

    @Override
    public void publish(String message) {
        if (closed) {
            throw new IllegalStateException("sink already closed");
        }
        publishedCount++;
    }

    @Override
    public void close() {
        closeCount++;
        closed = true;
    }
}

public class ResourceOwnershipTest {
    public static void main(String[] args) {
        RecordingSink owned = new RecordingSink();

        // The test acts as the composition root, retaining ownership.
        try (owned) {
            EventService first = new EventService(owned);
            EventService second = new EventService(owned);

            first.record("first");
            second.record("second");

            check(owned.publishedCount == 2, "Both services must publish");
            check(owned.closeCount == 0, "Borrowers must not close sink");
        }

        check(owned.closeCount == 1, "Owner closes exactly once");
        check(owned.closed, "Sink must be closed after scope");

        boolean refusedAfterClose = false;
        try {
            new EventService(owned).record("late");
        } catch (IllegalStateException expected) {
            refusedAfterClose = true;
        }
        check(refusedAfterClose, "Use after close must be rejected");

        // try-with-resources still closes when the body throws an exception.
        RecordingSink failing = new RecordingSink();
        boolean gotFailure = false;
        try (failing) {
            throw new IllegalArgumentException("simulated failure");
        } catch (IllegalArgumentException expected) {
            gotFailure = true;
        }
        check(gotFailure, "Expected exception must propagate");
        check(failing.closeCount == 1, "Failure path still closes sink");

        System.out.println("PASS");
    }

    private static void check(boolean ok, String message) {
        if (!ok) {
            throw new AssertionError(message);
        }
    }
}
```

Compile and run (the example uses `try (owned)` syntax, supported since Java 9):

```bash
javac -encoding UTF-8 Main.java ResourceOwnershipTest.java
java ResourceOwnershipTest
```

Expected output: `PASS`.

The test demonstrates three independent guarantees:

1. Two consumers **share one instance** without calling `close()`.
2. The owner closes the resource when the scope ends, even when an exception occurs.
3. After closing, the sample implementation rejects further use to surface lifecycle bugs.

If you need Java 8 support, replace `try (owned)` with a direct resource declaration inside `try`, such as `try (RecordingSink resource = new RecordingSink())`, and adjust the variable used inside to `resource`. Using `try (resource)` with a previously declared variable is only valid from Java 9 onward when the variable is final or effectively final.

**Limitation:** This test verifies the behavior of the fake and the service within the scope of the example. It does not verify that a real HTTP/database library returns connections to a pool, finishes flushing, closes sockets, or stops threads as expected; that requires integration tests or concrete API contract documentation.

## 9. Scope Determines When the Owner Needs to Close

In DI, **scope** refers to the duration and sharing boundary of a dependency. The owner must live long enough for the resource to remain valid while consumers use it.

| Typical Scope | Example | Where Ownership Is Managed |
| --- | --- | --- |
| **Application-wide** | Shared client/pool (if the API supports it) | Bootstrap or lifecycle manager; closed when the application stops. |
| **Per-request** | Session, unit of work, transaction handle | Request scope/factory; closed when request processing finishes. |
| **Per-operation** | Stream to export a report, temporary file | Method/object performing the operation; closed immediately after the task. |
| **Per-worker/job** | Client dedicated to a single batch job | Job lifecycle; closed after the entire job and related work finish. |

### 9.1. Do Not Hold Short-Lived Dependencies in a Singleton

If a singleton service directly holds a `RequestSession` that is only valid for a single request, the service may continue using the session after the request has ended and its owner has closed it. This is a **scope mismatch** problem, even though constructor injection is completely type-valid.

One design approach is to:

- Inject a **long-lived factory/provider** into the singleton;
- create a session per **request or unit of work**;
- pass the session to the exact operation that needs it;
- close the session when the request/work unit ends.

A factory may be injected, but that does not mean every instance created by the factory is owned by the singleton. The factory's contract must state clearly whether **the caller owns the returned session** or **a scope manager owns that session**.

### 9.2. Do Not Close Resources Before Asynchronous Work Completes

With async tasks, the `try-with-resources` scope must cover **the actual duration the resource is still in use**. If you launch a background task and immediately exit `try`, the resource may be closed while the worker is still processing.

Conceptual example:

```java
// COUNTEREXAMPLE illustrating the idea, not standalone runnable code.
try (ManagedClient client = openClient()) {
    startAsyncTask(() -> client.send(data));
} // client may close BEFORE the async task calls send().
```

You need to wait for the task to complete **before closing** or transfer management of the client to a lifecycle owner appropriate for the task. Merely calling `CompletableFuture` or an executor does not automatically extend the `try` scope.

### 9.3. Ordered Shutdown with Deadlines

For long-running applications, the shutdown procedure usually needs to:

1. Stop accepting new work.
2. Allow in-flight work to finish or cancel it according to policy.
3. Close dependencies/consumers that need closing first.
4. Close the underlying resources they use, such as connection pools, in the final stage.
5. Record close errors and avoid skipping the remaining cleanup.

The exact order depends on component contracts; you can organize multiple resources in `try-with-resources` to benefit from reverse-creation-order closing. For components with their own callbacks or workers, a lifecycle manager and a more proactive shutdown procedure are typically required.

## 10. Relationship Between Ownership and DI Containers

When moving from plain Java to a DI container, the tool can help:

- Build the object graph from bindings/configurations.
- Manage scopes such as application, request, or custom scopes.
- Invoke destruction/`close()` callbacks on certain beans **owned by the container**, depending on the framework and configuration.

However, **you should not infer that the container closes every object ever injected**:

- An object may be created by external code and only **registered into the container** for use.
- A request resource may belong to a separate scope and not live as long as the application.
- A connection provided by a pool is a **lease** whose closing semantics differ from closing the pool itself.
- Some objects or libraries require a dedicated `shutdown()` API or a custom stop order.

When using a container, read **the container's ownership rules for each bean/instance** carefully. An injected component does not by itself tell you who the owner is. The "create, use, close" mindset learned in plain Java still applies in full.

## 11. Mistakes to Watch For During Code Review

**Mistake 1 — Closing a borrowed dependency after every call.** A service calls `client.close()` after `send`, causing other services sharing the client to fail. Move closing responsibility back to the owner or replace it with a per-operation scoped resource if that is truly required.

**Mistake 2 — Nobody closes the resource.** Bootstrap creates a pool and services use it, but there is no shutdown hook. Attach the lifecycle explicitly to the composition root/container.

**Mistake 3 — Two components both think they own it.** Both bootstrap and the service call `close()`; some implementations are not idempotent, or double cleanup causes errors. Establish a single owner or an explicit transfer contract.

**Mistake 4 — Reusing an already-closed resource.** A singleton holds a reference to a session whose request has ended. Check the lifecycle alignment between consumers and dependencies.

**Mistake 5 — Equating "closing a lease" with "closing the pool."** `Connection.close()` issued by a pool usually returns the connection to the pool; it does not replace shutting down the pool when the application stops.

**Mistake 6 — Trusting the garbage collector to clean up in time.** Finalization/GC is not a deterministic way to time the closing of files or connections. Prefer proactive lifecycle mechanisms.

**Mistake 7 — Premature close in async code.** The owner ends the scope while tasks have not finished using the resource. Design completion/cancellation points and corresponding ownership.

**Mistake 8 — Ignoring errors during partial initialization.** After creating a pool, opening the next client fails, and the earlier pool is not closed. Use scoped initialization structures that clean up even on error paths.

**Mistake 9 — Sharing a non-thread-safe adapter.** Bootstrap creates a single shared instance, but its contract is only suitable for a single thread. Ownership and **thread safety** are two separate decisions, and both must be checked.

## 12. Process for Designing Ownership for a Dependency

Before adding a resource to the object graph, answer these questions in order:

1. **Is this a resource that requires explicit release?** Check the specific API; do not infer from the class name.
2. **Who creates or provides it?** `new`, a factory, a pool, a container, or an external API?
3. **Who is the owner by contract?** If ownership is transferred, when does the transfer happen?
4. **Who borrows it to use?** How many consumers are there, and is it shared across multiple threads?
5. **Which scope does the resource belong to?** Application, request, transaction, or a short task?
6. **When can it be safely closed?** Have all consumers finished, and has async work completed?
7. **Which API closes it?** `close()`, `shutdown()`, returning a lease to a pool, or canceling a subscription?
8. **How do you test failure paths?** Initialization failure, service throwing an exception, resource failing to close, repeated shutdown.

For plain Java applications, the **composition root** is the logical place to make decisions explicit for shared dependencies. For per-request resources, the owner may be the request boundary or unit-of-work manager; the root typically creates the **factory** and scope policy rather than pre-creating every instance.

## 13. Practice Exercises

**Scenario A — Two services, one HTTP client.** `OrderService` and `InvoiceService` are injected with the same client that supports safe sharing. `OrderService` calls `close()` in the `finally` block of every request. Identify the bug and state the appropriate place to close the client.

**Scenario B — Repository and connection pool.** Bootstrap creates a pool; on each request, the repository obtains a `Connection`. Who owns the pool? Who must close the borrowed connection? Does calling `connection.close()` necessarily close the physical connection?

**Scenario C — Failed startup.** Creating resource A succeeds, while creating B throws an exception. Write a `try-with-resources` structure that guarantees A is closed, and explain the closing order when both A and B are created successfully.

**Scenario D — Async job.** A service sends data through a resource inside a `try` block, but exits `try` right after submitting the task. What is the risk? Suggest two suitable ownership designs.

**Scenario E — Distinguishing ownership.** A class receives `EventSink` via its constructor; the implementation has `close()`, but the consumer interface does not expose that method. What does this API design clarify, and why is a documented ownership contract still needed?

**Reference hints:**

1. A: the consumer closed a shared dependency prematurely; the owner at the composition root/lifecycle manager should close it when the application stops using it.
2. B: the bootstrap/lifecycle manager manages the pool, while the request/unit of work owns closing the lease; with a pool, `close()` typically returns the lease to the pool.
3. C: declare A before B in `try-with-resources`; if opening B fails, A is still closed, and if both open successfully, B closes before A.
4. D: the resource may close before the worker uses it; wait for completion inside the scope or transfer resource management to an owner whose lifecycle spans the work.
5. E: the consumer only sees the `publish` capability, while the owner retains closing authority; types are not an absolute barrier, and you still must specify when and who has the right to end the lifecycle.

## 14. Key Takeaways

**An injected dependency is not automatically owned by the consumer.** In many DI designs, the composition root creates and owns shared resources, while services only borrow usage rights through a narrow contract. `AutoCloseable` and `try-with-resources` enable deterministic resource closing in plain Java, but only work properly when the scope covers the entire usage duration and ownership has been clearly delineated.

When scaling up to a DI container, keep the core questions in mind: **who creates, who uses, who owns, and who closes**. A container can automate creation, wiring, and lifecycle callbacks; it does not replace understanding resource leases, scopes, ownership transfer, shutdown, and application error handling.

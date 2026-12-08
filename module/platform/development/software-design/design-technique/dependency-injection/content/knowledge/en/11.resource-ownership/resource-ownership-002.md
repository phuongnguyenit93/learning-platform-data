# Externally Passed Objects and Ownership Boundaries

In a Java application using **Dependency Injection (DI)**, a business class typically receives a repository, HTTP client, time source, or notification sender through its constructor. Yet there is a question that the constructor signature alone does not answer: **who has the right to close, replace, or end the lifecycle of the passed-in object?**

If one object is passed to two services that both use it, the first service calling `close()` after finishing its work can cause the second service to fail. If neither side takes responsibility for closing the resource, the application may hold connections or data streams open longer than needed. Understanding **ownership boundaries** helps prevent both kinds of bugs.

This lesson belongs to the **Resource Ownership** chapter of the **DEPENDENCY_INJECTION** module. We learn to separate *using a dependency* from *creating, wiring, managing scope, and reclaiming resources*, practicing **constructor injection**, **composition root**, **Inversion of Control (IoC)**, and testing in plain Java before extending to a DI container.

## 1. Being Injected Does Not Mean Being Owned

Suppose a class receives an object via its constructor:

```java
final class ReportService {
    private final ReportSender sender;

    ReportService(ReportSender sender) {
        this.sender = java.util.Objects.requireNonNull(sender);
    }
}
```

The constructor tells us that `ReportService` **needs to use** a `ReportSender`. It does not tell us whether `ReportService` is permitted to `close()`, reconfigure, store indefinitely, or transfer the sender to another object.

In many DI designs, a sound convention is:

- **The composition root or dependency provider** creates or acquires a resource, determines its usage scope, and takes responsibility for ending its lifecycle by contract.
- **The consumer receiving the dependency** only invokes methods suited to its business responsibility. The consumer does not close a borrowed resource unless the contract transfers ownership.
- **An adapter managing internal resources** may own the child elements it creates itself (such as sockets or file handles), but must remain consistent with who is responsible for calling `close()` on the adapter.

In this context, "borrowing" is a **design convention about lifecycle**. Java does not have a compile-time ownership checker like some other languages. `final` on a field only prevents reassigning the reference; it does **not** guarantee that the referenced object remains open, is immutable, or has only a single owner.

> Practical rule: without an explicit ownership transfer contract, a class receiving a dependency via constructor should treat it as **an object provided for use**, not a resource it may dispose of at will.

### 1.1. Distinguishing Three Roles

| Role | Responsibility | Example |
| --- | --- | --- |
| **Creator and assembler (composition root)** | Chooses implementations, builds the graph, assigns scopes, coordinates cleanup | `main()` creates one client and provides it to two services |
| **Consumer** | Invokes the provided behaviors, upholds business rules | `OrderService` sends requests using `MessageSink` |
| **Resource owner** | Decides when usage ends, invokes cleanup, and handles close errors | An object graph created inside `try-with-resources` |

These roles may reside in the same component or be split across components. **The place of instantiation is not always the final owner**: a factory may create a resource and then *transfer ownership* to the caller. What matters is that the contract states that transfer explicitly, including the responsibility for closing the resource.

## 2. Ownership Options to Decide Explicitly

When an object is passed via a constructor or factory, intentionally choose one of the following relationship types:

| Relationship | Who Decides When the Lifecycle Ends? | What May the Consumer Do? | Scenario |
| --- | --- | --- | --- |
| **Borrowed** | External owner | Use through the contract; do not close itself | Two services share one client |
| **Owned** | The receiving object itself, **if the contract specifies so** | Use and close when done | A component creates its own resource for a task |
| **Ownership transfer** | The recipient after transfer | Takes closing responsibility; provider stops using it | A factory returns an `AutoCloseable` to the caller |
| **Managed/shared** | Shared owner or container | Consumers borrow according to scope | Application-wide shared pool/client |

The distinction does not rest on `new` syntax or `@Inject`. An instance may be created with `new` right inside a factory while **closing authority** is handed to the caller. Conversely, a client created at the composition root may be passed into multiple services; none of those services may treat itself as the sole owner.

### 2.1. Scope Determines the Valid Borrowing Window

The consumer's lifetime and the resource's lifetime must be compatible. If a singleton directly holds an object valid only for a single request, after the request finishes, the singleton may still hold a reference to an expired resource. Conversely, a request service borrowing an application-shared client must **release usage rights** when the request ends, but must not close the shared client.

Distinguish between:

- **Consumer scope:** how long the consumer is used.
- **Dependency scope:** the boundary within which an instance is created and reused.
- **Ownership:** the party responsible for reclaiming the resource.
- **Valid borrowing window:** the period during which the consumer can safely invoke the dependency.

A dependency that does not require `close()`, such as an immutable `Clock` in this example, usually has no cleanup. Yet the concepts of scope and shared state remain meaningful for every object.

## 3. Classic Bug: Consumer Closes an Injected Resource Itself

Suppose two services both receive a closeable client:

```mermaid
flowchart TD
    Root["Composition root / owner"] --> Client["Shared MessageClient"]
    Root --> A["OrderService"]
    Root --> B["AuditService"]
    A -->|"borrows"| Client
    B -->|"borrows"| Client
    Root -.->|"closes when graph ends"| Client
```

If `OrderService` executes:

```java
final class BadOrderService {
    private final MessageClient client;

    BadOrderService(MessageClient client) {
        this.client = client;
    }

    void sendOrder(String id) {
        client.send("order:" + id);
        client.close(); // Wrong if the client is shared and owned externally.
    }
}
```

then a subsequent call from `AuditService` may fail because the client is already closed. `MessageClient` in this snippet is only an illustrative type demonstrating the design flaw; it is not a JDK class or part of the runnable code in the next section.

A subtler variant occurs when the consumer does not call `close()` directly, but calls `shutdown()`, `dispose()`, or drains a pool that other consumers are using. **The right to alter lifecycle** should be treated as a separate authority, distinct from the right to send business requests.

## 4. Designing Two Contracts: Usage Capability and Closing Capability

Java provides `AutoCloseable` and `try-with-resources` syntax for resources that need reclamation. However, a consumer that only needs to send messages does not necessarily need to receive an interface with a `close()` method.

We can separate the two facets of the same adapter:

```java
interface MessageSink {
    void send(String message);
}

final class NetworkMessageClient implements MessageSink, AutoCloseable {
    @Override
    public void send(String message) {
        // Send over network: concrete code lives in the adapter.
    }

    @Override
    public void close() {
        // Reclaim resources owned by the adapter.
    }
}
```

`OrderService` receives **`MessageSink`**, while the composition root holds the **`NetworkMessageClient`** reference to close it. The consumer does not see `close()` on the `MessageSink` type. This applies **Interface Segregation** to express the exact permissions each side needs.

Note: Java still allows casting or accessing the same instance through another reference; splitting interfaces is not a security mechanism. It is an **explicit design contract** that reduces mistakes in ordinary code.

## 5. Complete Java Example: Owner Manages the Resource, Services Only Borrow

This example uses a "sending channel" simulated by an in-memory list, so we can observe sending and closing without using a network, files, or a DI container. `RecordingChannel` plays the role of a resource with a lifecycle; two services share `MessageSink`; `OwnedGraph` acts as the owner and closes the channel when the graph ends.

Save the code to **`ResourceOwnershipExample.java`**:

```java
import java.time.Clock;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class ResourceOwnershipExample {
    private ResourceOwnershipExample() {}

    // Consumer only needs send capability, not close authority.
    public interface MessageSink {
        void send(String message);
    }

    // Adapter simulating a closeable resource.
    public static final class RecordingChannel
            implements MessageSink, AutoCloseable {
        private final List<String> delivered = new ArrayList<>();
        private boolean closed;
        private int closeCount;

        @Override
        public void send(String message) {
            if (closed) {
                throw new IllegalStateException("Channel is closed");
            }
            delivered.add(Objects.requireNonNull(message, "message"));
        }

        public List<String> messages() {
            return List.copyOf(delivered);
        }

        public boolean isClosed() {
            return closed;
        }

        public int closeCount() {
            return closeCount;
        }

        @Override
        public void close() {
            // Specific decision of this sample adapter: repeated closing is safe.
            if (!closed) {
                closed = true;
                closeCount++;
            }
        }
    }

    public static final class OrderService {
        private final MessageSink sink;
        private final Clock clock;

        public OrderService(MessageSink sink, Clock clock) {
            this.sink = Objects.requireNonNull(sink, "sink");
            this.clock = Objects.requireNonNull(clock, "clock");
        }

        public void dispatch(String orderId) {
            if (orderId == null || orderId.trim().isEmpty()) {
                throw new IllegalArgumentException("orderId is required");
            }
            sink.send("order:" + orderId + "@" + clock.instant());
            // Do not close sink here: the service is only borrowing it.
        }
    }

    public static final class AuditService {
        private final MessageSink sink;

        public AuditService(MessageSink sink) {
            this.sink = Objects.requireNonNull(sink, "sink");
        }

        public void record(String orderId) {
            sink.send("audit:" + orderId);
            // Also do not close: the channel is still used by another consumer.
        }
    }

    // Object graph responsible for owning the channel created in open().
    public static final class OwnedGraph implements AutoCloseable {
        public final OrderService orders;
        public final AuditService audit;
        private final RecordingChannel ownedChannel;

        private OwnedGraph(RecordingChannel channel, Clock clock) {
            ownedChannel = channel;
            orders = new OrderService(channel, clock);
            audit = new AuditService(channel);
        }

        public static OwnedGraph open(Clock clock) {
            Objects.requireNonNull(clock, "clock");
            RecordingChannel channel = new RecordingChannel();
            // Create exactly one channel and pass it to both services.
            return new OwnedGraph(channel, clock);
        }

        public List<String> messages() {
            return ownedChannel.messages();
        }

        public boolean isChannelClosed() {
            return ownedChannel.isClosed();
        }

        public int channelCloseCount() {
            return ownedChannel.closeCount();
        }

        @Override
        public void close() {
            ownedChannel.close();
        }
    }

    public static void main(String[] args) {
        // main() decides the lifetime of the object graph.
        try (OwnedGraph graph = OwnedGraph.open(Clock.systemUTC())) {
            graph.orders.dispatch("OD-001");
            graph.audit.record("OD-001");

            for (String message : graph.messages()) {
                System.out.println(message);
            }
        } // try-with-resources automatically calls graph.close().
    }
}
```

Run with **JDK 11 or higher**:

```bash
javac ResourceOwnershipExample.java
java ResourceOwnershipExample
```

The output will look like:

```text
order:OD-001@2026-01-10T10:15:30Z
audit:OD-001
```

The actual timestamp depends on runtime; the timestamp line above only illustrates the format. Both messages were sent through **the same `RecordingChannel`**. Upon exiting the `try` block, `OwnedGraph.close()` is invoked and forwards the close call to the channel it owns.

### 5.1. Who Has Permission to Do What?

| Component | Can Send? | Has Closing Authority by Contract? | Reason |
| --- | --- | --- | --- |
| `OrderService` | Yes | No | Only holds an externally provided `MessageSink` |
| `AuditService` | Yes | No | Also only holds a `MessageSink` |
| `RecordingChannel` | Yes | Capable of executing `close()` itself | Adapter manages its own state and cleanup |
| `OwnedGraph` | Does not invoke business sending directly | **Responsible for calling `close()`** | Owner creates the channel and manages the shared lifecycle |
| `main()` | Calls services via the graph | Decides when to close the graph | Owns the `OwnedGraph` handle returned by `open()` |

Here, "`OwnedGraph` owns the channel" is an **explicit convention in the `open()/close()` API**. After returning the graph to the caller, the caller owns closing **the graph**, and the graph closes its internal resources. If `OwnedGraph` one day also owns additional files or connections, its cleanup responsibility must expand accordingly.

### 5.2. Why Is a Shared Channel Not Closed Prematurely?

Suppose `orders.dispatch(...)` finishes while `audit.record(...)` has not run yet. If `orders` closes the channel itself, `audit` will encounter an error. The design above defers closing until **the entire scope using the graph ends**. Both services may still remain in memory after that point, but they may no longer call into the closed channel; **holding a reference does not extend a resource's lifecycle**.

This also explains the difference between **scope** and **garbage collection**. `close()` releases resources at a deterministic time. The Java garbage collector reclaims memory of unreferenced objects; you should not rely on GC timing to close sockets, files, or connections.

## 6. Checking Lifecycles in Plain Java

We can verify ownership rules without running Spring, opening network connections, or using JUnit. The tests observe whether services call `close()` prematurely, whether the graph closes at the right time, whether the same resource is shared within the proper scope, and whether business errors block cleanup.

Save the following as **`ResourceOwnershipCheck.java`** in the same directory:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;

public final class ResourceOwnershipCheck {
    private static final Clock FIXED_CLOCK = Clock.fixed(
        Instant.parse("2026-01-10T10:15:30Z"), ZoneOffset.UTC);

    public static void main(String[] args) {
        injectedConsumerDoesNotOwnChannel();
        sharedChannelSurvivesFirstConsumer();
        graphClosesExactlyOnce();
        exceptionStillClosesGraph();
        separateGraphsOwnSeparateState();
        useAfterOwnerCloseIsRejected();
        System.out.println("PASS: 6 resource ownership checks");
    }

    private static void injectedConsumerDoesNotOwnChannel() {
        ResourceOwnershipExample.RecordingChannel channel =
            new ResourceOwnershipExample.RecordingChannel();
        try {
            ResourceOwnershipExample.OrderService consumer =
                new ResourceOwnershipExample.OrderService(channel, FIXED_CLOCK);
            consumer.dispatch("OD-BORROW");
            check(!channel.isClosed(),
                  "Consumer must not close injected channel");
            check(channel.closeCount() == 0,
                  "No close should happen during dispatch");
        } finally {
            // The test created the channel, so the test is responsible for ending its lifecycle.
            channel.close();
        }
        check(channel.isClosed(), "Test owner must close its channel");
    }

    private static void sharedChannelSurvivesFirstConsumer() {
        ResourceOwnershipExample.RecordingChannel channel =
            new ResourceOwnershipExample.RecordingChannel();
        try {
            ResourceOwnershipExample.OrderService first =
                new ResourceOwnershipExample.OrderService(channel, FIXED_CLOCK);
            ResourceOwnershipExample.AuditService second =
                new ResourceOwnershipExample.AuditService(channel);

            first.dispatch("OD-SHARED");
            check(!channel.isClosed(), "First consumer closed shared channel");
            second.record("OD-SHARED");

            List<String> sent = channel.messages();
            check(sent.size() == 2, "Both consumers must reach one channel");
            check(sent.get(1).equals("audit:OD-SHARED"),
                  "Second consumer must still be able to send");
        } finally {
            channel.close();
        }
    }

    private static void graphClosesExactlyOnce() {
        ResourceOwnershipExample.OwnedGraph graph =
            ResourceOwnershipExample.OwnedGraph.open(FIXED_CLOCK);
        try (ResourceOwnershipExample.OwnedGraph borrowed = graph) {
            borrowed.orders.dispatch("OD-CLOSE");
            check(!borrowed.isChannelClosed(),
                  "Resource must remain open inside graph scope");
        }

        check(graph.isChannelClosed(),
              "Graph must close its owned channel when scope ends");
        check(graph.channelCloseCount() == 1,
              "Channel must be closed exactly once");

        // The sample adapter chose an idempotent close().
        graph.close();
        check(graph.channelCloseCount() == 1,
              "Repeated close must have no extra effect in this adapter");
    }

    private static void exceptionStillClosesGraph() {
        ResourceOwnershipExample.OwnedGraph graph =
            ResourceOwnershipExample.OwnedGraph.open(FIXED_CLOCK);
        boolean sawFailure = false;
        try (ResourceOwnershipExample.OwnedGraph borrowed = graph) {
            borrowed.orders.dispatch("OD-FAIL");
            throw new IllegalStateException("simulated business failure");
        } catch (IllegalStateException expected) {
            sawFailure = "simulated business failure".equals(
                expected.getMessage());
        }
        check(sawFailure, "Failure must remain observable");
        check(graph.isChannelClosed() && graph.channelCloseCount() == 1,
              "Resource must close even when business action fails");
    }

    private static void separateGraphsOwnSeparateState() {
        ResourceOwnershipExample.OwnedGraph first =
            ResourceOwnershipExample.OwnedGraph.open(FIXED_CLOCK);
        ResourceOwnershipExample.OwnedGraph second =
            ResourceOwnershipExample.OwnedGraph.open(FIXED_CLOCK);

        try (ResourceOwnershipExample.OwnedGraph f = first;
             ResourceOwnershipExample.OwnedGraph s = second) {
            f.orders.dispatch("OD-ONLY-FIRST");
            check(f.messages().size() == 1, "First graph lost its message");
            check(s.messages().isEmpty(),
                  "Second graph unexpectedly shares first graph state");
        }
        check(first.channelCloseCount() == 1,
              "First graph must close its own channel");
        check(second.channelCloseCount() == 1,
              "Second graph must close its own channel");
    }

    private static void useAfterOwnerCloseIsRejected() {
        ResourceOwnershipExample.OwnedGraph graph =
            ResourceOwnershipExample.OwnedGraph.open(FIXED_CLOCK);
        ResourceOwnershipExample.OrderService stale = graph.orders;
        graph.close();

        boolean rejected = false;
        try {
            stale.dispatch("OD-LATE");
        } catch (IllegalStateException expected) {
            rejected = "Channel is closed".equals(expected.getMessage());
        }
        check(rejected, "Borrower must not use resource after owner closes it");
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
```

Compile and run:

```bash
javac ResourceOwnershipExample.java ResourceOwnershipCheck.java
java ResourceOwnershipCheck
```

When all conditions pass, the output is:

```text
PASS: 6 resource ownership checks
```

| Check | Verified Invariant |
| --- | --- |
| `injectedConsumerDoesNotOwnChannel` | Borrowing service does not close a resource created by the caller |
| `sharedChannelSurvivesFirstConsumer` | One consumer finishing does not cut off usage rights for another consumer |
| `graphClosesExactlyOnce` | Owner closes the channel when scope ends; sample adapter demonstrates safe repeated close |
| `exceptionStillClosesGraph` | `try-with-resources` block closes the resource when the body throws |
| `separateGraphsOwnSeparateState` | Two graphs have separate channels and lifecycles |
| `useAfterOwnerCloseIsRejected` | A still-live consumer reference cannot use a closed resource |

The checks use `check(...)` throwing `AssertionError`, so they do not depend on the `-ea` flag. The simulated channel **has no thread contention** and opens no real connections; this test only verifies the ownership rules of the example. Separate integration tests are needed for socket, connection, transaction, listener, or thread pool cleanup in real applications.

## 7. `try-with-resources`, Exceptions, and Closing Order

If a resource implements `AutoCloseable`, `try-with-resources` syntax enables automatic `close()` calls upon exiting the block, even if the block body throws an exception:

```java
try (ResourceOwnershipExample.OwnedGraph graph =
        ResourceOwnershipExample.OwnedGraph.open(java.time.Clock.systemUTC())) {
    graph.orders.dispatch("OD-200");
    graph.audit.record("OD-200");
} // graph.close() is called.
```

When declaring multiple resources in one `try`, Java closes them in **the reverse order of declaration**. If an error occurs inside the body and `close()` also throws an error, the close error is typically recorded in `getSuppressed()` of the primary exception. This avoids losing track of the root cause.

The following standalone illustration shows that mechanism:

```java
final class SuppressedExample {
    static final class FailingClose implements AutoCloseable {
        @Override
        public void close() {
            throw new IllegalStateException("close failed");
        }
    }

    public static void main(String[] args) {
        try (FailingClose resource = new FailingClose()) {
            throw new IllegalArgumentException("work failed");
        } catch (IllegalArgumentException primary) {
            System.out.println(primary.getMessage()); // work failed
            System.out.println(primary.getSuppressed().length); // 1
            System.out.println(primary.getSuppressed()[0].getMessage());
            // close failed
        }
    }
}
```

In real applications, you should not automatically ignore `close()` errors. How to handle them depends on the resource: you must log them, add diagnostic details, or let the exception propagate. **`AutoCloseable` does not require every implementation to have an idempotent `close()`**, so you should not call close multiple times based solely on the interface name. `RecordingChannel` in the example *deliberately* made `close()` idempotent to make verification easy to follow.

### 7.1. What If Wiring Fails Mid-Way?

Suppose the composition root creates a connection successfully, but when creating the next service, the constructor throws an error. If the already-allocated resource sits outside any cleanup block, it may be left behind. You must ensure **already-created parts are cleaned up even when the graph is not finished assembling**.

A common pattern is to hold newly created resources inside a `try` region during configuration, only transferring ownership to the completed graph once assembly succeeds. If the code must catch errors and close manually, preserve the original exception and attach cleanup errors as suppressed information instead of masking the cause. With multiple interdependent resources, a resource that depends on another typically needs to be closed before the resource it uses.

In the runnable example in section 5, `OwnedGraph.open(...)` only creates an in-memory adapter with a simple constructor; it does not yet illustrate failure handling when opening multiple real resources. That is the part you will need to extend when adding DB, file, or network resources.

## 8. Important Boundaries When Resources Are Shared

### 8.1. Sharing an Adapter Does Not Mean Sharing Closing Authority

A `DataSource` or HTTP client created at application scope can be passed into multiple components. Consumers should call business operations per the contract; the component owning application scope is responsible for shutting it down when no consumers need it anymore.

Conversely, a `Connection` or transaction tied to a task usually has a shorter lifecycle. If a component borrows a connection managed by the caller, it should not close that connection while the caller still needs it for other steps in the same transaction. If the component **opens** a connection itself via `DataSource.getConnection()`, it must follow the transaction management layer's contract and close/return the connection at the proper point. Ownership responsibility must consider **the actual instance and transaction context**, rather than being inferred from the `Connection` type alone.

### 8.2. Singleton Does Not Automatically Guarantee Thread Safety

A resource shared across multiple requests can be accessed concurrently. When choosing application scope, you must check whether the implementation is thread-safe, which state is mutable, and which operations must be atomic. `RecordingChannel` uses an `ArrayList` and a plain boolean field for sequential illustration; **it is not safe for multiple threads sending/closing concurrently**.

Closing a resource concurrently with in-flight calls also requires an explicit policy: rejecting new calls, waiting for running tasks to finish, timing out, or controlled cancellation. Simply putting everything into a singleton does not solve this problem.

### 8.3. Long-Lived Objects Should Not Hold Short-Lived Resources

For example, a singleton service holds a request-scoped connection in a field:

```java
final class IncorrectLongLivedService {
    private final RequestConnection connection;

    IncorrectLongLivedService(RequestConnection connection) {
        this.connection = connection;
    }
}
```

`RequestConnection` is an illustrative type. If the connection instance ends with the first request while the service continues living long-term, subsequent requests will encounter a closed resource or the wrong context. Depending on the architecture, you can pass the connection per operation or provide a factory/provider that resolves the right scope. **A provider does not eliminate closing responsibility**: you still must know who owns the created object and when it is released.

### 8.4. Do Not Close Resources You Neither Created Nor Received Ownership Of

Reading from `System.in` or writing to `System.out` is a familiar example: library code should not close these global streams after one operation because other parts of the application still use them. Similarly, a method receiving an `InputStream` passed by the caller must state clearly whether it only reads or also takes closing responsibility. Without a promise of transfer, assuming "the consumer borrows" is generally safer and easier to coordinate.

### 8.5. Interfaces Cannot Express Every Ownership Rule

`void send(...)`, `AutoCloseable`, or `Supplier<Connection>` do not by themselves state who is responsible for each instance. For instance, a factory returning a new resource may transfer closing responsibility to the caller, whereas a provider lending from a pool may require the caller to "return to the pool" via a wrapper's `close()`. You must read and document the contract clearly. Where helpful in code, method names like `openOwnedSession()`, Javadoc documentation, or wrapper types like `OwnedSession` communicate lifecycle much better than ambiguous names like `getSession()`.

## 9. What Does a DI Container Help With and What Remains Undecided?

A DI container can instantiate objects, apply scopes such as singleton/request/prototype, and execute initialization and destruction callbacks when the container manages the lifecycle. However:

- An instance **managed by the container** typically follows that container's lifecycle hooks and scopes.
- An instance **supplied externally** to the container or created manually by application code may have different cleanup rules depending on the API and configuration; you cannot assume the container will close every visible object.
- If a service creates a resource itself inside a method, the container usually has no knowledge of it to manage that temporary resource; the method must still ensure cleanup.
- The container does not automatically know thread safety, immutability, transaction termination policies, or whether a consumer is still using a resource when the owner closes it.

Therefore, learning **manual DI** first helps make the ownership contract visible: who provides, who borrows, who has closing authority, and where the scope ends. When using a framework, you translate those decisions into appropriate configuration and lifecycle hooks, rather than expecting annotations to solve everything automatically.

## 10. Ownership Review Checklist Before Writing or Modifying Code

1. **List the resources that genuinely require cleanup.** Connections, streams, sockets, thread pools, subscriptions, or clients with `close()/shutdown()`.
2. **Identify the creation site and transfer contract.** Is the resource created by `main`, a factory, a pool, a container, or a method? Is the recipient borrowing or owning?
3. **Map out consumers sharing the instance.** Look for the risk of one consumer closing and breaking the rest of the graph.
4. **Match scopes.** The owner must live long enough for consumers to use the resource, without holding the resource longer than needed.
5. **Separate business APIs from closing APIs where appropriate.** Consumers use a narrow interface; the owner retains the `AutoCloseable` handle for cleanup.
6. **Define termination points and failure paths.** Use `try-with-resources`, shutdown hooks, or container lifecycles as appropriate; handle partial assembly failures.
7. **Verify in plain Java.** Use fakes that record `close()`, test two consumers sharing, test mid-flow errors, and test use-after-close.
8. **Verify integration and concurrency.** Real adapters may have timeouts, connection pooling, retries, and non-instantaneous close commands; verify these guarantees in an appropriate environment.

### Case Study Exercise

An application has an `EmailClient` implementing `AutoCloseable`, created once at the composition root and passed into `InvoiceService` and `ReminderService`. After sending the first invoice, `InvoiceService` calls `client.close()` to "prevent resource leaks." Users subsequently stop receiving payment reminder emails.

Answer for yourself:

1. **Who is the appropriate owner** of `EmailClient` in this design? Why should `InvoiceService` not close it?
2. If `EmailClient` has both `send(...)` and `close()`, how would you split the contract so consumers only see which capability?
3. If the system changes to create a **separate client per job**, at which boundary should the composition root place creation and closing?
4. Which events must a plain Java test record to catch the "first consumer closes early" bug?
5. When the service is shared across multiple requests, what condition must be verified before sharing the client?

One solution is to provide an `EmailSender` with only the send method to both services; the composition root keeps the real `EmailClient` and closes it exactly once when application scope ends. If the client is created per job, the job scope becomes the owner and uses `try-with-resources` within the job's boundary. A test double tracks the sequence of `send`/`close` and asserts that the second consumer can still send before final cleanup. With multiple concurrent requests, you must verify thread safety and the shutdown policy of the real client.

**Key takeaway:** **Being injected with a dependency for use does not automatically grant ownership of that dependency.** Constructor injection declares *what is needed*, the composition root decides *how to create and wire*, and the ownership contract defines *who has the right to close and when*. Keeping these responsibilities clear ensures safe lifecycle management from plain Java through DI-container applications.

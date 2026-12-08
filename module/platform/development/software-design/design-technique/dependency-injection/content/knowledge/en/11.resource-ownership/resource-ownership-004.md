# AutoCloseable and Organizing Resource Closing in Java

In the **Resource Ownership** chapter of the **Dependency Injection** module, constructor injection lets an object receive dependencies from outside, while the composition root is responsible for choosing and wiring them. Yet **receiving a reference** does not mean the receiving object **owns the underlying resource**. Especially when a dependency opens files, holds sockets, manages database connections, or runs a thread pool, the system needs a clear rule on **who has the right to close it and when**.

**Dependency Injection (DI)** and **Inversion of Control (IoC)** separate *using* dependencies from *creating and wiring* them. For this separation to operate safely, *lifecycle management* and *resource ownership* must also be made explicit. Java provides the `AutoCloseable` contract and `try-with-resources` syntax to express deterministic resource termination. These mechanisms work in **plain Java**, before scaling up to a DI container.

After this lesson, you will be able to:

- Distinguish the **owner** from the **borrower** of a dependency.
- Explain the `AutoCloseable` contract, how it differs from `Closeable`, and why garbage collection does not replace `close()`.
- Use `try-with-resources` properly when one or multiple resources participate, including when errors occur.
- Understand reverse closing order and the **suppressed exceptions** mechanism when both the block body and `close()` fail.
- Design a composition root to create, pass, and clean up resources, and handle partial initialization failures.
- Test **constructor injection** and cleanup in plain Java, and relate them to DI container scopes and lifecycles.

## 1. An Injected Object Does Not Automatically Become a Consumer-Owned Resource

Suppose an order confirmation application has this service:

```java
interface BookingRepository {
    void save(String bookingId);
}

interface ConfirmationSender {
    void send(String bookingId);
}

final class BookingService {
    private final BookingRepository repository;
    private final ConfirmationSender sender;

    BookingService(BookingRepository repository, ConfirmationSender sender) {
        this.repository = java.util.Objects.requireNonNull(repository);
        this.sender = java.util.Objects.requireNonNull(sender);
    }

    void confirm(String bookingId) {
        repository.save(bookingId);
        sender.send(bookingId);
    }
}
```

`BookingService` **uses** the repository and sender. It does not know whether they are in-memory, JDBC, or HTTP adapters. If the underlying repository uses a connection pool and the sender uses an HTTP client, `BookingService` likewise does not know how to initialize or stop those resources. This is the desired boundary.

A design mistake is changing the service to:

```java
// Illustration of an unsuitable design:
final class BadBookingService implements AutoCloseable {
    private final ManagedRepository repository;

    BadBookingService(ManagedRepository repository) {
        this.repository = repository;
    }

    @Override
    public void close() {
        repository.close(); // Are you sure the service is the owner?
    }
}
```

If two services are injected with **the same** shared repository, closing the first service can close the repository that the second service still needs. The result is a **use-after-close** bug. The code above is only valid if the design contract **explicitly transfers ownership** of the repository to the service and guarantees nobody else uses it afterward.

In many applications, a useful division of roles is:

| Component | Role | Typical Responsibility |
| --- | --- | --- |
| **Composition root / application host** | Creates and wires long-lived objects | Knows which resources the application owns; coordinates closing on application stop |
| **Application service** | Uses injected ports | Executes business logic; does not close resources provided for sharing on its own |
| **Repository / gateway adapter** | Hides I/O mechanisms | Opens and closes per-operation resources if the adapter owns them |
| **Request / job handler** | Creates and passes data for a single execution | Cleans up resources belonging exclusively to that request/job |
| **DI container** | May create and manage the object graph per configuration | Executes lifecycle callbacks for instances under its management |

**Core rule:** A component may be injected with an `AutoCloseable` object merely to **borrow it for use**. Having a `close()` method on the object's type does not mean every caller is allowed to invoke it.

## 2. What Contract Is `AutoCloseable`?

In Java, `java.lang.AutoCloseable` has one method:

```java
public interface AutoCloseable {
    void close() throws Exception;
}
```

An object implementing `AutoCloseable` can be used in the resource declaration header of `try-with-resources`. When exiting the block, Java invokes `close()` in a structured manner, including when the block body throws an exception.

`java.io.Closeable` **extends** `AutoCloseable` and declares `close() throws IOException`. These two contracts are related, yet not identical:

| Aspect | `AutoCloseable` | `Closeable` |
| --- | --- | --- |
| Package | `java.lang` | `java.io` |
| Method | `void close() throws Exception` | `void close() throws IOException` |
| Typical purpose | Any object with an explicit termination step | I/O streams and resources with I/O-style closing semantics |
| Repeated closing | Not guaranteed idempotent by the general interface | The `Closeable` contract specifies that closing an already-closed object has no effect |
| Used with `try-with-resources` | Yes | Yes |

An implementation may **narrow checked exceptions** or omit `throws`:

```java
final class SessionHandle implements AutoCloseable {
    private boolean closed;

    @Override
    public void close() {
        closed = true; // No need to declare throws Exception.
    }
}
```

If a resource variable is declared with the static type `AutoCloseable`, the compiler still has to account for `close()` possibly throwing `Exception`. Using a concrete type whose `close()` does not declare checked exceptions can make the usage API cleaner.

### Does `close()` Always Free Memory?

No. `close()` usually means **ending resource usage according to the object's contract**, such as flushing/closing a stream, returning a borrowed connection to a pool, disconnecting a subscription, or stopping a client. It does not directly "delete the object from the heap."

The garbage collector manages the memory of unreachable objects; it **does not guarantee** when sockets, file descriptors, or thread pools are closed. An already-`close()`d object may still have references in the application; an unreachable object is likewise no excuse for omitting intentional cleanup.

**Do not assume `close()` can always be called multiple times.** Some implementations are designed to be idempotent, yet `AutoCloseable` does not force every implementation to be so. Ownership must therefore be explicit to prevent two owners from closing the same resource.

## 3. Try-with-resources: Closing at the Exact Usage Boundary

Before `try-with-resources`, code used `finally` to close resources manually; that approach easily became verbose and risked losing the original error if `close()` also failed.

With `try-with-resources`:

```java
import java.io.BufferedReader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Path path = Path.of("settings.txt");
try (BufferedReader reader = Files.newBufferedReader(
        path, StandardCharsets.UTF_8)) {
    String firstLine = reader.readLine();
    System.out.println(firstLine);
}
// Java automatically calls reader.close() upon leaving the block.
```

Points to remember:

1. The expression in the resource declaration must create or reference a compatible `AutoCloseable` type.
2. `close()` is called when exiting the block **normally**, via `return`, or via an exception.
3. Multiple resources are closed in the **reverse order** of their declaration.
4. If the second resource fails to open, the already-opened first resource is still closed.
5. Do not wrap a **borrowed** dependency whose lifetime outlives the current call in `try-with-resources`.

Closing order example:

```java
final class NamedResource implements AutoCloseable {
    private final String name;

    NamedResource(String name) {
        this.name = name;
        System.out.println("open " + name);
    }

    @Override
    public void close() {
        System.out.println("close " + name);
    }
}

try (NamedResource first = new NamedResource("first");
     NamedResource second = new NamedResource("second")) {
    System.out.println("work");
}
```

Output:

```text
open first
open second
work
close second
close first
```

This is especially useful when **the second component uses the first component**: close the consumer first, then close its dependency.

### Since Java 9: Using an Already-Declared Variable

If a resource is a `final` or *effectively final* local variable or parameter, you can write:

```java
NamedResource resource = new NamedResource("owned");
try (resource) {
    System.out.println("work");
}
// resource is still a valid reference variable here,
// but close() has been called on the object.
```

Important characteristic: upon exiting the block, Java **does not set `resource` to null**. Code can still hold a reference to the closed resource; operations requiring an open state must not continue using it.

## 4. When Both the Block Body and `close()` Fail: Suppressed Exceptions

Suppose a file-writing operation throws an error, and then closing the file also throws an error. Which error should surface?

In `try-with-resources`, the exception from the **block body** is the **primary exception**; the error raised during closing is added to the list of **suppressed exceptions**, so the root cause is not hidden.

```java
try (AutoCloseable resource = () -> {
    throw new IllegalStateException("close failed");
}) {
    throw new IllegalArgumentException("business failed");
} catch (Exception error) {
    System.out.println(error.getMessage());
    for (Throwable suppressed : error.getSuppressed()) {
        System.out.println("Suppressed: " + suppressed.getMessage());
    }
}
```

Expected output:

```text
business failed
Suppressed: close failed
```

If **the block body succeeds** but multiple resources fail to close, the exception from the resource closed first becomes the primary exception; later close errors are suppressed. With `try (A a = ...; B b = ...)`, `b.close()` runs before `a.close()`.

In logging/monitoring, preserve `getSuppressed()` information, especially when diagnosing shutdown errors or transaction release failures. **Do not** write `finally { resource.close(); }` casually if an exception from `close()` could mask an exception from the primary work.

## 5. Owning vs. Borrowing Resources: Conventions to Express in Design

Distinguish three operations:

- **Create and own:** Code calls a constructor/factory to acquire a resource and commits to closing it when its defined lifecycle ends.
- **Borrow for use:** Code receives a resource from outside to invoke behavior; it does not automatically get to close the resource.
- **Transfer ownership:** A factory or API explicitly states the caller becomes the owner and must close the resource; after transfer, the provider must not continue managing closing as an owner.

Example of borrowing:

```java
final class TextExportService {
    // Writer is only borrowed for a single call.
    void export(java.io.Writer writer, String report) throws java.io.IOException {
        writer.write(report);
        // Do not close writer because the caller remains the owner.
    }
}

// Caller owns the file writer:
try (java.io.Writer file = java.nio.file.Files.newBufferedWriter(
        java.nio.file.Path.of("report.txt"))) {
    new TextExportService().export(file, "Monthly report");
}
```

Example of a factory transferring ownership:

```java
interface SessionFactory {
    // Each open() returns a session that the caller must close.
    WorkSession open();
}

interface WorkSession extends AutoCloseable {
    void run(String taskId);
    @Override void close();
}

final class TaskRunner {
    private final SessionFactory sessions;

    TaskRunner(SessionFactory sessions) {
        this.sessions = sessions;
    }

    void run(String taskId) {
        try (WorkSession session = sessions.open()) {
            session.run(taskId);
        }
    }
}
```

`TaskRunner` **borrows** the long-lived `SessionFactory` injected via its constructor, yet **owns** the `WorkSession` provided by `open()` for each task according to the contract. The `AutoCloseable` type alone does not state who owns it; the API/factory documentation must specify closing authority. Do not inject a short-lived session into a singleton service and store it in a field.

## 6. Complete Example: Composition Root Owns, Service Borrows

The following example uses **Java 17 or higher**, with no external libraries or DI container. `BookingService` is constructor-injected with two ports. `ApplicationGraph` creates and owns two adapters; when the graph closes, the adapters are closed in the reverse order of declaration.

Put all the code into `ResourceOwnershipDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public class ResourceOwnershipDemo {
    interface BookingRepository {
        void save(String bookingId);
    }

    interface ConfirmationSender {
        void send(String bookingId);
    }

    // Adapter simulating a resource owned by ApplicationGraph.
    static final class ManagedRepository
            implements BookingRepository, AutoCloseable {
        private final List<String> saved = new ArrayList<>();
        private boolean closed;

        @Override
        public void save(String bookingId) {
            if (closed) {
                throw new IllegalStateException("Repository is closed");
            }
            saved.add(bookingId);
        }

        List<String> snapshot() {
            return List.copyOf(saved);
        }

        boolean isClosed() {
            return closed;
        }

        @Override
        public void close() {
            if (!closed) {
                closed = true;
                System.out.println("close repository");
            }
        }
    }

    static final class ManagedSender
            implements ConfirmationSender, AutoCloseable {
        private boolean closed;

        @Override
        public void send(String bookingId) {
            if (closed) {
                throw new IllegalStateException("Sender is closed");
            }
            System.out.println("confirmed " + bookingId);
        }

        boolean isClosed() {
            return closed;
        }

        @Override
        public void close() {
            if (!closed) {
                closed = true;
                System.out.println("close sender");
            }
        }
    }

    static final class BookingService {
        private final BookingRepository repository;
        private final ConfirmationSender sender;

        BookingService(
                BookingRepository repository, ConfirmationSender sender) {
            this.repository =
                    Objects.requireNonNull(repository, "repository");
            this.sender = Objects.requireNonNull(sender, "sender");
        }

        void confirm(String bookingId) {
            if (bookingId == null || bookingId.isBlank()) {
                throw new IllegalArgumentException("Invalid booking ID");
            }
            repository.save(bookingId);
            sender.send(bookingId);
        }
    }

    // Owner of application-scoped resources.
    static final class ApplicationGraph implements AutoCloseable {
        final ManagedRepository repository;
        final ManagedSender sender;
        final BookingService service;

        private ApplicationGraph(
                ManagedRepository repository, ManagedSender sender) {
            this.repository = repository;
            this.sender = sender;
            this.service = new BookingService(repository, sender);
        }

        static ApplicationGraph open() {
            ManagedRepository repository = new ManagedRepository();
            ManagedSender sender = null;
            try {
                sender = new ManagedSender();
                return new ApplicationGraph(repository, sender);
            } catch (RuntimeException | Error startupFailure) {
                // If graph initialization fails partially,
                // already-created resources must be cleaned up.
                if (sender != null) {
                    try {
                        sender.close();
                    } catch (RuntimeException cleanupFailure) {
                        startupFailure.addSuppressed(cleanupFailure);
                    }
                }
                try {
                    repository.close();
                } catch (RuntimeException cleanupFailure) {
                    startupFailure.addSuppressed(cleanupFailure);
                }
                throw startupFailure;
            }
        }

        @Override
        public void close() {
            // Reverse close order: sender first, repository second.
            // Declaring resources via aliases does not create new objects.
            try (ManagedRepository ownedRepository = repository;
                 ManagedSender ownedSender = sender) {
                // No body needed: the goal is to close both adapters.
            }
        }
    }

    public static void main(String[] args) {
        ApplicationGraph graph = ApplicationGraph.open();
        try (graph) {
            graph.service.confirm("B-01");
            if (!graph.repository.snapshot().equals(List.of("B-01"))) {
                throw new AssertionError("Booking was not persisted");
            }
        }

        if (!graph.repository.isClosed() || !graph.sender.isClosed()) {
            throw new AssertionError("Graph did not close resources");
        }
        System.out.println("PASS: graph closed");

        // Business logic testing in plain Java with test doubles.
        List<String> saved = new ArrayList<>();
        List<String> sent = new ArrayList<>();
        BookingService testService = new BookingService(
                saved::add, sent::add);
        testService.confirm("B-TEST");

        if (!saved.equals(List.of("B-TEST"))
                || !sent.equals(List.of("B-TEST"))) {
            throw new AssertionError("Pure Java test failed");
        }
        System.out.println("PASS: pure Java test");
    }
}
```

Compile and run:

```bash
javac ResourceOwnershipDemo.java
java ResourceOwnershipDemo
```

Expected output:

```text
confirmed B-01
close sender
close repository
PASS: graph closed
PASS: pure Java test
```

Key boundaries in the example:

1. **`BookingService` uses, does not own:** It receives interfaces through its constructor, has no `close()` method, and does not know what resources the concrete adapters hold.
2. **`ApplicationGraph` creates and owns:** It holds references to both resources, passes them to the service, and closes them when application scope ends.
3. **Intentional shutdown order:** The sender is closed before the repository. If a consumer truly still needs a dependency during resource cleanup, the graph must arrange for **the consumer to stop before its dependency**.
4. **Mid-initialization failures are accounted for:** If creating the rest of the graph fails after creating the repository, `open()` attempts to close already-created resources and preserves the initialization error as the primary failure.
5. **Plain Java testing:** Each port is replaced with a method reference, without needing I/O, a container, or a framework.

Both sample adapters deliberately design repeated `close()` calls to have no further effect so they are easy to observe. This is an **implementation decision**, not a general guarantee for every `AutoCloseable`. Additionally, the `ArrayList` and `closed` flag are unsynchronized; the example runs sequentially. For a multithreaded server, you must define clear rules preventing service calls during shutdown and ensure thread safety for real adapters.

## 7. Organizing Cleanup on Partial Initialization Failure

Another risk is creating multiple resources sequentially:

```java
Repository repository = openRepository();
Gateway gateway = openGateway(); // What if an error occurs here?
Service service = new Service(repository, gateway);
```

If `openGateway()` fails after `openRepository()` succeeds, there is no complete graph yet on which to call `graph.close()`. The already-opened repository must be cleaned up at **the point managing initialization**.

We can apply either of two approaches:

- **Temporary ownership block:** During initialization, any resource created successfully remains under the bootstrap's cleanup responsibility. Once the graph is complete and ownership transfers to the graph, bootstrap must no longer close those resources immediately.
- **Error-path cleanup structure:** Use `try/catch` to close already-created resources in reverse order, then rethrow the original error. If closing also fails, record it as suppressed instead of hiding the initialization failure.

The `ApplicationGraph.open()` example above uses the second approach. In complex systems, you can create an object managing a collection of resources (*resource owner / close stack*) or use a DI container's lifecycle mechanism. Whichever approach you choose, the contract must clarify **when ownership transfers** and ensure two owners never both close a resource.

`try-with-resources` also automatically cleans up **previously succeeded resources** when initializing a subsequent resource fails:

```java
try (NamedResource first = new NamedResource("first");
     NamedResource second = openSecondResourceThatMayFail()) {
    use(first, second);
}
// If openSecondResourceThatMayFail() throws an exception,
// first is still closed via the try-with-resources mechanism.
```

This is an illustrative snippet with hypothetical methods `openSecondResourceThatMayFail` and `use`; the main point is the cleanup mechanism, not a complete program. **Do not** wrap all long-lived resources in a `try-with-resources` if they must stay alive after exiting the bootstrap block.

## 8. Each Resource Kind Has Its Own Ownership Convention

`AutoCloseable` is a language mechanism, yet how "closing" works in practice depends on the resource contract:

| Resource | Typical Owner | Lifecycle and Termination Action | Common Pitfall |
| --- | --- | --- | --- |
| `Files.newBufferedReader` / `newBufferedWriter` | Code opening the file for a task | `try-with-resources`, closed when reading/writing finishes | Returning `Reader` to caller while closing it before the caller uses it |
| JDBC `Connection` obtained from a pool | Adapter/transaction boundary borrowing the connection | `try-with-resources` and `close()` per pool contract, usually **returning to pool** | Holding a connection in a singleton or sharing one connection across requests |
| Connection pool / concrete `DataSource` | Application host or container | Stopped when the whole application stops; closing API depends on implementation | Assuming **every** `javax.sql.DataSource` implements `AutoCloseable` |
| HTTP client | Composition root or client factory | Usually reused per app; cleanup depends on specific API/JDK | Creating/stopping a client per request unnecessarily, or assuming every JDK version has `close()` |
| Executor / scheduler | Host, worker bootstrap | Stop accepting new work, `shutdown()`, await or cancel tasks per policy | Not awaiting task completion, closing dependencies before tasks stop |
| Message consumer/subscription | Worker bootstrap or listener owner | Stop polling, handle ack/retry, close subscription/client | Stopping while messages are still processing without a recovery strategy |
| `Writer` passed by the caller | Caller if the contract specifies so | Callee only writes; caller decides `flush/close` | Callee closes a stream the caller is still using |

In particular, a `DataSource` is only a **connection-providing contract**; the standard `javax.sql.DataSource` interface does not declare `close()`. A concrete pool implementation may provide its own closing API. Likewise, on **Java 17**, `ExecutorService` uses `shutdown()` / `awaitTermination()`; do not assume you can write `try (ExecutorService executor = ...)` as with `AutoCloseable` APIs in newer JDK versions.

## 9. Scope Determines **When** Ownership Ends

Passing a resource into a constructor does not define which scope it belongs to. The same service class can be wired with dependencies that live per application, per request, or per job.

| Scope | How Is the Instance Typically Reused? | When Does the Owner Close It? |
| --- | --- | --- |
| **Application / container** | One or a few instances managed by the graph/container, used across many tasks | When the host stops, after no work still needs it |
| **Request** | Each request has its own unit of work/context | When the request finishes, including on error; watch out for async work if the request has not actually ended |
| **Job / task** | Each job has its own processing session and state | When the job succeeds, fails, or is canceled per policy |
| **Transient / prototype** | Created upon request | Cannot infer the owner from the scope name alone; requires an explicit contract |
| **Session** | Held across multiple requests belonging to a session | When the session ends/expires; account for multiple concurrent requests |

A **scope mismatch** occurs when a long-lived consumer directly holds a shorter-lived dependency. For instance, a singleton service holds a `Connection` or `RequestContext` created specifically for the first request. After the request ends, the connection may have been closed while the context holds old user data; the next request will read stale data or use a closed resource.

Possible solutions include:

- Passing request/job data via **method parameters** if it is data rather than a long-lived service.
- Creating the service at request/job scope if the service truly holds per-request/job state.
- Injecting a **factory/provider** via constructor to acquire a short-lived resource when needed and close it within the operation's scope.
- Using the container's scoped proxy when it matches framework semantics, while understanding how it resolves instances by context.

A container can invoke termination callbacks on managed beans, yet a resource **instantiated manually with `new` outside the container** by business code does not automatically become container-owned. You must register/wire it and establish the owner properly per the framework.

### Singleton Does Not Equal Thread-Safe

If a repository lives at application scope, multiple requests may share it. A `final` field keeps the reference stable, yet **does not** make the referenced object immutable or thread-safe. At the same time, shutdown can also run concurrently with requests:

```text
Request A: currently using repository...
Shutdown: calls repository.close()
Request A: continues using repository -> use-after-close error
```

Therefore, the shutdown procedure usually needs to **stop accepting new work**, wait for running tasks to complete or cancel them per policy, and only then close the dependencies they use. These decisions exist even when using a DI container.

## 10. Stop and Close Order of an Object Graph

If `OrderService` needs `Repository`, and the repository needs a client/pool, creation order typically proceeds from dependency to consumer, whereas termination order typically proceeds from consumer back to dependency.

```mermaid
flowchart TD
    Host["Host / composition root"]
    Controller["HTTP handler / worker"]
    Service["Application service"]
    Repository["Repository adapter"]
    Pool["Connection pool / client"]
    Host --> Controller
    Controller --> Service
    Service --> Repository
    Repository --> Pool
```

When stopping:

1. **Stop accepting new requests/jobs** at entry points.
2. **Wait for or cancel** tasks still processing per policy, avoiding resource use after closing.
3. **Stop active components** such as schedulers, consumers, and listeners.
4. **Close adapters and resources** according to dependency relationships, so nobody still needs a closed resource.
5. **Record close errors** and continue cleaning up independent resources when possible; avoid letting one failure hide the entire shutdown process.

A complex object graph may have a dependency shared across multiple consumers. If two consumers both close the same pool, we create a **double-close**. There should be **one clear owner for a shared resource**, and consumers merely borrow it. A close stack or container configuration can organize closing resources it genuinely owns.

**Do not assume** that every DI container automatically picks the right shutdown order, closes arbitrary resources, or handles every async task. Read the lifecycle contract of the container/framework in use and test your own application's stopping behavior.

## 11. Common Mistakes and How to Test Them

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Consumer closes an injected dependency that is still shared | Other components call into a closed resource | Separate owner from borrower; only owner coordinates `close()` |
| Forgetting to close a resource when an operation throws | File handle/connection/socket leak | Place `try-with-resources` at the scope where code owns the resource |
| Closing a resource in `finally` and losing the primary error | Hard to identify the root cause of failure | Use `try-with-resources` and inspect suppressed exceptions |
| Only cleaning up after the whole graph is built successfully | Resource leak when initialization fails mid-way | Close already-created resources, keeping the startup error as primary |
| Calling `close()` twice assuming every implementation is idempotent | May cause errors or side effects | Establish one owner; only assume idempotence if the concrete contract guarantees it |
| Holding a request-scoped connection in a singleton service | Use-after-close errors, state leaks across requests | Hold the pool long-term, acquire a connection per operation/transaction |
| Closing the pool before stopping schedulers/HTTP handlers | In-flight tasks fail mid-execution | Stop entry points, handle in-flight work, then close resources |
| Relying on GC to close JDBC/files/clients | No deterministic cleanup timing | Close proactively according to lifecycle |
| Seeing `AutoCloseable` and putting it in `try` everywhere | May mistakenly close a merely borrowed resource | Check API/ownership contract before closing |

## 12. Hands-on Exercises and Self-Check Questions

### Exercise 1 — Distinguish User and Owner

In `ResourceOwnershipDemo.java`, list each place where `ManagedRepository`, `ManagedSender`, and `BookingService` are created. Point out which class is allowed to call `close()` on the two adapters. Why does `BookingService` not need to implement `AutoCloseable`?

### Exercise 2 — Testing Close on Exception

Add a method to `BookingService` that can throw `IllegalArgumentException` on an invalid booking ID. Call it inside `try (graph)` and catch the exception **outside the block**, verifying that both the repository and sender have `isClosed() == true`.

### Exercise 3 — Suppressed Exceptions

Create two `AutoCloseable` resources: the first throws an error in `close()`, and the second also throws an error in `close()`. Check the closing order, primary exception, and `getSuppressed()` when:

- The block body succeeds.
- The block body throws an exception before closing.

Explain why a simple `finally { close(); }` line can mask an error in the block body.

### Exercise 4 — Mid-Initialization Failure

Suppose `new ManagedSender()` is replaced by a factory that can throw an exception. Simulate a failure at this step and verify that the already-opened repository is closed. If closing the repository also fails, keep the sender creation error as the primary error and attach the cleanup error via `addSuppressed`.

### Exercise 5 — Designing Ownership for Web/Worker

A web application has a shared connection pool, a repository adapter, a `BookingService` reused across many requests, and a `Connection` borrowed per request. Draw the graph, labeling scope, creator, borrower, and closer. Then convert it into a queue-processing worker, identifying when transactions close, when the consumer stops, and when the pool closes.

### Self-Check Questions

- How does `AutoCloseable` differ from `Closeable` in checked exception and repeated-closing contracts?
- Why does a constructor-injected object not automatically become a consumer-owned resource?
- When `try-with-resources` declares two resources, which resource is closed first?
- If both the block body and `close()` throw exceptions, where is the close error found?
- Why can an already-`close()`d object still remain on the heap?
- When using a DI container, whose responsibility does it remain to define **ownership, scope, shutdown order, and thread safety**?

**AutoCloseable** helps express structured resource termination; **try-with-resources** helps invoke that termination even when errors occur. Yet the quality of resource organization depends first and foremost on the **own-vs.-borrow** boundary, compatible scopes, and shutdown order. When application services only use constructor-injected ports, the composition root manages the resources it creates, and short-lived resources are closed at their exact usage boundaries, you can verify the design in **plain Java** before moving to a DI container's lifecycle mechanisms.

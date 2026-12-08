# Resource Leaks When Factories or Providers Create Unmanaged Instances

In **Dependency Injection (DI)**, a class can receive a collaborator directly via its constructor, or receive a **factory/provider** to create collaborators when needed. The second approach is useful when each operation needs its own connection, session, stream, or stateful object. However, it easily leads to bugs if the author focuses only on **who creates the instance** while overlooking **who is responsible for closing that instance**.

Suppose a service is injected with `SessionFactory`, and calls `factory.open()` every time it stores a document. The factory is wired properly under DI, yet the result of `open()` may be a **new resource outside the container's automatic management**. If each session requires `close()` and the consumer omits it, the system can exhaust connection pools or hold sockets or file handles too long, even when each business operation appears to succeed.

This lesson belongs to the **Resource Ownership** chapter of the **Dependency Injection** module. The goal is to establish ownership boundaries when using factories/providers, practice `try-with-resources` in plain Java 17, understand lifecycles at the composition root, and analyze failure paths before moving to a DI container.

## 1. Properly Wired Dependencies Can Still Leak Resources

Consider the following service, with the two interfaces defined in full in the hands-on section:

~~~java
final class DocumentService {
    private final SessionFactory factory;

    DocumentService(SessionFactory factory) {
        this.factory = java.util.Objects.requireNonNull(factory);
    }

    void store(String content) {
        StorageSession session = factory.open();
        session.save(content);
        // Forgot session.close().
    }
}
~~~

`DocumentService` neither picks the session type nor instantiates a concrete adapter itself. This is **valid constructor injection**. Yet every call to `store()` may create a new session that is never released.

The impact depends on the resource type:

| Resource Provided by Factory | If Cleanup Is Not Completed | Symptom |
| --- | --- | --- |
| Connection/session borrowed from a pool | Connection is not returned to the pool on time | Pool exhaustion, waiting requests, or timeouts |
| File or network stream | File descriptors/sockets remain held | Rising handle counts; failures opening new resources |
| Direct buffer/native handle | Off-heap resources retained longer than needed | Memory and native resource pressure |
| Subscription/listener | Callback remains registered after task ends | Listener accumulation, duplicate processing, retained references |
| Temporary file | File is not deleted per policy | Growing storage usage |

**A resource leak is not necessarily a heap leak.** An object with no remaining Java references may still have held a handle requiring release under a specific protocol. The garbage collector is no substitute for deterministic resource-closing schedules; many pools only reclaim a connection when the caller invokes `close()`.

Conversely, not every product of a factory needs closing. If a factory only creates an immutable record or a computation object holding no resources, using `AutoCloseable` may be unnecessary. Analyze **the actual contract of the product**, rather than applying rules mechanically.

## 2. Who Creates, Who Uses, Who Owns?

Three roles must be kept distinct:

1. **Creator:** where a constructor/factory is called to instantiate an object.
2. **Consumer:** where that object's methods are used.
3. **Owner:** where responsibility lies for ensuring the object's lifecycle ends at the right time, including when exceptions occur.

An object may be **supplied externally while ownership is transferred to the consumer**; or the consumer may only **borrow** an object owned by the composition root.

| Case | Party Usually Responsible for Closing | Why |
| --- | --- | --- |
| Consumer calls `factory.open()`, contract returns a new **caller-owned** session | Consumer, after each operation | Caller receives a new resource and must release it |
| Composition root creates a connection pool and injects it into multiple services | Composition root/lifecycle manager | Pool is shared across the application's lifetime |
| Caller opens an `OutputStream` and passes it to a writing method | Caller, unless ownership is transferred | Method only borrows the stream |
| Factory constructs a facade owning internal clients | Facade or component receiving ownership transfer | Client lifecycle is tied to the facade |
| Provider retrieves a bean living in a container-managed scope | Depends on the framework's lifecycle contract | Container may take responsibility per concrete registration |

**Important rule:** do not infer closing responsibility from where `new` appears, the name `Provider`, or the presence of DI annotations. You need an **explicit ownership contract**.

In a large codebase, document directly in Javadoc or the API whether a method returns a **new instance owned by the caller**, a **borrowed reference not to be closed**, or a **container-managed object**. If callers have to guess, both leaks and accidental closes become likely.

## 3. Why Managing the Factory Does Not Mean Managing Its Products

A minimal API:

~~~java
interface StorageSession extends AutoCloseable {
    void save(String content);

    @Override
    void close();
}

@FunctionalInterface
interface SessionFactory {
    // Contract example: each open returns a new session, owned by caller.
    StorageSession open();
}
~~~

The composition root can create a shared `SessionFactory` and inject it into multiple services. Yet each `StorageSession` created by `open()` has its **own lifecycle**. If the session lies outside the DI container's registration/creation system, the container may not even know it exists.

~~~mermaid
flowchart TD
    Root["Composition root / DI container"] -->|"creates, injects"| Factory["Shared SessionFactory"]
    Root -->|"injects factory"| Service["DocumentService"]
    Service -->|"open call 1"| A["StorageSession A"]
    Service -->|"open call 2"| B["StorageSession B"]
    Service -->|"closes when A finishes"| A
    Service -->|"closes when B finishes"| B
~~~

This is the difference between **factory lifetime** and **product lifetime**:

- The factory may live for the entire application because it holds configuration or a connection pool.
- The session may live only for one operation, request, or transaction.
- A service injected with a factory does not thereby become owner of the **shared pool**, even though it may own the **newly received session**.

The same holds for `Supplier<T>`, `Provider<T>`, and `Factory<T>`. A provider might create fresh instances, use a cache, return a request-scoped bean, or supply a container-managed object. **The API name does not define this policy.** Some containers manage products created through their own registrations; some prototype/transient mechanisms leave cleanup to the consumer. Check the semantics of the framework and each binding rather than drawing blanket conclusions for all containers.

## 4. Closing Caller-Owned Resources with try-with-resources

When `SessionFactory.open()`'s contract states the caller owns the new session and the session implements `AutoCloseable`, the straightforward way to write it is:

~~~java
final class DocumentService {
    private final SessionFactory factory;

    DocumentService(SessionFactory factory) {
        this.factory = java.util.Objects.requireNonNull(factory, "factory");
    }

    void store(String content) {
        try (StorageSession session =
                     java.util.Objects.requireNonNull(
                             factory.open(), "opened session")) {
            session.save(content);
        }
    }
}
~~~

`try-with-resources` automatically calls `close()` when the block finishes, even if `save()` throws an exception. Here **the service owns the session for the duration of one call**, yet **does not own the factory** and must not close the factory after the call.

There are three failure paths to distinguish:

- **`open()` succeeds, `save()` fails:** `close()` is still called.
- **`open()` fails before returning an object:** the consumer never received a session and cannot close something unreturned. **The factory** must clean up resources it partially created.
- **`close()` also fails:** if the `try` body already threw another exception, Java keeps the primary exception and adds the cleanup exception to the **suppressed exceptions** list. If the `try` body succeeds yet `close()` fails, the close error propagates per Java rules.

Do not use `try-with-resources` on a **borrowed** object if the API does not allow the caller to close it. For a resource opened by the caller and passed in, closing responsibility usually stays with the caller unless the contract transfers it.

## 5. Standalone Java 17 Example: Each Creation Must Close Exactly Once

The following example verifies that the service opens a session per save and closes **each instance** on both success and failure. The whole example uses plain Java, needing no real database or mocking library.

Save the code to `Main.java`:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

interface StorageSession extends AutoCloseable {
    void save(String content);

    @Override
    void close();
}

@FunctionalInterface
interface SessionFactory {
    // Each open creates a new session; caller is responsible for close.
    StorageSession open();
}

final class DocumentService {
    private final SessionFactory sessions;

    DocumentService(SessionFactory sessions) {
        this.sessions = Objects.requireNonNull(sessions, "sessions");
    }

    void store(String content) {
        Objects.requireNonNull(content, "content");
        try (StorageSession session =
                     Objects.requireNonNull(sessions.open(), "session")) {
            session.save(content);
        }
    }
}

final class TrackingSession implements StorageSession {
    private final boolean failOnSave;
    private final List<String> saved = new ArrayList<>();
    private boolean closed;
    private int closeCalls;

    TrackingSession(boolean failOnSave) {
        this.failOnSave = failOnSave;
    }

    @Override
    public void save(String content) {
        if (closed) {
            throw new IllegalStateException("Session already closed");
        }
        if (failOnSave) {
            throw new IllegalStateException("Simulated storage failure");
        }
        saved.add(content);
    }

    @Override
    public void close() {
        if (closed) {
            throw new IllegalStateException("Session closed twice");
        }
        closed = true;
        closeCalls++;
    }

    boolean isClosed() {
        return closed;
    }

    int closeCalls() {
        return closeCalls;
    }

    List<String> saved() {
        return List.copyOf(saved);
    }
}

final class TrackingSessionFactory implements SessionFactory {
    private final boolean failOnSave;
    private final List<TrackingSession> opened = new ArrayList<>();

    TrackingSessionFactory(boolean failOnSave) {
        this.failOnSave = failOnSave;
    }

    @Override
    public StorageSession open() {
        TrackingSession session = new TrackingSession(failOnSave);
        opened.add(session);
        return session;
    }

    List<TrackingSession> opened() {
        return List.copyOf(opened);
    }
}

public class Main {
    public static void main(String[] args) {
        // Composition root creates the factory and injects via constructor.
        TrackingSessionFactory successFactory =
                new TrackingSessionFactory(false);
        DocumentService service = new DocumentService(successFactory);

        service.store("A");
        service.store("B");

        List<TrackingSession> successSessions = successFactory.opened();
        check(successSessions.size() == 2,
                "Each operation must open a session");
        check(successSessions.get(0) != successSessions.get(1),
                "Two sessions must be distinct instances");
        check(successSessions.get(0).saved().equals(List.of("A")),
                "First session must save A");
        check(successSessions.get(1).saved().equals(List.of("B")),
                "Second session must save B");
        for (TrackingSession session : successSessions) {
            check(session.isClosed() && session.closeCalls() == 1,
                    "Successful session must close exactly once");
        }

        // Failure path: save throws an exception, try still closes session.
        TrackingSessionFactory failureFactory =
                new TrackingSessionFactory(true);
        DocumentService failingService = new DocumentService(failureFactory);

        boolean failed = false;
        try {
            failingService.store("C");
        } catch (IllegalStateException expected) {
            failed = true;
        }
        check(failed, "Save failure must be observable");

        List<TrackingSession> failureSessions = failureFactory.opened();
        check(failureSessions.size() == 1,
                "Failure path must create exactly one session");
        check(failureSessions.get(0).isClosed()
                        && failureSessions.get(0).closeCalls() == 1,
                "Failed session must still close exactly once");

        System.out.println("PASS");
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
~~~

Compile and run with JDK 17 or higher:

~~~bash
javac -encoding UTF-8 Main.java
java Main
~~~

Expected output:

~~~text
PASS
~~~

The example illustrates how **one shared factory** can still issue **two distinct sessions**, and each session must be closed according to the operation's lifecycle. The test explicitly checks **created instance count, close counts, persisted data, and cleanup on the failure path**.

**Limitation of the test double:** `TrackingSessionFactory` retains the list of sessions for test observation. That is a testing mechanism; in production, a factory must not retain every created session unboundedly because that collection itself would hold references and cause unnecessary memory growth.

## 6. Factories with Shared Resources: Two Levels of Ownership

A real factory may hold a connection pool or a shared client. In that case, there are two lifecycles to keep distinct:

| Component | Typical Scope | Owner |
| --- | --- | --- |
| Shared pool/factory | Application/context lifecycle | Composition root or lifecycle manager |
| Connection/session borrowed from pool | Transaction/request/task | Caller or transaction manager per contract |
| Stream passed into an API by the caller | Caller scope | Caller, unless ownership is transferred |
| Factory creating a facade of multiple internal resources | Facade lifecycle | Facade or designated owner |
| Instance directly managed by the container | Per scope/binding | Per the container's lifecycle contract |

~~~mermaid
flowchart TD
    Root["Composition root"] -->|"creates and owns"| Factory["Shared factory / pool"]
    Root --> ServiceA["Service A"]
    Root --> ServiceB["Service B"]
    ServiceA -->|"uses factory"| Factory
    ServiceB -->|"uses factory"| Factory
    Factory -->|"issues"| SessionA["Session A"]
    Factory -->|"issues"| SessionB["Session B"]
    ServiceA -->|"close when A finishes"| SessionA
    ServiceB -->|"close when B finishes"| SessionB
    Root -->|"closes pool when application stops"| Factory
~~~

If a service closes **the pool** after one request, the other service can be disrupted. If the root only closes the pool when the application shuts down, yet **sessions** are not returned after each request, the pool can still be exhausted very quickly. Both levels of cleanup are required.

When an ordinary class receives a closeable factory via its constructor, that alone does not grant the class permission to call `factory.close()`. **Being injected** with a reference expresses usage rights by contract; resource ownership must be defined separately.

## 7. Factory Partially Initializing: Cleanup Before Handoff

`try-with-resources` in the consumer only sees resources **that were returned successfully**. If a factory opens a file and then fails to initialize a codec, the consumer never received the file handle and cannot clean it up on the factory's behalf.

A factory must follow these principles:

1. While constructing, **the factory owns** the temporary resources it has opened.
2. If a subsequent step fails, the factory must **clean up** already-created resources.
3. Once the complete object is returned and the contract transfers ownership, **the caller/aggregate assumes ownership** and bears closing responsibility afterward.

Structural example (`Resource`, `Client`, `openResource`, and `configureClient` are hypothetical):

~~~java
Resource resource = openResource();
try {
    Client client = configureClient(resource);
    // configure succeeded: client assumes ownership of resource.
    return client;
} catch (RuntimeException | Error original) {
    try {
        resource.close();
    } catch (Exception cleanupFailure) {
        original.addSuppressed(cleanupFailure);
    }
    throw original;
}
~~~

This is an illustrative snippet inside a factory method, not a standalone compilable Java file. It assumes a successfully created **Client** will close `resource` later. If you wrapped `return client` in `try-with-resources` without a transfer mechanism, the resource would close **the moment the factory returned**, before the caller ever used it.

In practice, code constructing multiple resources may need reverse-order cleanup while preserving the root failure cause. When closing can throw errors, use suppressed exceptions or an equivalent mechanism so you do not accidentally mask the primary initialization exception.

## 8. New Instance, Cached Instance, and Borrowed Instance Are Not Equivalent

Two implementations may share the `Supplier<StorageSession>` interface while carrying different ownership semantics:

~~~java
// Illustration; openNewSession() is a hypothetical method.
java.util.function.Supplier<StorageSession> perCall =
        () -> openNewSession(); // Creates fresh on every call.

// sharedSession was already created and belongs to another owner.
java.util.function.Supplier<StorageSession> shared =
        () -> sharedSession; // Always returns the same reference.
~~~

With `perCall`, if each call returns a new caller-owned session, the caller must close **each instance**. With `shared`, if the session is **borrowed**, closing after each call breaks other consumers. Therefore, **looking at the `Supplier<T>` type alone is not enough to decide whether to use `try-with-resources`**.

Make the contract explicit through naming or documentation such as `openOwnedSession()`, `borrowSession()`, `withSession(action)`, and their corresponding closing rules. For borrow/return APIs, especially connection pools, calling `close()` on a wrapper may mean **returning to the pool** rather than closing the physical socket. That is still mandatory cleanup within the caller's scope.

An API that owns the entire lifecycle inside a callback:

~~~java
interface SessionRunner {
    void withSession(java.util.function.Consumer<StorageSession> action);
}

final class DefaultSessionRunner implements SessionRunner {
    private final SessionFactory factory;

    DefaultSessionRunner(SessionFactory factory) {
        this.factory = java.util.Objects.requireNonNull(factory);
    }

    @Override
    public void withSession(java.util.function.Consumer<StorageSession> action) {
        java.util.Objects.requireNonNull(action, "action");
        try (StorageSession session = factory.open()) {
            action.accept(session);
        }
    }
}
~~~

In this example, `withSession` **closes the session itself once the synchronous callback completes**. The caller must not retain the session reference to use after the callback ends. For asynchronous work, the contract must be designed differently.

## 9. Asynchronous Work: Closing Too Early Is Also a Lifecycle Bug

The following snippet is flawed despite using `try-with-resources`:

~~~java
// Illustration of a method with a factory field.
java.util.concurrent.CompletableFuture<Void> submit(String content) {
    try (StorageSession session = factory.open()) {
        return java.util.concurrent.CompletableFuture.runAsync(
                () -> session.save(content));
    }
}
~~~

The `try` block exits right after scheduling the task, while the asynchronous work may **not even have started yet**. The session is closed too early.

If each task owns its own session, **open and close it inside the task itself**:

~~~java
java.util.concurrent.CompletableFuture<Void> submit(
        String content, java.util.concurrent.Executor executor) {
    return java.util.concurrent.CompletableFuture.runAsync(() -> {
        try (StorageSession session = factory.open()) {
            session.save(content);
        }
    }, executor);
}
~~~

These snippets only illustrate method structure, not standalone runnable classes. They assume `factory` is available in the class and `executor` is externally managed; the method does not call `shutdown()` on a shared executor itself.

If a workflow has multiple async steps, the resource may need to live until all steps complete or are canceled. You must identify the owner of **the entire pipeline**, handle timeouts/cancellation, and avoid both leaking and closing before the final consumer completes.

## 10. Detecting Leaks and Verifying Ownership Contracts

Signals worth checking:

| Symptom | What to Investigate |
| --- | --- |
| Connection pool has very few available entries even after load drops | Sessions/connections not returned or held too long |
| File descriptor/socket count grows steadily | Streams/responses/clients not closed in proper scope |
| Requests wait longer and longer for the pool | Leaks or transactions holding resources beyond expected duration |
| Retained object/callback count rises even after tasks end | Caches or registries in providers holding references |
| Failures appear only when running tests in parallel | Closing shared resources prematurely, wrong scope, or state contention |

Effective verification includes **tracing the ownership path** from creation → transfer → usage → cleanup, measuring active resource counts, and simulating failures right at easy-to-miss points such as opening, writing, closing, or async cancellation.

In tests, verify both aspects: business behavior and **exactly one cleanup when the owner finishes using the resource**. Assembly tests should also check that shared pools/clients are closed at the application root and not closed early by individual consumers.

A "connection leak" warning from a monitoring tool does not by itself prove a permanent leak: sometimes a legitimate transaction holds a connection too long. Distinguish **leaks**, **abnormally long holds**, and **premature closes**.

## 11. Common Design Mistakes

### 11.1. Assuming That Because a Provider Is Injected, the Container Cleans Up Every Product

~~~java
StorageSession session = factory.open();
session.save(content);
// Factory was injected; that does not mean session is automatically closed.
~~~

The container may manage the factory yet know nothing about individual instances created by a manual factory outside registration. Read the actual lifecycle contract.

### 11.2. Closing the Pool in Each Consumer

A service may need to return a session to the pool, yet has no authority to close **the shared pool**. Closing authority for the pool belongs to the application-wide owner or lifecycle manager by agreement.

### 11.3. Closing Resources Only at the End of the Happy Path

~~~java
StorageSession session = factory.open();
session.save(content); // If this fails, the line below never runs.
session.close();
~~~

Use `try-with-resources` for caller-owned resources in synchronous operations.

### 11.4. Creating a Resource and Throwing Before Returning Without Cleaning Up

If the factory has already opened a handle and a later configuration step fails, the factory is still the owner and must reclaim it immediately; the consumer cannot close it yet.

### 11.5. Caching Every Provider Product for "Easy Management"

A collection retaining every session/response can hold both heap memory and off-heap resources indefinitely. Caches need appropriate eviction policies, bounds, scopes, and cleanup.

### 11.6. Sharing a Single Transaction/Session Across All Requests

The lifetime of a per-request stateful session differs from a shared pool or factory. DI should allow sharing **the factory/pool**, while issuing short-lived instances per request/transaction where appropriate.

## 12. Practice Exercises

**Exercise 1 — Fix the leak path.** An `ExportService` receives a `Supplier<OutputStream>`, calls `get()` to obtain a new stream, writes data, and never closes it. Add cleanup for a **caller-owned** stream contract. Then explain why that approach is wrong if the supplier only returns a **borrowed** stream.

**Exercise 2 — Test failure cleanup.** Modify the test double in section 5 so the second save fails. Verify that both the successful session and the failed session close exactly once.

**Exercise 3 — Two levels of ownership.** The composition root creates a shared pool, and a factory borrows a connection from the pool for each transaction. Who closes the pool? Who returns the connection? What happens if a consumer closes the pool after the first request?

**Exercise 4 — Creation failure.** A factory opens a file and then creates an encoder, yet the encoder throws an error. Design the cleanup before returning; when returning a complete object, to whom should ownership transfer?

**Exercise 5 — Async.** Explain why opening a resource outside a callback and returning a `CompletableFuture` can close too early. Propose the right open/close timing when a task completes, fails, or is canceled.

## 13. Self-Check Comprehension Questions

**Question 1.** Does injecting a singleton factory make every session returned by the factory a singleton? **No.** Factory scope and product scope are two separate contracts.

**Question 2.** If `save()` throws an exception inside `try-with-resources`, is `close()` called? **Yes**, provided the session was initialized successfully for the `try` block.

**Question 3.** A factory opens a socket and then fails before returning a session. Who must close the socket? **The factory**, because ownership has not yet transferred to the caller.

**Question 4.** If a stream is opened by the caller and injected into a service, may the service close it itself? **Only if the contract transfers ownership.** If the service only borrows it, closing responsibility remains with the caller.

**Question 5.** Does a provider supplied by a DI container guarantee the container will close every returned object? **You cannot draw a general conclusion.** You must check how the container registers/creates products, scopes, and lifecycle contracts.

**Question 6.** Is wrapping code that merely schedules an async task in `try-with-resources` always correct? **No.** The resource may be closed before the task finishes running.

## Key Takeaways

- **Injecting a factory/provider via DI does not mean the container automatically manages every instance it returns.**
- Distinguish **creator, consumer, owner** and agree explicitly on **caller-owned, borrowed, or container-managed** for each resource.
- Use **try-with-resources** for caller-owned `AutoCloseable` resources in synchronous operations, ensuring cleanup on both success and exception paths.
- **Factories must clean up resources not yet handed over successfully**; the composition root usually owns shared pools/clients, while individual consumers return sessions per operation scope.
- With **async work, differing scopes, and shared dependencies**, closing timing must align with **the last usage**. Test creation, usage, failure, and closing paths before scaling up to a DI container.

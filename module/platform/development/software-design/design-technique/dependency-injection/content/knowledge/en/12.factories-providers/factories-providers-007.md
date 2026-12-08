# Ownership and Closing Instances Created by a Factory

In the **Factory and Provider** chapter of the **Dependency Injection (DI)** module, we use a factory/provider when an object must be created or retrieved **right when work is performed**, instead of receiving a fixed instance upfront in the constructor. For example, a report processing service needs a fresh writer session for each export, while the factory can be created once at the **composition root** and passed into the service via **constructor injection**.

Separating **using** dependencies from **creating and wiring** dependencies is the goal of DI and a way to achieve **Inversion of Control (IoC)**. However, moving object creation to a factory raises the next question: **who owns the instance the factory returns and who must close it?** Without a clear answer, the application can leak resources, accidentally close shared components, or continue using closed objects. A DI container can assist with managing scopes and lifecycles, yet does not replace the designer in defining the ownership contract.

After this lesson, you can:

- Distinguish the **injected factory/provider** from the **instance provisioned by the factory/provider** and their respective lifecycles.
- Identify when a factory **transfers ownership** to the caller, when the caller only **borrows** an instance, and when the caller holds a **lease** on a pooled resource.
- Design clear creation and closing contracts combining `AutoCloseable` and `try-with-resources` in plain Java.
- Guarantee cleanup along the success path, exception-throwing path, and mid-creation failure path.
- Analyze scope mismatch risks, asynchronous tasks, cross-thread sharing, and composition root shutdown before moving to a DI container.

## 1. A Factory Creates Objects; Ownership Is a Separate Contract

Consider two interfaces:

```java
interface ExportSession extends AutoCloseable {
    void write(String content);

    @Override
    void close();
}

interface ExportSessionFactory {
    ExportSession open();
}
```

`ExportSessionFactory` describes how to **obtain a session to export data**. Yet looking at the `open()` signature alone does not tell us:

- Does each call create a **new session** or return the same instance?
- Is the session allowed to be used across multiple threads?
- Does the session hold file handles, connections, or sockets that must be released?
- Must the caller call `session.close()`, or will the factory/container close it?
- If it returns a shared session, is the caller permitted to close it?
- After the factory closes, are already-issued sessions still usable?

Do not infer the answers merely from the names `Factory`, `Provider`, `Supplier`, or from the return type implementing `AutoCloseable`. Everything must be specified in the contract and tested.

Three common ownership models:

| Model | Factory returns | Caller is responsible for | Factory/long-lived owner is responsible for |
| --- | --- | --- | --- |
| **Ownership transfer** | An independent object belonging to the caller | **Closing** the instance when done, typically via `try-with-resources` | Not closing the handed-off instance again; still manages other resources it owns |
| **Borrowed instance** | Reference to a managed, shared object | Using it within its valid period, **never closing it itself** | Closing when the owner's scope ends |
| **Leased handle** (*pooled resource*) | A handle representing temporary usage rights | **Closing/returning the lease** on time | Retaining and managing the underlying pool or physical resources |

In the lease model, calling `close()` on the handle **does not necessarily** close the physical connection: with some connection pools, it means **returning the connection to the pool**. The caller owns **temporary usage rights**, while the pool owns the shared resource.

**Fundamental rule:** A resource should have a **clear owner convention at every stage**. Components that merely receive a reference to use must not arbitrarily close a resource still used by others.

## 2. Distinguishing the Lifecycle of the Factory from Its Created Products

A factory can live for the lifetime of the application, whereas the instance it issues lives for a single request or job. These two lifecycles must be modeled separately.

```mermaid
sequenceDiagram
    participant Root as Composition root
    participant Service as ExportService
    participant Factory as ExportSessionFactory
    participant Session as Session for job A
    Root->>Factory: Create long-lived factory
    Root->>Service: new ExportService(factory)
    Service->>Factory: open()
    Factory-->>Service: Session A (caller owns)
    Service->>Session: write(...)
    Service->>Session: close() in finally
    Note over Service,Factory: Factory continues serving jobs B, C...
    Root->>Factory: close() on app shutdown (if factory holds resources)
```

| Component | Example scope | Who creates/provides? | Who closes? |
| --- | --- | --- | --- |
| `ExportService` | Application | Composition root | No `close()` needed if it only uses provided ports |
| `ExportSessionFactory` | Application | Composition root or container | Composition root/container if the factory owns long-lived resources |
| `ExportSession` | Single data export | `factory.open()` | Caller receiving transferred ownership under the `open()` contract |
| `content` data | Single call | Caller | No resources to close |

A factory **does not necessarily** implement `AutoCloseable`. It should have `close()` only when the factory itself manages resources or requires a shutdown step. Conversely, a factory managing a thread pool, file index, or connection pool may need to be closed **once when the application stops**, after tasks currently using it finish.

If a `Supplier<ExportSession>` is injected via constructor and stored in a `final` field, that only makes the reference to the **supplier** stable; it does not guarantee `get()` returns a fresh instance or that resources are properly closed.

## 3. Designing the Factory Contract to Express Ownership

To avoid misunderstandings, name methods clearly and document the contract right at the factory boundary:

```java
interface ReportSessionFactory {
    /**
     * Each call returns a session with independent usage rights.
     * The caller owns the returned session and must close it exactly once.
     * On creation failure, the factory cleans up partially initialized parts.
     */
    ReportSession openSession();
}

interface ReportSession extends AutoCloseable {
    void writeReport(String reportId);

    @Override
    void close();
}
```

The name `openSession` suggests closing is needed, yet **explicit verbal contract documentation is still necessary**. If a method returns a singleton not owned by the caller, state clearly that calling `close()` by the caller is forbidden or a no-op. If it returns a lease, the contract should explain that `close()` *releases the lease* rather than destroying the pool.

Properties to clarify:

| Contract property | Question to answer |
| --- | --- |
| **Freshness / reuse** | Does each `open` return a new instance, an independent session, the same object, or a pool handle? |
| **Ownership** | Who must close the resource, and is forwarding ownership to another component permitted? |
| **Valid duration** | May the instance be retained after the request/job finishes? |
| **Concurrent access** | May one instance be used concurrently by multiple threads? |
| **Ordering** | Can the factory be closed before all issued sessions are closed? |
| **Creation errors** | If `open` fails after opening partial resources, who cleans up those parts? |
| **Closing errors** | Which exceptions can `close` throw, and is repeated calling safe? |

In new designs, return an abstraction matching the behavior the consumer needs—such as `ReportSession`—rather than returning `Connection` or `HttpClient` to business code just to write a report. The underlying adapter then decides how to borrow and return connections.

## 4. Try-with-resources Right Where Ownership Is Received

When `factory.openSession()` returns an object owned by the caller, using `try-with-resources` directly within **the scope of work** is the clearest approach:

```java
final class ReportExportService {
    private final ReportSessionFactory factory;

    ReportExportService(ReportSessionFactory factory) {
        this.factory = java.util.Objects.requireNonNull(factory);
    }

    void export(String reportId) {
        try (ReportSession session = java.util.Objects.requireNonNull(
                factory.openSession(), "session")) {
            session.writeReport(reportId);
        }
    }
}
```

This snippet has the following properties:

1. The service **borrows the stable factory** injected by the composition root. It does not close the factory after each task.
2. Each `export` requests a session at **the time of use**, without storing the session in a service field.
3. Under the designed contract, the service **owns the returned session** and closes it when the task ends, even if `writeReport` throws an exception.
4. If `openSession()` throws an exception before returning a session, the caller has no handle to close; **the factory must clean up any partially created resources**.

`try-with-resources` invokes `close()` following Java's structural rules. With multiple resources, Java closes them **in reverse order** of declaration:

```java
try (Resource first = openFirst();
     Resource second = openSecond()) {
    use(first, second);
}
// second.close() runs before first.close().
// If openSecond() fails, first is still closed.
```

The snippet above illustrates the principle with hypothetical names `Resource`, `openFirst`, `openSecond`, and `use`; a complete runnable example follows later.

**Do not** write `try (ReportSession session = sharedSession)` if `sharedSession` is only **borrowed** and still managed elsewhere. Java syntax does not check ownership for you: it will still call `close()` on the object passed in.

## 5. Complete Plain Java Example

The example below uses **Java 17 or later**, requiring no framework or DI container. A `TracingSessionFactory` is created at the composition root and lives for the duration of the program. Each time `ExportService.export` calls the factory, it receives an `ExportSession` owned by the caller. An operation event trace lets us verify that the session is closed even on error handling paths.

Save into `FactoryOwnershipDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public class FactoryOwnershipDemo {
    interface ExportSession extends AutoCloseable {
        void write(String content);

        @Override
        void close();
    }

    interface ExportSessionFactory {
        // Contract: each open() issues a separate session; caller must close.
        ExportSession open();
    }

    static final class ExportService {
        private final ExportSessionFactory factory;

        ExportService(ExportSessionFactory factory) {
            this.factory = Objects.requireNonNull(factory, "factory");
        }

        void export(String content) {
            if (content == null || content.isBlank()) {
                throw new IllegalArgumentException("content must not be blank");
            }

            // Service borrows factory but owns the returned session.
            try (ExportSession session =
                    Objects.requireNonNull(factory.open(), "session")) {
                session.write(content);
            }
        }
    }

    static final class TracingSessionFactory
            implements ExportSessionFactory, AutoCloseable {
        private final List<String> events = new ArrayList<>();
        private int nextId;
        private int active;
        private boolean closed;

        @Override
        public ExportSession open() {
            if (closed) {
                throw new IllegalStateException("Factory is closed");
            }
            int id = ++nextId;
            active++;
            events.add("open:" + id);

            return new ExportSession() {
                private boolean sessionClosed;

                @Override
                public void write(String content) {
                    if (sessionClosed) {
                        throw new IllegalStateException("Session is closed");
                    }
                    events.add("write:" + id + ":" + content);
                    if ("FAIL".equals(content)) {
                        throw new IllegalStateException(
                                "simulated write failure");
                    }
                }

                @Override
                public void close() {
                    if (sessionClosed) {
                        return; // Demo-specific idempotent decision.
                    }
                    sessionClosed = true;
                    active--;
                    events.add("close:" + id);
                }
            };
        }

        int activeSessions() {
            return active;
        }

        List<String> events() {
            return List.copyOf(events);
        }

        @Override
        public void close() {
            if (closed) {
                return;
            }
            // Demo enforces contract: close all sessions before factory.
            if (active != 0) {
                throw new IllegalStateException(
                        "Cannot close factory with active sessions");
            }
            closed = true;
            events.add("factory-close");
        }
    }

    public static void main(String[] args) {
        // Composition root owns the factory, which outlives individual sessions.
        TracingSessionFactory factory = new TracingSessionFactory();
        try (factory) {
            ExportService service = new ExportService(factory);

            service.export("A");

            boolean failedAsExpected = false;
            try {
                service.export("FAIL");
            } catch (IllegalStateException expected) {
                failedAsExpected = "simulated write failure"
                        .equals(expected.getMessage());
            }

            if (!failedAsExpected || factory.activeSessions() != 0) {
                throw new AssertionError("Session leaked on failure");
            }
            List<String> expected = List.of(
                    "open:1", "write:1:A", "close:1",
                    "open:2", "write:2:FAIL", "close:2");
            if (!factory.events().equals(expected)) {
                throw new AssertionError(
                        "Wrong session lifecycle: " + factory.events());
            }
        }

        if (!factory.events().get(factory.events().size() - 1)
                .equals("factory-close")) {
            throw new AssertionError("Factory was not closed");
        }
        System.out.println("PASS: " + factory.events());
    }
}
```

Compile and run:

```bash
javac FactoryOwnershipDemo.java
java FactoryOwnershipDemo
```

Expected output:

```text
PASS: [open:1, write:1:A, close:1, open:2, write:2:FAIL, close:2, factory-close]
```

**Explanation:** On the second pass `write("FAIL")` intentionally throws an error; `try-with-resources` still calls `session.close()`, dropping active sessions back to 0. After all work finishes, the composition root closes the factory. The service never calls `factory.close()` because it only **borrows** the factory from the root.

This is a **simulation model** for learning purposes: the event list and counters inside `TracingSessionFactory` are unsynchronized, so it fits sequential execution only. `close()` is made idempotent **specifically for this demo**; `AutoCloseable` does not automatically impose that property on every implementation. A real factory might own pools, clients, or resources that must be shut down while waiting for in-flight tasks.

## 6. Who Cleans Up Resources When Fresh Creation Fails?

Consider a factory that opens a file and then establishes a connection/initializes a writer. If the second step fails **before returning the object to the caller**, the caller cannot call `close()` because it never received the resource.

| Where did the error happen? | Who holds the handle? | Who is responsible for cleanup? |
| --- | --- | --- |
| `factory.open()` fails before returning | Only the factory holds partially created resources | **The factory** closes successfully created resources before rethrowing |
| `open()` returns session successfully, then `write()` fails | Caller already received the session it owns | **The caller** closes the session in `try-with-resources` |
| `session.close()` fails | Caller closing the session | Caller reports/records the error per contract; factory/pool may need to restore internal state |
| `factory.close()` fails at app shutdown | Composition root owning the factory | **Composition root** handles and records shutdown error |

A real factory implementation can use `try-with-resources` for components created during initialization, yet must distinguish **the moment ownership transfers**. Illustrative example (assuming suitable `FileHandle` and `SessionImpl`):

```java
// Structural illustration, not a standalone program:
FileHandle file = openFile();
try {
    SessionImpl session = new SessionImpl(file);
    // From here session owns file per constructor contract.
    return session;
} catch (RuntimeException | Error createFailure) {
    try {
        file.close();
    } catch (Exception cleanupFailure) {
        createFailure.addSuppressed(cleanupFailure);
    }
    throw createFailure;
}
```

The pattern above is valid only if `SessionImpl`'s constructor **has not transferred ownership yet when it throws**. With APIs that transfer ownership immediately during construction, follow that contract to avoid **double closing**. Another option is holding created resources in a temporary cleanup structure and transferring ownership only after the session is completely initialized.

### When Both Processing and Closing Throw Errors

`try-with-resources` keeps the **block body's** error as the primary exception; errors from `close()` are attached to `getSuppressed()`:

```java
try (AutoCloseable session = () -> {
    throw new IllegalStateException("close failed");
}) {
    throw new IllegalArgumentException("processing failed");
} catch (Exception error) {
    System.out.println(error.getMessage());
    for (Throwable suppressed : error.getSuppressed()) {
        System.out.println("Suppressed: " + suppressed.getMessage());
    }
}
```

Output:

```text
processing failed
Suppressed: close failed
```

Do not replace this mechanism with `finally { session.close(); }` lacking error handling, because an exception during close can mask the primary processing error. Nor should you swallow close exceptions and claim the operation always succeeded: for a file writer, flush/close failures can matter for data integrity.

## 7. Factory Returning Pooled Resources: Closing a Lease vs. Closing the Real Resource?

Suppose a `DataSource`/connection pool is created by the composition root when the application starts:

```mermaid
flowchart TB
    Root["Composition root / application owner"]
    Pool["Connection pool - shared resource"]
    Repo["Repository adapter"]
    Lease["Per-operation connection lease"]
    Root -->|creates and closes on shutdown| Pool
    Root -->|injects| Repo
    Repo -->|borrows from| Pool
    Pool -->|issues| Lease
    Repo -->|returns lease when done| Pool
```

A JDBC adapter typically uses the pattern:

```java
// Inside the adapter, not an application service:
try (java.sql.Connection connection = dataSource.getConnection()) {
    // Prepare statements and perform I/O within the operation scope.
}
// close() on a pooled connection typically returns it to the pool.
```

The application can keep using the pool for other requests/jobs. **Never** put a pool-closing call inside individual repository calls, and **never** inject a borrowed `Connection` into a singleton service to reuse across multiple requests. Short-lived connections/transactions require different ownership boundaries from an application-lived pool.

`DataSource` is only a connection-provisioning contract; the standard `javax.sql.DataSource` API **does not** itself declare `close()`. At shutdown, the composition root/container must use the API of the actual pool implementation. The driver/pool contract determines whether `Connection.close()` actually closes a physical connection or returns it to the pool.

## 8. Scope Mismatch: Long-Lived Factory, Short-Lived Instance

**Short-lived** dependencies created on demand must not be retained indefinitely inside a shared consumer:

```java
// Wrong design if sharedService is used across multiple requests:
final class BadExportService {
    private final ExportSession session;

    BadExportService(ExportSessionFactory factory) {
        this.session = factory.open(); // Once when constructing service.
    }

    void export(String text) {
        session.write(text); // Multiple requests share the same session.
    }
}
```

Risks include: two requests writing to the same session unsafely under concurrency, closing being forgotten, or one request closing the session and breaking others. If the requirement is **one session per task**, hold the **factory** in a stable field and call `factory.open()` inside each operation, as `ExportService` does in the complete example.

| Requirement | Appropriate wiring | Closing rule |
| --- | --- | --- |
| Service with no request state needing an immutable policy | Inject policy directly via constructor | Policy typically needs no closing |
| Each export has its own session | Inject `SessionFactory`; open inside the method | Close session after each export |
| One request has multiple steps sharing a unit of work | Create unit of work at request boundary and pass to relevant steps | Close/commit/rollback at the request or transaction boundary |
| Job spans multiple steps or runs across threads | Create resource per **job lifecycle** and pass handle to relevant steps per contract | Close when the entire job finishes, including error/cancel branches |
| An HTTP client/pool reused across requests | Create at composition root, inject adapter using client/pool | Close client/pool when application stops |

**Do not treat "prototype" or "transient" scope as an automatic cleanup promise.** Some DI containers create a new instance on resolution yet do not fully manage destruction for each transient instance. Even when a factory is injected into a singleton, **injecting one product once** does not turn it into a fresh product per call. Provider mechanisms, scoped proxies, and lifecycle callbacks must be checked against your specific framework.

## 9. Asynchronous Tasks: Do Not Close Before Work Finishes

`try-with-resources` fits when work is **synchronous** and finishes before leaving the block. If a method only **launches** a task and returns immediately, the resource can be closed prematurely:

```java
// Conceptual error illustration; assumes sendAsync accepts session to run later.
try (ExportSession session = factory.open()) {
    sendAsync(session); // Only starts the task, does not wait for completion.
}
// session is already closed, yet the async task may still be using it.
```

For an asynchronous task, the owner must ensure the session's lifetime **covers the entire time the task uses it**. This can be handled by:

- Creating, using, and closing the session **inside** the asynchronously running task; or
- Transferring ownership of the session to the completion-managing component, so that component closes it after the task succeeds, fails, or is canceled per contract.

Carefully handle cases where the task fails to schedule, is rejected, is canceled mid-way, or when the cleanup callback itself fails. Never put `close()` only in the success callback. If the resource is not thread-safe, moving a session across threads must also obey its thread-confinement constraints.

At shutdown, the application owner should **stop accepting new work**, wait for or cancel tasks using active sessions, and only then close the factory/pool. Closing the factory while active sessions remain can cause mid-flight errors or data loss.

## 10. Relationship Between Factory/Provider and DI Containers

In design terms, `Factory` usually expresses **the process of creating or selecting objects** explicitly. `Provider` or `Supplier<T>` usually expresses **supplying an object when asked**. However, these names **do not by default** dictate fresh creation, scope, or ownership:

```java
Object sharedInstance = new Object();
java.util.function.Supplier<Object> shared = () -> sharedInstance;
java.util.function.Supplier<Object> fresh = Object::new;
```

Both suppliers are syntactically valid yet have different instance-provisioning rules. Therefore a consumer must rely only on **the explicit documented contract**, not assumptions from the interface name.

When using a DI container, the composition root typically becomes the container's configuration layer; the container can:

- Create factories/providers and inject them into consumers.
- Resolve dependencies by scopes such as singleton, request, or prototype depending on the framework.
- Support initialization and destruction callbacks for objects the container **actually manages**.
- Provide proxies/lazy providers to fetch dependencies at usage time.

Yet a container cannot automatically know that a resource from `factory.open()` must be closed by the caller, or that a connection returned from a pool is only a lease. A resource that a factory **creates manually outside the container's managed lifecycle** may require manual cleanup. Check your framework's rules on ownership, prototype cleanup, short-lived scopes, and exceptions during destruction.

For example, **do not** use a service locator `container.get(Session.class)` right inside business code to hide real requirements. Injecting `SessionFactory` or an appropriate port via constructor keeps dependencies explicit and makes plain Java testing convenient.

## 11. Checklist Before Deciding Ownership

When designing a factory or reviewing code that uses factories, verify:

1. **What does each call return?** A new instance, shared object, pooled lease, or proxy?
2. **Who is authorized to call `close()`?** Caller, factory, container, or a separate owner?
3. **What is the instance's scope?** One synchronous operation, request, job, session, or application?
4. **Does the factory still need to live after the product closes?** If yes, do not close the factory per use.
5. **What if creation fails mid-way?** Does the factory clean up already created resources before throwing?
6. **How are closing errors reported?** Are primary exceptions and suppressed exceptions preserved?
7. **Can it be called concurrently?** Are the factory and product thread-safe, or is a separate instance required?
8. **Are there asynchronous tasks?** Does the owner guarantee the session stays open until work completes?
9. **What is the shutdown order?** Have inputs stopped and tasks drained before closing pools/clients?
10. **Is it tested in plain Java?** Do test doubles cover success, error, cancellation, and close counts?

## 12. Practical Exercises and Self-Check

### Exercise 1 — Identify Ownership

In `FactoryOwnershipDemo.java`, explicitly state the owner of `TracingSessionFactory` and the owner of each `ExportSession`. Why is `ExportService` allowed to close the session yet forbidden from closing the factory after `export`?

### Exercise 2 — Count Instances and Detect Resource Leaks

Edit `ExportService.export` to remove `try-with-resources`. Re-run the program and observe the `activeSessions() != 0` assertion. Restore `try-with-resources` and explain precisely when `close()` is called when `write` throws an exception.

### Exercise 3 — Guard Against Initialization Failure

Imagine `factory.open()` first opens a `Writer`, and then creates a session. Write the cleanup branch for when session creation fails, ensuring `Writer` is closed. If `Writer.close()` also throws, preserve the creation failure as the primary exception and attach the cleanup failure with `addSuppressed`.

### Exercise 4 — Distinguish Pool and Lease

Design a `DatabaseSessionFactory` using a connection pool. State clearly:

- Who creates and closes the pool?
- Who borrows a connection per transaction?
- Why calling `Connection.close()` on a pooled connection typically returns the lease to the pool?
- Why a singleton service should not store a `Connection` borrowed from a single request?

### Exercise 5 — Asynchronous Tasks

A worker acquires a session and hands writing work off to a `CompletableFuture`. Show why closing the session right after returning the future can be wrong. Propose where to manage ownership until the future completes or fails, including when the task cannot even be scheduled.

### Self-Check Questions

- Does a factory that creates an instance automatically become the long-term owner of that instance?
- Can two `Supplier<T>` instances return a shared instance and multiple fresh instances respectively?
- Why is `AutoCloseable` alone insufficient to decide which party must call `close()`?
- If `factory.open()` fails before returning, who closes the partially created resources?
- When both a `try` body and `close()` throw errors, which error is primary and which is suppressed?
- Does a DI container automatically close every instance returned by a factory invoked manually by application code?

**Factories/providers solve when dependencies are created and supplied; ownership solves who has the right and responsibility to end an instance's life.** When both contracts are written clearly, the composition root can own long-lived factories, consumers can receive factories via constructor injection, and individual requests/jobs own and close short-lived sessions at the right boundary. Practicing this pattern in plain Java catches scope bugs, use-after-close, and resource leaks early before scaling to a DI container.

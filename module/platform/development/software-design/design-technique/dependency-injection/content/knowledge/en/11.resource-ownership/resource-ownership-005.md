# Release Order Based on Dependency Relationships

In a Java application using **Dependency Injection (DI)**, objects are typically wired in an intuitive order: create foundational resources first, create collaborators built on top of those resources next, and finally create the component that accepts work. When stopping the application, closing a foundational resource too early can cause the objects still using it to fail during shutdown.

For example: a `JobWorker` needs an `OrderRepository`, and the repository needs a `ConnectionPool`. At startup, you can create the pool, then the repository, then the worker. At shutdown, you must **stop the worker before closing the repository**, and **close the repository before closing the pool** if repository cleanup still requires the pool to stay active.

That is the central principle of the **Resource Ownership** topic:

> If A depends on B and needs B to remain active in order to finish stopping or releasing, **stop/close A first, and only then close B**. Release typically happens in the reverse order of dependency relationships at initialization.

This principle goes hand in hand with two questions: **who owns the resource**, and **who is currently using the resource**. DI clarifies how dependencies are provided, while the composition root and lifecycle management mechanisms must ensure resources are closed at the right time. We will practice in plain Java before connecting this to DI containers.

## 1. Why Does Closing Order Matter?

Suppose a job-processing application has this dependency graph:

```text
              Runtime dependencies
      ┌────────────────────────────┐
      │ JobWorker                  │
      │   └── OrderRepository      │
      │         └── ConnectionPool │
      └────────────────────────────┘

      Create: ConnectionPool → OrderRepository → JobWorker
      Close:  JobWorker → OrderRepository → ConnectionPool
```

While active, `JobWorker` uses the repository to persist job state. The repository uses connections from the pool to write data. If the pool is closed first, a worker finishing a job or a repository flushing data may hit a "connection pool closed" error.

With a directed diagram:

```text
A ──depends on──► B
```

the usual interpretation is:

- **Creation:** B is needed to construct or configure A.
- **Usage:** A may call B while processing work.
- **Release:** if A still needs B during shutdown, close A first and then close B.

This is a **partial order** among objects, not necessarily a single linear list. For an acyclic object graph, creation can follow dependency direction and closing can follow the reverse order. Independent objects may be released in different orders.

The condition "A needs B during shutdown" is important: some objects do not need to call their dependency inside `close()`, yet still must **stop using** B before B is closed. If A has threads or callbacks still running, calling `A.close()` without waiting for it to truly stop may not be enough.

## 2. Resource Ownership Differs from Holding a Reference

In DI, a service may **receive** a client or pool through its constructor:

```java
final class NotificationService {
    private final MailClient client;

    NotificationService(MailClient client) {
        this.client = Objects.requireNonNull(client);
    }

    void send(String recipient, String message) {
        client.send(recipient, message);
    }
}
```

`NotificationService` uses `MailClient`, yet from injection alone **you cannot infer** that `NotificationService` owns the client and is allowed to close it. If a shared client is supplied to multiple services, one service closing the client itself can break all the remaining services.

Separate three roles:

| Role | Responsibility | Example |
|---|---|---|
| **Owner** | Creates or receives ownership, decides when to close, and closes only per contract | Composition root manages the application pool |
| **Consumer** | Invokes the dependency's behavior; respects the dependency's lifetime | `NotificationService` uses `MailClient` |
| **Borrower** | Uses a resource within a bounded scope, typically must return or end the borrow per API | Repository borrows a connection from a pool |

An object can simultaneously be a consumer of one resource and the owner of another. Therefore, **do not use a mechanical rule like "whoever receives something in a constructor must close it."** Ownership must be stated explicitly in constructors/factories/APIs and at the assembly site.

### Two Ways to Provide the Same Interface, Different Closing Obligations

**Shared dependency**:

```java
MailClient sharedClient = createMailClient();
NotificationService first = new NotificationService(sharedClient);
NotificationService second = new NotificationService(sharedClient);

// Composition root/owner closes sharedClient at shutdown,
// after first and second have stopped using it.
```

**Resource issued exclusively for a single operation**:

```java
try (MailSession session = sessionFactory.open()) {
    session.send(recipient, message);
}
// session is returned/closed according to the factory's contract.
```

The two snippets above are **sketches** with application-defined types. In the second snippet, `try-with-resources` shows that the session recipient is responsible for ending its usage scope. Do not infer that `MailClient.close()` and `MailSession.close()` always have the same effect: with a pool, "close connection" sometimes merely returns the connection to the pool.

## 3. Release Order in a Branching Graph

Real systems rarely form a single straight chain. Suppose:

```text
                  HttpListener
                       │
                       ▼
                  OrderService
                   /         \
                  ▼           ▼
           OrderRepository  AuditClient
                  │           │
                  └─────┬─────┘
                        ▼
                  ConnectionPool
```

`HttpListener` only accepts requests, `OrderService` calls two collaborators, and both the repository and audit client use the pool. Key constraints are:

- You must **stop the listener and wait for in-flight requests** before closing the services those requests need.
- `OrderRepository` and `AuditClient` must stop using the pool before the pool closes.
- The pool must be **closed once by its owner**, even though multiple consumers hold references to it.

There may be multiple valid closing orders, for example:

```text
HttpListener
  → OrderService
  → OrderRepository
  → AuditClient
  → ConnectionPool
```

or swapping `OrderRepository` and `AuditClient` if they are independent during shutdown. There is no need to impose an order between two components with no dependency constraint.

When designing a shutdown procedure, look at the graph in terms of **runtime usage relationships and ownership**, rather than blindly closing every field of some class in reverse.

### Mental Tip

If A can still call B after receiving a stop signal, B must remain available until A has completely stopped.

```text
Accepting work
    │
    ▼
[Stop accepting new work]
    │
    ▼
[Complete / controlled-cancel in-flight work]
    │
    ▼
[Close consumers that depend on the pool]
    │
    ▼
[Close the pool and root resources]
```

In asynchronous applications, the "stop accepting" and "wait for running work" phases cannot be replaced by a single `boolean` flag if callbacks, futures, or threads are still active. This is a dedicated lifecycle decision for servers, executors, and message consumers.

## 4. How Does Java Help Manage Ordering?

Java has the `AutoCloseable` interface and the `try-with-resources` statement:

```java
interface Resource extends AutoCloseable {
    @Override
    void close();
}
```

This sub-interface narrows the `close()` signature so the example does not need to declare checked exceptions. With real resources, `AutoCloseable.close()` can throw `Exception`, so code must follow the specific API contract.

When declaring multiple resources in one `try-with-resources`, Java **automatically closes them in the reverse order of declaration**:

```java
try (ConnectionPool pool = openPool();
     Repository repository = openRepository(pool);
     JobWorker worker = createWorker(repository)) {

    worker.runOneJob();
}
// Java calls worker.close(), repository.close(), pool.close().
```

*This is pseudocode illustrating ordering when all three types implement `AutoCloseable`; the factory functions must be defined in the application.*

This approach is especially suited to a scope owning a few resources with a clear creation order. It does not automatically solve every situation:

- If a resource is not owned by the current scope, this scope **should not close it**.
- If multiple branches share one shared resource, do not register that same instance for repeated closing across multiple owners.
- If resources are created dynamically or across conditional branches, you may need a lifecycle manager or an ownership-based cleanup stack.
- If stopping a consumer takes time or is asynchronous, you must wait for it to stop per contract before returning from `close()` or before closing dependencies.

What matters is not the `try` syntax, but that resources are provisioned and released **under the same ownership contract**.

## 5. Complete Plain Java Example: Closing in Reverse Order of Wiring

The following example practices with a three-layer graph:

```text
Worker ──► Repository ──► Pool
```

The composition root creates `Pool`, then `Repository`, and finally `Worker`. A `ResourceOwner` holds a **stack of resources it owns**; each resource is registered immediately after successful creation, and upon closing they are popped according to LIFO (*last in, first out*).

The code is designed so learners can observe the closing order via an event list **without needing a real database**. Save everything into `OwnershipOrderDemo.java`, using Java 17 or higher:

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.List;
import java.util.Objects;

public final class OwnershipOrderDemo {

    // Example chooses close() without throwing checked exceptions.
    interface Managed extends AutoCloseable {
        @Override
        void close();
    }

    static final class Pool implements Managed {
        private final List<String> events;
        private boolean closed;

        Pool(List<String> events) {
            this.events = Objects.requireNonNull(events);
            events.add("open pool");
        }

        void ensureOpen() {
            if (closed) {
                throw new IllegalStateException("pool closed");
            }
        }

        @Override
        public void close() {
            if (!closed) {
                events.add("close pool");
                closed = true;
            }
        }
    }

    static final class Repository implements Managed {
        private final Pool pool;
        private final List<String> events;
        private boolean closed;

        Repository(Pool pool, List<String> events) {
            this.pool = Objects.requireNonNull(pool);
            this.events = Objects.requireNonNull(events);
            pool.ensureOpen();
            events.add("open repository");
        }

        void save(String id) {
            ensureOpen();
            pool.ensureOpen();
            events.add("save " + id);
        }

        void ensureOpen() {
            if (closed) {
                throw new IllegalStateException("repository closed");
            }
        }

        @Override
        public void close() {
            if (!closed) {
                // Example simulates repository still needing pool during cleanup.
                pool.ensureOpen();
                events.add("close repository");
                closed = true;
            }
        }
    }

    static final class Worker implements Managed {
        private final Repository repository;
        private final List<String> events;
        private boolean closed;

        Worker(Repository repository, List<String> events) {
            this.repository = Objects.requireNonNull(repository);
            this.events = Objects.requireNonNull(events);
            repository.ensureOpen();
            events.add("create worker");
        }

        void execute(String id) {
            if (closed) {
                throw new IllegalStateException("worker closed");
            }
            repository.save(id);
        }

        @Override
        public void close() {
            if (!closed) {
                // Assumes worker checks repository before stopping.
                repository.ensureOpen();
                events.add("close worker");
                closed = true;
            }
        }
    }

    // Manages the exact resources owned by the composition root.
    static final class ResourceOwner implements Managed {
        private final Deque<Managed> owned = new ArrayDeque<>();
        private boolean closed;

        <T extends Managed> T own(T resource) {
            Objects.requireNonNull(resource, "resource");
            if (closed) {
                throw new IllegalStateException("owner closed");
            }
            owned.push(resource); // Register after resource creation succeeds.
            return resource;
        }

        @Override
        public void close() {
            if (closed) {
                return;
            }
            closed = true;

            Throwable primary = null;

            // LIFO: worker, repository, pool.
            // Attempt to close all even if one close() fails.
            while (!owned.isEmpty()) {
                Managed resource = owned.pop();
                try {
                    resource.close();
                } catch (RuntimeException | Error failure) {
                    if (primary == null) {
                        primary = failure;
                    } else if (primary != failure) {
                        primary.addSuppressed(failure);
                    }
                }
            }

            if (primary instanceof RuntimeException failure) {
                throw failure;
            }
            if (primary instanceof Error failure) {
                throw failure;
            }
        }
    }

    static final class Application implements Managed {
        private final Worker worker;
        private final ResourceOwner owner;

        Application(Worker worker, ResourceOwner owner) {
            this.worker = Objects.requireNonNull(worker);
            this.owner = Objects.requireNonNull(owner);
        }

        void handle(String id) {
            worker.execute(id);
        }

        @Override
        public void close() {
            owner.close();
        }
    }

    // Composition root: wires the graph and handles startup failure.
    static Application bootstrap(
            List<String> events,
            boolean failAfterRepository) {

        ResourceOwner owner = new ResourceOwner();

        try {
            Pool pool = owner.own(new Pool(events));
            Repository repository = owner.own(
                new Repository(pool, events));

            // Simulate a failed startup check after creating 2 resources.
            if (failAfterRepository) {
                throw new IllegalStateException(
                    "startup check failed");
            }

            Worker worker = owner.own(new Worker(repository, events));
            return new Application(worker, owner);

        } catch (RuntimeException | Error startupFailure) {
            // If startup fails, do not return an incomplete graph.
            try {
                owner.close();
            } catch (RuntimeException | Error cleanupFailure) {
                if (cleanupFailure != startupFailure) {
                    startupFailure.addSuppressed(cleanupFailure);
                }
            }
            throw startupFailure;
        }
    }

    public static void main(String[] args) {
        List<String> events = new ArrayList<>();

        try (Application app = bootstrap(events, false)) {
            app.handle("INV-1");
        }

        events.forEach(System.out::println);
    }
}
```

Compile and run:

```bash
javac OwnershipOrderDemo.java
java OwnershipOrderDemo
```

Expected output:

```text
open pool
open repository
create worker
save INV-1
close worker
close repository
close pool
```

### Why Is That Order Correct?

`ResourceOwner.own(...)` only registers a resource **after that resource's constructor returns**. Building the graph in dependency order pushes `Pool` onto the stack first, then `Repository`, then `Worker`. `Deque.push(...)` places each new item on top of the stack; `pop()` retrieves the newest item first, so the closing sequence is worker → repository → pool.

In the example, `Worker.close()` calls `repository.ensureOpen()` and `Repository.close()` calls `pool.ensureOpen()`. If you closed the pool before the repository, or the repository before the worker, an `IllegalStateException` would occur. Those checks simulate real cleanup that still needs its dependency alive to flush data or unregister callbacks.

Calling `Application.close()` simply delegates to `owner.close()`. `Application` is the lifetime boundary owned by the caller; `ResourceOwner` centralizes closing the graph's resources. Calling `close()` twice in the example is safe because the owner has a `closed` flag, yet **you should not assume every real close API is idempotent**.

### Scope of the Example

The code intentionally **runs sequentially**. `events` is an `ArrayList`, and the `closed` flags are plain `boolean`s; they are not meant to manage shutdown while requests are running across multiple threads. If there is a real executor or listener, the steps to stop accepting work and wait for in-flight work to complete must be designed before closing underlying dependencies.

`Repository` in the example implements `Managed` to make the closing order visible. In a real system, a plain repository that only borrows a `DataSource` may not need `close()`; in that case, simply stop active consumers and close the pool at its proper owner.

## 6. Testing Closing Order and Startup Failure Scenarios

To verify the mechanism independently, save `OwnershipOrderCheck.java` in the same directory as `OwnershipOrderDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;

public final class OwnershipOrderCheck {
    public static void main(String[] args) {
        // Case 1: a normal working session.
        List<String> normal = new ArrayList<>();

        try (OwnershipOrderDemo.Application app =
                OwnershipOrderDemo.bootstrap(normal, false)) {
            app.handle("INV-1");
        }

        List<String> normalExpected = List.of(
            "open pool",
            "open repository",
            "create worker",
            "save INV-1",
            "close worker",
            "close repository",
            "close pool"
        );

        if (!normal.equals(normalExpected)) {
            throw new AssertionError("Wrong normal order: " + normal);
        }

        // Case 2: startup fails after creating repository.
        List<String> failedStartup = new ArrayList<>();

        boolean failed = false;
        try {
            OwnershipOrderDemo.bootstrap(failedStartup, true);
        } catch (IllegalStateException expected) {
            failed = "startup check failed".equals(
                expected.getMessage());
        }

        if (!failed) {
            throw new AssertionError(
                "Expected startup check failure");
        }

        List<String> failedExpected = List.of(
            "open pool",
            "open repository",
            "close repository",
            "close pool"
        );

        if (!failedStartup.equals(failedExpected)) {
            throw new AssertionError(
                "Wrong failed-startup order: " + failedStartup);
        }

        // Case 3: repeated close does not close resources repeatedly.
        List<String> repeated = new ArrayList<>();
        OwnershipOrderDemo.Application app =
            OwnershipOrderDemo.bootstrap(repeated, false);

        app.close();
        app.close();

        if (!repeated.equals(List.of(
                "open pool",
                "open repository",
                "create worker",
                "close worker",
                "close repository",
                "close pool"))) {
            throw new AssertionError(
                "Resources were closed more than once");
        }

        System.out.println("PASS");
    }
}
```

Run:

```bash
javac OwnershipOrderDemo.java OwnershipOrderCheck.java
java OwnershipOrderCheck
```

Expected output: `PASS`.

These three cases test different boundaries. The normal path verifies release order along dependency relationships. Startup failure verifies that already-created resources are not abandoned and that a half-initialized application is never returned. Repeated closing tests the idempotent contract advertised by **this example's** `ResourceOwner`.

This is sequence testing with fakes; it does not test transactions, network I/O, or third-party library shutdown behavior. With real resources, you must add integration tests for timeouts, cancellation, retries, and close failures per the specific API.

## 7. What If an Initialization Step Fails Mid-Way?

Suppose the composition root has already opened `Pool` and created `Repository`, but fails to start the worker. If it merely throws an exception, the pool may keep holding sockets, threads, or file descriptors.

The principle is: **every resource created successfully must have a cleanup path if a subsequent step fails**. In the example, resources are registered with `ResourceOwner` immediately after successful initialization. When an error occurs, the composition root closes the existing stack in reverse order.

```text
Startup:
   1. Pool opened              ✔
   2. Repository created       ✔
   3. Worker/health check      ✘

Startup rollback:
   1. Close Repository
   2. Close Pool
   3. Preserve the original startup failure cause
```

A subtler case is **a constructor or factory partially opening a resource and then throwing an error before returning the instance**. For example, a factory opens a socket but fails while configuring TLS. The caller has not received an `AutoCloseable` yet to register with an owner. Here **the factory must clean up what it partially allocated** using `try`/`finally` or `try-with-resources` before throwing the error.

```java
// Conceptual illustration inside a factory with an intermediate resource.
Socket socket = openSocket();
try {
    return configureAndTransferOwnership(socket);
} catch (RuntimeException | Error failure) {
    try {
        socket.close();
    } catch (Exception cleanupFailure) {
        failure.addSuppressed(cleanupFailure);
    }
    throw failure;
}
```

The snippet above is **pseudocode**: `openSocket()` and `configureAndTransferOwnership(...)` are application-defined; checked exceptions from opening the socket and the ownership transfer contract must be handled in the real implementation. If creation succeeds, the factory must guarantee only **one** owner holds final responsibility for the socket.

### Why Not Close All Resources Inside Each Constructor?

A consumer's constructor typically only receives dependencies already created outside. It is not yet their owner. Having each consumer close dependencies on failure can cause **double-close** or close a pool still used by another consumer.

For shared resources, the **composition root or lifecycle manager** is a much better place to track which resources were provisioned successfully and the order in which they must be cleaned up.

## 8. What If Closing Itself Fails?

A very practical question: during shutdown, `Worker.close()` throws an exception. Should you stop immediately, skipping the repository and pool?

If you do not attempt to close the rest, the system may leak more resources. Yet if you catch every error and silently ignore it, you lose incident diagnostics. A generally useful approach is:

1. Remember the first close failure.
2. Continue **attempting** to close the remaining owned resources.
3. Attach subsequent close failures as **suppressed exceptions**.
4. Report the failure according to operational policy.

`ResourceOwner.close()` in the example uses this exact idea. When `bootstrap(...)` fails, the startup failure is preserved as the **primary error**, while cleanup errors are attached as suppressed exceptions.

Java's `try-with-resources` also supports suppressed exceptions: if the `try` body already threw an error, an error from `close()` typically does not replace the original error, but is appended to it. This helps identify both the **root cause** and issues occurring during cleanup.

Short example:

```java
try (AutoCloseable resource = () -> {
        throw new IllegalStateException("close failed");
    }) {
    throw new IllegalArgumentException("business failed");
} catch (IllegalArgumentException failure) {
    System.out.println(failure.getMessage()); // business failed
    System.out.println(
        failure.getSuppressed()[0].getMessage()); // close failed
}
```

The illustrative resource only has a `close()` callback; the example does not depend on external infrastructure.

**It is not always safe to continue blindly after a cleanup failure.** There are resources whose failed close leaves another dependent component in an uncertain state. Distinguish *best-effort cleanup* goals from consistency guarantees, and always preserve enough logs/tracing for diagnosis.

## 9. Rules for Shared Resources and Per-Request Resources

In web applications, multiple layers of ownership usually coexist:

```text
Application owner
  ├── HttpListener
  ├── ConnectionPool     (shared)
  └── RequestScope #1
        └── Connection   (borrowed from pool)
        └── UnitOfWork   (per transaction)

  └── RequestScope #2
        └── Connection   (borrowed from pool)
        └── UnitOfWork   (per transaction)
```

Scope is **the boundary of usage and sharing**, while ownership indicates **who has the right to close**. In a common model:

| Resource | Who Usually Owns It? | When Is It Closed? |
|---|---|---|
| Shared pool or thread-safe client | Application root / DI container | After stopping consumers and in-flight requests using it |
| Connection borrowed from pool | Request/transaction boundary | When the operation finishes; `close()` may mean returning to pool |
| Unit of work/transaction | Unit-of-work boundary | Commit or roll back per contract, then release |
| HTTP listener or queue consumer | Startup/shutdown coordinator | Stop accepting, drain in-flight work, then release |
| Immutable configuration object | Needs no cleanup | Garbage collector reclaims memory when unreferenced |

A request must not arbitrarily close the application pool just because it was injected with the pool. Conversely, the application root should not close a running transaction's connection without a corresponding request-termination policy.

A typical shutdown flow:

```text
Turn off readiness / stop accepting new requests
                   ↓
Wait for running requests to finish (bounded)
                   ↓
Close request/transaction resources still under management
                   ↓
Stop background components, flush per contract
                   ↓
Close shared pool/clients
                   ↓
Shutdown complete
```

If requests remain after the deadline expires, you must explicitly specify cancellation, rollback, and error-response behavior. That is a system-level policy and cannot be solved merely by calling `close()` in order.

## 10. Constructor Injection, Factories, and Lifecycles in the Object Graph

**Constructor injection** makes required collaborators explicit:

```java
final class ReportWorker {
    private final ReportRepository repository;

    ReportWorker(ReportRepository repository) {
        this.repository = Objects.requireNonNull(repository);
    }
}
```

Yet constructor injection **does not by itself determine who closes the repository**. If the composition root creates the repository and passes it to the worker, the root must know whether the repository owns its own resources or merely borrows a `DataSource`.

If each call needs a short-lived resource, you can inject a factory:

```java
interface UnitOfWork extends AutoCloseable {
    void save(String id);

    @Override
    void close();
}

interface UnitOfWorkFactory {
    UnitOfWork open();
}

final class SaveService {
    private final UnitOfWorkFactory factory;

    SaveService(UnitOfWorkFactory factory) {
        this.factory = Objects.requireNonNull(factory);
    }

    void save(String id) {
        try (UnitOfWork work = factory.open()) {
            work.save(id);
        }
    }
}
```

*This is a standalone design example assuming the types are imported/defined in the same compilation unit.* `SaveService` receives the factory via its constructor, while `UnitOfWork` is opened per handling call and closed inside `try-with-resources`. The factory may use an application-scoped pool behind the scenes, yet the service does not need to own the pool.

Note: **closing a `UnitOfWork` does not by itself prove the transaction committed properly**. A production contract must specify success, rollback, exceptions, and the order of flush/commit/close.

If using a DI container, it can own the instances it creates, manage scoped beans, or invoke callbacks when the context closes. Even so, destruction semantics, shutdown ordering, and how disposable transients are handled vary across frameworks. Before registering an `AutoCloseable` or a bean with a `destroy()` hook, determine **who the owner is** and whether the container truly guarantees the required release order.

## 11. Using the Dependency Graph to Plan Shutdown

For large applications, you can maintain a simple table to avoid closing in the wrong order:

| Component | Depends On | Who Owns It | Precondition Before Closing |
|---|---|---|---|
| `QueueConsumer` | `JobHandler` | Application | Stop polling and wait for in-flight jobs |
| `JobHandler` | `Repository`, `AuditClient` | Application or request scope | No requests/jobs still using it |
| `Repository` | `ConnectionPool` | Application/request depending on implementation | Finish transactions and required flushes |
| `AuditClient` | `HttpClient` | Application | Finish or cancel in-flight sends |
| `ConnectionPool` | No application dependencies | Application | No borrowers still holding connections |
| `HttpClient` | No application dependencies | Application | No background requests needing the client |

From the table above, we identify constraints `QueueConsumer` → `JobHandler` → `Repository` → `ConnectionPool` and `JobHandler` → `AuditClient` → `HttpClient`. Close in the reverse order of dependency relationships, while explicitly handling unfinished jobs.

In an acyclic graph, a valid closing order can be derived from the reverse topological order of the *consumer depends on provider* relation. A **LIFO stack** is convenient when every resource is created and registered in dependency-before-consumer order with no overlapping ownership. For dynamic graphs, multiple modules, and shared resources, a simple stack may not suffice: the lifecycle manager must understand the real relationships and ownership boundaries.

### What If a Dependency Cycle Is Discovered?

For example, `ServiceA` needs `ServiceB`, yet `ServiceB` also needs `ServiceA` during shutdown. When it is impossible to determine which must close first, revisit responsibilities and lifecycle contracts. You may need to split into multiple phases:

1. **Stop accepting:** all components stop creating new work.
2. **Quiesce/drain:** finish running work, stop callbacks.
3. **Dispose:** close underlying resources once no user remains.

Phased design solves real-world constraints better than recursive `close()` calls between two services. Do not hide cycles behind a global registry or rely on arbitrary ordering.

## 12. Common Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Closing the pool before its consumers | Stopping consumers still need the pool | Stop/drain consumers first, pool last |
| Service closes an injected collaborator it does not own | Other services lose their shared dependency | Establish the owner at the composition root |
| Each request closes a singleton client | Application resource is closed prematurely | Requests close only per-request resources |
| Startup fails and ignores already-created resources | Socket, thread, or connection leak | Register ownership after each successful creation and clean up on error |
| Constructor/factory throws after partially opening a resource | Caller has no instance to close | Factory cleans up allocations whose ownership has not been transferred |
| One `close()` fails and remaining resources are skipped | Other resources are not released | Attempt cleanup on remaining owned resources and preserve suppressed errors |
| Closing a shared resource across multiple owners | Double-close, indeterminate state | Single explicit ownership; consumers only borrow |
| Calling `close()` without waiting for threads/callbacks to stop | Tasks keep running and use closed dependencies | Place a shutdown gate and quiescence before disposal |
| Relying on the garbage collector to close sockets | Resources are not released on time | Use `AutoCloseable` and explicit lifecycles |
| Assuming the container guarantees every closing order automatically | Bugs surface only at shutdown or rollout | Inspect framework lifecycle semantics and run integration tests |

## 13. Practice Exercises

**Exercise 1 — Redraw dependency direction.** You have `HttpListener`, `OrderService`, `OrderRepository`, and `DataSource`. Draw edge A → B when A uses B, and determine the appropriate creation order and stop/close order. Explain why the listener must stop accepting requests and drain before closing the repository.

**Exercise 2 — Add a shared branch.** In `OwnershipOrderDemo`, add an `AuditReporter` that also uses `Pool`. Register the reporter with `ResourceOwner` after the pool, then add a consumer using the reporter. Trace the closing order and verify that the pool closes only once despite having two branches.

**Exercise 3 — Try closing in the wrong order.** In a separate copy of the example, change the closing order to pool before repository. Observe the `IllegalStateException` and explain which repository behavior still requires the pool to be alive. Restore the valid order afterward.

**Exercise 4 — Trigger a cleanup error.** Create a `Managed` whose `close()` throws `IllegalStateException` and another `Managed` that records its closing in a list. Register both with the owner, call `close()`, and verify that the second resource is still attempted to close while the primary error is reported.

**Exercise 5 — Multi-step startup failure.** Open an additional intermediate resource before creating the worker, then simulate a failure in the final step. Verify that all successfully created resources are closed in reverse order and no incomplete application instance is returned.

**Exercise 6 — Distinguish owning vs. borrowing.** A `Repository` receives a `DataSource` created by the composition root, while `save(...)` borrows a `Connection` from the pool. Explain why the repository usually closes only the operation's connection, not the shared `DataSource`.

### Self-Check Questions

1. If A still uses B during shutdown, should the closing order be A then B, or B then A?
2. Does a constructor receiving an `AutoCloseable` make the consumer its owner?
3. Why must consumer branches be closed before closing a shared resource?
4. When startup throws an error after creating two resources, what is responsible for closing them?
5. If a factory partially opens a socket and throws an exception before returning an instance, who must clean up?
6. Why is `try-with-resources` useful when multiple resources are declared in dependency order?
7. When one `close()` throws an error, how do you preserve the initial error while still attempting cleanup?
8. Why does shutting down an async system require extra steps to stop accepting work and drain?

**Hints:** (1) A before B; (2) no, ownership requires a contract; (3) so no consumer uses a closed resource; (4) the composition root/lifecycle owner; (5) the factory; (6) Java closes in reverse declaration order; (7) keep the primary exception, attach suppressed exceptions, and perform best-effort cleanup; (8) callbacks/threads may still use dependencies after close is invoked.

## Key Takeaways

- **Release by dependency relationships:** a consumer must stop using a dependency before the dependency is closed; for simple graphs, closing order is usually the reverse of creation order.
- **Ownership differs from injection:** receiving a dependency via constructor only grants usage; it does not automatically grant closing rights.
- **Shared resources have one clear owner** and are only closed after all users finish; per-request/transaction resources are closed at their corresponding scope boundaries.
- **Failed startups need partial cleanup:** successfully created resources must be released; factories are responsible for partially created internals not yet handed over.
- **Closing can fail:** attempt to release remaining resources and preserve the primary error together with suppressed exceptions for diagnosis.
- **Manual DI makes lifecycles visible:** the composition root creates and owns the object graph; a DI container can assist with lifecycles, yet ordering and release contracts still need verification.

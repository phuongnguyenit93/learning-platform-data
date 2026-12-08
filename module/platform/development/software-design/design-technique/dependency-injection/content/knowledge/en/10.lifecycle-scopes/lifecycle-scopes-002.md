# Application-Wide, Request-Scoped, and Transient Instances

When using **Dependency Injection (DI)**, passing collaborators into a constructor only answers the question **“where does this object receive its dependencies from?”**. Another equally important question is: **“when is a new instance created, who shares that instance, and when does its lifecycle end?”**

Three common ways to organize this are:

- **Application-wide:** one instance serves multiple components or multiple units of work within a specific application/container boundary.
- **Request-scoped:** each request gets its own instance, while components participating in the *same request* can share that instance.
- **New per resolution (transient/prototype):** each request asking a provider for a dependency can receive a new instance; the provider does not retain the instance for reuse under this policy.

These three terms are often mentioned alongside **singleton**, **request scope**, and **transient/prototype**. However, the exact semantics regarding creation timing, instance retrieval, and release responsibility depend on the DI container. This lesson uses **plain Java** to make the mechanisms clear before relating them to containers.

## 1. Distinguishing *Scope* from *Lifetime*

**Scope** specifies the boundary within which callers requesting a dependency can receive **the same instance**. **Lifetime** describes the span of time during which an instance is created, used, and terminated.

The two aspects are often related, yet not identical. An object can be registered as shared and created lazily on first use. A transient object can be freshly created upon resolution, yet live for a very long time if a shared object retains a reference to it. Therefore:

> **Scope determines the policy for providing and sharing instances; actual lifetime also depends on where references are held and how resources are released.**

Consider an ordering application with:

- `MetricsCounter` that only counts successful operations, safe for concurrent sharing across threads.
- `RequestWorkspace` holding information and resources related to **one request**.
- `FormatToken` creating only a temporary label for a small processing step, with no need to share.

Expected object graph:

```text
ApplicationRoot
   │
   ├── MetricsCounter ───────────────────┐  shared across the app
   │                                     │
   ├── RequestScope(REQ-1)               │
   │     ├── RequestWorkspace #1 ────────┤  shared within the same request
   │     ├── RequestHandler #1           │
   │     └── resolve FormatToken         │
   │            ├── FormatToken #1       │  new on each resolution
   │            └── FormatToken #2       │
   │
   └── RequestScope(REQ-2)
         ├── RequestWorkspace #2 ────────┘  different requests get different instances
         ├── RequestHandler #2
         └── resolve FormatToken
                └── FormatToken #3
```

There is no rule saying “class A must always be a singleton” or “interface B must always be request-scoped.” Scope is a **wiring decision** based on the implementation's responsibilities, state, and concurrency safety.

## 2. Comparing the Three Provisioning Policies

| Criterion | Application-wide | Request-scoped | New per resolution |
|---|---|---|---|
| Sharing boundary | Consumers within one application/container | Consumers within the same request/scope | Normally not shared automatically between two resolutions |
| Creation time | At startup or on first use, depending on configuration | When the request starts or when first needed in the request | When calling the factory/provider/resolve |
| Reasonable examples | Thread-safe shared client/pool, thread-safe counter, immutable policy | Request metadata, per-request unit of work, request authorization context | Formatter with local state, short-lived processing object |
| Pitfalls to avoid | Holding request data or unsafe mutable state | Letting the instance escape the request boundary | Confusing “new per resolution” with “new per method call”; failing to close created resources |
| End of lifetime | When the application owner/container closes | When the request/scope closes | Owned by the receiver or the scope/container, depending on contract |

Some systems also have **transaction scope**, **session scope**, **thread scope**, **job scope**, or user-defined scopes. Request scope does not necessarily mean HTTP: a message, job, or CLI command can be the *unit of work* for which the application chooses to open and close a scope.

### How Exact Is “Application-Wide”?

In a DI container, singleton usually means **one instance per registration within a container/context**, not one unique object across the entire machine, entire JVM, or entire service cluster. Two separately launched applications, two containers, or two independent registrations can have different instances.

In manual DI, we create one instance in the composition root and pass that exact instance to the consumers that need to share it. You do not need to write the **Singleton pattern** with a `private static instance`. A variable created once and injected consistently is enough to implement a sharing policy.

## 3. Application-Wide Sharing: Benefits and Conditions

A shared instance can save initialization overhead and maintain intentional shared state. For example, a database connection pool is typically a resource created at the application boundary, while each connection borrowed from the pool has its own lifetime.

```java
MetricsCounter shared = new MetricsCounter();

OrderService orderService = new OrderService(shared);
RefundService refundService = new RefundService(shared);
// Both receive the exact same MetricsCounter instance.
```

This illustrates wiring code assuming the classes are already declared. The critical condition is that **the shared instance must fit the application's concurrency and ownership model**.

An unsafe example:

```java
final class UnsafeCounter {
    private int count;

    void increment() {
        count++; // Not an atomic operation.
    }

    int value() {
        return count;
    }
}
```

If multiple threads call `increment()`, the count can become inaccurate because `count++` is a read-increment-write sequence. Simply marking a dependency as singleton does not automatically protect mutable state. You can use an appropriate synchronization mechanism or a concurrency-ready type:

```java
import java.util.concurrent.atomic.AtomicInteger;

final class MetricsCounter {
    private final AtomicInteger operations = new AtomicInteger();

    void record() {
        operations.incrementAndGet();
    }

    int total() {
        return operations.get();
    }
}
```

`AtomicInteger` makes incrementing and reading in this example safe under its atomic contract; that **does not mean every multi-step logic on the same object is automatically safe**. A shared dependency must also avoid storing request-specific state such as `currentUserId` or `currentTransaction` in fields.

## 4. Request-Scoped: Shared Within, Isolated Across Requests

Suppose `CheckoutHandler` and `PaymentService` both need the working context of the current request. We want:

- During request `REQ-1`, related components use the same `RequestWorkspace #1`.
- In request `REQ-2`, they use a different `RequestWorkspace #2`.
- When `REQ-1` finishes, resources bound to `RequestWorkspace #1` are closed or released.

This is the idea of **request scope**, which is not synonymous with “every method call creates an instance.”

```text
REQ-1
  CheckoutHandler ──┐
                     ├── RequestWorkspace #1
  PaymentService ───┘

REQ-2
  CheckoutHandler ──┐
                     ├── RequestWorkspace #2
  PaymentService ───┘
```

The scope creation point should sit at the request/job boundary, such as HTTP middleware, a message consumer, or a command dispatcher. The application's composition root can use a `RequestScopeFactory` to create a separate scope for each unit of work.

If one request makes three calls to a repository, you do not necessarily need three repository instances if the repository is designed to be shared within the request. Conversely, if each operation requires an independent transaction, the transaction scope may be shorter than the request. **Do not choose a scope solely by class name.**

### Request Scope Does Not Replace Per-Call Input Data

Caller-supplied `orderId`, `quantity`, or `paymentMethod` typically remain method parameters or DTOs. Just because data appears during a request does not mean every value must be registered in the container as a request-scoped bean.

A context can include shared metadata genuinely needed throughout the request (such as a trace ID or authenticated metadata), but it needs a clear contract; do not turn context into an “all-purpose data bag” that every service queries arbitrarily.

## 5. New Per Resolution: Different from “New Per Use”

With **transient**, the keyword to note is **resolution** — the act of obtaining a dependency from a factory, provider, or container. Calling a factory twice usually yields two different instances:

```java
Supplier<FormatToken> tokens = FormatToken::new;

FormatToken first = tokens.get();
FormatToken second = tokens.get();

System.out.println(first == second); // false
```

This sketch assumes `java.util.function.Supplier` is imported and `FormatToken` is defined.

However, if a transient instance is injected into the constructor of a shared service:

```java
final class ReportService {
    private final FormatToken token;

    ReportService(FormatToken token) {
        this.token = token;
    }

    String createReport() {
        return token.decorate("report");
    }
}
```

`token` is supplied **once when `ReportService` is constructed**. Subsequent calls to `createReport()` reuse **the same instance stored in the field**, even though the source registration is transient. To create a fresh token for each processing run, you can inject **the capability to create/obtain a new one**:

```java
final class ReportService {
    private final Supplier<FormatToken> tokens;

    ReportService(Supplier<FormatToken> tokens) {
        this.tokens = Objects.requireNonNull(tokens);
    }

    String createReport() {
        return tokens.get().decorate("report");
    }
}
```

This is **factory/provider injection**: the injected collaborator is a provider, while the creation timing of `FormatToken` is placed at the processing boundary. Plain Java achieves this with `Supplier`; a DI container may offer `Provider<T>`, an object factory, or a scoped proxy depending on the ecosystem. Not every API named `get()` has the same semantics, so read the framework's contract.

## 6. Complete Plain Java Example: Three Scopes in One Application

We simulate an application handling requests with **three different provisioning mechanisms**:

1. `OperationCounter` shared across an `ApplicationRoot`.
2. `RequestWorkspace` and `RequestHandler` created **once per `RequestScope`**.
3. `FormatToken` created anew on each call to `resolveToken()`.

The code also demonstrates **constructor injection**, **composition root**, provider passing via method reference, and explicit scope closing. Save the full code as `ScopeDemo.java` and run with Java 17 or higher:

```java
import java.util.Objects;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;

public final class ScopeDemo {

    // Shared within the boundary of one application root.
    static final class OperationCounter implements AutoCloseable {
        private final AtomicInteger total = new AtomicInteger();
        private final AtomicBoolean closed = new AtomicBoolean();

        void record() {
            if (closed.get()) {
                throw new IllegalStateException("Counter is closed");
            }
            total.incrementAndGet();
        }

        int total() {
            return total.get();
        }

        @Override
        public void close() {
            closed.set(true);
        }
    }

    // Created anew on each resolution.
    static final class FormatToken {
        private static final AtomicInteger sequence = new AtomicInteger();
        private final int id = sequence.incrementAndGet();

        int id() {
            return id;
        }

        String decorate(String text) {
            return text + "#" + id;
        }
    }

    // Owned and shared within exactly one request.
    static final class RequestWorkspace implements AutoCloseable {
        private static final AtomicInteger sequence = new AtomicInteger();

        private final int id = sequence.incrementAndGet();
        private final String requestId;
        private final OperationCounter counter;
        private final AtomicBoolean closed = new AtomicBoolean();

        RequestWorkspace(
                String requestId, OperationCounter counter) {
            if (requestId == null || requestId.isBlank()) {
                throw new IllegalArgumentException(
                        "requestId must not be blank");
            }
            this.requestId = requestId;
            this.counter = Objects.requireNonNull(counter);
        }

        int id() {
            return id;
        }

        void process(String operation, FormatToken token) {
            if (closed.get()) {
                throw new IllegalStateException(
                        "Request workspace is closed");
            }
            Objects.requireNonNull(operation, "operation");
            Objects.requireNonNull(token, "token");

            String label = token.decorate(operation);
            // Example only records the operation, without real networking.
            counter.record();
        }

        @Override
        public void close() {
            closed.set(true);
        }
    }

    // Handler receives a request dependency and a transient provider.
    static final class RequestHandler {
        private final RequestWorkspace workspace;
        private final Supplier<FormatToken> tokens;

        RequestHandler(
                RequestWorkspace workspace,
                Supplier<FormatToken> tokens) {
            this.workspace = Objects.requireNonNull(workspace);
            this.tokens = Objects.requireNonNull(tokens);
        }

        void handle(String operation) {
            workspace.process(operation, tokens.get());
        }
    }

    // Request scope created and closed at the unit-of-work boundary.
    static final class RequestScope implements AutoCloseable {
        private final RequestWorkspace workspace;
        private final RequestHandler handler;
        private final AtomicBoolean closed = new AtomicBoolean();

        RequestScope(OperationCounter shared, String requestId) {
            this.workspace = new RequestWorkspace(requestId, shared);
            this.handler = new RequestHandler(
                    workspace, this::resolveToken);
        }

        RequestWorkspace workspace() {
            ensureOpen();
            return workspace;
        }

        RequestHandler handler() {
            ensureOpen();
            return handler;
        }

        FormatToken resolveToken() {
            ensureOpen();
            return new FormatToken();
        }

        private void ensureOpen() {
            if (closed.get()) {
                throw new IllegalStateException("Request is closed");
            }
        }

        @Override
        public void close() {
            if (closed.compareAndSet(false, true)) {
                workspace.close();
            }
        }
    }

    // Composition root: decides scopes and ownership.
    static final class ApplicationRoot implements AutoCloseable {
        private final OperationCounter counter = new OperationCounter();
        private final AtomicBoolean closed = new AtomicBoolean();

        OperationCounter counter() {
            ensureOpen();
            return counter;
        }

        RequestScope beginRequest(String requestId) {
            ensureOpen();
            return new RequestScope(counter, requestId);
        }

        private void ensureOpen() {
            if (closed.get()) {
                throw new IllegalStateException(
                        "Application is closed");
            }
        }

        @Override
        public void close() {
            if (closed.compareAndSet(false, true)) {
                counter.close();
            }
        }
    }

    public static void main(String[] args) {
        try (ApplicationRoot app = new ApplicationRoot()) {
            System.out.println(
                "Shared counter: " + (app.counter() == app.counter()));

            int firstWorkspaceId;

            try (RequestScope request = app.beginRequest("REQ-1")) {
                RequestWorkspace workspace = request.workspace();
                firstWorkspaceId = workspace.id();

                System.out.println(
                    "Same workspace in REQ-1: "
                        + (workspace == request.workspace()));

                FormatToken first = request.resolveToken();
                FormatToken second = request.resolveToken();
                System.out.println(
                    "New token per resolution: "
                        + (first != second));

                request.handler().handle("create");
                request.handler().handle("confirm");
            }

            try (RequestScope request = app.beginRequest("REQ-2")) {
                System.out.println(
                    "Different workspace across requests: "
                        + (firstWorkspaceId != request.workspace().id()));
                request.handler().handle("approve");
            }

            System.out.println(
                "Operations recorded: " + app.counter().total());
        }
    }
}
```

Run:

```bash
javac ScopeDemo.java
java ScopeDemo
```

Expected output:

```text
Shared counter: true
Same workspace in REQ-1: true
New token per resolution: true
Different workspace across requests: true
Operations recorded: 3
```

### Reading the Example in Object Creation Order

`ApplicationRoot` creates exactly one `OperationCounter` and retains it throughout the application's lifecycle. Both calls to `beginRequest(...)` receive the same counter object.

Each `beginRequest(...)` creates **a new `RequestScope`**. Inside the scope constructor, `RequestWorkspace` and `RequestHandler` are created once. Two calls to `request.workspace()` return the same reference, whereas two different scopes have different workspaces.

Each call to `request.resolveToken()` executes `new FormatToken()`. `RequestHandler` receives a `Supplier<FormatToken>` and calls `get()` when handling an operation. Thus, even though the handler is reused throughout the request, each operation receives a fresh token.

`RequestScope` is closed upon exiting `try-with-resources`. `RequestWorkspace.process(...)` rejects operations after the scope ends. `ApplicationRoot` closes the counter when the application terminates.

### What Is Simulated and What Is Not?

The code simulates request boundaries via `beginRequest(...)`, **without opening an HTTP server** or spawning threads. It lets us observe the semantics in plain Java, though it does not yet cover concurrent requests, cancellation, timeouts, or graceful shutdown.

`OperationCounter` uses `AtomicInteger` for counting, but the “is closed” check and increment do not form a single atomic transaction. An application with concurrent access must clearly define boundaries for stopping new work, awaiting in-flight requests, and closing the root last. Do not assume `AtomicBoolean` alone solves all lifecycle concurrency.

In `RequestWorkspace.process`, the `label` variable merely shows a token being used to transform text. A real application might include that label in the output or logs; this example cares only about operation counts and instance identity.

## 7. Testing Scope and Request Closing in Plain Java

You can write a separate test program to verify **identity, isolation, and lifetime** without a DI container. Save the code below as `ScopeDemoCheck.java` in the same directory as `ScopeDemo.java`:

```java
public final class ScopeDemoCheck {
    public static void main(String[] args) {
        ScopeDemo.RequestWorkspace closedWorkspace;

        try (ScopeDemo.ApplicationRoot app =
                     new ScopeDemo.ApplicationRoot()) {

            ScopeDemo.OperationCounter shared = app.counter();
            if (shared != app.counter()) {
                throw new AssertionError(
                        "Application dependency was not shared");
            }

            try (ScopeDemo.RequestScope first =
                         app.beginRequest("REQ-1")) {
                closedWorkspace = first.workspace();

                if (first.workspace() != closedWorkspace
                        || first.handler() != first.handler()) {
                    throw new AssertionError(
                        "Request dependencies were not shared");
                }

                if (first.resolveToken() == first.resolveToken()) {
                    throw new AssertionError(
                        "Transient dependency was reused");
                }

                first.handler().handle("create");
                first.handler().handle("confirm");
            }

            // Request already closed: an old reference must no longer be used.
            boolean rejected = false;
            try {
                closedWorkspace.process(
                    "late", new ScopeDemo.FormatToken());
            } catch (IllegalStateException expected) {
                rejected = true;
            }
            if (!rejected) {
                throw new AssertionError(
                    "Closed workspace still accepted work");
            }

            try (ScopeDemo.RequestScope second =
                         app.beginRequest("REQ-2")) {
                if (second.workspace() == closedWorkspace) {
                    throw new AssertionError(
                        "Workspace leaked across requests");
                }
                second.handler().handle("approve");
            }

            if (shared.total() != 3) {
                throw new AssertionError(
                    "Expected three operations, got "
                        + shared.total());
            }
        }

        System.out.println("PASS");
    }
}
```

Run:

```bash
javac ScopeDemo.java ScopeDemoCheck.java
java ScopeDemoCheck
```

Expected output: `PASS`.

The program verifies that the application dependency is shared; request dependencies are the same instance within a scope and different across scopes; transient dependencies are newly created per resolution; and a closed workspace no longer accepts work. That checks **wiring policy**, while the business correctness of each collaborator should be tested separately.

## 8. Why Should a Short Scope Not Be Held Inside a Long Scope?

A dangerous error is a **captive dependency**: a long-lived object holds a direct reference to a dependency designed to be valid only within a shorter lifetime.

```text
Lifetime mismatch:

ApplicationScope (long-lived)
       │
       ▼
Singleton OrderProcessor
       │ directly retains
       ▼
RequestWorkspace from REQ-1 (already closed)
       │
       └── REQ-2 still accidentally uses REQ-1
```

Anti-pattern example:

```java
final class OrderProcessor {
    private final RequestWorkspace workspace;

    // If OrderProcessor is created once at application scope,
    // the workspace from the first request may be retained too long.
    OrderProcessor(RequestWorkspace workspace) {
        this.workspace = workspace;
    }

    void processOrder(String orderId) {
        workspace.process(orderId, new FormatToken());
    }
}
```

*The snippet above illustrates when `RequestWorkspace` and `FormatToken` exist in the same context.* The problem is not constructor injection itself; the problem is that **the composition root chose incompatible lifetimes**.

There are three common ways to fix this:

1. Create `OrderProcessor` **within the same request scope** as `RequestWorkspace` if it truly belongs to the request.
2. Keep `OrderProcessor` at application scope, but **pass the needed data/context per call** if it does not need to hold the request dependency.
3. Inject a **factory or a mechanism to access the active scope with a narrow contract** instead of holding the short-lived instance directly. When resolving a resource, ensure a valid scope is active and release it via the proper owner.

Some DI containers provide scoped proxies or validate mismatches when building the graph. Some containers only check at runtime, and injecting a transient into a singleton can be completely allowed. **Do not assume the container will automatically detect every captive dependency.** Check the specific framework's contract and validation rules.

### Transient Dependencies Can Also Be Retained Long-Term

If a shared `ReportService` receives a transient `FormatToken` **directly via its constructor**, that token can live as long as `ReportService` because the service retains the reference. This does not violate the “new at resolution” rule: at the time `ReportService` was created there was one resolution, and afterward no new resolution of the token occurs.

If the token carries mutable state specific to each run, keeping it long-term will cause concurrency bugs or state contamination. When you genuinely need one instance per operation, inject a factory/provider and call it at the right moment.

## 9. Lifecycle, Ownership, and Resources Requiring Closing

Scopes are used to **share** and **manage lifetimes**, but lifetime is not simply “letting the garbage collector reclaim memory.”

- Objects containing only immutable data generally do not need a `close()` step; when unreferenced, the JVM can reclaim their memory.
- Connections, file handles, sockets, transactions, schedulers, or thread pools typically hold **off-heap resources** and require explicit release mechanisms.
- If a factory creates a resource for the caller to own, the caller or request scope must close it when finished.
- If the container owns a shared resource, the container or application lifecycle manager typically closes it at shutdown.

Ownership diagram:

```text
ApplicationRoot
   ├── creates ConnectionPool ────────────┐
   ├── creates RequestScope REQ-1         │
   │     └── borrows Connection from pool │
   │            └── closes/returns to pool│
   ├── creates RequestScope REQ-2         │
   │     └── borrows Connection from pool │
   │            └── closes/returns to pool│
   └── closes ConnectionPool <────────────┘
```

In practice, `Connection.close()` may have the semantics of **returning the connection to the pool** rather than closing the physical connection; this depends on the library. Even so, ownership boundaries remain a core requirement.

A transient that opens a new resource on each resolution can leak if the consumer forgets to close it. Some containers track disposable transients and retain them to close at the end of the scope; this can inadvertently keep many objects alive longer than intended. Therefore, **do not use transient as a default solution for every short-lived resource**. You must know who calls `close()` and whether closing timing matches resource consumption.

### Closing in Dependency Order

Suppose the root owns `ClientPool` and a `Worker` that uses the pool. Normally the worker must stop before the pool is closed:

```text
Initialization: ClientPool → Worker
Shutdown:       Worker → ClientPool
```

Otherwise, the worker might still be processing a job and using a pool that was just closed. When multiple concurrent requests exist, the shutdown sequence should block new work, allow in-flight work to complete according to policy, and then close shared resources.

## 10. Scope in Asynchronous and Multi-Threaded Applications

Request boundaries in a web server do not necessarily match **a single thread**. A request can start on thread A, resume on thread B after an asynchronous operation, and finish on thread C.

Therefore, **thread-local does not automatically mean request-local**:

- Thread pools reuse threads across many requests.
- Requests can hop across threads due to executors, callbacks, or reactive pipelines.
- Forgetting to clear a `ThreadLocal` can leak the previous request's data into subsequent work.
- With context propagation mechanisms, you must understand how capture/restore works, when the scope ends, and how cancellation is handled.

In plain Java, a simple way to avoid relying on the current thread is to **pass the request context or collaborator along call boundaries**. If a framework manages request scope, use the framework's official propagation mechanism and avoid keeping references after the request ends.

Explicit API example:

```java
record RequestData(String requestId, String userId) {}

final class AuditService {
    void writeAudit(RequestData request, String action) {
        // Uses data from the call, rather than looking up an arbitrary
        // "current request" from a global thread-local.
    }
}
```

This snippet only illustrates design direction. If `AuditService` must use a connection or transaction, that dependency must be supplied and managed in the appropriate scope.

## 11. When Using a DI Container: Differences in Resolution

Containers typically offer similar lifetime registration mechanisms:

| Concept | General intent | What to verify in the framework |
|---|---|---|
| Singleton / application-scoped | Share one instance within a container boundary | Scope of the context; eager vs. lazy creation; when it is disposed |
| Request / scoped | One instance for the active scope | How scopes open/close; async requests; whether injection into a singleton is allowed |
| Transient / prototype | Created anew whenever the container is asked to provide it | When resolution occurs; who owns and disposes the created instance |

**Illustrative semantics example, not mandatory configuration for a specific framework:**

```text
register(OperationCounter, application)
register(RequestWorkspace, request)
register(FormatToken, transient)

app = buildContainer()
request1 = app.openScope()
a = request1.resolve(RequestWorkspace) // instance X
b = request1.resolve(RequestWorkspace) // still X

t1 = request1.resolve(FormatToken)      // instance Y
t2 = request1.resolve(FormatToken)      // instance Z

request1.close()
app.close()
```

In Spring, a singleton bean is normally scoped per application context; request scope requires an active request context. Prototype creates an instance when the bean is requested to be created/resolved; injecting a prototype directly into a singleton does not automatically make it swap instances on every method call. Other frameworks have their own models and terminology, so avoid blindly copying configurations or guessing semantics across platforms.

Regardless of the framework, the **composition root** remains responsible for choosing implementations and wiring the application. A DI container only automates part of the wiring; it does not automatically decide which dependencies are safe to share, how long an actual request lasts, or who owns a resource.

## 12. Choosing Scope by Responsibility

When designing a collaborator, ask in order:

1. **What mutable state does it hold?** If it only holds immutable configuration and is designed to be thread-safe, broad sharing can be reasonable. If it holds request data, a wide scope may be unsafe.
2. **Who must observe the same state?** If multiple components of the same request must see a single unit of work, share within the request rather than creating independent instances.
3. **Is creation expensive?** Network connections, pools, and caches may require sharing or factories; recreating them repeatedly can easily cause overload.
4. **When must resources be closed?** This is an ownership decision more important than labeling something singleton or transient.
5. **Do you need a new instance *per resolution* or *per operation*?** If per operation, the provider/factory must be called inside the operation; merely registering it as transient is insufficient.
6. **Does it need to work asynchronously or across multiple threads?** If so, define scope propagation, thread safety, and shutdown rules.

Some practical choices:

| Component | Commonly considered scope | Reason |
|---|---|---|
| Immutable pricing policy | Shared | Holds no per-request data; safe to share |
| HTTP client with thread-safe pooling | Shared per library contract | Reduces creation overhead and manages resources |
| Request trace / tenant context | Per-request or passed explicitly | Prevents data leakage across requests |
| Unit of work tied to a transaction | Per-transaction / unit of work | Needs a consistent commit/rollback boundary |
| Label generator with per-operation state | New when needed | Must not share one operation's state |
| DTO containing `orderId`, `quantity` | Per-call data, not necessarily a container dependency | Caller actively passes it to the use case |

These suggestions are **not universal laws**. For example, an HTTP client must be checked against the library's thread-safety documentation; a “policy” with a mutable cache needs concurrency protection; and a unit of work can have a different scope from an HTTP request.

## 13. Common Mistakes

| Symptom | Consequence | Fix |
|---|---|---|
| Singleton holds `currentRequest` in a field | Request data mixes under multiple calls | Pass DTO per method or create collaborator per request |
| Singleton directly holds a short-lived session/connection | Uses closed resources or wrong transaction | Separate scopes; inject an appropriate factory/provider |
| Uses transient but holds the instance inside a singleton forever | Still shares one object despite expecting a fresh one each time | Resolve via a provider at the moment needed |
| Uncontrolled creation of a new client/pool per request | Increases initialization cost and connection count | Share thread-safe components; distinguish pool from connection |
| Request scope relies on thread-local without cleanup | Context contamination across requests or async tasks | Bind scope to the request and propagate/close properly |
| Failing to close scope when request fails | Connection, transaction, buffer leaks | `try-with-resources`/`finally` and clear ownership |
| Closing a shared dependency from inside one request | Other requests lose the resource | Only the application-scope owner closes shared dependencies |
| Registering everything as singleton to be “fast” | Can cause races and retain sensitive state | Choose scope based on state, thread safety, and lifecycle |
| Registering everything as transient to be “safe” | Excess object creation, high cost, hard to dispose | Create anew only when state isolation actually requires it |
| Assuming the container validates all scopes | Bugs surface only at runtime or under high load | Test scopes and review the framework's validation behavior |

## 14. Practice Exercises

Use `ScopeDemo.java` to complete the following tasks.

**Exercise 1 — See clearly what “per resolution” means.** Inside `REQ-1`, call `resolveToken()` three times and compare references with `==`. Then create a single `FormatToken` and pass it into three calls to `workspace.process(...)`. Explain why the second set of three method calls **still shares the same token**, even though the token is considered transient upon creation.

**Exercise 2 — Verify request isolation.** Create two consecutive `RequestScope` instances and record each request's `workspace.id()`. Why are the two IDs different while `app.counter()` remains the same instance?

**Exercise 3 — Test lifetime after closing.** Save a reference to `RequestWorkspace`, close the scope, and then call `process(...)`. The program must throw `IllegalStateException`. Explain why the API must not retain the workspace for use in the next request.

**Exercise 4 — Spot a captive dependency.** Suppose `ReportService` is application-scoped while `CurrentUserContext` is request-scoped. Analyze the pros/cons of (a) injecting the instance directly; (b) creating `ReportService` per request; (c) passing `CurrentUserContext` via method parameters; (d) injecting a provider capable of resolving within a valid request scope.

**Exercise 5 — Real resource management.** Replace `RequestWorkspace` with a fake resource that counts `open` and `close` calls. Write a test verifying each request opens and closes exactly once even when the handler throws an exception. Then add an application-level shared resource and ensure it closes only when the application root closes.

### Self-Check

1. Must a “singleton” in a container be a single unique object across all processes?
2. Does “request-scoped” mean every method call receives a new instance?
3. If a transient is injected directly into a singleton's constructor, is each call to a singleton method guaranteed a new transient?
4. If a resource requires `close()`, who must close it when the scope ends?
5. Why do thread pools and async callbacks make relying on thread-locals for request context risky?
6. Can an immutable service be broadly shared while per-request data is still passed through method parameters?

**Answer hints:** (1) No, only within the corresponding container/registration boundary; (2) no, within the same scope an instance is usually shared; (3) no, it must be re-resolved via a provider when needed; (4) the owner according to the contract; (5) threads are reused and a request can switch threads; (6) yes, that is one way to separate a stable collaborator from per-call data.

## Key Takeaways

- **Application-wide:** the same instance is used by multiple consumers within the application/container boundary; thread safety, state, and shutdown must be considered.
- **Request-scoped:** the same request can share a dependency, while another request receives a different instance; data must be isolated and the scope closed at the right time.
- **New per resolution:** each factory/provider/resolve call can create a new object; you do **not by default** get a new object on every method invocation.
- **Scope does not replace ownership:** short-lived resources must be closed, and shared resources must not be arbitrarily closed by a single request.
- **Constructor injection and composition root** help wire the graph intentionally; plain Java is sufficient to test identity, lifecycle, captive dependencies, and instance provisioning before using a DI container.

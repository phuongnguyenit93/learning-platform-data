# Managing Scope, Initialization, and Lifecycle Termination

A **DI container** (Dependency Injection container) does more than replace `new` calls with registration configuration. When an application needs many services and many resources, the container can also take on decisions about **scope** (instance reuse boundaries), **initialization** (construction/initialization), and **lifecycle termination** (destruction/disposal). These decisions directly affect correctness, performance, testability, and resource release.

This lesson belongs to the **DI Containers** chapter of the **Dependency Injection** module. We move from **constructor injection** and the **composition root** in plain Java to how a DI container automates the object graph, then analyze what the container can manage and what the application architecture must still decide itself. A Java 17 example simulates three usage scopes and cleanup ordering without depending on Spring or any specific DI library.

## 1. What Does a DI Container Manage?

Suppose an application consists of `OrderService`, `OrderRepository`, and a connection pool. A manually written composition root might do:

~~~java
// Illustration: OrderService, JdbcOrderRepository, and
// ConnectionPool are hypothetical types in this snippet.
ConnectionPool pool = new ConnectionPool(/* config */);
OrderRepository repository = new JdbcOrderRepository(pool);
OrderService service = new OrderService(repository);
~~~

This is already **DI**: `OrderService` receives its collaborator via its constructor and does not know how the repository is constructed. As the application grows, the wiring layer must decide which objects are shared, which are created fresh, when they are initialized, and who closes the pool.

A DI container helps turn these decisions into **configuration/registrations**. General model:

~~~mermaid
flowchart TD
    Root["Composition root / application config"] --> Container["DI container"]
    Container --> Definitions["Registrations / bindings"]
    Definitions --> Scope["Scope policies"]
    Scope --> Graph["Build and inject object graph"]
    Graph --> Init["Initialize / check readiness"]
    Init --> Run["Serve operations"]
    Run --> Shutdown["End scope / close resources"]
~~~

A registration typically describes the **dependency type or key**, **how to construct the implementation**, and the desired **scope/lifecycle**. When a component needs a dependency, the container can resolve the dependency graph, reuse instances according to scope, and execute appropriate lifecycle callbacks.

**Limitation:** not every DI container supports every scope or every kind of callback in the same way. Scope names, eager/lazy creation modes, rules for calling `close()`, and responsibilities for user-supplied objects must be checked in the **specific container's documentation**.

## 2. Scope Is a Reuse Policy, Not a Fixed Property of a Class

**Scope** answers the question: *Within what boundary do requests for a dependency receive the same instance?*

| Common Scope | When Created | When Reused? | Suitable Examples |
| --- | --- | --- | --- |
| **Singleton/application** | At startup or on first resolution, depending on configuration | Same registration within one container/application context | Pools, clients, or stateless services designed to be shared |
| **Transient/prototype** | On each resolution or according to container rules | Typically not reused for that registration | Processors holding per-task state |
| **Request/scoped** | When a request/scope exists and the dependency is first needed | Within the **same request/scope**, not shared across requests | Request context, per-request unit of work |
| **Custom scope** | As defined by the application/framework | Within a session, job, transaction, or custom boundary | Session, job, or tenant context if properly designed |

Not every container provides a **request scope** out of the box; often that scope exists only when integrated with an execution environment like a web framework, or is created explicitly by the application. Nor should you assume **transient** and **prototype** have identical lifecycles and cleanup behavior across all containers.

### A Container Singleton Is Not Necessarily the Singleton Pattern

A class with a normal constructor can still be managed by a container under singleton scope. The container reuses **one instance per registration within the context boundary**; the class does not need a `static INSTANCE` field or a private constructor.

Conversely, the Singleton pattern places instance control inside the class, usually via a static access point. Two independent containers can create two singleton-scoped instances of the same type; two bindings in the same container can also produce two distinct instances. Thus, the word **singleton** in scoping does not imply a single object across the entire JVM.

### Scope Belongs to the Dependency and Does Not Propagate Automatically to the Consumer

An `OrderService` created fresh per request can still receive the **same application-wide connection pool**. Conversely, a singleton-scoped service may need a different `RequestContext` during each execution. Do not assign application scope to a request context merely because the service consuming it is a singleton.

## 3. Three Lifecycle Phases to Keep Distinct

### 3.1. Construction: Creating Objects and Resolving Dependencies

The container typically selects an implementation, obtains/initializes dependencies required by its constructor, and then invokes the target object's constructor.

Logical example: to construct `OrderService(repo)`, the container needs `OrderRepository` first; to construct the JDBC repository, it may need a pool. This ties **initialization order to the dependency graph**.

~~~mermaid
flowchart BT
    Pool["ConnectionPool"] --> Repo["JdbcOrderRepository"]
    Repo --> Service["OrderService"]
~~~

This is the **dependency-usage direction**: the repository uses the pool and the service uses the repository. When constructing the service, the container must obtain the appropriate dependencies, either creating them beforehand or using proxies/providers depending on the mechanism.

**Fail fast:** for required dependencies, missing bindings, conflicting bindings, or dependency creation failures should be surfaced as early as possible. Never silently substitute a No-Op implementation for a real database just to let the system start up.

### 3.2. Initialization: After the Object Is Constructed

Some containers support callbacks/hooks **after dependency injection**. This is where extra state validation, required resource setup, or marking a component ready according to its contract can take place.

Points to distinguish:

- **Constructor:** creates a valid object and assigns required dependencies; prefer validating arguments right away.
- **Initialization hook:** runs after container wiring according to framework rules; does not always mean the entire application is ready to serve requests.
- **Application readiness:** may require checking databases, queues, migrations, or starting servers at the application level, beyond a single object's callback.

Do not rely on an assumed callback order between independent components if the container does not guarantee that order. If A **must** finish initializing before B, express that dependency relationship and use a framework-supported initialization mechanism rather than hoping on class-scanning order.

### 3.3. Destruction: Ending Scopes and Closing Resources

When a scope/container ends, the system must release objects it **owns**, especially pools, executors, sockets, clients, and components with registered callbacks.

Some containers invoke destroy callbacks, `close()`, or a specialized lifecycle interface per registration; others require explicit cleanup declarations. For externally provided objects, the container may **lack ownership** to close them.

For example, if the root creates a pool, a repository borrows the pool, and a service borrows the repository, closing the pool must happen **after** its consumers stop using it. A container may support teardown ordering based on the dependency graph, but **you cannot assume every framework closes in exact reverse order** in every situation; verify the specific lifecycle contract.

## 4. Eager vs. Lazy Initialization

Two common instance-creation strategies:

| Strategy | Characteristics | Benefits | Risks / Trade-offs |
| --- | --- | --- | --- |
| **Eager** | Created at bootstrap or when opening a scope | Surfaces many wiring/init errors early; low cost on first use | Higher startup time and initial resource usage |
| **Lazy** | Deferred until first resolution/use | Avoids creating objects that may never be needed; lighter startup | Configuration errors may appear only on first request; higher first-use latency |

**Do not interpret lazy as "no cleanup needed."** A lazily created singleton still must be closed when the container stops **if it was created and the container is its owner**. A registration that was never initialized usually has no instance to close.

Another example: if a service uses a lazy provider, calling the provider after the scope has ended must be handled according to container rules (typically a scope/closed-context error). Do not hold onto a provider and access a closed resource from a delayed task.

## 5. Java 17 Example: Simulating Singleton, Request, and Transient Scopes

This example builds a **MiniContainer** to observe scope and lifecycle decisions. It is not a full DI library: it has no auto-discovery, qualifiers, proxies, or injection annotations. Every step is written out explicitly so you can see what a container actually has to do.

The program demonstrates:

- `SharedPool` is created **lazily once** inside the container and then shared across all requests.
- `RequestContext` is created **once per request scope**.
- `RequestHandler` is created **fresh each time a handler is requested**, while receiving the exact pool and the scope's context.
- `RequestScope.close()` closes the context; `MiniContainer.close()` closes any still-open scopes before closing the pool.
- An event log verifies **identity and cleanup order** without needing a framework or network connections.

Save the entire code into `Main.java`:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

final class SharedPool implements AutoCloseable {
    private final List<String> events;
    private boolean closed;

    SharedPool(List<String> events) {
        this.events = events;
        events.add("pool.open");
    }

    void send(String requestId, String payload) {
        if (closed) {
            throw new IllegalStateException("Pool already closed");
        }
        events.add("pool.send:" + requestId + ":" + payload);
    }

    @Override
    public void close() {
        if (!closed) {
            closed = true;
            events.add("pool.close");
        }
    }
}

final class RequestContext implements AutoCloseable {
    private final String id;
    private final List<String> events;
    private boolean closed;

    RequestContext(String id, List<String> events) {
        this.id = Objects.requireNonNull(id, "id");
        if (id.isBlank()) {
            throw new IllegalArgumentException("Blank request id");
        }
        this.events = events;
        events.add("context.open:" + id);
    }

    String id() {
        return id;
    }

    void record(String value) {
        if (closed) {
            throw new IllegalStateException("Request context closed");
        }
        events.add("context.record:" + id + ":" + value);
    }

    @Override
    public void close() {
        if (!closed) {
            closed = true;
            events.add("context.close:" + id);
        }
    }
}

// Transient object: each handler request creates a new instance.
final class RequestHandler {
    private final SharedPool pool;
    private final RequestContext context;

    RequestHandler(SharedPool pool, RequestContext context) {
        this.pool = Objects.requireNonNull(pool, "pool");
        this.context = Objects.requireNonNull(context, "context");
    }

    void handle(String payload) {
        context.record(payload);
        pool.send(context.id(), payload);
    }
}

final class RequestScope implements AutoCloseable {
    private final MiniContainer owner;
    private final RequestContext context;
    private boolean closed;

    RequestScope(MiniContainer owner, String requestId, List<String> events) {
        this.owner = owner;
        this.context = new RequestContext(requestId, events);
    }

    RequestHandler handler() {
        if (closed) {
            throw new IllegalStateException("Request scope closed");
        }
        return new RequestHandler(owner.pool(), context);
    }

    @Override
    public void close() {
        if (!closed) {
            closed = true;
            context.close();
            owner.release(this);
        }
    }
}

final class MiniContainer implements AutoCloseable {
    private final List<String> events;
    private final List<RequestScope> activeScopes = new ArrayList<>();
    private SharedPool pool;
    private boolean closed;

    MiniContainer(List<String> events) {
        this.events = Objects.requireNonNull(events, "events");
        events.add("container.start");
    }

    SharedPool pool() {
        checkOpen();
        // Lazy singleton: created on first use, then reused.
        if (pool == null) {
            pool = new SharedPool(events);
        }
        return pool;
    }

    RequestScope openRequest(String id) {
        checkOpen();
        RequestScope scope = new RequestScope(this, id, events);
        activeScopes.add(scope);
        return scope;
    }

    void release(RequestScope scope) {
        activeScopes.remove(scope);
    }

    private void checkOpen() {
        if (closed) {
            throw new IllegalStateException("Container closed");
        }
    }

    @Override
    public void close() {
        if (closed) {
            return;
        }
        // Child scopes end before application-level dependencies.
        while (!activeScopes.isEmpty()) {
            activeScopes.get(activeScopes.size() - 1).close();
        }
        if (pool != null) {
            pool.close();
        }
        closed = true;
        events.add("container.close");
    }
}

public class Main {
    public static void main(String[] args) {
        List<String> events = new ArrayList<>();

        try (MiniContainer container = new MiniContainer(events)) {
            check(events.equals(List.of("container.start")),
                    "Pool must be lazily initialized");

            SharedPool a = container.pool();
            SharedPool b = container.pool();
            check(a == b, "Pool in the same container must be one instance");

            try (RequestScope requestA = container.openRequest("A")) {
                RequestHandler h1 = requestA.handler();
                RequestHandler h2 = requestA.handler();
                check(h1 != h2, "Handler must be transient");
                h1.handle("one");
                h2.handle("two");
            }

            try (RequestScope requestB = container.openRequest("B")) {
                requestB.handler().handle("three");
            }

            check(!events.contains("pool.close"),
                    "Pool must outlive individual requests");
        }

        List<String> expected = List.of(
                "container.start",
                "pool.open",
                "context.open:A",
                "context.record:A:one",
                "pool.send:A:one",
                "context.record:A:two",
                "pool.send:A:two",
                "context.close:A",
                "context.open:B",
                "context.record:B:three",
                "pool.send:B:three",
                "context.close:B",
                "pool.close",
                "container.close"
        );
        check(events.equals(expected),
                "Wrong identity or lifecycle order: " + events);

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

In the log, `pool.open` appears only once across both requests; `context.open:A`/`context.close:A` and `context.open:B`/`context.close:B` mark two independent request scopes; `pool.close` appears **after** both contexts close. Every `requestA.handler()` call still creates a new handler, yet handlers within the same request receive the **same context**.

**Simulation limitations:** this `MiniContainer` code and event list are single-threaded and **not designed to be thread-safe for concurrent access**; production containers have their own synchronization and scope-coordination mechanisms. The example also omits multi-resource `close()` error-handling policies to stay focused on principles. Do not copy it as a production container.

## 6. Closing Scopes on Time Is Part of Correctness

A singleton-scoped service can receive a request context via method parameters or a scoped provider. What matters is that request A's context **does not leak into** request B.

~~~mermaid
flowchart TD
    Container["Application container"]
    Pool["Singleton pool"]
    ReqA["Request scope A"]
    ReqB["Request scope B"]
    CtxA["Context A"]
    CtxB["Context B"]
    HandlerA["Handler A1 / A2"]
    HandlerB["Handler B1"]
    Container --> Pool
    Container --> ReqA
    Container --> ReqB
    ReqA --> CtxA
    ReqB --> CtxB
    ReqA --> HandlerA
    ReqB --> HandlerB
    HandlerA --> CtxA
    HandlerB --> CtxB
    HandlerA --> Pool
    HandlerB --> Pool
~~~

With **manual DI**, we can model scopes using `try-with-resources` blocks as in the example. With a framework, request scopes can tie automatically to the request lifecycle, yet **asynchronous tasks and delayed callbacks** must be checked carefully: is the scope still active when the provider is accessed or the resource is used?

### Captive Dependency: A Short-Lived Dependency Held Inside a Long-Lived Object

A common bug is a singleton service holding directly onto the `RequestContext` created when the first request begins:

~~~java
// Illustration of a design bug: class holds a single-request context too long.
final class BadReportService {
    private final RequestContext context;

    BadReportService(RequestContext context) {
        this.context = context;
    }

    void generate(String reportId) {
        context.record(reportId);
    }
}
~~~

If `BadReportService` is managed under singleton scope while `RequestContext` is request-scoped, the singleton object holds a reference to a dependency with a **shorter** lifetime. The outcome can be mixed request data, accessing an already-closed context, or retaining memory too long. Many containers can detect or reject this wiring, but you should not rely solely on the container to fix the design.

Clearer solutions typically include:

- Passing needed request information via **method parameters**.
- Using a provider/proxy with **current-scope resolution semantics**, if the framework supports it and the contract is clear.
- Changing the service's scope when the service itself carries request state.

**Do not** turn `RequestContext` into a singleton just to silence an injection error; that can break isolation between users.

## 7. Who Owns and Closes Resources Provided by the Container?

Scope and ownership are related, yet **not synonymous**.

| Scenario | Owner to Consider | What Not to Assume |
| --- | --- | --- |
| Container creates a singleton pool from registration | Container/lifecycle manager per contract | That every container always calls `close()` on every pool type |
| Composition root creates HTTP client externally and supplies instance to container | Usually composition root, unless handed off | That the container naturally has permission to close a borrowed client |
| Manual provider creates a new session on every `open()` | Caller or transaction manager per factory contract | That the container knows about every created session |
| Request scope creates context with cleanup callback | Scope/lifecycle manager | That using the context after the request ends is still safe |
| Transient/prototype contains socket/file | Per specific contract of container or consumer | That a short scope means cleanup happens automatically |

An important principle: **a container only manages the lifecycle of what it has authority and mechanisms to manage**. Injecting a factory does not automatically turn every product created by that factory outside the container into a container-tracked resource.

For instance, a container may own a connection pool; each connection borrowed from the pool typically needs to be **returned** after a transaction. If a consumer closes the entire pool itself, other services can break. If connections are not returned, the pool can be exhausted even while the container operates normally.

## 8. What If Initialization or Teardown Fails?

Initialization and lifecycle failures should be accounted for when designing wiring.

**Errors in constructors or initialization hooks.** A component might open resource A successfully and then fail to create resource B. The container may only see an incomplete, unregistered object; the factory or initialization logic itself must ensure partial resources are cleaned up per contract. Do not assume the container will close resources for which it never received ownership.

**Errors when a destroy callback throws an exception.** One resource failing to close should not cause the system to skip cleaning up all other resources. A container/framework may provide an error-aggregation policy and continue shutdown; in manual DI, use `try/finally` or close multiple resources while preserving important exceptions. With `try-with-resources`, Java supports **suppressed exceptions** when both the main operation and cleanup fail.

**Shutdown ordering errors.** If a client depends on a pool, the pool cannot be closed while the client still has running tasks. You must coordinate stopping incoming requests, completing/canceling active tasks, closing consumers, and only then closing underlying dependencies per an explicit policy.

**Lazy dependencies never created.** There is no need to invoke cleanup on instances that do not exist. Yet if created, the container must know whether it needs to be closed per registration.

**Scope ends while async tasks remain.** Returning a `CompletableFuture` does not mean resources can be closed immediately. Close when the work actually finishes, or choose ownership scoped to the asynchronous task.

~~~mermaid
flowchart TD
    Stop["Stop accepting new tasks"] --> Drain["Wait for or cancel running tasks"]
    Drain --> Scoped["Close open short-lived scopes"]
    Scoped --> Consumers["Terminate consumers / callbacks"]
    Consumers --> Shared["Close shared pools/clients"]
    Shared --> End["Container closes"]
~~~

This is a **target ordering diagram**, not a guarantee that every container executes these exact steps automatically. For a specific framework, verify how it manages servers, background workers, shutdown hooks, and resource ownership.

## 9. Testability: Test Behavior and Test Wiring Separately

A unit test of `OrderService` can inject a fake repository and verify business logic **without starting the container**. Yet that unit test does not prove production registered the right scope or cleans up resources properly.

Separate two kinds of tests:

1. **Consumer unit tests:** dependencies are passed via constructors; verify logic with fakes/stubs, error timing, and business branches.
2. **Container integration/wiring tests:** create the context, resolve components, verify **identity** of singleton and request-scoped instances, configuration errors, and proper initialization/closing lifecycles.

In plain Java, `Main.java` above already verified:

- Two fetches of the pool from one container return the **same instance**.
- Two fetches of the handler within a request return **two transient instances**.
- Two requests have separate contexts while sharing the pool.
- Scopes close contexts before the application closes the pool.

With a real framework, add tests for lifecycle callbacks, conditional beans, external-factory resources, request scopes, initialization failures, and shutdown with active tasks. Running tests with fresh contexts reduces cross-test interference from shared state.

## 10. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "The container always creates dependencies right at startup." | It can be eager or lazy depending on binding/configuration. |
| "Singleton scope means only one object of this type exists in the entire JVM." | Usually one instance **per registration/context**, not one per type across all contexts. |
| "Transient objects don't need closing because GC will collect them." | If a transient holds resources, it still needs a clear owner and cleanup. |
| "Injecting into a singleton automatically makes the dependency a singleton." | Consumer and dependency scopes are separate policies; avoid captive dependencies. |
| "A singleton instance is naturally thread-safe." | Scope does not resolve race conditions on mutable state. |
| "Because the container knows the factory, it knows every object the factory creates." | Products of manual factories may live outside container management. |
| "Having a destroy annotation ensures every resource closes in the right order." | You must inspect ownership, scope, callbacks, and framework contracts. |
| "Closing the container means async tasks can be ignored." | Tasks still using resources must be safely coordinated to finish/cancel. |

## 11. Practice Exercises

**Exercise 1 — Choosing scopes.** Given `Clock`, a connection pool, a stateless formatter, `RequestContext`, and `TransactionSession`, choose reasonable initial scopes, explain state, thread-safety, and lifecycle conditions, and identify which should not be kept application-wide.

**Exercise 2 — Moving from manual DI to a container.** From the chain `Pool → Repository → Service`, write a binding table listing implementation, scope, and owner. Describe the expected initialization and teardown order without relying on a specific framework.

**Exercise 3 — Eager vs. lazy differences.** If a lazy singleton is only called in a very rare request, what happens when configuration is wrong? Propose bootstrap/wiring or readiness checks to surface the error earlier when needed.

**Exercise 4 — Captive dependency.** A singleton `NotificationService` stores `CurrentRequest` in a constructor field. Identify the cross-request leakage risk; fix it by passing request data per call or via a current-scope provider.

**Exercise 5 — Shutdown errors.** A connection pool is serving 3 async tasks. Describe the order of stopping new requests, waiting/canceling tasks, and closing the pool. If one task fails during cleanup, how should remaining resources be handled?

## 12. Self-Check

**Question 1.** Must a singleton-scoped registration use the Singleton pattern with a private constructor? **No.** A container can reuse an instance of a normal class.

**Question 2.** Are two transient resolutions guaranteed to always return two distinct objects? **Usually yes by the definition of transient**, yet you must inspect the factory/binding: if the factory itself returns a cached instance, fresh-creation semantics no longer hold.

**Question 3.** Does the container always close an `AutoCloseable` created externally by the caller and supplied as an existing instance? **You cannot assume that.** Inspect ownership and the framework contract.

**Question 4.** Why shouldn't a singleton service directly hold the `RequestContext` of the first request? **Because** the context has a shorter lifetime than the service; retaining it can mix state or access closed resources.

**Question 5.** Does lazy initialization eliminate the need for cleanup? **No.** Any instance that has been created and is owned by a scope still requires proper cleanup when that scope ends.

**Question 6.** Is a service unit test using fakes enough to prove container scopes are right? **No.** Container wiring and lifecycles must be verified in appropriate integration tests.

## Takeaways

- A **DI container** automates dependency creation/wiring **and can** manage scopes, initialization, and teardown according to registrations and lifecycle contracts.
- **Scope** governs instance reuse boundaries; singleton, transient, and request-scoped address different needs and do not automatically establish thread safety.
- **Eager/lazy** controls when objects are created; initialization failures and cleanup of partially created resources still require intentional handling.
- **Lifecycle and ownership** must be clear across the container, factories/providers, scopes, and borrowed resources. Do not assume the container closes everything just because DI is used.
- **Composition root, constructor injection, and plain Java** help you understand the object graph before adopting a container; test both service behavior and **identity, scopes, initialization, and lifecycle termination** of the actual configuration.

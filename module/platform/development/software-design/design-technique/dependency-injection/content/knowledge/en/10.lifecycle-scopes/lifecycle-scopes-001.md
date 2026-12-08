# Object Lifecycle and Instance Scope

In the **Lifecycle and Scopes** chapter of the **Dependency Injection (DI)** module, passing a dependency through a constructor only answers the question **“where does this object receive its collaborators from?”**. A properly functioning application must also answer: **“when is that collaborator created, who shares it, and who is responsible for ending its usage?”**

When learning **Dependency Injection** and **Inversion of Control (IoC)**, we separate code that **uses** dependencies from code that **creates and wires** them. However, if you wire an object carrying request-specific data into a service shared across all requests, the application can still leak state. If you create a connection pool without closing it when the process stops, injecting the right type will not release the resource. Therefore, **scope** and **lifecycle** are two design decisions that accompany constructor injection, the composition root, and plain Java testing before moving to a DI container.

After this lesson, you will be able to:

- Distinguish **instance**, **scope**, **lifecycle**, **resource ownership**, **reachability**, and **Java variable scope (lexical scope)**.
- Explain options for application-wide sharing, creating a new instance on each provision, and scoping by request, session, or job; understand why scope names depend on the runtime environment.
- Recognize the risk when a long-lived object holds a reference to an object that should only live for a single request or task.
- Manually wire and close dependencies at the **composition root** in plain Java, while testing behavior, state isolation, and resource closing.
- Understand what a DI container can automate and which design responsibilities still belong to the programmer.

## 1. Distinguishing Instance, Scope, Lifecycle, and Ownership

Consider the example:

```java
PricePolicy policy = new PricePolicy();
BookingService first = new BookingService(policy);
BookingService second = new BookingService(policy);
```

There is **one instance** of `PricePolicy` and **two instances** of `BookingService`. Both services receive the same reference value pointing to `policy`; constructor injection **does not copy** the `PricePolicy` object. If you replace the `policy` creation statement with two separate `new PricePolicy()` calls, each service will receive its own instance.

These concepts are related but answer different questions:

| Concept | Question | Example |
| --- | --- | --- |
| **Instance** | Which concrete object is created and identified at runtime? | The `PricePolicy` object created by a single `new` call |
| **Scope** | Within a usage boundary, do requests for a dependency receive the **same instance** or **different instances**? | One `PricePolicy` for the whole application, or one object per request |
| **Lifecycle** | When is an object created, initialized, used, and finished with its usage responsibility? | Creating a repository at startup, using it across requests, closing the pool on shutdown |
| **Ownership** | Who is responsible for creating, coordinating, and closing the resource? | The composition root manages the pool; the adapter closes a transaction's connection |
| **Reachability** | Is the object still referenced from points reachable by the JVM? | A field on a singleton continues holding a request object after the request ends |
| **Lexical scope** | Where in the code is a Java variable name visible? | A `local` variable is only accessible inside a `{ ... }` block |

**Scope in DI is not synonymous with Java variable visibility scope.** For example:

```java
Object saved;
{
    Object local = new Object();
    saved = local;
}
// The local variable goes out of lexical scope, but saved still references
// the same object. You cannot infer that the object has been reclaimed.
```

A scope such as “request” or “application” is a **rule for issuing and reusing instances by context**, not the exact duration the JVM keeps the object on the heap. An object may remain referenced after a request ends due to a reference-retention bug; conversely, an unused object may become eligible for collection before a logical scope ends.

## 2. Typical Lifecycle Stages

Not every class goes through all the stages below; a simple data object may simply be created, used, and then become unreferenced. For managed services and resources, picture the flow as follows:

```mermaid
flowchart LR
    A["Select implementation<br/>and configuration"] --> B["Create instance"]
    B --> C["Pass dependencies<br/>constructor injection"]
    C --> D["Initialize resources<br/>(if needed)"]
    D --> E["Use within scope"]
    E --> F["Stop accepting<br/>new work"]
    F --> G["Complete work<br/>and close resources"]
    G --> H["Unreferenced<br/>eligible for GC"]
```

Some details to understand accurately:

1. **Creation and configuration:** The composition root or container selects the concrete class, supplies constructor arguments, and completes required initialization steps. Constructor injection lets required dependencies be declared right at creation time.
2. **Ready for use:** For objects with two-phase initialization, such as opening a network connection or registering listeners after the constructor, the owning code must ensure the object is not published prematurely.
3. **Usage:** An instance may serve one task, one request, or many requests. Scope determines the instance-provisioning policy; the degree of sharing must match its state and thread safety.
4. **End of use:** New tasks must stop being accepted, in-flight tasks must be awaited or canceled according to policy, and resources owned by the application must be closed. Order can matter: a consumer typically stops before its dependencies are closed.
5. **Memory reclamation:** Once unreachable, the object **may** be collected by the garbage collector at a time chosen by the JVM. GC does not promise to run immediately after a logical scope ends.

In particular, `close()`, `shutdown()`, or a bean destroy callback **is not synonymous with garbage collection**. They are intentional **resource/behavior** termination operations. An object whose `close()` has been called can still reside on the heap; conversely, waiting for GC is not a reliable way to close files, sockets, connections, or thread pools on time.

## 3. Common Scopes and Their Limits

Scope names can differ across frameworks. The table below describes common ideas, **not a universal guarantee across all DI containers**.

| Scope | Instance provisioning rule | Suitable for | Points to watch out for |
| --- | --- | --- | --- |
| **Application / container singleton** | Usually one instance per registration within **one container/application** | Immutable policies, validated configuration, services without per-request state, clients/pools designed for sharing | Not a singleton across all JVMs; must verify thread safety and shutdown |
| **Transient / prototype** | Usually creates a new instance when requested by the wiring site | Objects with private state or operations that should not be shared | Depending on the framework, a prototype dependency injected into a singleton may be created **only once when the singleton is built** |
| **Request** | Usually one instance per HTTP request / request context | Request info, unit of work, certain transaction-scoped collaborators | Only exists when a request context is active; should not retain references after the request ends |
| **Session** | Usually shared within a user session | State genuinely tied to a session | Sessions can be long-lived, increasing memory usage; multiple requests in the same session can still run concurrently |
| **Job / task** | One instance per message handling, job, or task | Payload, retry state, per-job unit of work | This may be a **self-designed convention**, not a built-in container scope |
| **Thread** | One instance bound to a thread | Some legacy integrations or special cases | Thread pools reuse threads across many requests/jobs; thread scope **is not equivalent** to request/job scope |

A “singleton” in DI usually means **reusing one instance within the management boundary of a container or registration**. Two separate processes or two independent containers can still create two different singletons. You should not treat a singleton annotation as “one unique object across the entire distributed system.”

**Distinguishing scope from physical lifetime:** A container may stop issuing a request-scoped instance right when the request finishes and invoke cleanup callbacks; if other code retains a reference, the object may continue existing on the heap. This situation usually indicates a **state-leak or ownership bug**, not a valid feature of request scope.

### 3.1. An Example of Instance Counts

Suppose we have a `PricingPolicy` that holds no request data and a `RequestContext` containing a request ID:

```text
Application graph at startup:
  pricingPolicy #1
  bookingService #1  ----> pricingPolicy #1

Request A:
  context A   -----> bookingService #1

Request B:
  context B   -----> bookingService #1
```

This can be safe when `bookingService` **does not store** `context A/B` in a field and `pricingPolicy` has no dangerously mutable state. If `context` becomes a field on the shared `bookingService`, two requests can observe each other's data.

## 4. Deciding Scope Based on State and Behavior

Do not choose scope solely from a class name. Two classes both named `Repository` can have different usage mechanics: one repository holds a reference to a shared connection pool, while another holds a connection valid only for a single transaction.

When evaluating a dependency, ask:

1. **Does it have mutable state?** If so, does that state belong to the application, user session, request, or a single task?
2. **Can it be called concurrently?** If the instance is shared, can all methods and underlying dependencies withstand multiple threads?
3. **What is the cost of creating the object?** A plain Java policy is cheaper than opening a socket or initializing a pool, yet creation cost is not enough to dictate scope if sharing causes business bugs.
4. **What resources does the object own?** Files, HTTP connections, JDBC connections, executors, schedulers, subscriptions, or locks need clear termination rules.
5. **When does the dependent data appear?** Startup configuration can be injected into the constructor; a request ID is only known when the request arrives, so it usually travels as a method parameter or via request scope.

In Java, a `final` field only guarantees **the reference is not reassigned** after valid initialization. It does not guarantee that the referenced object is immutable or thread-safe:

```java
private final java.util.List<String> events = new java.util.ArrayList<>();

void record(String event) {
    events.add(event); // The List still mutates; ArrayList is not inherently thread-safe
}
```

If a service must be shared across requests, prefer a service that holds no per-request state; also verify the thread safety of the adapters and resources it uses. Only switch to synchronized collections or add locks when there is a specific concurrency requirement; do not use `synchronized` to mask an incorrect scope model.

## 5. Plain Java Example: One Application Graph, Multiple Requests

The following example illustrates **application scope**, **self-managed request scope**, **constructor injection**, **composition root**, and **cleanup**. We create one repository for the entire process, one reusable `OrderService`, and a separate `RequestContext` per call. The example runs sequentially for easy observation; the repository uses `ArrayList` strictly for a single-threaded demo.

Save the content to `ScopeLifecycleDemo.java` (Java 17 or higher):

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public class ScopeLifecycleDemo {
    record Order(String requestId, String product, int priceCents) { }
    record RequestContext(String requestId) { }

    @FunctionalInterface
    interface OrderRepository {
        void save(Order order);
    }

    static final class InMemoryOrderRepository
            implements OrderRepository, AutoCloseable {
        private final List<Order> saved = new ArrayList<>();
        private boolean closed;

        @Override
        public void save(Order order) {
            if (closed) {
                throw new IllegalStateException("Repository was closed");
            }
            saved.add(Objects.requireNonNull(order));
        }

        List<Order> snapshot() {
            return List.copyOf(saved);
        }

        boolean isClosed() {
            return closed;
        }

        @Override
        public void close() {
            closed = true; // Simulates ending resource usage rights.
        }
    }

    static final class DiscountPolicy {
        private final int discountPercent;

        DiscountPolicy(int discountPercent) {
            if (discountPercent < 0 || discountPercent > 100) {
                throw new IllegalArgumentException("Invalid discount");
            }
            this.discountPercent = discountPercent;
        }

        int apply(int priceCents) {
            if (priceCents < 0) {
                throw new IllegalArgumentException("Negative price");
            }
            // Simple calculation to illustrate an immutable policy.
            return Math.toIntExact((long) priceCents
                    * (100 - discountPercent) / 100);
        }
    }

    static final class OrderService {
        private final OrderRepository repository;
        private final DiscountPolicy policy;

        OrderService(OrderRepository repository, DiscountPolicy policy) {
            this.repository =
                    Objects.requireNonNull(repository, "repository");
            this.policy = Objects.requireNonNull(policy, "policy");
        }

        Order place(String product, int priceCents, RequestContext context) {
            if (product == null || product.isBlank()) {
                throw new IllegalArgumentException("Invalid product");
            }
            Objects.requireNonNull(context, "context");
            if (context.requestId() == null
                    || context.requestId().isBlank()) {
                throw new IllegalArgumentException("Invalid request ID");
            }

            Order order = new Order(
                    context.requestId(), product, policy.apply(priceCents));
            repository.save(order);
            return order;
        }
    }

    // Composition root and owner of application resources.
    static final class ApplicationGraph implements AutoCloseable {
        final InMemoryOrderRepository repository;
        final OrderService service;

        private ApplicationGraph(
                InMemoryOrderRepository repository, OrderService service) {
            this.repository = repository;
            this.service = service;
        }

        static ApplicationGraph create() {
            InMemoryOrderRepository repository =
                    new InMemoryOrderRepository();
            DiscountPolicy policy = new DiscountPolicy(10);
            OrderService service = new OrderService(repository, policy);
            return new ApplicationGraph(repository, service);
        }

        Order handle(String requestId, String product, int priceCents) {
            // Per-call data; not stored in a service field.
            RequestContext context = new RequestContext(requestId);
            return service.place(product, priceCents, context);
        }

        @Override
        public void close() {
            repository.close();
        }
    }

    public static void main(String[] args) {
        ApplicationGraph graph = ApplicationGraph.create();
        InMemoryOrderRepository repository = graph.repository;

        try (graph) {
            Order first = graph.handle("REQ-01", "book", 1_000);
            Order second = graph.handle("REQ-02", "pen", 2_000);

            if (first.priceCents() != 900
                    || second.priceCents() != 1_800) {
                throw new AssertionError("Wrong discount");
            }
            if (!repository.snapshot().equals(List.of(first, second))) {
                throw new AssertionError("Request data was mixed");
            }
            System.out.println("Saved orders: "
                    + repository.snapshot().size());
        }

        if (!repository.isClosed()) {
            throw new AssertionError("Resource was not closed");
        }
        System.out.println("Repository closed: "
                + repository.isClosed());

        // Test the use case in plain Java, without a DI container.
        List<Order> stored = new ArrayList<>();
        OrderService tested = new OrderService(
                stored::add, new DiscountPolicy(0));
        Order sample = tested.place(
                "notebook", 500, new RequestContext("TEST-01"));
        if (!stored.equals(List.of(sample)) || sample.priceCents() != 500) {
            throw new AssertionError("Pure Java test failed");
        }
        System.out.println("Pure Java test: PASS");
    }
}
```

Compile and run:

```bash
javac ScopeLifecycleDemo.java
java ScopeLifecycleDemo
```

Expected output:

```text
Saved orders: 2
Repository closed: true
Pure Java test: PASS
```

Reading the example by scope:

| Object | Who creates it? | Logical scope | Who closes it? |
| --- | --- | --- | --- |
| `DiscountPolicy` | `ApplicationGraph.create()` | One instance for the application graph | No resources to close |
| `InMemoryOrderRepository` | `ApplicationGraph.create()` | Reused in the application graph | `ApplicationGraph.close()` |
| `OrderService` | `ApplicationGraph.create()` | Reused across `handle` calls | No separate `close` |
| `RequestContext` | `ApplicationGraph.handle()` | Single call, carrying its own request ID | No resources to close |
| `Order` | `OrderService.place()` | One business result of the call | No resources to close |

The example uses `AutoCloseable` on the repository to **simulate** a resource with a lifecycle that must be managed. In a real system, it could be a connection pool, HTTP client, or subscription. `try (graph)` ensures `graph.close()` is called upon leaving the block, even if an exception occurs. Having `close()` set a `closed` flag **does not represent how a real database is closed**; a real adapter must properly release the resources it owns.

**Important note:** The two `handle` calls here do not create a request scope from a DI container. They **explicitly create** a `RequestContext` in code on each call. That is enough to practice data isolation in plain Java before using a framework.

## 6. Scope Mismatch: When a Long-Lived Object Holds a Short-Lived Object

A common mistake is a **captive dependency**: a component intended to be long-lived holds a reference to a component designed to live for a shorter duration.

Bad example:

```java
final class RequestContext {
    final String userId;

    RequestContext(String userId) {
        this.userId = userId;
    }
}

final class SharedCheckoutService {
    private final RequestContext context;

    SharedCheckoutService(RequestContext context) {
        this.context = context;
    }

    String currentUser() {
        return context.userId;
    }
}

// If SharedCheckoutService is kept for the application's lifetime,
// it may keep the first request's userId for subsequent requests.
```

There is not necessarily a compile error: the constructor accepts the expected type. The issue is that the **scope promise is broken**. When each request needs its own `RequestContext`, we have several options:

- **Pass per-request data via method parameters** if the shared service does not need to retain it. This is usually the simplest approach in plain Java.
- **Create the service per request** if the service itself carries private state that cannot be separated into parameters.
- **Inject a factory/provider or properly scoped proxy** if a long-lived consumer needs to obtain a short-lived dependency at execution time. Proxy mechanics and creation rules depend on the framework; you must understand exactly how it works.

Do not automatically “fix” this by turning everything into a singleton. Doing so can turn user data, transactions, or request-local resources into dangerous shared state.

### A Prototype Dependency Can Also Be “Captured”

Suppose a container creates a new `TaskBuffer` whenever requested. If the container creates a singleton `BatchService` and injects a `TaskBuffer` **once through the constructor**, the singleton still holds **the exact instance issued when it was constructed**:

```text
Create BatchService once
  -> inject TaskBuffer #1 into constructor

Call A -> BatchService uses TaskBuffer #1
Call B -> BatchService still uses TaskBuffer #1
```

Merely marking `TaskBuffer` as prototype does not mean the injected field will automatically change value on each call. If the requirement is a fresh buffer for every task, creation responsibility must be moved to the right moment via a factory/provider, or the buffer created locally inside the method when appropriate.

## 7. Resource Ownership and Closing

For a graph containing a connection pool, HTTP client, and worker executor, “request finished” and “application shutting down” are two different milestones:

```mermaid
sequenceDiagram
    participant Root as Composition root
    participant Pool as Connection pool
    participant Service as Application service
    participant Job as A request / job
    Root->>Pool: create pool
    Root->>Service: inject repository using pool
    loop Each request / job
        Job->>Service: invoke use case
        Service->>Pool: borrow connection via adapter
        Pool-->>Service: connection
        Service->>Pool: return connection after operation
    end
    Root->>Service: stop accepting new work
    Root->>Pool: close pool at application shutdown
```

Do not interpret the diagram above to mean the application service should directly call the pool API. In real designs, a **repository adapter/transaction manager** interacts with the pool; the diagram merely illustrates where the resource is borrowed and returned. The domain contract should focus on business operations like `findById`, `save`, or `commit`, without requiring consumers to manage `Connection`.

Principles for managing ownership:

1. **Whoever creates and owns a long-lived resource** must know when to terminate it. The composition root or DI container can coordinate closing clients/pools/executors when the application stops.
2. **Whoever opens a resource for an operation** must close it within that operation's scope, typically using `try-with-resources` if the object implements `AutoCloseable`.
3. **An object that is only borrowed** should not arbitrarily close a resource that the caller or another owner still needs. The contract must clearly state who is allowed to call `close()`.
4. **Shutdown order matters:** stop accepting new requests/jobs, handle in-flight work according to policy, and then close the dependencies they need. Avoid closing a pool while jobs still must use it.
5. **Partial initialization failures** also require cleanup: if resource A is created and creating B fails, the wiring code must handle closing A; relying solely on the `close` of a successfully built graph can miss this case.

Java example of an operation-scoped resource:

```java
// The adapter owns the connection borrowed for a single write:
// try (Connection connection = dataSource.getConnection()) {
//     // Perform JDBC operations according to transaction rules.
// }
// The dataSource/pool lives longer and has its own owner.
```

When a pooled `Connection` has `close()` called, the actual operation is typically **returning the connection to the pool** per the pool's contract, not necessarily closing the physical socket. Transaction/commit/rollback and exception handling must follow the specific library and infrastructure configuration.

## 8. Scopes in CLI, Web, and Worker Applications

The application entry point strongly influences appropriate scopes:

| Context | Long-lived objects | Short-lived objects | Cleanup milestone |
| --- | --- | --- | --- |
| **Single-command CLI** | Config, repository, services for the command run | Argument data, file handles, subtasks | End of command or batch |
| **Web server** | HTTP client/pool, services without request state, router/controller if safe | Request context, transaction, auth/request data | End of request; application resources close on server shutdown |
| **Background worker** | Consumer/scheduler, pool, shared services | Payload, retry metadata, job context, per-job transaction | End of job; scheduler/client close on worker shutdown |

**Request scope should not be assumed to exist in a CLI or worker** if the runtime has no request context. In a worker, a “job scope” can be built by the application itself. An executor thread may process job A and then job B; hence using `ThreadLocal` as a substitute for job scope and forgetting `remove()` easily leaks data from the previous job to the next.

Do not call `System.getenv` inside individual services or instantiate resources with `new` directly inside a use case just to make them “per request.” The composition root should supply stable long-lived dependencies; boundary adapters or scoped factories supply short-lived data and resources at the right moment.

## 9. Factory/Provider When Dependencies Must Be Created On Time

Constructor injection fits dependencies that are **stable** throughout the consumer's lifetime. If each task needs a new processing session, the constructor can receive a **factory** instead of a single shared session.

```java
interface WorkSession extends AutoCloseable {
    void execute(String jobId);
    @Override void close();
}

@FunctionalInterface
interface WorkSessionFactory {
    // The contract must clearly specify ownership of the returned instance.
    WorkSession open();
}

final class JobRunner {
    private final WorkSessionFactory sessions;

    JobRunner(WorkSessionFactory sessions) {
        this.sessions = java.util.Objects.requireNonNull(sessions);
    }

    void run(String jobId) {
        try (WorkSession session = sessions.open()) {
            session.execute(jobId);
        }
    }
}
```

`JobRunner` can be shared and keep the `sessions` reference in a `final` field, yet each `run` obtains a session per the `open()` contract and closes it after use. **The factory decides the instance-provisioning rule**; merely naming something factory, `Supplier`, or provider **does not guarantee** returning a new object every time. That guarantee must be stated in the contract and verified by tests.

In a DI container, a factory, provider, or scoped proxy can resolve lifetime mismatches between consumer and dependency. However, they also defer resource creation until **later**, so you must check creation cost, creation-time errors, concurrency, and where resources are closed.

## 10. Testing Scope and Lifecycle in Plain Java

Before using a DI container, you do not need to mock an entire framework. Verify the key constraints:

| What to prove | How to test |
| --- | --- |
| **Proper instance reuse** | Build the graph once, invoke two use cases, and observe that they share the repository wired from the root |
| **Request data does not mix** | Pass two different `RequestContext` instances; verify corresponding results with no field holding a request ID |
| **Resource closed by exactly one owner** | Fake resource records `close()`, run `try-with-resources`, and check state upon exit |
| **No use after close** | Have the fake throw `IllegalStateException` if called after closing; verify callers do not misuse it |
| **Factory supplies instances per policy** | Fake factory counts `open()` calls and sessions closed after each job |
| **Cleanup still runs on mid-operation failure** | Have code inside `try` throw an exception and confirm `close()` is still called |

Additional test snippet:

```java
List<String> saved = new ArrayList<>();
OrderService service = new OrderService(
        order -> saved.add(order.requestId()),
        new DiscountPolicy(0));

service.place("book", 500, new RequestContext("R-1"));
service.place("pen", 300, new RequestContext("R-2"));

if (!saved.equals(List.of("R-1", "R-2"))) {
    throw new AssertionError("Request context was mixed");
}
```

This is an additional test snippet using the nested classes from `ScopeLifecycleDemo.java`, so when placed **outside** the demo class it must refer to them as `ScopeLifecycleDemo.OrderService`, `ScopeLifecycleDemo.DiscountPolicy`, and `ScopeLifecycleDemo.RequestContext`, while also importing `List` and `ArrayList`. When inserted **inside** `ScopeLifecycleDemo.main`, the short names above can be used.

When moving to JUnit or integration tests, you can additionally test actual container-managed scopes, init/destroy callbacks, server shutdown, and transaction rules. Still, testing business logic with fakes and constructor injection should remain independent of the container whenever possible.

## 11. Common Misconceptions That Lead to Bugs

| Misconception | Accurate understanding |
| --- | --- |
| “Once you use constructor injection, scope is decided automatically.” | A constructor only receives dependencies; **wiring code / the container** decides which instance is issued and how long it is reused. |
| “A `final` field makes a singleton service thread-safe.” | `final` prevents field reassignment; the object's internal state and dependencies must still be checked for thread safety. |
| “Singleton means one instance for the entire system.” | Usually one instance per registration/container/graph; multiple JVMs or containers create separate instances. |
| “Prototype is always fresh on every call to a singleton.” | A dependency injected into a singleton constructor is usually retained; getting a fresh one at runtime requires a factory/provider or equivalent mechanism. |
| “Request scope is the scope of one thread.” | Thread pools reuse threads; a single request can also hop across multiple threads. |
| “When a request ends, the JVM collects the objects immediately.” | Ending a logical scope does not dictate GC timing; lingering references can keep objects alive. |
| “GC will close all files, sockets, and pools.” | External resources must be closed according to ownership; do not rely on GC timing. |
| “The DI container automatically chooses the optimal scope.” | The container executes the configuration; the designer must still analyze state, concurrency, transactions, and lifecycle. |

## 12. Practice Exercises and Self-Check Questions

1. **Count instances:** In `ScopeLifecycleDemo`, identify which objects are created once in `ApplicationGraph.create` and which are created twice when `handle` is called twice. Explain why `OrderService` does not need to be recreated per request in the sequential example.
2. **Change the wiring:** Give each `handle` call its own `InMemoryOrderRepository`. Compare the result with the shared-repository setup; explain when each case fits and who must close each repository.
3. **Spot a captive dependency:** Modify a service to store `RequestContext` in a field, then simulate two users calling alternately. State the risk if the instance is shared application-wide and the appropriate fix.
4. **Resource ownership:** Suppose a repository uses a connection pool. Identify who creates the pool, who borrows and returns a connection during a request, and who closes the pool when the server stops.
5. **Errors and cleanup:** Make `OrderService.place` throw an exception mid-operation while still ensuring `ApplicationGraph.close` is called via `try-with-resources`; try a fake that counts `close` calls.
6. **Workers and thread pools:** Suppose one thread processes multiple jobs sequentially. Describe why storing a job ID in `ThreadLocal` without clearing it is dangerous; choose parameter passing or job-level scope management instead.

Check your understanding:

- How does Java variable scope differ from DI scope?
- Why can an object that has already had `close()` called still exist on the heap?
- Can two application singletons exist in two separate processes?
- Why should a shared service not directly hold an object containing per-request data?
- Does a factory injected through a constructor always create a new instance on every call?
- Once you start using Spring, CDI, or another container, do scope and cleanup design responsibilities disappear?

The crux of **lifecycle and scope** is separating **who creates**, **who uses**, **who is shared**, **who closes**, and **when each decision takes effect**. Constructor injection makes dependencies explicit, the composition root decides how the graph is wired, plain Java helps verify behavior and ownership, and a DI container helps enforce scope/lifecycle rules as the application grows. A sound design must match actual state and resources, regardless of whether a container is used yet.

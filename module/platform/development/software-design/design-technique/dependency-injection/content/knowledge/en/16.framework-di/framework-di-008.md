# Impact of Proxies, Scopes, and Lifecycle Callbacks on Using Dependencies

**Dependency Injection (DI)** in a framework is not just automatically invoking constructors. When a container supplies a service, the reference received may be a **proxy** instead of the implementation object directly; that object may live for an application-wide **scope**, a single request, or a single task; and **lifecycle callbacks** may run before the service is used or when the scope ends.

These three factors directly affect how methods are invoked, state consistency, testing, and resource ownership. For example, a method annotated with `@Transactional` may work when called **through a proxy** yet not apply the same behavior when the class calls its own method internally. A singleton service can accidentally retain state from the first request if injected with the wrong scope. An initialization callback might execute before proxies are ready to apply intercepted behaviors.

This lesson belongs to the **DI in Frameworks** chapter of the **Dependency Injection / Inversion of Control (IoC)** module. We will use Spring concepts to illustrate several common mechanisms while keeping the focus on principles applicable across many DI containers. The hands-on section uses **plain Java 17**: writing decorators, scopes, and lifecycles manually so you see exactly what a container can automate.

After this lesson, you will be able to:

- Distinguish **proxy**, **target**, and the dependency a caller actually holds.
- Explain why calls **going through a proxy** differ from **internal calls on `this`**.
- Analyze long-short scope mismatch bugs, scoped proxies, and providers.
- Place init/destroy callbacks at the proper stage and avoid relying on behaviors not yet established.
- Write a plain-Java example simulating proxies, request scope, and lifecycle; test instance identity, invocation timing, and resource closing.
- Recognize risks when migrating manual constructor-injection code to a framework container.

## 1. What Changes When Moving a Service into a Framework?

With manual DI, the composition root typically works directly with instances:

~~~java
OrderRepository orders = new InMemoryOrderRepository();
CheckoutService checkout = new CheckoutService(orders);
~~~

When using a DI framework, bootstrap registers how to create `OrderRepository` and `CheckoutService`, and then the container decides **which instance to supply**, whether to wrap it in a proxy, and when to end its lifecycle.

~~~mermaid
flowchart LR
    Client["Service caller"] -->|"holds injected reference"| Handle["Proxy or target"]
    Handle -->|"delegates when proxied"| Target["Target executing business logic"]
    Target --> Port["Dependencies via constructor"]
    Container["DI container"] -.->|"creates, wires, manages scope"| Handle
    Container -.->|"manages lifecycle"| Target
~~~

In many cases, clients receive the target directly. When AOP, scoped proxies, or other mechanisms are present, clients may receive an **intermediary object**. Looking only at interface names or injection annotations is not enough to determine how many instances exist, what kind of proxy is used, or where calls are intercepted.

Three axes to inspect separately:

| Axis | Design question | Risk example |
| --- | --- | --- |
| **Proxy** | Do calls pass through the necessary intermediary layer? | `@Transactional` is not applied on internal self-calls |
| **Scope** | Which instance does this reference represent, and how long does it live? | Singleton retains a request context for too long |
| **Lifecycle** | At what moment is the object initialized or closed? | Callback uses a dependency or proxy before it is ready |

**Containers do not erase architectural boundaries.** Constructor injection should still show required dependencies; the composition root/bindings still must select the right adapters, scopes, and lifecycles; business tests can still run in plain Java before integration-testing the container.

## 2. What Is a Proxy in the Object Graph?

A **proxy** is an object standing in front of a target and receiving calls on the target's behalf. It can add behavior before/after the call or decide which target to invoke.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant P as Proxy
    participant T as Target
    C->>P: execute()
    P->>P: Check / open transaction / logging
    P->>T: execute()
    T-->>P: Result
    P->>P: Commit / handle error / measure time
    P-->>C: Result
~~~

Common reasons for using proxies include:

- **Cross-cutting concerns:** transactions, caching, logging, metrics, security.
- **Scope delegation:** a stable reference pointing to different targets per request/job.
- **Lazy resolution:** deferring retrieval or instantiation of the target until needed.
- **Remote proxy:** forwarding calls to another system, with different error and latency contracts.

Not every framework mechanism uses proxies; annotations may be enforced via interceptors, code generation, bytecode weaving, or other techniques. When discussing **unintercepted self-invocation**, we are referring to the **proxy-based interception model**.

### JDK dynamic proxies and class-based proxies

In the Java ecosystem, two common strategies are:

| Proxy style | General mechanism | What to check |
| --- | --- | --- |
| **Interface-based proxy** | Proxy object implements interfaces and forwards calls to target | Consumers must invoke via interfaces; methods only on the concrete class may not be exposed by the proxy |
| **Class-based proxy** | Generates a subclass/variant to intercept overridable methods | `final` classes/methods and visibility limits can prevent methods from being intercepted via subclassing |

In Spring AOP, choosing interface-based or class-based proxies depends on configuration and specific conditions. Do not design services assuming every method can always be intercepted. In particular, a `final` method cannot be overridden by a standard class-based proxy; a `private` method cannot be overridden from a subclass.

Do not tie business code to guessing runtime classes via `getClass()` or casting to concrete implementations when dependencies are declared via interfaces: a proxy can have a different runtime class from the target. Moreover, **proxy identity does not automatically equal target identity**; with a scoped proxy, the target can change per scope even while the proxy reference stays identical.

## 3. Self-Invocation: Calling the Same Method Through a Different Path

Suppose a service has a method that internally calls a transactional method:

~~~java
// Illustrative Spring example; requires Spring dependencies.
@Service
class InvoiceService {
    public void runBatch() {
        processOne(); // equivalent to this.processOne()
    }

    @Transactional
    public void processOne() {
        // Save an invoice.
    }
}
~~~

When another component calls `invoiceService.processOne()` **through the transactional proxy**, the interceptor has a chance to open/close a transaction per configuration. When `runBatch()` on the target calls `this.processOne()`, the internal call **does not pass through the proxy**, so `@Transactional` on `processOne()` **is not applied by that call alone** in proxy mode.

**Do not misinterpret this as "definitely no transaction."** If `runBatch()` was already called inside another transaction, `processOne()` may execute inside the existing transaction; what is bypassed is **the dedicated interception layer for the internal call**. The same distinction is especially critical for `REQUIRES_NEW`, caching, or async execution.

~~~mermaid
flowchart TD
    External["External call"] --> Proxy["Proxy"]
    Proxy --> Target["Target.processOne(): interception applies"]
    Other["Target.runBatch()"] --> Self["this.processOne()"]
    Self --> Bypass["Bypasses proxy: no dedicated advice applied for that call"]
~~~

The fix is to revisit **behavioral boundaries**, rather than immediately looking for tricks to invoke the proxy through itself:

1. If `runBatch()` genuinely needs a transaction, declare the transaction at the **right entry point** and understand the transaction scope.
2. If `processOne()` needs its own policy, extract that functionality into another collaborator and inject it via constructor so calls cross a service boundary.
3. Consider a higher-level orchestrating API instead of annotating many internal methods.
4. Only use internal proxy lookup, self-injection, or weaving when you truly understand the mechanics and trade-offs; they are rarely the default design solution.

**Whether interception occurs depends on the execution mechanism.** With AspectJ weaving or non-proxy mechanisms, self-invocation behavior may differ. To draw conclusions about a specific annotation, inspect how methods are actually intercepted by the framework under the current configuration.

## 4. Proxies and Async, Caching, and Security Methods

The same boundary error can appear across many framework-added behaviors:

| Purpose | Expectation when called via proxy | Risk on self-invocation within target |
| --- | --- | --- |
| Transaction | Interceptor starts/ends transaction | Internal call bypasses transaction advice of the called method |
| Caching | Advice checks/populates cache | Internal call may run logic directly without checking cache |
| Async | Advice offloads work to executor | Internal call may run synchronously on the current thread |
| Security | Advice checks permissions before invoking | Internal call may bypass checks at the proxy boundary |
| Metrics/retry | Advice counts, measures, retries | Internal call does not receive expected advice policy |

This table applies when the feature is implemented **via proxies**. Frameworks may use other mechanisms or rules regarding interception points. Never treat annotations as a guarantee that applies regardless of call path.

A design consequence: **if a security policy is a mandatory business invariant, do not rely solely on assuming every call goes through a single proxy**. Ensure permission checks are placed at controllable boundaries and tested across real call paths.

## 5. Scope: Who Is Sharing Which Object?

**Scope** defines the time window or context within which a container reuses an instance. Typical scopes:

| Scope | How to understand it | Notes |
| --- | --- | --- |
| **Container singleton** | One instance per bean definition within one container/application context, per framework rules | Not synonymous with one instance across the entire JVM, and not thread-safe by default |
| **Prototype/transient** | Container creates a new instance when a corresponding resolution request occurs | If injected once into a singleton, the singleton normally keeps that same instance; it does not refresh automatically per method call |
| **Request-scoped** | Same instance within one request, different instances across requests | Not every asynchronous thread automatically has a request context |
| **Session-/job-/custom-scoped** | Shared within a session or framework-defined unit of work | Must define scope start/end, closing responsibility, and isolation |

A familiar confusion is **singleton + prototype**:

~~~java
// Conceptual illustration: dependency is resolved once when creating the consumer.
final class ReportScheduler {
    private final ReportWorker worker;

    ReportScheduler(ReportWorker worker) {
        this.worker = worker;
    }

    void run() {
        worker.execute();
    }
}
~~~

If `ReportScheduler` lives for the entire application and `ReportWorker` is passed into its constructor **once**, the scheduler continues using **the same worker reference** across multiple `run()` calls. Registering the worker as prototype in the container **does not automatically make each `run()` call create a new worker**.

When you need **one worker per run**, design an injected factory/provider:

~~~java
import java.util.Objects;
import java.util.function.Supplier;

final class ReportScheduler {
    private final Supplier<ReportWorker> workers;

    ReportScheduler(Supplier<ReportWorker> workers) {
        this.workers = Objects.requireNonNull(workers);
    }

    void run() {
        ReportWorker worker = Objects.requireNonNull(workers.get());
        worker.execute();
    }
}
~~~

Here, the factory/provider must have a **contract to create a new instance per job**, not just the `Supplier<ReportWorker>` type. If the worker holds resources, the caller or job owner also needs to close it at the right time. A provider can return a shared object or a scoped object depending on how it is configured; `get()` itself does not promise "new."

## 6. Scoped Proxies: One Reference, Multiple Targets by Context

Suppose an application-wide controller/service needs a `RequestContext` specific to each HTTP request. Injecting a request-scoped target directly into a singleton when constructing the singleton may be inappropriate or fail when no scope is active.

A **scoped proxy** can solve **deferring target selection**: the singleton holds one proxy, and on each method call, the proxy locates the current request's target.

~~~mermaid
flowchart TB
    Singleton["Singleton ReportFacade"] --> P["RequestContext proxy (same reference)"]
    P -->|"Request A"| A["RequestContext target A"]
    P -->|"Request B"| B["RequestContext target B"]
~~~

Important points:

- **The injected proxy can remain the same reference** inside the singleton, while the underlying target can be **different instances for different requests**.
- Calling the proxy **outside a valid scope** can throw an error or trigger framework-specific behavior; never assume a background thread automatically has a request context.
- Storing a **request-scoped target** in a singleton field differs from storing a **proxy**. Retrieving request A's target and holding it long-term can leak data across requests or use an object after its request ends.
- A proxy does not make request data thread-safe; in async execution, scope/context propagation must be clearly defined by the framework and application.
- Use a proxy when you need **resolution against the current scope**. If you only need a value like a request ID, passing it as a **method parameter** can be simpler.

Directional Spring example (does not run in plain Java):

~~~java
@Component
@Scope(
    value = WebApplicationContext.SCOPE_REQUEST,
    proxyMode = ScopedProxyMode.TARGET_CLASS
)
class RequestContext {
    String requestId() {
        // Value bound to the current request.
        return "...";
    }
}
~~~

Spring also offers other annotations and ways to configure request scope. This snippet only illustrates the **`proxyMode`** mechanism, not how to obtain a real request ID or guarantee an active request.

### How do providers and scoped proxies differ?

A scoped proxy hides **target retrieval** behind a normal method call on the proxy. A provider such as Spring's `ObjectProvider<RequestContext>` makes **fetching the target** explicit at the `getObject()` call site.

Both can be suitable, yet cannot be swapped without considering constraints:

- **Scoped proxies** are convenient when the consumer uses a normal API and all calls happen inside the scope.
- **Providers/factories** are clearer when you need explicit control over when to fetch or construct a dependency, or handle cases where no scope is active.
- **Passing context into methods** is usually clearest when it is simply data for a single execution rather than a long-lived collaborator.

Do not use scoped proxies/providers merely to hide an A → B → A circular dependency. If business relationships still form a cycle, succeeding at container initialization does not mean the design is sound.

## 7. Lifecycle Callbacks: When Are Dependencies Truly Ready?

Beyond constructors, containers may support callbacks for **post-initialization** and **pre-destruction** phases. In the Java ecosystem, common annotations are `@PostConstruct` and `@PreDestroy` (depending on framework libraries/APIs).

A general lifecycle of a container-managed target can be visualized as:

~~~mermaid
flowchart TD
    A["Instantiate via constructor"] --> B["Supply remaining dependencies, if any"]
    B --> C["Init callback / setup"]
    C --> D["Apply post-processing, proxies per framework mechanics"]
    D --> E["Hand off object/proxy for use"]
    E --> F["Scope ends or container closes"]
    F --> G["Destroy callback and release resources"]
~~~

**This is a conceptual diagram, not a rigid order for every framework.** Ordering among callbacks, bean post-processors, and proxy creation can have different phases; some proxies may appear during special processing. Code authors should rely on **the specific framework's lifecycle contract**, never assuming all advice is already active inside an init callback.

### Constructor: establish invariants, not the place to use every container feature

For **required** dependencies, constructor injection enables `null` checks and `private final` fields:

~~~java
final class InvoiceService {
    private final InvoiceRepository repository;

    InvoiceService(InvoiceRepository repository) {
        this.repository = java.util.Objects.requireNonNull(repository);
    }
}
~~~

When dependencies use field/setter injection, the target constructor can run **before** the container injects those fields. Do not call methods relying on field-injected collaborators from a constructor unless guaranteed properly.

Do not perform heavy work, start background threads, or emit events from a constructor just because the container is instantiating the object: the object may not be fully wired yet, and if bootstrap fails, running resources can be hard to clean up.

### `@PostConstruct`: controlled initialization work

A callback after dependencies are supplied is often suitable for validating configuration or preparing **bean-owned resources**, when supported by the framework contract:

~~~java
// Framework example: requires appropriate imports and dependencies.
@Component
class LookupAdapter {
    private final DataClient client;

    LookupAdapter(DataClient client) {
        this.client = client;
    }

    @PostConstruct
    void initialize() {
        // Validate or prepare necessary local state.
    }
}
~~~

Avoid:

- Calling business workflows or external systems with hard-to-retry side effects without an explicit policy.
- Calling a method needing `@Transactional`, `@Async`, or `@Cacheable` via `this.method()` and assuming a proxy will intercept it.
- Assuming all other listeners/beans are already ready at the exact moment the current bean's callback runs.
- Spawning threads without managing how they stop and relate to scope.

If initialization depends on **the entire application being ready**, you may need a higher-level lifecycle event (such as a framework application-ready hook) rather than an individual bean callback.

### `@PreDestroy`: reclaiming owned resources properly

A bean that creates a thread pool, socket, client, or timer usually needs to clarify **who closes** and **when**:

~~~java
// Framework illustration; not a standalone plain-Java program.
@Component
class PollingAdapter {
    private final ManagedScheduler scheduler;

    @PreDestroy
    void shutdown() {
        // Close only if this bean truly owns the scheduler.
    }
}
~~~

`@PreDestroy` depends on scope and framework management. In Spring, for example, automatic invocation of destruction callbacks for **prototype-scoped beans** differs from singletons: the container typically builds and hands off prototypes, leaving the client to manage destruction/release afterward. Never assume every container-created instance gets an automatic destroy callback.

If a dependency is **injected for use** yet owned by the application runtime or another bean, the consumer **should not close it itself** just because the consumer is being destroyed. Accidentally closing a shared resource can break still-living objects.

## 8. Combining Proxies, Scopes, and Lifecycles: Error-Prone Cases

The three mechanisms can interact with one another.

| Situation | What seems right | What actually needs verifying |
| --- | --- | --- |
| Singleton injected with proxy to request bean | "Singleton holds one request bean forever" | The proxy reference may stay constant while the target changes per request |
| Singleton holds concrete request bean fetched once | "Container swaps the target automatically" | Without a proper scoped proxy/provider, the singleton may retain a stale instance |
| `@Transactional` method called via `this` | "Annotation always creates a transaction" | In proxy mode, self-invocation bypasses transactional advice |
| `@PostConstruct` calls advised method | "Bean is framework-managed so advice definitely runs" | Initialization phase may not yet sit at the same proxy boundary as client calls |
| Prototype bean injected into singleton once | "Prototype means new on every method call" | Singleton keeps the injected reference; per-operation creation requires a factory/provider |
| Bean closes container while resource is still used on another thread | "Destroy callback only runs once all calls finish" | Shutdown and concurrent tasks need explicit coordination |
| Request scope used inside background task | "Task always automatically has request context" | Scope/context propagation requires an explicit mechanism and may not exist |
| Scoped proxy has stable identity | "Proxy = same target across every request" | Proxy identity and target identity are two different things |

An even more dangerous case: a singleton business service holds a mutable `RequestContext` from the first request. Even if every method is synchronized, the **scope bug** remains because the object belongs to the wrong request from a business standpoint. Thread safety does not substitute for getting lifetimes right.

## 9. Plain-Java 17 Practice: Manual Decorator Proxy, Request Scope, and Callbacks

To see the mechanics clearly, let us write a plain-Java program containing:

- A shared **ReportStore**, with `start()` and `close()` to illustrate init/destroy callbacks.
- A **RequestContext** valid only while its unit/request remains open.
- A **ReportService** receiving dependencies via constructor.
- A **TracingProxy** implementing the same interface, intercepting external calls yet **not intercepting `this.render(...)` calls inside the target**.
- A **RequestScope** creating a proxy per request, returning the same proxy within a scope and different proxies across scopes.
- A composition root creating the shared store, opening/closing request scopes, and closing the store at the end.

**This is a plain-Java simulation, not an implementation of Spring AOP or a real framework's request scope.** It lets you observe the relevant principles before learning DI container syntax.

Save all the code below into `Main.java`; requires **Java 17 or later**:

~~~java
import java.util.Objects;

// Infrastructure contract with application-wide scope in the console example.
interface ReportStore {
    String save(String requestId, String reportName);
}

// Resource that must be started and closed by the composition root.
final class LifecycleReportStore implements ReportStore, AutoCloseable {
    private boolean started;
    private boolean closed;
    private int savedCount;

    void start() {
        if (started || closed) {
            throw new IllegalStateException("Store cannot start");
        }
        started = true;
        System.out.println("STORE STARTED");
    }

    @Override
    public String save(String requestId, String reportName) {
        if (!started || closed) {
            throw new IllegalStateException("Store is not active");
        }
        savedCount++;
        return requestId + ":" + reportName + ":" + savedCount;
    }

    int savedCount() {
        return savedCount;
    }

    @Override
    public void close() {
        if (!closed) {
            closed = true;
            System.out.println("STORE CLOSED");
        }
    }
}

// Short-lived data; rejects usage once the request has ended.
final class RequestContext implements AutoCloseable {
    private final String requestId;
    private boolean active = true;

    RequestContext(String requestId) {
        if (requestId == null || requestId.isBlank()) {
            throw new IllegalArgumentException("Invalid request id");
        }
        this.requestId = requestId;
    }

    String id() {
        if (!active) {
            throw new IllegalStateException("Request scope is closed");
        }
        return requestId;
    }

    @Override
    public void close() {
        active = false;
    }
}

interface ReportOperations {
    String render(String reportName);
    String renderTwice(String reportName);
}

// Business target: unaware of proxies or containers.
final class ReportService implements ReportOperations {
    private final RequestContext context;
    private final ReportStore store;

    ReportService(RequestContext context, ReportStore store) {
        this.context = Objects.requireNonNull(context, "context");
        this.store = Objects.requireNonNull(store, "store");
    }

    @Override
    public String render(String reportName) {
        if (reportName == null || reportName.isBlank()) {
            throw new IllegalArgumentException("Invalid report name");
        }
        return store.save(context.id(), reportName);
    }

    @Override
    public String renderTwice(String reportName) {
        // Calls the target itself, NOT going through TracingProxy.
        return render(reportName) + " | " + render(reportName);
    }
}

// Decorator acting as an illustrative proxy: intercepts external calls.
final class TracingProxy implements ReportOperations {
    private final ReportOperations target;
    private int interceptedCalls;

    TracingProxy(ReportOperations target) {
        this.target = Objects.requireNonNull(target, "target");
    }

    int interceptedCalls() {
        return interceptedCalls;
    }

    @Override
    public String render(String reportName) {
        interceptedCalls++;
        System.out.println("TRACE render");
        return target.render(reportName);
    }

    @Override
    public String renderTwice(String reportName) {
        interceptedCalls++;
        System.out.println("TRACE renderTwice");
        return target.renderTwice(reportName);
    }
}

// Each RequestScope supplies the same proxy; new requests supply different proxies.
final class RequestScope implements AutoCloseable {
    private final RequestContext context;
    private final ReportStore store;
    private ReportOperations reportProxy;
    private boolean closed;

    RequestScope(String requestId, ReportStore store) {
        this.context = new RequestContext(requestId);
        this.store = Objects.requireNonNull(store, "store");
    }

    ReportOperations reports() {
        if (closed) {
            throw new IllegalStateException("Scope is closed");
        }
        if (reportProxy == null) {
            ReportService target = new ReportService(context, store);
            reportProxy = new TracingProxy(target);
        }
        return reportProxy;
    }

    @Override
    public void close() {
        if (!closed) {
            closed = true;
            context.close();
            reportProxy = null;
        }
    }
}

// Composition root: manages application resource and individual scopes.
public class Main {
    public static void main(String[] args) {
        try (LifecycleReportStore store = new LifecycleReportStore()) {
            // Similar to an init callback, invoked explicitly by bootstrap.
            store.start();

            ReportOperations fromFirstRequest;

            try (RequestScope first = new RequestScope("REQ-A", store)) {
                fromFirstRequest = first.reports();

                System.out.println(
                        "Same proxy in A: "
                                + (fromFirstRequest == first.reports()));

                System.out.println(fromFirstRequest.render("daily"));
                System.out.println(
                        fromFirstRequest.renderTwice("weekly"));

                System.out.println(
                        "Intercepted in A: "
                        + ((TracingProxy) fromFirstRequest)
                                .interceptedCalls());
            }

            try (RequestScope second = new RequestScope("REQ-B", store)) {
                ReportOperations fromSecondRequest = second.reports();

                System.out.println(
                        "Different across scopes: "
                        + (fromFirstRequest != fromSecondRequest));

                System.out.println(
                        fromSecondRequest.render("monthly"));
            }

            System.out.println("Saved reports: " + store.savedCount());
        }
    }
}
~~~

Compile and run:

~~~bash
javac Main.java
java Main
~~~

Expected output:

~~~text
STORE STARTED
Same proxy in A: true
TRACE render
REQ-A:daily:1
TRACE renderTwice
REQ-A:weekly:2 | REQ-A:weekly:3
Intercepted in A: 2
Different across scopes: true
TRACE render
REQ-B:monthly:4
Saved reports: 4
STORE CLOSED
~~~

### Analyzing what happened

1. **Lifecycle:** the composition root creates the store and calls `start()` before assembling services; `try-with-resources` closes the store at the end of the program. In a framework, init/destroy callbacks can be coordinated by lifecycle mechanisms.
2. **Constructor injection:** `ReportService` requires `RequestContext` and `ReportStore` right in its constructor. The service does not know whether they were created manually or by a container.
3. **Scope:** `RequestScope.reports()` returns the same proxy when called multiple times within request A; scope B creates a separate proxy/target. `ReportStore` remains the shared object across both scopes.
4. **Proxy boundary:** `fromFirstRequest.render("daily")` passes through `TracingProxy`, incrementing the interception counter once.
5. **Self-invocation:** `renderTwice("weekly")` passes through the proxy **once** on the entry call. Both `render(...)` calls are inside `ReportService`, so `TracingProxy.render` does not run; total saves increase by two while intercepted calls increase by only one.
6. **Resources and scope boundaries:** a new request does not retain references to the old request's target. The store is closed after all requests, not when a single request finishes.

**Note:** this example creates **different proxies per request**. A container-provided scoped proxy can use **the same proxy injected into a singleton** while swapping the **target per request**, as described in section 6. The plain-Java model here focuses on identity within a scope and delegation; it does not replicate every detail of Spring's scoped proxy behavior.

The example uses unsynchronized mutable state and intentionally runs **sequentially on a single thread**. You cannot infer from this example that `LifecycleReportStore`, `RequestScope`, or `TracingProxy` are safe under concurrent multi-threaded access.

## 10. Testing: Recognizing Boundaries, Identity, and Lifecycles

You can write tests without a DI framework to verify expected proxy and scope semantics, then write separate integration tests to verify that framework configuration actually creates the right proxies/scoped targets.

Save the following into `FrameworkDiSemanticsTest.java` in the same directory as `Main.java`:

~~~java
public class FrameworkDiSemanticsTest {
    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        LifecycleReportStore store = new LifecycleReportStore();

        // Store must be initialized before use.
        boolean beforeStartRejected = false;
        try {
            store.save("R", "report");
        } catch (IllegalStateException expected) {
            beforeStartRejected = true;
        }
        check(beforeStartRejected, "Store must reject use before init");

        store.start();

        ReportOperations oldProxy;
        try (RequestScope one = new RequestScope("TEST-A", store)) {
            oldProxy = one.reports();
            check(oldProxy == one.reports(),
                    "Within one scope the proxy must be identical");

            TracingProxy trace = (TracingProxy) oldProxy;

            String result = oldProxy.renderTwice("summary");
            check(result.equals(
                    "TEST-A:summary:1 | TEST-A:summary:2"),
                    "Target must perform two writes");

            // Self-invocation: 2 target calls yet 1 proxy entry.
            check(trace.interceptedCalls() == 1,
                    "Inner render() must bypass this decorator");

            check(store.savedCount() == 2,
                    "Two target saves expected");
        }

        // Outside the scope, the old target is no longer valid.
        boolean expiredRejected = false;
        try {
            oldProxy.render("late");
        } catch (IllegalStateException expected) {
            expiredRejected = true;
        }
        check(expiredRejected, "Expired request context must fail");

        try (RequestScope two = new RequestScope("TEST-B", store)) {
            ReportOperations next = two.reports();
            check(next != oldProxy,
                    "Different scopes must not share this proxy");
            check(next.render("new").equals("TEST-B:new:3"),
                    "Second scope must have distinct request id");
        }

        check(store.savedCount() == 3,
                "Application-scoped store must retain all writes");

        store.close();

        boolean afterCloseRejected = false;
        try {
            store.save("R", "report");
        } catch (IllegalStateException expected) {
            afterCloseRejected = true;
        }
        check(afterCloseRejected, "Store must reject use after close");

        System.out.println("PASS");
    }
}
~~~

Compile and run:

~~~bash
javac Main.java FrameworkDiSemanticsTest.java
java FrameworkDiSemanticsTest
~~~

Expected final line: `PASS` (preceded by `STORE STARTED`, several `TRACE ...` lines, and `STORE CLOSED`).

The test verifies:

- An uninitialized or closed store cannot be used.
- One request receives the same proxy back; a different request receives a different proxy in this illustrative model.
- Calling `renderTwice` performs two target operations yet only one interception at the proxy entry.
- References to a closed request's target cannot continue to be used.
- The shared store preserves data across multiple requests and is closed separately.

**Limitation:** this test verifies **hand-written plain-Java classes**; it does not prove Spring will properly configure `@Transactional`, `@Async`, request scope, or `@PostConstruct`. Framework-dependent behaviors require integration tests with a real container, real scopes, and properly configured interceptors.

## 11. Testing DI in Frameworks: Layering by Question

Separate three types of tests to avoid both slow runs and hard-to-diagnose failures.

| Test type | Main question | How to perform |
| --- | --- | --- |
| **Business unit test** | Does the service compute/orchestrate properly when dependencies honor their contracts? | Instantiate service via constructor, supply fakes; **no container needed** |
| **Wiring/lifecycle test** | Are beans registered properly, and do scopes, callbacks, and resource owners work? | Boot a test context, resolve beans, open/close scopes per framework |
| **Proxy/AOP integration test** | Does transaction/cache/async/security advice apply on real call paths? | Invoke through container-supplied bean/proxy; observe real effects |

Important note: if a unit test creates a target with `new Service(...)` and calls a method annotated with `@Transactional`, that test **does not verify transaction advice**. To verify interception, obtain the object from a properly configured container or explicitly simulate the behavior under test, and invoke through the proper proxy boundary.

For scopes, write a test with **at least two requests/jobs** to confirm prior request state is not retained. For lifecycles, test successful initialization, mid-bootstrap failure, and shutdown; also verify shared resources are not closed prematurely by consumers.

## 12. Common Pitfalls When Applying Proxies, Scopes, and Callbacks

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| Method has `@Transactional` yet does not start expected separate transaction | Self-invocation bypassed advice in proxy mode | Inspect call graph and whether entry point goes through proxy |
| `@Cacheable` does not cache when called in the same class | Internal call did not pass through proxy | Split method/bean boundary or inspect interception mechanics |
| `@Async` still runs synchronously | Internal call or executor/advice not enabled | Check proxy, configuration, and executing thread |
| Dependency injected yet `getClass()` differs from implementation | Container supplied a proxy | Use interfaces/contracts, avoid unnecessary concrete casts |
| `final` method not intercepted by class-based proxy | Cannot override that method | Read proxy rules and place interception at an appropriate boundary |
| Singleton holds stale request data | Wrongly injected short-scoped target or retained target | Use scoped proxy/provider or pass request data |
| Prototype worker remains one instance across multiple scheduler runs | Prototype was injected once into singleton | Inject factory/provider and invoke at the start of each job |
| `@PostConstruct` calls advised method yet behavior doesn't run | Callback does not go through proxy like an external call | Avoid relying on interception inside init callbacks |
| `@PreDestroy` does not run for used object | Object is not container-managed for destruction or is prototype scope | Clarify owner and scope disposal mechanism |
| Background thread cannot retrieve request bean | Scope is not propagated across threads | Design explicit context propagation or pass data directly |
| App shuts down while tasks still access client | Shutdown lacks coordination for running tasks | Stop accepting work, wait/cancel appropriately, then close resources |

## 13. Design and Operations Checklist

Before moving a plain-Java service into a DI framework, check:

1. **Constructor contract:** are required dependencies explicit and null-checked?
2. **Proxy boundaries:** are methods needing transaction/cache/async/security invoked through the container-supplied object?
3. **Self-invocation:** does any method call `this.method()` while expecting that method's advice?
4. **Proxy type:** interface-based or class-based? Are there `final`, `private`, concrete casts, or `getClass()` assumptions?
5. **Intended scope:** is the object shared, per-request, per-job, or created per resolution? Is a short-lived dependency trapped inside a singleton?
6. **Proxy/target identity:** is `==` comparing proxies or targets? Does the result actually prove the scope being verified?
7. **Providers:** does `get()` promise creating a new instance or resolving by scope? Who closes the returned object?
8. **Initialization:** do callbacks use dependencies before wiring finishes, open hidden transactions, or spawn threads too early?
9. **Destruction:** who owns and closes resources, when do scopes end, and how are prototypes cleaned up?
10. **Asynchrony:** are request contexts, transaction contexts, and resources carried properly across thread boundaries?
11. **Testing:** container-free unit tests for business logic; container-backed integration tests for proxies/scopes/lifecycles.
12. **Diagnostics:** if behavior differs between test and production, inspect the actual invoked object, scope, proxy strategy, and callback configuration.

### Self-check questions

**Scenario A:** A controller receives an injected `InvoiceService` from Spring and calls `invoiceService.processOne()` through the proxy. Why can calling `this.processOne()` from `runBatch()` behave differently?

Because in proxy-based AOP, a direct call from the controller **goes through the proxy**, whereas a `this` call inside the target **does not go through the proxy**. Interceptors attached to `processOne` therefore do not run automatically on the internal call path.

**Scenario B:** A singleton `ReportScheduler` receives a prototype `ReportWorker` via its constructor. Does every `worker.execute()` call from the scheduler automatically get a new worker?

**No.** The constructor ran once for the scheduler, which kept that reference. To get a new worker per job, use a factory/provider contracted to create a new one at the start of each job.

**Scenario C:** A singleton is injected with a request-scoped proxy. Two requests observe the same proxy `==`, so can you conclude the underlying target is also the same instance?

**No.** The proxy can be the same reference while resolving to different targets for each request.

**Scenario D:** Inside `@PostConstruct`, a bean calls another method annotated with `@Transactional`. Can you assume a transaction is definitely established by that annotation?

**No.** Initialization callbacks and internal calls may bypass the required proxy boundary. Move transactional work to an entry point invoked through the proxy after proper initialization, or use an explicit transaction mechanism.

**Scenario E:** A request-scoped bean opens a resource yet is retained after the request ends. Can you keep using it because the object is still on the heap?

**You should not.** An object still being referenced does not mean its scope/lifecycle is valid. Release it per the owner and never use an expired-scope dependency.

**Scenario F:** A unit test with `new Service(fake)` confirms logic is right, yet production has a caching bug. Is the unit test wrong?

Not necessarily. The unit test verifies **business logic**, not **caching advice**. A separate test is needed that invokes the service **through the proxy/container** and observes caching behavior under real configuration.

## Summary

**Proxies determine the path of calls; scopes determine which target is used and for how long; lifecycle callbacks determine when objects are prepared and reclaimed.** In a DI framework, these three mechanisms can make a reference received from the container behave differently from a target created directly with `new`. Keep required dependencies explicit via **constructor injection**, manage bindings at the **composition root**, do not rely on advice for `this` calls in proxy mode, and ensure objects live within their proper scopes. Test business logic in plain Java, then test proxies, scopes, and callbacks on the real container to confirm framework behavior.

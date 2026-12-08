# Captive Dependencies: Dependencies Kept Alive Longer Than Intended

A component can be constructed successfully and injected with the right type yet still behave wrongly because it **holds a reference to a dependency longer than that dependency is permitted to be used**. For example, a service shared throughout the application's runtime retains an object holding information from the first request. Subsequent requests may see stale data, or access an already-closed session.

This situation is commonly called a **captive dependency**: an object with a longer lifetime (the *captive owner*, i.e., the object holding the dependency) has “captured” a dependency that was supposed to have a shorter lifetime. The bug can span multiple intermediate layers and is not solved merely by adding interfaces, `@Inject`, or a DI container.

This lesson belongs to the **Lifecycle and Scopes** chapter of the **DEPENDENCY_INJECTION** module. The goal is to understand the relationship between **scope, lifecycle, ownership, and safe usage**; spot captive dependencies in an object graph; fix them with **constructor injection**, the **composition root**, method parameters, or factories; and verify them in **plain Java** before learning container scope mechanisms.

## 1. Learning Outcomes

After this lesson, you will be able to:

- Explain **captive dependency** and distinguish how long an object **remains referenced** from how long it **remains valid to use**.
- Trace direct or indirect reference paths from a long-lived object to a short-lived dependency and identify why a risk exists.
- Distinguish options commonly called **singleton/application scope**, **request scope**, **task scope**, and **transient/prototype**, while understanding that names may vary across DI containers.
- Analyze symptoms: retained request data, closed resources still being invoked, shared mutable state, and unexpectedly extended lifetimes.
- Use plain Java to fix lifetime relationships and manage resource creation/closing with factories and `try-with-resources`.
- Recognize the limits of fixing via proxies, providers, or changing scope annotations if you still do not understand the dependency's behavior.

## 2. Scope, Lifetime, and Ownership Are Not the Same Concept

Before examining captive bugs, distinguish three questions:

| Question | Concept | Example |
| --- | --- | --- |
| **When and in what context is an instance created/shared?** | **Scope** (instance distribution boundary) | Use one instance for the entire application or one instance per request |
| **Until when is the instance allowed to be used?** | **Lifetime / valid lifespan** | A request session is only valid before the request finishes and the session closes |
| **Who is responsible for ending use and releasing it?** | **Ownership** | The handler creates a session per request and closes it when processing finishes |

In Java, an object can **still exist on the heap** because a reference remains, even though the resource it represents has expired. A `Session` whose `close()` has been called does not vanish from memory; its methods may throw errors or return invalid data if called afterward. Thus, **alive in memory** does not mean **valid in business logic or resource state**.

Common scope types:

| Scope type | Typical usage | Risks to check |
| --- | --- | --- |
| **Application / singleton** | One object shared across the application or within a container | Shared state, concurrency safety, accidentally retaining request data |
| **Request** | One object per HTTP request or equivalent processing turn | Must not be accessed after the request ends |
| **Session / conversation** | One object tied to a user session or conversation | Must not assume the session shares the process's lifetime |
| **Task / unit of work** | One object per task, transaction, or background job | Work must finish and resources must be closed on time |
| **Transient / prototype** | A new instance when creation or resolution is requested | The receiver must know who owns the instance and whether it needs disposal |

These names **are not a universal specification across all frameworks**. For instance, one container may define “singleton” as *one instance per container*; another container may have different rules for prototype creation counts, disposal timing, proxies, and active scopes. Do not infer from an annotation name that every runtime manages things identically.

**Working definition:** a captive dependency occurs when a long-lived object **retains or indirectly retains** a dependency valid only over a shorter span, causing usage, mutation, reuse, or cleanup of the dependency to violate its lifecycle contract.

## 3. Classic Bug: A Singleton Retains Request Data

Suppose `ReportService` handles report export requests. Per-request information is placed in `RequestContext`:

```java
// Code illustrating an invalid scenario; types are assumed to exist.
final class ReportService {
    private final RequestContext context;
    private final ReportStore store;

    ReportService(RequestContext context, ReportStore store) {
        this.context = context;
        this.store = store;
    }

    String render(String reportId) {
        return store.load(reportId, context.tenantId());
    }
}
```

If `ReportService` is configured for **long-term sharing**, while `RequestContext` is valid only within **one request**, we have the relationship:

```mermaid
flowchart TD
    App["Application scope: ReportService<br/>used across many requests"]
    Req["Request scope: RequestContext<br/>valid for one request only"]
    End["First request ends<br/>context expires"]
    App -->|"holds field reference"| Req
    Req -.->|"out of scope"| End
```

Error-prone progression:

1. **Request A** starts; the system creates `RequestContext(A)`.
2. `ReportService` is created for the first time, receives `RequestContext(A)` in its constructor, and is kept around for other requests.
3. **Request A** ends; its context and associated resources are no longer permitted to be used.
4. **Request B** calls `ReportService.render()`. The service still holds **the reference to context A**, instead of B's data.

The outcome depends on how `RequestContext` is designed: it might read the wrong tenant/user, throw an exception due to a closed session, or use stale state. In multi-tenant systems, this can even become a **cross-request data isolation breach**.

Note: the bug stems from **the direction of retained references and relative lifetimes**, not necessarily a type mismatch between the two classes. Constructor injection makes dependencies **explicit**, yet constructor injection itself **does not automatically validate scope**.

### 3.1. When Is It Not a Captive Dependency?

A singleton receiving an instance declared “transient” is not automatically wrong. If the transient object is **stateless**, immutable, designed for long-term use, and has no bounded lifetime, holding it long-term can be completely valid. Conversely, an object marked singleton can still be unsafe if it holds shared mutable data.

Signals to evaluate:

- Does the dependency **become invalid** when the request, transaction, task, or session ends?
- Does the dependency hold **per-user/per-call state** that must not be shared?
- Does the dependency require timely `close/dispose` or a specific thread/transaction?
- Is the owner reusing one instance **instead of a separate instance for a new call**?

Do not draw conclusions merely by comparing instance counts, nor treat making everything a singleton as a fix.

## 4. Retention Paths Can Be Direct, Indirect, or Hidden

### 4.1. Direct Retention in a Field

```java
final class SharedHandler {
    private final RequestSession session;

    SharedHandler(RequestSession session) {
        this.session = session; // Captures session if handler is long-lived.
    }
}
```

If `SharedHandler` is application-scoped and `RequestSession` is request-scoped, this relationship must be checked immediately. However, if both the handler and the session live for a single request, passing it this way **has no captive issue** under the definition above.

### 4.2. Indirect Retention Across Multiple Layers

```mermaid
flowchart LR
    A["Singleton: OrderController"]
    B["Singleton: OrderFacade"]
    C["Request-scoped: UnitOfWork"]
    D["Resource: Transaction / Connection"]
    A -->|"field"| B
    B -->|"field"| C
    C -->|"owns"| D
```

In this graph, `OrderController` does not hold `UnitOfWork` directly, yet holds an `OrderFacade` that retains it. Reviewing constructors individually can easily miss **long reference chains**.

### 4.3. Retention via Callbacks, Lambdas, and Asynchronous Tasks

```java
// Sketch of a lifetime bug; executor runs the task later.
void handle(RequestSession session, java.util.concurrent.Executor executor) {
    executor.execute(() -> useSession(session));
}
```

If `handle` returns and the request closes the session **before the callback runs**, the lambda still holds a reference to an expired session. Here, the “long-lived” owner can be the **task queue** rather than a singleton service.

When offloading work to the background, design **which data is safe to detach from the request**, copy the required immutable values, and create separate resources for the task's lifetime. Do not “fix” it by indefinitely extending a session carrying request state.

### 4.4. Retention via Caches or Static Fields

A cache storing per-request `RequestContext` or `EntityManager` instances can keep references alive after the unit of work has closed. `static` fields can also hold resources past their intended lifetime. Check places **retaining references outside the DI container** as well: listeners, registries, maps, thread-locals, and callbacks.

## 5. Plain Java Example: Reproducing the Bug and Fixing It at the Right Boundary

The example below has a shared report store and a simulated `RequestSession` with a `closed` state. Each session carries a request ID for easy observation. This is an **in-memory lifecycle model**: there is no HTTP, real database, network connection, or DI container; the request ID is not an authentication mechanism.

We test two approaches:

- **Wrong:** `CaptiveReportService` retains the first request's `RequestSession` as a long-lived dependency.
- **Right for this problem:** `ReportService` holds only the shareable `ReportStore`; each invocation receives that request's session. `RequestWorkflow` owns the factory and closes the session inside `try-with-resources`.

Save everything in a single file **`Main.java`**:

```java
import java.util.Objects;

public class Main {
    interface ReportStore {
        String loadSummary(String reportId);
    }

    // Dependency safe to share across calls.
    static final class InMemoryReportStore implements ReportStore {
        @Override
        public String loadSummary(String reportId) {
            Objects.requireNonNull(reportId, "reportId");
            if (reportId.isBlank()) {
                throw new IllegalArgumentException("blank report ID");
            }
            return "summary(" + reportId + ")";
        }
    }

    // Simulates a resource valid only within a single request.
    static final class RequestSession implements AutoCloseable {
        private final String requestId;
        private boolean closed;

        RequestSession(String requestId) {
            this.requestId = Objects.requireNonNull(requestId, "requestId");
            if (requestId.isBlank()) {
                throw new IllegalArgumentException("blank request ID");
            }
        }

        String activeRequestId() {
            if (closed) {
                throw new IllegalStateException("request session is closed");
            }
            return requestId;
        }

        @Override
        public void close() {
            closed = true;
        }
    }

    // WRONG when the service outlives RequestSession.
    static final class CaptiveReportService {
        private final ReportStore store;
        private final RequestSession session;

        CaptiveReportService(ReportStore store, RequestSession session) {
            this.store = Objects.requireNonNull(store, "store");
            this.session = Objects.requireNonNull(session, "session");
        }

        String render(String reportId) {
            return store.loadSummary(reportId)
                    + " @ " + session.activeRequestId();
        }
    }

    // Long-lived service, does NOT retain per-request session.
    static final class ReportService {
        private final ReportStore store;

        ReportService(ReportStore store) {
            this.store = Objects.requireNonNull(store, "store");
        }

        String render(String reportId, RequestSession session) {
            Objects.requireNonNull(session, "session");
            return store.loadSummary(reportId)
                    + " @ " + session.activeRequestId();
        }
    }

    // Contract for creating a NEW session per invocation.
    interface RequestSessionFactory {
        RequestSession open(String requestId);
    }

    // Safe to keep long-term because it holds only an appropriate service and factory.
    static final class RequestWorkflow {
        private final ReportService reports;
        private final RequestSessionFactory sessions;

        RequestWorkflow(
                ReportService reports,
                RequestSessionFactory sessions) {
            this.reports = Objects.requireNonNull(reports, "reports");
            this.sessions = Objects.requireNonNull(sessions, "sessions");
        }

        String handle(String requestId, String reportId) {
            // Each invocation has its own session and clear owner.
            try (RequestSession session = sessions.open(requestId)) {
                return reports.render(reportId, session);
            }
        }
    }

    // Composition root: chooses and wires long-lived dependencies.
    static RequestWorkflow compose(ReportStore sharedStore) {
        ReportService reports = new ReportService(sharedStore);
        RequestSessionFactory factory = RequestSession::new;
        return new RequestWorkflow(reports, factory);
    }

    public static void main(String[] args) {
        ReportStore sharedStore = new InMemoryReportStore();

        // Reproduce captive dependency: service outlives request A.
        CaptiveReportService captive;
        try (RequestSession requestA = new RequestSession("REQ-1")) {
            captive = new CaptiveReportService(sharedStore, requestA);
            System.out.println(
                    "Captive during first request: "
                            + captive.render("R-7"));
        }

        // Request A is closed, yet captive still holds the reference.
        boolean detected = false;
        try {
            captive.render("R-7");
        } catch (IllegalStateException expected) {
            detected = true;
            System.out.println(
                    "Captive after first request: session closed");
        }
        if (!detected) {
            throw new AssertionError("expected captive dependency failure");
        }

        // Fix: shared workflow, fresh session per call.
        RequestWorkflow workflow = compose(sharedStore);
        String resultA = workflow.handle("REQ-A", "R-7");
        String resultB = workflow.handle("REQ-B", "R-7");

        if (!resultA.equals("summary(R-7) @ REQ-A")
                || !resultB.equals("summary(R-7) @ REQ-B")) {
            throw new AssertionError("unexpected request isolation");
        }

        System.out.println("Safe request A: " + resultA);
        System.out.println("Safe request B: " + resultB);
        System.out.println("Plain Java verification: PASS");
    }
}
```

Run with JDK 11 or higher:

```bash
javac -encoding UTF-8 Main.java
java Main
```

Expected output:

```text
Captive during first request: summary(R-7) @ REQ-1
Captive after first request: session closed
Safe request A: summary(R-7) @ REQ-A
Safe request B: summary(R-7) @ REQ-B
Plain Java verification: PASS
```

### 5.1. Why Did the First Version Fail?

The `captive` variable kept `CaptiveReportService` alive past request A's block. The service itself remained in memory, and its `session` field still referenced A's `RequestSession`. At the end of `try-with-resources`, `close()` marked the session invalid. Calling `render` again afterward throws an error.

If `RequestSession` **did not detect being closed**, the same bug could manifest silently: the service would keep reading `REQ-1` during request B. That is an important reason to verify **semantics and lifecycle**, not merely whether an object is `null`.

### 5.2. Why Is the Second Version Safer?

`RequestWorkflow` is kept long-term, yet holds only `ReportService` and a `RequestSessionFactory`, both designed for application-wide use. Whenever `handle` is called, the factory opens a **new session**, and `try-with-resources` closes it before finishing the invocation.

`ReportService` receives the current turn's session via a **method parameter** and uses it immediately inside the call; it neither stores the session in a field nor retains it in a deferred callback. Thus, request A's state is not retained for B.

Point to emphasize: passing a short-lived dependency via a method parameter **is only safe when the consumer does not retain it past its lifetime**. If `render` stores the session in a cache, launches a background task holding the session, or returns a closure used after the request closes, the captive bug returns.

### 5.3. Two Different Dependency Layers in the Same Graph

```mermaid
flowchart TD
    Root["Composition root"]
    Workflow["RequestWorkflow<br/>shared"]
    Reports["ReportService<br/>shared"]
    Store["ReportStore<br/>shared"]
    Factory["RequestSessionFactory<br/>shared"]
    SessionA["RequestSession A<br/>one handle call"]
    SessionB["RequestSession B<br/>another handle call"]
    Root -->|"creates"| Workflow
    Workflow --> Reports
    Workflow --> Factory
    Reports --> Store
    Factory -.->|"creates per call"| SessionA
    Factory -.->|"creates per call"| SessionB
    SessionA -.->|"passed to method, then closed"| Reports
    SessionB -.->|"passed to method, then closed"| Reports
```

Dashed arrows depict **temporary runtime participation**, not long-term field references kept by `ReportService` to both sessions. The composition root determines the overall architecture; the factory creates the request-lifetime part at actual processing time.

### 5.4. Limitations of the Example

`RequestSession` uses only a `boolean closed` flag to simulate lifetime; it is not an authentication session, transaction, JDBC connection, or thread-safe mechanism. The example runs sequentially on a single thread. In a real application, you must determine each resource's exact lifetime and how concurrent requests, exceptions, cancellations, and asynchronous tasks are handled. The example proves **a direction for lifecycle management**, not that a DI container automatically blocks every captive dependency.

## 6. Strategies for Fixing Captive Dependencies Based on the Short-Lived State's Role

No single annotation change fits every case. Choose the solution based on **why the dependency must be short-lived** and **who must bear responsibility**.

| Fix | Fits when | What to avoid |
| --- | --- | --- |
| **Pass per-turn data via parameters** | A shared service needs an ID, value, or context only during a synchronous call | Saving context in a field/cache or retaining it in a task after the request ends |
| **Narrow the consumer's scope** | The consumer genuinely carries per-request/per-task private state | Reusing a finished consumer, or breaking sharing required elsewhere |
| **Inject factory/provider, create on time** | A long-lived consumer needs to create short-lived resources per task | Creating once and caching the result; forgetting to close or handle errors |
| **Inject a scoped proxy** | The container supports a proxy resolving the target for the active context | Assuming the proxy works outside a scope, or caching the real target after resolution |
| **Extract immutable data from short-lived resource** | A background task needs only a few values permitted to outlive the request | Copying the whole session/transaction object or unnecessary secrets |
| **Change ownership and shutdown protocol** | A resource has a lifetime managed by an explicit factory/host | Closing the resource while other consumers are still using it |

### 6.1. Passing Request Data into Methods

A long-lived **stateless** service can accept per-request data at processing time:

```java
final class PriceService {
    private final PriceCatalog catalog; // Safe to share.

    PriceService(PriceCatalog catalog) {
        this.catalog = catalog;
    }

    long quote(String customerId, String sku) {
        // customerId belongs to the call, not saved in a service field.
        return catalog.priceFor(customerId, sku);
    }
}
```

This snippet illustrates structure; `PriceCatalog` is assumed to be an application-defined contract. It fits if the operation only needs `customerId` during the call. Do not pass a closed resource object or scatter access to sensitive data unnecessarily.

### 6.2. Using a Factory or Provider with a Clear Lifecycle Contract

When a resource such as `UnitOfWork`, `Transaction`, or a connection is needed, a factory can create it **per task**. The consumer or handler owns that resource within a defined boundary:

```java
// Sketch: UnitOfWork and UnitOfWorkFactory are application APIs.
void handle(Command command) {
    try (UnitOfWork unit = unitFactory.open()) {
        process(command, unit);
        unit.commit();
    }
}
```

**Transaction note:** not every `UnitOfWork.close()` automatically rolls back; `commit/rollback/close` must be specified per the concrete contract. Nor does every provider return a new object: some providers return the object belonging to the current scope. Read the provider's exact semantics rather than treating “inject a provider” as an automatic fix.

### 6.3. Narrowing the Scope of the Consumer Itself

If `ReportService` truly needs to retain `RequestSession` throughout processing, we can create **one `ReportService` per request** and discard it when the request finishes:

```java
// Sketch of per-request wiring, not a standalone Java file.
try (RequestSession session = sessionFactory.open(requestId)) {
    ReportServiceForRequest service =
            new ReportServiceForRequest(reportStore, session);
    service.render(reportId);
}
```

Then the service and session share the same usage boundary. If the service carries request-managed state, this can be a reasonable design. The application's main composition root can supply a **request handler factory** to construct the short-lived graph segment on each request.

### 6.4. Using a Scoped Proxy When Supported by the Container

Some DI containers allow injecting a **long-lived proxy** into a long-lived service; whenever the proxy is invoked, the container looks up the target matching the current request/task. This can avoid holding the first request's object directly.

However, understand clearly:

- The proxy only resolves the right target when an **active scope** exists; calls outside a request can fail.
- Another thread or asynchronous task may not automatically carry the request context.
- If code unwraps the real target and caches it, the captive relationship can reappear.
- Proxies do not automatically make mutable state thread-safe, do not replace closing, and do not guarantee proper transaction handling.

Before configuring a proxy, try explaining the lifetime relationship using **factories or method parameters in plain Java**. If you cannot identify the owner and usage window that way, a proxy risks merely hiding the issue.

## 7. How Far Can a DI Container Detect Errors?

DI containers have differing rules. Some containers immediately reject direct “singleton depends on scoped service” configurations lacking an appropriate proxy or factory; some generate proxies to resolve per request; others allow the graph to be built while leaving proper lifetime management to the developer.

Therefore, there is no universal rule that **containers always block** or **containers never block** captive dependencies.

### 7.1. Case of a Transient Being “Frozen” Upon Injection

A common mechanism creates dependencies when the container constructs the consumer:

```text
Container creates shared Service
  -> resolves a transient Worker
  -> passes Worker into Service constructor
  -> Service holds Worker in a field for Service's lifetime
```

Here, `Worker` is not recreated on **every method call of `Service`** just because it was registered as transient. If business logic needs a fresh worker for each job, a factory/provider mechanism or per-task graph creation is needed.

Yet holding a transient instance for a long time **is not always a bug**: if the worker is immutable, holds no task state, and has no early release requirement, it may be designed for long-term use. The scope name describes **how the instance is created/provided**, while the actual contract determines **the valid usage period**.

### 7.2. Graph Lifecycle and Request Scope

In an HTTP request, containers typically have mechanisms to create and destroy request-scoped components. In plain Java, the equivalent flow is:

```text
Long-lived App root
  -> receives request
  -> creates per-request graph segment
  -> invokes use case
  -> finishes or cancels request
  -> closes per-request graph segment and resources
App root continues serving the next request
```

Dependency paths must respect this boundary. An application with multiple scopes such as session, job, transaction, or WebSocket also needs an explicit model for each; you cannot assume everything matches an HTTP request's duration.

## 8. Data, Concurrency, and Resource Risks

### 8.1. Accidentally Retaining the First Request's Data

A singleton holding `currentUserId` or `tenantId` in a field assigned during the first call will misbehave when serving others. Some bugs of this kind can become **cross-tenant information leaks**. Store per-call data in a properly scoped request object/context, or pass needed values into methods.

### 8.2. A Closed Dependency Still Being Invoked

An `EntityManager`, transaction, stream, statement, or session can remain referenced after its owner closes it. Failures can include exceptions, undefined behavior, or silent resource retention. Do not “fix” this by removing the close call: that can cause resource leaks and violate transaction boundaries.

### 8.3. Sharing Objects That Are Not Thread-Safe

A long-lived object can be called concurrently. If it holds a request's mutable state, two threads can overwrite each other's data. Even without a captive dependency in the sense of an expired resource, you must still check **thread safety** and isolation per execution turn.

Do not confuse “singleton” with “thread-safe.” Singleton describes only instance scope under an allocation mechanism; concurrency safety is a separate property of the implementation.

### 8.4. Cleanup in the Wrong Order or by the Wrong Owner

If a factory creates a short-lived object and hands it to another consumer that keeps it long-term, the creator might close it too early or nobody closes it at all. When multiple resources are nested, clearly determine:

1. Who **creates** the dependency?
2. Who is allowed to **use** it and in what context?
3. Who **owns closing** it?
4. After closing, can any callback/task still access the dependency?
5. If processing fails, which resources must be rolled back/canceled?

Separating construction and activation at the composition root simplifies lifecycle management, yet does not automatically solve **when each part of the graph terminates**.

## 9. How to Read an Object Graph to Detect Captive Dependencies

When reviewing DI configuration or constructor-injection code, start from the **longest-lived** objects:

1. **Identify long-lived owners:** application services, singleton controllers, schedulers, listeners, caches, or task queues.
2. **List dependency fields:** inspect from owners to direct dependencies; keep following each dependency's dependencies to uncover indirect relationships.
3. **Note expected scope/lifetime:** application, request, session, task, transaction, or local resource. For objects without a declared scope, check how they are actually created.
4. **Find where the dependency becomes invalid:** end of request, commit/rollback, close, timeout, cancellation, or shutdown.
5. **Look for uses after that boundary:** asynchronous callbacks, scheduled runs, a second request, caches, or reused singletons.
6. **Choose where to receive the dependency at the right moment:** method argument, request-level factory, provider, or scoped proxy with clear usage conditions.
7. **Record the owner responsible for closing:** use `try-with-resources` where possible; for long-running resources, implement ordered shutdown.
8. **Test two requests and mid-operation closing:** verify state does not mix, closed resources are not used, and references are not kept past the lifecycle.

This is a principled review procedure. Systems with multiple threads, transactions, and lifecycle callbacks require integration tests as well, because not every bug can be caught by a plain Java unit test.

## 10. Distinguishing From Neighboring Issues

| Symptom | Is it necessarily a captive dependency? | What to check |
| --- | --- | --- |
| Singleton holds an immutable object | **Not necessarily** | Does the object have a valid lifetime throughout and contain no scoped data? |
| Singleton holds a request context | **Usually a strong sign** | Is the context replaced per request, and is it still valid after the first request? |
| Service takes a transient in its constructor | **Not automatically** | Is transient defined per resolution or per use? Does it have private state or cleanup? |
| Resource forgotten to be `close()`d even though no one keeps it long | Might be a separate **resource leak** | Who owns and closes it? |
| Singleton has a mutable counter accessed concurrently | Might be a **race condition**, not necessarily captive | Synchronization, immutability, or per-request state design |
| Request uses a thread-safe singleton repository | **Can be completely valid** | Is the repository suitable for sharing and does it own resources properly? |
| Callback retains a session after the request ends | **Likely captive** | When will the callback run, and who owns the context and resource? |
| Container reports no active request scope | **Likely accessing outside context** | Does the call happen outside scope, lack a proxy, or did a task lose context? |

What matters is **finding the concrete root cause**. A scope-related issue can simultaneously be a shared-state or cleanup bug; in other cases, it is purely a resource leak that does not stem from capturing a short-lived dependency.

## 11. Design Exercise

Suppose a payment-processing service has the structure:

```text
ApplicationPaymentFacade (shared)
  -> PaymentWorkflow (shared)
      -> TransactionSession (per transaction)
          -> DatabaseConnection (closed when transaction ends)
```

In the current implementation, `PaymentWorkflow` receives `TransactionSession` via its constructor. The first task succeeds; the next task reports “transaction already closed.”

Follow these steps:

1. Redraw the object graph and mark which component outlives which.
2. Determine whether `PaymentWorkflow` needs to retain the session across tasks.
3. Propose a `TransactionSessionFactory` with an `open()` method and specify who calls `close()`.
4. Describe how to pass the session into the processing step **without keeping it in a long-lived field**; or consider creating a new workflow per transaction if the workflow truly carries per-transaction state.
5. Describe two failure scenarios: the transaction throws an exception mid-processing, and a payment callback runs after the transaction has closed.
6. Specify a minimal test proving two consecutive transactions do not reuse a closed session.

**Design hint:** the application facade can hold a **stateless** workflow and a long-lived factory; on each payment, the workflow opens a separate transaction via the factory inside a cleanup block and passes the transaction to the functions needing it. If a transaction must be tied to a whole workflow object, create a new workflow inside the transaction scope. Do not extend the session beyond the transaction merely to avoid structural changes.

## 12. Self-Check

**Scenario A.** `NotificationService` is shared across the application. Its constructor receives `RequestContext` containing the first request's locale and tenant. The second request needs a different locale. What is the problem?

**Hint:** The service retains the previous request's context too long; this is a captive dependency. Pass each request's locale/tenant at the right time or scope the service per request. Do not assume one request-scoped instance can serve as the valid data source for all requests.

**Scenario B.** A singleton has a field of type `Formatter` created by a transient factory, holding no state, needing no close, and designed for reuse. Must this be treated as a captive bug?

**Hint:** No. Check `Formatter`'s lifetime and thread-safety contracts. The name transient describes allocation mechanics and is not enough to declare long-term retention wrong.

**Scenario C.** A team replaces `RequestSession` with a provider injected into a singleton, yet the constructor calls `provider.get()` once and stores the result in a field. Is the bug fixed?

**Hint:** Unlikely; it is usually still wrong. A provider only helps if resolution happens **on time** within an active valid scope and the target is not retained past its lifetime. Use the provider on each processing turn or create a short-lived graph segment with a clear owner.

**Scenario D.** A controller holds a singleton service; the service takes only `userId` as a parameter, stores nothing, and launches no deferred callbacks using it. Is there a captive issue simply because a request passes data to a singleton?

**Hint:** No. The dependency is not retained past its lifetime; a synchronous call using a request value within the active boundary can be valid. Check the thread safety of any shared dependencies as well.

**Scenario E.** A task queue holds a lambda referencing a request's transaction. The request ends before the task executes. What risk is this and how do you fix it?

**Hint:** The queue extends the reference lifetime to the transaction; the task may use a closed resource. Pass only the required values permitted to outlive the request into the task, and open a new transaction under the task's lifetime if needed.

## 13. Key Takeaways

- A **captive dependency** occurs when a long-lived object or mechanism retains a dependency valid only within a shorter scope; the problem can be direct or indirect.
- **Scope is not the same as an object still being in memory.** A closed session may remain referenced yet no longer be valid to use.
- **Constructor injection** reveals dependency relationships but does not prevent captive dependencies on its own; you must understand the graph, request/task boundaries, and resource ownership.
- **Singleton is not automatically thread-safe; transient is not automatically short-lived in every sense.** Check actual behavior and how the container allocates instances.
- **Passing data per call, creating resources via a factory, or narrowing the consumer's scope** are common fixes. Proxies/providers only help when resolution and cleanup happen in the right context.
- **The composition root manages the long-lived graph; short-lived graph segments need clear creation and closing points.** Plain Java is enough to simulate and test this before moving to a DI container.

When analyzing a short-scoped dependency, ask: **“Who is holding it, how long will they hold it, when does it expire, and can any execution path still call it after that point?”** Answering those four questions will lead you to the real cause of a captive dependency instead of merely swapping annotations or initialization timing.

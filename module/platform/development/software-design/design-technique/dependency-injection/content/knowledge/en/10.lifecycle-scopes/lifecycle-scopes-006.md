# Long-Lived Objects Holding References to Short-Lived Request State

## 1. A Scope Bug Easily Masked by Constructor Injection

**Dependency Injection (DI)** lets business classes receive their dependencies from outside instead of creating and wiring them themselves. Yet an object graph that uses syntactically valid constructor injection can still be wrong in terms of **lifecycle** and **scope**.

Suppose an application has two kinds of objects:

- `OrderService`, created once when the application starts and shared across many requests.
- `RequestContext`, created separately per request, carrying the authenticated identity, trace ID, and data valid only while that request is running.

If the composition root passes the first request's `RequestContext` into the constructor of the shared `OrderService`, the service can keep it in a field for the lifetime of the application. This is a **captive dependency** (a dependency captured beyond its valid lifetime), a form of **scope mismatch**: a long-lived object directly holds a reference to state that should only live briefly.

~~~java
// Code illustrating a design error, using types defined in this lesson.
final class WrongOrderService {
    private final OrderStore store;
    private final RequestContext capturedRequest; // Wrong scope!

    WrongOrderService(OrderStore store, RequestContext request) {
        this.store = store;
        this.capturedRequest = request;
    }

    void place(String orderId) {
        store.save(capturedRequest.actorId(), orderId);
    }
}
~~~

`WrongOrderService` genuinely **uses DI**: it receives dependencies through its constructor. The problem is that the `capturedRequest` reference is stored longer than the boundary within which it is meaningful. Changing the constructor parameter type to an interface or adopting a DI container will not automatically fix this bug.

Consequences can include:

1. **Wrong user or tenant data:** if the context has no expiration check, request B can use the identity still saved from request A.
2. **Using an expired object:** once request A finishes, A's context/session/connection may have been closed; the service still references it and fails.
3. **Retaining memory or resources too long:** the singleton's reference prevents related objects from being collected when no longer needed.
4. **Race conditions:** if someone tries to “fix” it by updating a `currentRequest` field on each new request, concurrent requests will overwrite one another's state.

This lesson focuses on **recognizing and fixing invalid lifetime relationships** in plain Java while preserving constructor injection and the composition root before moving to a DI container's request-scope mechanisms.

## 2. Scope, Lifetime, and Reference Retention Authority Are Three Distinct Issues

**Scope** is the boundary within which components are permitted to share one instance; **lifecycle** is the span from when an instance is created until it becomes invalid or is closed. **Reference retention authority** determines whether an object may be stored for later use or only borrowed for a single operation.

| Scope | Creation time | Termination time | Examples |
| --- | --- | --- | --- |
| Application (application / singleton within a container) | At startup or when first needed | When the application stops or the container closes | Services without request state, shared clients, connection pools |
| Request | When a request begins | When the request completes, even if an error occurs | Request context, transaction, unit of work |
| Job / operation | When the job is accepted | When the job finishes or is canceled | Message processing context, job-specific stream |
| Transient | Each time creation is requested | Per the owner's contract or when unreferenced | Stateful helpers, command objects |

In practice, scope names depend on the application and framework; “singleton” usually means only **one instance within a specific management boundary**, not by default a single unique instance across all processes.

Once created, an object is not guaranteed to remain usable forever. For instance, `RequestContext` can linger in memory after a request finishes while **its contractual validity has expired**. The garbage collector has no concept of “request ended” to warn you when a singleton still references an old context.

### A Useful Rule About Lifetime Relationships

If an object **stores a reference in a field and uses it at later times**, the referenced object must remain valid across all those periods of use. For an application-lived service, directly retaining a request-lived session usually violates this condition.

However, **a long-lived service can use per-request data via method parameters** provided it uses it only during the call, without saving it or leaking it into tasks that run later. That is the decisive distinction when designing APIs.

## 3. Timeline Illustration: “The First Request Gets Captured”

~~~mermaid
sequenceDiagram
    participant App as Composition root
    participant S as Shared OrderService
    participant A as Request A / Context A
    participant B as Request B / Context B
    App->>S: Created once
    A->>S: Wires Context A into service improperly
    Note over S: Field holds Context A
    A-->>A: Ends, Context A expires
    B->>S: Submits B's order
    Note over S,B: Service still references Context A
    S-->>B: Wrong identity or closed-context error
~~~

There are two ways the bug can manifest:

**Without checking context expiration:** `context.actorId()` still returns `"user-A"`. Request B can be processed under A's identity. This is a severe request-isolation breach; the system must never infer from data “still being readable” that it remains valid.

**With checking context expiration:** `context.actorId()` throws `IllegalStateException` after request A ends. Failing loudly surfaces the issue early, yet the system must still be fixed architecturally so each request uses its own valid context.

Another easily confused mistake is a **mutable field**:

~~~java
final class AlsoWrongOrderService {
    private RequestContext currentRequest;

    void setCurrentRequest(RequestContext request) {
        this.currentRequest = request;
    }

    void place(String orderId) {
        // Request B can replace currentRequest while request A is still running.
        saveFor(currentRequest.actorId(), orderId);
    }

    private void saveFor(String actorId, String orderId) {
        // Illustrates the data-saving call path.
    }
}
~~~

Swapping the field per request does not turn a singleton into a request-scoped service. It turns each request's data into **shared mutable state** and breaks immediately under concurrent execution, even if `currentRequest` is declared `volatile`: `volatile` only addresses certain cross-thread visibility guarantees and does not bind each request to its own identity.

## 4. The Right Object Graph: Hold Long-Lived Dependencies, Pass Short-Lived Data Per Call

A clean design in plain Java:

- The composition root creates one shared `OrderStore` and one shared `OrderService`.
- Each request gets its own `RequestContext`, created from authenticated identity info at the **request boundary**.
- `OrderService` receives its mandatory `OrderStore` via **constructor injection**.
- `OrderService.place(request, orderId)` receives `RequestContext` via **method/parameter injection**, uses it immediately and finishes, without saving it in a field.
- The request boundary ensures `RequestContext` expires when the request ends.

~~~mermaid
flowchart TB
    Root["Application / composition root"] -->|"creates once"| Store["OrderStore"]
    Root -->|"constructor injection"| Service["Shared OrderService"]
    Service -->|"long-lived field"| Store
    RequestA["Request A"] -->|"creates and owns"| ContextA["RequestContext A"]
    RequestB["Request B"] -->|"creates and owns"| ContextB["RequestContext B"]
    RequestA -->|"calls place(A, orderId)"| Service
    RequestB -->|"calls place(B, orderId)"| Service
    ContextA -.->|"only a parameter for call A"| Service
    ContextB -.->|"only a parameter for call B"| Service
~~~

**Dashed arrows in the diagram indicate temporary usage**, not a long-lived reference edge stored in a field. Two requests can share one service provided the service holds no per-request state and shared dependencies are designed safely for that usage pattern.

The key is **passing short-lived data to the exact place it is needed**, while keeping long-lived dependency creation and configuration in the composition root.

## 5. Complete Java 11 Example: Fixing a Captive Dependency

The following example simulates two sequential requests belonging to two different accounts. It uses an in-memory repository so it runs with the JDK alone, without a web server, Spring, or a DI container.

Save as `ScopedOrderDemo.java`:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class ScopedOrderDemo {

    // Valid only within the scope of a single request.
    public static final class RequestContext implements AutoCloseable {
        private final String actorId;
        private boolean closed;

        public RequestContext(String actorId) {
            if (actorId == null || actorId.isBlank()) {
                throw new IllegalArgumentException("Invalid actorId");
            }
            this.actorId = actorId;
        }

        public String actorId() {
            if (closed) {
                throw new IllegalStateException(
                        "RequestContext has expired");
            }
            return actorId;
        }

        @Override
        public void close() {
            closed = true;
        }
    }

    // Contract of a long-lived dependency.
    public interface OrderStore {
        void save(String actorId, String orderId);
    }

    // Illustrative adapter used sequentially; does not yet support concurrent writes.
    public static final class InMemoryOrderStore implements OrderStore {
        private final List<String> saved = new ArrayList<>();

        @Override
        public void save(String actorId, String orderId) {
            saved.add(actorId + ":" + orderId);
        }

        public List<String> snapshot() {
            return List.copyOf(saved);
        }
    }

    // WRONG WAY: retains a single request's reference inside a long-lived service.
    public static final class CaptiveOrderService {
        private final OrderStore store;
        private final RequestContext capturedRequest;

        public CaptiveOrderService(
                OrderStore store, RequestContext capturedRequest) {
            this.store = Objects.requireNonNull(store, "store");
            this.capturedRequest =
                    Objects.requireNonNull(capturedRequest, "capturedRequest");
        }

        public void place(String orderId) {
            store.save(capturedRequest.actorId(), orderId);
        }
    }

    // RIGHT WAY: retains only shared dependencies.
    public static final class OrderService {
        private final OrderStore store;

        public OrderService(OrderStore store) {
            this.store = Objects.requireNonNull(store, "store");
        }

        public void place(RequestContext request, String orderId) {
            Objects.requireNonNull(request, "request");
            if (orderId == null || !orderId.matches("[A-Z0-9-]+")) {
                throw new IllegalArgumentException("Invalid orderId");
            }

            // Reads data within the request's lifetime; does not retain request.
            String actorId = request.actorId();
            store.save(actorId, orderId);
        }
    }

    // Application boundary: creates long-lived dependencies once.
    public static final class Application {
        private final InMemoryOrderStore store =
                new InMemoryOrderStore();
        private final OrderService orders =
                new OrderService(store);

        public void handleRequest(
                String authenticatedActorId, String orderId) {
            // In production, actorId must come from a trusted auth mechanism.
            try (RequestContext request =
                    new RequestContext(authenticatedActorId)) {
                orders.place(request, orderId);
            }
        }

        public List<String> savedOrders() {
            return store.snapshot();
        }
    }

    public static void main(String[] args) {
        // Bug demo: context A is closed, yet the service still holds a reference.
        InMemoryOrderStore wrongStore = new InMemoryOrderStore();
        CaptiveOrderService wrongService;

        try (RequestContext requestA = new RequestContext("user-A")) {
            wrongService = new CaptiveOrderService(wrongStore, requestA);
            wrongService.place("ORDER-A1");
        }

        try (RequestContext requestB = new RequestContext("user-B")) {
            try {
                wrongService.place("ORDER-B1");
                throw new AssertionError(
                        "Wrong service should not be able to use context A");
            } catch (IllegalStateException expected) {
                System.out.println("Captive dependency detected: "
                        + expected.getMessage());
            }
        }

        // Right graph: one shared service, separate context per request.
        Application app = new Application();
        app.handleRequest("user-A", "ORDER-A2");
        app.handleRequest("user-B", "ORDER-B2");

        System.out.println(app.savedOrders());
    }
}
~~~

Compile and run:

~~~bash
javac ScopedOrderDemo.java
java ScopedOrderDemo
~~~

Expected output:

~~~text
Captive dependency detected: RequestContext has expired
[user-A:ORDER-A2, user-B:ORDER-B2]
~~~

In the example, `RequestContext.close()` merely flips a state flag to check the contract. In a real application, the context may own closeable resources such as a transaction or stream. If the context has nothing to release, it can be modeled as a data object valid for the request while letting the **request boundary** enforce its usage lifecycle, without forcing every context to implement `AutoCloseable`.

**Never accept `authenticatedActorId` directly from arbitrary client-sent data.** In a real system, this value must be extracted from a trusted authentication mechanism, and the business operation must still verify appropriate authorization. This example focuses solely on isolation between requests.

### What Changed After the Fix?

| Before | After |
| --- | --- |
| `CaptiveOrderService` held `RequestContext` in a field | `OrderService` holds only `OrderStore` |
| Identity was bound to the service instance | Identity travels with each `place(request, ...)` call |
| Request B could use context A or a closed context | Request B always supplies a still-valid context B |
| Service and context scopes were mixed | Long-lived and short-lived scopes have clear boundaries |
| Hard to test isolation | Two sequential requests and expired-context cases are easily tested |

## 6. Testing: Catching Wrong Identity and Expired-Context Usage

Testing only one request is usually insufficient to catch a captive dependency: on the first request, a service holding the wrong context can still return the right answer. Test **multiple requests with distinct identities**, and intentionally try using an already-closed context.

Save as `ScopedOrderDemoTest.java` in the same directory:

~~~java
import java.util.List;

public final class ScopedOrderDemoTest {
    static void check(boolean valid, String message) {
        if (!valid) {
            throw new AssertionError(message);
        }
    }

    static void testPerRequestIsolation() {
        ScopedOrderDemo.Application app = new ScopedOrderDemo.Application();

        app.handleRequest("alice", "ORDER-101");
        app.handleRequest("bob", "ORDER-102");

        List<String> actual = app.savedOrders();
        check(
                actual.equals(List.of(
                        "alice:ORDER-101",
                        "bob:ORDER-102")),
                "Each order must match its request's identity");
    }

    static void testExpiredContextRejected() {
        ScopedOrderDemo.InMemoryOrderStore store =
                new ScopedOrderDemo.InMemoryOrderStore();
        ScopedOrderDemo.OrderService service =
                new ScopedOrderDemo.OrderService(store);

        ScopedOrderDemo.RequestContext expired =
                new ScopedOrderDemo.RequestContext("alice");
        expired.close();

        boolean rejected = false;
        try {
            service.place(expired, "ORDER-103");
        } catch (IllegalStateException expected) {
            rejected = true;
        }

        check(rejected, "Must reject expired context");
        check(store.snapshot().isEmpty(),
                "Must not save data when context has expired");
    }

    static void testWrongGraphCapturesFirstRequest() {
        ScopedOrderDemo.InMemoryOrderStore store =
                new ScopedOrderDemo.InMemoryOrderStore();
        ScopedOrderDemo.RequestContext requestA =
                new ScopedOrderDemo.RequestContext("alice");
        ScopedOrderDemo.CaptiveOrderService wrong =
                new ScopedOrderDemo.CaptiveOrderService(store, requestA);

        wrong.place("ORDER-104");
        requestA.close();

        boolean failed = false;
        try {
            wrong.place("ORDER-105");
        } catch (IllegalStateException expected) {
            failed = true;
        }

        check(failed, "Wrong service still holds ended context");
        check(store.snapshot().equals(List.of("alice:ORDER-104")),
                "Wrong service must not save order after context expires");
    }

    static void testInvalidInputDoesNotReachStore() {
        ScopedOrderDemo.InMemoryOrderStore store =
                new ScopedOrderDemo.InMemoryOrderStore();
        ScopedOrderDemo.OrderService service =
                new ScopedOrderDemo.OrderService(store);

        try (ScopedOrderDemo.RequestContext request =
                new ScopedOrderDemo.RequestContext("alice")) {
            boolean rejected = false;
            try {
                service.place(request, "not valid");
            } catch (IllegalArgumentException expected) {
                rejected = true;
            }
            check(rejected, "Must reject malformed order ID");
        }

        check(store.snapshot().isEmpty(), "Must not save invalid order");
    }

    public static void main(String[] args) {
        testPerRequestIsolation();
        testExpiredContextRejected();
        testWrongGraphCapturesFirstRequest();
        testInvalidInputDoesNotReachStore();
        System.out.println("All tests passed.");
    }
}
~~~

Run:

~~~bash
javac ScopedOrderDemo.java ScopedOrderDemoTest.java
java ScopedOrderDemoTest
~~~

These tests verify two design-significant properties: **a context is valid only within its request**, and **a shared service does not overwrite or capture different requests' identities**.

`InMemoryOrderStore` uses `ArrayList` to keep the example readable; it is an adapter meant for sequential execution. If multiple requests genuinely run concurrently, the repository must support concurrency, or persistence must use proper synchronization/transactions. That improvement is separate from preventing the service from retaining out-of-scope context.

## 7. Fix Options Depending on the Short-Lived State's Role

Not every application should pass the entire `RequestContext` into every method. The right choice depends on responsibilities, how scopes are defined, and asynchronous needs.

| Scenario | Recommended design | Watch out for |
| --- | --- | --- |
| Stateless service occasionally needs identity or trace ID | **Method injection:** pass the value/context on the call that needs it | Never save references into fields, deferred closures, or shared caches |
| A use case is created and used entirely within one request | Create a **request-scoped service** at the request boundary | All request-bound dependencies must expire alongside the request |
| A singleton needs a new worker/session for each task | Inject an appropriate **factory** that creates per-task objects | Factory and caller must agree on who closes created objects |
| A singleton needs access to a request-scoped dependency via a container | Inject a container-supported provider/proxy | An active scope must exist at resolution time; framework-dependent |
| A task runs after the HTTP request has ended | Copy required data into an independent **command/job snapshot** | Authentication, authorization, and data semantics must be preserved |

### 7.1. Method Injection for Short-Lived Information

In the main example, `OrderService.place(RequestContext request, String orderId)` receives the context **on every call**. The parameter is not a field and is consumed immediately. This is the easiest approach to follow when business logic is synchronous and the dependency is needed only during the call.

If a method only needs `actorId`, consider passing a specific value or immutable value object instead of the full request context. Still, choosing what data to pass must align with security boundaries: the actor ID must originate from authentication, not from untrusted self-assertion by an external caller.

### 7.2. Per-Request Factory

An application with multiple objects living only for a request can organize a factory that creates **the entire per-request graph**:

~~~java
// API sketch; types are assumed to be application components.
final class RequestWorkflowFactory {
    private final SharedOrderStore store; // App-scoped

    RequestWorkflowFactory(SharedOrderStore store) {
        this.store = store;
    }

    RequestWorkflow open(AuthenticatedIdentity identity) {
        RequestSession session = RequestSession.open(identity);
        return new RequestWorkflow(new RequestOrderService(store, session),
                session);
    }
}

// Caller owns workflow and uses it within the request boundary:
try (RequestWorkflow workflow = factory.open(identity)) {
    workflow.orders().place(orderId);
}
~~~

This snippet **illustrates a design interface**, not a standalone compilable program: types like `SharedOrderStore`, `AuthenticatedIdentity`, and `RequestWorkflow` are application-defined components.

The advantage here is that a service carrying short-lived state is itself created **in the same scope** as its state. Conditions to maintain: the request factory must not cache such objects inside a singleton; `RequestWorkflow.close()` must release the resources that workflow actually owns.

### 7.3. Provider or Proxy in a DI Container

Some containers allow a singleton to hold a **provider** or **proxy** for a request-scoped dependency. When invoked, the provider/proxy looks up **the instance belonging to the current request**, instead of pinning the first request's object.

This mechanism differs from directly storing a real `RequestContext` inside a singleton. It relies on the framework's ability to determine the active request. Calling the provider outside a valid scope may fail; hopping onto another thread without propagating context properly can also produce wrong results. Exact details vary across frameworks and configurations.

Therefore, **a provider is not a recipe for extending a request's lifetime**. It is merely a way to defer dependency resolution to the active scope.

## 8. Asynchronous Trap: The Call Finishes Before Work Using the Context Runs

A service might **never save context in a field** yet still accidentally capture it via a closure, task, or callback.

~~~java
// Risk: the lambda retains a reference to the current request's context.
executor.execute(() -> mailer.sendReceipt(
        request.actorId(), orderId));
~~~

If the executor runs the task after the request has ended, `request.actorId()` can throw because the context has expired. If expiration is unchecked, the task may rely on stale data. Having a thread pool does not automatically extend request scope.

A safer direction is to **convert the required data into an immutable message** before enqueuing, after completing validation and authorization:

~~~java
// Read data while the request is active.
String actorId = request.actorId();
String acceptedOrderId = validateOrderId(orderId);

// Task carries only data prepared for later work.
ReceiptJob job = new ReceiptJob(actorId, acceptedOrderId);
executor.execute(() -> mailer.sendReceipt(
        job.actorId(), job.orderId()));
~~~

The second snippet is a **sketch**: `ReceiptJob` is an immutable value object and `validateOrderId` is application logic to be defined per business domain. When dispatching work outside a request, also consider queue durability, retries, idempotency, freshness of user permissions, and user data protection requirements.

### Why `ThreadLocal` Does Not Automatically Solve the Problem

`ThreadLocal` binds data to a **thread**, not automatically to the concept of a request. In thread pools, threads are reused. Without `remove()` in a `finally` block, a previous request's data can linger when the thread serves the next request. When work moves to another thread, the original `ThreadLocal` does not follow onto the new thread by default either.

A system can implement request scope using specialized tooling, yet it must still manage **bind/unbind**, cleanup, and context propagation properly. Using `ThreadLocal` as a per-request mutable global merely hides dependencies and increases data-leak risk.

## 9. Captive Dependencies Can Hide Deep Inside Dependency Chains

It is not only direct `SingletonService → RequestContext` links that are dangerous. A long-lived object can hold an intermediate object, which in turn retains short-lived state.

~~~mermaid
flowchart LR
    Singleton["Application-scoped ReportService"]
    Adapter["ReportFormatter / helper"]
    Request["RequestLocale / RequestContext"]
    Singleton -->|"field"| Adapter
    Adapter -->|"field"| Request
~~~

This graph is still broken if `ReportFormatter` is built with one request's locale or user and then shared across other requests. Inspect **the entire reference path capable of retaining state**, not just the root's constructor parameter list.

Pay special attention to:

- **Caches and singleton maps:** storing objects containing per-request context, session, or sensitive data under a shared key.
- **Long-lived listeners/callbacks:** callbacks closing over the current context that are unregistered only when the application shuts down.
- **Async tasks and reactive pipelines:** lambdas or subscribers retaining references to objects from an ended scope.
- **Objects holding closeable resources:** request-scoped transactions or file streams stored inside a long-lived service.
- **Shared mutable fields:** fields such as `currentUserId` or `currentTenantId` overwritten on each request.

Conversely, an **immutable value** extracted and used under proper policy can have a different lifetime from the request object. Still, if that value is request-specific data (especially identity/tenant), placing it in a singleton field can still **pin one request to all requests**. Technical immutability does not automatically imply business appropriateness for sharing.

## 10. How to Analyze a Scope-Mismatched Object Graph

When reviewing code or debugging “request B saw A's data,” trace reference paths and lifetimes:

1. **Identify the source of state:** does the data originate from a specific request, transaction, or job?
2. **Identify where it is held:** singleton field, closure, cache, listener, future, or provider?
3. **Identify when it is fetched and when it is used:** only within the current call or after the request finishes?
4. **Identify which object owns the lifecycle:** who closes the context/transaction, unregisters listeners, or evicts cache entries?
5. **Check concurrency:** can two requests interleave reads and writes to the same field?
6. **Test multiple requests:** vary identity or tenant across requests and verify outputs do not mix.
7. **Choose a boundary-aligned fix:** pass parameters per call, build a per-request graph, use a properly scoped factory/provider, or create an immutable snapshot for async work.

Quick diagnostic table:

| Actual relationship | Assessment | Why |
| --- | --- | --- |
| App-scoped service holds thread-safe app-scoped repository | Usually reasonable | Repository lives long enough and supports the intended usage pattern |
| App-scoped service holds a real `RequestContext` field | Common mistake | Context expires before the service |
| App-scoped service receives context via parameter, synchronous use only | Usually reasonable | Does not retain context after the request ends |
| Request-scoped handler holds app-scoped client | Usually reasonable | Dependency outlives the consumer and can be shared |
| Singleton holds request-scoped proxy/provider with clear contract | Can be reasonable | Each resolution must occur within an active scope |
| Singleton holds a request-scoped object returned by a provider | Still wrong if stored long-term | A provider does not extend the validity of the returned instance |
| Async job holds a request context reference | Risky | Job may run after the request has ended |
| Async job holds a validated immutable command | Usually appropriate | Job data and lifecycle are modeled independently |

**The rule “a dependency's scope must be longer than or equal to its consumer's”** is a good practical rule when the consumer **holds the dependency directly for its entire lifetime**. Do not apply it mechanically to every method parameter, factory, or proxy: those relationships have their own **resolution timing and usage window**.

## 11. Right Scope Is Not Enough: Shutdown, Resources, and Thread Safety

Sharing one `OrderService` across requests can be reasonable when it holds no per-request state. Yet shared repositories/clients still need proper configuration and lifecycle management:

- The composition root creates application-lived resources and is responsible for closing them on shutdown.
- The request boundary creates and terminates each request's context/transaction, even when exceptions occur.
- At shutdown, stop accepting new work, await or cancel tasks per policy, and only then close resources that tasks still use.
- A service must not close a shared resource after every request if it only borrows it for use.
- If an app-scoped object has mutable state, design genuine thread safety; using `final` on the reference alone does not make internal data thread-safe.

In the demo, `RequestContext` uses a simple `closed` flag and `InMemoryOrderStore` uses `ArrayList`, illustrating **sequential** execution only. They make no concurrency guarantees. If parallel processing is added, evaluate reference publication, synchronized closing, transactions, and store concurrency.

Likewise, **a DI container does not automatically fix captive dependencies**. Depending on the framework, some scope mismatches are caught when building the graph, some use scoped proxies/providers, and some lead to runtime failures. Read the container's conventions and configure scopes explicitly instead of assuming adding annotations guarantees valid lifetimes.

## 12. Practice Exercises and Self-Evaluation Questions

**Exercise 1 — Fix a singleton holding request state.** Given a shared `AuditService` with a `private UserContext currentUser` field and a setter called before each request, rewrite the API to pass identity per call and prove it with a test of two requests, `alice` and `bob`.

**Exercise 2 — Scope across multiple layers.** App-scoped `ReportService` holds `ReportFormatter`; the formatter holds `RequestLocale`. Identify which edge breaks scope, propose two designs (e.g., passing locale in the method or creating the formatter per request), and compare when to use each.

**Exercise 3 — Captive dependency with a closeable resource.** An app-scoped repository saves a JDBC connection borrowed from a pool for one transaction. Explain why the next request may encounter a closed connection, and propose where to acquire and release the connection. Distinguish the lifecycle of the connection pool from that of a borrowed connection.

**Exercise 4 — Asynchronous work.** Request A enqueues a task to send a receipt and finishes before the task runs. Write a version storing `RequestContext` directly in the lambda to reproduce the failure; then replace it with an immutable `ReceiptJob` containing only the required data. Discuss what happens if the user's permissions change before the task executes.

**Exercise 5 — Testing with concurrent/multiple requests.** Design a test capable of catching a service storing `currentTenantId` in a shared field. Why does a sequential test with a single request usually miss the bug? Beyond testing, what is required to keep request state out of singletons?

To check yourself, answer three questions: **Which objects live for the whole application? Which data is valid only within a request? Does any field, cache, closure, or task retain short-lived data after the request ends?** Answering these clearly lets you apply constructor injection, the composition root, scope, and lifecycle consistently in plain Java before scaling to a DI container.

# Graphs by Application, Request, Task, and Session

## 1. What Is an Object Graph in Dependency Injection?

In **Dependency Injection (DI)**, an object receives its collaborators (dependencies) from the outside, typically through a constructor. When multiple objects are created and connected together, those reference relationships form an **object graph**.

An object graph consists of:

- **Nodes:** instances of services, adapters, repositories, contexts, factories, or other components.
- **Edges:** relationships where one object holds or uses another object.
- **Composition root:** the place where implementations are selected, instances are created, and dependencies are wired to form the appropriate graph.

For example, `OrderHandler` holds `OrderService`; `OrderService` holds `OrderRepository` and `NotificationSender`. The graph describes the **actual wired objects**, not merely inheritance diagrams or import relationships between classes. It can contain a node referenced simultaneously by several other nodes.

A real-world application rarely builds its **entire** graph once and keeps it unchanged forever. There are objects that live for the whole process, objects created per HTTP request, objects living across multiple requests in a session, and objects belonging only to a single job. This lesson focuses on the **wiring boundaries and lifecycles of those graphs**.

In our plain Java approach, we use **constructor injection** to make clear where dependencies are created and where they are used, before considering a DI container to manage complex scopes.

After this lesson, you will be able to:

1. Distinguish an application graph, request graph, task graph, and session graph.
2. Explain why a long-lived object should not directly hold a shorter-lived dependency.
3. Wire graphs manually in plain Java and test isolation across scopes.
4. Determine who manages initialization, expiration timing, and resource cleanup.
5. Recognize bugs such as request state leakage, unbounded session retention, or carrying a request context into a background job.

## 2. Four Common Graph Scopes

A **scope** is a rule determining which instances are shared, within what boundary, and when they end. The scope names below express **architectural intent**; plain Java does not create these scopes automatically, and DI containers may also name or support them differently.

| Graph type | When does it start? | Example objects | When does it end? |
| --- | --- | --- | --- |
| **Application graph** | When a process or application instance starts up. | Configuration, shared clients, connection pools, services holding no per-user state. | When the application instance stops and resources are closed. |
| **Request graph** | When handling a request begins, typically an HTTP request. | Request context, request handler, per-request transaction/unit-of-work. | When request processing finishes, including when ending with an error. |
| **Task graph** | When a job/task starts, such as processing a message or exporting a report. | Job context, task handler, the job's unit of work or transaction. | When the task succeeds, fails, or is canceled and cleanup has run. |
| **Session graph** | When a valid session is established. | Session state, per-session shopping cart, session data needed across multiple requests. | Upon logout, timeout, or session invalidation. |

**Boundaries to keep in mind:**

- *Application scope* does not mean a single singleton across an entire distributed system. Each JVM or application instance can have its own application graph.
- *Request scope* is not the same as *thread scope*. A request can switch threads during asynchronous processing; a thread can serve many requests sequentially.
- *Session scope* is not an extended request scope: a session typically serves **multiple requests**. Two requests in the same session must still have separate request contexts.
- *Task scope* does not necessarily sit inside a request. A job may run after the request has returned, or be triggered independently by a scheduler/message queue.

### 2.1. Application Graph

An application graph typically contains components wired at the **process composition root**. For instance, a shared configured HTTP client and an `OrderRepository` holding no request state can be supplied to multiple services.

The condition is that the implementation must be fit for sharing: if it holds mutable state or uses non-thread-safe resources, concurrency must be managed or it must not be shared that way.

### 2.2. Request Graph

Each HTTP request may need its own `RequestContext` (request ID, authenticated identity, correlation ID), handler, or transaction. This graph can **reference longer-lived dependencies** from the application graph.

When the request ends, no application singleton should continue holding the `RequestContext` just used, because that extends the lifetime of request data and risks mixing information across users.

### 2.3. Task Graph

A background task may have a `TaskContext` containing a job ID, retry policy, deadline, and its own resources. It often receives shared services from the application graph, but **should not rely on the current HTTP request** to stay alive.

For example, an "export report" request enqueues a job message and returns early. The worker processing the job minutes later must construct its own **task graph** from the passed payload and required credentials. It cannot assume the HTTP request's request context or transaction is still alive.

### 2.4. Session Graph

A login session can span multiple requests, so a `SessionState` may be reused across requests in that session. However, **session state must be bound to the right session**, expire on time, and be accessed safely if multiple requests arrive concurrently.

If the application scales horizontally across multiple JVMs, an in-memory session map in each instance does not automatically sync to other instances. When sessions must be shared across nodes, you must consider distributed storage, routing, serialization, and consistency guarantees as required.

## 3. Relationships Between Graphs: Partly Shared, Partly Isolated

Architecturally, picture an application graph providing a shared foundation. Whenever a request or job arrives, the system creates a new short-lived graph. Requests in the same session can reference the same session state.

```text
Application graph (lives for the process)
  +-- Shared EventSink
  +-- SessionRegistry
  |      +-- Session S1 (user A) ----+
  |      |                          |
  |      +-- Session S2 (user B) --+ |
  |                                 | |
  +-- Request graph R1 --------------+ |  (references S1)
  +-- Request graph R2 ----------------+  (references S1)
  +-- Request graph R3 ---------- S2      (references S2)
  |
  +-- Task graph T1
  +-- Task graph T2
```

This is a **diagram of ownership and reference relationships**, not a requirement that every implementation have an identical object tree. Part of a graph can be created through factories; a shared dependency can appear in multiple branches.

### 3.1. Rule on Reference Lifetimes

If an object **directly holds** a dependency for its own lifetime, that dependency must remain valid throughout the time the owning object may use it.

Typically safe relationships when contracts are respected:

- A request handler holds a shared application-scoped service.
- A request handler holds the current request's own context.
- A request handler references the matching session state.
- Session state holds session data and may reference appropriate shared services.
- A task handler holds its own task context and references shared services.

Error-prone relationships:

- An application singleton holds **one concrete `RequestContext`** captured from the first request.
- A session-scoped component holds a dependency valid only for a single request.
- A background job directly retains a request object, transaction, or security context that expires once the HTTP response finishes.

**Pragmatic rule:** a long-lived object should not directly *capture* an instance with a shorter-lived scope. If it needs to act within a shorter scope, pass **the required data as a parameter**, use a factory that creates objects in the new scope, or use a provider aware of the active scope; do not store the short-lived instance permanently.

This rule is about **reference lifetimes**, not a ban on a shared service executing per-request logic. A shared service can still process request data when that data is passed as a **method argument**, and the service does not retain it after processing.

### 3.2. Scope Does Not Replace Concurrency Safety

An application-scoped object can be invoked by multiple threads simultaneously. A session can have two concurrent requests. Even when scopes are configured properly, an implementation with mutable state must still use synchronization, immutable data, or appropriate concurrency controls.

For example, incrementing a visit counter in a session should use an atomic increment if multiple requests can act concurrently. Plain `int visits++` does not become safe merely because the object resides in session scope.

## 4. Plain Java: Wiring Application, Session, Request, and Task Graphs

The following example **manually wires objects in Java** to make the boundaries explicit. It has a shared event sink, a registry managing active sessions, a dedicated handler/context per request, and a dedicated worker/context per task.

Save all code to `ObjectGraphScopesDemo.java`:

```java
import java.util.Objects;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.atomic.AtomicInteger;

// Shared contract for illustrative event recording.
interface EventSink {
    void write(String event);
}

// Shared adapter in the application graph: prints to console.
final class ConsoleEventSink implements EventSink {
    @Override
    public void write(String event) {
        System.out.println(event);
    }
}

// Session graph: lives across multiple requests in the same session.
final class SessionState {
    final String sessionId;
    final String userId;
    private final AtomicInteger visits = new AtomicInteger();

    SessionState(String sessionId, String userId) {
        this.sessionId = Objects.requireNonNull(sessionId, "sessionId");
        this.userId = Objects.requireNonNull(userId, "userId");
    }

    int registerVisit() {
        return visits.incrementAndGet();
    }
}

// Request graph: each request creates its own context.
final class RequestContext {
    final String requestId;
    final SessionState session;

    RequestContext(String requestId, SessionState session) {
        this.requestId = Objects.requireNonNull(requestId, "requestId");
        this.session = Objects.requireNonNull(session, "session");
    }
}

final class RequestHandler {
    private final RequestContext context;
    private final EventSink sink;

    RequestHandler(RequestContext context, EventSink sink) {
        this.context = Objects.requireNonNull(context, "context");
        this.sink = Objects.requireNonNull(sink, "sink");
    }

    void handle() {
        int visit = context.session.registerVisit();
        sink.write("request=" + context.requestId
                + ",session=" + context.session.sessionId
                + ",user=" + context.session.userId
                + ",visit=" + visit);
    }
}

// Task graph: created independently of requests and sessions.
final class TaskContext {
    final String taskId;

    TaskContext(String taskId) {
        this.taskId = Objects.requireNonNull(taskId, "taskId");
    }
}

final class ExportTask {
    private final TaskContext context;
    private final EventSink sink;

    ExportTask(TaskContext context, EventSink sink) {
        this.context = Objects.requireNonNull(context, "context");
        this.sink = Objects.requireNonNull(sink, "sink");
    }

    void run() {
        sink.write("task=" + context.taskId + ",export=done");
    }
}

// Application graph: decides how to create short-lived graphs.
final class ApplicationGraph {
    private final EventSink sink;
    private final ConcurrentMap<String, SessionState> sessions =
            new ConcurrentHashMap<>();

    ApplicationGraph(EventSink sink) {
        this.sink = Objects.requireNonNull(sink, "sink");
    }

    SessionState openSession(String sessionId, String userId) {
        Objects.requireNonNull(sessionId, "sessionId");
        Objects.requireNonNull(userId, "userId");

        SessionState session = sessions.computeIfAbsent(
                sessionId, id -> new SessionState(id, userId));
        if (!session.userId.equals(userId)) {
            throw new IllegalArgumentException(
                    "SessionId is already bound to another user");
        }
        return session;
    }

    RequestHandler forRequest(String requestId, SessionState session) {
        // Create a new graph each time; do not store RequestContext in an app field.
        RequestContext context = new RequestContext(requestId, session);
        return new RequestHandler(context, sink);
    }

    ExportTask forTask(String taskId) {
        // Create a new graph per task without carrying a request context.
        return new ExportTask(new TaskContext(taskId), sink);
    }

    void expireSession(String sessionId) {
        sessions.remove(sessionId);
    }
}

public class ObjectGraphScopesDemo {
    public static void main(String[] args) {
        // Composition root of the demo program.
        EventSink sharedSink = new ConsoleEventSink();
        ApplicationGraph app = new ApplicationGraph(sharedSink);

        SessionState userA = app.openSession("S1", "an");
        SessionState userB = app.openSession("S2", "binh");

        // R1 and R2 have distinct graphs but reference the same session S1.
        app.forRequest("R1", userA).handle();
        app.forRequest("R2", userA).handle();
        // R3 has its own session state.
        app.forRequest("R3", userB).handle();

        // Tasks have independent contexts and share EventSink.
        app.forTask("T1").run();
        app.forTask("T2").run();

        // When sessions expire, the registry drops its managed reference.
        app.expireSession("S1");
        app.expireSession("S2");
    }
}
```

Compile and run on the JDK:

```bash
javac ObjectGraphScopesDemo.java
java ObjectGraphScopesDemo
```

Expected output when run sequentially:

```text
request=R1,session=S1,user=an,visit=1
request=R2,session=S1,user=an,visit=2
request=R3,session=S2,user=binh,visit=1
task=T1,export=done
task=T2,export=done
```

### 4.1. Where Are the Composition Root and Subgraphs?

- `ObjectGraphScopesDemo.main` is the **initial composition root**: it selects `ConsoleEventSink` and creates `ApplicationGraph`.
- `ApplicationGraph` is a **factory/registry inside the wiring boundary**, responsible for creating graphs per event or session: `openSession`, `forRequest`, `forTask`. This is wiring logic, not actual order confirmation or report export business logic.
- Each `forRequest` call creates a new `RequestContext` and `RequestHandler`; requests are not retained inside `ApplicationGraph`.
- `openSession("S1", "an")` returns the same `SessionState` when the session ID already exists; `S2` receives a different state. `SessionState` is an instance living in the session graph.
- `forTask` creates a new `TaskContext` and `ExportTask`; the job uses neither `RequestContext` nor `SessionState`.
- Both handlers and tasks receive the shared `EventSink` via constructor. This is **constructor injection**, even though the graphs have different lifetimes.

The example uses `ConcurrentHashMap` and `AtomicInteger` to express intent for multi-threaded use. They only protect **the specific operations** on the map and counter. That alone does not make all session handling, authentication, or transactions safe under concurrent requests.

**Limitations of the example:** `openSession` accepts a username directly to keep the DI focus simple. A real application must authenticate users and sessions through a trusted mechanism before creating or retrieving session state. The registry in the example lives only in one process's memory and has no automatic timeout or distributed storage.

### 4.2. Why Must a Per-Request Graph Be Created Fresh?

Two requests in the same session can have different request IDs, deadlines, transactions, and processing state. If you accidentally keep a shared `RequestHandler` and overwrite its context field before each request, two concurrent requests can read each other's data by mistake.

Creating a new `RequestHandler` per request keeps reference boundaries clean. However, handlers that **hold no request state** can be safely shared; in that case, the request context should be passed as a method parameter rather than stored in a field. The decision depends on behavior and concurrency, not class names alone.

### 4.3. Does Session Expiration Make All References Disappear Immediately?

No. `expireSession("S1")` only **removes the registry's reference**. If an in-flight request still holds `SessionState` S1, that object stays alive until no relevant references remain and the garbage collector reclaims it when appropriate.

A real system may need an invalidation flag and checks at usage time to block operations after logout/timeout. **Removing from a map does not automatically abort an in-flight request**, nor does it reclaim every resource the session created.

## 5. Testing Sharing and Isolation Across Scopes

Create `ObjectGraphScopesTest.java` in the same directory as the demo file. We replace the real sink with an in-memory recording fake, then verify the identity and data of each graph.

```java
import java.util.ArrayList;
import java.util.List;

final class RecordingEventSink implements EventSink {
    final List<String> events = new ArrayList<>();

    @Override
    public void write(String event) {
        events.add(event);
    }
}

public class ObjectGraphScopesTest {
    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        RecordingEventSink fake = new RecordingEventSink();
        ApplicationGraph app = new ApplicationGraph(fake);

        SessionState a = app.openSession("S1", "an");
        SessionState sameA = app.openSession("S1", "an");
        SessionState b = app.openSession("S2", "binh");

        check(a == sameA, "Same session must reuse SessionState");
        check(a != b, "Two sessions must not share state");

        RequestHandler r1 = app.forRequest("R1", a);
        RequestHandler r2 = app.forRequest("R2", a);
        check(r1 != r2, "Each request needs its own handler in this example");

        r1.handle();
        r2.handle();
        app.forRequest("R3", b).handle();

        ExportTask t1 = app.forTask("T1");
        ExportTask t2 = app.forTask("T2");
        check(t1 != t2, "Two tasks must have separate instances");

        t1.run();
        t2.run();

        check(fake.events.size() == 5, "Wrong event count");
        check(fake.events.get(0).equals(
                "request=R1,session=S1,user=an,visit=1"), "Wrong R1");
        check(fake.events.get(1).equals(
                "request=R2,session=S1,user=an,visit=2"), "Wrong R2");
        check(fake.events.get(2).equals(
                "request=R3,session=S2,user=binh,visit=1"), "Wrong R3");
        check(fake.events.get(3).equals(
                "task=T1,export=done"), "Wrong T1");
        check(fake.events.get(4).equals(
                "task=T2,export=done"), "Wrong T2");

        app.expireSession("S1");
        SessionState restarted = app.openSession("S1", "an");
        check(restarted != a, "Recreated session must have fresh state");

        System.out.println("PASS");
    }
}
```

Run:

```bash
javac ObjectGraphScopesDemo.java ObjectGraphScopesTest.java
java ObjectGraphScopesTest
```

Expected output: `PASS`.

The test verifies **scope identity according to the example's rules**: the same session reuses the same state until expiration, new requests and tasks get new instances, and different sessions do not share counters. This is a sequential unit test. It **does not verify** correctness under multithreading, real timeouts, cross-process session distribution, or database transactions. Those properties require appropriate integration and concurrency testing in real deployments.

## 6. How Scope Bugs Appear in Applications

### 6.1. Singleton Holding the Request Context from the First Call

```java
// Anti-pattern: shared service holding one request's state.
final class UnsafeSharedService {
    private final RequestContext firstRequest;

    UnsafeSharedService(RequestContext firstRequest) {
        this.firstRequest = firstRequest;
    }

    String currentRequestId() {
        return firstRequest.requestId;
    }
}
```

If `UnsafeSharedService` lives for the entire application, all subsequent requests risk seeing the ID of the first request. The usually simple alternative is to pass the **current execution's** `requestId`/context as a parameter:

```java
final class SharedService {
    String currentRequestId(RequestContext request) {
        return request.requestId;
    }
}
```

`SharedService` itself holds no per-request state. When a request-scoped collaborator is needed, create it at the **request composition boundary** or via a properly scoped factory.

### 6.2. Session Graph Holding Short-Lived Resources

Suppose a session keeps an open `Connection` or transaction to reuse across multiple requests. The transaction may time out, the resource is held too long, and concurrent requests may contend over the connection. Usually you should keep **necessary session data** in the session, while creating transactions or units-of-work per request/task.

Similarly, never put a `RequestContext` into the session just because you want to read a request ID in a later request.

### 6.3. Async Task Retaining a Request or Session Object

```java
// Anti-pattern illustration (not standalone runnable):
queue.submit(() -> exportReport(requestContext));
```

If `exportReport` runs after the request has finished, `requestContext` may no longer be valid; it also retains references to potentially sensitive data longer than necessary. Instead, define the minimal payload the job needs, such as `reportId`, verified identifiers, or an allowed data snapshot, and **create a dedicated `TaskContext` in the worker**.

If the job must use user permissions, explicitly design re-authentication, delegation expiration, and policy when the session has expired; do not assume `ThreadLocal` or an in-memory session object will still be around.

### 6.4. Confusing Scope with ThreadLocal

`ThreadLocal` binds data to a thread, not to a business HTTP request. With thread pools, forgetting to clean up can leak the previous request's data into the next request; with async processing that switches threads, the context can get lost. Framework-provided request scopes still need to be used and configured according to the framework's lifecycle.

### 6.5. Unbounded or Uncleaned Session Registry

Keeping every session in a `Map` without timeout/logout/eviction causes memory to grow with the number of sessions. Section 4 only had `expireSession` to illustrate removing from the registry. Production requires real management mechanisms: TTL, invalidation, session count monitoring, consistency when scaling, and cleanup of session-owned resources.

### 6.6. Creating Expensive Clients and Pools for Every Request

Not every dependency should be request-scoped. Creating a new HTTP client, connection pool, or expensive executor on every request wastes resources. Components designed for sharing can belong to the application graph, whereas individual connections or transactions can have shorter lifetimes per the library's contract.

## 7. Scope Differs from Creation Timing and Resource Ownership

Separate three questions:

1. **Scope:** across which usages does the system return **the same instance**?
2. **Creation timing:** is the instance created at startup, on first use, at request start, or at task start?
3. **Ownership/lifecycle:** who is responsible for releasing and destroying the resource when the scope ends?

For example, an application-scoped adapter may be created *lazily* on first use, yet shared thereafter. A request-scoped handler may be created eagerly when the request begins or when a specific use case needs it. These two choices differ in creation timing while keeping the same scope policy.

| Resource type | Scope typically considered | What to check |
| --- | --- | --- |
| Immutable configuration, clock, or stateless service | Application | Is it safe to share and free of request data? |
| Reusable connection pool / HTTP client | Application | What are the library's concurrency and shutdown policies? |
| HTTP request context, per-request transaction | Request | Does cleanup run even on exception/cancellation? |
| Session state needed across requests | Session | Are there bounds, timeouts, concurrency policies, and appropriate storage? |
| Job context, transaction, temporary files | Task | Are retry/cancel/cleanup handled without depending on the originating request? |

**DI does not automatically manage resource lifecycles just by passing constructor arguments.** In plain Java, the composition boundary must handle appropriate cleanup, such as using `try-with-resources` for `AutoCloseable`:

```java
// Pseudocode: UnitOfWork must implement AutoCloseable.
void runTask(TaskInput input, UnitOfWorkFactory factory) {
    try (UnitOfWork work = factory.open()) {
        work.process(input);
        work.commit();
    }
}
```

Here, a task opens a new unit-of-work and closes it at the end of the scope. If `process` fails, `close` is still called; rollback/commit must follow the `UnitOfWork` contract. `try-with-resources` does not automatically turn every resource or database operation into a proper transaction.

## 8. Creating Graphs with Factories, Providers, or a DI Container

In plain Java, `ApplicationGraph.forRequest(...)` and `forTask(...)` in the example are explicit **factory methods**. They create short-lived graphs when corresponding events occur. This approach suffices for many small applications and keeps scope origins visible.

In larger systems, a DI container may provide application/singleton scope, request scope, and other framework-specific scopes. Some containers lack built-in session or task scopes; consult the documentation and register custom scopes if genuinely needed.

**Important distinctions:**

- Injecting **one fixed request-scoped instance** into an application singleton causes a lifecycle mismatch.
- Injecting a **factory/provider** into the singleton, then invoking the provider **within the valid scope of the current request**, can be a viable solution. The provider must know how to resolve the active scope, and calling it outside a valid scope can throw an error.
- Using a global container and calling `get(...)` from every business class is a form of **Service Locator**: dependencies become hidden and hard to test. Keep wiring at the composition root or proper factory boundaries.

A new instance on every provider call is not necessarily request scope: if a dependency must be **shared within the same request**, the provider/container must maintain identity per request. The difference between *prototype/transient* and *request-scoped* directly affects per-request transactions, contexts, and caches.

## 9. Designing Graphs for a Real-World Use Case

Suppose an API accepts order requests, has a background email worker, and maintains a per-session shopping cart:

1. **Application graph:** create the HTTP client, database pool, repository adapters, sender adapter, and appropriate shared services. Define how clients/pools are closed when the application stops.
2. **Session graph:** store the shopping cart under the authenticated session identifier; do not hold database transactions or request contexts. Set timeouts, invalidation, and handling for concurrent requests.
3. **Request graph:** each HTTP request gets a request ID, authenticated user details, and a transaction or unit of work if needed. Controllers/handlers use shared services and read/write the cart via the proper session.
4. **Task graph:** when an email is queued, write a minimal payload such as `orderId`; the worker constructs the job's context and dependencies when consuming the message. Retries, cancellation, and cleanup do not depend on the originating request.
5. **Testing:** confirm the right instances are shared, the right instances are isolated, scope violations are caught, timeouts/cleanup work, and real execution flows do not leak data across users.

Before connecting a dependency into a graph, ask yourself: **"If this instance continues to be used after the scope that created it ends, what happens?"** If the answer is "reads stale state," "hits a closed resource," "keeps a session alive indefinitely," or "uses an invalid identity," that reference relationship needs to be redesigned.

## 10. Practice Exercises and Reference Notes

**Scenario:** an application has `CatalogService`, `ShoppingCart`, `CheckoutHandler`, `EmailJob`, and `DatabaseConnectionPool`. A user can send two concurrent requests, log out mid-flow, and place orders processed via a queue.

Complete the following tasks:

1. Draw graphs for application, request, session, and task scopes. Place each component in a reasonable scope and state assumptions about state/concurrency.
2. Explain why `CheckoutHandler` usually should not be stored permanently with a single `RequestContext` inside an application singleton.
3. Assuming `ShoppingCart` is mutable session state, describe how two concurrent requests in the same session can update the cart without losing data.
4. Propose a payload for `EmailJob` so the worker can run after both the original request and session have ended.
5. Write a plain Java factory that builds a `CheckoutHandler` for each request from shared services and a new request context.
6. Define tests confirming two different requests do not share context, two requests in the same session use the right cart state, and two different sessions do not mix data.
7. Explain how resources are cleaned up when a request fails, a task is canceled, a session expires, and the application shuts down.

**Reference notes:** a connection pool designed for reuse usually belongs in application scope; request context and per-request stateful handlers belong in the request graph; a session-scoped cart needs appropriate storage, synchronization, and timeout; `EmailJob` owns its own task context and loads data from storage by ID rather than retaining a request object. Correct scoping alone does not guarantee concurrency safety, idempotency, or data consistency—those properties require separate design and testing.

**Takeaway:** Object graphs evolve with application, request, task, and session lifecycles. The composition root and factory/scope boundaries create the right dependencies at the right time; constructor injection makes usage relationships explicit. Pay attention to identity, references from long-lived objects to short-lived objects, concurrency, and resource ownership before automating wiring with a DI container.

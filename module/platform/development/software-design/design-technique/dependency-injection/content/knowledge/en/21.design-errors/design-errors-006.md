# Long-lived objects holding short-lived request state

**Dependency Injection (DI)** lets a service receive collaborators from the outside via its constructor instead of creating or looking them up itself. Yet a dependency graph can be wired validly by **type** while still wrong by **lifetime**: an object that lives for the entire application holds a reference to state valid only for a single request.

For example, `BookingService` is created once at application startup. If it holds a `currentUser` field or a `RequestSession` from the first request, subsequent requests can end up using the wrong identity, stale data, or an already-closed resource. Under concurrent requests, they can even overwrite each other's state. This bug is commonly called a **captive dependency** when a longer-lived component captures a shorter-lived dependency.

This lesson belongs to the **Design Errors** chapter under **Dependency Injection and Inversion of Control (IoC)**. We will recognize lifetime mismatches, analyze root causes, fix them by passing per-call data or using proper scopes, practice constructor injection and a composition root in plain Java, and examine limitations when moving to a DI container or asynchronous processing.

## 1. A dependency edge can be valid by type yet wrong by lifetime

Suppose there are three components:

- `BookingService`: handles booking creation business logic, reused across the entire run.
- `BookingRepository`: stores bookings, shareable if its implementation supports concurrency.
- `RequestContext`: holds the request ID and actor ID for **one** specific request.

Two wiring styles look similar yet carry very different meanings:

```java
// Wrong when a shared service holds one request's context:
BookingService service = new BookingService(repository, requestContext);

// Right when the service receives stable dependencies and per-call context:
BookingService service = new BookingService(repository, auditSink, clock);
service.create(requestContext, "BK-001");
```

These lines are **sketches of two API options**, not two calls compiling against the same class; Section 5 defines the class for the right approach.

The issue is not whether `RequestContext` has fields or is `final`. The issue is that **the semantics of the data belong to a single request**, while the service can be used across many requests.

```mermaid
flowchart TD
    subgraph Wrong["Wrong: long-lived service holds short-lived context"]
        App["Application scope"]
        Shared["Shared BookingService"]
        First["RequestContext of A"]
        Next["Request B"]
        App --> Shared
        Shared -->|"held in field"| First
        Next -->|"calls shared service"| Shared
    end
```

Request A finishing does not mean `RequestContext A` vanishes on its own. As long as the service holds a reference, the object remains retained in memory. If the context owns an expired session, transaction, or handle, that reference also becomes **an invalid resource to use**.

## 2. Scope, state, and ownership are not the same thing

| Concept | Question to answer | Example |
| --- | --- | --- |
| **Scope** | Who receives the same instance? | Entire app shares one `BookingService`; each request has its own context |
| **Lifetime** | From when to when is an instance or resource valid? | `RequestSession` is valid only until the request ends |
| **State ownership** | Does data belong to the app, user, tenant, or a single request? | Request A's `actorId` is not a property of a singleton service |
| **Resource ownership** | Who creates, borrows, and closes resources? | Request borrows a connection; pool closes on application shutdown |
| **Concurrency** | Can multiple threads use the instance simultaneously? | Two requests call a singleton service concurrently |

Not every long-lived object must be stateless. An application cache, immutable registry, or connection pool can be shared if proper synchronization and access rules exist. Conversely, **request data remains request data even when the object holding it is immutable**.

A quick check:

> If an object still exists after a request ends, does it have a legitimate reason to keep holding a reference to that request's objects?

If the answer is "no" or "only because the code was easier to write," revisit where references are passed, stored, and released.

## 3. Two classic bugs

### 3.1. A `currentRequest` field overwritten across requests

```java
// Illustrative anti-pattern; business types appear in Section 5's example.
final class UnsafeBookingService {
    private final BookingRepository repository;
    private RequestContext currentRequest;

    UnsafeBookingService(BookingRepository repository) {
        this.repository = repository;
    }

    void setRequest(RequestContext request) {
        this.currentRequest = request;
    }

    Booking create(String id) {
        Booking booking = new Booking(
            id, currentRequest.actorId(), java.time.Instant.now());
        repository.save(booking);
        return booking;
    }
}
```

Suppose two requests hit the same service:

```text
Request A: setRequest(req-A, alice)
Request B: setRequest(req-B, bob)
Request A: create("BK-A")
            -> may record owner = bob, not alice
```

Adding `synchronized` or marking the field `volatile` **does not fix data ownership semantics**. `volatile` only governs field visibility under the Java Memory Model; it does not turn one shared field into a distinct per-request value. Locking can prevent some interleavings when used properly, yet using a singleton to hold `currentRequest` still couples the API to call ordering and remains error-prone.

### 3.2. Service holding an expired request-scoped dependency

Consider a `RequestSession` valid only while handling a request:

```java
// Illustrates lifecycle risk, not a class in Section 5's runnable program.
final class UnsafeReportService {
    private final RequestSession session;

    UnsafeReportService(RequestSession session) {
        this.session = session;
    }

    Report load() {
        return session.queryReport();
    }
}
```

If `UnsafeReportService` lives for the entire application while `session` closes after the first request, subsequent calls can fail with *session closed* errors or use the wrong request context. Even if `session` is a `final` field, Java still allows holding a reference to an expired object; `final` does not manage lifecycles.

Real symptoms include **acting as the wrong user**, cross-tenant/cross-request data mixing, use-after-close resource errors, and retaining memory longer than intended. If the context contains sensitive data, retaining it can also create privacy risks.

## 4. Fix rule: inject what is stable, pass what belongs to the request

A safe design usually has two clear boundaries:

1. **Service constructor:** receives repositories, clients, clocks, policies, or collaborators with **appropriate lifetimes and shareability**.
2. **Business method:** receives request ID, actor ID, request payload, and context belonging solely to **the current call**.

```mermaid
flowchart TB
    subgraph App["Application scope"]
        Root["Composition root"]
        Repository["BookingRepository"]
        Audit["AuditSink"]
        Clock["Clock"]
        Service["BookingService"]
        Endpoint["BookingEndpoint"]
        Root --> Repository
        Root --> Audit
        Root --> Clock
        Repository --> Service
        Audit --> Service
        Clock --> Service
        Service --> Endpoint
    end
    subgraph ReqA["Request A"]
        ContextA["RequestContext A"]
    end
    subgraph ReqB["Request B"]
        ContextB["RequestContext B"]
    end
    ContextA -->|"create(...) parameter"| Service
    ContextB -->|"create(...) parameter"| Service
```

`RequestContext` does not live inside a field of `BookingService`. The service can handle parallel requests **if its shared collaborators support concurrency** and the service itself holds no mutable per-request state.

This is not a rule that "every service must be a singleton." If a service genuinely carries per-request state, instantiating that service per request is also valid. What must be ensured is that **no longer-lived object mistakenly captures a request-scoped instance**.

## 5. Runnable plain Java example

Let us build an application processing two booking creation requests. `BookingService` shares a repository, audit sink, and clock; each call creates a fresh `RequestContext`. There is no DI container: `main(...)` acts as the **composition root**, making creation and wiring rules explicit.

Create file `RequestScopeLeakDemo.java`:

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;
import java.util.concurrent.ConcurrentHashMap;

final class RequestContext {
    private final String requestId;
    private final String actorId;

    RequestContext(String requestId, String actorId) {
        this.requestId = requireText(requestId, "requestId");
        this.actorId = requireText(actorId, "actorId");
    }

    String requestId() {
        return requestId;
    }

    String actorId() {
        return actorId;
    }

    private static String requireText(String text, String field) {
        if (text == null || text.trim().isEmpty()) {
            throw new IllegalArgumentException(field + " khong duoc rong");
        }
        return text.trim();
    }
}

final class Booking {
    private final String id;
    private final String ownerId;
    private final Instant createdAt;

    Booking(String id, String ownerId, Instant createdAt) {
        if (id == null || !id.matches("[A-Za-z0-9-]+")) {
            throw new IllegalArgumentException("bookingId khong hop le");
        }
        this.id = id;
        this.ownerId = Objects.requireNonNull(ownerId, "ownerId");
        this.createdAt = Objects.requireNonNull(createdAt, "createdAt");
    }

    String id() {
        return id;
    }

    String ownerId() {
        return ownerId;
    }

    Instant createdAt() {
        return createdAt;
    }
}

interface BookingRepository {
    void save(Booking booking);
    Booking find(String bookingId);
}

final class InMemoryBookingRepository implements BookingRepository {
    private final ConcurrentHashMap<String, Booking> bookings =
        new ConcurrentHashMap<>();

    @Override
    public void save(Booking booking) {
        Objects.requireNonNull(booking, "booking");
        if (bookings.putIfAbsent(booking.id(), booking) != null) {
            throw new IllegalStateException("Booking da ton tai");
        }
    }

    @Override
    public Booking find(String bookingId) {
        return bookings.get(bookingId);
    }
}

interface AuditSink {
    void recorded(RequestContext context, Booking booking);
}

final class ConsoleAuditSink implements AuditSink {
    @Override
    public void recorded(RequestContext context, Booking booking) {
        System.out.println("AUDIT request=" + context.requestId()
            + " actor=" + context.actorId()
            + " booking=" + booking.id());
    }
}

final class BookingService {
    private final BookingRepository repository;
    private final AuditSink audit;
    private final Clock clock;

    BookingService(BookingRepository repository, AuditSink audit, Clock clock) {
        this.repository = Objects.requireNonNull(repository, "repository");
        this.audit = Objects.requireNonNull(audit, "audit");
        this.clock = Objects.requireNonNull(clock, "clock");
    }

    Booking create(RequestContext context, String bookingId) {
        Objects.requireNonNull(context, "context");
        Booking booking = new Booking(
            bookingId, context.actorId(), clock.instant());
        repository.save(booking);
        audit.recorded(context, booking);
        return booking;
    }
}

final class BookingEndpoint {
    private final BookingService service;

    BookingEndpoint(BookingService service) {
        this.service = Objects.requireNonNull(service, "service");
    }

    Booking handleCreate(String requestId, String actorId, String bookingId) {
        // New context per request; not stored in endpoint or service fields.
        RequestContext context = new RequestContext(requestId, actorId);
        return service.create(context, bookingId);
    }
}

public class RequestScopeLeakDemo {
    public static void main(String[] args) {
        // Composition root: shared dependencies are created once.
        BookingRepository repository = new InMemoryBookingRepository();
        AuditSink audit = new ConsoleAuditSink();
        Clock clock = Clock.systemUTC();
        BookingService service = new BookingService(repository, audit, clock);
        BookingEndpoint endpoint = new BookingEndpoint(service);

        Booking first = endpoint.handleCreate("req-A", "alice", "BK-A");
        Booking second = endpoint.handleCreate("req-B", "bob", "BK-B");

        System.out.println("CREATED " + first.id()
            + " owner=" + first.ownerId());
        System.out.println("CREATED " + second.id()
            + " owner=" + second.ownerId());
    }
}
```

Compile and run with JDK 8 or later:

```bash
javac RequestScopeLeakDemo.java
java RequestScopeLeakDemo
```

Expected output:

```text
AUDIT request=req-A actor=alice booking=BK-A
AUDIT request=req-B actor=bob booking=BK-B
CREATED BK-A owner=alice
CREATED BK-B owner=bob
```

`BookingService` is created **once**. Even so, request A's data does not become a property of the service. Request B passes its own `RequestContext`, so it does not depend on A having called the service beforehand.

`ConcurrentHashMap` and `putIfAbsent` are used to illustrate a repository capable of receiving individual concurrent saves. That **does not automatically guarantee** multi-step business workflows are atomic or consistent. The tests in the next section verify only the specific behaviors listed and do not replace full concurrency/integration testing of an application.

## 6. Cross-request and parallel testing

Bugs that hold request state often surface only when **at least two** requests run or when execution schedules vary. Therefore, a test that creates only a single booking can miss the bug.

We will verify:

1. Two sequential requests go through **the same service** while keeping the right `ownerId` and request ID.
2. Two independent fixtures do not accidentally share repository/audit state.
3. Two parallel requests do not record the wrong identity in bookings or audits.
4. Invalid request data is rejected before saving.

Create file `RequestScopeLeakDemoTest.java` in the same directory:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public class RequestScopeLeakDemoTest {
    static final class RecordingAuditSink implements AuditSink {
        final List<String> events = new CopyOnWriteArrayList<>();

        @Override
        public void recorded(RequestContext context, Booking booking) {
            events.add(context.requestId() + ":" + context.actorId()
                + ":" + booking.id());
        }
    }

    static final class Fixture {
        final InMemoryBookingRepository repository =
            new InMemoryBookingRepository();
        final RecordingAuditSink audit = new RecordingAuditSink();
        final Clock clock = Clock.fixed(
            Instant.parse("2026-01-01T00:00:00Z"), ZoneOffset.UTC);
        final BookingService service =
            new BookingService(repository, audit, clock);
        final BookingEndpoint endpoint = new BookingEndpoint(service);
    }

    public static void main(String[] args) throws Exception {
        testSequentialRequestsStaySeparate();
        testFixturesDoNotShareState();
        testParallelRequestsStaySeparate();
        testInvalidRequestIsRejected();
        System.out.println("RequestScopeLeakDemoTest PASSED");
    }

    static void testSequentialRequestsStaySeparate() {
        Fixture f = new Fixture();
        Booking first = f.endpoint.handleCreate("r-A", "alice", "BK-A");
        Booking second = f.endpoint.handleCreate("r-B", "bob", "BK-B");

        check("alice".equals(first.ownerId()), "Owner cua A bi sai");
        check("bob".equals(second.ownerId()), "Owner cua B bi sai");
        check(f.repository.find("BK-A") == first, "Kho luu A sai");
        check(f.repository.find("BK-B") == second, "Kho luu B sai");
        check(f.audit.events.contains("r-A:alice:BK-A"), "Audit A sai");
        check(f.audit.events.contains("r-B:bob:BK-B"), "Audit B sai");
        check(f.audit.events.size() == 2, "Phai co hai su kien");
    }

    static void testFixturesDoNotShareState() {
        Fixture a = new Fixture();
        Fixture b = new Fixture();

        a.endpoint.handleCreate("r-1", "alice", "BK-SAME");
        check(b.repository.find("BK-SAME") == null,
            "Fixture B khong duoc thay booking cua A");
        check(b.audit.events.isEmpty(),
            "Fixture B khong duoc nhan audit cua A");

        b.endpoint.handleCreate("r-2", "bob", "BK-SAME");
        check("alice".equals(a.repository.find("BK-SAME").ownerId()),
            "Du lieu A bi ghi de");
        check("bob".equals(b.repository.find("BK-SAME").ownerId()),
            "Du lieu B khong doc lap");
    }

    static void testParallelRequestsStaySeparate() throws Exception {
        Fixture f = new Fixture();
        ExecutorService executor = Executors.newFixedThreadPool(2);
        CountDownLatch start = new CountDownLatch(1);
        try {
            Future<Booking> futureA = executor.submit(() -> {
                start.await();
                return f.endpoint.handleCreate("r-A", "alice", "BK-P1");
            });
            Future<Booking> futureB = executor.submit(() -> {
                start.await();
                return f.endpoint.handleCreate("r-B", "bob", "BK-P2");
            });
            start.countDown();

            Booking a = futureA.get(5, TimeUnit.SECONDS);
            Booking b = futureB.get(5, TimeUnit.SECONDS);
            check("alice".equals(a.ownerId()), "Sai actor o request A");
            check("bob".equals(b.ownerId()), "Sai actor o request B");
            check(f.audit.events.contains("r-A:alice:BK-P1"), "Audit A sai");
            check(f.audit.events.contains("r-B:bob:BK-P2"), "Audit B sai");
            check(f.audit.events.size() == 2, "Sai so luong audit");
        } finally {
            executor.shutdownNow(); // Test owns the pool, so it must clean up.
        }
    }

    static void testInvalidRequestIsRejected() {
        Fixture f = new Fixture();
        boolean rejected = false;
        try {
            f.endpoint.handleCreate("r-empty", " ", "BK-INVALID");
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }
        check(rejected, "Actor ID rong phai bi tu choi");
        check(f.repository.find("BK-INVALID") == null,
            "Khong duoc luu booking khong hop le");
        check(f.audit.events.isEmpty(),
            "Khong duoc audit booking khong hop le");
    }

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
```

Compile and run:

```bash
javac RequestScopeLeakDemo.java RequestScopeLeakDemoTest.java
java RequestScopeLeakDemoTest
```

Expected output:

```text
RequestScopeLeakDemoTest PASSED
```

`Fixture` creates a fresh repository, audit, and service for each test, so it retains no data from earlier tests. `Clock.fixed(...)` removes dependence on wall-clock time. `RecordingAuditSink` stores events in a `CopyOnWriteArrayList`, fitting the small write volume of this test; the parallel test **makes no assumption about the order** of the two events.

A parallel test is not absolute proof that all future behavior will be thread-safe. It tests the specific contention being designed. When adding mutable state, transactions, or other adapters, concurrency and synchronization must be re-evaluated against the real contract.

## 7. Why `synchronized`, `volatile`, and `ThreadLocal` are usually not the primary fix

### `synchronized`

Locking can stop two threads from modifying shared data simultaneously if the entire sequence of operations is properly guarded. Yet holding `currentRequest` on a singleton still couples the API to a `setRequest(...) → create(...)` sequence; a caller forgetting to set it or calling out of order can still read an old context. Furthermore, locking the whole business operation forces requests to queue behind one another.

### `volatile`

`volatile RequestContext currentRequest` improves certain visibility guarantees, yet **does not give each request its own value** and does not combine multiple operations into an atomic transaction. One thread can still read a newer context written by another thread.

### `ThreadLocal`

`ThreadLocal<RequestContext>` stores data per **thread**, not per **request**. When a server uses a thread pool, one thread handles many requests in succession; forgetting `remove()` in a `finally` block lets context leak into the next request. In asynchronous execution, work can hop to another thread, so `ThreadLocal` does not automatically preserve context per request.

```java
// Illustrative pattern when ThreadLocal is unavoidable; does not replace Section 5's example.
try {
    REQUEST_CONTEXT.set(context);
    handleRequest();
} finally {
    REQUEST_CONTEXT.remove();
}
```

This pattern shows only **the cleanup requirement**; it does not solve propagating context across executors or async tasks. Whenever possible, passing the context or needed data **explicitly via parameters** is easier to understand and test.

## 8. Captive dependencies in a DI container

In plain Java, the error is often visible right at the constructor:

```java
// Wrong by scope if the service lives for the entire app while the session is per-request:
ApplicationService service = new ApplicationService(requestSession);
```

In a DI container, the bug can be masked by how beans are resolved:

```text
Application-scoped Service
  -> Request-scoped Session
```

Some containers reject this relationship in certain cases; others support **scoped proxies**, **providers**, or contextual lookup mechanisms. What matters is not just which annotation appears, but **which actual object is injected and when it is retrieved**.

Two distinct cases:

1. **Capture:** the container or bootstrap code resolves **one specific request-scoped instance** and lets the singleton keep it. When the request ends, the singleton retains the stale reference; that is a captive dependency.
2. **Resolve against the active scope:** the singleton holds a proxy/provider; on each use, that mechanism locates the dependency for the current request. This is safe only if the framework supports it, the scope is active, and callers never retain the retrieved instance beyond its allowed lifetime.

```java
// Conceptual sketch (uses no specific container API).
final class ReportService {
    private final java.util.function.Supplier<RequestSession> sessions;

    ReportService(java.util.function.Supplier<RequestSession> sessions) {
        this.sessions = sessions;
    }

    Report run() {
        RequestSession session = sessions.get();
        return session.queryReport();
    }
}
```

**`Supplier` does not create request scope on its own.** It is merely a contract for obtaining an object. Callers must ensure the supplier implementation fetches the session for the active context and that the session stays valid throughout the call. If the supplier closes over one stale instance (`() -> oldSession`), the captive dependency bug remains.

No single rule fits every Spring, Jakarta CDI, or Guice setup. Read the exact scope/proxy/provider rules for your framework and write wiring/lifecycle tests against the real configuration.

## 9. Asynchronous work: do not carry short-lived resources arbitrarily

Another bug arises when a request spawns a background task:

```java
// Risk: callback retains a request-scoped session after the request ends.
executor.submit(() -> {
    requestSession.writeAudit("BK-001");
});
// The request finishes and the session may be closed before the lambda runs.
```

The lambda **captures a reference** to `requestSession`; hopping to another thread does not extend the resource's valid lifetime. When the callback runs after the session closes, it can fail or operate on an invalid context.

If the background task only needs simple information, **extract the required immutable data** at the request boundary and let the worker own its own long-lived dependencies:

```java
// Sketch: pass only the data needed by the task.
final class AuditCommand {
    final String bookingId;
    final String actorId;

    AuditCommand(String bookingId, String actorId) {
        this.bookingId = java.util.Objects.requireNonNull(bookingId);
        this.actorId = java.util.Objects.requireNonNull(actorId);
    }
}

AuditCommand command = new AuditCommand(bookingId, context.actorId());
executor.submit(() -> auditWorker.record(command));
```

`auditWorker` can receive appropriate repositories/clients via its constructor and process using resources scoped to the task itself. When guarantees are needed so tasks survive process restarts, a durable queue or outbox may be required; submitting `AuditCommand` to an in-memory executor **does not automatically provide durability or retries**.

Do not copy the entire `RequestContext` containing tokens, sessions, sensitive data, or mutable objects onto a queue solely for parameter convenience. Select **the minimal fields permitted to be persisted**, with appropriate security policies and retention periods.

## 10. Shared resources vs. per-request resources

Consider a repository needing a connection pool:

```mermaid
flowchart TD
    Root["Composition root"] --> Pool["DataSource / pool: lives for the entire app"]
    Pool --> Repo["Shared repository"]
    Repo --> Service["Shared BookingService"]
    ReqA["Request A"] --> BorrowA["Borrows connection A"]
    ReqB["Request B"] --> BorrowB["Borrows connection B"]
    Pool --> BorrowA
    Pool --> BorrowB
    BorrowA --> ReturnA["Returns connection A when request/op finishes"]
    BorrowB --> ReturnB["Returns connection B when request/op finishes"]
    Pool --> Shutdown["Closes pool on app shutdown"]
```

The pool can be shared if its implementation supports it; **a borrowed connection/transaction** must have a clearly bounded valid span. Do not inject a borrowed connection into a singleton service and keep it forever. Nor should a service close the pool after a single request: other services may still be using the pool.

In plain Java, the familiar pattern for a per-operation resource is:

```java
// Illustrative JDBC pattern, not part of RequestScopeLeakDemo.java.
try (java.sql.Connection connection = dataSource.getConnection()) {
    // Use connection and appropriate transaction for the current operation.
} // Per pool contract, close() typically returns the connection to the pool.
```

`dataSource` in the example is assumed configured and owned at application scope. If a request performs multiple operations inside one transaction, design proper transaction boundaries rather than arbitrarily opening/closing connections per method and breaking consistency.

## 11. Distinguishing valid historical data from holding the wrong context

Retaining data that originated from a request beyond that request's lifetime is not automatically a bug.

For instance, `Booking` carries `ownerId` from request A and is persisted by the repository; that is **business data** meant to outlive the request. The problem is retaining **the entire request context object**—which may hold sessions, claims, tokens, and temporary resources—inside a singleton without valid justification.

| Case | Can it be valid? | Condition |
| --- | --- | --- |
| Storing a booking's `ownerId` in a data record | Yes | It is business data permitted to be persisted |
| Keeping `RequestContext` in a singleton field for later calls | Usually no | Later requests have different contexts; risk of wrong identity |
| Storing a copy of selected request fields in a background command | Possibly | Only necessary, immutable, permitted-to-store fields with retention limits |
| Holding `HttpServletRequest` or `RequestSession` in a singleton | Inappropriate | Resource/context valid only within a request |
| Using a request-scoped provider during an active request | Possibly | Resolution matches active scope and instance is not retained afterward |
| Sharing a thread-safe repository across requests | Possibly | State, access control, concurrency, and ownership match |

A **business data snapshot** is not the same as a live reference to the entire request object. This distinction lets designs persist required history while avoiding carrying along short-lived dependencies.

## 12. Clues during code review and debugging

Look for patterns such as:

```java
// 1. Singleton mutable field:
private RequestContext currentRequest;

// 2. Request data assigned into a long-lived field:
this.currentActorId = context.actorId();

// 3. Factory/provider called once and caching a request instance:
this.session = requestSessionProvider.get();

// 4. Async callback capturing a session/request handle:
executor.submit(() -> use(requestSession));
```

These are **warning snippets to recognize**, not a standalone Java file.

When investigating bugs that "happen only under load" or "use the wrong tenant/user," trace:

1. Which objects are created once at startup versus once per request?
2. Which fields on long-lived objects get updated with request data?
3. Is a request-scoped dependency stored in a singleton field or an async closure?
4. Does the actual call path go through a proxy/provider that resolves the right request's dependency?
5. Who owns closing sessions/connections, and when are they closed?
6. Do existing tests send two requests through **the same service**, or does each test create a brand-new service?

A unit test with only one request may miss the bug. A test reusing the same service across two sequential or parallel requests can expose identity leakage. If the bug involves container proxies or sessions, add integration/wiring tests in the real framework environment.

## 13. Remediation approaches and their limits

| Remediation | When appropriate | What must stay true |
| --- | --- | --- |
| **Pass context via method parameter** | Stateless service needing request data per call | Do not store context in shared fields |
| **Create the service per request** | Service genuinely carries per-request state | Do not let singletons retain the service after the request ends |
| **Inject properly scoped provider/proxy** | Framework supports dynamic per-request resolution | Resolve within an active scope; do not cache short-lived instances |
| **Put needed data into a command/value object** | Background work or queued tasks | Store only storable data; never capture sessions/handles |
| **Separate shared pool from short-lived handle** | DB, files, or pooled clients | Composition root owns the pool; operation owns the handle |
| **Redesign responsibilities** | Class acts as both singleton service and holder of request state | Separate business boundaries from request state |

No solution comes merely from slapping on `final`, `synchronized`, `volatile`, or an arbitrary scope annotation. Start with the question: **who owns this state and how long must it remain valid?**

## 14. Checklist to prevent "long-lived holding short-lived" bugs

1. **Identify each service's lifetime:** application, request, session, or single-creation?
2. **Tag request data:** actor, request ID, tenant, token, transaction, session, connection.
3. **Audit constructors and fields:** does any long-lived service retain a request-scoped object?
4. **Assess concurrency:** can two requests use the same instance concurrently; can any mutable field be overwritten?
5. **Prefer method parameters** for data needed only within a single call.
6. **If using providers/proxies,** verify actual resolution behavior and contexts in the DI container.
7. **When running async,** do not capture closed or soon-to-close request resources; construct an appropriate data command.
8. **Define ownership** of pools, handles, transactions, and `AutoCloseable` objects.
9. **Test sequentially and in parallel** with multiple actors/tenants through the same service instance.
10. **Inspect per-request logs/traces** to spot mixed IDs and identities, while avoiding logging secrets.

## 15. Practice exercises

**Exercise 1 — Diagnose the bug:** `PaymentService` is a singleton and has a `currentCustomerId` field updated by a setter before calling `charge(...)`. Provide an interleaving schedule of two requests that charges the wrong customer, then change the API to `charge(customerId, payment)` taking per-call data.

**Exercise 2 — Captive dependency:** An application-level `ReportService` holds a `RequestSession` created during the first request. The session closes after the response. Why can the second request fail even though `session` is `final`? Propose how to use a properly scoped connection/session or scoped provider.

**Exercise 3 — Write a test yourself:** Extend `RequestScopeLeakDemoTest` with a third request from `carol`. All three pass through the same `BookingEndpoint`, yet each booking must keep its own owner. Do not create a new service per request in this exercise.

**Exercise 4 — Sharing and isolation:** Create two separate `Fixture` instances, each with its own repository, then create the same booking ID in both. Why do they not collide? If sharing one real database, what data isolation mechanism is needed?

**Exercise 5 — ThreadLocal:** An HTTP server uses a thread pool and stores the actor in a `ThreadLocal` without calling `remove()`. Describe how request A's actor can be misread in request B and write a `try/finally` structure to clean up the ThreadLocal. Explain why an async executor still needs proper context propagation.

**Exercise 6 — Async:** A handler submits a lambda using `RequestSession` to an executor and returns the response immediately. Extract an immutable `AuditCommand` holding minimal data and let the worker acquire its own resources; describe how to control retries if the task must execute reliably.

**Exercise 7 — Container scoping:** An application-scoped bean receives a request-scoped dependency via a proxy. Look up your framework's rules and design a test verifying the proxy resolves the right instance per request and fails clearly when invoked outside a request scope.

**Key takeaway:** DI helps an object receive dependencies from outside, yet **does not automatically ensure object lifetimes match**. Shared objects can hold stable dependencies; per-request data, sessions, and transactions must stay within their corresponding short-lived boundaries. Constructor injection, a composition root, explicit parameter passing, ownership management, and multi-request testing form the foundation for preventing state leakage before using a DI container.

# Choosing Scope Based on State, Shareability, and Ownership

When using **Dependency Injection (DI)**, passing an object into a constructor only answers *where this class gets its dependencies from*. We also have to decide **how many instances are created, who shares them, how long they live, and who is responsible for releasing resources**. That is the subject of **scope and lifecycle**.

For example, a `BookingService` can be shared by the entire application if it holds no per-request data. Yet a `RequestContext` carrying one request's information must not be kept indefinitely inside a shared service. And a connection pool must be initialized and closed at the right times, even though individual connections borrowed from the pool may only be used for a single operation.

In the **Lifecycle and Scopes** chapter, we choose scopes based on **state**, **shareability**, and **ownership**. This lesson uses constructor injection, a composition root, and plain Java tests to clarify the mechanics before moving to a DI container. That is how **Inversion of Control (IoC)** is applied: the wiring location decides creation, sharing, and lifecycle management of collaborators; business classes focus on using them.

## 1. Distinguishing Scope, Lifetime, and Ownership

Three related but non-identical concepts:

| Concept | Core question | Example |
| --- | --- | --- |
| **Scope** | Which parts of the program receive the same instance? | One shared instance for the application, one separate instance per request |
| **Lifetime** | From when until when does an instance exist/remain valid? | Startup → application shutdown; request start → request end |
| **Ownership** | Who has authority to manage, close, or destroy the resource? | The composition root owns the connection pool; the task owns a borrowed handle |

An early-created instance may live long yet be used by few components; an instance may be shared by many components within a single request yet destroyed when the request ends. Thus, **lifetime** and **shareability** must be evaluated separately.

In plain Java, no `@Singleton` or `@RequestScoped` label automatically creates scopes. Scopes emerge from **where `new` is written, where references are stored, and where instances are passed**. A DI container can automate those actions, yet it still relies on the chosen lifecycle rules.

> Do not equate “singleton” with “thread-safe.” An object can have only one instance in the application and still be unsafe if it holds mutable state accessed concurrently by multiple threads.

## 2. Three Questions Before Deciding Scope

### 2.1. Whose State Does the Object Hold?

**Business-stateless** means the object retains no mutable data specific to each request. For example:

```java
final class FeeCalculator {
    int calculate(int amount) {
        return amount / 10;
    }
}
```

`FeeCalculator` retains no information across calls, so the same instance can be shared if its behavior and other dependencies also permit.

Conversely:

```java
final class BookingDraft {
    private String bookingId;
    private int amount;

    void setBooking(String bookingId, int amount) {
        this.bookingId = bookingId;
        this.amount = amount;
    }
}
```

`BookingDraft` holds data being built by a single operation; sharing this instance across multiple requests can cause a later request to overwrite an earlier request's data. An **operation/request scope** or an immutable per-call data design fits better.

However, **stateful does not strictly mean “cannot be shared.”** A repository holding a shared data map may need to live long-term, provided concurrency, consistency, and access-control policies are designed properly. State belonging to the **application** differs from state belonging to **one request**.

### 2.2. Who Can the Instance Be Shared With?

Verify:

- Are multiple requests allowed to observe the same state? If yes, sharing the instance may be intentional.
- Is the dependency **safe for concurrent calls**? `final` fields only hold stable references; they do not guarantee the underlying object is immutable.
- Does the instance carry **tenant, user, request, or transaction** info? If so, sharing outside the matching boundary can mix data.
- Is creating the instance expensive? A client or pool can be shared, yet you must honor its thread-safety contract and resource-management rules.

For example, a `ConcurrentHashMap` supports concurrent basic map operations, yet a sequence like `if (!exists) save()` may still need separate atomic handling. Picking a thread-safe data structure **does not automatically guarantee business consistency** across multiple steps.

### 2.3. Who Creates It and Who Is Responsible for Ending Its Lifecycle?

If the composition root creates a shared client and injects it into three services, **one service must not unilaterally `close()` the client right after a request**, because the other two services may still need it. Conversely, if a request opens a handle strictly for that request, the layer owning the request must return or close the handle when finished, even if an exception is thrown.

A useful rule: **the party that creates or is designated owner of a resource is responsible for cleanup**, whereas a party that only *borrows* it must not close a shared resource. This is a design convention; the `AutoCloseable` API itself cannot tell who owns what.

## 3. Common Scopes

| Scope | Typical lifetime | Suitable examples | Risks to control |
| --- | --- | --- | --- |
| **Application** (*application/singleton*) | From application assembly until shutdown | Immutable config, stateless services, shared connection pools | Thread contention, retaining request data, forgetting to close resources |
| **Request** | One HTTP request or equivalent processing unit | Request context, per-request transaction state | Captured by longer-lived objects, released at the wrong time |
| **Per creation** (*transient/prototype*) | Driven by whoever holds the reference; not necessarily destroyed right away | Builders, isolated processing objects, operations with local state | Excessive creation, leaks if holding closeable resources |
| **Session / tenant** | Per login session or tenant if the system has that concept | Valid session state, partitioned caches | Data mixing, unbounded memory growth, hard-to-define expiration |

Scope names can differ across DI containers. For example, `prototype` usually means **a new object is created each time the container is asked for one**, not that the container automatically disposes of the object's resources after a method ends. If a singleton has a prototype instance injected into its constructor, that instance **may be kept for the singleton's entire life**; check when the object is actually obtained.

“One instance for the application” is also usually **one instance per container or per process**, not one unique object across an entire cluster of machines. When scaling across multiple processes, in-memory state does not automatically synchronize between them.

## 4. Deciding Scope With a Flowchart

```mermaid
flowchart TD
    A["Object to be used"] --> B{"Has per-request / per-user state?"}
    B -->|"Yes"| C["Keep within request or pass per call"]
    B -->|"No"| D{"Has shared state?"}
    D -->|"Yes"| E{"Is sharing safe and properly authorized?"}
    E -->|"Yes"| F["Consider application/tenant scope"]
    E -->|"No"| G["Isolate or redesign synchronization/state"]
    D -->|"No"| H{"Has closeable resources or high creation cost?"}
    H -->|"Yes"| I["Choose reuse scope and cleanup owner"]
    H -->|"No"| J["Sharing or creating anew both work; prefer simplicity"]
    C --> K["Confirm lifecycle owner"]
    F --> K
    G --> K
    I --> K
    J --> K
```

The flowchart is a **questioning tool**, not an automatic rule. A connection pool has internal state yet is still typically shared when its implementation is designed for it. An immutable `RequestContext` still belongs to request data and must not be stored in a global service. **The nature and ownership of data** matter more than labels like “has fields” or “has no fields.”

## 5. Plain Java Example: Application Shares Services, Each Request Has Its Own Context

The demo creates two bookings. Both requests share `BookingService`, `BookingRepository`, and `AuditSink`, yet **each request gets its own `RequestContext`**. To access the in-memory store more sensibly in a multi-request example, the repository uses `ConcurrentHashMap`; booking uniqueness is enforced via `putIfAbsent`. The audit sink simulates a shared closeable resource, illustrating ownership.

Create file `ScopeSelectionDemo.java`:

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicBoolean;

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

    private static String requireText(String value, String name) {
        if (value == null || value.trim().isEmpty()) {
            throw new IllegalArgumentException(name + " khong duoc rong");
        }
        return value;
    }
}

final class Booking {
    private final String id;
    private final String createdBy;
    private final Instant createdAt;

    Booking(String id, String createdBy, Instant createdAt) {
        if (id == null || !id.matches("[A-Za-z0-9-]+")) {
            throw new IllegalArgumentException("bookingId khong hop le");
        }
        this.id = id;
        this.createdBy = Objects.requireNonNull(createdBy, "createdBy");
        this.createdAt = Objects.requireNonNull(createdAt, "createdAt");
    }

    String id() {
        return id;
    }

    String createdBy() {
        return createdBy;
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
    // Shared state using a data structure suited for
    // single-step operations across multiple threads.
    private final ConcurrentHashMap<String, Booking> bookings =
        new ConcurrentHashMap<>();

    @Override
    public void save(Booking booking) {
        Objects.requireNonNull(booking, "booking");
        if (bookings.putIfAbsent(booking.id(), booking) != null) {
            throw new IllegalArgumentException("bookingId da ton tai");
        }
    }

    @Override
    public Booking find(String bookingId) {
        return bookings.get(bookingId);
    }
}

interface AuditSink {
    void created(RequestContext context, Booking booking);
}

final class ConsoleAuditSink implements AuditSink, AutoCloseable {
    // Simulates a closeable resource. Does not open external connections.
    private final AtomicBoolean closed = new AtomicBoolean(false);

    @Override
    public void created(RequestContext context, Booking booking) {
        if (closed.get()) {
            throw new IllegalStateException("AuditSink da dong");
        }
        System.out.println("AUDIT request=" + context.requestId()
            + " booking=" + booking.id()
            + " actor=" + context.actorId());
    }

    @Override
    public void close() {
        if (closed.compareAndSet(false, true)) {
            System.out.println("AUDIT CLOSED");
        }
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
        audit.created(context, booking);
        return booking;
    }
}

final class BookingEndpoint {
    private final BookingService service;

    BookingEndpoint(BookingService service) {
        this.service = Objects.requireNonNull(service, "service");
    }

    Booking handleCreate(String requestId, String actorId, String bookingId) {
        // A new context per invocation; not stored in an endpoint field.
        RequestContext context = new RequestContext(requestId, actorId);
        return service.create(context, bookingId);
    }
}

final class ApplicationRuntime implements AutoCloseable {
    private final BookingEndpoint endpoint;
    private final ConsoleAuditSink ownedAuditSink;

    ApplicationRuntime(BookingEndpoint endpoint,
                       ConsoleAuditSink ownedAuditSink) {
        this.endpoint = Objects.requireNonNull(endpoint, "endpoint");
        this.ownedAuditSink =
            Objects.requireNonNull(ownedAuditSink, "ownedAuditSink");
    }

    BookingEndpoint endpoint() {
        return endpoint;
    }

    @Override
    public void close() {
        // Composition root owns the resource; services must not close it themselves.
        ownedAuditSink.close();
    }
}

final class CompositionRoot {
    private CompositionRoot() {
    }

    static ApplicationRuntime build() {
        BookingRepository repository = new InMemoryBookingRepository();
        ConsoleAuditSink audit = new ConsoleAuditSink();
        Clock clock = Clock.systemUTC();
        BookingService service = new BookingService(repository, audit, clock);
        BookingEndpoint endpoint = new BookingEndpoint(service);
        return new ApplicationRuntime(endpoint, audit);
    }
}

public class ScopeSelectionDemo {
    public static void main(String[] args) {
        try (ApplicationRuntime runtime = CompositionRoot.build()) {
            BookingEndpoint endpoint = runtime.endpoint();

            Booking first =
                endpoint.handleCreate("req-1", "alice", "BK-001");
            Booking second =
                endpoint.handleCreate("req-2", "bob", "BK-002");

            System.out.println("CREATED " + first.id()
                + " by " + first.createdBy());
            System.out.println("CREATED " + second.id()
                + " by " + second.createdBy());
        }
    }
}
```

Run with JDK 8 or higher:

```bash
javac ScopeSelectionDemo.java
java ScopeSelectionDemo
```

Output:

```text
AUDIT request=req-1 booking=BK-001 actor=alice
AUDIT request=req-2 booking=BK-002 actor=bob
CREATED BK-001 by alice
CREATED BK-002 by bob
AUDIT CLOSED
```

Reading each component's scope:

| Instance | Who creates it? | Who uses it? | Scope and ownership |
| --- | --- | --- | --- |
| `BookingService` | `CompositionRoot.build()` | `BookingEndpoint` via constructor | Shared while `ApplicationRuntime` runs; does not close audit itself |
| `InMemoryBookingRepository` | `CompositionRoot.build()` | `BookingService` | Shared store for both bookings; no closeable resources in this demo |
| `ConsoleAuditSink` | `CompositionRoot.build()` | `BookingService` | Shared, while `ApplicationRuntime` **owns closing** |
| `Clock` | `CompositionRoot.build()` | `BookingService` | Safe to share; JDK-supplied clock in the example |
| `RequestContext` | `BookingEndpoint.handleCreate(...)` | One call to `BookingService.create(...)` | One instance per request; not retained by the service |
| `Booking` | `BookingService.create(...)` | Repository, audit, caller | New business data per booking; repository intentionally retains it past the request |

**Data objects can outlive a request** when business logic intentionally persists them. What is improper is storing the entire `RequestContext` or request-bound resources inside a long-lived service without a clear security and lifecycle design.

Scope diagram of the example:

```mermaid
flowchart TB
    subgraph App["Application scope — managed by composition root"]
        E["BookingEndpoint"]
        S["BookingService"]
        R["InMemoryBookingRepository"]
        A["ConsoleAuditSink"]
        E --> S
        S --> R
        S --> A
    end
    subgraph One["Request req-1"]
        C1["RequestContext(req-1, alice)"]
    end
    subgraph Two["Request req-2"]
        C2["RequestContext(req-2, bob)"]
    end
    C1 -->|"parameter of create"| S
    C2 -->|"parameter of create"| S
```

Both contexts are **passed via a method** into an already existing service. The service does not assign `this.currentUser = context.actorId()` or `this.currentRequest = context`, so neither request alters the other request's private state inside the service.

### Intentional Limitations of the Example

`ConsoleAuditSink` only *simulates* a closeable resource; it opens no real sockets or connections. Checking `closed` and `record` does not form a full multi-threaded shutdown protocol: writes and `close` still need coordination so they do not interleave unexpectedly. In a server application, you must stop accepting requests, let in-flight tasks finish per policy, and only then close resources. The sequential `try-with-resources` example makes that ordering clear.

Calling `repository.save` before `audit.created` can also save successfully while the audit fails. If business rules require atomicity or guaranteed event delivery, an appropriate transaction/outbox design is needed. Getting scope right does not automatically guarantee consistency across distinct operations.

## 6. Bad Example: A Singleton Retains Per-Request Data

Suppose an application has a service created once, yet the code stores the context in a field:

```java
final class UnsafeBookingService {
    private final BookingRepository repository;
    private RequestContext currentContext;

    UnsafeBookingService(BookingRepository repository) {
        this.repository = repository;
    }

    void setCurrentContext(RequestContext context) {
        currentContext = context;
    }

    void create(String bookingId) {
        // While request A is running, request B may overwrite currentContext.
        Booking booking = new Booking(
            bookingId, currentContext.actorId(), java.time.Instant.now());
        repository.save(booking);
    }
}
```

When two requests overlap:

```text
Request A: setCurrentContext(alice)
Request B: setCurrentContext(bob)
Request A: create("BK-A")  -> may assign actor=bob
```

This is a **request-state mixing** bug caused by sharing an object holding per-request mutable data. The clear plain-Java fix is turning `RequestContext` into a **parameter** of `create(...)` as in the good example. Another option is creating the service per request if the overall design truly requires the service to hold request state, while ensuring no long-lived place captures that instance.

When a long-lived instance holds a reference to a shorter-lived instance, it is commonly called a **captive dependency**. For example, a singleton's constructor directly takes a `RequestSession` valid only during the current request. When the request ends, the singleton still keeps the old session. Errors can include wrong data, using a resource after close, or cross-request data leaks.

Adding a `Provider<RequestSession>` does not always cure the problem automatically: it helps only when the provider actually fetches the right object **within the active scope** and the caller does not keep the fetched instance past its allowed lifetime. You must understand the rules of the container or factory in use.

## 7. Data Scope Differs from Resource Scope

Some systems use an application-level **connection pool**, while each request borrows a connection only briefly:

```mermaid
flowchart TD
    Root["Composition root"] --> Pool["Connection pool: application scope"]
    Pool --> C1["Connection handle for request A"]
    Pool --> C2["Connection handle for request B"]
    C1 --> End1["Close/return handle when A finishes"]
    C2 --> End2["Close/return handle when B finishes"]
    Pool --> Shutdown["Close pool at application shutdown"]
```

Ownership here has **two tiers**:

- **The composition root owns the pool**: creates the pool at startup and closes it at shutdown.
- **The borrowing task owns the borrow duration**: must return the handle on time via `close()` or equivalent, even when exceptions occur. In many libraries, `close()` on a pooled connection means returning it to the pool rather than closing the whole pool; this depends on the API.

Illustrative Java pattern:

```java
// Pseudocode: DataSource and Connection are from JDBC, not connecting to a real DB.
try (java.sql.Connection connection = dataSource.getConnection()) {
    // Execute queries within an appropriate operation/transaction.
} // closes the handle per the DataSource/pool contract
```

If a service is shared, instead of injecting a per-request `Connection` into its constructor, you normally inject a `DataSource` or a repository that obtains connections appropriately, and **borrow a connection within the operation's boundary**. This avoids retaining a short-lived handle inside a long-lived object.

Do not assign scopes based on creation cost alone. A cheap object holding sensitive per-request data still must not be shared. An expensive object that is not thread-safe cannot be turned into a singleton solely to save cost either.

## 8. Testing Scope Selection and Lifecycle in Plain Java

The tests below use no container. We verify three observable facts:

1. Services receiving **the same repository** observe data saved across two different requests.
2. Each call's `RequestContext` never mixes into another request's result.
3. Resources owned by the composition root are closed only at the end of the ownership boundary; once closed, the illustrative adapter rejects further use.

Create file `ScopeSelectionDemoTest.java` in the same directory as `ScopeSelectionDemo.java`:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

public class ScopeSelectionDemoTest {
    static final class RecordingAudit implements AuditSink {
        int calls;
        String lastRequestId;
        String lastActorId;

        @Override
        public void created(RequestContext context, Booking booking) {
            calls++;
            lastRequestId = context.requestId();
            lastActorId = context.actorId();
        }
    }

    public static void main(String[] args) {
        InMemoryBookingRepository repository = new InMemoryBookingRepository();
        RecordingAudit audit = new RecordingAudit();
        Clock clock = Clock.fixed(
            Instant.parse("2026-01-01T00:00:00Z"), ZoneOffset.UTC);

        BookingService service = new BookingService(repository, audit, clock);
        BookingEndpoint endpoint = new BookingEndpoint(service);

        Booking first =
            endpoint.handleCreate("req-A", "alice", "BK-A");
        Booking second =
            endpoint.handleCreate("req-B", "bob", "BK-B");

        check(repository.find("BK-A") == first,
            "Repository khong giu booking A");
        check(repository.find("BK-B") == second,
            "Repository khong giu booking B");
        check("alice".equals(first.createdBy()),
            "Context cua request A bi sai");
        check("bob".equals(second.createdBy()),
            "Context cua request B bi sai");
        check(first.createdAt().equals(clock.instant()),
            "Thoi gian khong dung");
        check(audit.calls == 2, "Phai ghi audit hai lan");
        check("req-B".equals(audit.lastRequestId),
            "Audit request B khong dung");
        check("bob".equals(audit.lastActorId),
            "Audit actor B khong dung");

        // Two separate repositories do not share the map.
        InMemoryBookingRepository another = new InMemoryBookingRepository();
        check(another.find("BK-A") == null,
            "Repository rieng khong duoc thay du lieu cua repository kia");

        // ApplicationRuntime owns the resource and closes it at the end.
        ConsoleAuditSink owned = new ConsoleAuditSink();
        ApplicationRuntime runtime = new ApplicationRuntime(
            new BookingEndpoint(new BookingService(repository, owned, clock)),
            owned);
        Booking third = runtime.endpoint()
            .handleCreate("req-C", "carol", "BK-C");
        runtime.close();
        boolean failedAfterClose = false;
        try {
            owned.created(new RequestContext("req-D", "carol"), third);
        } catch (IllegalStateException expected) {
            failedAfterClose = true;
        }
        check(failedAfterClose, "AuditSink phai tu choi sau khi close");

        System.out.println("ScopeSelectionDemoTest PASSED");
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
```

Run:

```bash
javac ScopeSelectionDemo.java ScopeSelectionDemoTest.java
java ScopeSelectionDemoTest
```

Sample output:

```text
AUDIT request=req-C booking=BK-C actor=carol
AUDIT CLOSED
ScopeSelectionDemoTest PASSED
```

This test confirms **the wiring path, sequential state sharing, and closing rules in the example**. It does not prove the entire system is safe under multiple threads running in parallel; verifying concurrency requires appropriate scenarios and tools. In particular, even when a repository uses `ConcurrentHashMap`, business invariants spanning multiple steps still require separate atomicity tests.

## 9. What Does Changing Scope at the Composition Root Change?

The two wiring snippets below produce different outcomes:

**Sharing a repository across two services:**

```java
BookingRepository shared = new InMemoryBookingRepository();
BookingService serviceA = new BookingService(shared, audit, clock);
BookingService serviceB = new BookingService(shared, audit, clock);
```

**Giving each service its own repository:**

```java
BookingService serviceA = new BookingService(
    new InMemoryBookingRepository(), audit, clock);
BookingService serviceB = new BookingService(
    new InMemoryBookingRepository(), audit, clock);
```

In the first case, both services share the same booking map; in the second case, data lives in two separate repositories. Even though **`BookingService`'s constructor signature did not change**, the sharing boundary changed because of how the composition root supplied instances.

If a repository must share data across **multiple processes or servers**, creating a singleton in each process will not accomplish that. You need a shared storage mechanism (such as a DB) and an appropriate consistency design.

## 10. Choosing Scope With a DI Container

A DI container can manage application, request, or other scopes, automatically creating dependencies and calling constructors. Even so, you must understand **both directions of a dependency relationship**:

```text
SingletonService -> RequestSession
```

If the container directly injects a `RequestSession` instance into a singleton and the singleton retains it, we risk **a short-lived dependency being held too long**. Some containers reject this configuration; others support proxies or providers to look up the current request's instance. There is no single rule across all frameworks.

When selecting scopes, check:

- **How the container defines scopes:** is “singleton” per container, per module, or per application? Is “request” defined by an HTTP request or another context?
- **When dependencies are supplied:** when constructing the singleton or when handling a request? Does a factory/provider actually create or retrieve a fresh instance in the right scope?
- **Behavior when a scope ends:** does the container automatically close `AutoCloseable` objects, and for which scopes? Prototype/transient objects may require the caller to clean them up manually.
- **Concurrency boundaries:** can the same bean be called concurrently by multiple requests? Does request scope eliminate all concurrency issues? (No, if a single request spawns parallel tasks.)

Practicing manual DI makes clear what a container does on our behalf: keeping or recreating instances, wiring constructors, providing proxies/factories when needed, and managing cleanup per policy. A container reduces initialization boilerplate; it **does not replace architectural decisions**.

## 11. Common Misconceptions

| Misconception | Why it is wrong | How to evaluate |
| --- | --- | --- |
| “If fields are `private final`, it can be a singleton.” | `final` holds the reference; it does not lock mutable state behind it | Inspect owned data, concurrent operations, and dependency safety |
| “Stateful things must always be created anew.” | Shared caches/repositories may require application-level state | Determine whether state belongs to application, tenant, or request |
| “Prototype lives for only one method call.” | An object lives as long as references remain; the container may not auto-clean prototypes | Determine who creates, who holds, and who releases |
| “Request scope always prevents race conditions.” | Parallel tasks within the same request can still access shared state | Evaluate concurrency per object |
| “A singleton in one process is a system-wide singleton.” | Multiple processes create multiple independent instances | Choose appropriate shared storage/coordination infrastructure |
| “A service injected with a resource must `close()` it.” | The service may only borrow a resource owned by the composition root | Explicitly state ownership and closing time |
| “The DI container chooses the optimal scope itself.” | The container follows explicit configuration and its own rules | Decide based on domain needs, and verify scope configuration |

## 12. Design Checklist for Scope Selection

1. **Identify state type:** immutable, application/tenant state, request data, or temporary per-operation buffer?
2. **Identify who may share it:** same service, same request, multiple requests, or multiple processes?
3. **Check concurrency safety:** if shared, do the implementation and business rules support concurrent access?
4. **Choose creation point:** once at the composition root, at the request boundary, or whenever needed?
5. **Determine ownership:** who closes the resource, when does it close, and which tasks must complete first?
6. **Check for lifetime mismatches:** does any singleton hold a reference to a request, session, or transaction?
7. **Test both directions:** verify instances are shared or isolated as intended; verify resources are returned/closed on time.
8. **Document the convention:** so future maintainers know why a dependency is shared or request-scoped.

## 13. Self-Practice Exercises

**Exercise 1 — Shared cache.** A `CurrencyRateCache` holds data loaded from an external source. Multiple services read the cache, while updates run periodically. Which scope would you choose, and what must you ensure regarding consistency and thread safety? *Hint:* an application-level cache can be shared if update and concurrency policies are clearly designed; do not create a new cache per request if the goal is reusing data.

**Exercise 2 — Request context.** `OrderService` is created once in the composition root, yet its constructor receives the first user's `RequestContext`. Point out the risk and fix it so the context is passed per method or provided via a proper request scope.

**Exercise 3 — Closeable resource.** A `DataSource` is created at startup and used by five services. Should `dataSource.close()` be called after every service call? *Suggested answer:* no; the pool owner normally closes it at application shutdown, while borrowed handles are returned per operation.

**Exercise 4 — Unshared data.** Create two `InMemoryBookingRepository` instances and pass them to two different services. If the first service saves `BK-01`, will the second service see `BK-01` when looking it up? *Answer:* no, because these are two independent maps. To share data, supply the same instance or choose an appropriate shared data store.

**Exercise 5 — Scope testing.** Modify `ScopeSelectionDemoTest` to use a new `RecordingAudit` each time a `BookingService` is created, and compare call counts. Next, create several different `RequestContext` instances sharing one service and verify actors never mix.

**Exercise 6 — Prototype and singleton.** `ReportBuilder` holds mutable state to assemble report sections. If the container creates one builder and injects it into singleton `ReportService`, will the builder become “new per request”? *Answer:* no; if the service keeps the reference, it remains the same builder. Create the builder per operation or inject a factory/provider with a clear fresh-creation rule.

Scope decisions come down to **who owns the state, how far instances may be shared, and who owns the resource's lifecycle**. Constructor injection makes dependencies explicit; the composition root or DI container organizes creation and wiring. When these three questions are answered consistently, systems avoid mixing request data, sharing wrong state, and closing resources at the wrong time.

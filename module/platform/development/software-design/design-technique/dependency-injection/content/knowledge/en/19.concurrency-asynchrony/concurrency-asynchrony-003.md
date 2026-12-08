# Do Not Hold Per-User Data in Application-Wide Shared Components

> **Chapter:** Concurrency and Asynchrony  
> **Context:** Dependency Injection (DI) and Inversion of Control (IoC) separate dependency creation and wiring from the class that uses them. When a composition root creates a single service shared across multiple requests, you must ensure the service does not store individual user state in shared fields. This lesson uses constructor injection and plain Java before scaling up to a DI container.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish **shared dependencies** from **per-request/per-user data** in an object graph.
2. Explain why an application-scoped/singleton service with a `currentUserId` or `currentTenant` field easily causes **race conditions**, data mix-ups across requests, and security risks.
3. Design services that are **stateless per request**: dependencies are injected via constructor, while request data flows through method parameters or immutable context objects.
4. Know how to capture a **snapshot of required data** before handing work off to an asynchronous executor, instead of storing or borrowing an expired request-scoped object.
5. Recognize the limits of `ThreadLocal`, scoped proxies, providers, mutable collaborators, and `final` under concurrent processing.
6. Write plain Java examples and test suites using fakes, `CountDownLatch`, and `Future` without assuming task completion order.
7. Connect these requirements to **scope**, **resource ownership**, **lifecycle**, and scaling to a DI container.

## 2. Application scope does not mean a single request

In web applications or long-running services, the composition root or DI container typically creates certain components **once** and lets many requests share them:

- `NotificationService` coordinating notification delivery.
- A shared `PaymentGateway` or HTTP client.
- `OrderRepository` or a pool-access object designed to be safe for multiple threads.
- `Clock`, stateless formatters, or stable application configuration.

A singleton bean in Spring is typically **one instance per application context**, not necessarily one single instance across the entire JVM. Multiple requests or threads can invoke methods on that same instance concurrently.

By contrast, the following data **typically varies per request**:

- The authenticated user ID.
- Tenant ID or the request's authorization scope.
- Order ID, search parameters, shopping cart, and notification channel preference.
- Correlation/request ID, authorization check results performed for a specific request.
- Transactions, sessions, and resources valid only for a single unit of work.

**Core rule:** Never place *currently-processing-user* data into a mutable field of a shared service just because that service is injected everywhere. Successfully injecting a service says nothing about the safety of its internal state.

### 2.1. Distinguishing three categories of state

| State category | Examples | Where it belongs |
| --- | --- | --- |
| **Application-wide configuration** | Fixed endpoints, timeouts, configured retry strategies | Immutable dependency/config or explicitly synchronized at application scope |
| **Long-lived owned business state** | Account balance, order status | Business store or data system with clear access-control and consistency boundaries |
| **Request/user context data** | `currentUserId`, `tenantId` of the current request | Method parameter, valid in-scope request context, or immutable snapshot passed to tasks |

An application-wide cache can hold data for many users **when designed intentionally** with tenant/user-partitioned keys, access control, TTL, synchronization, and data protection. What must be avoided here is a **mutable "current user" field inside a singleton** that all requests read and write.

## 3. Counterexample: a shared service storing `currentUserId`

Consider the following code (`OutboundChannel` and `UserRequest` are illustrative contracts):

```java
// COUNTEREXAMPLE: do not use in a multi-request application.
final class UnsafeNotificationService {
    private final OutboundChannel channel;
    private String currentUserId; // Request state living inside a singleton.

    UnsafeNotificationService(OutboundChannel channel) {
        this.channel = channel;
    }

    void send(UserRequest request) {
        currentUserId = request.userId();
        // Another request can overwrite currentUserId right here.
        channel.send(request.tenantId(), currentUserId, request.message());
    }
}
```

With two threads:

```text
Time          Thread A (User A)              Thread B (User B)
-----------   -----------------------------  ------------------------------
T1            currentUserId = "user-A"
T2                                           currentUserId = "user-B"
T3            channel.send(..., "user-B", ...)
T4                                           channel.send(..., "user-B", ...)
```

Notifications can get attributed to **another user**. An overwrite can happen between two lines of code even though both threads see a properly injected dependency.

### 3.1. Why is this bug severe?

1. **Wrong business behavior:** A's request can end up using B's information.
2. **Cross-user/cross-tenant data leak or mix-up:** far worse than a display glitch if the tenant ID governs data sources or authorization.
3. **Hard to reproduce:** sequential tests may always pass, while the bug appears only when two requests interleave at the right moment.
4. **Unintended data retention:** a singleton field can retain references to data from finished requests, especially if the field holds a large object graph.
5. **Hard-to-control error paths:** if a method throws an exception before clearing the field, the previous request's data can be mistakenly used on the next call.

```mermaid
flowchart TB
    A["Request A: user-A"] --> S["UnsafeNotificationService<br/>currentUserId: mutable"]
    B["Request B: user-B"] --> S
    S -->|"value can be overwritten"| Gateway["OutboundChannel"]
```

This is both a **shared mutable state** issue and a **scope boundary** violation. Adding more threads only increases the chance of failure; even a sequential program can retain request information beyond its valid lifetime if the field is never cleared.

### 3.2. Do `volatile`, `synchronized`, or `final` fix it?

- `volatile String currentUserId` ensures certain visibility rules, **not that a value belongs to the right request**. Thread A can still read the value Thread B just wrote.
- Putting `synchronized` around the entire operation can prevent some interleavings in synchronous code, yet **does not turn request state into sensible application state**. It can also bottleneck all requests and does not cover asynchronous tasks spawned inside.
- `final OutboundChannel channel` only prevents reassigning the **dependency reference**. It does not make the channel thread-safe, nor does it protect another field like `currentUserId`.
- Using `ConcurrentHashMap` or `AtomicReference` for "current user" does not solve semantics by itself: you still need proper per-request/tenant keying and explicit access policies.

**Preferred fix:** Never put "current user" into shared state in the first place. Pass required data via parameters on each call or keep it in an isolated scope.

## 4. Better design: a request-stateless singleton

A shared `NotificationService` should hold **injected collaborators**, not the current user ID or message. Data for a single request is packaged into an immutable object.

```mermaid
flowchart TD
    Root["Composition root"]
    Channel["OutboundChannel (shared collaborator)"]
    Service["NotificationService<br/>no currentUser field"]
    ReqA["DeliveryRequest A<br/>tenant-A / user-A"]
    ReqB["DeliveryRequest B<br/>tenant-B / user-B"]

    Root -->|"creates and injects"| Channel
    Root -->|"creates"| Service
    Channel -->|"borrowed by service"| Service
    ReqA -->|"parameter notifyUser(...)"| Service
    ReqB -->|"parameter notifyUser(...)"| Service
    Service -->|"sends each call's own data"| Channel
```

User-specific details travel with **each individual call**, not via a field mutated concurrently by multiple threads. This is a practical application of constructor injection:

- The constructor carries **stable dependencies** needed by the service.
- Methods carry **business data** for a single processing run.
- The composition root chooses implementations and manages lifecycles of shared dependencies.

### 4.1. Context objects should be immutable when passed across threads

A sensible request snapshot can consist of `final` fields holding only immutable types (such as `String`), validated at construction time. For lists, maps, or mutable objects, make an **appropriate copy** rather than merely storing a reference in a `final` field.

> **Authentication note:** The example below uses synthetic tenant/user identifiers supplied in code. In a real system, tenant IDs and user IDs used for authorization decisions must come from a **trusted authentication context** and be verified at the appropriate boundary; never trust client-supplied IDs directly.

## 5. Plain Java example: one shared service handling multiple requests

Create `Main.java` with the full code below. This is a console notification demo and **does not connect to a real delivery service**. Compatible with Java 8 and later.

```java
import java.util.Objects;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

// Immutable snapshot of a single delivery request.
final class DeliveryRequest {
    private final String tenantId;
    private final String userId;
    private final String message;

    DeliveryRequest(String tenantId, String userId, String message) {
        this.tenantId = requireText(tenantId, "tenantId");
        this.userId = requireText(userId, "userId");
        this.message = requireText(message, "message");
    }

    private static String requireText(String value, String name) {
        if (value == null || value.trim().isEmpty()) {
            throw new IllegalArgumentException(name + " is required");
        }
        return value;
    }

    String tenantId() {
        return tenantId;
    }

    String userId() {
        return userId;
    }

    String message() {
        return message;
    }
}

// Infrastructure contract required by the service.
interface OutboundChannel {
    void send(String tenantId, String userId, String message);
}

// Simulated adapter. In practice, check the adapter's thread safety.
final class ConsoleOutboundChannel implements OutboundChannel {
    @Override
    public void send(String tenantId, String userId, String message) {
        System.out.println(
                tenantId + "/" + userId + ": " + message);
    }
}

// Shared service that stores no per-request state.
final class NotificationService {
    private final OutboundChannel channel;

    NotificationService(OutboundChannel channel) {
        this.channel = Objects.requireNonNull(channel, "channel");
    }

    void notifyUser(DeliveryRequest request) {
        Objects.requireNonNull(request, "request");
        channel.send(
                request.tenantId(),
                request.userId(),
                request.message());
    }
}

public class Main {
    public static void main(String[] args) throws Exception {
        // Composition root: chooses, creates, and injects shared collaborator.
        OutboundChannel channel = new ConsoleOutboundChannel();
        NotificationService notifications = new NotificationService(channel);

        // Each request is an independent immutable object.
        DeliveryRequest first = new DeliveryRequest(
                "tenant-A", "user-A", "Notification for A");
        DeliveryRequest second = new DeliveryRequest(
                "tenant-B", "user-B", "Notification for B");

        ExecutorService executor = Executors.newFixedThreadPool(2);
        try {
            // Each task holds its own snapshot; both call the same service.
            Future<?> a = executor.submit(
                    () -> notifications.notifyUser(first));
            Future<?> b = executor.submit(
                    () -> notifications.notifyUser(second));

            a.get(5, TimeUnit.SECONDS);
            b.get(5, TimeUnit.SECONDS);
        } finally {
            // Root owns the executor, so root is responsible for stopping it.
            executor.shutdown();
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
                if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                    throw new IllegalStateException(
                            "Executor did not terminate");
                }
            }
        }
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 Main.java
java Main
```

The program prints two lines in **non-deterministic order**:

```text
tenant-A/user-A: Notification for A
tenant-B/user-B: Notification for B
```

What matters is not which line appears first, but that **each line always pairs the right tenant, user, and content from the same `DeliveryRequest`**. There is no `currentUserId` field on `NotificationService` for another thread to overwrite.

### 5.1. Why is this proper DI?

`NotificationService` receives `OutboundChannel` via its constructor. It does not read the environment, instantiate clients itself, or know which adapter was chosen. `Main` is the **composition root**, constructing the object graph and owning the executor.

In a larger system, a DI container can create `NotificationService` and `OutboundChannel` with appropriate scopes. **The container only automates wiring**; it cannot make a field holding user context safe if the design still relies on mutable application state.

### 5.2. Is using `final` enough?

`DeliveryRequest` in the example holds three immutable `String`s in `final` fields with no setters. That is a suitable snapshot to pass between tasks.

However, if `String message` were replaced by a mutable `List<Item>`, `final` would only fix the reference to the list. The caller could still mutate the list while a worker is reading it. In that case, you must defensively copy and inspect whether the elements themselves are mutable.

## 6. Plain Java test: detecting cross-request data leaks

We will build a thread-safe fake that records each delivery. No mocking framework or container is used. The test creates multiple requests with **distinct** `tenantId`/`userId`/`message` tuples, starts tasks close together via `CountDownLatch`, and verifies every record matches its original request.

Keep `Main.java` from Section 5 and create `NotificationConcurrencyTest.java` in the same directory:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.ConcurrentLinkedQueue;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

// Recorded value is immutable after creation.
final class DeliveryEvent {
    final String tenantId;
    final String userId;
    final String message;

    DeliveryEvent(String tenantId, String userId, String message) {
        this.tenantId = tenantId;
        this.userId = userId;
        this.message = message;
    }
}

// Fake uses ConcurrentLinkedQueue for safe concurrent writes from threads.
final class RecordingChannel implements OutboundChannel {
    private final ConcurrentLinkedQueue<DeliveryEvent> events =
            new ConcurrentLinkedQueue<>();

    @Override
    public void send(String tenantId, String userId, String message) {
        events.add(new DeliveryEvent(tenantId, userId, message));
    }

    int count() {
        return events.size();
    }

    boolean hasExact(DeliveryRequest request) {
        for (DeliveryEvent event : events) {
            if (event.tenantId.equals(request.tenantId())
                    && event.userId.equals(request.userId())
                    && event.message.equals(request.message())) {
                return true;
            }
        }
        return false;
    }
}

public class NotificationConcurrencyTest {
    public static void main(String[] args) throws Exception {
        RecordingChannel fake = new RecordingChannel();
        // Exactly one shared service instance for the whole test.
        NotificationService notifications = new NotificationService(fake);

        final int total = 100;
        List<DeliveryRequest> requests = new ArrayList<>();
        for (int i = 0; i < total; i++) {
            // Distinct userId and message to detect cross-wired data.
            requests.add(new DeliveryRequest(
                    "tenant-" + (i % 4),
                    "user-" + i,
                    "message-" + i));
        }

        CountDownLatch start = new CountDownLatch(1);
        ExecutorService executor = Executors.newFixedThreadPool(8);
        try {
            List<Future<Void>> results = new ArrayList<>();

            for (DeliveryRequest request : requests) {
                Callable<Void> work = () -> {
                    start.await();
                    notifications.notifyUser(request);
                    return null;
                };
                results.add(executor.submit(work));
            }

            // Release tasks; do not rely on any specific execution order.
            start.countDown();
            for (Future<Void> result : results) {
                result.get(5, TimeUnit.SECONDS);
            }
        } finally {
            executor.shutdown();
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
                if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                    throw new IllegalStateException(
                            "Executor did not terminate");
                }
            }
        }

        check(fake.count() == total,
                "Each request must produce exactly one delivery");
        for (DeliveryRequest request : requests) {
            check(fake.hasExact(request),
                    "Mismatched tenant/user/message for "
                            + request.userId());
        }

        // Required dependency must not be null.
        boolean missingDependencyRejected = false;
        try {
            new NotificationService(null);
        } catch (NullPointerException expected) {
            missingDependencyRejected = true;
        }
        check(missingDependencyRejected,
                "Must reject missing OutboundChannel");

        // Invalid request must be rejected when creating snapshot.
        boolean invalidRequestRejected = false;
        try {
            new DeliveryRequest("tenant-A", " ", "message");
        } catch (IllegalArgumentException expected) {
            invalidRequestRejected = true;
        }
        check(invalidRequestRejected,
                "Must reject blank userId");

        System.out.println("PASS");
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
javac -encoding UTF-8 Main.java NotificationConcurrencyTest.java
java NotificationConcurrencyTest
```

Expected output:

```text
PASS
```

### 6.1. What does this test suite prove?

- The same `NotificationService` receives isolated snapshots and sends the right tuple for each request across the tested executions.
- The fake uses a thread-safe data structure for concurrent writes, so the fake itself does not introduce accidental races.
- `Future.get(...)` exposes exceptions thrown inside workers, rather than just counting events and ignoring errors.
- `CountDownLatch` roughly aligns the start time of tasks. It **does not enforce a fixed interleaving order** and does not mathematically prove the code works under every possible schedule.
- The executor is shut down in `finally`, even if a task throws an exception or times out.

This is **behavioral testing** of a stateless design. It is not a mathematical proof of thread safety, nor does it replace memory-visibility design reviews, load testing, or integration testing against a real gateway/network.

### 6.2. Why not assert results in order?

Tasks `A` and `B` can finish in any order. Asserting "the first event must belong to A" can fail even when the business behavior is completely correct. We check the **set of tuples** sent and the total call count rather than relying on an unguaranteed scheduler order.

If a system **genuinely requires strict ordering** per user or transaction key, specify that in the contract and pick an explicit queuing/synchronization mechanism. DI does not automatically guarantee execution order.

## 7. Asynchrony: do not arbitrarily carry whole request contexts into background tasks

A request can finish before a submitted task completes. If a worker holds a context object valid only during the request, the task can read expired state, hit scope errors, or read data modified after submission.

### 7.1. Counterexample: retaining a reference to a short-lived context

```java
// Illustrative code; RequestContext and executor are hypothetical types/variables.
void accept(RequestContext context) {
    executor.submit(() -> {
        // May execute after the request has ended/closed the context.
        sendFor(context.currentUserId());
    });
}
```

In frameworks with request scope, accessing a request-scoped bean from a worker when no scope is active can fail. If the context is mutable, the worker can also observe modified data. And storing that reference in a long-lived queue unintentionally extends the lifetime of request data.

### 7.2. Passing a minimal snapshot at the submit boundary

```java
// Illustrative: auth is a trusted authenticated context.
void accept(AuthenticatedContext auth, String message) {
    DeliveryRequest snapshot = new DeliveryRequest(
            auth.tenantId(),
            auth.userId(),
            message);

    executor.submit(() -> notifications.notifyUser(snapshot));
}
```

Instead of having the worker look up "current user" from a singleton or closed request context, we pass an immutable object containing **only the fields needed for the job**. Do not pass cookies, sessions, raw credentials, or an entire object graph just to extract a couple of IDs.

Important: a snapshot does not prove the user's permissions **are still valid when the task actually runs**. For sensitive tasks, the worker also needs a re-authorization policy, a time-bounded delegation token, or an approved-job execution model per system design.

### 7.3. Logging/tracing context is not authorization context

A trace ID or correlation ID can be included in the snapshot to correlate logs with the task. Logging libraries using `ThreadLocal`/MDC may not propagate context across executors automatically; you must explicitly pass it and **restore/clear** it at the end of the task.

However, **do not use MDC values as an authorization source**. Audit/tracing metadata and security information have different contracts, trust roots, and lifecycles.

## 8. `ThreadLocal` is not an automatic "request scope"

`ThreadLocal<T>` stores values per **thread**, not per user or per request. On a server using a thread pool, one worker thread can handle many different requests over time.

Counterexample:

```java
// Should not be used as the default source of user identity.
private static final ThreadLocal<String> CURRENT_USER =
        new ThreadLocal<>();

void process(String userId) {
    CURRENT_USER.set(userId);
    doWork(); // Might throw an exception.
    // Forgot remove(): worker thread still holds userId for the next request.
}
```

If a task fails to clear `ThreadLocal`, the next request running on that same thread can see stale data. Conversely, tasks dispatched to a different executor **generally do not inherit that `ThreadLocal`** as expected.

When a library or framework forces thread-bound context, wrap the boundary explicitly:

```java
void process(String userId) {
    CURRENT_USER.set(userId);
    try {
        doWork();
    } finally {
        CURRENT_USER.remove();
    }
}
```

This cleans up context on the **current thread**, yet does not propagate context to other threads or continuation tasks. For complex async systems, prefer **explicit context passing** or an official framework-supported context propagation/scoping mechanism, backed by lifetime and cleanup tests.

**`InheritableThreadLocal` is not a general solution for thread pools**: threads can be reused rather than spawned fresh per request, so values copied at thread creation time do not reflect the current request.

## 9. DI container scopes and common misconceptions

When moving to Spring or another container, the core principles stay the same:

| Situation | Risk | Resolution |
| --- | --- | --- |
| Singleton bean has mutable `currentUser`/`currentTenant` field | Requests overwrite each other or retain stale data | Keep singletons stateless per request; pass parameters/context |
| Singleton directly injects a per-request stateful object | Scope mismatch or invalid-lifetime reference use | Design request-scoped dependency, provider/proxy, or pass parameters at the right boundary |
| Request-scoped proxy injected into singleton | Shared proxy resolves to different targets per request | Do not retain targets or context outside scope; understand resolution rules |
| Task executor uses a dependency valid only during the request | Worker runs after request scope closes | Pass snapshot, create suitable work scope, and manage lifecycle |
| Application-scoped HTTP client used concurrently | If client or mutable config isn't thread-safe, races occur | Choose concurrency-safe adapter or design synchronization/factory |
| Single session/transaction shared across requests | Cross-talk between transactions, state and cleanup bugs | Unit-of-work/session scoped to the task, never fixed inside a singleton |

### 9.1. Scoped proxies do not cure everything

A proxy lets a long-lived component invoke a dependency whose target is resolved for the active request. Yet that **does not permit** holding a reference to the target after scope ends, nor does it guarantee an async worker has an active request scope.

If business logic needs a user ID, passing an explicit value is usually simpler than forcing the business layer to pull a request-scoped security context through a provider. When proxies/providers are necessary, check contracts for resolution timing, access control, and cleanup.

### 9.2. Singleton speaks only to identity, not thread safety

A singleton bean is **one shared instance per container scope**. This does not guarantee:

- All of its fields are immutable.
- All dependencies it holds are thread-safe.
- All of its methods can be called concurrently.
- All transactions/connections are isolated.
- Every request automatically gets isolated user data.

**Design rules for services and adapters still require verification**, even when the container constructs the object graph cleanly.

## 10. Resource ownership and task lifetimes

In the Section 5 example, the composition root creates the executor and shuts it down explicitly. `NotificationService` borrows the injected `OutboundChannel` and does not close it after each delivery.

With real resources, additional constraints apply:

1. **Application-scoped resources:** HTTP clients, connection pools, or executors are closed by the owner after no tasks remain using them.
2. **Per-request/per-operation resources:** transactions or leases must be created, used, and closed in the proper scope. Do not hand a closed lease directly to a background task.
3. **Shutdown:** stop accepting new tasks, wait for or cancel running tasks per policy, then close the clients/pools those tasks depend on.
4. **Errors/timeouts:** a task throwing an exception must still clean up resources it owns. `Future.get()` throwing `TimeoutException` **does not cancel** the task automatically; callers need cancellation, shutdown, and monitoring policies.
5. **Do not close borrowed dependencies:** a consumer must never call `close()` on a shared client after finishing its own request.

```mermaid
flowchart LR
    Root["Composition root<br/>owner of shared resources"]
    Exec["ExecutorService"]
    S["NotificationService"]
    Ch["OutboundChannel"]
    W1["Task A<br/>snapshot A"]
    W2["Task B<br/>snapshot B"]

    Root --> Exec
    Root --> S
    Root --> Ch
    S -->|"borrows"| Ch
    Exec --> W1
    Exec --> W2
    W1 --> S
    W2 --> S
    Root -.->|"shutdown after tasks finish"| Exec
```

Proper teardown order matters just as much as creation order. Having a container manage a client does not automatically prove workers are done using it when the context closes.

## 11. Reviewing designs and tests in real projects

When reviewing a shared service, do the following:

1. **List instance fields:** which fields are stable dependencies; which hold tenant, user, request ID, transaction, or per-operation business data?
2. **Trace read/write paths:** which methods assign mutable state, which read it, and can two requests interleave?
3. **Check where objects are created:** how many instances does the composition root/container create? Shared across threads or single-request?
4. **Move per-request data to parameters:** build an immutable request snapshot at an authenticated boundary.
5. **Inspect underlying dependencies:** a service may be stateless, yet an unthread-safe mutable collaborator still causes races.
6. **Check async handoff points:** are `HttpServletRequest`, transactions, sessions, or short-lived contexts captured inside tasks?
7. **Establish ownership and cleanup:** who creates and stops executors/clients/pools? Do tasks finish before resources close?
8. **Write sequential and concurrent tests:** use distinct request data, thread-safe fakes, latches/futures, and order-independent assertions.
9. **Add integration tests:** verify context propagation, authorization, real backends, retries, cancellation, and load where applicable.

Warning patterns in code review:

```java
// Should not be placed in a singleton shared across multiple users:
private String currentTenantId;
private UserProfile activeUser;
private List<Order> currentCart;
private RequestContext lastRequest;
private Transaction currentTransaction;
```

These fields can be valid in an **appropriately scoped object** or a domain model with clear ownership. When they represent "the current request" inside a singleton, fix the data boundaries.

## 12. Misconceptions to avoid

**"Only one instance exists so it's safer."** No. A single instance shared across requests can increase the risk of overwritten state if it holds per-user mutable fields.

**"Use `volatile` to avoid mixing users."** No. Visibility does not guarantee each request reads its own value.

**"`final` makes the entire object thread-safe."** No. `final` only restricts reference reassignment or helps guarantee certain initialization properties; contents of referenced objects can still be mutable.

**"Request scope automatically propagates to all worker threads."** Cannot be assumed. A task running on another executor needs an explicit context propagation mechanism or snapshot.

**"`ThreadLocal` equals one user."** False. It binds to a thread, not a user identity. Thread pools reuse workers across many users.

**"Synchronizing every method is enough."** Some races may be prevented, yet issues remain around holding data too long, wrong scope choice, async handling, and unnecessary lock contention.

**"Providers/proxies automatically fix every scope mismatch."** No. They govern how a dependency is retrieved per context; callers must still ensure a valid active scope and avoid retaining targets afterward.

**"Test passing 100 times proves no races exist."** No. Concurrency tests increase confidence but cannot cover every interleaving. Eliminating shared mutable per-user state by design is the root fix.

**"Not storing user context in a singleton means caching is forbidden."** Not entirely. Multi-user caches must be designed with key partitioning, access control, TTL, and consistency. That is distinct from a `currentUser` field overwritten by every request.

## 13. Self-practice exercises

**Exercise 1 — Spot the bug.** A singleton `AccountService` has a `lastTenant` field assigned in `getAccount(tenantId, accountId)`. Another request can invoke the method mid-processing. Identify the risk and a safer way to pass the tenant.

**Exercise 2 — Use `volatile`?** Does changing `String currentUserId` to `volatile String currentUserId` guarantee Thread A will not send notifications with B's ID? Explain.

**Exercise 3 — Testing.** In `NotificationConcurrencyTest`, why use a thread-safe fake and why not assert event A always precedes B? Try adding more tenants and increasing `total`, while stating the limitations of stress tests.

**Exercise 4 — Async context.** An HTTP handler submits work and returns a response. The task holds a reference to a request-scoped object containing a session and user ID. Propose a safer snapshot and identify which data **should not** be passed to the worker.

**Exercise 5 — `ThreadLocal`.** An executor reuses a thread between requests A and B. Handler A calls `CURRENT_USER.set("A")` and forgets `remove()` on exception. What can happen to handler B? What cleanup pattern is mandatory when `ThreadLocal` must be used?

**Exercise 6 — Ownership.** A singleton `NotificationService` uses an HTTP client created by the composition root. The service calls `client.close()` in `finally` after each send, while another task is still running. Fix the closing responsibility and describe the shutdown order.

**Exercise 7 — Cache scope.** A system requires caching per-tenant data at application scope. Why is "swapping `HashMap` for `ConcurrentHashMap`" still insufficient? List criteria for keys, access control, TTL, and data consistency.

**Self-check hints:**

1. Singleton fields can be overwritten by other requests; pass `tenantId` along with authenticated request data per call instead of using `lastTenant` as current state.
2. No. `volatile` does not bind data to individual calls or combine a write and read into an atomic business unit.
3. The fake must not introduce races itself; task order is not guaranteed by the scheduler. Stress tests can uncover bugs but do not prove all schedules are valid.
4. Create an immutable snapshot containing minimal identifiers/work details from trusted sources; do not pass entire request/session/transaction objects, cookies, or unnecessary secrets; consider re-checking permissions.
5. Thread B can observe stale ID A; clear with `remove()` in `finally` and use proper context propagation when hopping threads.
6. The service only borrows the client; the owner stops accepting work, awaits/cancels tasks, then closes the client and executor per the designed dependency/lifecycle order.
7. Concurrent maps only support certain concurrent operations; you still need proper tenant/user keys, per-read authorization checks, eviction/TTL, consistency, and memory management policies.

## 14. Key takeaways

**Shared dependencies do not mean shared user data.** With DI, a composition root or container can instantiate a single `NotificationService` for the whole application; the service should hold appropriate collaborators while tenant ID, user ID, and per-operation details flow via **parameters or isolated snapshots**.

Under concurrency and asynchrony, prioritize **designs without shared mutable per-user state**, and test in plain Java with thread-safe fakes, `Future`s, and order-independent assertions. Pay attention to **scope, context propagation, authorization, ownership, and shutdown** before scaling up to a DI container; containers manage wiring, not fixing cross-user data sharing bugs.

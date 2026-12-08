# Proxies and the Difference Between the Received Reference and the Target Object

## 1. A Constructor Is Injected With a Reference, Yet That Reference May Not Be the Target

When learning **Dependency Injection (DI)** in plain Java, we typically picture a dependency like this:

```java
BookingStore store = new InMemoryBookingStore();
BookingService service = new BookingService(store);
```

Here `BookingService` receives the direct reference to `InMemoryBookingStore`. However, a **DI container** may supply the service with **a proxy** instead of directly providing the object that executes business operations (*target object*). A proxy is an intermediary object that receives calls from the consumer and performs an intermediate action before forwarding the call to the appropriate target.

```text
BookingService
    |
    | field BookingStore
    v
BookingStore Proxy
    |
    | forwards call when needed
    v
BookingStore Target
```

Core point:

> **The reference held by the consumer is a reference to the injected object. When a proxy is present, the injected object and the target can be two different instances.**

This does not break **constructor injection**. The constructor still receives a dependency matching the right contract and does not need to know who created it. The difference lies in **method-call behavior, object identity, initialization timing, and target scope**.

This lesson belongs to the **DI Containers** chapter of the **DEPENDENCY_INJECTION** module. The module helps you understand **Dependency Injection** and **Inversion of Control (IoC)** to separate *using dependencies* from *creating and wiring objects*, and practice **constructor injection, composition roots, scope/lifecycle management, and plain Java testing** before moving to DI containers. Although proxies are typically created by containers or AOP libraries, we will build a **JDK dynamic proxy** in plain Java to observe exactly what happens.

## 2. Distinguishing Proxy, Target, Contract, and Consumer

A design involving a proxy typically has four roles:

| Role | In the Booking Example | Responsibility |
| --- | --- | --- |
| **Consumer** | `BookingService` | Uses persistence behavior without directly managing proxy/target. |
| **Contract** | `BookingStore` | Describes the operations the consumer needs. |
| **Proxy** | An object implementing `BookingStore`, created via `java.lang.reflect.Proxy` | Receives calls, may log/intercept/select target, and forwards. |
| **Target** | `InMemoryBookingStore` | Executes the example's real persistence operations. |

A proxy can sit in front of a target for several reasons:

- **Lazy initialization:** defers creating the target until first use.
- **Scope:** allows a long-lived proxy reference while resolving targets per request/session or other scope.
- **AOP / interceptors:** applies cross-cutting behavior around calls such as transaction management, authorization checks, or metrics.
- **Remote proxy / client abstraction:** hides part of remote-call mechanics behind a contract. Remember that remote calls have different failure modes, latency, and data characteristics from local calls.
- **Decorator-like behavior:** adds logging, caching, or access control behind a well-defined contract.

**Not every dependency injected by a container is a proxy.** A container may pass the real instance directly, or supply proxies in certain configured situations; how proxies are created, their limitations, and when targets are bound depend on the framework and configuration.

**Not every proxy is lazy.** A proxy may already have its target ready upon creation and merely intercept calls for AOP. Conversely, a request-scoped proxy can resolve **different targets** across different requests rather than caching a single target.

## 3. Object Graph: Two Nodes Instead of One

With direct injection, the object graph simplifies to:

```mermaid
flowchart LR
    ROOT["Composition root"]
    SERVICE["BookingService #1"]
    TARGET["InMemoryBookingStore #1"]
    ROOT -. "new + inject" .-> SERVICE
    ROOT -. "new" .-> TARGET
    SERVICE -->|"field: store"| TARGET
```

When a proxy is present:

```mermaid
flowchart LR
    ROOT["Composition root / container"]
    SERVICE["BookingService #1"]
    PROXY["BookingStore proxy #1"]
    TARGET["InMemoryBookingStore target #1"]
    ROOT -. "inject proxy" .-> SERVICE
    ROOT -. "create/register" .-> PROXY
    SERVICE -->|"field: store"| PROXY
    PROXY -. "delegates on call" .-> TARGET
```

Differences:

1. `BookingService.store` points to the **proxy**, not necessarily to `InMemoryBookingStore`.
2. The proxy has its **own instance identity**. Two objects can both implement `BookingStore` without being the same reference.
3. The target might **not exist yet** when the consumer is constructed, or may be **re-resolved by scope** at invocation time.
4. The dashed "delegates" line in the diagram can be a **dynamically resolved relationship**; the proxy does not necessarily hold a fixed field pointing to one target.

### Distinguishing Reference Direction From Call Flow

An object graph describes who holds a reference to whom. **Call flow** describes which steps a method execution passes through. With a lazy proxy, `BookingService` has a reference edge to the proxy right after its constructor runs, yet the first call triggers creating the target.

```mermaid
sequenceDiagram
    participant Root as Composition root
    participant Service as BookingService
    participant Proxy as BookingStore Proxy
    participant Target as InMemoryBookingStore

    Root->>Proxy: Create proxy
    Root->>Service: new BookingService(proxy)
    Note over Service,Target: Target may not be created yet
    Service->>Proxy: markConfirmed("B-101")
    Proxy->>Target: Create target if needed
    Proxy->>Target: markConfirmed("B-101")
    Target-->>Proxy: Done
    Proxy-->>Service: Done
```

Do not draw an arrow "`BookingService -> Target`" and conclude the service received the target directly if the constructor was actually given a proxy.

## 4. Identity and Types: `==`, `equals`, `getClass`, `instanceof`

Distinguish **contract type** from **instance identity**.

```java
BookingStore proxy = /* object implementing BookingStore */;
BookingStore target = /* real object */;
```

If they are indeed two separate instances:

- `proxy == target` returns `false`.
- Both can be used through the `BookingStore` type.
- `proxy.getClass()` may be a dynamically generated proxy class, not `InMemoryBookingStore.class`.
- `proxy.equals(target)` **has no fixed result across all frameworks**; it depends on the proxy/target's `equals` contract.
- `hashCode()` and `toString()` may also be handled differently by proxies; do not treat them as a way to "unwrap" a proxy to get the target.

| Check | What Does It Answer? | What to Avoid |
| --- | --- | --- |
| `proxy == target` | Are they the exact same object by reference identity? | Do not use `equals` instead of `==` when checking identity. |
| `proxy instanceof BookingStore` | Does the proxy satisfy the `BookingStore` type contract? | Do not infer that the proxy is an `InMemoryBookingStore`. |
| `proxy.getClass()` | The runtime class of the **proxy**. | Do not assume it equals the target's class. |
| `Proxy.isProxyClass(proxy.getClass())` | Is this a **JDK dynamic proxy class**? | Do not use it to detect *all* kinds of proxies; subclass-based proxies will not necessarily be recognized. |
| `proxy.equals(other)` | Equality per the implementation-defined policy. | Do not infer target identity or scope from the result. |

An important design rule: **consumers should depend on contracts**, not cast dependencies down to implementation classes to invoke specific methods:

```java
// Fragile if the injected store is a JDK proxy:
InMemoryBookingStore concrete = (InMemoryBookingStore) store;
```

A JDK dynamic proxy created from the `BookingStore` interface is **not** an instance of `InMemoryBookingStore`, so the cast above can throw `ClassCastException`. If a consumer needs specific behavior, review the contract it genuinely requires rather than relying on an implementation class.

## 5. Two Common Mechanisms: Interface Proxies and Subclass Proxies

### 5.1. JDK Dynamic Proxy

The JDK's `java.lang.reflect.Proxy` can generate an object **implementing one or more interfaces**. An `InvocationHandler` receives method calls and decides how to handle or forward them:

```java
BookingStore proxy = (BookingStore) java.lang.reflect.Proxy.newProxyInstance(
        BookingStore.class.getClassLoader(),
        new Class<?>[] { BookingStore.class },
        handler);
```

This is the technique used in the runnable example in section 6. For a JDK dynamic proxy created from an interface like above:

- The proxy object implements `BookingStore`.
- The proxy object **does not inherit from** `InMemoryBookingStore`.
- Calls to interface methods enter `InvocationHandler`.
- Casting to a concrete implementation class is **invalid** if that class is not part of the proxy's type.

### 5.2. Subclass-Based Proxy

Some libraries/containers can generate proxies as **subclasses** of the target class. In that case `instanceof TargetClass` can be true, yet this **does not turn the proxy and target into a single instance**. Subclass-based proxying is subject to Java language constraints—for example, `final` classes cannot be subclassed, and `final`/`private` methods cannot be overridden normally to intercept calls.

**Tool-dependent details:** initialization, method interception capabilities, constructor/field handling, and target instantiation of subclass proxies depend on the framework. Do not infer from a JDK dynamic proxy example that every container constructs proxies that way.

### 5.3. Choosing What Type to Inject

A constructor signature like:

```java
BookingService(BookingStore store)
```

is typically more flexible than a constructor requiring a concrete class:

```java
BookingService(InMemoryBookingStore store)
```

when the system uses **interface-based proxies**. However, creating an interface solely "to get a proxy" without expressing a genuine need is not always good design either. From the **Dependency Inversion Principle (DIP)** perspective, the contract should reflect the behavior the consumer needs; from the container perspective, the injected type must be compatible with the proxying mechanism in use.

## 6. Complete Plain Java: Consumer Receives a Proxy, Target Created Only on First Use

We will illustrate a **lazy proxy that caches one target**. The example has clearly observable traits:

1. The composition root creates the proxy and injects it into `BookingService`.
2. Right after wiring, the number of targets actually created is still **0**.
3. Calling `confirm(...)` goes through the proxy, causing the factory to create the target **once**.
4. Calling `isConfirmed(...)` continues using the **same target**.
5. `proxy == target` is **false** even while business methods work normally.

Save the entire code below into **`Main.java`**, using **JDK 11 or higher**, with no DI container or framework.

```java
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.HashSet;
import java.util.Objects;
import java.util.Set;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;
import java.util.function.Supplier;

public class Main {
    // Contract the consumer actually needs.
    public interface BookingStore {
        void markConfirmed(String bookingId);
        boolean isConfirmed(String bookingId);
    }

    // Target performing actual storage behavior.
    static final class InMemoryBookingStore implements BookingStore {
        private final Set<String> confirmed = new HashSet<>();

        @Override
        public void markConfirmed(String bookingId) {
            confirmed.add(bookingId);
        }

        @Override
        public boolean isConfirmed(String bookingId) {
            return confirmed.contains(bookingId);
        }
    }

    // Consumer does not distinguish a proxy from a direct target.
    static final class BookingService {
        private final BookingStore store;

        BookingService(BookingStore store) {
            this.store = Objects.requireNonNull(store, "store");
        }

        void confirm(String bookingId) {
            if (bookingId == null || bookingId.isBlank()) {
                throw new IllegalArgumentException("bookingId không hợp lệ");
            }
            store.markConfirmed(bookingId);
        }

        boolean isConfirmed(String bookingId) {
            return store.isConfirmed(bookingId);
        }
    }

    // This handler caches one target once created successfully.
    static final class LazyStoreHandler implements InvocationHandler {
        private final Supplier<? extends BookingStore> factory;
        private final boolean trace;
        private volatile BookingStore target;

        LazyStoreHandler(Supplier<? extends BookingStore> factory,
                         boolean trace) {
            this.factory = Objects.requireNonNull(factory, "factory");
            this.trace = trace;
        }

        private BookingStore target() {
            BookingStore current = target;

            if (current == null) {
                synchronized (this) {
                    current = target;
                    if (current == null) {
                        current = Objects.requireNonNull(
                                factory.get(), "factory trả về null");
                        target = current;
                    }
                }
            }

            return current;
        }

        @Override
        public Object invoke(Object proxy, Method method, Object[] args)
                throws Throwable {
            // In this example: Object methods use proxy identity,
            // avoiding creating the target just for equals/hashCode/toString.
            if (method.getDeclaringClass() == Object.class) {
                switch (method.getName()) {
                    case "equals":
                        return proxy == args[0];
                    case "hashCode":
                        return System.identityHashCode(proxy);
                    case "toString":
                        return "LazyBookingStoreProxy";
                    default:
                        throw new IllegalStateException("Object method lạ");
                }
            }

            if (trace) {
                System.out.println("Proxy chuyển tiếp: " + method.getName());
            }

            try {
                return method.invoke(target(), args);
            } catch (InvocationTargetException failure) {
                // Do not expose the reflection wrapper layer to the consumer.
                throw failure.getCause();
            }
        }
    }

    // Factory creates a proxy reference, without creating the target yet.
    static BookingStore newLazyProxy(
            Supplier<? extends BookingStore> factory, boolean trace) {
        InvocationHandler handler = new LazyStoreHandler(factory, trace);

        return (BookingStore) Proxy.newProxyInstance(
                BookingStore.class.getClassLoader(),
                new Class<?>[] { BookingStore.class },
                handler);
    }

    public static void main(String[] args) {
        // COMPOSITION ROOT: chooses how dependencies are supplied.
        AtomicInteger creations = new AtomicInteger();
        AtomicReference<InMemoryBookingStore> actualTarget =
                new AtomicReference<>();

        BookingStore received = newLazyProxy(() -> {
            creations.incrementAndGet();
            System.out.println("Tạo target thật");
            InMemoryBookingStore created = new InMemoryBookingStore();
            actualTarget.set(created);
            return created;
        }, true);

        BookingService service = new BookingService(received);

        System.out.println("Số target sau wiring: " + creations.get());
        System.out.println("Tham chiếu là JDK proxy? "
                + Proxy.isProxyClass(received.getClass()));

        service.confirm("B-101");
        System.out.println("Đã xác nhận? " + service.isConfirmed("B-101"));

        System.out.println("Số target sau sử dụng: " + creations.get());
        System.out.println("Proxy == target? "
                + (received == actualTarget.get()));
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 Main.java
java Main
```

Expected output:

```text
Số target sau wiring: 0
Tham chiếu là JDK proxy? true
Proxy chuyển tiếp: markConfirmed
Tạo target thật
Proxy chuyển tiếp: isConfirmed
Đã xác nhận? true
Số target sau sử dụng: 1
Proxy == target? false
```

### Reading the Log Lines in Order

- `newLazyProxy(...)` creates the **proxy** without executing the factory lambda.
- `new BookingService(received)` gives the consumer a **valid reference** to `BookingStore`.
- `Proxy.isProxyClass(...)` confirms the received reference is a **JDK dynamic proxy**, without requiring access to the target.
- `service.confirm(...)` calls `store.markConfirmed(...)`. The handler logs the call, creates the target, and forwards the method.
- `service.isConfirmed(...)` forwards through the proxy without creating another target because the handler cached the instance.
- `received == actualTarget.get()` returns `false`: the injected reference and the target object are two distinct objects.

**Academic note:** `creations` counts how many times the factory ran, not the total number of objects in the JVM. The example uses `AtomicReference` solely to observe the target from demo code; in real applications, consumers should not rely on "unwrapping a proxy" to access implementations.

### Why Do `volatile` and `synchronized` Appear Together?

The handler uses **double-checked locking** to avoid creating **multiple targets successfully** when multiple threads invoke the proxy concurrently for the first time:

- `volatile` guarantees proper publication and visibility of the `target` reference under the Java Memory Model.
- `synchronized` lets only one thread enter the factory-execution block at a time.
- Re-checking `target == null` inside the lock prevents re-creation when another thread has just finished initializing it.

However, **thread-safe initialization does not make the target itself thread-safe**. `InMemoryBookingStore` uses a `HashSet`, which is only illustrative for single-threaded sequential runs. If shared across concurrent requests in a web server, separate data-store design and concurrency policies are needed.

### What If the Factory Throws an Error?

In the example, the handler assigns `target` only after the factory returns a non-null object. If the factory fails, `target` remains null and a subsequent call may **retry creating it**. That is a policy of **this illustrative snippet**, not a universal rule for DI containers. A container might cache the failure, recreate, fail the scope, or apply other behavior.

Any factory that opened resources and then failed **before returning the object** must clean up those unhanded resources itself; the proxy cannot close an object it never received.

## 7. Testing Proxies in Plain Java: Reference, Target, and Creation Timing

Add the following class **outside `Main`**, in the same `Main.java` file from section 6. The test verifies that injection does not create the target, the first call creates the target, subsequent calls reuse the target, and `equals` in **this illustrative proxy** follows the identity rule defined in the handler.

```java
class ProxySemanticsTest {
    public static void main(String[] args) {
        java.util.concurrent.atomic.AtomicInteger creations =
                new java.util.concurrent.atomic.AtomicInteger();
        java.util.concurrent.atomic.AtomicReference<Main.InMemoryBookingStore>
                target = new java.util.concurrent.atomic.AtomicReference<>();

        Main.BookingStore proxy = Main.newLazyProxy(() -> {
            creations.incrementAndGet();
            Main.InMemoryBookingStore store =
                    new Main.InMemoryBookingStore();
            target.set(store);
            return store;
        }, false);

        Main.BookingService service = new Main.BookingService(proxy);

        if (creations.get() != 0) {
            throw new AssertionError("Target bị tạo trước khi dùng");
        }
        if (!java.lang.reflect.Proxy.isProxyClass(proxy.getClass())) {
            throw new AssertionError("Không nhận được JDK proxy");
        }
        if (!proxy.equals(proxy)
                || proxy.hashCode() != System.identityHashCode(proxy)
                || !"LazyBookingStoreProxy".equals(proxy.toString())) {
            throw new AssertionError("Object methods của proxy không đúng");
        }
        if (creations.get() != 0) {
            throw new AssertionError(
                    "Object methods không nên ép tạo target trong ví dụ");
        }

        service.confirm("B-TEST");

        if (creations.get() != 1 || target.get() == null) {
            throw new AssertionError("Target chưa được tạo đúng một lần");
        }
        if (!service.isConfirmed("B-TEST") || creations.get() != 1) {
            throw new AssertionError(
                    "Proxy không chuyển tiếp hoặc không cache target");
        }
        if (proxy == target.get() || proxy.equals(target.get())) {
            throw new AssertionError("Proxy và target bị nhầm danh tính");
        }

        boolean invalidInputRejected = false;
        try {
            service.confirm("  ");
        } catch (IllegalArgumentException expected) {
            invalidInputRejected = true;
        }
        if (!invalidInputRejected) {
            throw new AssertionError("Service bỏ qua kiểm tra đầu vào");
        }

        System.out.println("PASS: proxy, target, identity và lazy cache");
    }
}
```

Run:

```bash
javac -encoding UTF-8 Main.java
java ProxySemanticsTest
```

Expected output:

```text
PASS: proxy, target, identity và lazy cache
```

The test above verifies the **proxy implementation written by this lesson itself**. It does **not** prove every framework's proxy shares the same `equals` rules, target-caching behavior, or error handling. When using a real container, check the container's documented behavior and write tests at the boundaries that need guarantees.

## 8. Scoped Proxy: One Stable Reference, Multiple Targets by Context

The lazy proxy in section 6 caches **one target** after first initialization. Not every proxy works like that. Another common case is a **scoped proxy**.

Suppose `BookingService` lives for the entire application, while `RequestAuditContext` holds information for **each HTTP request**. Injecting a `RequestAuditContext` instance directly into a singleton service risks holding request data beyond its proper lifetime. A scoped proxy lets the service keep a stable reference while **looking up the target for the active request** whenever needed.

```mermaid
flowchart TD
    SERVICE["BookingService #1<br/>long-lived"]
    PROXY["RequestAuditContext Proxy #1<br/>injected reference"]
    REQ1["Request A / scope A"]
    REQ2["Request B / scope B"]
    TA["RequestAuditContext target A"]
    TB["RequestAuditContext target B"]

    SERVICE -->|"field: auditContext"| PROXY
    PROXY -. "when running in A" .-> TA
    PROXY -. "when running in B" .-> TB
    REQ1 -. "activates scope" .-> TA
    REQ2 -. "activates scope" .-> TB
```

Comparison table:

| Moment | Reference Held by Consumer | Resolved Target |
| --- | --- | --- |
| Wiring the singleton service | `RequestAuditContext proxy #1` | May have no target for any request yet. |
| Processing request A | **Same** proxy #1 | `target A` belonging to request A. |
| Processing request B | **Same** proxy #1 | `target B` belonging to request B. |
| Outside a valid request scope | Still proxy #1 | May throw "no active scope" depending on framework. |

**Important property:** `proxy == proxy` remains true across calls because it is the same reference. Yet `target A != target B` can be true. Do not memorize "a proxy always has a single target"; that is **not true for every scoped proxy**.

### How Does a Lazy Proxy Differ From a Scoped Proxy?

- **Lazy + cache once:** defers creating one target; thereafter usually forwards to that same instance.
- **Scoped proxy:** selects target according to the **current scope context**; may have multiple targets across requests.
- **AOP proxy:** executes interceptors around methods; may attach to a stable target or combine with scoping/laziness.
- **Mechanisms can be combined** in a container, yet you must read the specific configuration to know creation timing, lookup rules, and target cleanup.

When asynchronous processing, callbacks, or thread switching occur, request context does not always propagate automatically across execution threads. A scoped proxy does not guarantee context propagation on its own. Without an active request scope, calls may fail or use the wrong context if context management is incorrect.

## 9. AOP Proxies: Same Contract, Different Call Behavior

A frequent reason containers provide proxies is **cross-cutting concerns**: transactions, authorization, metrics, caching, logging, or retries.

A flow might look like:

```mermaid
sequenceDiagram
    participant Caller as Controller
    participant Proxy as BookingService Proxy
    participant Advice as Transaction / Security Advice
    participant Target as BookingService Target
    participant Repo as BookingRepository

    Caller->>Proxy: confirm(bookingId)
    Proxy->>Advice: Check / start context
    Advice->>Target: confirm(bookingId)
    Target->>Repo: save(...)
    Repo-->>Target: Result
    Target-->>Advice: Result
    Advice-->>Proxy: Commit / finish
    Proxy-->>Caller: Result
```

This is a **conceptual model** of proxy-based interception; it does not imply every container executes this exact call stack. Actual behavior depends on interceptors, advice ordering, transaction managers, and whether exceptions occur.

### Crucial Difference: Calling Through the Proxy vs. Self-Invocation Inside the Target

Suppose a target has two methods:

```java
class BookingOperations {
    void confirm() {
        finalizeBooking(); // Calls via this, bypassing the outer proxy.
    }

    void finalizeBooking() {
        // Example: this method's interceptor is configured only on the proxy.
    }
}
```

With **external proxy-based AOP**, a call from the target itself to `this.finalizeBooking()` can **bypass interceptors** applied to calls entering via the proxy. This is the *self-invocation* issue. Do not assume from an annotation on a method that every call path to it passes through a proxy.

How to handle it depends on design goals:

- Determine which **public entry points** need transactions or policies wrapped around them.
- Move the intercepted operation into a collaborator with its own contract and invoke it through an injected dependency if that makes sense.
- Or use an interception mechanism not relying solely on external proxies (if supported by the framework and genuinely needed).

Do not self-inject your own proxy or query a global container from domain/services just to make an annotation take effect without revisiting responsibility boundaries. **Interception is a framework feature, not a default guarantee of DI.**

## 10. What Can a "Real Target" Change in Failures and Lifecycles?

When a container supplies a proxy, **a consumer's constructor can succeed while the target is not yet created or ready**.

| State | What Can Actually Be Guaranteed | What Not to Infer |
| --- | --- | --- |
| Consumer constructor receives non-null proxy | A dependency of matching type was supplied. | The target is already created or external APIs connected cleanly. |
| Proxy was created | Proxy infrastructure can handle calls per its contract. | Every target across every scope already exists. |
| First call forwarded successfully | The target for that call processed successfully. | Later calls or other requests will always succeed. |
| Scope ends | Scope manager may close target/resources per contract. | Consumer has permission to close shared resources itself. |

### Fail-Fast vs. Deferred Failures

If the target is created lazily, constructor/factory failures of the target can shift from startup to the first call. With scoped proxies, "no active request scope" errors can occur **even though the proxy injected cleanly**. With AOP proxies, errors from security/transaction interceptors can occur **before the target ever receives the call**.

Hence, the application starting successfully **is not enough to prove every dependency behind proxies is ready**. For critical features, you may need early configuration validation, readiness checks, or intentional warm-up.

### Who Owns the Target and Who Closes Resources?

Receiving a proxy does not mean a service owns the right to close the target. A container or scope manager may be responsible for managing the target's lifecycle. If the target wraps a shared connection pool, closing it inside one consumer breaks other consumers. If a factory opens files/sockets and then fails **before returning an instance**, the factory must clean up unhanded resources itself; you cannot rely on a proxy to close an object that was never created successfully.

**Proxies do not automatically solve transactions, retries, thread safety, or ownership.** A proxy is a call-dispatch mechanism; policies ensuring correctness must be designed and configured explicitly.

## 11. Testing Business Logic Differs From Testing Proxy Behavior

Two testing levels must be kept distinct:

### 11.1. Unit Testing Consumers Directly With Fakes

If you only want to verify that `BookingService.confirm(...)` calls the repository properly, pass a fake `BookingStore` directly into the constructor:

```java
// Conceptual example; can be placed in a separate Java test.
final class RecordingStore implements Main.BookingStore {
    String lastBookingId;

    @Override
    public void markConfirmed(String bookingId) {
        lastBookingId = bookingId;
    }

    @Override
    public boolean isConfirmed(String bookingId) {
        return bookingId.equals(lastBookingId);
    }
}

RecordingStore fake = new RecordingStore();
Main.BookingService service = new Main.BookingService(fake);
service.confirm("B-303");

if (!"B-303".equals(fake.lastBookingId)) {
    throw new AssertionError("Service did not call store properly");
}
```

This tests the **consumer contract** without needing a proxy or DI container. You can reuse the real service with a fake because constructor injection separated using dependencies from creating them.

### 11.2. Testing Proxies/Containers at the Integration Boundary

If what you want to prove is that transactions are applied, request scope selects the right target, or security advice intercepts calls, test the **call path passing through the framework's real proxy**. A unit test running only `new BookingService(fake)` cannot prove container advice executed.

Questions needing dedicated tests:

- Does the consumer receive a **proxy or direct target** under the current configuration?
- Do calls from controllers through the proxy trigger transactions/security/caching as expected?
- Does self-invocation go through interceptors under the chosen mechanism?
- Do two requests receive properly scoped targets with isolated state?
- How are missing-scope or target-creation errors handled?
- Are target resources closed when the scope/container ends?

Do not turn every unit test into a heavy container test. **Test business logic against contracts in plain Java** and **test wiring/proxies/lifecycles at appropriate boundaries**.

## 12. Common Mistakes When Reasoning About Proxies in DI Containers

| Mistake | Consequence | Accurate View / Fix |
| --- | --- | --- |
| "The constructor received the dependency, so it's the real target." | Debugging the wrong object and creation timing. | Check contracts, proxy mechanism, and container scope. |
| "Proxy and target share `==`." | Broken identity comparisons, wrong cache keys. | `==` is true only for the **same instance**; a proxy is usually a separate object. |
| "`getClass()` must equal the implementation class." | Code rejects valid dependencies or fails casts. | Rely on interface contracts; do not require runtime class to match target class. |
| "`Proxy.isProxyClass` detects every proxy." | Misses subclass proxies or other techniques. | That method only recognizes JDK dynamic proxy classes. |
| "A JDK dynamic proxy can be cast to any implementation." | `ClassCastException` when casting an interface proxy to target class. | Inject the appropriate interface; if class proxies are needed, understand framework limits. |
| "A proxy always caches a single target." | State leakage or stale state when target is per-request. | Distinguish lazy shared proxies from scoped proxies. |
| "Singleton proxy means singleton target." | Request data scopes get misunderstood. | Inspect both **proxy scope** and **target scope**. |
| "Target calls to `this.method()` always trigger advice." | Skipped transactions/security in proxy-based AOP. | Analyze whether the call path passes through the proxy. |
| "Injecting the proxy proves infrastructure is healthy." | Failures appear only on the first request. | Validate config/readiness and run runtime tests. |
| "`equals` or `toString` always forwards to the target." | Relies on unstable behavior across proxy frameworks. | Follow the proxy's contract; do not infer identity from them. |
| "The proxy closes the target automatically when the consumer finishes." | Premature resource closure or resource leaks. | Clarify lifecycle owners and scopes. |
| "With a proxy, concurrency doesn't need attention." | Stateful targets can race even when proxy creation is thread-safe. | Evaluate thread safety of proxy, selector, and target alike. |
| "If an annotation is present, every call is intercepted." | Inconsistent behavior between direct and proxied calls. | Test actual call paths and understand interception limits. |

## 13. Procedure for Diagnosing a Proxy-Related Bug

When encountering "injection succeeded yet method call fails" or "annotation has no effect," inspect in order:

1. **Determine what the consumer actually received.** Does the constructor ask for an interface or class? Is the runtime object a JDK proxy, subclass proxy, or direct target?
2. **Determine where the proxy was created.** Did the composition root/container register a proxy? Are there multiple application contexts or containers?
3. **Separate proxy scope from target scope.** Is the proxy shared across consumers? Is the target created once, per request, or per access?
4. **Trace the call path.** Did the call enter from a controller through the proxy, or is it self-invocation inside the target?
5. **Check target creation timing.** Did the failure happen at startup, first use, or when a new request scope began?
6. **Check method contracts.** Was the call made through a proxy-supported interface? Does the class/method hit `final`/`private` limits of the proxy type in use?
7. **Check interceptor configuration.** Where and under what conditions do advice/transactions/security actually apply?
8. **Check identity and equality.** Does code use `==`, casts, or `getClass() == ...` in fragile ways to distinguish implementations?
9. **Check lifecycle/ownership.** Did someone close a shared target, hold a target past its scope, or use a proxy outside an active scope?
10. **Test at the right level.** Unit-test consumers with fakes; integration-test proxy/scope/container paths when proving interception.

A good bug description is: "`BookingService` received a singleton `BookingStore` proxy, yet when executing outside a request scope the proxy cannot resolve a target," rather than "DI failed to inject `BookingStore`." The first statement pinpoints that **the reference existed while target resolution failed**.

## 14. Practice Exercises

### Exercise 1 — Counting Instances and Predicting Logs

With `Main.java` in section 6, predict:

- Number of targets after `new BookingService(received)`.
- Which statement triggers target creation first?
- Number of factory runs after two business calls.
- Result of `received == actualTarget.get()`.

Explain why constructor injection remains valid even when the target does not yet exist at wiring time.

### Exercise 2 — Interface Access vs. Casting

In `Main.main()`, evaluate:

```java
boolean viaContract = received instanceof BookingStore;
boolean isConcrete = received instanceof InMemoryBookingStore;
```

What are the expected results with the **JDK dynamic proxy** in this lesson? What could change if a framework uses a **subclass proxy**? Why should consumers still be written against appropriate contracts?

### Exercise 3 — Deferred Errors

Change the factory inside `newLazyProxy(...)` to a lambda throwing `IllegalStateException("Cannot create store")`. When creating the proxy and service, has the exception appeared yet? Which call makes it appear? If called again, does the illustrative wrapper retry creation?

### Exercise 4 — Comparing Lazy and Scoped

Draw a diagram for a singleton service receiving a `RequestContext` proxy. Request A and B use the same proxy reference yet must have two scoped targets. Indicate where `proxy == proxy` is true, `targetA == targetB` is false, and where the target cannot be resolved.

### Exercise 5 — AOP Call Paths

A target has `confirm()` calling `this.audit()`. The audit interceptor operates only on calls entering through the outer proxy. Compare `controller -> proxy.audit()` and `controller -> proxy.confirm() -> target.this.audit()`. What makes them differ and at what boundary should you test?

### Exercise 6 — Testing at the Right Layer

Classify the following goals into **plain Java unit tests** or **integration tests with real proxies/containers**:

- `BookingService` rejects blank `bookingId`.
- `BookingService` invokes `BookingStore.markConfirmed` with the right ID.
- The call is wrapped in a transaction per AOP configuration.
- Two requests receive properly scoped targets.
- Lazy target creation errors appear only on first use.
- The container closes the target when the scope ends.

### Self-Check Hints

- **Exercise 1:** zero targets right after wiring; the first `markConfirmed` call creates the target; two calls reuse one cached target; `proxy == target` is `false`.
- **Exercise 2:** `received instanceof BookingStore` is `true`, whereas `received instanceof InMemoryBookingStore` is `false` in the JDK proxy example. A subclass proxy can be an instance of the target class, yet does not share identity with the separate target behind it.
- **Exercise 3:** the error has not appeared in the consumer's constructor; it appears on the first business call needing the target. Because the handler does not cache failures, the next call can retry the factory.
- **Exercise 4:** the proxy stays stable while the target depends on scope; outside a valid scope it can throw when resolving the target per container mechanisms.
- **Exercise 5:** direct calls through the proxy can trigger interceptors; self-invocation via `this` typically bypasses proxy-based advice on internal methods.
- **Exercise 6:** the first two belong in unit tests; requirements for transactions, request scopes, and lifecycle cleanup must be tested against real mechanisms; lazy timing can be tested in plain Java as in section 7 and should also be tested with the container if relying on container configuration.

**Takeaways:** in systems with a DI container, **the injected reference** can be a **proxy**, while the **target** has a different identity, initialization timing, and lifecycle. With a lazy proxy, the target may appear on first use; with a scoped proxy, the target can vary per request; with an AOP proxy, whether calls go through the proxy determines whether interceptors run. Keep consumers depending on clear contracts, analyze the object graph accurately, test business logic and container mechanics separately, and manage scopes/resources under proper ownership.

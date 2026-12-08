# Proxies and Actual Runtime Types Differing from Expectations

## 1. Situation: Injection Succeeds, Yet the Object "Does Not Look Like" the Implementation

When learning **Dependency Injection (DI)**, we usually start with constructor injection and a composition root:

```java
BookingStore store = new InMemoryBookingStore();
BookingService service = new BookingService(store);
```

If the service directly receives `InMemoryBookingStore`, the object it holds is the exact implementation that was created. However, when using a **DI container**, injection may supply the service with a **proxy**—a representative object implementing a compatible contract that intercepts method calls and forwards them to a **target object** according to a specific policy.

The symptoms then are easy to misunderstand:

- `store instanceof BookingStore` is `true`, yet `store.getClass()` is not `InMemoryBookingStore.class`.
- `(InMemoryBookingStore) store` may throw a `ClassCastException`.
- The container reports an error when a constructor requests a **concrete implementation type**, even though a bean implementing the corresponding interface exists.
- The application starts up successfully, yet the first call through the proxy reveals a target-creation failure.
- Two requests pass through **the exact same proxy reference**, yet receive **different targets**.
- A method with a transaction/security annotation runs properly when called externally, yet fails to behave as expected when called via `this` inside the target.

**Do not jump to concluding "DI injected the wrong object."** The container may have supplied an object completely valid under the **contract**; the issue is that code is expecting the **runtime class, identity, initialization timing, or lifetime** of that object to match the target.

This lesson belongs to the **DI Diagnostics** chapter in the **DEPENDENCY_INJECTION** module. The module's goal is learning **Dependency Injection and Inversion of Control (IoC)** to separate using dependencies from creating/wiring objects; practicing **constructor injection**, **composition root**, **scope and lifecycle**, and testing in **plain Java** before extending to DI containers. Here, we use JDK tools to reproduce errors and establish a diagnostic workflow applicable when working with frameworks.

> **Goal:** Faced with a proxy-related error, distinguish **compile-time requested type**, **runtime class of the injected reference**, **the actual target executing the call**, and **the policy selecting the target by scope/timing**.

## 2. Four Concepts to Separate Before Debugging

During a run involving a proxy, explicitly name four things:

| Concept | Example | Question to Answer |
| --- | --- | --- |
| **Injection point / required type** | Parameter `BookingService(BookingStore store)` | Which **type** does the consumer request? |
| **Injected object / proxy** | A JDK proxy implementing `BookingStore` | Which **object does the consumer actually hold a reference to**? |
| **Target object** | `InMemoryBookingStore` | Which object executes the final persistence logic? |
| **Target-resolution policy** | Lazy, singleton, request scope, AOP chain | **When** and **under what conditions** does the proxy obtain/select the target? |

Simple object graph diagram:

```mermaid
flowchart LR
    ROOT["Composition root / DI container"]
    SERVICE["BookingService #1"]
    PROXY["BookingStore proxy #1"]
    TARGET["InMemoryBookingStore target #1"]

    ROOT -. "creates/registers" .-> PROXY
    ROOT -. "injects" .-> SERVICE
    SERVICE -->|"field store"| PROXY
    PROXY -. "resolves on call" .-> TARGET
```

**Note on arrows:** the `BookingService -> proxy` edge is a **retained reference**. The `proxy -> target` edge may merely be a **call-time delegation relationship**: the target might not exist yet, might be created once, or might change per scope. Do not infer from this simple diagram that every proxy holds a fixed field pointing to a single target.

### The Received Reference Is Not Necessarily the Target

```java
// Conceptual example:
BookingStore injected = obtainProxyFromContainer();
BookingStore actualTarget = resolveTargetForCurrentScope();

boolean sameObject = injected == actualTarget;
```

If proxy and target are two separate objects, `sameObject` evaluates to `false`. However, these function names merely illustrate the concept: **there is no universal standard JDK API across all containers** to "extract the target," and trying to unwrap proxies inside business code is usually a sign of broken boundaries.

What matters is not whether the service can extract the target; what matters is that the service **does not need** to extract the target when the contract is designed properly.

## 3. Static Type, Runtime Type, and Target Type Are Not Identical

Suppose the business interface is:

```java
interface BookingStore {
    boolean markConfirmed(String bookingId);
}
```

The service receives it:

```java
final class BookingService {
    private final BookingStore store;

    BookingService(BookingStore store) {
        this.store = java.util.Objects.requireNonNull(store);
    }
}
```

There are three layers of information:

1. **Static type at injection point:** `BookingStore`. The compiler only needs an object assignable to this type.
2. **Runtime class of the injected object:** may be the real implementing class, a dynamically generated JDK proxy class, or a framework subclass proxy.
3. **Class of the target:** may be `InMemoryBookingStore`, a JDBC adapter, or another class within a given scope.

To debug accurately:

| Expression | What It Confirms | What Must **Not** Be Concluded |
| --- | --- | --- |
| `obj instanceof BookingStore` | `obj` is compatible with the `BookingStore` interface. | `obj` itself is `InMemoryBookingStore`. |
| `obj.getClass()` | Runtime class of **the current reference object**. | The target's class always matches that result. |
| `obj.getClass() == InMemoryBookingStore.class` | Object has that **exact class**, not a subclass. | A subclass proxy with the same behavior satisfies this check. |
| `obj instanceof InMemoryBookingStore` | Object is an instance of that class or its subclass. | Every interface-based proxy satisfies this. |
| `Proxy.isProxyClass(obj.getClass())` | That class was generated by **JDK dynamic proxy**. | Detects every proxy from every framework. |
| `obj == target` | Two references point to the same object. | Two distinct objects always behave differently. |
| `obj.equals(target)` | Result per equality rules of the invoked object. | Can substitute for `==` identity checks. |

**Specifically:** `getClass()` is an `Object` method returning the actual class of the receiver; it is not a DI container "unwrap target" API. If the receiver is a proxy, it describes the proxy.

### Two Proxy Mechanisms Easily Confused

**JDK dynamic proxy:** created by `java.lang.reflect.Proxy`, usually based on **interfaces**. It can implement `BookingStore` yet **is not** an `InMemoryBookingStore`. Therefore, casting to a concrete class can fail.

**Subclass-based proxy:** the framework generates a subclass of a suitable class. In that case `proxy instanceof TargetClass` **can be true**, yet `proxy.getClass() == TargetClass.class` can still be false because the runtime class is a subclass. Constraints on `final` classes, `final`/`private` methods, and constructors depend on the technique/framework.

Do not diagnose every proxy using JDK dynamic proxy rules: some containers create interface proxies, some use subclass proxies, and some do not proxy at the injection point in question. **Framework configuration and version** determine the exact mechanism.

## 4. Symptom → Possible Cause → Evidence to Look For

| Symptom | Possible Cause | Confirming Evidence | First Direction to Fix |
| --- | --- | --- | --- |
| `ClassCastException` casting `BookingStore` to `JdbcBookingStore` | Injected object is an interface proxy or different implementation. | Constructor type; runtime class; is it a JDK proxy; bean definition. | Avoid casting; use proper contract or adjust registration appropriately. |
| Bean resolution failure for concrete type | Container builds interface-only proxy, or bean unregistered/wrong candidate. | Error chain; injection point type; bean list; proxy mode. | Inject interface if contract suffices; inspect proxy config and bean resolution. |
| `getClass() == Implementation.class` returns false | Receiver is a proxy or subclass. | `getClass()`, `instanceof`, and proxy mechanism. | Do not branch business logic by exact runtime class. |
| AOP-annotated method fails to run as expected | Call bypasses proxy, annotation inapplicable to that proxy kind, or advice disabled. | Call path, proxy creation, interceptor config. | Diagnose call path and config; extract collaborator if needed. |
| Constructor injection succeeds yet first call fails | Proxy/lazy provider defers target creation; target depends on external resource. | Bean/target creation timestamps, factory logs, nested exception. | Check validation/readiness/factory and error timing. |
| Same proxy yields different data across two requests | Scoped proxy looks up target per request context. | Proxy identity, scope metadata, target identity per request. | Verify expected scope; avoid retaining request target outside scope. |
| No active scope error in background task | Task runs outside request context. | Executor/thread, request end time, scope lookup. | Pass data explicitly; manage valid context/lifetime. |
| Two `equals`/`toString` calls cause odd behavior | Proxy handler handles `Object` methods differently than expected. | Proxy equality contract; interceptor logs. | Never use `equals`/`toString` to infer target identity. |
| Object closed or loses resource after request | Consumer closes shared dependency, or target lifetime is wrong. | Who calls `close()`; owner, scope, shutdown logs. | Fix ownership and lifecycle. |
| `new Service(fake)` tests PASS yet production FAILS | Tests do not run container/proxy/registration or real adapter. | Test path vs. production path, whether proxy/advice executes. | Keep unit tests and add appropriate integration/wiring tests. |

The table above lists **diagnostic hypotheses**, not a lookup table of guaranteed conclusions. An exception can result from multiple combined causes: missing bean registration, multiple candidates, wrong proxy type config, target factory failure, or inactive scope. Always read the **root cause** and produce a minimal reproduction before editing code.

## 5. Step-by-Step Diagnostic Workflow, from Contract to Runtime

A concise workflow helps avoid randomly tweaking annotations:

1. **Identify the failing method and injection point.** What type does the constructor/field ask for? Which method was called?
2. **Read the entire exception chain.** Locate the root exception and the code layer that actually threw it; distinguish bean resolution errors from post-method errors.
3. **Separate the injected object from the target.** Observe the reference's runtime class, without automatically inferring the target class from it.
4. **Confirm the proxy mechanism.** JDK interface proxy, subclass proxy, lazy provider, scoped proxy, or AOP wrapper? Multiple mechanisms may combine.
5. **Check type assignability.** Is the required type at the injection point compatible with **the proxy type the container supplies**?
6. **Check when the target is created.** Bootstrap, first call, per request, or a separate factory? Is initialization failure deferred?
7. **Trace the actual call path.** Does the caller invoke through the proxy, or does the target call `this.method()` internally?
8. **Inspect scope and threading.** Does the target belong to the right request; does a task run out of scope or after shutdown?
9. **Inspect ownership, concurrency, and resources.** Does a consumer close a borrowed object; do multiple requests share a mutable target?
10. **Align tests with the right layers.** Fake unit tests for business behavior; integration tests for proxies, profiles, advice, and lifecycles.

Record concrete evidence, for example: "Injection point requires `BookingStore`; runtime class is a JDK proxy; casting to `JdbcBookingStore` fails; calling through interface succeeds." This report is far more useful than "Spring injected the wrong type."

### Diagnosing Does Not Mean Logging Every Piece of Data

When observing the object graph, log only safe metadata such as **types, defined scopes, instance counts, creation timestamps, and method names**. Avoid logging tokens, connection strings containing passwords, customer data, or entire objects via `toString()` without knowing what it outputs.

## 6. Plain Java: Reproducing Proxy vs. Target Divergence Yourself

The code below runs with **JDK 11 or later**, needing no Spring, JUnit, or DI container. The example uses `Proxy.newProxyInstance(...)` and `InvocationHandler` to build a **JDK dynamic proxy** with a **lazily** initialized target.

We intentionally define the handler to observe:

- The proxy exists right after wiring, while **the target has not been created yet**.
- The proxy is type-compatible with `BookingStore` yet is not of class `InMemoryBookingStore`.
- Casting to the concrete class fails, whereas calls through the interface work.
- The first business call creates the target; subsequent calls reuse the target.
- `equals`, `hashCode`, and `toString` in **this lesson's proxy** are handled by the handler using the proxy's identity without initializing the target.

Save **all** of the code below as `Main.java`:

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
    // Hợp đồng mà consumer cần, không buộc vào implementation.
    public interface BookingStore {
        boolean markConfirmed(String bookingId);
        boolean isConfirmed(String bookingId);
    }

    // Target thật của ví dụ (không dùng chung nhiều thread).
    static final class InMemoryBookingStore implements BookingStore {
        private final Set<String> ids = new HashSet<>();

        @Override
        public boolean markConfirmed(String bookingId) {
            return ids.add(bookingId);
        }

        @Override
        public boolean isConfirmed(String bookingId) {
            return ids.contains(bookingId);
        }
    }

    // Consumer chỉ dùng interface; không cast và không gọi container.
    static final class BookingService {
        private final BookingStore store;

        BookingService(BookingStore store) {
            this.store = Objects.requireNonNull(store, "store");
        }

        boolean confirm(String bookingId) {
            if (bookingId == null || bookingId.isBlank()) {
                throw new IllegalArgumentException("bookingId không hợp lệ");
            }
            return store.markConfirmed(bookingId);
        }

        boolean isConfirmed(String bookingId) {
            return store.isConfirmed(bookingId);
        }
    }

    // Handler tạo một target ở lần gọi interface đầu tiên.
    static final class LazyStoreHandler implements InvocationHandler {
        private final Supplier<? extends BookingStore> factory;
        private volatile BookingStore target;

        LazyStoreHandler(Supplier<? extends BookingStore> factory) {
            this.factory = Objects.requireNonNull(factory, "factory");
        }

        private BookingStore resolveTarget() {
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
            // Quy tắc của RIÊNG proxy minh họa này.
            // Không tạo target chỉ để gọi Object methods.
            if (method.getDeclaringClass() == Object.class) {
                switch (method.getName()) {
                    case "equals":
                        return proxy == args[0];
                    case "hashCode":
                        return System.identityHashCode(proxy);
                    case "toString":
                        return "DiagnosticBookingStoreProxy";
                    default:
                        throw new IllegalStateException(
                                "Object method không hỗ trợ");
                }
            }

            System.out.println("PROXY gọi: " + method.getName());
            try {
                return method.invoke(resolveTarget(), args);
            } catch (InvocationTargetException error) {
                // Giữ nguyên nguyên nhân gốc từ phương thức target.
                throw error.getCause();
            }
        }
    }

    // Factory proxy do composition root sử dụng.
    static BookingStore newLazyProxy(
            Supplier<? extends BookingStore> targetFactory) {
        return (BookingStore) Proxy.newProxyInstance(
                BookingStore.class.getClassLoader(),
                new Class<?>[] { BookingStore.class },
                new LazyStoreHandler(targetFactory));
    }

    public static void main(String[] args) {
        AtomicInteger createdTargets = new AtomicInteger();
        AtomicReference<InMemoryBookingStore> realTarget =
                new AtomicReference<>();

        // COMPOSITION ROOT: inject proxy thay vì inject target trực tiếp.
        BookingStore injected = newLazyProxy(() -> {
            createdTargets.incrementAndGet();
            System.out.println("FACTORY: tạo target thật");

            InMemoryBookingStore target = new InMemoryBookingStore();
            realTarget.set(target);
            return target;
        });

        BookingService service = new BookingService(injected);

        System.out.println(
                "Target sau constructor injection: "
                + createdTargets.get());
        System.out.println(
                "Là JDK proxy? "
                + Proxy.isProxyClass(injected.getClass()));
        System.out.println(
                "Thỏa interface? "
                + (injected instanceof BookingStore));
        System.out.println(
                "Là class target? "
                + (injected instanceof InMemoryBookingStore));

        try {
            InMemoryBookingStore wrongCast =
                    (InMemoryBookingStore) injected;
            System.out.println(wrongCast);
        } catch (ClassCastException expected) {
            System.out.println(
                    "Cast sang implementation: ClassCastException");
        }

        System.out.println(
                "toString của proxy: " + injected.toString());
        System.out.println(
                "Target sau chẩn đoán kiểu: " + createdTargets.get());

        System.out.println(
                "Lần đầu xác nhận? " + service.confirm("B-101"));
        System.out.println(
                "Đã xác nhận? " + service.isConfirmed("B-101"));
        System.out.println(
                "Số target đã tạo: " + createdTargets.get());
        System.out.println(
                "Proxy == target? " + (injected == realTarget.get()));
    }
}
```

### Compile and Run

```bash
javac -encoding UTF-8 Main.java
java Main
```

**Expected** output:

```text
Target sau constructor injection: 0
Là JDK proxy? true
Thỏa interface? true
Là class target? false
Cast sang implementation: ClassCastException
toString của proxy: DiagnosticBookingStoreProxy
Target sau chẩn đoán kiểu: 0
PROXY gọi: markConfirmed
FACTORY: tạo target thật
Lần đầu xác nhận? true
PROXY gọi: isConfirmed
Đã xác nhận? true
Số target đã tạo: 1
Proxy == target? false
```

**Key takeaways:**

- `BookingService` receives a valid `BookingStore`; it does not need to know whether that object is `InMemoryBookingStore`.
- Casting to the implementation fails because the receiver is a **JDK dynamic proxy** generated from the interface.
- `getClass()` and `Proxy.isProxyClass(...)` describe the **injected object**, without requiring the target to be created.
- Both business calls go through the handler; the handler invokes the factory **only once** upon success.
- `injected == realTarget.get()` is `false`: the proxy and target are two distinct instances.
- The handler not creating the target on `toString` is a **rule of this lesson's code**, not a guarantee for every framework.

`AtomicReference<InMemoryBookingStore>` is used solely for **observation in the diagnostic program**. Business code should never need to extract the concrete target to function.

### Changing Just One Configuration Line at the Composition Root

If you supply the target directly:

```java
BookingStore injected = new InMemoryBookingStore();
BookingService service = new BookingService(injected);
```

then `Proxy.isProxyClass(injected.getClass())` will be `false`, `injected instanceof InMemoryBookingStore` is `true`, and no handler intercepts calls. **The constructor signature `BookingService(BookingStore)` does not change.** That is the benefit of separating dependency usage from wiring.

## 7. Plain Java Tests to Prevent False Conclusions About Proxies

Add the `ProxyDiagnosticsTest` class **outside the `Main` class** at the end of `Main.java` from section 6. The test uses assertions that do not rely on JDK-generated proxy class names.

```java
class ProxyDiagnosticsTest {
    private static void check(boolean value, String description) {
        if (!value) {
            throw new AssertionError(description);
        }
    }

    private static void expectThrows(
            Class<? extends Throwable> expected,
            Runnable action,
            String description) {
        try {
            action.run();
        } catch (Throwable caught) {
            if (expected.isInstance(caught)) {
                return;
            }
            throw new AssertionError(
                    description + ": sai exception", caught);
        }
        throw new AssertionError(
                description + ": không có exception");
    }

    private static void testIdentityAndLazyCreation() {
        java.util.concurrent.atomic.AtomicInteger creations =
                new java.util.concurrent.atomic.AtomicInteger();
        java.util.concurrent.atomic.AtomicReference<Main.InMemoryBookingStore>
                target = new java.util.concurrent.atomic.AtomicReference<>();

        Main.BookingStore proxy = Main.newLazyProxy(() -> {
            creations.incrementAndGet();
            Main.InMemoryBookingStore instance =
                    new Main.InMemoryBookingStore();
            target.set(instance);
            return instance;
        });

        Main.BookingService service = new Main.BookingService(proxy);

        check(creations.get() == 0,
                "Tạo proxy/consumer không được ép tạo target");
        check(java.lang.reflect.Proxy.isProxyClass(proxy.getClass()),
                "Phải là JDK dynamic proxy");
        check(proxy instanceof Main.BookingStore,
                "Proxy không thỏa contract");
        check(!(proxy instanceof Main.InMemoryBookingStore),
                "Proxy không được xem là concrete target");

        // Object methods dùng identity của proxy theo handler của bài.
        check(proxy.equals(proxy), "equals(proxy) phải true");
        check(!proxy.equals(new Main.InMemoryBookingStore()),
                "equals(target khác) phải false");
        check(proxy.hashCode() == System.identityHashCode(proxy),
                "hashCode của proxy không đúng như handler");
        check("DiagnosticBookingStoreProxy".equals(proxy.toString()),
                "toString của proxy không đúng");
        check(creations.get() == 0,
                "Chẩn đoán Object methods không được tạo target");

        expectThrows(ClassCastException.class,
                () -> {
                    Main.InMemoryBookingStore cast =
                            (Main.InMemoryBookingStore) proxy;
                    System.out.println(cast);
                },
                "Cast từ JDK proxy sang target class");

        check(service.confirm("B-201"),
                "Lần xác nhận đầu phải thành công");
        check(service.isConfirmed("B-201"),
                "Lời gọi thứ hai không chuyển tiếp đúng");
        check(!service.confirm("B-201"),
                "Lần xác nhận lặp phải trả false");

        check(creations.get() == 1,
                "Phải tạo đúng một target khi thành công");
        check(target.get() != null && proxy != target.get(),
                "Proxy không được nhầm là target");
    }

    private static void testDeferredFailure() {
        java.util.concurrent.atomic.AtomicInteger attempts =
                new java.util.concurrent.atomic.AtomicInteger();

        Main.BookingStore proxy = Main.newLazyProxy(() -> {
            attempts.incrementAndGet();
            throw new IllegalStateException("Lỗi factory giả lập");
        });
        Main.BookingService service = new Main.BookingService(proxy);

        check(attempts.get() == 0,
                "Inject proxy không chạy factory");

        expectThrows(IllegalStateException.class,
                () -> service.confirm("B-404"),
                "Lỗi phải xuất hiện khi sử dụng target");
        check(attempts.get() == 1,
                "Lần dùng đầu phải gọi factory một lần");

        expectThrows(IllegalStateException.class,
                () -> service.confirm("B-404"),
                "Lỗi lần dùng thứ hai");
        check(attempts.get() == 2,
                "Handler không cache lỗi; lần dùng sau thử lại");
    }

    private static void testDirectImplementation() {
        Main.BookingStore direct = new Main.InMemoryBookingStore();
        check(!java.lang.reflect.Proxy.isProxyClass(direct.getClass()),
                "Direct implementation không phải JDK proxy");
        check(direct instanceof Main.InMemoryBookingStore,
                "Direct implementation phải thỏa concrete type");
        check(new Main.BookingService(direct).confirm("B-301"),
                "Consumer vẫn hoạt động với target trực tiếp");
    }

    public static void main(String[] args) {
        testIdentityAndLazyCreation();
        testDeferredFailure();
        testDirectImplementation();
        System.out.println("PASS: nhận diện proxy, target và lỗi tạo muộn");
    }
}
```

Run:

```bash
javac -encoding UTF-8 Main.java
java ProxyDiagnosticsTest
```

During execution, `PROXY gọi: ...` lines may print from the diagnostic handler. Final line when all assertions succeed:

```text
PASS: nhận diện proxy, target và lỗi tạo muộn
```

### Why Doesn't the Test Compare Proxy Class Names?

Class names generated by the JVM or libraries can vary across runtimes, versions, and configurations. An assertion like:

```java
// Should not depend on specific dynamically generated names.
check(proxy.getClass().getName().equals("com.sun.proxy.$Proxy0"), "...");
```

is brittle, and fails to recognize other proxy kinds. In this lesson, we check `Proxy.isProxyClass(...)` because **we explicitly know we are using a JDK dynamic proxy**. With other frameworks, rely on diagnostic APIs supported by the framework or bean definition metadata, rather than guessing from class name strings.

### Scope of the Test

The test verifies **a proxy we built ourselves using the JDK**. It does not prove Spring's AOP proxy has identical `equals`/`hashCode`, target caching policies, or error handling. To know that, you need **integration tests running through the real container** and actual configuration.

## 8. Diagnosing Cast Errors and Concrete Class Requirements

Consider a service with the constructor:

```java
// Signature pattern that causes trouble for JDK interface proxies.
BookingService(InMemoryBookingStore store)
```

If the container provides a proxy **implementing only `BookingStore`**, that object is not an `InMemoryBookingStore`. When an injection point requires a concrete class, the container may **fail to provide a type-compatible object**, or a cast in code may throw.

What to do:

1. Read the exact **required type** at the injection point, including generics and qualifiers if present.
2. Check which implementation is registered and what proxy kind the container actually creates.
3. Distinguish **missing bean**, **multiple matching beans**, **type-incompatible proxy**, and **factory error creating target**.
4. If the consumer only needs `BookingStore` behavior, changing the constructor to **`BookingStore`** aligns well with DIP.
5. If the consumer genuinely needs concrete-class-specific APIs, review the contract design or configure the appropriate proxy mode; do not scatter casts across methods to dodge the issue.

**Not every concrete-class injection failure is caused by a proxy.** A bean might be unregistered, outside component scan, disabled by profile, fail a qualifier, or have multiple candidates. Check the container's metadata before concluding.

### Never Use Exact Class to Choose Business Behavior

Anti-example:

```java
if (store.getClass() == JdbcBookingStore.class) {
    // Do something specific to JDBC...
}
```

Even when `JdbcBookingStore` is the real target, this couples the use case to technology; if the receiver is a proxy/subclass proxy, the branch may not execute at all. If behavior varies by environment, let the **composition root** pick the implementation; if selected per request data, provide a **typed strategy selector** or explicit policy.

### Should You "Unwrap" Every Proxy?

Usually **no**. "Unwrapping" can bypass interceptors, bypass scopes, or cause a consumer to retain a target beyond its valid lifetime. Only use framework-supported target/bean inspection APIs in diagnostics or integration tests when explicitly supported; never guess implementations from class names and reach into proxy internals.

## 9. Diagnosing Deferred Target Creation: Startup PASS Does Not Mean First-Use PASS

A **lazy proxy** can be created and injected successfully, yet the target appears only when the first method needs it.

Timeline:

```mermaid
sequenceDiagram
    participant Root as Composition root
    participant Proxy as BookingStore Proxy
    participant Service as BookingService
    participant Factory as Target Factory
    participant Target as BookingStore Target

    Root->>Proxy: Create proxy
    Root->>Service: Inject BookingStore proxy
    Note over Service,Factory: Target does not necessarily exist yet
    Service->>Proxy: markConfirmed(B-101)
    Proxy->>Factory: Create/resolve target
    alt Target created successfully
        Factory-->>Proxy: target
        Proxy->>Target: markConfirmed(B-101)
        Target-->>Service: Result through proxy
    else Factory fails
        Factory-->>Proxy: exception
        Proxy-->>Service: exception
    end
```

If an error surfaces only on first use, ask:

- **Did the target's constructor actually run at bootstrap?** Is there lazy initialization or a factory provider?
- **Is configuration validated early?** Missing URLs or bad formats can be caught at startup even if the target is created lazily.
- **Has the client actually connected?** `new HttpClient(...)` does not necessarily check whether the external service is healthy.
- **Does the error belong to the factory, the proxy, or target business logic?** Read the stack trace and cause chain.
- **Does retrying occur?** A lazy handler may cache failures, retry, or build a fresh target depending on design.
- **Once created successfully, who closes the resource?** The proxy, scope manager, or graph owner must have an explicit lifecycle policy.

In `LazyStoreHandler` from the example, if the factory throws, the `target` field stays null. Subsequent calls **retry**. That is specific to this handler's policy: do not assume every DI container retries the same way.

**Distinguish three milestones:** a valid proxy reference, successful target creation, and proven external service readiness. These are three different guarantees.

## 10. Scoped Proxy: Same Reference, Target Changes Per Request

Another error occurs when a shared service holds a proxy for a request-scoped dependency. The `RequestContext` reference in the service may remain **unchanged**, yet the proxy resolves **different targets** depending on the active request.

```mermaid
flowchart TD
    SERVICE["BookingService singleton"]
    PROXY["RequestContext proxy #1"]
    A["Request A / active scope A"]
    B["Request B / active scope B"]
    TARGETA["RequestContext target A"]
    TARGETB["RequestContext target B"]

    SERVICE -->|"field"| PROXY
    A -. "activates scope" .-> TARGETA
    B -. "activates scope" .-> TARGETB
    PROXY -. "while handling A" .-> TARGETA
    PROXY -. "while handling B" .-> TARGETB
```

What to verify:

| Question | Accurate View |
| --- | --- |
| Does `proxy` remain the same between A and B? | Possibly yes, if the proxy lives alongside the singleton service. |
| Is `targetA == targetB`? | Usually no if each request gets its own target, though check the specific scope contract. |
| Why does a `final RequestContext` field return different data per request? | The field holds the **proxy**, and the proxy looks up the target by scope on each call. |
| What happens outside a request? | The framework may report no active scope/target. |
| Why do async tasks using the proxy fail? | Tasks may run on another thread/context or after the request scope ended. |
| Can target A be cached for use after the request? | Usually unsafe: breaks lifecycle boundaries and risks mixing data. |

For debugging, do not log `System.identityHashCode(proxy)` once and claim every request shares the same context. Observe **scope activation and the target resolved by the framework on each call** using supported diagnostic mechanisms.

### When Asynchrony Appears

`CompletableFuture`, `ExecutorService`, or message listeners may execute on different threads. DI does not automatically propagate `ThreadLocal`/request scopes/security contexts across every async boundary. Instead of letting a background task hold a request-scoped target, pass a **command/value object carrying validated required data** and design authentication/authorization, resource lifetimes, and context propagation appropriately.

If a scoped proxy is needed for integration, verify the framework's exact propagation mechanism and test the inactive-scope case. Do not treat a single succeeding request as proof that background tasks always share the same context.

## 11. AOP Proxy: Why Annotations "Don't Run"?

Many frameworks apply transactions, security, caching, or metrics via **interceptors/proxies**. When calls pass **through the proxy**, interceptors have a chance to run. However, in a **proxy-based interception** mechanism, internal calls via `this` can go straight to the target method and **bypass the outer proxy**.

```mermaid
sequenceDiagram
    participant Caller as Controller
    participant Proxy as Service Proxy
    participant Target as Service Target
    participant Advice as Interceptor

    Caller->>Proxy: confirm()
    Proxy->>Advice: Advice around confirm()
    Advice->>Target: confirm()
    Target->>Target: this.persist()
    Note over Target: persist() bypasses outer proxy
    Target-->>Advice: Result
    Advice-->>Proxy: Done
    Proxy-->>Caller: Result
```

Conceptual anti-example:

```java
// Conceptual code; not a plain JDK program.
class BookingOperations {
    void confirm() {
        persist(); // self-invocation on this.
    }

    @Transactional
    void persist() {
        // If advice applies only when called through proxy,
        // the call from confirm() may bypass it.
    }
}
```

**Not every interception mechanism is the same.** Aspect weaving, proxy-based AOP, and different containers have distinct limitations; visibility, `final` methods, proxy kinds, and transaction config all matter.

### Checklist When an Annotation Has No Effect

1. Is the object held by the caller actually the **container-managed proxy**, or was it created directly with `new`?
2. Is the AOP/proxy mechanism enabled and is the corresponding interceptor active?
3. On **which method/class** is the annotation placed? Can that method be intercepted under the current proxy mechanism?
4. Do external calls go through the proxy, or does the target call itself via `this`?
5. Are there multiple instances/contexts causing the caller to hold an unmanaged object?
6. Is a transaction scope or async boundary altering the context?
7. Do tests go through the real proxy? Unit tests using `new Service(fake)` **do not prove** AOP invocations occur.

If transactions are a core guarantee, write **integration tests along the real call path**, rather than just seeing the annotation in source code.

### Should You Fix It by Calling `ApplicationContext.getBean(this)`?

Do not pick this as the default fix. It introduces container lookups into application logic, hides dependencies, and can complicate lifecycles or create circular references. Usually it is better to review **transaction boundaries**, extract a collaborator via constructor where sensible, or configure interception/framework mechanisms properly.

## 12. Equality, Hash Code, and Logging: Small Yet Time-Consuming Traps

With proxies, `equals`, `hashCode`, and `toString` may be handled by handlers/interceptors. **There is no single universal equality rule across all framework proxies.**

In the section 6 example, the handler deliberately defines:

```java
// In this lesson's handler:
case "equals":
    return proxy == args[0];
case "hashCode":
    return System.identityHashCode(proxy);
case "toString":
    return "DiagnosticBookingStoreProxy";
```

Thus, `proxy.equals(proxy)` is true, `proxy.equals(target)` is false, and `proxy.toString()` **does not initialize the target**. These are strictly semantics written for this lesson.

Practical pitfalls:

- Using a proxy as a `HashMap` key and comparing against target equality can yield unexpected results.
- Using `getClass()` to check "same entity type" will falsely reject subclass proxies when that is not intended.
- Logging `toString()` may invoke interceptors, trigger lazy target loading, or expose data depending on implementation.
- Comparing identity between two proxies does not prove they use two independent backends/targets.
- Two different proxies **can** delegate to the same target, and one proxy **can** delegate to multiple targets by scope.

Do not use proxy objects as the source of business inference about a booking's identity. Business identity is typically represented by an explicit ID/value object; Java object identity concerns references in the object graph.

## 13. Debugging Proxies Alongside Scope, Thread Safety, and Ownership

Proxies can support laziness, scoping, or AOP, yet do not guarantee the target is shared safely:

| Situation | What to Check |
| --- | --- |
| A lazy proxy caches a singleton target with a mutable `HashMap` | Is the target thread-safe when concurrent requests call it? |
| A scoped proxy resolves a request-specific target | Is the scope active for the right request and not leaked to another task? |
| Proxy constructs a heavy client on first use | Are factory errors handled and partially created resources cleaned up on failure? |
| Consumer calls `close()` on an injected dependency | Is the consumer truly the owner, or is the client shared across multiple beans? |
| Container shuts down while tasks are still running | Does it stop accepting tasks, await in-flight work, and close in the right order? |
| Target or proxy cached in a global static variable | Does it leak scope, retain stale data, or break shutdown? |

**Constructor injection** clarifies contracts; it does not make targets thread-safe. `volatile` in the lazy handler publishes the reference properly per the Java Memory Model, yet does not make the `HashSet` inside the target safe for concurrent updates.

The `InMemoryBookingStore` in section 6 uses `HashSet` to illustrate sequential calls; do not serve concurrent threads with this instance without switching to an implementation with appropriate concurrency guarantees.

**Resource ownership:** If a proxy/lifecycle manager manages a target holding connections/threads, the business service is usually just a consumer. Do not close shared resources after each request. And if a target factory opens sockets and throws **before returning the target**, the factory must clean up what it opened internally; the proxy cannot close an object never handed over.

## 14. Layering Tests to Isolate the Root Cause

A DI bug sometimes surfaces only in production because unit tests do not run the real proxy configuration. We must distinguish:

| What You Want to Prove | Appropriate Test | What Does It Not Prove? |
| --- | --- | --- |
| `BookingService` calls `BookingStore` and processes data properly | Plain Java unit test with fakes, constructor-injected. | Does not prove the container builds JDK/subclass proxies. |
| Hand-written JDK proxy forwards, lazily builds target, and handles errors | `ProxyDiagnosticsTest` in section 7. | Does not prove Spring proxies share the exact same semantics. |
| Container registers bean and chooses the right candidate | Wiring/context integration test. | Does not itself prove the adapter's business logic is right. |
| Runtime reference type is compatible with injection point | Container integration test with real configuration. | Does not guarantee backend/network readiness. |
| Transaction/security advice runs properly | Integration test **calling through the real proxy**. | Checking annotations or calling target directly is insufficient. |
| Request-scoped proxy selects the right target | Integration test across two distinct scopes/requests. | Does not prove automatic async propagation. |
| Lazy target created only when needed | Verify factory invocation count and call timing under real config. | Does not prove backend stays healthy later. |
| Resources close properly at shutdown | Lifecycle/integration test per owner and scope. | Cannot be inferred merely from implementing `AutoCloseable`. |

When tests fail, isolate by layer:

1. **Unit test fails:** typically inspect consumer logic or fake contracts.
2. **Unit passes, proxy unit fails:** handler, delegation, identity, or lazy semantics are broken.
3. **Proxy unit passes, container integration fails:** bean registration, proxy mode, scope, or advice configuration is broken.
4. **Container integration passes, production fails:** data, external infrastructure, concurrency, configuration drift, or real timing/scope differs.

This is a strategy for layering **evidence**, not a claim that every bug has only one cause in a single layer.

## 15. Diagnostic Runbook Applicable to a Real Incident

When a proxy/runtime-type error occurs, fill in the table below before editing code:

| Information to Gather | Example Note |
| --- | --- |
| Injection point | `BookingService(BookingStore store)` |
| Required type | `BookingStore`, not concrete class |
| Expected bean/adapter | `JdbcBookingStore` in production |
| Supplied runtime class | JDK dynamic proxy (confirmed via appropriate API) |
| Resolved target | JDBC adapter on first use |
| Failure timing | Post-startup, inside `confirm("B-101")` |
| Root exception | Factory/connection error or cast, per cause chain |
| Thread/scope | HTTP request, or background task out of scope |
| Call path | Controller → proxy → interceptor → target |
| Missing guarantee | Interface compatibility, active scope, or backend readiness |
| Reproduction test | Proxy unit + context integration |
| Change to verify | Injection type/proxy config, not random annotation edits |

### What to Try First

- Inspect the **constructor signature** and where objects are actually created/supplied.
- Log the runtime class of the injected object in a controlled environment (without logging sensitive data).
- If known to be a JDK proxy, check `Proxy.isProxyClass(...)`; otherwise use framework-supported diagnostic mechanisms.
- Compare **direct target injection** vs. **proxy injection** in a small test to isolate proxy-specific behavior.
- Trace target creation logs, scope activation, and exception root causes.
- Reproduce calls **through the proxy from outside** vs. **self-invocation** if AOP is involved.
- Verify whether the caller holds the **injected proxy** or an object created via `new`.
- Fix only after forming a **testable hypothesis** and regression test.

Do not begin by switching every bean to `@Primary`, adding arbitrary qualifiers, or turning off AOP. Such changes can simply **mask symptoms**, create different mismatches, and fail to fix the root cause.

## 16. Common Diagnostic Pitfalls

| Pitfall | Why It Leads to Wrong Conclusions | Better Practice |
| --- | --- | --- |
| "Injection succeeded means target was created." | Proxy/lazy may not have initialized target yet. | Track factory/target readiness separately. |
| "`getClass()` returns the implementation class." | It returns the injected object's class, which may be a proxy. | Treat proxy class and target class as two distinct concepts. |
| "`Proxy.isProxyClass` returning false means no proxy." | It detects only **JDK dynamic proxies**. | Check subclass proxies or other framework mechanisms. |
| "`instanceof Interface` means casting to Implementation is safe." | Interface proxies may not extend implementations. | Consumers depend on contracts; avoid casting. |
| "Checking `getClass() == Target.class` distinguishes adapters." | Subclass proxies break exact-class checks. | Select adapters at composition root/typed policy. |
| "Same proxy always means same target." | Scoped proxies can resolve multiple targets. | Inspect scope/target resolution per request. |
| "Two different proxies mean two independent databases." | Two proxies can share the same backend/target. | Verify actual data and ownership. |
| "Annotation is present so advice definitely runs." | Self-invocation or direct non-proxied target calls may occur. | Test the actual proxy call path and interceptor config. |
| "Unit tests with fakes prove transaction proxies work." | Fakes bypass container/AOP. | Add integration tests through real proxies. |
| "Constructor-injecting a proxy guarantees full thread safety." | Mutable targets can still race. | Evaluate the target's concurrency contract. |
| "`ClassCastException` means force container to give concrete class." | Couples consumer to implementation and can break abstraction. | Review required contract; use concrete only when truly needed. |
| "Unwrapping target to call directly solves everything." | Can bypass scopes, security, transactions, and lifecycles. | Fix contract/configuration/call path instead of bypassing proxy. |
| "`toString()` is harmless and only prints class name." | Handlers may have side effects or leak data. | Log controlled diagnostic details. |
| "DI container must auto-clean any partially failed target." | Resources opened inside factory before returning may lack lifecycle registration. | Factory cleans unreturned parts; owner closes owned parts. |

## 17. Self-Assessment Practice Exercises

### Exercise 1 — Predicting Runtime Types

With `Main.java` in section 6, predict the results of:

```java
Proxy.isProxyClass(injected.getClass());
injected instanceof BookingStore;
injected instanceof InMemoryBookingStore;
injected.getClass() == InMemoryBookingStore.class;
```

Which expression checks the contract, which checks concrete types, and which checks only a **specific proxy mechanism**? Why cannot that same reference be cast to `InMemoryBookingStore` in the example?

### Exercise 2 — Pinpointing Failure Timing

Change the `newLazyProxy(...)` factory to a lambda throwing `IllegalStateException("Cannot initialize target")`. Does the error appear when creating `BookingService`? Which statement triggers it? If called again, does the handler retry the factory?

### Exercise 3 — Changing Injection Type

A constructor accepts `JdbcBookingStore` while the container injects a proxy implementing only `BookingStore`. Explain the type incompatibility; refactor the consumer to require only `BookingStore`. Are there cases where switching to the interface is **not enough** to fix things, such as an unregistered bean or failing target factory?

### Exercise 4 — Scoped Proxy

A singleton service holds a `RequestAuditContext` proxy. Draw the object graph before and after two requests A and B. Indicate the proxy's identity, the identities of the two targets, and which call path can fail when no active request scope exists.

### Exercise 5 — Self-Invocation

Suppose `confirm()` on the target calls `this.persist()` while transactional advice applies only when going through the proxy. Compare `controller -> proxy.persist()` with `controller -> proxy.confirm() -> target.persist()`. Why can the two call paths differ? What test should prove this?

### Exercise 6 — Classifying Error Types

You observe three phenomena:

- No matching bean exists for the injection point.
- A bean exists, yet the runtime reference cannot cast to the concrete class.
- Injection succeeded, yet the first call hits a target-creation error.

Assign each phenomenon to one category: **registration/resolution**, **proxy type compatibility**, or **deferred target creation**. For each category, state what evidence to collect before fixing.

### Exercise 7 — Scope, Async, and Data

A background job is submitted to an executor after an HTTP request finishes. The job holds a scoped proxy and tries to fetch `tenantId` from the request context. Propose a command design so the job receives needed data while still enforcing permission checks and proper resource lifecycle management.

### Exercise 8 — Bounded Debugging

Write a list of safe diagnostic fields (runtime class, bean name, scope, method, timestamp, exception cause). Which details should **not** be printed to logs, such as tokens or full requests? When can calling `toString()` on a proxied object cause side effects?

### Self-Check Hints

- **Exercise 1:** `Proxy.isProxyClass` is true for the example's JDK proxy; `instanceof BookingStore` is true; both concrete-class checks are false. An interface proxy does not extend `InMemoryBookingStore`.
- **Exercise 2:** Consumer constructor does not run the factory; the error appears on the first method call needing the target. The illustrative handler does not cache errors, so subsequent calls retry.
- **Exercise 3:** An interface proxy is not assignable to a concrete implementation parameter; the consumer should require the contract if sufficient. Yet you must still verify bean registration, qualifiers, scopes, and factories.
- **Exercise 4:** The singleton service can retain the same proxy; scopes A/B supply two different targets. Outside a scope, resolving the target can fail depending on the framework.
- **Exercise 5:** Self-invocation via `this` typically bypasses proxy-based interceptors on the internally called method; integration tests along the real call path are needed.
- **Exercise 6:** Respectively registration/resolution, proxy type compatibility, and deferred target creation; stack traces, type metadata, and init logs help distinguish them.
- **Exercise 7:** Pass a command/value object holding validated needed data, managing security context and executor per policy; do not retain request-scoped targets beyond their lifetime.
- **Exercise 8:** Minimal logs help identify proxy mechanisms and failure sites, without printing secrets, unnecessary personal data, or assuming `toString()` is side-effect-free.

## 18. Conclusion and Quick Checklist

Before deciding to edit code for a proxy incident, confirm:

- [ ] Identified both the **constructor-required type** and the **injected runtime object**.
- [ ] Not using `getClass()`/concrete-class casts for business logic when an interface suffices.
- [ ] Distinguished **JDK interface proxy**, **subclass proxy**, and **direct target**.
- [ ] Identified **when the target is created**, **under which scope**, and who owns its lifecycle.
- [ ] Verified the **call path through the proxy** if AOP/transaction/security behavior matters.
- [ ] Separated **bean resolution errors**, **proxy type errors**, **target initialization errors**, and **runtime business errors**.
- [ ] Kept fake-based service unit tests and added proxy/container integration tests where needed.
- [ ] Collected just enough logs/evidence while avoiding exposure of sensitive data.

**Remember:** A DI container can supply a **contract-valid proxy reference** whose **runtime class differs from the target class**. This can affect casting, identity, lazy initialization, scoped contexts, and AOP interception, yet does not diminish the value of constructor injection. Sound diagnostics mean separating **required type**, **injected object**, **target**, and **target-resolution policy**, then verifying each hypothesis with plain Java and integration tests at the proper framework boundaries.

# Directly Instantiated Objects Lack Container-Provided Dependencies

One of the most puzzling bugs when starting out with **Dependency Injection (DI)** is when a class declares a dependency via framework annotations or callbacks, yet at runtime the dependency remains **`null`**, initialization methods are never invoked, or behaviors like transactions, caching, and authorization have no effect. A very common cause is that **the object being used was created with `new` elsewhere, rather than being the instance created and configured by the DI container**.

This error does not mean **every `new` statement is wrong**. In plain Java, a composition root can validly call constructors and pass complete dependencies. The problem is **expecting the container to automatically inject, initialize, apply proxies to, or clean up an object that the container does not own and never participated in creating/configuring**.

This lesson belongs to the **DI Diagnostics** chapter in the **Dependency Injection** module. We will pinpoint the exact running instance, distinguish container-managed from manually constructed objects, fix the bug using **constructor injection** and a **composition root**, uncover deeper causes related to scope/proxy/lifecycle, and then practice in plain Java 17 before extending to a DI container.

## 1. Symptom: Injection Is Declared, Yet the Dependency Is Still Missing

Suppose a Spring application has the class:

~~~java
// Spring syntax example, NOT part of the plain Java program in section 7.
@Component
class ReminderService {
    @Autowired
    private NoticeGateway gateway;

    void remind(String customerId) {
        gateway.deliver(customerId);
    }
}
~~~

If a controller or helper writes:

~~~java
ReminderService reminder = new ReminderService();
reminder.remind("C-100");
~~~

then `reminder` is created directly by Java's rules: the constructor runs, fields get JVM default values, and then the method is called. The `@Component` and `@Autowired` annotations **do not make the JVM automatically look up beans and assign fields**. With Spring's standard field injection mechanism, injection occurs when Spring participates in managing the instance. `gateway` on the directly created object will remain `null` unless other code assigns it.

Consequently, calling `gateway.deliver(...)` can throw a `NullPointerException`, even while the very same class supplied by the container elsewhere works normally.

### Symptoms That May Appear Together

| Symptom | Hypothesis to Check | What Cannot Be Concluded Immediately |
| --- | --- | --- |
| `@Autowired` field is `null` | Object was created directly with `new`, bean is unmanaged, or injection has not run | Seeing `null` alone does not prove the cause; registration/qualifier could also be wrong |
| `@Value` value is not populated | Object did not pass through the container's configuration processing step | Does not mean the environment variable is necessarily missing |
| `@PostConstruct` callback does not run | Instance did not go through framework lifecycle init | Callback may be misconfigured or context has not completed |
| `@Transactional` has no effect | Call does not go through an appropriate proxy/advice | Could also be self-invocation or transaction configuration |
| `@Async` runs synchronously or `@Cacheable` does not cache | Invocation is not intercepted under the mechanism in use | Must also inspect AOP config, pointcut, and proxy type |
| `@PreDestroy` is not called on context shutdown | Resource may lie outside context ownership | Should not assume every object must be closed automatically by the container |
| Two places observe two different states | One place receives a managed bean, another creates a new instance itself | Could also be two distinct scopes/contexts configured intentionally |

**Diagnostic rule:** inspect **the exact object the consumer is using**. Finding a bean of the right type in the container does not prove the caller holds **the same instance** or goes through the right proxy.

## 2. Why Can't the Container Process Every Object Created with `new`?

The JVM does not inherently know that a DI container is running. When code executes `new ReminderService()`, Java creates the object using the class's constructor and field initializers. Mechanisms such as framework-orchestrated field injection, setter injection, lifecycle callbacks, or proxy weaving **all require an additional processing step** depending on the framework.

Compare the two flows:

~~~mermaid
flowchart TD
    subgraph Manual["Created directly outside container"]
        CallerA["Consumer"] -->|"new ReminderService()"| Raw["Directly created object"]
        Raw --> Missing["No automatic container field injection / lifecycle / proxy"]
    end
    subgraph Managed["Obtaining a container-managed instance"]
        Root["Composition root / registration"] --> Container["DI container"]
        Container --> Create["Create or retrieve bean per contract"]
        Create --> Inject["Resolve and inject dependencies"]
        Inject --> Init["Initialize, apply lifecycle mechanisms"]
        Init --> MaybeProxy["May create proxy/interceptor"]
        MaybeProxy --> CallerB["Consumer receives managed reference"]
    end
~~~

An object created by `new` has no "magic wire" connecting it to the container simply because **its class carries annotations**. The container must be asked to instantiate the bean, configured to manage an instance returned from a factory, or instructed to process an existing instance through a specialized API provided by the framework.

**Scope of claim:** each framework defines precisely which phases and callbacks execute. For example, Spring can manage an object **returned from a `@Bean` method**, even though the code inside that method uses `new`. What matters is that **the object is registered and processed through the container**, not whether the source file contains the `new` keyword.

### Why Does the Error Often Surface on the First Request Rather Than at Bootstrap?

With field injection, the constructor does not demand dependencies in its parameters. Thus, `new ReminderService()` still compiles and creates an instance successfully. The error may only arise when the first request passes through a method needing `gateway`.

With explicit constructor injection:

~~~java
final class ReminderService {
    private final NoticeGateway gateway;

    ReminderService(NoticeGateway gateway) {
        this.gateway = java.util.Objects.requireNonNull(gateway, "gateway");
    }
}
~~~

a call omitting the argument **cannot compile** if only this constructor exists. Deliberately passing `null` is blocked **right at instantiation**. This is one of the major diagnostic benefits of constructor injection: **mandatory dependencies are declared in the signature**, rather than being discovered late inside a method body.

## 3. Distinguishing Valid Direct Construction from Invalid Direct Construction

Do not apply a rule like "in a Spring project, `new` is strictly forbidden."

| Case | Is There a DI Issue? | Reason |
| --- | --- | --- |
| Composition root writes `new ReminderService(gateway)` with full dependencies | **Not necessarily** | This is valid **manual DI**; the root is responsible for wiring and lifecycle |
| Business logic writes `new ReminderService()` and expects `@Autowired` to work | **Highly likely** | Object has not gone through container injection/lifecycle |
| Creating `new Order(id, quantity)` or an `ArrayList` inside a method | **Usually not** | Value objects/collections do not need to be managed dependencies |
| A `@Bean` method returns `new Client(settings)` | **Can be valid** | The container manages the instance returned by the factory per registration contract |
| A managed bean internally calls `new Helper()` solely for pure computation | **Usually not** | A helper needs no container if it has no managed behavior |
| A managed bean calls `new TransactionalWorker()` and invokes a transaction-annotated method | **Suspicious** | The worker is created outside the container; the call may bypass the proxy |
| Calling `container.getBean(Service.class)` at the composition root | **Can be valid** | Resolution is the assembly point's responsibility |
| Calling `container.getBean(...)` scattered across business methods | **Should be avoided** | Easily degrades into Service Locator and hides dependencies |

What must be protected is the **boundary of responsibilities**:

- **The composition root** has the right to choose implementations, instantiate objects, and manage ownership.
- **Business services** should receive chosen dependencies via constructors, use them by contract, and avoid looking up a global container themselves.
- **The DI container** can assist with binding, scope, injection, init, and teardown **for objects it manages**, not every object of the same class in the JVM.

## 4. Step-by-Step Diagnostic Process

When seeing "`@Autowired` is still null" or "AOP annotation is not running", do not rush to add more annotations. Trace **the creation path and usage path of the instance**.

### Step 1 — Identify Which Reference the Caller Uses

Start at the failing line or where the policy is not applied. Record:

- The type of the variable received by the consumer.
- Did that instance come from a constructor parameter, factory, container, or direct `new`?
- Is there a wrapper/decorator/proxy in between?
- Is a new object being created right before the call?

During debugging, you can temporarily log `System.identityHashCode(instance)` alongside its type/creation source to help trace it, though **identity hash codes are not guaranteed unique**. To know whether two references point to the exact same object, use **`==`** in appropriate diagnostic/test code.

### Step 2 — Trace Where the Object Is Created

Search for direct creation paths such as:

~~~java
new ReminderService();
new TransactionalWorker();
factory.createReminderService();
ReflectionFactory.instantiate(ReminderService.class);
~~~

Do not search only for `new`. A factory, serializer, test fixture, builder, or reflection API can also create instances outside the container. Open the relevant factory/creation implementation and verify **whether the result is managed by the container**.

In this step, distinguish **a factory invoked by the container returning a managed bean** from **a factory invoked by business code creating an unmanaged object**. The same `new` statement inside a factory can result in different ownership depending on how the instance is registered.

### Step 3 — Verify the Bean Is Registered in the Right Context

If you expect the container to supply the dependency, check:

- Is the class or factory declared within the scan/registration scope?
- Do profiles, configuration conditions, qualifiers, or bean names match?
- Are there multiple beans for the same abstraction, making the container unable to pick one?
- Are there multiple application contexts or test contexts, each holding its own instances?
- Was the bean excluded from the context by an environment condition?

**Note:** finding a bean in the context is necessary but **not sufficient**. The consumer could still be using a different object it created itself with `new`.

### Step 4 — Inspect the Actual Injection Path and Lifecycle

If the container truly owns the instance, check further:

- Is the dependency passed via constructor, field, or setter?
- Is the corresponding bean post-processor/lifecycle integration present?
- Is the object used before the required initialization step finishes?
- Does any code overwrite the injected field or replace the reference?
- Does the bean have a proxy, and does the caller go **through the proxy**?

With Spring proxy-based AOP, an internal `this.someMethod()` call on the target usually **bypasses interceptors**. Thus, an already Spring-managed bean can still suffer from **self-invocation**, which differs from an object created directly with `new`. Do not confuse the two causes.

### Step 5 — Check Scope and Object Identity

A singleton-scoped service receiving a request-scoped dependency needs a scope-appropriate mechanism (method parameters, framework-supported scoped provider/proxy, etc.). If a consumer creates its own object, it may hold a different instance, out of sync with the container's bean.

Useful questions:

- Is the same binding resolved through the right context?
- Was a second root container accidentally created in a test or background worker?
- Is a bean invoked via proxy in place A but as target/raw instance in place B?
- Is a dependency retained past the request or transaction lifetime?

### Step 6 — Isolate with Tests That Need No Real Infrastructure

To reproduce an injection bug, you do not necessarily need to open a database. You can verify:

- An object created with `new` without manual injection should not be expected to obtain dependencies automatically.
- An object passed dependencies via constructor can run with fakes.
- A managed reference returned by the container receives proper dependencies and runs required callbacks.
- Whether two references truly share the same identity, if the scope contract requires it.

Section 7 builds a **mini-container in Java 17** to demonstrate this exact difference.

### Step 7 — Fix at the Right Boundary, Then Re-verify Business Outcome

Change the code so **the consumer receives its dependency/managed service from the composition root or framework**, instead of creating another object and hoping the container finds it. Afterward, verify **observable behavior**, scope, proxy policy, and cleanup—not just that a field is no longer null.

## 5. Spring Example: Same Class, Two Different Objects

The snippets below are **Spring-specific examples**, not standalone code compiled via `javac Main.java` in the practice section.

### Call Pattern That Risks Bypassing the Container

~~~java
// Spring-specific: anti-pattern example.
@Service
class NotificationFacade {
    void notify(String id) {
        ReminderService service = new ReminderService();
        service.remind(id);
    }
}
~~~

Even though `NotificationFacade` is a managed bean, `new ReminderService()` **still creates a manual instance**. Managed status **does not propagate automatically across `new`** from parent to child.

### Using Constructor Injection Through the Container

~~~java
// Spring-specific: both components are created by Spring under proper configuration.
@Service
class ReminderService {
    private final NoticeGateway gateway;

    ReminderService(NoticeGateway gateway) {
        this.gateway = java.util.Objects.requireNonNull(gateway);
    }

    void remind(String id) {
        gateway.deliver(id);
    }
}

@Service
class NotificationFacade {
    private final ReminderService reminders;

    NotificationFacade(ReminderService reminders) {
        this.reminders = reminders;
    }

    void notify(String id) {
        reminders.remind(id);
    }
}
~~~

When Spring creates `NotificationFacade`, the container resolves `ReminderService` along with `NoticeGateway` per their bindings/scopes, instead of the facade instantiating an unprocessed service itself.

### When a `@Bean` Method Is Valid Despite Containing `new`

~~~java
// Spring-specific: container manages the object returned by @Bean.
@Configuration
class ReminderConfiguration {
    @Bean
    ReminderService reminderService(NoticeGateway gateway) {
        return new ReminderService(gateway);
    }
}
~~~

This is **not** a "used `new` so there is no DI" bug. The bean factory method is part of the composition configuration: the container invokes it per registration, supplies `NoticeGateway`, and manages the returned object under a valid lifecycle. Conversely, a helper instantiated inside the method that is **not returned or registered** does not necessarily become a managed bean.

**Note:** this illustrates common options. Exact post-processing, lifecycle, proxy, and object ownership mechanics depend on the Spring version, bean scope, and configuration. Do not assume the container will close every resource instantiated deep inside a factory.

## 6. Not Just Field Injection: Proxies and Callbacks Are Affected Too

Creating instances outside the container can cause subtler failures than a `NullPointerException`.

| Mechanism | If Object Is Created Directly Outside Container | What to Verify |
| --- | --- | --- |
| **Plain Java constructor injection** | **Still works** if caller passes complete arguments | Is there another constructor allowing creation without dependencies? |
| **Framework-orchestrated field/setter injection** | Usually **does not run automatically** | Did the instance go through the right injection mechanism? |
| **Post-initialize callbacks** like `@PostConstruct` | Not automatically invoked by framework | Which lifecycle owns the callback and does the framework manage the object? |
| **Destroy callbacks** like `@PreDestroy` | Cannot expect container to call it for objects it does not own | Who has the authority and duty to close the resource? |
| **Proxy-based AOP** like transaction/cache/async | Annotations on raw objects do not auto-create proxies | Does the caller receive the proxied bean? Is self-invocation occurring? |
| **Application/request scope** | Direct `new` creates an instance outside binding cache/resolve policy | Are scope, context, and owner correct? |
| **Configuration/qualifier resolution** | Does not automatically pick beans by qualifier to assign fields | Do names/qualifiers and configuration match? |

If an object is created directly yet **its constructor still requires dependencies** and the caller supplies them, business logic can run completely fine without a container. In this case, only **framework-specific features** require extra scrutiny.

### One Call Through a Bean Does Not Guarantee Internal Calls Go Through the Proxy

Suppose Spring creates `PaymentService` and wraps it in a proxy. `checkout()` calls `this.charge()` on the target; `charge()` is configured with an advice. With proxy-based AOP, that internal call can bypass the proxy so the advice does not execute. This is a **call-path issue**, not an unregistered object issue.

Do not patch blindly by adding `@Component` repeatedly or turning the object into a Singleton pattern. Trace caller → proxy → target and identify precisely which call crosses the interceptor boundary.

## 7. Java 17 Practice: An "Orphan" Object and a Managed Object

To understand the mechanism **without Spring**, we write a small `MiniContainer`. The container demonstrates three responsibilities:

1. **Create a `LegacyReminderService`** from a no-arg constructor.
2. **Inject `NoticeGateway` and invoke an init callback** before returning the service to the consumer.
3. **Close the service when the container shuts down**, whereas objects outside the container do not receive this callback automatically.

We also create `ExplicitReminderService` using **explicit constructor injection**. This class works properly when instantiated with `new` in the composition root and can be tested with fakes; it needs no DI container. This is an important control case to avoid the misconception that "DI = ban `new`."

### Complete Code

Save everything in `Main.java`:

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

record Notice(String customerId, String message) {
    Notice {
        Objects.requireNonNull(customerId, "customerId");
        Objects.requireNonNull(message, "message");
        if (customerId.isBlank()) {
            throw new IllegalArgumentException("Blank customerId");
        }
    }
}

@FunctionalInterface
interface NoticeGateway {
    void deliver(Notice notice);
}

// Fake gateway: ghi nhận kết quả, không gọi network thật.
final class RecordingNoticeGateway implements NoticeGateway {
    private final List<Notice> notices = new ArrayList<>();

    @Override
    public void deliver(Notice notice) {
        notices.add(Objects.requireNonNull(notice, "notice"));
    }

    List<Notice> delivered() {
        return List.copyOf(notices);
    }
}

// Mô phỏng lớp cũ dùng setter/field injection và lifecycle hook.
final class LegacyReminderService implements AutoCloseable {
    private NoticeGateway gateway;
    private boolean started;
    private boolean closed;

    // "Container" gọi phương thức này khi lắp ghép.
    void injectGateway(NoticeGateway gateway) {
        if (this.gateway != null) {
            throw new IllegalStateException("Gateway already injected");
        }
        this.gateway = Objects.requireNonNull(gateway, "gateway");
    }

    // "Container" gọi sau khi inject xong.
    void initialize() {
        if (gateway == null) {
            throw new IllegalStateException("Missing gateway injection");
        }
        if (closed) {
            throw new IllegalStateException("Service already closed");
        }
        started = true;
    }

    void remind(String customerId) {
        if (gateway == null) {
            throw new IllegalStateException("Missing injected gateway");
        }
        if (!started || closed) {
            throw new IllegalStateException("Service is not active");
        }
        gateway.deliver(new Notice(customerId, "payment-due"));
    }

    boolean isStarted() {
        return started && !closed;
    }

    @Override
    public void close() {
        if (!closed) {
            closed = true;
            started = false;
        }
    }
}

// Một container học tập tối giản: tạo, tiêm, init và close.
final class MiniContainer implements AutoCloseable {
    private final NoticeGateway gateway;
    private LegacyReminderService singleton;
    private boolean closed;

    MiniContainer(NoticeGateway gateway) {
        this.gateway = Objects.requireNonNull(gateway, "gateway");
    }

    LegacyReminderService reminder() {
        if (closed) {
            throw new IllegalStateException("Container already closed");
        }
        if (singleton == null) {
            LegacyReminderService created = new LegacyReminderService();
            created.injectGateway(gateway);
            created.initialize();
            singleton = created;
        }
        return singleton;
    }

    @Override
    public void close() {
        if (!closed) {
            closed = true;
            if (singleton != null) {
                singleton.close();
            }
        }
    }
}

// Cách mới: dependency bắt buộc được thể hiện ở constructor.
final class ExplicitReminderService {
    private final NoticeGateway gateway;
    private final Clock clock;

    ExplicitReminderService(NoticeGateway gateway, Clock clock) {
        this.gateway = Objects.requireNonNull(gateway, "gateway");
        this.clock = Objects.requireNonNull(clock, "clock");
    }

    void remind(String customerId) {
        Instant now = Instant.now(clock);
        gateway.deliver(new Notice(customerId, "payment-due@" + now));
    }
}

public class Main {
    public static void main(String[] args) {
        RecordingNoticeGateway gateway = new RecordingNoticeGateway();

        // A. Tạo trực tiếp một service cũ: không có injection.
        LegacyReminderService orphan = new LegacyReminderService();
        check(!orphan.isStarted(),
                "Object tạo trực tiếp chưa được initialize");
        expectIllegalState(
                () -> orphan.remind("C-0"),
                "Object tạo trực tiếp phải báo thiếu gateway");

        // B. Container tạo, inject, initialize và quản lý vòng đời.
        LegacyReminderService managed;
        try (MiniContainer container = new MiniContainer(gateway)) {
            managed = container.reminder();
            check(managed == container.reminder(),
                    "Cùng container trả cùng managed instance");
            check(managed != orphan,
                    "Object tạo trực tiếp khác instance trong container");
            check(managed.isStarted(),
                    "Managed instance đã được khởi tạo");

            managed.remind("C-1");
            check(gateway.delivered().equals(
                    List.of(new Notice("C-1", "payment-due"))),
                    "Managed service sử dụng đúng gateway được inject");
        }

        check(!managed.isStarted(),
                "Đóng container phải kết thúc managed service");
        expectIllegalState(
                () -> managed.remind("C-2"),
                "Không dùng lại bean đã kết thúc vòng đời");

        // C. Manual DI đúng: vẫn new, nhưng truyền đủ dependency.
        RecordingNoticeGateway directGateway =
                new RecordingNoticeGateway();
        Clock clock = Clock.fixed(
                Instant.parse("2026-06-01T09:00:00Z"),
                ZoneOffset.UTC);

        ExplicitReminderService direct =
                new ExplicitReminderService(directGateway, clock);
        direct.remind("C-3");

        check(directGateway.delivered().equals(List.of(
                new Notice("C-3",
                        "payment-due@2026-06-01T09:00:00Z"))),
                "Constructor injection chạy không cần container");

        // D. Thiếu dependency: fail fast ngay khi tạo object.
        boolean nullRejected = false;
        try {
            new ExplicitReminderService(null, clock);
        } catch (NullPointerException expected) {
            nullRejected = true;
        }
        check(nullRejected,
                "Constructor phải chặn dependency bắt buộc bị null");

        System.out.println("PASS");
    }

    private static void expectIllegalState(
            Runnable action, String message) {
        boolean failed = false;
        try {
            action.run();
        } catch (IllegalStateException expected) {
            failed = true;
        }
        check(failed, message);
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
~~~

Compile and run with **JDK 17 or later**:

~~~bash
javac -encoding UTF-8 Main.java
java Main
~~~

Expected output:

~~~text
PASS
~~~

### What Does Each Assertion Protect?

| Check | What Is Proven |
| --- | --- |
| `new LegacyReminderService()` is not ready | No automatic inject/init process from the JVM |
| `orphan.remind(...)` throws error | Dependency must be assigned before the service operates |
| `container.reminder() == container.reminder()` | MiniContainer simulates a reused singleton binding |
| `managed != orphan` | Managed object and directly created object **have different identities** |
| Fake gateway receives notice | Instance configured by the container uses the injected dependency |
| Closing container stops `managed` | Lifecycle cleanup applies to objects the container owns |
| `new ExplicitReminderService(gateway, clock)` works properly | Manual DI via constructor **needs no container** |
| Constructor rejects `null` | Mandatory dependency is checked at construction rather than failing late |

**Simulation scope:** `MiniContainer` is not a real DI container. It does not support package scanning, automatic graph resolution, proxies/AOP, circular dependencies, request scope, thread safety, or standard framework callbacks. Its sole purpose is to show that **a managed instance differs from an external instance of the same class created by a caller**. Do not use this code to replace a framework in production.

## 8. Architectural Fixes: Three Main Options

### Option A — Constructor Injection at the Composition Root

This is the clearest default option when you can adjust the design:

~~~java
// Plain Java: the root selects the adapter and supplies dependencies.
NoticeGateway gateway = new EmailNoticeGateway(/* config */);
Clock clock = Clock.systemUTC();

ExplicitReminderService reminders =
        new ExplicitReminderService(gateway, clock);
~~~

This snippet is illustrative; `EmailNoticeGateway` is a hypothetical adapter not defined in `Main.java`. The idea is that **the root chooses the adapter**, while the service only knows the `NoticeGateway` and `Clock` interfaces.

Benefits: dependencies are visible in the constructor, fakes are easy to use, missing dependencies are checked early, no framework coupling. Trade-offs: the composition root must assemble the object graph and manage resources; large applications may use a container to automate this.

### Option B — Consumer Receives Managed Bean from Container

If the project already uses a container and needs its lifecycle/proxy features, let **the container create/configure the service** and inject that service into the consumer, rather than letting the consumer call `new` itself.

~~~java
// Spring-specific: valid when the consumer is also managed by Spring.
@Service
class CheckoutFacade {
    private final ReminderService reminders;

    CheckoutFacade(ReminderService reminders) {
        this.reminders = reminders;
    }
}
~~~

Even in this Spring example, ensure `ReminderService` is properly registered, there are no binding conflicts, profiles/qualifiers match, and the consumer receives a **managed reference** rather than a raw target.

### Option C — Typed Factory or Provider When a New Object Is Needed Each Time

Some objects must be created per request/task and cannot use a pre-injected singleton. In that case, **inject a concretely typed factory** instead of passing a general container into the domain:

~~~java
interface JobSessionFactory {
    JobSession open();
}

interface JobSession extends AutoCloseable {
    void runJob(String id);

    @Override
    void close();
}

final class JobService {
    private final JobSessionFactory sessions;

    JobService(JobSessionFactory sessions) {
        this.sessions = java.util.Objects.requireNonNull(sessions);
    }

    void execute(String id) {
        try (JobSession session = sessions.open()) {
            session.runJob(id);
        }
    }
}
~~~

In the example, `open()`'s contract should state clearly that it returns a **new caller-owned session** and the caller must close it. If a provider returns a container-managed scoped bean, cleanup responsibility may differ. Do not infer lifecycle solely from the word "factory" or "provider."

### Special Case: Injecting into Externally Created Objects

Some frameworks offer APIs to **inject dependencies into an existing object** or integrate with libraries that instantiate objects externally. This is a specialized workaround requiring documentation review to understand the difference between **injecting properties**, **invoking initialization**, **creating proxies**, **registering ownership**, and **teardown**. Never assume an "autowire existing object" call turns that object into a full-fledged managed bean.

If the design can be changed, **constructor injection or a typed factory at the integration boundary** is usually clearer than patching an existing instance.

## 9. Wrong Fixes That Make Bugs Harder

### 9.1. Adding Annotations to the Class While Keeping `new`

~~~java
@Component
class ReminderService { /* ... */ }

// Elsewhere:
ReminderService x = new ReminderService();
~~~

Annotations may register **a container-managed bean**, but they do not transform every `new ReminderService()` into a call fetching that bean. This is a source of **two distinct-identity objects** that are easy to confuse.

### 9.2. Moving Dependencies to Static Fields

~~~java
// Anti-pattern: erasing instance null errors with global state.
static NoticeGateway globalGateway;
~~~

Static fields turn dependencies into global state, making testing difficult, hindering running multiple configurations, and risking unintended data sharing. They do not fix the root cause: **the object was created outside the wiring loop**.

### 9.3. Fetching the Application Context Inside a Business Method

~~~java
// Pseudocode: service looks up from global container itself.
NoticeGateway gateway =
        GlobalApplicationContext.getBean(NoticeGateway.class);
~~~

This approaches **Service Locator**: dependencies are hidden inside the implementation, coupling to the framework increases, and unit tests become hard to isolate. The container has a rightful place at the **composition root**; there is no need to grant global lookup access to every service.

### 9.4. Calling Callbacks Manually While Forgetting Injection and Owner

~~~java
LegacyReminderService service = new LegacyReminderService();
service.initialize(); // Will report missing gateway in the Java 17 example.
~~~

A callback is not a magical dependency generator. If assembling manually, you must **supply all dependencies**, define the lifecycle, and close resources by owner. Calling a callback manually also does not create proxies, scopes, or managed registrations.

### 9.5. Replacing `null` with No-Op So the App Does Not Fail

~~~java
// Anti-pattern if sending notifications is a mandatory requirement.
if (gateway == null) {
    gateway = notice -> { };
}
~~~

This hides wiring errors and can cause the system to **lose critical notifications**. A No-Op is only appropriate when business logic permits a silent mode explicitly selected in configuration/composition root, not as a secret fallback for a missing dependency.

### 9.6. Creating a New Container Per Request

Just to "get the bean," some code accidentally re-initializes the application context for every task. That is not only expensive, it also creates separate singletons, separate pools, and separate lifecycles. Use the **context managed at startup** or a sub-scope following the framework's rules.

## 10. Scope, Proxy, and Lifecycle After Fixing Injection

Fixing the `null` error is only the first part. You must inspect the object graph after changing the creation path.

### Is the Scope Correct?

A singleton bean is usually reused per registration/context. If a service holds request or transaction state, do not turn it into a singleton just because the container can create singletons. Instead of storing `RequestContext` in a singleton field, pass data via method parameters or use a request-scoped provider when supported by the framework.

### Does the Call Go Through the Proxy?

If `@Transactional`, `@Async`, `@Cacheable`, or other advice is present, tests must use **the reference supplied by the container** and verify the call path through the proxy. Do not assume annotations automatically run on a manually created target. Also distinguish self-invocation from an unmanaged instance.

### Who Closes Resources?

If the container owns an HTTP client/pool and supplies it to multiple services, a consumer **must not arbitrarily close the client after each request**. If a factory creates a caller-owned session per call, the session must be closed per operation via `try-with-resources` or an equivalent mechanism.

**A new object lacking container lifecycle** does not mean "every object created with `new` leaks." With valid manual DI, the root or caller can proactively close resources. The right question is: **has the owner been identified and is cleanup guaranteed even when errors occur?**

### What About Partial Initialization Failures?

If a factory opens resource A and then fails to create B, the factory must clean up the resources it still owns before throwing the error. A consumer that never received B cannot close hidden resources allocated during initialization. A DI container can assist cleanup during certain phases, but cannot automatically know about every resource spawned outside its management scope.

## 11. Testing Strategy After Fixing

Do not write just an assertion like "`gateway != null`". The real goal is proving **wiring is right, business behavior is right, and lifecycle is right**.

| Test Layer | How to Execute | What It Verifies |
| --- | --- | --- |
| **Plain Java unit test** | `new ExplicitReminderService(fakeGateway, fixedClock)` | Service uses dependencies properly and produces expected side effects |
| **Wiring test** | Create real composition root or context | Consumer receives right instance; mandatory dependencies resolve |
| **Lifecycle test** | Close context/scope | Callbacks/cleanup match owner and created resources |
| **Proxy integration test** | Invoke via bean from container | Advice/transaction/cache/async applies at intended boundaries |
| **Negative test** | Intentionally omit binding or misconfigure | System fails early, does not silently fall back to No-Op |
| **Scope test** | Create two requests/contexts | State does not leak and shared/reference identity is right |

For example, a test booting a Spring context and calling `applicationContext.getBean(ReminderService.class)` can prove **the bean is created and injection succeeded**. However, it **does not prove** the controller is using that bean if the controller writes `new ReminderService()`. Therefore, you must test the flow **through the actual consumer and real entry point**.

When a service has many dependencies, a low-state fake and assertions on behavior are more useful than verifying every internal call. For critical side effects such as payments, auditing, or sending notifications, checking call counts and content via a recorder is worthwhile because those are **business contracts**.

## 12. Diagnostic Checklist in Code Reviews or Incident Handling

- **[ ] Identified the exact failing instance, rather than relying only on a bean of the same class existing in the container?**
- **[ ] Checked for any `new`, factory, reflection, serializer, or test fixture creating an instance outside the container?**
- **[ ] Does the consumer receive the service via constructor, root, or proper bean registration?**
- **[ ] Do multiple application contexts, scopes, qualifiers, profiles, or bean definitions affect instance selection?**
- **[ ] If DI annotations are present, did the instance actually go through injection and required callbacks?**
- **[ ] If AOP is used, does the caller go through the proxy and does the method match the pointcut?**
- **[ ] Is there self-invocation on the target causing advice to be skipped?**
- **[ ] Does the constructor expose mandatory dependencies and reject null rather than failing late?**
- **[ ] When using a factory/provider, are the scope and ownership of its product clear?**
- **[ ] Are there tests running through the actual consumer to verify behavior, rather than testing the bean in isolation?**
- **[ ] Are resources closed by the right owner on success, error, or shutdown?**
- **[ ] Have global static workarounds, Service Locator, or unintended No-Op fallbacks been removed?**

When reporting a DI bug, record **the reference path** (*who creates → who injects → who calls → who closes*) along with test evidence. That information helps others distinguish injection bugs, bean registration bugs, proxy bugs, and scope bugs—causes with similar symptoms but very different fixes.

## 13. Practice Exercises

**Exercise 1 — Find the orphan instance.** A Spring controller takes `ReminderService` in its constructor, yet still uses `new ReminderService()` inside one method. Draw the two reference paths, indicate which object is managed, and fix it to use the injected instance.

**Exercise 2 — Constructor injection.** Starting from `LegacyReminderService` in the example, remove `injectGateway` and `initialize` if business logic needs no separate init; convert `NoticeGateway` into a mandatory constructor parameter and update `MiniContainer`. Test that missing dependencies are rejected at construction.

**Exercise 3 — `@Bean` and `new`.** Compare `return new ReminderService(gateway)` inside a container-invoked `@Bean` factory with `new ReminderService(gateway)` inside a business method. In which case is the object container-managed? In which case can manual DI still work without container lifecycle/proxy?

**Exercise 4 — Proxy or unmanaged?** A `@Transactional` method does not start a transaction. Build a diagnostic flowchart distinguishing: service created directly with `new`; service is a managed bean with self-invocation; transaction manager/pointcut misconfigured.

**Exercise 5 — Scope and ownership.** The composition root creates a shared pool; the service opens a session per transaction. Identify who owns the pool and who closes the session. Why shouldn't a single session be injected into a singleton service?

**Exercise 6 — Wiring test.** Write a small test creating a managed instance via `MiniContainer`, verifying the same binding returns the same reference, the service is initialized, and the close callback runs after the context closes. Then create `new LegacyReminderService()` to verify it does not automatically receive those steps.

## 14. Self-Check Questions

**Question 1.** Does marking a class with `@Component` mean every `new ClassName()` gets injected by Spring? **No.** Annotations/registrations do not turn every JVM object instantiation into a managed bean.

**Question 2.** Is `new ExplicitReminderService(gateway, clock)` in the composition root a DI bug? **No.** That is valid manual constructor injection if the caller passes full dependencies and manages lifecycle when needed.

**Question 3.** Why isn't seeing `@Autowired` equal to `null` enough to conclude the object was instantiated directly? **Because** other causes exist involving registration, configuration, initialization timing, qualifiers, or using the wrong instance path.

**Question 4.** Is an object returned from a `@Bean` method using `new` inherently unmanaged? **No.** When the container invokes the factory and registers the returned instance, that object is managed under the bean registration mechanism.

**Question 5.** Why can a managed bean still fail to run `@Transactional`? **Possibly** because the call does not go through the proxy, due to self-invocation, or due to misconfigured AOP/transaction settings.

**Question 6.** If a directly created object has complete constructor dependencies, will the container automatically call `@PreDestroy` on it? **Cannot expect it to.** Lifecycle belongs to the owner/management mechanism; manual DI requires cleanup orchestrated by the caller/root.

**Question 7.** What is the most suitable default fix when a business service directly instantiates a collaborator needing DI? **Move the dependency into the constructor**, letting the composition root or container decide instantiation/injection and supply it to the consumer.

## Key Takeaways

- **DI framework annotations are not automatically executed by the JVM** on every object created via `new`. Direct objects can bypass container field/setter injection, lifecycle callbacks, and proxies/interceptors.
- **Diagnose by real references:** trace where created, where passed, and where called; a bean of the same class existing in the container does not guarantee the consumer uses it.
- **Do not ban every `new`.** Manual DI with full constructor injection at the composition root is a valid learning and design practice in plain Java.
- **Fix at the right boundary:** use managed beans when framework features are needed, constructor injection for mandatory dependencies, typed factories/providers when scoped creation is needed; avoid global registries and Service Locator in business logic.
- **Inspect scope, proxy, and ownership next** once `null` errors are resolved. Test consumer behavior, container wiring, and resource cleanup to ensure the system is truly right, not merely able to boot.

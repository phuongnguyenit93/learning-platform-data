# Passing a generic dependency bag to hide real needs

A class can look as though it uses **Dependency Injection (DI)** because it accepts an object through its constructor, while still hiding most of its true needs. For instance, instead of accepting `OrderStore`, `NoticeSender`, and `Clock`, the class accepts only a `Dependencies` or `ApplicationContext` offering `get(Class<T>)`. It then looks up every collaborator itself inside this "bag."

This practice is commonly called a **dependency bag** or a variant of **Service Locator**. It moves lookup out of a global variable into an object passed in, yet **fails to achieve the design purpose of constructor injection**: a reader of the constructor still has no idea what the class needs in order to function.

This lesson belongs to the **Design Errors** chapter of the **Dependency Injection** module. The goal is to recognize a dependency bag, understand why it undermines Inversion of Control (IoC), distinguish an "omnibus service bag" from a meaningful configuration object, and refactor to constructor injection in plain Java 17. We also examine how to keep the composition root, scope, lifecycle, and testing at the right boundaries before considering a DI container.

## 1. Signs of a dependency bag

A suspicious API often looks like this:

~~~java
// Illustrates an anti-pattern: business class receives an unbounded bag.
final class CheckoutService {
    private final Dependencies dependencies;

    CheckoutService(Dependencies dependencies) {
        this.dependencies = dependencies;
    }

    Receipt checkout(Order order) {
        OrderStore store = dependencies.get(OrderStore.class);
        PaymentGateway payment = dependencies.get(PaymentGateway.class);
        AuditSink audit = dependencies.get(AuditSink.class);

        // Process order...
        return null; // Conceptual code only.
    }
}
~~~

The constructor reveals only that `CheckoutService` needs a `Dependencies`; it does not state that the service depends on a repository, payment gateway, and audit sink. To find out, readers must dig into method bodies, conditional branches, helpers, and sometimes inherited code.

Related warning signs:

- Constructor takes `Map<String, Object>`, `Map<Class<?>, Object>`, `ServiceRegistry`, `BeanProvider`, or a general-purpose `ApplicationContext` and looks up dependencies arbitrarily.
- An object named `Services` has dozens of getters for repositories, HTTP clients, clocks, message brokers, feature flags, and every other component; every service gets injected with the whole object.
- Business methods contain `context.getBean(...)`, `registry.resolve(...)`, or `dependencies.require(...)`.
- Dependencies are added in code **without changing constructor signatures** or visibly updating the composition root.
- Tests construct one big bag with many entries, and only hitting an uncommon branch reveals a missing dependency.

Not every object with multiple fields is a dependency bag. What must be determined is whether **that object represents a meaningful concept with a bounded contract**, or is merely a way for consumers to look up arbitrary components across the entire application.

## 2. Why passing a bag via constructor still hides dependencies

Compare two constructors:

~~~java
// Interfaces here are illustrative contracts.
CheckoutService(Dependencies dependencies);

CheckoutService(
        OrderStore store,
        PaymentGateway payment,
        AuditSink audit);
~~~

In the second design, the constructor signature reveals **three required collaborators**. The compiler and IDE tell callers exactly what they must supply. When a need for `Clock` is added, the impact is visible at the constructor and wiring site.

In the first design, the bag is merely **a wide lookup window**. `CheckoutService` still **actively requests** implementations by key at runtime; a missing dependency may only cause an error when execution enters the branch that uses it.

~~~mermaid
flowchart TD
    subgraph Bag["Dependency bag"]
        RootA["Composition root"] --> ContainerA["Dependencies / Map / Registry"]
        ContainerA --> ServiceA["CheckoutService"]
        ServiceA -->|"get(OrderStore.class)"| ContainerA
        ServiceA -->|"get(PaymentGateway.class)"| ContainerA
        ServiceA -->|"get(AuditSink.class)"| ContainerA
    end
    subgraph Explicit["Explicit constructor injection"]
        RootB["Composition root"] --> Store["OrderStore"]
        RootB --> Pay["PaymentGateway"]
        RootB --> Audit["AuditSink"]
        Store --> ServiceB["CheckoutService"]
        Pay --> ServiceB
        Audit --> ServiceB
    end
~~~

The diagram highlights the difference in **decision authority**:

- With a **bag**, the business service looks up dependencies itself from a shared store. This behaves very much like a Service Locator, even though the registry is passed via constructor rather than held in a static field.
- With **explicit constructor injection**, the composition root selects implementations and hands the exact collaborators into the service; the service only uses the contracts it received.

This does not mean every dependency lookup is bad. **The composition root and DI container** naturally need mechanisms to look up/resolve bindings. The problem arises when **business logic** holds a generic lookup API and orchestrates its own dependency fetching.

## 3. Often-overlooked design consequences

### 3.1. Required dependencies surface only at runtime

A service needing only `Dependencies` can be constructed successfully even when the bag lacks `PaymentGateway`. Failure appears when running `checkout()`, or even only for a rare order type.

Conversely, a constructor requiring `PaymentGateway` can use `Objects.requireNonNull(payment, "payment")` to **fail fast at wiring time**. A DI container can also validate bindings when building the object graph.

### 3.2. A bag lets a class's needs grow silently

Initially the service fetches `OrderStore`; later a developer adds `get(EmailSender.class)`. The constructor does not change and callers keep compiling, yet **the runtime contract has changed**.

When dependencies are explicit, this change forces the author to assess: does notification belong to this service's responsibility, which abstraction fits, who creates the instance, and what is its scope?

### 3.3. Tests may simulate only a vague wiring environment

A test populates a bag with all sorts of unrelated services and lets the class fetch whatever it wants. A rarely tested branch using `AuditSink` will break late. Putting fakes into a container **does not guarantee** required dependencies were properly declared.

With constructor injection, unit tests only pass the collaborators the class actually uses; constructing the test object graph becomes simpler and more reliable.

### 3.4. Mutability causes unexpected wiring changes

If the bag has a `register`/`put` method, another component can swap an adapter after the service has already been constructed. If the service performs lookups on **every call**, the same service can end up using two different repositories or senders at different times without any explicit reconfiguration step.

Some registries/containers can be frozen after configuration; that reduces the risk of runtime mutation, yet **does not fix the hidden-dependency problem**.

### 3.5. Scope and lifecycle are obscured

A shared bag may hold instances carrying request state, sessions/transactions, or clients needing closure. Consumers do not know whether they are **borrowing** or **owning** the object; the bag might return an out-of-scope instance. This is especially risky when a singleton-scoped service holds a shared bag and grabs "current request" data without clear boundaries.

### 3.6. The class becomes a magnet for responsibilities

When every service is available inside the bag, adding a feature only requires adding another lookup call. There is no longer the natural pressure from a growing constructor to discuss **splitting responsibilities**. A "convenience bag" can conceal a **God Object** gradually forming.

## 4. Comparing a dependency bag with configuration objects and true facades

Grouping multiple values into one object is not inherently wrong. Distinguish **meaningful value groups**, **business abstractions**, and **general-purpose registries**.

| Object type | Example | Should it be passed to a business service? | Reason |
| --- | --- | --- | --- |
| **Generic dependency bag** | `Dependencies.get(Class<T>)` able to fetch any service | Usually no | Hides needs and permits broad self-lookup |
| **Typed configuration object** | `HttpClientSettings(URI baseUrl, Duration timeout)` | Yes, if the service needs those values | Groups **related values** into one concept |
| **Facade with clear responsibility** | `PaymentProcessor.authorize(...)` | Yes, if it is a proper domain collaborator | Provides cohesive behavior without exposing every service |
| **Typed factory/provider** | `SessionFactory.open()` | Yes, when new or scoped instances are needed | Contract for creating one object type with clear ownership |
| **DI container/registry at composition root** | `container.resolve(OrderService.class)` at bootstrap | Appropriate **at root**; avoid passing into business layer | Wiring site owns resolution |
| **Meaningful request data/context** | `RequestIdentity(userId, traceId)` | Can pass per **call/request** | Represents a single request's data, not a system-wide service store |

Example of a meaningful value object:

~~~java
record HttpClientSettings(
        java.net.URI baseUrl,
        java.time.Duration timeout) {

    HttpClientSettings {
        java.util.Objects.requireNonNull(baseUrl, "baseUrl");
        java.util.Objects.requireNonNull(timeout, "timeout");
        if (timeout.isZero() || timeout.isNegative()) {
            throw new IllegalArgumentException("timeout must be positive");
        }
    }
}
~~~

This is an **immutable configuration with its own meaning**—not an API for grabbing arbitrary databases, clocks, loggers, and queues from across the whole app. By contrast, a `CheckoutDependencies` class with 25 fields created solely to dodge a long constructor can still be a **typed bag**, if it fails to express a cohesive concept.

Nor does a good facade simply re-expose dependencies through dozens of getters:

~~~java
// Not helpful if it is just a bag by another name.
interface AllBusinessServices {
    OrderStore orderStore();
    PaymentGateway paymentGateway();
    AuditSink auditSink();
    EmailSender emailSender();
    // Dozens of other getters...
}
~~~

A genuine facade typically **provides clear behavior**, such as `PaymentProcessor.authorizePayment(...)`, and may coordinate several **internal** dependencies itself. Consumers depend on that behavior rather than seeing all the subcomponents underneath.

## 5. Complete Java 17 example: from dependency bag to explicit constructor

Let us build a simple use case: placing an order, persisting it, and sending a confirmation notice. For deterministic test results, the timestamp comes from a caller-supplied `Clock`.

The legacy `HiddenOrderService` accepts a `DependencyBag` and looks up `OrderStore`, `NoticeSender`, and `Clock` on every call. The improved `ExplicitOrderService` takes those exact three required dependencies in its constructor and stores them in `final` fields.

Both use the same business contracts to compare behavior:

- Valid orders are saved.
- Returns a `Receipt` with the right order ID and timestamp.
- Sends a confirmation notice.
- Rejects saving duplicate order IDs.
- Missing dependency configuration should be detected as early as possible; the example shows the bag detects it later.

Save all of the following code into `Main.java`:

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;

record Order(String id, String sku, int quantity) {
    Order {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(sku, "sku");
        if (id.isBlank() || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid order");
        }
    }
}

record Receipt(String orderId, Instant acceptedAt) {}

record Notice(String orderId, String message) {}

interface OrderStore {
    void save(Order order);

    Optional<Order> findById(String id);
}

final class InMemoryOrderStore implements OrderStore {
    private final Map<String, Order> saved = new HashMap<>();

    @Override
    public void save(Order order) {
        Objects.requireNonNull(order, "order");
        if (saved.putIfAbsent(order.id(), order) != null) {
            throw new IllegalArgumentException("Duplicate order");
        }
    }

    @Override
    public Optional<Order> findById(String id) {
        return Optional.ofNullable(saved.get(id));
    }
}

@FunctionalInterface
interface NoticeSender {
    void send(Notice notice);
}

final class RecordingNoticeSender implements NoticeSender {
    private final List<Notice> notices = new ArrayList<>();

    @Override
    public void send(Notice notice) {
        notices.add(Objects.requireNonNull(notice, "notice"));
    }

    List<Notice> sent() {
        return List.copyOf(notices);
    }
}

// ANTI-PATTERN: registry capable of holding any kind of service.
// register performs type checking, yet consumers still must call require themselves.
final class DependencyBag {
    private final Map<Class<?>, Object> values = new HashMap<>();

    <T> DependencyBag register(Class<T> type, T instance) {
        Objects.requireNonNull(type, "type");
        values.put(type, type.cast(
                Objects.requireNonNull(instance, "instance")));
        return this;
    }

    <T> T require(Class<T> type) {
        Object value = values.get(Objects.requireNonNull(type, "type"));
        if (value == null) {
            throw new IllegalStateException(
                    "Missing dependency: " + type.getSimpleName());
        }
        return type.cast(value);
    }
}

// Old design: constructor signature hides the three real requirements.
final class HiddenOrderService {
    private final DependencyBag bag;

    HiddenOrderService(DependencyBag bag) {
        this.bag = Objects.requireNonNull(bag, "bag");
    }

    Receipt place(Order order) {
        Objects.requireNonNull(order, "order");

        // Look up dependencies inside business logic.
        OrderStore store = bag.require(OrderStore.class);
        NoticeSender sender = bag.require(NoticeSender.class);
        Clock clock = bag.require(Clock.class);

        store.save(order);
        Receipt receipt = new Receipt(order.id(), Instant.now(clock));
        sender.send(new Notice(
                order.id(),
                "Accepted " + order.sku() + " x" + order.quantity()));
        return receipt;
    }
}

// Target design: requirements are declared publicly and validated in constructor.
final class ExplicitOrderService {
    private final OrderStore store;
    private final NoticeSender sender;
    private final Clock clock;

    ExplicitOrderService(
            OrderStore store, NoticeSender sender, Clock clock) {
        this.store = Objects.requireNonNull(store, "store");
        this.sender = Objects.requireNonNull(sender, "sender");
        this.clock = Objects.requireNonNull(clock, "clock");
    }

    Receipt place(Order order) {
        Objects.requireNonNull(order, "order");

        store.save(order);
        Receipt receipt = new Receipt(order.id(), Instant.now(clock));
        sender.send(new Notice(
                order.id(),
                "Accepted " + order.sku() + " x" + order.quantity()));
        return receipt;
    }
}

public class Main {
    public static void main(String[] args) {
        Clock clock = Clock.fixed(
                Instant.parse("2026-06-01T10:00:00Z"), ZoneOffset.UTC);

        // 1. A fully populated bag can still run business logic properly.
        InMemoryOrderStore oldStore = new InMemoryOrderStore();
        RecordingNoticeSender oldSender = new RecordingNoticeSender();
        DependencyBag bag = new DependencyBag()
                .register(OrderStore.class, oldStore)
                .register(NoticeSender.class, oldSender)
                .register(Clock.class, clock);
        HiddenOrderService oldService = new HiddenOrderService(bag);

        Order order = new Order("O-1", "BOOK-7", 2);
        Receipt expected = new Receipt(
                "O-1", Instant.parse("2026-06-01T10:00:00Z"));
        check(oldService.place(order).equals(expected),
                "Thiết kế cũ phải trả receipt đúng");
        check(oldStore.findById("O-1").equals(Optional.of(order)),
                "Thiết kế cũ phải lưu đúng đơn");
        check(oldSender.sent().equals(List.of(
                new Notice("O-1", "Accepted BOOK-7 x2"))),
                "Thiết kế cũ phải phát thông báo");

        // 2. A mutable bag can swap implementations after service creation.
        RecordingNoticeSender replacement = new RecordingNoticeSender();
        bag.register(NoticeSender.class, replacement);
        oldService.place(new Order("O-2", "PEN-1", 1));
        check(oldSender.sent().size() == 1,
                "Sender cũ không nhận thông báo thứ hai");
        check(replacement.sent().equals(List.of(
                new Notice("O-2", "Accepted PEN-1 x1"))),
                "Service cũ đã âm thầm dùng sender mới");

        // 3. Explicit constructor: caller chooses the exact three collaborators.
        InMemoryOrderStore newStore = new InMemoryOrderStore();
        RecordingNoticeSender newSender = new RecordingNoticeSender();
        ExplicitOrderService service =
                new ExplicitOrderService(newStore, newSender, clock);

        check(service.place(order).equals(expected),
                "Thiết kế mới giữ nguyên kết quả công khai");
        check(newStore.findById("O-1").equals(Optional.of(order)),
                "Thiết kế mới lưu đúng đơn");
        check(newSender.sent().equals(List.of(
                new Notice("O-1", "Accepted BOOK-7 x2"))),
                "Thiết kế mới phát đúng thông báo");

        // 4. Missing dependency: bag lets service be built, failing only on call.
        DependencyBag incomplete = new DependencyBag()
                .register(OrderStore.class, new InMemoryOrderStore());
        HiddenOrderService hidden = new HiddenOrderService(incomplete);
        boolean runtimeFailure = false;
        try {
            hidden.place(new Order("M-1", "SKU", 1));
        } catch (IllegalStateException expectedFailure) {
            runtimeFailure = true;
        }
        check(runtimeFailure,
                "Thiết kế bag chỉ phát hiện thiếu dependency khi gọi");

        // 5. Constructor DI rejects missing dependencies right at wiring time.
        boolean constructorFailure = false;
        try {
            new ExplicitOrderService(newStore, null, clock);
        } catch (NullPointerException expectedFailure) {
            constructorFailure = true;
        }
        check(constructorFailure,
                "Constructor phải fail fast với dependency bắt buộc");

        // 6. Separate repository -> separate state, decided by root.
        ExplicitOrderService isolated = new ExplicitOrderService(
                new InMemoryOrderStore(),
                notice -> { },
                clock);
        Receipt separate = isolated.place(
                new Order("ISO-1", "RULER", 1));
        check(separate.orderId().equals("ISO-1"),
                "Cấu hình riêng vẫn hoạt động");
        check(newStore.findById("ISO-1").isEmpty(),
                "Dependency riêng không được làm thay đổi store cũ");

        System.out.println("PASS");
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
~~~

Compile and run with JDK 17 or later:

```bash
javac -encoding UTF-8 Main.java
java Main
```

Expected output:

```text
PASS
```

### Conclusions from the exercise

1. **A bag does not necessarily break business logic immediately.** When all dependencies are present, `HiddenOrderService` can still return correct results. The design error is **a hidden contract and hard-to-control wiring**, not that every execution fails.
2. **A mutable bag can change behavior without recreating the service.** After `bag.register(NoticeSender.class, replacement)`, the old service starts sending notices through the new sender because it looks it up on every call. This can make tests hard to reproduce and configuration changes hard to spot.
3. **An explicit constructor expresses valid initialization preconditions.** Missing `NoticeSender` is caught immediately when calling `new ExplicitOrderService(...)`, without waiting for the first request.
4. **Business outcomes are preserved after refactoring.** Tests verify the receipt, persisted data, and notice—without forcing the service to call a particular internal helper sequence.
5. **Scope remains the root's decision.** The root can share one repository across services or create distinct repositories when isolation is needed. Constructor injection **does not automatically force a singleton**.

**Limitations:** the example runs sequentially and uses `HashMap`/`ArrayList`, unsuitable for multi-threaded sharing without concurrency design. Saving the order and then sending a notice also does not form an atomic transaction: if sending fails after saving succeeds, persisted data remains. Real systems must consider transactions, outbox, retries, or idempotency according to business needs. DI does not solve those automatically.

## 6. Why can a "typed bag" still be a problem?

Some developers replace `Map<String, Object>` with a typed class:

~~~java
final class ApplicationServices {
    OrderStore orderStore() { /* ... */ return null; }
    NoticeSender noticeSender() { /* ... */ return null; }
    Clock clock() { /* ... */ return null; }
    // Every future service gets added here.
}

final class Orders {
    Orders(ApplicationServices services) {
        // Still accepts an object with far too many capabilities.
    }
}
~~~

This is **code illustrating an anti-pattern**, not a standalone compiling implementation. Typed getters cut down on casting mistakes, yet the business service can still access every dependency in the system. True requirements remain hidden from the constructor; whenever `ApplicationServices` grows, there is no signal prompting a class to re-examine its responsibilities.

Proper evaluation is not just asking "is there a `Map`?", but asking:

- **Can a consumer obtain many unrelated services through this object?**
- **Can the consumer grab a new dependency without its constructor changing?**
- **Must a test set up an entire environment just to exercise one small feature?**
- **Is this meaningful data/abstraction, or a miniature container passed deep into the domain?**

An object grouping **three genuinely related dependencies** is not necessarily wrong if it represents **a cohesive contract** and is configured sensibly. Simply renaming `DependencyBag` to `OrderContext` without narrowing its capabilities does not improve the design.

## 7. Refactoring a dependency bag in small steps

In an existing codebase, you do not need to eliminate every bag in one commit. You can replace consumers one by one and verify compatibility.

### Step 1 — Document behavior and actual looked-up dependencies

Read the service implementation and execution branches, listing calls such as:

~~~text
OrderService.place(...)
  -> bag.require(OrderStore.class)
  -> bag.require(NoticeSender.class)
  -> bag.require(Clock.class)
~~~

At the same time, capture the **business contract**: return values, saved data, notifications, and error behavior. Prefer testing observable outcomes rather than asserting how many times `bag.require(...)` was called.

### Step 2 — Introduce a complete constructor and validate dependencies

Introduce a constructor accepting the required dependencies directly:

~~~java
ExplicitOrderService(
        OrderStore store,
        NoticeSender sender,
        Clock clock) {
    this.store = Objects.requireNonNull(store, "store");
    this.sender = Objects.requireNonNull(sender, "sender");
    this.clock = Objects.requireNonNull(clock, "clock");
}
~~~

This snippet is excerpted from the full example. `final` fields assigned in the constructor create an **object graph with fixed relationships** after service initialization, unless a dependency itself is mutable. Do not silently substitute `null` with defaults in the constructor: that easily masks wiring errors.

### Step 3 — Let the composition root unwrap the bag temporarily

When you cannot update every call site at once, a **temporary wiring adapter** can live at the composition root:

~~~java
// Migration illustration; the service type refers to the example above.
OrderStore store = bag.require(OrderStore.class);
NoticeSender sender = bag.require(NoticeSender.class);
Clock clock = bag.require(Clock.class);

ExplicitOrderService service =
        new ExplicitOrderService(store, sender, clock);
~~~

The crucial point: `require(...)` now lives solely at **the composition root** or migration adapter, **never inside the business service**. The root can be updated and verified separately, gradually replacing the bag with explicit adapter creation.

### Step 4 — Migrate callers and remove bag access from the domain

Update service creation sites to use the new constructor. Once no callers need the bag-taking constructor, remove or deprecate the old API according to compatibility policies. If a library has already published a public `Orders(Dependencies)` constructor, removing it can be a breaking change requiring a versioning plan.

Do not keep both paths indefinitely, as the legacy path still allows hidden dependencies to creep back in.

### Step 5 — Revisit scope and ownership

Before finishing, answer: did the old version look up dependencies on every call or retain one instance from construction? Switching to `final` fields can be an **identity/lifecycle change** if the bag previously returned per-request objects or hot-swapped instances.

Do not automatically cache a short-lived `RequestContext` inside a singleton service. If a dependency must be created per operation, inject a **specifically typed factory/provider with a clear contract** instead of handing the whole service registry to the class:

~~~java
// Clear contract: creates only Session, cannot grab arbitrary services.
interface SessionFactory {
    Session open();
}
~~~

If `Session` holds resources, you must also define **who calls `close()`** and when. That is why migration requires checking scope and lifecycle, not just editing constructor signatures.

## 8. Long constructors: a signal to review the design, not an excuse for a bag

A common objection: "If we declare dependencies explicitly, the constructor gets too long." That can be an important signal.

Suppose a `CheckoutService` takes 12 collaborators: repository, payment gateway, fraud checker, inventory, mail, audit, clock, pricing, shipping, tax, feature flags, and metrics. There are at least three possibilities:

1. **The class carries too many responsibilities.** Split use cases or components by role so each class has a cohesive set of dependencies.
2. **A group of collaborators actually forms a meaningful business abstraction.** For example, `PaymentAuthorization` can be a clear port that internally coordinates gateway, fraud, and audit. External services need the "authorize" behavior without knowing every detail.
3. **Some values belong to the call rather than long-lived service state.** User ID, locale, or request tokens can be passed as **method parameters** instead of being injected into a singleton.

### Do not confuse value groups with service groups

An `OrderSubmissionOptions(boolean dryRun, String locale)` can be a sensible **value object** for a call. Yet an `OrderDependencies` object containing ten infrastructure getters is unlikely to be a good abstraction, even with static types and a short constructor.

A practical rule of thumb:

> If a consumer needs a **clearly named behavior**, provide an interface performing that behavior. If a consumer needs three **independent required collaborators**, declare all three. If it only needs a set of **related values**, a configuration/value object may fit.

Do not invent a `ServicesFacade` merely to delegate `getStore()`, `getEmail()`, `getAudit()`, and `getClock()` without a distinct business responsibility.

## 9. Distinguishing Service Locator from a properly used DI container

A DI container typically includes **dependency resolution**. On the surface, a statement like `container.resolve(OrderService.class)` is not necessarily an anti-pattern if placed **at the composition root**.

What must be distinguished is the **usage boundary**:

~~~java
// Can be appropriate: root initializes the application entry point.
OrderService service = container.resolve(OrderService.class);

// Caution: inside a business method resolving arbitrarily.
PaymentGateway gateway = container.resolve(PaymentGateway.class);
~~~

This snippet illustrates a hypothetical container API. In the first example, the application root owns wiring and callers use the resulting service. In the second, the business service depends on the container itself, letting dependencies change silently and making plain Java unit testing difficult.

Some frameworks offer **typed providers**, **scoped proxies**, or container-provided factories to instantiate objects on demand. Injecting `Provider<Session>` **is not automatically a design error** if the consumer truly needs per-task session creation, the provider produces **one specific type**, and lifecycle/ownership are explicit.

Do not turn every resource need into `Provider<Object>` or pass the root container directly throughout the domain. That merely switches from constructor injection to a Service Locator under another name.

## 10. Scope, thread safety, and ownership when eliminating a bag

A dependency bag can hide many lifecycle bugs behind a `get()` API:

| Risk | With a bag | Clarified with explicit DI |
| --- | --- | --- |
| **Hot-swapped instances** | Mutable registry returns different implementations across calls | Inject a fixed dependency or a reconfiguration mechanism with its own contract |
| **Out-of-scope dependencies** | Singleton holds bag and fetches request context regardless of lifetime | Pass request data via methods or typed scoped providers |
| **Unsafe resource sharing** | Every service pulls the same session/connection from the registry | Root shares appropriate pool/factory; supplies sessions per task |
| **Unclear closing responsibility** | Consumer calling `get()` does not know borrowed vs. owned | Document ownership and cleanup on constructor/factory |
| **Not thread-safe** | Bag and objects inside may both be mutable | Assess thread safety per instance/scope |
| **Test contamination** | Singleton bag retains fakes or caches across multiple tests | Each test wires its own object graph; contexts are closed properly |

**Constructor injection does not make a mutable dependency immutable or thread-safe.** It clarifies *which object* is supplied at service construction; implementation quality and scope must still be managed separately.

For resources created by the composition root such as HTTP clients, connection pools, or executors, the root/lifecycle manager usually owns their lifecycle. Consumers receive and use them without closing them after each request unless a contract transfers ownership. For resources created **per call** through a factory, callers may need `try-with-resources` to ensure cleanup even on error.

## 11. Testing: do not assert only lookup calls

Misguided tests often try to prove `HiddenOrderService` called `bag.require(OrderStore.class)` once or requested `Clock.class` third. Those assertions couple tests to **internal mechanics** instead of protecting outcomes.

Separate two groups:

**Behavioral unit tests:** construct `ExplicitOrderService` with a fake `OrderStore`, a recording `NoticeSender`, and `Clock.fixed(...)`; assert the receipt, saved data, notices, and business errors. `Main.java` already demonstrates these outcomes without a mock framework.

**Wiring/integration tests:** construct the real object graph via the composition root or DI container, verifying the right adapters are chosen, required dependencies are present, and scopes/lifecycles/resource ownership are valid.

During migration specifically, you can write **a behavior-comparison test** between the old and new paths, such as verifying both return the same `Receipt`. That does not mean keeping dependency-bag tests forever; once the old path is removed, tests should focus on the new design's contracts.

### Adding tests for error cases

The current example only illustrates fail-fast for **missing dependencies**. In real implementations, also cover:

- `OrderStore.save(...)` throws: no success confirmation is sent.
- Duplicate orders: existing data is not overwritten and no new confirmation is sent.
- Fixed clock so timestamp outcomes are deterministic.
- Fake sender throws after saving: determine persisted state and retry/outbox policy if needed.
- Whether two services injected with a shared repository truly share state as required.

These scenarios carry far more value than counting calls to `get(Class<T>)` on a bag.

## 12. When can grouping dependencies be acceptable?

To avoid extremes, there are places where **grouping multiple dependencies** is a sound design:

1. **Composition root or configuration module:** its actual responsibility is wiring many services. It can use a registry/container as a tool without passing generic lookup APIs deep into the domain.
2. **Factory with a bounded configuration set:** a factory accepting `DatabaseSettings` and `Clock` to build one type of component, provided responsibility boundaries remain clear.
3. **Business aggregate/facade:** grouping collaborators behind a meaningful behavioral interface such as `InventoryReservation` or `PaymentAuthorization`.
4. **Request context holding per-request data:** `RequestIdentity` or `TraceMetadata` can be a value object passed in the proper scope; it is not a store of every service.
5. **Temporary migration adapter:** while refactoring legacy systems, an assembly point may temporarily resolve dependencies from a bag and inject them explicitly into the new class.

The evaluation criterion is not "fewest parameters," but **contract clarity and controlled changeability**. A constructor with three clearly named parameters can be far better than a one-parameter constructor hiding a thousand capabilities.

## 13. Fixing mistakes to avoid

### 13.1. Renaming the bag without changing lookup power

Renaming `ApplicationContext` to `OrderContext` while still letting it fetch any repository, client, or logger does not make dependencies clearer.

### 13.2. Silently falling back for missing dependencies

~~~java
OrderStore store = bag.find(OrderStore.class)
        .orElseGet(InMemoryOrderStore::new);
~~~

In production, missing database configuration can be masked by an in-memory fallback, causing data loss or wrong behavior. For required dependencies, **fail wiring early** rather than picking an unapproved default.

### 13.3. Creating a giant interface to avoid a generic Map

An `AllServices` interface with dozens of getters still grants business services access to everything. Narrow by responsibility or split into ports with clear behavior.

### 13.4. Removing the bag while keeping a static Service Locator

Replacing `bag.require(PaymentGateway.class)` with `GlobalServices.get(PaymentGateway.class)` makes things worse: dependencies remain hidden and now depend on hard-to-isolate global state.

### 13.5. Pushing per-request data into a singleton constructor

Not everything previously fetched from a bag should become a `final` field on a singleton service. Request identity, transactions, or short-lived sessions must follow appropriate lifetimes.

### 13.6. Forcing every object to be injected

Value objects, internal collections, or pure calculation helpers can be created locally. DI focuses on **selecting and using collaborators** the application needs to manage or swap—not forbidding `new` everywhere.

## 14. Practice exercises

**Exercise 1 — Find the real needs.** An `InvoiceService` takes `ApplicationServices` and calls `get(InvoiceStore.class)`, `get(Clock.class)`, and `get(TaxCalculator.class)`. Rewrite the constructor signature to expose those exact three dependencies; add `null` checks and update wiring at the composition root.

**Exercise 2 — Distinguish a bag from config.** Compare `HttpClientSettings(baseUrl, timeout)`, `Map<Class<?>, Object>`, and `PaymentProcessor.authorize(...)`. Which object is meaningful configuration, which is a registry, and which is a behavioral abstraction? Explain why.

**Exercise 3 — Silent scope shift.** `DependencyBag` returned a fresh `RequestContext` for every request, yet after refactoring a developer injects one context into a singleton service's constructor. Predict the bug and fix it with a method parameter or typed scoped provider.

**Exercise 4 — Test wiring failure.** Using `Main.java`, remove `NoticeSender` from the bag and check when the error is detected. Compare with calling `new ExplicitOrderService(store, null, clock)`.

**Exercise 5 — Long constructor.** A class has 10 dependencies, 6 for payment and 4 for sending emails. Propose how to split responsibilities or build two facades with clear behaviors without creating `AllServices`.

**Exercise 6 — Ownership.** A registry returns the same mutable `Connection` for every request, while consumers call `close()` at the end of each request. Explain why this is risky; propose using a shared pool and a factory creating/borrowing connections per task with pool-return rules.

## 15. Self-check understanding

**Question 1.** Does passing `Dependencies` via constructor automatically constitute good constructor injection? **No.** If the service uses that object to perform arbitrary lookups itself, true dependencies remain hidden.

**Question 2.** When can calling `container.resolve(...)` be reasonable? **At the composition root or wiring configuration**, whose job is building the object graph; avoid putting the container inside business logic.

**Question 3.** If `Map<Class<?>, Object>` is replaced with a class having typed getters, does the anti-pattern disappear? **Not necessarily.** If the class remains a store of every service and consumers retain broad lookup rights, the hidden-contract issue persists.

**Question 4.** Why do explicit constructors help fail fast? **Because** required collaborators appear in parameters; missing dependencies can be checked immediately when constructing the service, and containers/roots can verify wiring early.

**Question 5.** Should a constructor with many parameters always be turned into a dependency bag? **No.** Evaluate whether class responsibilities need splitting and which groups genuinely make sense as facades or value objects.

**Question 6.** Should a `SessionFactory` be injected instead of a global session when each transaction needs its own session? **Usually yes**, provided the factory is specifically typed and session scope and ownership are clearly defined.

**Question 7.** What should tests prioritize after removing a dependency bag? **Business outcomes, meaningful side effects, and errors**, plus wiring/scope tests at the composition root, rather than counting internal lookups.

## Takeaways

- **A generic dependency bag hides true requirements** even when the bag itself is passed via constructor. It is usually a form of Service Locator inside business classes.
- **Explicit constructor injection** states exactly which collaborators a class needs, enabling early configuration-error detection, plain Java testing, and object graph control at the composition root.
- **Not every grouping is wrong:** value objects, meaningful configuration, behavioral facades, and typed factories all have a valid place when contracts and responsibilities are clear.
- When refactoring, **do not change syntax alone**: determine whether prior lookups returned shared, per-request, or transient instances, and who owns/closes resources.
- **DI containers/registries should serve wiring**, not become a global lookup API for the domain. The goal of DI/IoC is separating using dependencies from choosing, creating, and wiring them.

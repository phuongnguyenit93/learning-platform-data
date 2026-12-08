# Avoiding Turning a Generic Provider Into a Hidden Service Locator

> **Chapter:** Factory and Provider  
> **Context:** Dependency Injection (DI), Inversion of Control (IoC), constructor injection, composition root, and scope/lifecycle management in plain Java before using a DI container.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **specialized factories**, **typed providers**, and **Service Locator**.
2. Recognize why APIs returning arbitrary dependencies via `get(Class<T>)`, `resolve(String)`, or `Map<String, Object>` can hide dependencies.
3. Decide when to inject an object directly, inject `Provider<T>`, or use a factory for a defined family of objects.
4. Keep implementation selection at the **composition root**, while still allowing variant selection per call when business logic requires it.
5. Write examples and tests in plain Java using **constructor injection** and fakes.
6. Specify policies for **same vs. new instance**, scope, ownership, and error handling from providers/factories.

## 2. Initial Sign: A Service Accepts Only One Resolver

Suppose `OrderService` needs three collaborators: `OrderRepository`, `PaymentGateway`, and `AuditSink`. A common design looks like:

```java
// Counterexample; Order, OrderRepository, PaymentGateway, AuditSink
// are hypothetical business types declared elsewhere.
interface DependencyResolver {
    <T> T resolve(Class<T> type);
}

final class OrderService {
    private final DependencyResolver resolver;

    OrderService(DependencyResolver resolver) {
        this.resolver = resolver;
    }

    void placeOrder(Order order) {
        OrderRepository repository =
                resolver.resolve(OrderRepository.class);
        PaymentGateway gateway =
                resolver.resolve(PaymentGateway.class);
        AuditSink audit = resolver.resolve(AuditSink.class);
        // Process order...
    }
}
```

The constructor only tells us the class needs `DependencyResolver`. Internally, however, `placeOrder` requires three distinct real services. To test this class, the caller must construct a resolver capable of returning the right services; to run in production, the required bindings must be registered. Those requirements are **not visible in the constructor**.

This design leads to:

- **Hidden dependencies:** readers of the constructor signature cannot tell that the service needs a repository, gateway, and audit sink.
- **Runtime configuration failures:** the program compiles even if the registry lacks `PaymentGateway`; the error surfaces only when that lookup branch executes.
- **Bloated test setup:** tests build a fake registry or configure a container instead of passing a few needed fakes.
- **Coupling to the lookup mechanism:** business classes must know how to look up services, rather than only knowing the contracts they use.
- **Hard-to-trace object graph:** dependencies can be queried scattered across many methods, instantiated too late, or resolved in the wrong scope.

Behaviorally, `DependencyResolver` here is a **Service Locator**, even though it is passed through the constructor. **Injecting a locator does not mean the service's true dependencies have been declared via DI.**

## 3. How Do Factory, Provider, and Service Locator Differ?

| API style | Example | Return scope | What need does the consumer expose? |
| --- | --- | --- | --- |
| **Direct injection** | `OrderService(PaymentGateway gateway)` | One prepared dependency | States the exact dependency type needed. |
| **Typed provider** | `Provider<ReportSession>.get()` | One `ReportSession` type | Needs capability to obtain a session at usage time. |
| **Specialized factory** | `MessageSenderFactory.forChannel(channel)` | `MessageSender` instances by channel | Needs capability to choose a sender by a defined context. |
| **General Service Locator** | `resolver.resolve(PaymentGateway.class)` | Any service/binding held by the registry | Shows only registry access, hiding full dependencies. |

**The class name does not decide its nature.** A class named `Factory` with a method `<T> T get(Class<T>)` for any bean can still be a Service Locator. Conversely, a class named `Provider<T>` with `T get()` is not automatically a Service Locator.

### 3.1. A Generically Typed Provider Is a Different Case

```java
interface Provider<T> {
    T get();
}

// ReportSession is an illustrative type defined in the application.
final class ReportService {
    private final Provider<ReportSession> sessions;

    ReportService(Provider<ReportSession> sessions) {
        this.sessions = java.util.Objects.requireNonNull(sessions);
    }
}
```

`Provider<ReportSession>` can supply only `ReportSession` by type contract. The consumer **cannot use this same API to arbitrarily ask for `PaymentGateway` or `OrderRepository`**. A typed provider can make sense when dependency creation must be deferred, a new object must be opened per operation, or an object must be resolved in a valid scope.

However, the `get()` method itself **does not state** whether the object is newly created, cached, shared, or self-closing. Those details must be published in the contract. If a dependency is stable and ready, direct injection is usually simpler.

### 3.2. Other Disguised Variants

A class does not have to be named `ServiceLocator` to cause the same issue. A service might access:

- `ApplicationContext.getBean(...)` or a general container query API.
- `Map<String, Object>` followed by manual casting by key like `"paymentGateway"`.
- `Function<Class<?>, Object>` used to obtain multiple service types.
- An `ApplicationFactory` with dozens of `getRepository()`, `getGateway()`, `getLogger()` methods injected into every class.

If these APIs grant a business service the power to **look up across the entire object graph**, dependencies are hidden just like with a Service Locator. Evaluate **usage** and the breadth of the API, not merely type or class names.

## 4. Stable Dependencies: Put Them Straight Into the Constructor

For dependencies required throughout `OrderService`'s lifetime, the straightforward design is:

```java
// Design example; business interfaces are illustrative types.
final class OrderService {
    private final OrderRepository repository;
    private final PaymentGateway gateway;
    private final AuditSink audit;

    OrderService(
            OrderRepository repository,
            PaymentGateway gateway,
            AuditSink audit) {
        this.repository = java.util.Objects.requireNonNull(repository);
        this.gateway = java.util.Objects.requireNonNull(gateway);
        this.audit = java.util.Objects.requireNonNull(audit);
    }
}
```

Each dependency appears explicitly in the constructor. Tests pass fakes directly; the composition root can select environment-appropriate implementations and wire them before handling requests.

```mermaid
flowchart TB
    Root["Composition root"] -->|"creates and injects"| Orders["OrderService"]
    Orders --> Repo["OrderRepository"]
    Orders --> Pay["PaymentGateway"]
    Orders --> Audit["AuditSink"]
```

Not every dependency must be an interface; injecting a concrete class is still DI. Abstractions are useful when you need a business/infrastructure boundary or the ability to swap implementations.

If a constructor accumulates too many unrelated dependencies, that may signal the service holds too many responsibilities. **Replacing all of them with one general resolver merely hides that signal**, rather than improving the design.

## 5. A Legitimate Case for Injecting a Specialized Factory

A notification system chooses **email or SMS per request**, so selection happens at two levels:

1. **At startup:** create concrete adapters, establish configuration, and manage lifecycles.
2. **When handling a request:** select the business channel according to request data.

A narrowly contracted factory fits this need:

```java
interface MessageSenderFactory {
    MessageSender forChannel(Channel channel);
}
```

The consumer has permission to request **a `MessageSender` for a `Channel`**, without permission to grab arbitrary repositories or gateways. The contract expresses the need to choose a sender by channel; infrastructure implementations are still decided at the composition root.

## 6. Runnable Plain Java Example

Create `Main.java`. The `EmailSender` and `SmsSender` adapters below **print only to the console**; they do not send real emails or SMS.

```java
import java.util.Objects;

enum Channel {
    EMAIL, SMS
}

interface MessageSender {
    void send(String destination, String content);
}

interface MessageSenderFactory {
    MessageSender forChannel(Channel channel);
}

final class EmailSender implements MessageSender {
    @Override
    public void send(String destination, String content) {
        System.out.println("EMAIL to " + destination + ": " + content);
    }
}

final class SmsSender implements MessageSender {
    @Override
    public void send(String destination, String content) {
        System.out.println("SMS to " + destination + ": " + content);
    }
}

// Narrow factory: selects objects already created by the root.
final class ConfiguredSenderFactory implements MessageSenderFactory {
    private final MessageSender emailSender;
    private final MessageSender smsSender;

    ConfiguredSenderFactory(MessageSender emailSender,
                            MessageSender smsSender) {
        this.emailSender = Objects.requireNonNull(
                emailSender, "emailSender");
        this.smsSender = Objects.requireNonNull(
                smsSender, "smsSender");
    }

    @Override
    public MessageSender forChannel(Channel channel) {
        Objects.requireNonNull(channel, "channel");
        switch (channel) {
            case EMAIL:
                return emailSender;
            case SMS:
                return smsSender;
            default:
                throw new IllegalArgumentException(
                        "Unsupported channel: " + channel);
        }
    }
}

final class NotificationService {
    private final MessageSenderFactory senders;

    NotificationService(MessageSenderFactory senders) {
        this.senders = Objects.requireNonNull(senders, "senders");
    }

    void confirmOrder(String orderId,
                      String destination,
                      Channel channel) {
        if (orderId == null || orderId.trim().isEmpty()) {
            throw new IllegalArgumentException("orderId is required");
        }
        if (destination == null || destination.trim().isEmpty()) {
            throw new IllegalArgumentException("destination is required");
        }
        MessageSender sender = Objects.requireNonNull(
                senders.forChannel(
                        Objects.requireNonNull(channel, "channel")),
                "sender");
        sender.send(destination, "Order confirmation " + orderId);
    }
}

public class Main {
    public static void main(String[] args) {
        // Composition root: decides concrete classes and scopes.
        MessageSender email = new EmailSender();
        MessageSender sms = new SmsSender();
        MessageSenderFactory factory =
                new ConfiguredSenderFactory(email, sms);
        NotificationService notifications =
                new NotificationService(factory);

        // Only business parameters vary per call.
        notifications.confirmOrder(
                "ORD-101", "a@example.test", Channel.EMAIL);
        notifications.confirmOrder(
                "ORD-102", "+84000000000", Channel.SMS);
    }
}
```

Compile and run with the JDK:

```bash
javac -encoding UTF-8 Main.java
java Main
```

Expected output:

```text
EMAIL to a@example.test: Order confirmation ORD-101
SMS to +84000000000: Order confirmation ORD-102
```

```mermaid
flowchart TD
    Root["Main.main (composition root)"]
    Email["EmailSender"]
    Sms["SmsSender"]
    Factory["ConfiguredSenderFactory"]
    Service["NotificationService"]

    Root -->|"creates"| Email
    Root -->|"creates"| Sms
    Root -->|"wires"| Factory
    Email --> Factory
    Sms --> Factory
    Root -->|"constructor injection"| Service
    Service -->|"forChannel(channel)"| Factory
```

**Why does this design prevent the factory from becoming a Service Locator?** `NotificationService` does not look up arbitrary services by `Class` or string key. It needs solely the capability to pick a `MessageSender` for a defined `Channel`. Creating `EmailSender` and `SmsSender` stays at the startup boundary; the service merely uses the contract.

**Note on the name "factory":** `ConfiguredSenderFactory` **does not create a new sender on every `forChannel` call**. It returns instances passed into its constructor. "Factory" here denotes an object provisioning/selecting products from a meaningful family; the sharing policy is explicitly stated. If fresh creation is needed, design the contract accordingly.

### 6.1. Not Every Case Needs a Factory

If all notifications from a service go through a single channel chosen at startup, consider injecting `MessageSender` directly:

```java
final class SimpleNotificationService {
    private final MessageSender sender;

    SimpleNotificationService(MessageSender sender) {
        this.sender = java.util.Objects.requireNonNull(sender);
    }

    void notify(String destination, String message) {
        sender.send(destination, message);
    }
}
```

A factory is worth adding only when there is a real requirement for **variant selection, timed initialization, or scope**. Every extra abstraction carries comprehension and maintenance cost.

## 7. Testing in Plain Java Without Building a Registry

Keep `Main.java` from section 6 and create `NotificationServiceTest.java` in the same directory:

```java
final class RecordingSender implements MessageSender {
    int callCount;
    String lastDestination;
    String lastContent;

    @Override
    public void send(String destination, String content) {
        callCount++;
        lastDestination = destination;
        lastContent = content;
    }
}

public class NotificationServiceTest {
    public static void main(String[] args) {
        RecordingSender email = new RecordingSender();
        RecordingSender sms = new RecordingSender();
        MessageSenderFactory factory =
                new ConfiguredSenderFactory(email, sms);
        NotificationService service = new NotificationService(factory);

        service.confirmOrder("ORD-A", "a@example.test", Channel.EMAIL);
        check(email.callCount == 1, "EMAIL should be used");
        check(sms.callCount == 0, "SMS must not be used yet");
        check("a@example.test".equals(email.lastDestination),
                "Wrong EMAIL destination");
        check("Order confirmation ORD-A".equals(email.lastContent),
                "Wrong EMAIL content");

        service.confirmOrder("ORD-B", "0900000000", Channel.SMS);
        check(email.callCount == 1, "EMAIL should not be reused");
        check(sms.callCount == 1, "SMS should be used");
        check("0900000000".equals(sms.lastDestination),
                "Wrong SMS destination");
        check("Order confirmation ORD-B".equals(sms.lastContent),
                "Wrong SMS content");

        boolean rejected = false;
        try {
            service.confirmOrder(" ", "ignored", Channel.EMAIL);
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }
        check(rejected, "Blank order ID must be rejected");
        check(email.callCount == 1, "Invalid request must not send");

        boolean nullRejected = false;
        try {
            new NotificationService(null);
        } catch (NullPointerException expected) {
            nullRejected = true;
        }
        check(nullRejected, "Required factory must be non-null");

        System.out.println("PASS");
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
```

```bash
javac -encoding UTF-8 Main.java NotificationServiceTest.java
java NotificationServiceTest
```

Expected output: `PASS`. The test shows the service sends through the right adapter, invalid data is rejected, and the constructor expresses mandatory dependencies. It does not verify network delivery; that belongs in integration tests with a real adapter.

## 8. When a Provider Is Valid for Obtaining or Creating Objects at the Right Time

A typed provider such as `Provider<ReportSession>` or `Supplier<ReportSession>` can fit when a session must appear **per execution** instead of being retained for the service's entire lifetime.

Even so, `get()` does not inherently mean "create a new instance". It may return a singleton, a per-request instance, or a newly created object, depending on implementation. The contract should clarify:

- Does each call return **the same or a different instance**?
- Can it return `null` or throw an exception? How are operational errors reported?
- Can the result be shared across multiple threads?
- **Who owns and closes** the returned object?
- If partial initialization fails, who cleans up already opened resources?

### 8.1. Factory Opening Resources: Caller Owns the Result

```java
// Standalone example illustrating a session-creation contract.
interface ReportSession extends AutoCloseable {
    void export(String reportId);

    @Override
    void close();
}

interface ReportSessionFactory {
    /** Opens a new session; caller is responsible for closing. */
    ReportSession open();
}

final class ReportExporter {
    private final ReportSessionFactory sessions;

    ReportExporter(ReportSessionFactory sessions) {
        this.sessions = java.util.Objects.requireNonNull(sessions);
    }

    void export(String reportId) {
        try (ReportSession session = sessions.open()) {
            session.export(reportId);
        }
    }
}
```

Here `ReportExporter` **borrows** the injected `ReportSessionFactory`, yet **owns the new session** returned by `open()` per contract. `try-with-resources` closes the session when the operation finishes, even if `export(...)` throws an exception.

In contrast, `ConfiguredSenderFactory.forChannel(...)` returns **shared senders** created by the composition root. `NotificationService` **must not close** those senders after each send.

| Case | Who usually owns the result? | Lifecycle rule |
| --- | --- | --- |
| `forChannel(EMAIL)` returns shared adapter | Composition root | Consumer uses it without closing. |
| `open()` creates short-lived session | Caller if contract specifies | Used and closed within the same unit of work. |
| Pool issues a `Connection` | Pool owns underlying resource; caller owns lease | Connection's `close()` usually returns the lease to the pool; pool's owner shuts down the pool. |
| Provider returns per-request object | Scope manager/owner per contract | Do not retain directly in a singleton after the request expires. |

The keywords `Factory` or `Provider` do not establish ownership automatically. It must be stated explicitly in the API.

## 9. Scope, Concurrency, and Dependency Cycles

### 9.1. A Provider Does Not Automatically Guarantee Thread Safety

If a factory always returns a shared adapter, that adapter must meet cross-thread sharing requirements. If a factory creates a new object each time, that object may still depend on an unsafe underlying resource. **Scope and thread safety are separate commitments**, not inferable from the return type `T` alone.

### 9.2. Do Not Retain Request Resources in a Singleton

An application-lived service must not fetch `RequestSession` from a provider once in its constructor and retain it forever when the session is valid for only one request. If a session is needed per operation, open and close it within the operation's scope, or inject a clear factory/scope manager.

### 9.3. A Lazy Provider Does Not Automatically Break Logical Cycles

`Provider<B>` can defer creating or resolving `B` to bypass certain initialization cycle errors. However, if `A` calls `B` and `B` calls `A` without a termination condition, the behavioral cycle remains. When encountering a circular dependency, inspect responsibility boundaries and the object graph before using laziness/proxies to route around it.

### 9.4. Allocation Error Handling

A factory opening new connections can throw exceptions due to missing configuration or unavailable external services. The contract must state how errors are reported, retry conditions, and cleanup of partially created resources. For mandatory, stable dependencies, validating configuration at the composition root usually surfaces errors earlier.

## 10. When Does a Specialized Factory Become Distorted?

Signs requiring review:

1. An `ApplicationFactory` is injected into every service and keeps growing with `getRepository()`, `getPaymentGateway()`, `getClock()`...
2. A factory exposes `<T> T create(Class<T> type)` for **any class**, rather than a contracted product family.
3. A service obtains `Map<String, Object>` or `Supplier<Object>` and casts by configuration strings.
4. The same stable dependency is repeatedly looked up at runtime when it could be injected directly.
5. A business change merely adds another lookup deep inside a method, so constructors no longer reflect growing needs.

A factory is **not bad** for having multiple implementations. `FormatterFactory.forLocale(locale)` or `MessageSenderFactory.forChannel(channel)` makes sense when context-driven selection is part of the contract. The key question is: does the factory supply **one specific capability**, or grant the consumer **access to query the entire container**?

## 11. Keeping Container Lookups at the Right Boundary

When using a DI container, registry/binding mechanisms may be necessary during bootstrap. The composition root is allowed to know concrete implementations, configuration, and container APIs to construct the object graph:

```text
Main / composition root
    ├── validates configuration
    ├── creates EmailSender and SmsSender
    ├── creates ConfiguredSenderFactory(email, sms)
    └── creates NotificationService(senderFactory)
            └── each request calls forChannel(channel)
```

In plain Java, you can write the `new` statements in `Main.main`. When using Spring or another container, bindings and bootstrap can build/wire the object graph automatically. **Business classes should still declare dependencies via constructors or a narrow factory contract**, avoiding direct calls to `container.getBean(...)` to request arbitrary beans.

Not every use of a container API is a bug: framework integration layers, module wiring, and scope managers may need it. Confine that access within the **startup/infrastructure boundary**.

## 12. Process for Refactoring Away from a Hidden Service Locator

1. **Find all lookup points:** catalog `resolve(Class)`, `get(String)`, or registry reads inside each service.
2. **List real dependencies:** mark which types are mandatory, optional, or vary per request.
3. **Move stable dependencies to constructors:** allow tests to pass fakes directly and validate `null` on construction.
4. **Convert dynamic lookups to narrow factories when needed:** e.g. `MessageSenderFactory.forChannel(channel)`, `ReportSessionFactory.open()`.
5. **Wire at the composition root:** create adapters, set up factories and scopes, and pass dependencies into consumers.
6. **Delete the resolver from business logic:** remove general service-lookup code and avoid leaving both paths running in parallel.
7. **Test each part separately:** service with fakes, factory against its contract, bootstrap with valid/invalid configs, and real adapters via appropriate integration tests.

If after refactoring a constructor has too many independent dependencies, review the class's responsibility boundaries. Do not bundle everything into a `DependenciesBag` or locator merely to make the signature look shorter.

## 13. Common Misconceptions

**"Every provider is a Service Locator."** False. A typed `Provider<T>` can be an explicit dependency when lazy or per-call lifecycles are needed; the problem is arbitrary lookup capability and hidden dependencies.

**"Passing a locator via constructor achieves DI."** Insufficient. The consumer still decides internally within methods which services to pull.

**"A factory must always create via `new`."** Not required. A factory can return an existing instance, draw from a pool, or create fresh; semantics must be documented.

**"With a DI container, you don't need a composition root."** Containers assist with wiring, yet you still need bootstrap, scope policies, ownership, and implementation choices.

**"An interface guarantees two implementations are equivalent."** The compiler protects only signatures and types; behavioral contracts, errors, retries, and resource rules must be designed and tested.

**"Grouping all dependencies into one factory reduces coupling."** A generic factory used across the application usually becomes a central coupling hub and obscures the object graph.

## 14. Self-Practice Exercises

**Exercise 1 — Classify:** Compare `A(PaymentGateway gateway)`, `B(Provider<PaymentGateway> gateway)`, and `C(DependencyResolver resolver)`. Which explicitly states direct dependencies? Which fits lazy/per-call usage? Which is likely a Service Locator?

**Exercise 2 — Refactor:** `ReportService` calls `resolve(Clock.class)`, `resolve(ReportRepository.class)`, and `resolve(PdfRenderer.class)`. Write an explicit constructor. If the renderer varies by each request's report format, how would you design a narrow factory?

**Exercise 3 — Test:** Add to `NotificationServiceTest` a `Channel.SMS` case with a blank destination. Verify neither fake receives additional calls. What does the test prove, and what does it not yet prove?

**Exercise 4 — Resource ownership:** `ReportSessionFactory.open()` creates a closeable session. Why shouldn't that session be kept inside a singleton? Write out `try-with-resources` for one report export.

**Exercise 5 — Distorted factory:** An `ApplicationFactory` has `<T> T get(Class<T>)` and is injected into dozens of services. Why doesn't renaming `ServiceLocator` to `ApplicationFactory` improve explicitness?

**Hints:** (1) `A` is direct, `B` is a reasonable typed provider when timing/scope demands it, `C` easily hides dependencies. (2) Inject `Clock`, `ReportRepository`, `PdfRenderer`; if format-based selection is needed, inject `RendererFactory.forFormat(format)` returning renderers under the same contract. (3) The test verifies validation and lack of side effects; it does not verify networking. (4) A unit-of-work session should be created, used, and closed within scope; `try (ReportSession s = factory.open()) { ... }`. (5) The API still lets services fetch anything, so the constructor shows only a locator while real dependencies remain hidden.

## 15. Remember

**A narrowly typed provider can be a useful DI tool; a generic provider granting arbitrary lookup rights easily becomes a hidden Service Locator.** Let constructors declare mandatory dependencies, and use factories/providers only when variant selection or control over creation timing and scope is truly needed. Place creation and concrete implementation selection at the **composition root**, specify resource ownership, and test independently in plain Java before adopting a DI container.

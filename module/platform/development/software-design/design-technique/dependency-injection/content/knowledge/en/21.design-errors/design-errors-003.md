# Objects creating dependencies internally despite using DI

## Learning objectives

After this lesson, you will be able to:

- Detect cases where a class **already uses Dependency Injection (DI) yet still creates collaborators internally** with `new` inside a constructor, field initializer, or business method.
- Distinguish creating **behavioral/resource-holding dependencies** from creating **data/value objects** for a single operation, without mechanically applying a "forbid every `new`" rule.
- Explain the harm of hidden dependencies on **implementation replacement, testing, configuration, scope, and resource ownership**.
- Fix the issue using **constructor injection**, a **composition root**, interfaces with clear contracts, or **narrow factories** for per-operation dependencies.
- Recognize the limits of DI containers: an application-instantiated object does not automatically receive framework dependency injection, proxies, or lifecycle hooks.
- Test in **plain Java** to prove the business class actually uses its injected dependencies instead of instantiating different implementations itself.

This lesson belongs to the **Design Errors** chapter of the **Dependency Injection (DI) and Inversion of Control (IoC)** module. DI separates *using* a dependency from *creating and wiring* it. Constructor injection, a composition root, and scope/lifecycle management are the tools to implement this in plain Java before scaling to a DI container. A common mistake is **injecting only partially** while letting the business class create other collaborators itself. The class interface may look "DI-enabled," yet actual dependencies remain hard-coded.

## 1. Scenario: payment is injected, yet the receipt sender is still created internally

Suppose an application handles an order-processing flow:

1. Call the payment gateway.
2. Record the paid status.
3. Send a receipt.

The following snippet is a **counter-example**. The interfaces and classes will be defined in full in Section 4:

```java
// Condensed counter-example, not meant as a standalone runnable program.
final class WrongCheckoutService {
    private final PaymentGateway payments;
    private final OrderRepository orders;

    WrongCheckoutService(PaymentGateway payments) {
        this.payments = payments;                  // Injected.
        this.orders = new InMemoryOrderRepository(); // Yet creates repository itself!
    }

    boolean checkout(OrderRequest order) {
        if (!payments.charge(order)) {
            return false;
        }

        orders.markPaid(order);
        ReceiptNotifier receipts =
                new ConsoleReceiptNotifier();       // Creates collaborator internally again!
        receipts.notifyPaid(order);
        return true;
    }
}
```

A reader looking only at `WrongCheckoutService(PaymentGateway payments)` would think the service has **one required dependency**. In reality, it also uses `OrderRepository` and `ReceiptNotifier`. Worse still, the choice of `InMemoryOrderRepository` and `ConsoleReceiptNotifier` is **hard-coded inside business code**.

Ask yourself: if production needs `DatabaseOrderRepository` and `EmailReceiptNotifier`, where do you change it? If you want to test checkout without writing to a real repository or printing to the console, can these two collaborators be swapped? If a notifier holds a connection that needs closing, who manages it?

The problem is **not that the `new` keyword itself is wrong**, but that **the code using a collaborator is also deciding how to create that collaborator**.

### Extent of hidden dependencies

| Observation point | What a reader might assume | Reality in the counter-example |
| --- | --- | --- |
| Constructor | Only needs `PaymentGateway` | Also needs a concrete repository and notifier |
| Testing | Dependencies can be swapped with fakes | Cannot inject fake repository/notifier through the current API |
| Configuration | Composition root chooses the environment | Service chooses in-memory and console regardless of configuration |
| Swapping implementations | Change at the wiring site | Must edit the service's code |
| Scope | Wiring site manages lifetimes | Repository created in constructor; notifier created per checkout |
| Cleanup | Resource owner manages closing | No contract on who closes the internally created notifier |

**Key warning sign:** a constructor accepting an interface **does not prove** DI has been applied consistently. You must inspect all **collaborators** the class uses, including instances created in field initializers, constructors, business methods, and static accessors.

## 2. Inspecting the object graph reveals the problem

By convention, `A → B` means **A uses B**.

### Graph after initialization in the flawed design

```mermaid
flowchart LR
    M["Main / composition root"] -->|injects| S["WrongCheckoutService"]
    M -->|creates/supplies| P["PaymentGateway"]
    S -->|injected reference| P
    S -->|self-news in constructor| R["InMemoryOrderRepository"]
    S -.->|self-news on every checkout| N["ConsoleReceiptNotifier"]
```

Here, `Main` controls only one edge: `WrongCheckoutService → PaymentGateway`. The remaining two edges **are constructed internally by the service**. Changing configuration in `Main` does not remove those `new` calls.

### Graph after fixing with constructor injection

```mermaid
flowchart LR
    M["Main / composition root"] -->|creates| P["PaymentGateway"]
    M -->|creates| R["OrderRepository"]
    M -->|creates| N["ReceiptNotifier"]
    M -->|injects all three| S["CheckoutService"]
    S -->|payments| P
    S -->|orders| R
    S -->|receipts| N
```

Now **creation and usage** are separated. `CheckoutService` receives the capabilities it needs, while `Main` chooses implementations and wires them. A core aspect of IoC is that the service **does not control the creation of the collaborators** it requires.

With a clear graph, we can read the constructor to learn **all required dependencies**, and swap a concrete instance at the composition root without modifying business code.

## 3. Distinguish kinds of `new` before refactoring

Do not fix this error by putting **every** object into a DI container. Some uses of `new` are right and necessary:

| Created object | Usually needs injection? | Reason |
| --- | --- | --- |
| `new OrderRequest(...)` | **No**, if it is just a per-call DTO | Holds runtime data; not a long-lived/configured collaborator |
| `new Money(...)` / `new Address(...)` | **No**, if it is a value object | Represents a value; the intent is creating a new value itself |
| `new CheckoutResult(...)` | **No**, if it is a business outcome | Produced by processing to return to the caller |
| `new DemoPaymentGateway()` in `Main` | **Often appropriate** | The composition root is responsible for selecting implementations and creating dependencies |
| `new DatabaseOrderRepository(...)` in `CheckoutService` | **Usually avoid** | The service decides infrastructure and collaborator lifecycle itself |
| `new SmtpClient(...)` on every `checkout` | **Usually avoid** | Hard-codes configuration and may repeatedly open connections without cleanup |
| `new ReportSession(...)` in a dedicated factory | **Can be appropriate** | A factory with a narrow contract owns creating per-operation resources |
| `new InternalFormatHelper()` | **Context-dependent** | If the helper is pure, unconfigured, and not a variation point, direct creation can be simpler than DI |

**A better criterion than "ban `new`":** if an object is a **behavioral collaborator**, a point of substitution/testing, or a resource owner, consider moving its creation decision to **the composition root or a dedicated factory**. If the object is **data produced by business logic**, creating it directly is usually completely fine.

Similarly, merely creating an interface for a class does not improve DI: an interface is meaningful when it expresses a **contract the consumer needs** and helps decouple responsibilities/implementations. Creating numerous one-to-one interfaces with no need for substitution can make an architecture harder to read.

## 4. Complete plain Java: fixing the design from the wiring site

The example uses an in-memory repository, simulated payment, and console receipt output. It does not transfer money or send real notifications. All business dependencies of `CheckoutService` are visible in its constructor.

Save all of the following into **`Main.java`** (JDK 8 or later):

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

// DTO for a single checkout, not a service a DI container needs to create.
final class OrderRequest {
    final String orderId;
    final String recipient;
    final long amountVnd;

    OrderRequest(String orderId, String recipient, long amountVnd) {
        this.orderId = requiredText(orderId, "orderId");
        this.recipient = requiredText(recipient, "recipient");
        if (amountVnd <= 0) {
            throw new IllegalArgumentException("amountVnd phải dương");
        }
        this.amountVnd = amountVnd;
    }

    static String requiredText(String value, String name) {
        Objects.requireNonNull(value, name);
        if (value.trim().isEmpty()) {
            throw new IllegalArgumentException(name + " không được rỗng");
        }
        return value;
    }
}

// Contracts that CheckoutService needs to use.
interface PaymentGateway {
    boolean charge(OrderRequest request);
}

interface OrderRepository {
    void markPaid(OrderRequest request);
}

interface ReceiptNotifier {
    void notifyPaid(OrderRequest request);
}

// Result data for a single processing run.
final class CheckoutResult {
    final boolean paid;
    final String status;

    private CheckoutResult(boolean paid, String status) {
        this.paid = paid;
        this.status = Objects.requireNonNull(status, "status");
    }

    static CheckoutResult paid() {
        return new CheckoutResult(true, "PAID");
    }

    static CheckoutResult declined() {
        return new CheckoutResult(false, "PAYMENT_DECLINED");
    }
}

// Consumer knows only the contracts; does not create repository or notifier itself.
final class CheckoutService {
    private final PaymentGateway payments;
    private final OrderRepository orders;
    private final ReceiptNotifier receipts;

    CheckoutService(PaymentGateway payments,
                    OrderRepository orders,
                    ReceiptNotifier receipts) {
        this.payments = Objects.requireNonNull(payments, "payments");
        this.orders = Objects.requireNonNull(orders, "orders");
        this.receipts = Objects.requireNonNull(receipts, "receipts");
    }

    CheckoutResult checkout(OrderRequest request) {
        Objects.requireNonNull(request, "request");

        if (!payments.charge(request)) {
            return CheckoutResult.declined();
        }

        orders.markPaid(request);
        receipts.notifyPaid(request);
        return CheckoutResult.paid();
    }
}

// Simulated provider; does not call a bank.
final class DemoPaymentGateway implements PaymentGateway {
    @Override
    public boolean charge(OrderRequest request) {
        System.out.println("[DEMO] Charge " + request.amountVnd
                + " VND cho " + request.orderId);
        return true;
    }
}

// Simulated provider; does not use a database.
final class InMemoryOrderRepository implements OrderRepository {
    private final Map<String, Boolean> paid = new HashMap<>();

    @Override
    public void markPaid(OrderRequest request) {
        paid.put(request.orderId, true);
        System.out.println("[DEMO] Mark PAID " + request.orderId);
    }

    boolean isPaid(String orderId) {
        return Boolean.TRUE.equals(paid.get(orderId));
    }
}

// Simulated provider; does not send real emails.
final class ConsoleReceiptNotifier implements ReceiptNotifier {
    @Override
    public void notifyPaid(OrderRequest request) {
        System.out.println("[DEMO] Receipt " + request.orderId
                + " -> " + request.recipient);
    }
}

// Composition root: chooses implementations and wires the graph.
public class Main {
    public static void main(String[] args) {
        PaymentGateway payments = new DemoPaymentGateway();
        InMemoryOrderRepository orders = new InMemoryOrderRepository();
        ReceiptNotifier receipts = new ConsoleReceiptNotifier();

        CheckoutService checkout =
                new CheckoutService(payments, orders, receipts);

        // Per-request data is created at the handling site.
        OrderRequest request =
                new OrderRequest("DH-003", "khach@example.com", 125_000L);
        CheckoutResult result = checkout.checkout(request);

        System.out.println("Kết quả: " + result.status);
        System.out.println("Repository PAID: "
                + orders.isPaid(request.orderId));
    }
}
```

Run:

```bash
javac -encoding UTF-8 Main.java
java Main
```

Expected output:

```text
[DEMO] Charge 125000 VND cho DH-003
[DEMO] Mark PAID DH-003
[DEMO] Receipt DH-003 -> khach@example.com
Kết quả: PAID
Repository PAID: true
```

### Reading the code by creation and usage roles

| Component | Who creates/supplies it? | Who uses it? | Notes |
| --- | --- | --- | --- |
| `DemoPaymentGateway` | `Main` | `CheckoutService` via `PaymentGateway` | Easy to replace with another adapter or fake |
| `InMemoryOrderRepository` | `Main` | `CheckoutService` via `OrderRepository` | Wiring site may know the concrete implementation |
| `ConsoleReceiptNotifier` | `Main` | `CheckoutService` via `ReceiptNotifier` | No longer instantiated via `new` inside business logic |
| `CheckoutService` | `Main` | `Main` calls `checkout(...)` | Holds three required collaborators in `final` fields |
| `OrderRequest` | Caller at processing time | `CheckoutService` | Short-lived data object, no container needed |
| `CheckoutResult` | `CheckoutService` via static factory methods | Caller receiving result | Result data generated by business logic |

**Creating a new `CheckoutResult` inside the service does not violate DI**: it does not decide infrastructure providers and does not open shared resources. By contrast, previously creating `ConsoleReceiptNotifier` directly chose a replaceable collaborator, so it had to be moved outside.

### What improved?

The constructor now clearly declares:

```java
CheckoutService(PaymentGateway payments,
                OrderRepository orders,
                ReceiptNotifier receipts)
```

If a required dependency is missing, `Objects.requireNonNull(...)` fails immediately when creating the service. If an environment uses a different gateway/notification channel, simply swap the object in `Main`. For testing, pass fakes into the constructor without modifying `CheckoutService`.

**Business limitation of the demo:** after payment succeeds, an error in `markPaid(...)` or `notifyPaid(...)` can leave partial side effects. DI does not automatically provide distributed transactions, idempotency, or safe retry workflows. Real systems must design transaction, state, and compensation policies separately.

## 5. Testing to detect leftover internal collaborator creation

A practical sign of a hidden dependency is: **a test passes in a fake yet still observes side effects from the real implementation**. For example, a fake notifier is passed in, yet the service still calls `new ConsoleReceiptNotifier()` inside `checkout(...)`, so the test fails to observe delivery events on the fake.

With the fixed service, three fakes can record events in order. Create **`CheckoutServiceCheck.java`** next to `Main.java`:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public class CheckoutServiceCheck {
    static final class FakePayment implements PaymentGateway {
        final List<String> events;
        boolean approve = true;
        int calls;

        FakePayment(List<String> events) {
            this.events = events;
        }

        @Override
        public boolean charge(OrderRequest request) {
            calls++;
            events.add("charge:" + request.orderId);
            return approve;
        }
    }

    static final class FakeOrders implements OrderRepository {
        final List<String> events;
        int marks;

        FakeOrders(List<String> events) {
            this.events = events;
        }

        @Override
        public void markPaid(OrderRequest request) {
            marks++;
            events.add("markPaid:" + request.orderId);
        }
    }

    static final class FakeReceipts implements ReceiptNotifier {
        final List<String> events;
        int sends;

        FakeReceipts(List<String> events) {
            this.events = events;
        }

        @Override
        public void notifyPaid(OrderRequest request) {
            sends++;
            events.add("receipt:" + request.orderId);
        }
    }

    public static void main(String[] args) {
        List<String> events = new ArrayList<>();
        FakePayment payment = new FakePayment(events);
        FakeOrders orders = new FakeOrders(events);
        FakeReceipts receipts = new FakeReceipts(events);

        // No framework or container startup.
        CheckoutService service =
                new CheckoutService(payment, orders, receipts);

        OrderRequest first =
                new OrderRequest("TEST-01", "a@example.com", 70_000L);
        CheckoutResult paid = service.checkout(first);

        if (!paid.paid || !"PAID".equals(paid.status)
                || payment.calls != 1 || orders.marks != 1
                || receipts.sends != 1
                || !events.equals(Arrays.asList(
                        "charge:TEST-01",
                        "markPaid:TEST-01",
                        "receipt:TEST-01"))) {
            throw new AssertionError("Sai luồng khi thanh toán thành công");
        }

        // Declined path: repository/notifier must not be called.
        payment.approve = false;
        events.clear();
        OrderRequest second =
                new OrderRequest("TEST-02", "b@example.com", 80_000L);
        CheckoutResult declined = service.checkout(second);

        if (declined.paid || !"PAYMENT_DECLINED".equals(declined.status)
                || payment.calls != 2 || orders.marks != 1
                || receipts.sends != 1
                || !events.equals(Arrays.asList("charge:TEST-02"))) {
            throw new AssertionError("Sai nhánh từ chối thanh toán");
        }

        // Disallow missing required dependencies when building the service.
        try {
            new CheckoutService(payment, orders, null);
            throw new AssertionError("Phải phát hiện notifier bị thiếu");
        } catch (NullPointerException expected) {
            // Correct: constructor rejects invalid graph.
        }

        System.out.println("PASS: mọi collaborator đều được inject");
    }
}
```

Run:

```bash
javac -encoding UTF-8 Main.java CheckoutServiceCheck.java
java CheckoutServiceCheck
```

The test verifies **interaction order**, **early stop on payment failure**, and **no need for real infrastructure dependencies**. Creating three fakes once suffices; there is no need to simulate a container, open a database, or call a payment service.

What the test proves must be understood accurately: it detects side effects **that are observed through the fakes**. It cannot absolutely prove the entire codebase has no remaining hidden `new`, nor no side effects outside the test. Code review and inspecting infrastructure boundaries remain necessary.

## 6. Variations of the same design error

### 6.1. Field initializer creates a dependency itself

```java
// Condensed counter-example:
class WrongService {
    private final ReceiptNotifier receipts =
            new ConsoleReceiptNotifier();
}
```

No constructor parameter lets you swap the implementation. Even if other dependencies are injected, `receipts` stays locked to the console notifier. Move required collaborators into the constructor:

```java
class BetterService {
    private final ReceiptNotifier receipts;

    BetterService(ReceiptNotifier receipts) {
        this.receipts = java.util.Objects.requireNonNull(receipts);
    }
}
```

### 6.2. Constructor accepts a dependency yet replaces it with a new object

```java
// Counter-example using the same contracts from the lesson:
class IgnoresInjectedNotifier {
    private final ReceiptNotifier receipts;

    IgnoresInjectedNotifier(ReceiptNotifier injected) {
        this.receipts = new ConsoleReceiptNotifier(); // Ignores injected!
    }
}
```

This bug is dangerous because the API looks designed for injection, while the implementation ignores the object supplied by the caller. In code review, check **which field each parameter value actually goes into**; never conclude DI is applied just by seeing an interface name in the constructor.

### 6.3. Injecting partially and creating the rest in a method

```java
// Counter-example:
class PartiallyInjectedService {
    private final PaymentGateway payments;

    PartiallyInjectedService(PaymentGateway payments) {
        this.payments = payments;
    }

    void afterPayment(OrderRequest request) {
        new ConsoleReceiptNotifier().notifyPaid(request);
    }
}
```

This is the core error of the lesson. Calling `new` inside a method also causes **every call** to allocate a new notifier without clear scope/cleanup rules, increasing cost if console output is replaced by a network client.

### 6.4. Injecting a repository while creating a client inside the adapter

Not everything inside an adapter needs injection, but if an adapter creates an `HttpClient` or database connection with its own configuration or resource closing, consider moving client selection and ownership to the composition root or a specific factory:

```java
// Sketch of an improvement idea, not a standalone runnable program.
final class HttpReceiptNotifier implements ReceiptNotifier {
    private final ReceiptHttpClient client;

    HttpReceiptNotifier(ReceiptHttpClient client) {
        this.client = client;
    }

    @Override
    public void notifyPaid(OrderRequest request) {
        client.submit(request);
    }
}
```

To use a real client, you would define `ReceiptHttpClient` and an appropriate adapter; the snippet only clarifies dependency direction. An **infrastructure adapter** may own creating short-lived HTTP request DTOs. Injecting the client makes sense when it is a configured dependency that needs sharing, replacement, or resource management.

### 6.5. Using a static singleton instead of calling `new` directly

```java
// Also a hidden dependency if business code accesses it like this:
// GlobalServices.paymentGateway().charge(request);
```

Replacing `new` with a static accessor does not separate creation from usage. The dependency remains invisible in the constructor and the service may rely on global state. This is a **Service Locator** variant and should be considered for refactoring toward injection.

### 6.6. Injecting the container and calling `resolve(...)` inside the service

```java
// Illustrative counter-example; Container is a hypothetical API.
class LocatorCheckoutService {
    private final Container container;

    LocatorCheckoutService(Container container) {
        this.container = container;
    }

    void checkout(OrderRequest request) {
        PaymentGateway gateway = container.resolve(PaymentGateway.class);
        gateway.charge(request);
    }
}
```

A constructor taking a container **does not mean** business dependencies are properly injected. It merely injects a **general lookup tool**, while real dependencies are still looked up inside method bodies. The container belongs at the **composition root**, so the service directly receives contracts like `PaymentGateway`.

## 7. When you genuinely need to create a new dependency per operation

Sometimes you cannot inject **a single fixed instance** into a service: for example, each report export needs a stateful session that must be closed after use. The solution is neither instantiating concrete classes inside the service nor passing the entire DI container. Inject a **narrow-purpose factory**.

```java
interface ReportSession extends AutoCloseable {
    void write(String line);

    @Override
    void close();
}

interface ReportSessionFactory {
    ReportSession open(String reportId);
}

final class ReportService {
    private final ReportSessionFactory sessions;

    ReportService(ReportSessionFactory sessions) {
        this.sessions = java.util.Objects.requireNonNull(sessions, "sessions");
    }

    void export(String reportId, String content) {
        try (ReportSession session = sessions.open(reportId)) {
            session.write(content);
        }
    }
}
```

This is an API snippet **independent** of `Main.java` in Section 4. The factory decides how to create the session, while `ReportService` knows only `open`, `write`, and `close`. The runtime data `reportId` is passed into `open(reportId)`, rather than living in startup configuration.

**Distinguishing from a Service Locator:** `ReportSessionFactory.open(reportId)` provides **one specific capability**; an API like `Container.resolve(Class<T>)` can supply any arbitrary service type. Naming it `UniversalFactory` while still allowing resolution of any class is merely renaming the locator.

A factory may return a **new instance** or a handle borrowed from a pool depending on its contract. The name `open` does not automatically guarantee creating a fresh instance. Closing responsibility must also be clear: in the example, the service owns the session for a single export and closes it via `try-with-resources`; it **must not** close an underlying shared client used by the factory.

### When should a factory be injected?

| Requirement | Usually suitable design |
| --- | --- |
| A stateless, long-lived repository | Inject `OrderRepository` directly via constructor |
| A configured, shared HTTP client | Inject client/adapter with clear scope and owner |
| A fresh processing session per request | Inject factory/provider with a clear scope and cleanup contract |
| A DTO produced from method inputs | Creating directly with `new` inside the method is normal |
| Selecting a policy based on per-order data | Inject a policy with its own contract; pass per-request data as parameters |
| Instantiating a pure, strictly internal helper | Can be created directly if it does not hide a variation point or notable resources |

Do not use factories merely to avoid declaring dependencies in the constructor. If a class has unusually many required collaborators, revisit the class's **responsibilities** instead of creating a `Dependencies` bag or universal factory to hide them all.

## 8. Scope, lifecycle, and subtle bugs from internal creation

A major reason to manage collaborators from the composition root is **intentional lifecycles**:

| Component | If created inside the consumer | If wired explicitly |
| --- | --- | --- |
| Database connection/pool | May create too many pools or fail to close them | Owner creates a shared pool and manages shutdown |
| HTTP client | Each request might create a new client and waste resources | Adapter receives a client configured with timeouts and proper reuse |
| Stateful repository | Each instance ends up with separate caches/memory unexpectedly | Scope is chosen intentionally and passed transparently |
| Executor | Service may spawn a thread pool and never shut it down | Composition root manages the executor; service uses only the interface |
| Per-request session | A long-lived service may accidentally hold an expired session | Factory creates per operation; caller closes at the right point |

**Creating the same class again does not share the same state.** Two `InMemoryOrderRepository` instances hold **two independent maps**. If checkout creates repository A in its constructor while the order lookup screen uses repository B created in `Main`, the lookup screen may never see the state checkout just wrote. This is an error of **instance identity and sharing**, not just picking the wrong class.

Conversely, **sharing a single instance** is not automatically right either: a singleton service storing `currentUser` in a mutable field can mix up data across concurrent requests. DI does not create thread safety on its own. Choose scopes and data passing explicitly, passing `OrderRequest` as a **method parameter** instead of storing request state in shared dependencies.

### Resource closing responsibility

Suppose `PaymentGateway` is created in `Main` and shared across services. `CheckoutService`, which receives it via its constructor, should usually **not call `close()`** after every checkout unless the contract explicitly transfers ownership. Creation/lifecycle orchestration code at the composition root or container must handle shutdown.

If an implementation creates a client internally inside the consumer, ownership becomes ambiguous: must the consumer close it? When? Are asynchronous tasks still using the client? These questions are often overlooked because a `new` expression looks tiny.

When an asynchronous operation returns a `CompletionStage`, **the moment the method returns is not necessarily when the resource is done being used**. If a session is opened for a task, it must remain open until **actual usage completes** and be closed on both success and failure paths. Creating resources inside a worker and using `try-with-resources` in the worker can fit synchronous background work; with genuinely async APIs, attach cleanup to the appropriate completion stage. Do not "solve" it by turning an infrastructure client into a shared field with unclear ownership.

## 9. DI containers do not automatically fix a misplaced `new`

When moving to a DI framework, distinguish **container-managed objects** from **application-created objects**.

Illustrative Spring-style example:

```java
// Spring illustration; requires corresponding libraries/framework.
@org.springframework.stereotype.Service
class CheckoutBean {
    private final PaymentGateway payments;
    private final ReceiptNotifier receipts;

    CheckoutBean(PaymentGateway payments, ReceiptNotifier receipts) {
        this.payments = payments;
        this.receipts = receipts;
    }
}
```

When the class above is component-scanned/registered and created by the container, Spring can resolve the constructor per configuration. However, if the application itself **manually calls**:

```java
// Sketch where the application already has both dependencies:
// CheckoutBean manual = new CheckoutBean(payment, receipts);
```

then `manual` **does not magically become a managed bean** just because its class carries an annotation. It will not automatically receive framework hooks or proxies meant for managed beans.

Conversely, a `@Bean` method can **validly call `new`**:

```java
// Spring conceptual code; registration must sit in the proper framework context.
@org.springframework.context.annotation.Configuration
class CheckoutConfiguration {
    @org.springframework.context.annotation.Bean
    CheckoutService checkoutService(
            PaymentGateway payments,
            OrderRepository orders,
            ReceiptNotifier receipts) {
        return new CheckoutService(payments, orders, receipts);
    }
}
```

Here, **the container invokes the factory method and manages the returned object** per the bean definition. The `new` call sits in the place assigned wiring responsibility, not inside `CheckoutService.checkout(...)`. Seeing `new` alone is not enough to conclude whether DI is used rightly or wrongly; look at **who creates, who holds, and who uses the instance**.

### Additional note on proxies and lifecycle

A framework can provide transaction proxies, validation interceptors, caching, or lifecycle callbacks for **properly managed beans**. A service directly instantiated with `new` from other code typically **bypasses** container proxy and callback paths. For example, expecting `@Transactional` to take effect on a manually constructed object can fail when transactions are proxy-based and calls do not go through the proxy.

Therefore, separate two questions:

1. **Is this object a container-managed collaborator?**
2. **Is the business class still creating collaborators itself that should be injected?**

Even if `CheckoutService` is a managed bean, creating `ConsoleReceiptNotifier` inside a method remains a design error when the notifier needs to be configured, swapped, or managed. A DI container **cannot eliminate hidden dependencies** if business code decides to instantiate them itself.

## 10. Process for fixing "half-baked DI" code

When reviewing a service that already has annotations or constructor injection, proceed in order:

1. **Find all collaborator creation sites:** field initializers, constructors, methods, static accessors, `new` calls for clients/repositories, `getInstance()`, and service locators.
2. **Classify each created object:** DTO/value object, pure helper, or collaborator with configuration, behavior, or resources?
3. **Identify the required contracts:** does the service need `charge`, `markPaid`, `notifyPaid`, or the entire container? Prefer narrow interfaces aligned with actual behavior.
4. **Move stable collaborators to the constructor:** make them required parameters and validate them immediately upon service creation.
5. **Move implementation selection to the composition root:** instantiate adapters/clients/repositories at the right boundary and inject them into the service.
6. **Handle short-lived collaborators via narrow factories:** if each request needs its own session, inject a factory and specify lifecycle/cleanup instead of creating clients inside business methods.
7. **Inspect the graph after refactoring:** does the consumer still have hidden edges to concrete implementations or locators? Which instances are shared?
8. **Test with fakes:** verify all behavior flows through injected dependencies; test success paths, failure paths, and missing dependencies.
9. **Check scope and ownership:** who creates and closes real resources? Is request state mixed or coupled to framework lifecycle?
10. **Test framework wiring separately:** once plain Java unit tests pass, verify bean registration, qualifiers, proxies, scopes, and cleanup if the system uses a container.

### When is refactoring unnecessary?

You do not need to remove `new` if the created class is a **value object**, result object, per-request DTO, or strictly internal pure helper. Nor do you need to create an interface simply because a class exists. The goal is to reduce **misplaced coupling** and clarify creation/usage roles, not to maximize constructor parameter counts or abstraction counts.

Conversely, if there are **unusually many constructor parameters**, do not fix it by wrapping everything in a `Container` and looking them up inside the service. That may indicate the service carries too many responsibilities. Consider splitting into components with specific behaviors and a clear orchestrating workflow.

## 11. Common misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "Once a class receives one dependency via constructor, it has full DI." | All collaborators must be checked; some may still be created internally. |
| "With Spring/Guice present, every `new` is injected automatically." | Manually created objects are not managed by the container by default, even if annotated. |
| "Forbidding `new` everywhere is proper DI." | Calling `new` on DTOs, entities, value objects, and at the composition root/factories can be completely valid. |
| "Moving `new` to a static singleton solves it." | Static registries/locators still hide dependencies and create global state. |
| "Passing the container into the constructor makes testing easy." | The service still depends on lookup APIs and registries instead of directly receiving business contracts. |
| "Every `new Repository` shares the same data." | Each object has its own state unless the implementation intentionally shares an external resource. |
| "A factory must always return a new instance." | Check the contract; a factory may use a pool or supply scoped instances. |
| "Injecting a shared client gives the service the right to close it after each call." | Ownership must be specified; consumers generally do not close shared resources. |
| "Unit tests with fakes mean the production container is configured properly." | Business tests and wiring/framework tests answer different questions. |
| "The goal of DI is not writing object creation logic anywhere." | Creation still has to happen; DI **centralizes wiring decisions in the right place**. |

## 12. Practice exercise

Inspect the following class:

```java
class TicketService {
    private final TicketRepository tickets;
    private final EmailClient client = new EmailClient();

    TicketService(TicketRepository tickets) {
        this.tickets = tickets;
    }

    void issue(TicketRequest request) {
        Ticket ticket = new Ticket(request);
        tickets.save(ticket);
        client.send(ticket.recipient(), "Đã phát hành vé");
    }
}
```

This is a **hypothetical snippet** in which `TicketRepository`, `EmailClient`, `TicketRequest`, and `Ticket` are illustrative undefined types. Analyze on your own:

1. **Which `new` call is most suspicious?** Why does creating `Ticket` differ from creating `EmailClient`?
2. If production uses SMTP while tests use a fake, how should `TicketService`'s constructor be updated?
3. Who should create and manage the lifecycle of `EmailClient` if it holds a shared connection?
4. If every ticket issuance needed a separate email session, should you inject a fixed client or a factory with a session-supplying contract?
5. If `tickets.save(ticket)` succeeds yet sending the email fails, has DI guaranteed full transactionality?

**Answer hints:**

1. `new EmailClient()` is suspicious because it picks an infrastructure implementation/resource directly inside the consumer. `new Ticket(request)` usually creates an **entity/value from business data**, not a collaborator requiring injection.
2. Define an interface such as `TicketNotifier`/`EmailGateway` with the needed behavior and inject it via the constructor alongside `TicketRepository`; the composition root chooses the real implementation or fake.
3. The composition root or DI container creates/supplies the client per scope and owns cleanup when the owning lifecycle ends; the service only uses the provided contract.
4. Inject a narrow factory that supplies a session per operation, with clear session-closing responsibility. Do not create a network client inside each method in a way that hides configuration.
5. No. Saving the ticket and sending an email are two side effects that can fail independently. State design, safe retries/idempotency, or an outbox are needed depending on requirements.

**Conclusion:** An application **with a DI container** or a class **that already injects some dependencies** can still suffer from a design error if the business class **creates other collaborators in fields, constructors, or methods**. Distinguish data objects from behavioral/resource-holding dependencies, move creation and implementation choices to **the composition root or a narrow-contract factory**, and let consumers receive required capabilities via their constructors. That makes substitution, plain Java testing, scope management, and lifecycle management truly transparent—even before introducing a DI framework.

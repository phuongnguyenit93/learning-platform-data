# Framework-Managed Objects vs. Application-Created Objects

## Learning Objectives

After this lesson, you will be able to:

- Distinguish **objects managed by a DI container** from **objects created directly by application code**, even though both are ordinary Java instances.
- Explain why writing `new` inside a `@Bean` method **does not** mean the returned object sits outside the container; conversely, putting an annotation on a class **does not** automatically make every instance of that class managed.
- Know when to use **constructor injection** and when creating DTOs, entities, or short-lived objects with `new` is appropriate.
- Define responsibility boundaries for **creation, dependency injection, scope, resource closing**, and framework mechanisms such as lifecycle callbacks or proxies.
- Test in plain Java with fake dependencies before verifying registration, scope, and proxy behavior of a DI container.

This lesson belongs to the **DI in Frameworks** chapter of the **Dependency Injection (DI) and Inversion of Control (IoC)** module. The techniques learned in plain Java—constructor injection, composition roots, scope management, and lifecycles—remain valid when introducing a framework. A framework helps **automate creation and assembly**, rather than turning every object in the program into a framework-managed component.

## 1. Two Ways of Creating Objects, Both Running on the JVM

Consider a payment processing application with these components:

- `CheckoutService`: coordinates payment and receipt issuance.
- `PaymentGateway`: payment contract.
- `ReceiptNotifier`: confirmation notification contract.
- `PurchaseRequest`: data for a single request.

A plain-Java program can wire them manually:

```java
PaymentGateway gateway = new DemoPaymentGateway();
ReceiptNotifier notifier = new ConsoleReceiptNotifier();
CheckoutService checkout = new CheckoutService(gateway, notifier);

PurchaseRequest request =
        new PurchaseRequest("DH-01", "a@example.com", 125_000L);
checkout.checkout(request);
```

This is still **constructor injection**: `CheckoutService` does not `new` the gateway or notifier itself, but receives them from external code. However, **none of the objects in this snippet automatically becomes a framework bean**; the code author is responsible for creating, holding references, and cleaning up resources.

When using a DI container, the application can be configured so the container creates `CheckoutService`, `PaymentGateway`, and `ReceiptNotifier`. The container constructs the appropriate references, whereas `PurchaseRequest` is normally still created by request-handling code because it is **data specific to a single execution**.

### Quick comparison

| Aspect | Container-managed object | Application-created object |
| --- | --- | --- |
| **Who is responsible for creation/provision?** | Container according to registered definitions and scopes | `new` statements, factories, or code at the application boundary |
| **Who wires dependencies?** | Container can resolve constructor parameters, bean/factory methods, etc. | Code must pass arguments or establish relationships explicitly |
| **Scope** | Follows configured container scope, e.g., singleton/prototype/request when supported | Follows how code constructs, holds, and shares instances |
| **Lifecycle hooks** | Can be invoked by the container per framework mechanics | Not called automatically by the container just because the class has annotations |
| **Proxy/interceptor** | May receive a framework-generated proxy if features and config apply | Direct `new` normally bypasses the container's proxy creation path |
| **Who closes resources?** | Follows container contract/lifecycle if registered for management | The owning code in the application must close at the right time |
| **Needed for every object?** | No; suited to collaborators/services requiring configuration and management | Well suited to DTOs, entities, value objects, and many temporary objects |

**Key takeaway:** "managed" status belongs to a **specific instance within a specific container mechanism**, not just to a **type/class**. Two instances of the same `CheckoutService` can differ: one supplied by the container, one created directly by code.

## 2. Reading the Graph to See Who Manages Each Object

For example, in an application using a container, the object graph might look like this:

```mermaid
flowchart TB
    subgraph MANAGED["Area assembled by DI container"]
        C["checkout : CheckoutService"]
        G["gateway : DemoPaymentGateway"]
        N["notifier : ConsoleReceiptNotifier"]
        C -->|paymentGateway| G
        C -->|receiptNotifier| N
    end
    subgraph APP["Objects created by application code during handling"]
        R["request : PurchaseRequest"]
        A["action : CheckoutAction"]
    end
    A -->|holds received reference| C
    A -.->|per-invocation data| R
```

In the diagram:

- `checkout`, `gateway`, and `notifier` **can** be managed by the container if registered properly. Arrows from consumer to dependency still mean **uses**, not creation order.
- `request` and `action` are objects created directly by application code. They do not automatically receive container injection, callbacks, or scopes.
- A manually created object **is still allowed to hold a reference to a bean** obtained from the container, provided code passes it explicitly and lifetimes are compatible.
- Not being a bean **does not mean an object must instantiate all its dependencies itself**. `new CheckoutAction(checkout, request)` is still passing dependencies into a constructor.

Conversely, if a container-managed bean calls `new SomeHelper(...)` itself, that helper **is not automatically a bean** just because it was created from inside a bean. Distinguish the object-creation boundary from the **registration and management** boundary.

## 3. Plain-Java Example: Manual Wiring and Manual Lifecycle Management

Before discussing annotations, let us build a **framework-free** program to see responsibilities clearly. The example simulates payment and receipt printing on the console; it performs no real transactions or emails.

Save everything into **`Main.java`**:

```java
import java.util.Objects;

// Data specific to a single checkout.
final class PurchaseRequest {
    final String orderId;
    final String email;
    final long amountVnd;

    PurchaseRequest(String orderId, String email, long amountVnd) {
        this.orderId = Objects.requireNonNull(orderId, "orderId");
        this.email = Objects.requireNonNull(email, "email");
        if (orderId.trim().isEmpty() || email.trim().isEmpty()
                || amountVnd <= 0) {
            throw new IllegalArgumentException("Invalid order details");
        }
        this.amountVnd = amountVnd;
    }
}

interface PaymentGateway {
    boolean charge(PurchaseRequest request);
}

interface ReceiptNotifier {
    void notifyPaid(PurchaseRequest request);
}

// Demo dependency holding a simulated resource/lifecycle.
final class DemoPaymentGateway implements PaymentGateway, AutoCloseable {
    private boolean closed;

    @Override
    public boolean charge(PurchaseRequest request) {
        if (closed) {
            throw new IllegalStateException("Gateway already closed");
        }
        System.out.println("[DEMO] Payment " + request.orderId
                + ": " + request.amountVnd + " VND");
        return true;
    }

    @Override
    public void close() {
        if (!closed) {
            closed = true;
            System.out.println("[DEMO] Closing gateway");
        }
    }
}

final class ConsoleReceiptNotifier implements ReceiptNotifier {
    @Override
    public void notifyPaid(PurchaseRequest request) {
        System.out.println("[DEMO] Receipt " + request.orderId
                + " -> " + request.email);
    }
}

// Consumer: independent of container, annotations, or provider creation.
final class CheckoutService {
    private final PaymentGateway payments;
    private final ReceiptNotifier receipts;

    CheckoutService(PaymentGateway payments, ReceiptNotifier receipts) {
        this.payments = Objects.requireNonNull(payments, "payments");
        this.receipts = Objects.requireNonNull(receipts, "receipts");
    }

    boolean checkout(PurchaseRequest request) {
        Objects.requireNonNull(request, "request");
        if (!payments.charge(request)) {
            return false;
        }
        receipts.notifyPaid(request);
        return true;
    }
}

// A short-lived object created by the caller for each operation.
final class CheckoutAction {
    private final CheckoutService checkout;
    private final PurchaseRequest request;

    CheckoutAction(CheckoutService checkout, PurchaseRequest request) {
        this.checkout = Objects.requireNonNull(checkout, "checkout");
        this.request = Objects.requireNonNull(request, "request");
    }

    boolean run() {
        return checkout.checkout(request);
    }
}

// Plain-Java composition root: create, inject, and close resources.
public class Main {
    public static void main(String[] args) {
        DemoPaymentGateway gateway = new DemoPaymentGateway();
        try {
            ReceiptNotifier notifier = new ConsoleReceiptNotifier();
            CheckoutService checkout = new CheckoutService(gateway, notifier);

            CheckoutAction first = new CheckoutAction(checkout,
                    new PurchaseRequest("DH-01", "a@example.com", 125_000L));
            CheckoutAction second = new CheckoutAction(checkout,
                    new PurchaseRequest("DH-02", "b@example.com", 200_000L));

            System.out.println("DH-01: " + first.run());
            System.out.println("DH-02: " + second.run());
        } finally {
            // Main created the gateway, so it manages closing in this demo.
            gateway.close();
        }
    }
}
```

Run with the JDK:

```bash
javac -encoding UTF-8 Main.java
java Main
```

Expected output:

```text
[DEMO] Payment DH-01: 125000 VND
[DEMO] Receipt DH-01 -> a@example.com
DH-01: true
[DEMO] Payment DH-02: 200000 VND
[DEMO] Receipt DH-02 -> b@example.com
DH-02: true
[DEMO] Closing gateway
```

In this program, **every object is created by application code**, yet the design still has DI:

1. `Main` creates `gateway` and `notifier` and passes them into `CheckoutService`'s constructor.
2. Two `CheckoutAction` objects are newly created, yet **share one `CheckoutService` instance**.
3. Each action holds its own `PurchaseRequest`, avoiding putting request data into an overwritable field on the shared service.
4. `CheckoutService` **does not close** the gateway itself: the resource creator/owner in this example is `Main`.

**This is the foundational lesson before frameworks:** DI is a way of organizing dependency relationships, not an annotation name or a prerequisite that a container must exist.

## 4. Moving to Spring: `@Bean` Returns Container-Managed Objects

With Spring, dependencies can be declared in a `@Configuration` class using `@Bean` to register the resulting objects with the application context.

This example is a **Spring illustration**, reusing the classes/interfaces from `Main.java` in the previous section. It **does not run with `javac Main.java` alone**: to execute, compatible Spring Context libraries must be added to the classpath and classes organized into an appropriate project structure.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.AnnotationConfigApplicationContext;

@Configuration
class CheckoutConfiguration {
    @Bean(destroyMethod = "close")
    DemoPaymentGateway paymentGateway() {
        return new DemoPaymentGateway();
    }

    @Bean
    ReceiptNotifier receiptNotifier() {
        return new ConsoleReceiptNotifier();
    }

    @Bean
    CheckoutService checkoutService(
            PaymentGateway paymentGateway, ReceiptNotifier receiptNotifier) {
        return new CheckoutService(paymentGateway, receiptNotifier);
    }
}

class SpringEntryPoint {
    public static void main(String[] args) {
        try (AnnotationConfigApplicationContext context =
                     new AnnotationConfigApplicationContext(
                             CheckoutConfiguration.class)) {
            // checkout is a bean supplied by the context.
            CheckoutService checkout = context.getBean(CheckoutService.class);

            // action and request are created by the application: NOT beans.
            CheckoutAction action = new CheckoutAction(checkout,
                    new PurchaseRequest(
                            "DH-SPRING", "a@example.com", 125_000L));
            action.run();
        }
        // Context closes; @Bean(destroyMethod = "close") closes gateway.
    }
}
```

Points easily confused:

- Inside `paymentGateway()` there is **`new DemoPaymentGateway()`**, yet **the return value is registered as a bean**. Writing a `new` expression *inside a factory method invoked by Spring* does not remove Spring's ability to manage the bean.
- `checkoutService(...)` also uses `new CheckoutService(...)`. Because **the returned instance** is accepted by the container as a bean, the container can manage it under that bean definition.
- `new CheckoutAction(checkout, request)` is called **outside bean registration**: the action **is not managed by Spring**, even though it uses a `checkout` bean as a dependency.
- `@Bean(destroyMethod = "close")` explicitly expresses the authority to close `DemoPaymentGateway` when the context closes. Closing beans only follows **supported scopes and lifecycle mechanics**; do not infer that every object created by a bean is closed on your behalf by the container.

### Comparing two `new` expressions that look alike

| Expression | Context | Conclusion |
| --- | --- | --- |
| `return new CheckoutService(...);` inside a `@Bean` method called by the container | Return value is registered under the bean definition | **The returned instance** is managed by the container under that definition. |
| `new CheckoutService(...);` in plain-Java `main` | Not registered with a container | Instance is managed by application code; DI can still be done manually. |
| `new CheckoutAction(bean, request)` after calling `context.getBean(...)` | Caller creates action itself | Action does not become a bean just by holding a bean. |
| `new Helper()` inside a bean's method | Helper is just an internal object, not registered separately | Does not automatically receive container injection, scope, or independent lifecycle. |

More important than syntax is **the path of the instance**: is it registered/supplied via a bean definition and managed by the container?

## 5. Class Annotations Do Not Automatically Turn Every Instance into a Bean

In Spring, annotations like `@Component` or `@Service` can help **register a bean when the class is properly component-scanned**. They do not automatically intercept every `new` call in the program.

Illustrative example:

```java
// Suppose MyReportService is registered by Spring via component scanning.
@org.springframework.stereotype.Service
class MyReportService {
    private final PaymentGateway gateway;

    MyReportService(PaymentGateway gateway) {
        this.gateway = gateway;
    }
}

// At an ordinary Java boundary:
MyReportService manual = new MyReportService(gateway);
// manual uses the explicitly passed dependency,
// yet does NOT automatically become a Spring-managed bean.
```

The end snippet is a **call sketch**, where `gateway` is assumed to exist; it is not a complete Java file. You cannot conclude `manual` will receive Spring lifecycle hooks or proxies solely from the annotation on the class.

Similarly, if a class has an `@Autowired` field yet you call `new` directly without going through container injection, that field **is not automatically assigned by Spring**. That is a common cause of `NullPointerException` when developers assume annotations work independently of container instance management.

**Recommendation:** prefer **constructor injection**. A class with required dependencies in its constructor is easy to instantiate and test in plain Java, while the container can also resolve them when the class is a bean.

## 6. Why Can Proxies and Lifecycle Hooks Differ?

DI frameworks can provide capabilities beyond object instantiation: scope management, init/destroy callbacks, and proxies for transactions, security, caching, or other interceptors.

When a framework relies on proxies, callers may receive a **proxy wrapping the target object** rather than a direct reference to the target. Calls going **through the proxy** can have interceptors applied; direct calls to objects created outside the container may bypass that mechanism.

```mermaid
flowchart LR
    C["Caller"] -->|call on bean| P["Framework proxy (if configured)"]
    P -->|apply advice then delegate| T["Target service"]
    U["Caller manually news target"] -->|direct call| T2["Object created outside container"]
```

For example in Spring, `@Transactional` is typically applied via a proxy mechanism when transaction management is properly configured:

```java
// Conceptual illustration, not a standalone runnable file.
@org.springframework.stereotype.Service
class InvoiceService {
    @org.springframework.transaction.annotation.Transactional
    public void saveInvoice() {
        // Call repository to write data.
    }
}
```

**Do not infer** that merely having `@Transactional` on a method wraps every instance of `InvoiceService` in a transaction. If you manually call `new InvoiceService()` outside the container, that instance **normally bypasses the transaction proxy** set up by Spring. With common proxy mechanisms, a method on the same target calling another method on itself may also **bypass the proxy**; details depend on AOP and transaction configuration.

Not being "container-managed" can forfeit expected framework services; yet **not every class needs proxies or hooks**. A simple DTO or entity created with `new` rarely needs those mechanisms.

### Lifecycle callbacks have clear boundaries

| Mechanism | Valid expectation | Misconception to avoid |
| --- | --- | --- |
| Constructor injection | Required dependencies are passed at object creation | Container injects even into manually `new`'d objects that never went through injection |
| `@PostConstruct` / init callback | Container can invoke it on managed beans when appropriately configured/supported | This annotation runs automatically on every object created via `new` |
| `@PreDestroy` / destroy method | Container manages cleanup according to defined scope and lifecycle | Every object created by a bean is closed by the container |
| Transaction proxy | Calls through the proxy receive advice per configuration | Calling the target directly still receives the same advice |
| Scope | Container supplies instances per registered scope | Class/annotation name guarantees one instance across the entire JVM |

Do not use these hooks as an excuse to pull framework APIs into business code. Objects needing resources can expose an `AutoCloseable` contract or a narrow factory; the composition root and infrastructure layer take responsibility for proper ownership and closing.

## 7. Bean Scope Is Not Identical to Every Object's Scope

In many Spring applications, a `singleton` bean is shared **within the scope of one container**; this is not a guarantee that only one instance of the class exists across the whole JVM. You can still call `new` to create additional instances of the same class outside the container.

Distinguish:

| Scenario | What actually happens |
| --- | --- |
| Container supplies one singleton bean to two consumers | Both consumers may hold the same bean instance or the same proxy representing that bean. |
| Code calls `new CheckoutService(...)` twice | Two separate `CheckoutService` instances, regardless of a bean of the same class existing in the container. |
| Singleton bean receives a prototype dependency once via constructor | Singleton normally retains **the instance injected at creation time**; it does not automatically get a new prototype on every method call. |
| A bean method calls `new DTO(...)` per request | DTO does not automatically become a bean; its lifetime follows references in calling code. |
| Container creates a request-scoped bean | Instance must be accessed within a **valid request/scope context**, per framework rules. |
| Long-lived service holds a reference to a manually created request resource | Risks retaining an expired object or mixing data across requests. |

If a fresh dependency is needed per operation, inject a **narrowly typed factory/provider** into the consumer. The factory creates or retrieves an instance per a concrete contract exactly when the operation needs it. Do not assume changing a scope annotation suffices if the consumer already holds a reference from its constructor.

A container-managed instance can still **hold mutable state** and be called from multiple threads. The container does not automatically guarantee thread safety for business logic. Conversely, an application-created object can be immutable and safe to share. **Who creates/supplies the instance** and **how state is shared** are two distinct questions.

## 8. Who Manages Resources When the Two Worlds Intersect?

Programs frequently have objects of both kinds collaborating: container-managed beans and objects created directly when requests arrive.

Example:

```java
// checkout is a bean supplied by the container.
// This is an action created by the application at the request boundary.
CheckoutAction action = new CheckoutAction(
        checkout,
        new PurchaseRequest("DH-03", "c@example.com", 80_000L));
action.run();
```

`CheckoutAction` is not container-managed, **yet it can use the `checkout` bean** passed in explicitly. It **should not close** `checkout` or the gateway used by that bean itself, unless there is an explicit ownership-transfer contract.

Conversely, a bean can open a short-lived per-request session:

```java
interface ExportSession extends AutoCloseable {
    void write(String content);
    @Override void close();
}

interface ExportSessionFactory {
    ExportSession open(String reportId);
}

final class ReportService {
    private final ExportSessionFactory sessions;

    ReportService(ExportSessionFactory sessions) {
        this.sessions = java.util.Objects.requireNonNull(sessions, "sessions");
    }

    void export(String reportId, String content) {
        try (ExportSession session = sessions.open(reportId)) {
            session.write(content);
        }
    }
}
```

This is an **API example independent** of `Main.java`: the service receives a stable factory via its constructor; each call to `export` opens a session with its own ownership/closing. Even if the factory is container-managed, **the sessions it returns are not necessarily beans as well**; that depends on how the factory and container are configured.

### Ownership rules to state explicitly

1. **Who creates/supplies the resource?** The container, a factory, a pool, or request code?
2. **Who has authority to close?** In `Main.java`, `Main` closes the gateway it created. In the Spring example, the context invokes the gateway bean's destroy method when the context closes.
3. **Do other callers still hold the instance?** Never let a per-request action close a client shared across the whole application.
4. **Is the work asynchronous?** If a task continues running after the method returns, resources must live until **actual completion**, not merely until scheduling.
5. **What if creating one branch fails?** Clean up already-created parts per ownership rules and never report the object graph ready while dependencies are missing.

A container can assist with bean cleanup; do not treat it like **a garbage collector that automatically understands every resource**. Closing connections, streams, transactions, or sessions still requires explicit contracts.

## 9. Common Design Mistakes and How to Fix Them

### 9.1. Manually `new`-ing a service that expects framework handling

```java
// Wrong when expecting this instance to get Spring lifecycle/proxies automatically:
// InvoiceService invoice = new InvoiceService(...);
// invoice.saveInvoice();
```

If you expect framework-provided transactions, security, or interceptors, **receive the bean via composition root/injection** and call through the framework-configured path. Conversely, if only a plain Java class is needed, examine whether attaching framework annotations/dependencies to the class is really necessary.

### 9.2. Passing the entire container into a business service

```java
// Anti-example of Service Locator; Container is a hypothetical API.
class WrongCheckoutService {
    private final Container container;

    WrongCheckoutService(Container container) {
        this.container = container;
    }

    void checkout(PurchaseRequest request) {
        PaymentGateway gateway = container.resolve(PaymentGateway.class);
        gateway.charge(request);
    }
}
```

This snippet only illustrates an anti-pattern, not standalone runnable code since `Container` is undefined. It hides real dependencies inside `resolve(...)`. Switch to a constructor accepting `PaymentGateway` and let the composition root/framework handle resolution.

### 9.3. Registering a bean while creating extra copies elsewhere

If a service is supplied by the container yet other code calls `new` to create an extra copy with separate state, the system may end up with **two instances of the same type with different configurations**. This is not necessarily wrong, but it must be an intentional choice. For components holding caches, metrics, connections, or scope-sensitive state, verify **which copy is used** and **which copy is closed**.

### 9.4. Assuming every `new` must become a bean

There is no need to register `PurchaseRequest`, result DTOs, value objects, and many temporary objects just to "comply with DI." They can be instantiated directly, especially when holding data known only per request. The goal of DI is managing **collaborators providing behavior and resources**, not eliminating every `new` expression.

### 9.5. Confusing a managed object with a thread-safe object

A singleton bean containing a `currentUser` field mutated per request can still mix data under concurrent calls. Being managed by Spring **does not fix state logic**. Pass request data via methods/DTOs or use an appropriate scope when per-request instances are genuinely required.

## 10. Test in Plain Java First, Test the Container Afterward

Because `CheckoutService` uses constructor injection and two narrow interfaces, we can replace the gateway and notifier with fakes. The test below does not need to start Spring.

Create **`CheckoutCheck.java`** next to `Main.java`:

```java
public class CheckoutCheck {
    static final class FakeGateway implements PaymentGateway {
        boolean approved = true;
        int charges;
        String lastOrderId;

        @Override
        public boolean charge(PurchaseRequest request) {
            charges++;
            lastOrderId = request.orderId;
            return approved;
        }
    }

    static final class RecordingNotifier implements ReceiptNotifier {
        int sends;
        String lastOrderId;

        @Override
        public void notifyPaid(PurchaseRequest request) {
            sends++;
            lastOrderId = request.orderId;
        }
    }

    public static void main(String[] args) {
        FakeGateway gateway = new FakeGateway();
        RecordingNotifier notifier = new RecordingNotifier();
        CheckoutService checkout = new CheckoutService(gateway, notifier);

        PurchaseRequest first =
                new PurchaseRequest("DH-TEST-1", "a@example.com", 50_000L);
        boolean paid = new CheckoutAction(checkout, first).run();
        if (!paid || gateway.charges != 1 || notifier.sends != 1
                || !"DH-TEST-1".equals(gateway.lastOrderId)
                || !"DH-TEST-1".equals(notifier.lastOrderId)) {
            throw new AssertionError("Wrong success checkout path");
        }

        // Fake dependency changes result without modifying CheckoutService.
        gateway.approved = false;
        PurchaseRequest second =
                new PurchaseRequest("DH-TEST-2", "b@example.com", 60_000L);
        boolean refused = new CheckoutAction(checkout, second).run();
        if (refused || gateway.charges != 2 || notifier.sends != 1) {
            throw new AssertionError("Must not send receipt when declined");
        }

        // Missing required dependency is caught at constructor.
        try {
            new CheckoutService(null, notifier);
            throw new AssertionError("Must reject null dependency");
        } catch (NullPointerException expected) {
            // Objects.requireNonNull protects object invariants.
        }

        System.out.println("PASS: constructor DI without a DI container");
    }
}
```

Run:

```bash
javac -encoding UTF-8 Main.java CheckoutCheck.java
java CheckoutCheck
```

The checks focus on **consumer behavior and dependency contracts**. There is no need to boot an application context or mock a bean registry. That is the benefit of designing business classes without direct container dependencies.

However, features **provided solely by the framework** must still be verified at integration level:

| Question to test | Appropriate test |
| --- | --- |
| Does `CheckoutService` handle payment success/failure branches properly? | Plain-Java unit test with fakes. |
| Does the context create all beans and resolve dependencies properly? | Integration/context startup test. |
| Is the right bean selected when multiple implementations exist? | Container config/qualifier/profile test. |
| Do singleton/prototype/request scopes yield expected instances? | Scope test with the corresponding container context. |
| Do transactions, interceptors, or lifecycle hooks actually work? | Test invoking through beans/proxies in the proper framework environment. |
| Is the shared client closed at the right time? | Shutdown/destroy test per contract. |

A passing unit test does not prove transaction proxies or production profiles are configured properly. Conversely, a context starting successfully does not prove checkout business logic is bug-free.

## 11. Object Classification Checklist Before Putting Objects into a DI Container

1. **Is this object data or a collaborator?** DTOs, entities, and value objects are usually created where used; services, gateways, repositories, and factories usually belong in injection.
2. **Does it have required dependencies?** Put necessary dependencies in the constructor so the object is constructed validly in both plain Java and containers.
3. **Who actually instantiates it?** Identify whether `new` is in application code, in a container-invoked factory, or inside a container resolution API.
4. **Is the instance registered and container-managed?** Annotations on a class are not enough to conclude an arbitrary `new` instance is a bean.
5. **Are lifecycle hooks or proxies expected?** If so, check whether calls go through the appropriate framework mechanism.
6. **Is the instance shared?** Clarify container scope or manual sharing; do not assume singleton means JVM-wide.
7. **Is there per-request state?** Do not keep it in mutable fields of a shared bean; consider method parameters/DTOs or a dedicated scope.
8. **Are there resources that must be closed?** Document the owner and closing time; avoid letting application-created objects accidentally close shared beans.
9. **What objects does a factory return?** A factory being a bean does not mean every object it returns is container-managed.
10. **Can the consumer be tested without starting the framework?** If not, check whether the service holds the container or depends on object-creation mechanics.

### Exercise: decide which objects are beans

Suppose a web application has:

- `OrderController` receiving HTTP requests.
- `OrderService` executing business logic.
- `OrderRepository` accessing data.
- `EmailClient` as a shared connection client.
- `OrderRequest` as an HTTP request DTO.
- `InvoiceLine` as a value object for each invoice.
- `ReportExportSession` opened and closed separately for each report export.

Answer for yourself:

1. Which components should be created/supplied by the framework so wiring and scope management stay centralized?
2. Which components can be created directly from request data via `new` without bean registration?
3. If a `ReportService` bean calls `factory.open(...)`, why is the returned export session not necessarily a bean?
4. If `OrderController` is managed by Spring yet code manually calls `new OrderService(...)`, does the new service automatically get a transaction proxy?
5. If a class has a `@Bean` method returning `new EmailClient(...)`, why should you not conclude the client is definitely "unmanaged" just because `new` is used?

**Hints:** (1) Controllers, services, repositories, clients, and infrastructure factories are typically wired by the composition root/container. (2) DTO `OrderRequest` and value object `InvoiceLine` are usually created during processing. (3) Only the factory may be a bean; objects it issues need their own scope/lifecycle contract and are not automatically container-managed. (4) No; a manually instantiated instance normally bypasses container-created proxies. (5) If the `@Bean` method is executed/registered by the container, **the return value** is container-managed under the bean definition; `new` is how the method creates the instance, not evidence about ownership.

**Conclusion:** the critical boundary is not **whether the `new` keyword appears**, but **who is responsible for creating/supplying, wiring, configuring, applying framework mechanisms, and ending the instance's lifecycle**. By keeping business class constructors clear and using the composition root to decide how dependencies are built, you can start in plain Java and adopt a DI container without changing the meaning of consumer contracts.

# Keeping Concrete Class Selection Close to the Startup Boundary

> **Chapter:** Composition Root  
> **Scope:** Dependency Injection (DI), Inversion of Control (IoC), and how to select, create, and connect dependencies in plain Java before using a DI container.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why deciding whether to use `ConsoleSender`, `EmailSender`, or another adapter should be moved to the **startup boundary** rather than scattered across business classes.
2. Identify the **composition root** of a Java application and its responsibilities in choosing implementations, creating objects, and passing dependencies.
3. Write a plain Java example using **constructor injection**, selecting implementations from startup configuration and testing business logic with a fake.
4. Distinguish between **deployment-environment** adapter selection and **per-request** business decisions.
5. Recognize limitations around scopes, resource lifecycles, dependency cycles, and startup errors when organizing a composition root.

## 2. The Problem: Who Decides Which Concrete Class to Use?

Suppose `CheckoutService` confirms an order and needs to send a notification. There may be multiple ways to send it: printing a notice in a sample app, calling an external API, or sending via an email service. **The business class needs the ability to send notifications, but does not need to know which adapter will be used in the current environment.**

A commonly seen approach is choosing the adapter directly inside the service:

```java
// Illustrative COUNTER-EXAMPLE: the Sender classes here are hypothetical names.
final class CheckoutService {
    private final MessageSender sender;

    CheckoutService() {
        String mode = System.getenv("DELIVERY_MODE");
        if ("api".equals(mode)) {
            this.sender = new ApiMessageSender();
        } else {
            this.sender = new ConsoleMessageSender();
        }
    }

    void confirm(String email) {
        sender.send(email, "Order has been confirmed");
    }
}
```

This snippet places **two different responsibilities** in one spot:

- `CheckoutService` enforces order confirmation rules and requests sending a notification.
- `CheckoutService` simultaneously reads environment variables, chooses, and instantiates an infrastructure adapter.

As a result, changing a delivery mechanism may require editing the service; tests struggle to pass a fake to observe calls; configuration errors surface only when the business object is constructed; and multiple services may duplicate the same environment-selection logic. When adapters require URLs, auth keys, connection pools, or closeable resources, object creation becomes even more tangled.

**Design principle:** Keep the statements that decide *which concrete implementation to use* near the **entry point/bootstrap**. The class consuming the dependency receives a clear contract (typically through its constructor) and does not know how to choose or build the entire object graph itself.

> The `new` keyword is not a problem by itself. `new Order(...)` to create a data object inside business logic is usually reasonable. What needs to move to the startup boundary is the decision to create, configure, and own the **collaborators** or **infrastructure adapters** that business logic uses.

## 3. What Is a Composition Root?

The **composition root** is where the application **assembles the object graph**: creating concrete objects, connecting dependencies, and putting the ready objects into operation.

In plain Java, that is usually `main(String[] args)` or a startup class/factory invoked by `main`. In a web application, the assembly point may sit inside the web server or container startup process. In a scheduled job, it typically sits in the process/job bootstrap.

The composition root is responsible for:

1. Reading and validating required configuration **before** running business logic.
2. Deciding which concrete implementations to use and creating adapters.
3. Wiring constructor arguments along the proper dependency direction.
4. Defining object-sharing policies and lifecycle management order.
5. Handing the assembled services to the entry point that coordinates work.

It should **not** carry business rules, such as calculating order prices, applying promotions, or making payment approval decisions.

```mermaid
flowchart TB
    Config["Startup configuration"]
    Root["Main / composition root"]
    Concrete["Concrete adapter"]
    Service["CheckoutService"]
    Contract["MessageSender (contract)"]

    Config -->|"selects mode"| Root
    Root -->|"creates"| Concrete
    Root -->|"injects dependency via constructor"| Service
    Service -->|"uses"| Contract
    Concrete -.->|"implements"| Contract
```

**"Close to the startup boundary" is a responsibility boundary, not necessarily a single Java file.** When an object graph grows large, you can extract `createInfrastructure(...)`, `createApplication(...)`, or factories belonging to the bootstrap layer. These factories are still coordinated by the composition root, not called from business code whenever a dependency is needed.

## 4. Complete Example: Choosing Implementations in `Main`

The following example simulates sending notifications via console. There are two modes:

- `standard`: prints the notification.
- `audited`: still prints the notification, while also logging an illustrative audit trail line.

These are learning adapters; they **do not send real emails or make network calls**. Both modes fulfill the same capability `CheckoutService` needs: implementing `MessageSender.send(...)`.

Create `Main.java`:

```java
import java.util.Objects;

// Contract used by business logic.
interface MessageSender {
    void send(String recipient, String message);
}

// Concrete adapter for the sample application.
final class ConsoleMessageSender implements MessageSender {
    @Override
    public void send(String recipient, String message) {
        System.out.println("SEND " + recipient + ": " + message);
    }
}

// Decorator: preserves sending behavior, adds audit logging.
final class AuditedMessageSender implements MessageSender {
    private final MessageSender delegate;

    AuditedMessageSender(MessageSender delegate) {
        this.delegate = Objects.requireNonNull(delegate, "delegate");
    }

    @Override
    public void send(String recipient, String message) {
        delegate.send(recipient, message);
        System.out.println("AUDIT sent to " + recipient);
    }
}

// Business logic depends only on the contract, unaware of mode.
final class CheckoutService {
    private final MessageSender sender;

    CheckoutService(MessageSender sender) {
        this.sender = Objects.requireNonNull(sender, "sender");
    }

    void confirm(String email) {
        if (email == null || email.trim().isEmpty()) {
            throw new IllegalArgumentException("email is required");
        }
        sender.send(email, "Order has been confirmed");
    }
}

public class Main {
    public static void main(String[] args) {
        // 1. Read configuration at the startup boundary.
        String mode = args.length == 0 ? "standard" : args[0];

        // 2. Choose and create the concrete implementation.
        MessageSender sender = createSender(mode);

        // 3. Wire objects using constructor injection.
        CheckoutService checkout = new CheckoutService(sender);

        // 4. Begin executing application work.
        checkout.confirm("customer@example.test");
    }

    private static MessageSender createSender(String mode) {
        switch (mode) {
            case "standard":
                return new ConsoleMessageSender();
            case "audited":
                return new AuditedMessageSender(
                        new ConsoleMessageSender());
            default:
                throw new IllegalArgumentException(
                        "Unsupported delivery mode: " + mode);
        }
    }
}
```

Run with the JDK; no Spring or DI library required:

```bash
javac -encoding UTF-8 Main.java
java Main standard
```

Output:

```text
SEND customer@example.test: Order has been confirmed
```

Try another configuration without modifying `CheckoutService`:

```bash
java Main audited
```

Output:

```text
SEND customer@example.test: Order has been confirmed
AUDIT sent to customer@example.test
```

Running `java Main unknown` will fail with an `IllegalArgumentException` stating the unsupported mode. **Catching misconfiguration at startup** is usually much easier to diagnose than silently picking an unintended default adapter.

### 4.1. Why Is This DI and IoC?

`Main` decides between `new ConsoleMessageSender()` or `new AuditedMessageSender(...)`, and then calls `new CheckoutService(sender)`. `CheckoutService` receives the object via **constructor injection** and communicates only through the `MessageSender` interface.

Here:

- **Dependency Injection:** the dependency is supplied from the outside instead of being created by `CheckoutService`.
- **Inversion of Control:** authority over assembly decisions is moved to bootstrap; the service focuses on executing business logic.
- **Dependency Inversion Principle (DIP):** the high-level service depends on the `MessageSender` contract; concrete adapters implement that contract.

DI is a technique; IoC is the broader idea, and DIP is the design principle about dependency direction. **You do not need a DI container** to apply these three concepts at a foundational level.

### 4.2. If Adding a Real Adapter, What Changes?

When you need a real `SmtpMessageSender` or `HttpMessageSender`, the code creating the adapter (reading configuration, creating an HTTP client, passing connection details) belongs to bootstrap/infrastructure. `CheckoutService` still receives `MessageSender` via its constructor.

Adding a new adapter requires reviewing the **behavioral contract** (such as send failure reporting, retries, idempotency), not just matching Java signatures. Swapping implementations at the composition root isolates the point of change; it does not automatically guarantee that two adapters behave identically in every scenario.

## 5. How to Recognize the Startup Boundary

A practical question: **does this code run because the application is being stood up, or because a business request is being processed?**

| Component | Should do | Should not do |
| --- | --- | --- |
| `Main` / application bootstrap | Read configuration, select adapters, create services, wire the object graph. | Calculate discounts, validate order rules. |
| Bootstrap factory | Know concrete classes, create and configure adapters. | Be called implicitly from business services to pick environment settings themselves. |
| `CheckoutService` | Call `MessageSender.send(...)` per business rules. | Read `System.getenv(...)` to choose between `SmtpMessageSender` and `HttpMessageSender`. |
| Controller / job handler | Receive input, invoke the injected service. | Recreate connection pools, repositories, or services on every call without explicit scope design. |
| Infrastructure adapter | Know APIs/SDKs, connections, serialization, and external service errors. | Decide business policies not delegated to the adapter by its contract. |

When reading code, if multiple services contain `if (environment...) new ConcreteAdapter(...)` branches, implementation selection is likely scattered. Move those choices to the composition root or dedicated creator functions at the startup boundary.

### 5.1. Do Not Turn `main` into a "God Class"

If all object instantiation lives inside a single hundred-line `main`, the code becomes hard to read. You can preserve the principle by extracting **assembly details**:

```java
// Structural illustration: methods belong to bootstrap code.
static MessageSender createNotificationAdapter(AppConfig config) {
    // Choose concrete adapter based on validated configuration.
    // ...
}

static CheckoutService createCheckoutService(MessageSender sender) {
    return new CheckoutService(sender);
}
```

This snippet *illustrates organization*, where `AppConfig` is a hypothetical configuration type; use the complete example in Section 4 to run directly. The key point is that these factories belong to the **bootstrap** area and are called when assembling the application. They do not become a global registry that business services access.

### 5.2. Avoid Service Locator

Code like:

```java
// COUNTER-EXAMPLE; GlobalServices is a hypothetical registry.
final class CheckoutService {
    private final MessageSender sender =
            GlobalServices.get(MessageSender.class);
}
```

still forces the service to **look up** its dependencies itself, even if the registry was configured at startup. The constructor does not show what the class requires, tests depend on global state, and the origin of dependencies is hard to trace.

Using a framework/registry internally during bootstrap to complete wiring is different from having business services call it at runtime. The critical boundary is **who knows the dependency-provisioning mechanism**.

## 6. Distinguishing Startup Adapter Selection from Per-Request Behavior Selection

"Keeping concrete class selection close to the startup boundary" **does not mean** every decision across the application's lifetime must be pushed into `main`.

Two kinds of decisions must be distinguished:

| Situation | Example | Appropriate location |
| --- | --- | --- |
| **Choosing infrastructure by environment** | Dev uses a console adapter, production uses an HTTP adapter. | Bootstrap/composition root. |
| **Choosing business policy per request** | Domestic and international orders use different fee policies. | Injected service/policy receiving per-request data. |
| **Choosing channel per tenant/request** | One tenant uses email, another uses SMS within the same app. | A router/factory with a clear contract accepting request context; concrete adapters created/wired by bootstrap. |
| **Creating short-scoped dependencies** | Unit of work or transaction context existing only for one request. | An injected factory/scope manager, with clearly designed creation and closing ownership. |

For instance, if `CheckoutService` must send notifications over different channels depending on customer context, you can inject a `MessageSenderRouter` to pick the channel. The composition root constructs the router and supplies the adapters; the service applies **the rule for which channel is needed** through the appropriate contract. What to avoid is business logic calling `new SmtpClient(...)` itself or looking up beans by environment name.

**Subtle distinction:** deciding **who/when to send to** is business logic; deciding **which library/SDK/implementation class does the sending** belongs to assembly or infrastructure. When per-request variation exists, separate these two decisions with an appropriate abstraction rather than hardcoding choices too early.

## 7. Scope and Lifecycle Are Also Decided at the Assembly Point

Moving object creation to the startup boundary clarifies **who owns each instance**, **how long it is reused**, and **who releases resources**.

Three common scenarios:

1. **Long-lived sharing:** a stateless adapter or HTTP client designed to be thread-safe can be created once and passed to multiple services.
2. **Created per request:** transactions, request contexts, and certain short-lived state should be created, used, and closed within the proper scope; do not store a request-scoped object directly inside a singleton.
3. **Closeable resources:** connection pools, file handles, executors, or socket-backed adapters must have an explicit lifecycle owner.

In the Section 4 example, `ConsoleMessageSender` owns no network connections or files, so the code did not need to call `close()`. If replaced with a resource-holding adapter, the root can create and close an `AutoCloseable` for the application's lifetime, or pass a factory/scope manager responsible for creating and closing resources per request. **DI does not automatically close dependencies.**

Do not inject a repository holding an open transaction state into an application-wide singleton simply because you can pass it through a constructor. You must evaluate lifecycle boundaries and thread safety of the injected object.

### 7.1. Initialization Order and Error Handling

An object graph cannot be used safely if required dependencies have not been created yet. The composition root should:

- Check for invalid configuration and missing required values before serving requests.
- Create needed adapters first, then create the services that depend on them.
- Publish/launch the application **after** assembly succeeds.
- If initialization fails partway through, close the resources already created that the root owns.
- Avoid dependency cycles where `A` needs `B` while `B` needs `A`; usually it is better to revisit responsibility boundaries rather than relying on circular initialization tricks.

A DI container can automate wiring, scoping, and parts of the lifecycle when properly configured, but responsibility for dependency structure and scope suitability still belongs to application design.

## 8. Testing in Plain Java: Without Starting Full Infrastructure

When `CheckoutService` receives `MessageSender` through its constructor, tests do not need to create real adapters, read environment variables, or build the entire composition root. We only need a **fake** that records calls.

Keep `Main.java` from Section 4 and create `CheckoutServiceTest.java` in the same directory:

```java
final class RecordingSender implements MessageSender {
    int callCount;
    String lastRecipient;
    String lastMessage;

    @Override
    public void send(String recipient, String message) {
        callCount++;
        lastRecipient = recipient;
        lastMessage = message;
    }
}

public class CheckoutServiceTest {
    public static void main(String[] args) {
        RecordingSender fake = new RecordingSender();
        CheckoutService service = new CheckoutService(fake);

        service.confirm("customer@example.test");

        check(fake.callCount == 1, "Must call sender exactly once");
        check("customer@example.test".equals(fake.lastRecipient),
                "Wrong recipient");
        check("Order has been confirmed".equals(fake.lastMessage),
                "Wrong message");

        boolean invalidEmailRejected = false;
        try {
            service.confirm(" ");
        } catch (IllegalArgumentException expected) {
            invalidEmailRejected = true;
        }
        check(invalidEmailRejected, "Blank email must be rejected");
        check(fake.callCount == 1, "Do not send when data is invalid");

        boolean nullDependencyRejected = false;
        try {
            new CheckoutService(null);
        } catch (NullPointerException expected) {
            nullDependencyRejected = true;
        }
        check(nullDependencyRejected, "Required sender must not be missing");

        System.out.println("PASS");
    }

    private static void check(boolean ok, String message) {
        if (!ok) {
            throw new AssertionError(message);
        }
    }
}
```

Run:

```bash
javac -encoding UTF-8 Main.java CheckoutServiceTest.java
java CheckoutServiceTest
```

Expected output:

```text
PASS
```

**This test proves** that `CheckoutService` invokes the injected dependency properly, handles invalid input, and rejects a missing required dependency. It **does not prove** that the real email/API adapter actually delivers messages; verifying that requires appropriate integration tests.

Separate the two test groups:

| Goal | How to test |
| --- | --- |
| Business rules of the service | Inject fakes into the service and verify calls/results. |
| Application configuration and wiring | Smoke tests booting with `standard`, `audited`, and invalid configurations. |
| Contract of each adapter | Contract tests sharing guarantees that every implementation must obey. |
| Connectivity with external services | Integration tests in a controlled environment, checking timeouts, auth, and error handling. |

With a clear assembly point, business tests run fast and stay independent of bootstrap details.

## 9. Common Mistakes When Applying the Principle

### 9.1. Simply Moving `new` into a Global Factory

If `CheckoutService` changes from `new SmtpSender()` to `SenderFactory.global().get()`, it still has to **find and select** its dependency itself. Hiding construction behind a global singleton does not provide the explicitness of constructor injection.

### 9.2. Reading Environment Config Deep Inside Business Logic

`if ("production".equals(System.getenv("ENV"))) ...` across multiple services makes tests hard to control and can cause inconsistent behavior. Read configuration at startup, validate it, convert it into an appropriate config object, and choose adapters at the boundary.

### 9.3. Always Creating Interfaces Even Without Need

DI describes **how dependencies are passed**, and does not mandate that every constructor parameter be an interface. For a simple, stable class, injecting a concrete class is still DI. Interfaces are useful at infrastructure/business boundaries, when implementations must vary, or when an independent behavioral contract is needed.

### 9.4. Wiring Correct Types Without Considering Behavior and Lifecycle

Two classes implementing `MessageSender` may differ in retries, failures, side effects, and thread safety. The compiler only checks type compatibility; safe substitution also requires obeying behavioral contracts and managing lifecycles. Do not share an unsafe stateful object across multiple requests just because the root created it once.

### 9.5. Forcing Every Runtime Decision into Startup

If selection rules genuinely vary **per request**, hardcoding a single strategy in `main` can lose contextual information. The composition root creates the strategies and injects an appropriate router/factory; the request-handling component remains responsible for applying business rules through that contract.

### 9.6. Putting Business Logic into the Composition Root

The root may know `new CheckoutService(sender)`, but should not become the place deciding "orders over 500,000 VND get free shipping." That rule belongs to a business service/policy so it can be tested independently and reused.

## 10. Process for Applying This in a Plain Java Project

When refactoring an application that currently creates adapters inside services, you can follow this order:

1. **Identify the entry point:** `main`, web app bootstrap, or job entry point.
2. **List dependencies to assemble:** database/repositories, HTTP clients, clocks, message senders, transaction managers, configuration.
3. **Locate current implementation choices:** environment branches, registries, singletons, or adapter constructors inside business logic.
4. **Extract appropriate contracts:** prioritize infrastructure boundaries the business logic genuinely needs.
5. **Move required dependencies to constructors:** validate constructor inputs, use `final` where appropriate.
6. **Place config reading, adapter creation, and wiring in bootstrap:** split into smaller creator functions if the object graph is large.
7. **Define scopes and resource-closing locations:** do not mix request-scoped state into long-lived objects.
8. **Test business logic with fakes**, then verify configuration paths and run integration tests for key adapters.

This separation also clarifies the path toward a DI container: instead of manual `new`, the container builds the object graph from configuration provided at bootstrap. **Business services keep their constructor contracts and do not need to call container APIs.**

## 11. Self-Check

**Question 1.** `OrderService` currently calls `System.getenv("PAYMENT_MODE")`, followed by `new MockPaymentGateway()` or `new StripePaymentGateway()`. Identify the two mixed responsibilities and where gateway selection should move.

**Question 2.** An application has two deployment profiles: dev sends notifications via console, production sends via API. `OrderService` only needs `Notifier.send(...)`. Sketch the service's constructor and the three assembly steps in `main`.

**Question 3.** A system needs to select different notification channels per tenant within the same process. Should all tenant-selection logic go into `main`? What is the router's role and how is the dependency injected?

**Question 4.** A notification adapter creates a thread pool in its constructor. The root creates the adapter and injects it into a service. Who should be responsible for shutting down the thread pool when the application stops? If wiring fails partway through, what needs to happen?

**Question 5.** A service calls `ServiceLocator.get(PaymentGateway.class)` inside a processing method. Why does this fail the principle of selecting dependencies at the startup boundary, even if the service locator is registered in `main`?

**Reference hints:**

1. The service is handling business logic while knowing environment/infrastructure details; read config and select the adapter in bootstrap, passing the gateway into the constructor.
2. Constructor accepts `Notifier`; `main` reads/validates the mode, creates the corresponding implementation, injects it into `OrderService`, and starts execution.
3. Do not hardcode for a single tenant at startup; the root can create adapters and inject a router, while the router chooses per request based on contract and valid context.
4. The component owning the adapter's lifecycle (typically bootstrap/lifecycle manager) is responsible for closing resources, including cleanup on failed startup.
5. The service still looks up its dependency itself and depends on the registry; injecting the gateway or an appropriate abstraction directly makes dependency sources explicit and easy to test.

## 12. Key Takeaways

**Keeping concrete class selection close to the startup boundary** allows each part of the program to focus on its core responsibility: bootstrap chooses and wires adapters, while services use the supplied contracts. With constructor injection and a clear composition root, swapping adapters by environment, writing plain Java unit tests, and managing scope/lifecycle all become easier to control. When scaling up to a DI container, the principle stays the same: the container assists with **creation and wiring**, without replacing the need to design contracts and responsibility boundaries.

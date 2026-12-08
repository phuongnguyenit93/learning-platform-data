# DI Is a Design Technique and Can Be Implemented Without a Framework

## 1. Problem: A Class Handles Business Logic and Creates Its Own Dependencies

**Dependency Injection (DI)** is a design technique in which an object **receives the objects it needs to do its job from the outside**, instead of deciding how to instantiate or look them up itself. DI helps separate three responsibilities:

1. **Using dependencies:** the business class invokes the needed capabilities to complete its task.
2. **Creating dependencies:** another place decides which implementation to use and instantiates it with what configuration.
3. **Wiring dependencies:** another place connects the objects into a working application.

DI is a **design technique**, not an exclusive feature of Spring or any DI container. We can apply DI with ordinary constructors and `new` statements in Java. Containers simply help automate creating, connecting, and managing certain objects as systems become more complex.

Consider an order checkout feature: `CheckoutService` needs a payment gateway and a notification channel. The following style makes the business class pick both implementations itself:

```java
// Excerpt illustrating tight coupling, not a complete program.
final class CheckoutService {
    private final SandboxPaymentGateway payment = new SandboxPaymentGateway();
    private final ConsoleNotificationSender notification = new ConsoleNotificationSender();

    void checkout(String email, long amountVnd) {
        payment.charge(amountVnd);
        notification.send(email, "Payment successful");
    }
}
```

Here `CheckoutService` depends directly on concrete payment and notification mechanisms. To switch to another payment gateway, send emails instead of printing to the console, or test without performing external side effects, we must modify or work around the business class.

The issue **does not lie in using the `new` keyword**. Creating a simple value inside a method is normal. The problem arises when a class **both handles business rules and owns the decision of choosing and configuring the services it depends on**.

## 2. Separating Usage from Instantiation via Constructor Injection

In **constructor injection**, required dependencies are passed through the constructor. The class receives and uses them without needing to know where they were instantiated.

The example below uses plain Java only (Java 11 and above). Save the entire file as `App.java`:

```java
import java.util.Objects;

interface PaymentGateway {
    void charge(long amountVnd);
}

interface NotificationSender {
    void send(String recipient, String message);
}

final class CheckoutService {
    private final PaymentGateway payment;
    private final NotificationSender notification;

    CheckoutService(PaymentGateway payment, NotificationSender notification) {
        this.payment = Objects.requireNonNull(payment, "payment");
        this.notification = Objects.requireNonNull(notification, "notification");
    }

    void checkout(String email, long amountVnd) {
        if (email == null || email.isBlank()) {
            throw new IllegalArgumentException("Invalid email");
        }
        if (amountVnd <= 0) {
            throw new IllegalArgumentException("Amount must be greater than 0");
        }

        payment.charge(amountVnd);
        notification.send(email, "Payment successful: " + amountVnd + " VND");
    }
}

final class SandboxPaymentGateway implements PaymentGateway {
    @Override
    public void charge(long amountVnd) {
        System.out.println("[Sandbox] Charged " + amountVnd + " VND");
    }
}

final class ConsoleNotificationSender implements NotificationSender {
    @Override
    public void send(String recipient, String message) {
        System.out.println("[Notification to " + recipient + "] " + message);
    }
}

public final class App {
    public static void main(String[] args) {
        PaymentGateway gateway = new SandboxPaymentGateway();
        NotificationSender sender = new ConsoleNotificationSender();

        CheckoutService checkout = new CheckoutService(gateway, sender);
        checkout.checkout("an@example.com", 150_000);
    }
}
```

Run in the directory containing `App.java`:

```bash
javac App.java
java App
```

**Key takeaway:** `CheckoutService` only declares the two things it needs via `PaymentGateway` and `NotificationSender`. `App.main()` decides to use `SandboxPaymentGateway` and `ConsoleNotificationSender`, creates them with `new`, and passes them into the constructor. No framework, annotation, or class-scanning mechanism is involved.

There are two distinct relationship directions:

- **Compile-time dependency:** `CheckoutService` knows the *contracts* `PaymentGateway` and `NotificationSender`.
- **Runtime wiring:** `App.main()` selects the *concrete objects* and supplies them to `CheckoutService`.

```mermaid
flowchart TD
    Root["App.main() — composition root"] -->|creates| Gateway["SandboxPaymentGateway"]
    Root -->|creates| Sender["ConsoleNotificationSender"]
    Root -->|passes via constructor| Service["CheckoutService"]
    Service -->|uses via PaymentGateway| Gateway
    Service -->|uses via NotificationSender| Sender
```

In this example, `App.main()` is a **composition root**: a location near the application entry point where implementations are selected and the object graph is wired. Placing instantiation decisions here keeps business logic focused on behavior while clarifying how the application is configured.

## 3. How Do DI, IoC, and DIP Relate?

Three terms that often appear side by side serve different roles:

| Concept | Meaning | Applied to the example |
| --- | --- | --- |
| **Inversion of Control (IoC)** | A component delegates the authority to decide or coordinate part of its operation elsewhere. This is the broad idea. | `CheckoutService` does not decide which gateway to create itself. |
| **Dependency Injection (DI)** | A technique for supplying dependent objects to a consumer from outside. This is one way to implement IoC. | The constructor accepts `PaymentGateway` and `NotificationSender`. |
| **Dependency Inversion Principle (DIP)** | High-level business code should not be tied to low-level implementation details; both should depend on appropriate abstractions. | `CheckoutService` depends on interfaces rather than concrete gateway classes. |

**DI does not require interfaces.** Passing an object of a concrete class via a constructor is still DI. Interfaces are useful when you genuinely need implementation substitution, architectural boundaries, or isolated testing. Conversely, declaring interfaces for every class—even ones with no need for variation—can make code harder to follow without adding value.

**IoC is not synonymous with a DI container either.** IoC also shows up in callbacks, event handlers, or frameworks invoking application code. DI is a specific technique for inverting control over *dependency provision*.

## 4. Ways to Supply Dependencies to an Object

| Approach | When provided | When suitable | Points to note |
| --- | --- | --- | --- |
| **Constructor injection** | When creating the object | Required dependencies needed to ensure the object is always in a valid state | Too many constructor parameters may indicate the class is taking on too many responsibilities |
| **Method/parameter injection** | On each method call | Dependencies needed only for one operation or varying per call | Method signatures should accurately express the data and services the operation needs |
| **Setter injection** | After the object is created | Optional configuration that may change in a controlled way | Easy to leave objects under-initialized; must handle `null`, validity, and synchronization if multithreaded |

Example of **method injection**: a per-export summary formatter can be passed right when calling `export(report, formatter)`. It does not have to be state lasting the object's entire lifetime. Meanwhile, a mandatory payment gateway is a better fit for constructor injection.

For typical business services, **prefer constructor injection for required dependencies**. Checking `Objects.requireNonNull` in the constructor surfaces errors near the wiring point rather than waiting until a request runs to hit a `NullPointerException`.

## 5. Testing Without a Container, Server, or Real Services

When dependencies are supplied from outside, a test can pass in **test doubles**: simple objects that record calls and return controlled behavior. Below is plain Java testing, with no JUnit or Spring required.

Create `CheckoutServiceTest.java` alongside `App.java`:

```java
public final class CheckoutServiceTest {
    static final class RecordingGateway implements PaymentGateway {
        int calls;
        long lastAmount;

        @Override
        public void charge(long amountVnd) {
            calls++;
            lastAmount = amountVnd;
        }
    }

    static final class RecordingSender implements NotificationSender {
        int calls;
        String lastRecipient;

        @Override
        public void send(String recipient, String message) {
            calls++;
            lastRecipient = recipient;
        }
    }

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    static void testSuccessfulCheckout() {
        RecordingGateway gateway = new RecordingGateway();
        RecordingSender sender = new RecordingSender();
        CheckoutService service = new CheckoutService(gateway, sender);

        service.checkout("an@example.com", 150_000);

        check(gateway.calls == 1, "Must charge exactly once");
        check(gateway.lastAmount == 150_000, "Amount must be exact");
        check(sender.calls == 1, "Must send exactly one notification");
        check("an@example.com".equals(sender.lastRecipient), "Wrong recipient");
    }

    static void testInvalidAmountDoesNotCallDependencies() {
        RecordingGateway gateway = new RecordingGateway();
        RecordingSender sender = new RecordingSender();
        CheckoutService service = new CheckoutService(gateway, sender);

        boolean rejected = false;
        try {
            service.checkout("an@example.com", 0);
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }

        check(rejected, "Must reject invalid amount");
        check(gateway.calls == 0, "Must not charge");
        check(sender.calls == 0, "Must not send notification");
    }

    public static void main(String[] args) {
        testSuccessfulCheckout();
        testInvalidAmountDoesNotCallDependencies();
        System.out.println("All tests passed.");
    }
}
```

Run with the JDK:

```bash
javac App.java CheckoutServiceTest.java
java CheckoutServiceTest
```

`RecordingGateway` and `RecordingSender` make no network connections, charge no money, and send no notifications. They let us verify both **valid outcomes** and **avoiding side effects on invalid inputs**. A real test suite should also cover cases where the payment gateway throws an error: if `charge` fails, the success notification must not be sent.

DI makes this kind of test easy to write because business code is not forced to instantiate real gateways itself. However, **DI does not guarantee good tests by itself**; business rules, error handling, input validation, and critical paths still need verification.

## 6. Composition Root: Keeping Manual Wiring Manageable

For small applications, using `new` at the composition root is usually sufficient. A controllable way to organize it is:

1. Identify business classes and their required dependencies.
2. Define abstractions at boundaries needing substitution, such as `PaymentGateway`.
3. Pass dependencies via constructors; keep business classes unaware of infrastructure instantiation and configuration.
4. At the entry point, instantiate infrastructure objects first, then create services that use them.
5. Allocate, reuse, and close resources at the place that **owns the resource's lifecycle**.

For example, when switching from sandbox to a real gateway, the change can live solely in the composition root:

```java
// Wiring point illustration; RealPaymentGateway is an implementation provided by the application.
PaymentGateway gateway = new RealPaymentGateway(apiKey, endpoint);
NotificationSender sender = new EmailNotificationSender(mailClient);
CheckoutService checkout = new CheckoutService(gateway, sender);
```

In production code, access keys and endpoints should come from secure configuration at startup. `CheckoutService` itself does not need to know where they are read from.

Having multiple layers pass the same dependency through constructors is not automatically a flaw. However, if many intermediate layers merely forward an object without using it, revisit module boundaries, orchestrators, or how the composition root is structured; do not rush to global variables to hide those relationships.

## 7. Scope and Lifecycle Are Also Design Decisions

**Scope** describes the extent to which an object instance is shared. **Lifecycle** describes when it is created, remains valid, and is released. Even without a DI container, an application still has to decide both.

| Scope | Manual wiring approach | Examples and notes |
| --- | --- | --- |
| **Application-wide** | Create once on startup, pass the same reference to components that need it | Preconfigured clients, services holding no per-user state; consider thread safety if multithreaded |
| **Per request/task** | Create a set of objects per request or task, release when the task finishes | Query context, transaction, or per-request state; do not pass short-lived objects into long-lived objects if used after the scope ends |
| **Transient (on demand)** | Call `new` at each location or each usage | Processors with dedicated state; weigh instantiation cost and resource cleanup |

An instance shared application-wide **is not automatically thread-safe**. If a service holds mutable per-request state (for example `currentUser`), concurrent requests can overwrite each other's data. Conversely, creating a new instance per request does not solve the problem by itself if inside it still shares an unsafe mutable component.

**Whoever creates and owns a resource should clearly define who closes it.** For connections, streams, or clients requiring cleanup, use `try-with-resources` where appropriate or assign responsibility to a matching lifecycle manager. Avoid letting one service arbitrarily close a dependency shared by multiple other services. DI only supplies references; it does not handle resource closing on its own.

When systems grow, DI containers can help declare and enforce scopes, instantiate in dependency order, manage configuration, and handle lifecycles. Even so, we must still understand scope and resource ownership; misconfiguration can cause leaks or unintended state sharing.

## 8. Common Misconceptions and Design Pitfalls

| Practice | Why reconsider | Remedy |
| --- | --- | --- |
| `new` gateway, repository, or mail client right inside the business class | The consumer is tied to instantiation details, making swapping and testing hard | Move instantiation and implementation selection decisions to the composition root |
| `ServiceLocator.get(PaymentGateway.class)` inside a service | Dependencies are hidden; the constructor fails to expose the object's full requirements | Declare dependencies explicitly via constructor or method parameters |
| Passing the entire DI container into a service so it looks up objects itself | Blurs the boundary between business logic and wiring mechanism | Keep the container at the composition root; pass only the needed objects |
| Creating an interface for every class just to "have DI" | Increases type count without creating useful boundaries | Use interfaces when a real abstract contract exists; concrete classes can be injected too |
| Using setters for required dependencies | The service may be invoked before being fully configured | Use constructors and enforce invariants upon creation |
| Circular dependencies `A -> B -> A` | Makes instantiation, responsibility, and lifecycle hard to reason about | Revisit responsibility separation, extract a shared service, or use appropriate events |
| A constructor taking too many services | May indicate one class is doing too many jobs | Split use cases or responsibilities before trying to hide the parameter list |

**Does using DI forbid every `new`?** No. Creating value objects, collections, or short-lived internal objects belonging to the class's responsibility remains reasonable. What to avoid is hiding the selection, configuration, and management of external services that the business class depends on.

**Does using DI automatically satisfy DIP?** No. A service receiving a `ConcreteDatabaseClient` directly through its constructor is DI, yet it remains bound to a concrete class. Whether an abstraction is needed depends on design goals and how stable that boundary is.

## 9. When Do You Need a DI Container?

| Situation | Reasonable approach |
| --- | --- |
| Small program, few services, minimal configuration variants | Hand-written constructor injection and composition root are usually clear and sufficient |
| Application with many modules, environment-specific implementations, repetitive object creation wiring | Consider a DI container to reduce boilerplate wiring and centralize configuration |
| Need complex lifecycle management, request scoping, resource cleanup, or framework integration | A container can help, provided scopes and dependency relationships are well understood |
| Learning, prototyping, or testing business logic independently | Start with plain Java to master the mechanics before mapping onto a container |

When using Spring or another framework later on, you may encounter annotations to declare components, constructors to receive beans, and scope configurations. **Those tools automate a principle already seen in `App.main()`**: choosing objects, creating them, and passing them where they are used. Frameworks do not make decisions about business boundaries, sound abstractions, or lifecycle safety for you.

## 10. Practice and Self-Check

**Exercise 1 — Swap implementation without editing business logic.** Write a `FailingPaymentGateway` that always throws `IllegalStateException` in `charge`. Pass it through `CheckoutService`'s constructor and verify that `NotificationSender` is not invoked when payment fails. Modify only object creation code and tests.

**Exercise 2 — Distinguish design choices.** For each example below, decide whether to inject or instantiate directly: (a) a temporary `ArrayList` to collect data inside a method; (b) an `EmailClient` needing an endpoint and token; (c) a `CurrencyFormatter` that changes per request; (d) a `PaymentGateway` with sandbox and production implementations. Explain each decision in terms of ownership and dependency substitutability rather than counting `new` keywords.

**Exercise 3 — Lifecycle.** Suppose `NotificationSender` is shared application-wide, while `CheckoutContext` holds a transaction ID specific to each request. Sketch where each object is created and when its lifetime ends. What goes wrong if `NotificationSender` writes `currentTransactionId` into a shared field?

To test your understanding, make sure you can answer three questions: **Who needs the dependency? Who creates and selects the dependency? Who owns its lifecycle?** Once you can cleanly separate those three responsibilities in plain Java, you have grasped the core of Dependency Injection before adopting a DI container.

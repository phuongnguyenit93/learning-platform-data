# Benefits, Costs, and Limits of Applying Dependency Injection

## 1. Viewing DI as a Design Decision with Trade-offs

**Dependency Injection (DI)** is a way of passing the objects a component needs to use from the outside, rather than letting that component create or look them up itself. This is a technique that implements **Inversion of Control (IoC)**: authority over how objects are created and wired is moved out of the class executing business logic.

For example, `CheckoutService` needs a payment component. If it calls `new BankPaymentGateway(...)` itself, order processing becomes tied to how the payment gateway is instantiated. When receiving `PaymentGateway` through its constructor, the service only needs to know how to **use** the payment gateway; application startup code takes responsibility for **choosing, creating, and wiring** the appropriate object.

DI typically brings dependency substitutability, easier testing, and clearer responsibility boundaries. In return, you have to manage configuration, initialization flow, sharing scope, and object lifecycle. **DI is a tool for controlling dependencies, not a goal to apply to every class.**

After this lesson, you will be able to:

- Explain how DI reduces coupling and improves testability.
- Recognize costs in code volume, configuration, debugging, sharing scope, and object lifecycle.
- Distinguish real benefits of DI from benefits that DI **does not guarantee on its own**.
- Choose manual DI in plain Java or a DI container according to application complexity.

## 2. Walkthrough Example: Swapping Dependencies at the Composition Root

Consider an order checkout service. A tightly coupled design might start like this:

```java
final class CheckoutService {
    String checkout(String orderId, long amountVnd) {
        BankPaymentGateway gateway = new BankPaymentGateway(/* configuration */);
        return gateway.pay(orderId, amountVnd);
    }
}
```

In this approach, `CheckoutService` both handles the use case and decides the payment technology and object creation details. For instance, to test without executing real transactions, you must edit this class or use complex techniques to intercept object instantiation.

With **constructor injection**, we move that decision outside. The following Java example needs no framework; place all code in `App.java`:

```java
import java.util.Objects;

interface PaymentGateway {
    String pay(String orderId, long amountVnd);
}

final class CheckoutService {
    private final PaymentGateway gateway;

    CheckoutService(PaymentGateway gateway) {
        this.gateway = Objects.requireNonNull(gateway, "gateway");
    }

    String checkout(String orderId, long amountVnd) {
        if (amountVnd <= 0) {
            throw new IllegalArgumentException("amountVnd must be positive");
        }
        return gateway.pay(orderId, amountVnd);
    }
}

// Simulates payment only; does not connect to a bank.
final class DemoPaymentGateway implements PaymentGateway {
    @Override
    public String pay(String orderId, long amountVnd) {
        return "demo-transaction-for-" + orderId;
    }
}

public class App {
    public static void main(String[] args) {
        // Composition root: where application objects are created and wired.
        PaymentGateway gateway = new DemoPaymentGateway();
        CheckoutService checkout = new CheckoutService(gateway);

        System.out.println(checkout.checkout("ORDER-42", 120_000));
    }
}
```

Run with `javac App.java` followed by `java App` using a suitable JDK. In a real application, `DemoPaymentGateway` can be replaced with a bank adapter receiving an HTTP client, configuration details, and related objects. **`CheckoutService` does not need to change when changing how the payment gateway is created or implemented**, as long as the `PaymentGateway` contract still fits.

```text
Composition root (App.main)
   | creates DemoPaymentGateway
   | creates CheckoutService(gateway)
   v
CheckoutService ---> PaymentGateway <--- DemoPaymentGateway
   (uses)             (contract)           (implementation)
```

This is **manual DI**: source code directly creates and passes dependencies. A DI container automates part of the wiring process, but it is not a prerequisite for DI.

## 3. Observable Benefits

### 3.1. Reducing Coupling to Implementation Details

`CheckoutService` does not need to know how the payment gateway is initialized, which library calls the API, or where credentials are loaded from. When a dependency changes, edits are typically concentrated in the adapter and composition root.

However, the actual degree of decoupling depends on **contract quality**: if an interface exposes vendor-specific data types, the consumer remains tightly coupled to that vendor. Creating an interface for every class does not automatically produce good architecture either.

### 3.2. Fast and Controllable Business Logic Testing

We can pass a fake object into the class under test. Place the following example in `CheckoutTest.java` in the same directory as the compiled `App.java`:

```java
public class CheckoutTest {
    static final class SpyGateway implements PaymentGateway {
        String receivedOrderId;
        long receivedAmount;

        @Override
        public String pay(String orderId, long amountVnd) {
            receivedOrderId = orderId;
            receivedAmount = amountVnd;
            return "fake-transaction";
        }
    }

    public static void main(String[] args) {
        SpyGateway spy = new SpyGateway();
        CheckoutService service = new CheckoutService(spy);

        String result = service.checkout("ORDER-1", 30_000);
        if (!"fake-transaction".equals(result)
                || !"ORDER-1".equals(spy.receivedOrderId)
                || spy.receivedAmount != 30_000) {
            throw new AssertionError("Checkout did not forward the request correctly");
        }

        System.out.println("PASS");
    }
}
```

Run `javac App.java CheckoutTest.java` and `java CheckoutTest`. This test needs no network connection or DI container: it verifies `CheckoutService` behavior and how the service uses the `PaymentGateway` contract.

**Important limitation:** testing with fakes only shows that the class uses its dependency according to the test's assumptions. It **does not prove** that the real payment adapter, configuration, transactions, and object wiring work properly. Appropriate integration tests are still needed.

### 3.3. Centralizing Configuration and Initialization

When an application has multiple environments or implementation choices, the composition root is a clear place to decide which dependency to supply. For example, development can use a simulated adapter, while production uses an adapter integrated with a payment provider. Business components do not need `if (environment == ...)` branches scattered across their code.

This helps clarify **who is responsible for creating a resource**, **who owns the resource**, and **when it must be released**. Yet passing an object into a constructor does not by itself close connections or decide whether the object is safe to share across multiple threads.

### 3.4. Making Class Requirements Explicit

A constructor like `CheckoutService(PaymentGateway gateway)` shows that the class cannot function without a payment gateway. Conversely, a constructor with too many parameters is a sign worth examining: the class may be taking on too many responsibilities, or dependencies have not been grouped into meaningful roles.

DI also supports applying the **Dependency Inversion Principle (DIP)** when business logic depends on stable contracts rather than infrastructure details. Keep the distinction clear: DIP is a design principle; DI is a technique for providing dependencies. One can use DI while still violating DIP—for instance, passing a concrete vendor SDK directly into business logic.

## 4. Costs of Using DI

| Cost category | Symptoms | How to manage |
| --- | --- | --- |
| Wiring code | Must instantiate and connect objects; more constructors or factories. | Centralize at the composition root; only abstract points that genuinely need substitution or isolation. |
| Dependency graph complexity | One object pulls in many others; cycles `A -> B -> A` can appear. | Keep dependency flow directed; redistribute responsibilities to eliminate cycles. |
| Misconfiguration | Passing the wrong implementation, missing dependencies, wrong environment config. | Verify configuration and startup wiring in integration tests or smoke tests. |
| Lifecycle and sharing scope | Sharing stateful objects across requests, holding resources too long, or closing too early. | Clearly define who creates, who uses, who closes; check thread safety and scope. |
| Traceability when errors occur | Must trace from business class back to object creation site; with containers, may need to inspect bindings/configuration. | Use clear names, keep configuration near the composition root, limit unnecessary dynamic registrations. |
| Framework learning and operational cost | Annotations, class scanning, proxies, bean selection rules, and startup failures. | Start with constructor injection in plain Java; add a container when wiring volume becomes large enough. |

### 4.1. Cost Is Not Just Lines of Code

Not every project needs many interfaces or a framework. For a small application with a single stable implementation, adding numerous factories and intermediate layers can force readers to open many files just to understand one simple feature.

A cost more significant than line count is **cognitive load**: maintainers have to know where a dependency comes from, which implementation is chosen, how long the object is reused, and what happens if initialization fails.

### 4.2. Scope and Lifecycle Can Create Subtle Bugs

Three common models:

- **One shared object** across the application: suitable for components holding no per-user mutable state, or components designed to be thread-safe. Never assume every singleton is thread-safe.
- **A new object for each usage**: reduces the risk of shared state, though it may incur instantiation overhead and allocate more resources.
- **An object tied to a request or unit of work**: useful for state or resources that should only exist within that scope; ensure it is not retained by longer-lived objects.

For instance, passing an object containing a mutable `currentUserId` into a service shared across all requests can easily leak data between requests without proper concurrency control. A class owning connections, streams, or executors must have its own resource-closing rules; **DI does not automatically make objects thread-safe and does not automatically manage resource closing**. Some DI containers support lifecycle hooks, but they must be configured and used properly.

### 4.3. Containers Reduce Wiring Boilerplate but Increase Implicit Mechanics

A DI container can eliminate repetition when the dependency graph grows large, manage scopes, and validate certain startup errors. In exchange, selecting implementations may depend on annotations, configuration, binding names, or precedence rules. Some errors only appear at application startup or when a particular configuration branch is exercised.

One should not conclude that DI containers always make applications significantly faster or slower. Object creation and lookup overhead depends on the framework, configuration, and when it executes; for services making network or database calls, I/O cost is usually far more significant. Optimize only based on appropriate measurements.

## 5. Limits: DI Does Not Solve Other Design Problems for You

1. **It cannot fix flawed business logic or bloated classes.** A `CheckoutService` with 15 dependencies can still be hard to maintain, even if all 15 dependencies are injected.
2. **It does not guarantee real dependencies are safely interchangeable.** Two adapters sharing the same interface can still differ in latency, failure modes, transactions, or consistency guarantees. Clear contracts and integration tests are required.
3. **It does not replace configuration and secret management.** DI passes an HTTP client or configuration into an object; it does not protect credentials or enforce access control on its own.
4. **It does not eliminate dependencies between components.** The usage relationship still exists—it is merely made explicit while shifting creation and wiring decisions outside.
5. **It does not mean every object needs injection.** Value objects, DTOs, temporary collections, calculation results, or simple objects created within a method generally do not need DI.

One misstep to avoid is using a **Service Locator** in business code:

```java
// Pattern to avoid in business classes:
PaymentGateway gateway = Registry.get(PaymentGateway.class);
```

Here, the dependency does not appear in the constructor; the class must know about a global registry, and tests must set up registry state. For required dependencies, **constructor injection is usually more transparent**.

Similarly, there is no need to turn every `new` call into DI. Creating `new Money(...)` or `new ArrayList<>()` inside logic is normally fine. Focus primarily on **collaborators** that carry behavior, side effects, configuration, or lifecycles needing management at the application boundary.

## 6. When Does DI Provide Value?

| Situation | Usually reasonable decision | Reason |
| --- | --- | --- |
| Email sending, payment, API calls, or data access services | Inject collaborators via constructor. | Easy to swap adapters and test business logic without real I/O. |
| Applications with multiple adapters or environment configurations | Centralize wiring at the composition root; consider a container as the graph grows. | Control implementation selection and lifecycle in one place. |
| Pure tax calculation functions with no state and no I/O | Call functions or instantiate simple objects directly. | DI is unlikely to bring benefits outweighing added complexity. |
| Small scripts with one fixed dependency and little testing | Minimal manual DI or direct instantiation. | Keep the design readable; separate later when a real need arises. |
| Components holding per-request state or closeable resources | Can be injected, but scope/ownership must be designed clearly. | DI does not resolve state sharing or resource release automatically. |

You can evaluate before introducing a new abstraction:

1. Does this dependency involve I/O, time, randomness, environment, or external systems that make tests hard to control?
2. Is there a likelihood of swapping implementations, changing configuration, or simulating behavior at this boundary?
3. Does the object have a lifecycle, resources, or state requiring a clear owner?
4. Is the cost of adding an abstraction and wiring code lower than the cost of maintaining the current coupling?

If the answers are mostly **yes**, constructor injection and a composition root are usually a good starting point. If mostly **no**, a simpler design may fit better; expand only when a demonstrated need arises.

## 7. Practice Exercise and Self-Check

**Context:** `ReportService` generates reports, fetches data from a database, formats the content, and sends it via email.

Try to:

1. Identify which collaborators need injection (hint: reading data, sending email) and which part can be a pure function (hint: formatting content when there is no external state).
2. Sketch the constructor of `ReportService` and a composition root using real adapters in the application and fake adapters in tests.
3. Point out who creates and closes database resources; distinguish a short-lived connection object from a shared component managing a connection pool.
4. Identify at least one unit test using fakes and one integration test requiring real adapters or an equivalent test environment.

A reasonable design could be `ReportService(ReportRepository repository, EmailSender sender)`, where this class only orchestrates the use case. The composition root instantiates the corresponding adapters and manages database resources according to the library's contract. Unit tests verify that report data is handed to `EmailSender`; integration tests check queries, data mapping, connections, and email configuration in a test environment.

**Key takeaway:** DI is valuable when it makes dependency usage more independent of creation and wiring, enabling controlled testing and implementation changes. Weigh those benefits against configuration cost, graph complexity, scope, and lifecycle; start with plain Java, and adopt a container only when application complexity truly calls for it.

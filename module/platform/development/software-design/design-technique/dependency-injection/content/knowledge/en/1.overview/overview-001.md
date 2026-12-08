# What Is Dependency Injection and What Problem Does It Solve?

> **Chapter:** Overview  
> **Topic:** Dependency Injection (DI), Inversion of Control (IoC), and organizing dependencies in plain Java.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain *dependency* and *dependency injection* with a concrete Java example.
2. Identify the problem when a class both handles business logic and creates the services it uses.
3. Use **constructor injection** to move object creation and wiring responsibilities outside the business class.
4. Distinguish DI, IoC, and the Dependency Inversion Principle (DIP) without conflating the three concepts.
5. Manually wire an application at the **composition root**, substitute dependencies during testing, and begin recognizing issues related to scope and object lifecycle.

## 2. Where Does the Problem Start?

Suppose a retail application needs to send a notification after confirming an order. `OrderService` handles the business rules, while `ConsoleMessageSender` takes care of sending the notification (in this learning example, printing to the console).

An initial implementation might look like this:

```java
final class ConsoleMessageSender {
    void send(String recipient, String content) {
        System.out.printf("To %s: %s%n", recipient, content);
    }
}

final class OrderService {
    // The business class decides on its own to create a concrete dependency.
    private final ConsoleMessageSender sender = new ConsoleMessageSender();

    void confirmOrder(String customerEmail) {
        // Assume order confirmation rules have already been processed.
        sender.send(customerEmail, "Order has been confirmed");
    }
}
```

This small snippet works, but it has a coupling constraint: **`OrderService` both uses `ConsoleMessageSender` and decides how to create it.** In a larger program, the dependency could be a real email sender, a data repository, a payment system, or an HTTP client.

In that case, the approach above causes the following difficulties:

| Situation | Consequence when `OrderService` creates its own dependency |
| --- | --- |
| Switching from console notifications to email or SMS | Must modify `OrderService` or add branching logic to choose the delivery method. |
| Testing order confirmation rules in isolation | Hard to replace the real sender with a fake object; tests may cause side effects. |
| Dependency requires a URL, token, connection pool, or other objects | The dependency's constructor grows increasingly complex, pulling configuration details into the business class. |
| Multiple services share a single resource | Each class creating its own instance can spawn unnecessary resources and make closing them hard to manage. |

The core issue is **not** that the `new` keyword is inherently harmful. The problem is that *decisions about creating, configuring, and choosing dependency implementations* are scattered inside classes that should only focus on using them.

## 3. What Is Dependency Injection?

**Dependency Injection (DI)** is a technique for providing the objects a class needs **from the outside**, instead of letting the class create them itself or look them up in a global store.

Three roles to distinguish:

- **Client/consumer:** the object that needs to use a capability, such as `OrderService`.
- **Dependency:** the object that provides the capability being used, such as a `MessageSender`.
- **Assembler/composition root:** the place where objects are created and dependencies are passed into the right places, such as `Main.main`.

With **constructor injection**, dependencies are declared directly in the constructor. This is usually the good default choice for required dependencies that must be present for an object to be in a valid state.

### 3.1. A Plain Java Example, No Framework Needed

Create a `Main.java` file with the following complete content:

```java
import java.util.Objects;

interface MessageSender {
    void send(String recipient, String content);
}

final class ConsoleMessageSender implements MessageSender {
    @Override
    public void send(String recipient, String content) {
        System.out.printf("To %s: %s%n", recipient, content);
    }
}

final class OrderService {
    private final MessageSender sender;

    // Constructor injection: explicitly declare the required dependency.
    OrderService(MessageSender sender) {
        this.sender = Objects.requireNonNull(sender, "sender");
    }

    void confirmOrder(String customerEmail) {
        sender.send(customerEmail, "Order has been confirmed");
    }
}

public class Main {
    public static void main(String[] args) {
        // Composition root: where the object graph is created and wired.
        MessageSender sender = new ConsoleMessageSender();
        OrderService orderService = new OrderService(sender);

        orderService.confirmOrder("customer@example.test");
    }
}
```

Run with the JDK (no DI library required):

```bash
javac Main.java
java Main
```

Expected output:

```text
To customer@example.test: Order has been confirmed
```

Here `ConsoleMessageSender` only simulates sending a notification using `System.out`; **it does not send real emails**.

The key difference lies in these two lines:

```java
MessageSender sender = new ConsoleMessageSender();
OrderService orderService = new OrderService(sender);
```

`Main` decides how to instantiate and pass `sender`; `OrderService` only knows the `MessageSender.send(...)` contract. To switch to an `EmailMessageSender` or `SmsMessageSender` implementing `MessageSender`, we change the wiring at the composition root. The `confirmOrder` business logic does not need to know what technology the object uses to send notifications.

```mermaid
flowchart TD
    Root["Main.main — composition root"] -->|creates| Impl["ConsoleMessageSender"]
    Root -->|passes sender into constructor| Service["OrderService"]
    Service -->|uses| Contract["MessageSender"]
    Impl -.->|implements| Contract
```

> **Recognizing DI:** Look at where `OrderService` receives `MessageSender`. If `OrderService` receives it through its constructor instead of calling `new ConsoleMessageSender()` itself or looking it up from a registry, that is constructor injection. `Main` using `new` is completely normal.

### 3.2. Is an Interface Mandatory?

**No.** The following example is still DI because `ReportService` receives its dependency from the outside:

```java
final class ReportService {
    private final PdfRenderer renderer;

    ReportService(PdfRenderer renderer) {
        this.renderer = renderer;
    }
}
```

The snippet above assumes `PdfRenderer` is an already defined class. DI describes **how a dependency is provided**; choosing an interface or a concrete class depends on extensibility needs, API stability, and testing goals. You should not create an interface for every class just to look like you are using DI.

## 4. What Problems Does DI Solve?

### 4.1. Reducing Coupling Between Business Logic and Infrastructure

`OrderService` needs **the ability to send notifications**, not necessarily knowledge of how to connect to SMTP or an SMS API. When a class depends on an appropriate contract, changing the notification technology has minimal impact on order confirmation logic.

Note: DI **does not automatically eliminate all coupling**. If the constructor still accepts a concrete class, the client still depends on that type; DI only moves instantiation responsibility outside. Using an appropriate abstraction can reduce coupling one step further.

### 4.2. Fast and Controllable Testing

A unit test should verify that confirming an order produces the right notification request, **without** sending a notification over the network. We can pass in a fake that records calls.

Keep `Main.java` from section 3 and create `OrderServiceTest.java` in the same directory:

```java
final class RecordingMessageSender implements MessageSender {
    String lastRecipient;
    String lastContent;
    int callCount;

    @Override
    public void send(String recipient, String content) {
        lastRecipient = recipient;
        lastContent = content;
        callCount++;
    }
}

public class OrderServiceTest {
    public static void main(String[] args) {
        RecordingMessageSender fake = new RecordingMessageSender();
        OrderService service = new OrderService(fake);

        service.confirmOrder("customer@example.test");

        if (fake.callCount != 1
                || !"customer@example.test".equals(fake.lastRecipient)
                || !"Order has been confirmed".equals(fake.lastContent)) {
            throw new AssertionError("OrderService sent an incorrect notification");
        }

        System.out.println("PASS");
    }
}
```

```bash
javac Main.java OrderServiceTest.java
java OrderServiceTest
```

Expected output: `PASS`. This is a plain Java test using `AssertionError`, with no dependency on JUnit, a DI container, a database, or external services. In a real project, the same idea can be written with JUnit/Mockito when needed.

**What the test proves:** `OrderService` works with any implementation fulfilling `MessageSender`; creating the fake belongs to the test code. **What the test does not prove:** that the real email system works; that part requires separate integration testing.

### 4.3. Centralizing Configuration and Wiring in One Place

When a program needs `NotificationService`, `OrderRepository`, `PaymentGateway`, `Clock`, and so on, each object may have its own dependencies. If every service creates everything internally, configuration logic becomes scattered.

The **composition root** is where the *object graph* (the network of objects and their dependency relationships) is assembled. In a small Java application, this may be `main` or an application initialization factory; in a web app, it is typically the bootstrapping phase. Practical rule: **create dependencies at the application edge and pass them to where they are used**.

Example wiring flow diagram:

```text
Main / composition root
    ├── creates configuration and infrastructure adapters
    ├── creates MessageSender (concrete implementation)
    └── creates OrderService(sender)
            └── calls MessageSender.send(...) when confirming an order
```

It is not necessary to move **every** `new` operation to the composition root. Creating small data objects like `new Order(...)` or `new ArrayList<>()` directly in the appropriate logic is usually not a DI concern. Prioritize injecting **collaborators** that have side effects, resources, configuration, or need substitutability.

## 5. How Do DI, IoC, and DIP Differ?

These three related terms answer three different questions:

| Concept | Question it answers | How to understand it in the example |
| --- | --- | --- |
| **Inversion of Control (IoC)** | Who decides the object creation, linking, and coordination process? | The decision of choosing and wiring `MessageSender` is moved out of `OrderService`. |
| **Dependency Injection (DI)** | How does an object receive the collaborators it needs? | `OrderService(MessageSender sender)` receives its dependency via its constructor. |
| **Dependency Inversion Principle (DIP)** | What kind of contract should high-level business modules and low-level details depend on? | `OrderService` relies on `MessageSender`; `ConsoleMessageSender` implements that contract. |

**IoC is a broader idea than DI.** DI is one technique that realizes IoC at the dependency-provision step; IoC also appears in callbacks, event loops, and frameworks calling application code. **DIP is a design principle**, not another name for DI. An application can use DI with constructors accepting concrete classes without fully applying DIP. Likewise, one can design modules around abstractions without using a DI container.

A DI container such as Spring is **a tool that helps automate wiring**; using a container is not a prerequisite for calling a design DI. Conversely, having a container while code still instantiates every important adapter internally yields very little DI benefit.

## 6. Common Forms of Dependency Injection

| Form | How it is passed | Suitable when | Points to note |
| --- | --- | --- | --- |
| **Constructor injection** | `new OrderService(sender)` | Required dependencies that remain stable throughout the object's lifetime | The constructor clearly expresses requirements; `null` checks can run immediately upon creation. |
| **Method injection** | `service.execute(sender)` | Dependencies that vary per call or are only needed for one operation | Avoid turning the parameter list into too many infrastructure services. |
| **Setter injection** | `service.setSender(sender)` | Truly optional dependencies or ones that need to change after creation | Easy to end up with missing-dependency states if defaults and validation are lacking. |
| **Field injection** | Framework assigns directly to a field | Supported by some frameworks | Hard to instantiate in plain Java, hides dependencies; not preferred in new designs. |

Prefer **constructor injection** for dependencies needed so the object is ready for use immediately after construction. Do not turn a component into an object that can exist in an invalid state just to avoid constructor parameters.

## 7. Scope and Lifecycle: Who Creates, Who Uses, Who Cleans Up?

DI does not stop at passing parameters. The assembler also needs to understand the **lifecycle** of dependencies:

- **Application-wide/shared:** for example, a client designed to be safely shared across multiple services. A shared object may live until the application stops.
- **Transient (created fresh when needed):** each wiring creates a separate instance, suitable for components with independent, short-lived state.
- **Request- or unit-of-work-scoped:** for example, a transaction context tied to a single request; when the request ends, it is released via the corresponding mechanism.

Scope is **a policy regarding an object's lifetime and sharing**, not an inherent property of an interface. Plain Java still has scope because the programmer can choose to create one instance and reuse it or create a new instance; a DI container simply helps manage that policy systematically.

Questions to ask when wiring:

1. Does this object hold mutable state? If shared across multiple threads, is it thread-safe?
2. Do resources such as connections, streams, or executors need to be closed? **The place that owns creation and lifecycle management** needs a clear cleanup strategy (for example `AutoCloseable`/`try-with-resources` where appropriate).
3. Is a long-lived service directly holding a dependency valid only for a short-lived request? Holding it that way may cause it to use stale context data or already-closed resources.

For an introductory lesson, simply remember: **separating creation from usage gives lifecycle selection and management a single place of responsibility**, though DI by itself does not guarantee thread safety, does not automatically close resources, and does not automatically prevent memory leaks.

## 8. Misconceptions and Design Pitfalls to Avoid

**Misconception 1 — "Using `new` violates DI."** Using `new` in `Main` or a factory for wiring is normal. The problem is when a business class itself decides or hardcodes infrastructure dependencies that need to be replaceable.

**Misconception 2 — "You need Spring to use DI."** Section 3 wired objects manually and Section 4 tested them using plain Java. Containers are helpful when systems grow large and need automatic wiring/scoping, but they carry their own configuration, lifecycle, and debugging overhead.

**Misconception 3 — "Every class must have an interface."** There is no need to create `IOrderService`, `IMessageSender`, etc., en masse without a design reason. Only introduce abstractions at boundaries where you genuinely need to decouple business logic from details or allow substitution.

**Misconception 4 — "Service locator is equivalent to DI."** Code like the following hides real dependencies and ties the service to a global registry:

```java
// Counterexample illustration; GlobalRegistry is a hypothetical API.
final class OrderService {
    private final MessageSender sender = GlobalRegistry.get(MessageSender.class);
}
```

With DI, the caller passes `MessageSender` explicitly; the constructor shows what the object needs. A service locator often makes tests depend on registry state and makes it hard to trace where objects are created.

**Misconception 5 — "DI automatically solves every architectural problem."** DI does not replace clear module boundaries, does not prevent business logic from being placed in the wrong class, and does not automatically fix a **circular dependency** (`A` needs `B` while `B` needs `A`). A dependency cycle is usually a sign to revisit how responsibilities are divided.

**Signs adjustments are needed:** a constructor has too many unrelated dependencies, every test has to wire the entire system, or changing an adapter still requires modifying multiple business classes. When encountering these signs, review responsibility cohesion and abstraction placement before adding a new framework.

## 9. Self-Check Questions

**Scenario A.** A `UserService` calls `new JdbcUserRepository(...)` itself. Switching databases or using a fake repository for tests both require editing `UserService`. Which responsibility would you move outside? Name an appropriate constructor parameter and where the concrete implementation should be created.

**Scenario B.** An `InvoiceService` receives a concrete `PdfRenderer` through its constructor. Is this DI? Does it necessarily follow DIP? Explain in one sentence per concept.

**Scenario C.** `OrderService` uses a shared thread-safe HTTP client; another component stores information for the current request. Should these two dependencies share the same scope? What could happen if an application-wide service directly holds request data?

**Comparison hints:**

1. A: Pass `UserRepository` or a corresponding abstraction into the constructor; create `JdbcUserRepository` at the composition root. When multiple adapters are not yet needed, you can still inject the concrete class to first separate creation from usage.
2. B: **Yes, it is DI** because the dependency comes from outside; **it does not automatically apply DIP** because `InvoiceService` still depends directly on a concrete class.
3. C: The HTTP client can be shared if the client itself supports safe sharing; request data typically requires request scope. Holding it in a singleton can lead to stale data, context leakage, or accessing objects past their lifecycle.

## 10. Key Takeaways

The core of Dependency Injection is that **an object describes what it needs; the wiring code is responsible for providing it**. In plain Java, constructor injection together with a clear composition root is a strong starting point: it reduces coupling between usage and instantiation, makes substituting dependencies in tests straightforward, and places configuration, scope, and lifecycle decisions in a controllable location. As the problem grows, a DI container can automate wiring, but the fundamental design principles remain the same.

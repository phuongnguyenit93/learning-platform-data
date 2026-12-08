# Roles of the Composition Root, Consumer, and Injected Dependency

## 1. Why Distinguish the Three Roles?

In **Dependency Injection (DI)**, an object still uses other objects to complete its work, but it does not decide how to instantiate or choose those objects itself. **Creation and wiring** are moved outside. This is one way of implementing **Inversion of Control (IoC)**: control over supplying collaborators lies with the wiring code rather than inside the business code.

To understand a DI system, always locate the three roles:

| Role | Answers the question | Example in a booking application |
| --- | --- | --- |
| **Composition root** | Who chooses implementation classes, creates objects, connects them, and decides their lifetimes? | `Main.main()` creates the repository, notification sender, service, and controller. |
| **Consumer** (*dependent object*) | Who needs collaborators to fulfill its responsibilities? | `BookingService` needs to save confirmations and send notifications. |
| **Injected dependency** | Which object/collaborator is supplied from outside? | `BookingRepository` and `NotificationSender` are passed into `BookingService`'s constructor. |

The three roles describe **relationships at a given wiring point**, not three fixed categories of classes. `BookingService` is a **consumer** when supplied with the repository and sender; yet when passed onward to `BookingController`, `BookingService` itself becomes a **dependency of the controller**. A single object can play both roles at different positions in the object graph.

The core point of the **DEPENDENCY_INJECTION** module is separating **using dependencies** from **creating and wiring objects**. This can be done entirely in plain Java before considering a DI container.

## 2. Relationship Among Composition Root, Consumer, and Dependency

Suppose an application handles booking confirmation requests. `BookingController` receives the request; `BookingService` executes the business workflow; `BookingRepository` records the confirmation; `NotificationSender` notifies the customer.

```mermaid
flowchart TD
    ROOT["Main.main(): composition root"]
    CONTROLLER["BookingController: consumer of BookingService"]
    SERVICE["BookingService: consumer of two dependencies"]
    REPO["BookingRepository: dependency"]
    SENDER["NotificationSender: dependency"]
    REPO_IMPL["InMemoryBookingRepository"]
    SENDER_IMPL["ConsoleNotificationSender"]

    ROOT -. "creates and wires objects" .-> CONTROLLER
    CONTROLLER -->|"holds reference"| SERVICE
    SERVICE -->|"holds reference"| REPO
    SERVICE -->|"holds reference"| SENDER
    REPO_IMPL -. "implements" .-> REPO
    SENDER_IMPL -. "implements" .-> SENDER
```

Read the diagram along two distinct directions:

- **At initialization time:** code in `Main.main()` decides which concrete implementation classes to use and passes the appropriate references into constructors.
- **At business execution time:** the controller calls the service; the service calls the repository and sender through the references it received. The service does not need to know which code created the repository or sender.

In this example, `BookingRepository` and `NotificationSender` are **interfaces**. Interfaces make swapping implementations easier, but **DI does not require dependencies to be interfaces**: passing a concrete object through a constructor is still injection. Choose an abstraction when it genuinely expresses a useful contract.

## 3. Plain Java Example: Constructor Injection from the Composition Root

The entire example below fits in a single `Main.java` file. It needs no Spring, annotations, class scanning, or DI library.

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

public class Main {
    // Contracts the service needs; the service does not choose implementations itself.
    interface BookingRepository {
        void confirm(String bookingId);
    }

    interface NotificationSender {
        void send(String recipient, String message);
    }

    // Two concrete implementations chosen at the composition root.
    static final class InMemoryBookingRepository implements BookingRepository {
        private final Map<String, Boolean> confirmed = new HashMap<>();

        InMemoryBookingRepository() {
            confirmed.put("B-001", false);
        }

        @Override
        public void confirm(String bookingId) {
            if (!confirmed.containsKey(bookingId)) {
                throw new IllegalArgumentException("Booking not found: " + bookingId);
            }
            confirmed.put(bookingId, true);
            System.out.println("Confirmed booking " + bookingId);
        }
    }

    static final class ConsoleNotificationSender implements NotificationSender {
        @Override
        public void send(String recipient, String message) {
            System.out.println("Send to " + recipient + ": " + message);
        }
    }

    // Consumer: only holds and uses the dependencies passed into it.
    static final class BookingService {
        private final BookingRepository repository;
        private final NotificationSender sender;

        BookingService(BookingRepository repository, NotificationSender sender) {
            this.repository = Objects.requireNonNull(repository, "repository");
            this.sender = Objects.requireNonNull(sender, "sender");
        }

        void confirm(String bookingId, String customerEmail) {
            repository.confirm(bookingId);
            sender.send(customerEmail, "Booking " + bookingId + " has been confirmed.");
        }
    }

    // Controller receives BookingService, just as the service receives its collaborators.
    static final class BookingController {
        private final BookingService bookingService;

        BookingController(BookingService bookingService) {
            this.bookingService = Objects.requireNonNull(bookingService, "bookingService");
        }

        void confirm(String bookingId, String email) {
            bookingService.confirm(bookingId, email);
        }
    }

    public static void main(String[] args) {
        // COMPOSITION ROOT: create objects in dependency-first order.
        BookingRepository repository = new InMemoryBookingRepository();
        NotificationSender sender = new ConsoleNotificationSender();
        BookingService service = new BookingService(repository, sender);
        BookingController controller = new BookingController(service);

        // Once wired, request-handling code simply uses the objects.
        controller.confirm("B-001", "an@example.com");
    }
}
```

Compile and run (with JDK and the file saved as UTF-8):

```bash
javac -encoding UTF-8 Main.java
java Main
```

Sample output:

```text
Confirmed booking B-001
Send to an@example.com: Booking B-001 has been confirmed.
```

### Who Does What on Each Wiring Line?

| Code in `main` | Meaning |
| --- | --- |
| `new InMemoryBookingRepository()` | The composition root selects a repository implementation and instantiates it. |
| `new ConsoleNotificationSender()` | The composition root selects the notification mechanism for the current environment. |
| `new BookingService(repository, sender)` | **Constructor injection:** the service receives two already-created collaborators rather than creating them itself. |
| `new BookingController(service)` | The controller receives the service; the service becomes an injected dependency at this layer. |
| `controller.confirm(...)` | The graph is ready; the business flow begins. |

`bookingId` and `customerEmail` in `confirm(...)` are **per-call data**, not stable dependencies of `BookingService`. In contrast, the repository and sender are collaborators used by the service throughout its lifecycle. Distinguishing these two kinds of parameters prevents turning constructors into receptacles for every piece of business data.

## 4. Responsibility Boundary: Where Should Implementation Classes Be Known?

### The Composition Root Knows How to Create and Connect the Parts

The composition root typically resides at the application entry point, such as `main()` in a command-line program or bootstrap logic in a web service. It can read configuration, select implementations, instantiate objects in dependency order, and hand control over to the request-handling component.

A well-structured composition root has clear responsibilities:

1. **Select implementations:** use a console sender in a learning environment, and an email sender in a production application.
2. **Instantiate and connect:** create required dependencies first, then pass them into consumers.
3. **Manage lifecycle:** decide which objects are shared, which are created on demand, and when to close resources.
4. **Ensure a valid graph:** detect missing dependencies right at object construction instead of waiting for a failure in a rarely triggered business path.

The composition root is allowed to call `new`: this is precisely where instantiation decisions belong. Business classes may still create **temporary values** such as `ArrayList`, DTOs, or `BigDecimal`; what must be separated from them is creating **collaborators that encapsulate behavior and system configuration** like repositories, HTTP clients, and email senders.

In larger systems, configuration code can be split into helper functions or modules. What matters is that wiring decisions have a clear control point at the application boundary; everything does not have to be crammed into one long method.

### The Consumer Knows the Usage Contract, Not How Things Are Built

`BookingService` is responsible for the booking confirmation sequence. It knows what `BookingRepository.confirm` and `NotificationSender.send` can do, without needing to know which database the repository uses, whether the sender uses SMTP or an API, or who instantiated them.

Constructor injection helps ensure:

- **Required dependencies are publicly declared** in the constructor signature.
- **Valid state right after construction:** after `null` checks, the service has all collaborators needed to work.
- **Easy implementation swapping:** change the notification delivery mechanism at the wiring point without modifying the service.
- **Easy isolated testing:** supply fakes/stubs in place of databases and external services.

Avoid having the service select and create collaborators itself:

```java
// Tightly coupled pattern: hard to swap implementations when testing or changing environments.
final class TightlyCoupledBookingService {
    private final Main.NotificationSender sender = new Main.ConsoleNotificationSender();
    // ... business logic depends directly on a concrete class here.
}
```

The snippet above only illustrates the issue: `TightlyCoupledBookingService` has to know the name `ConsoleNotificationSender`. Switching to email requires editing business code. With constructor injection, `BookingService` depends on `NotificationSender`; the wiring code decides the implementation.

### Injected Dependencies May Have Their Own Dependencies

In a real application, an email sender might need an `EmailClient`, timeout settings, and credentials. Those objects are likewise created/wired at the appropriate boundary. `BookingService` should not know the deep instantiation chain underneath. That is the meaning of an **object graph**: the consumer holds references to its direct collaborators, while the composition root provides the path to build the entire graph.

## 5. Testing in Isolation with Plain Java

Because `BookingService` receives its dependencies from outside, we can pass in a fake repository and a call-recording sender to test behavior without running a database or sending real emails.

Add the following non-`public` class after `Main` in the same `Main.java` file from section 3:

```java
class BookingServiceTest {
    static final class FakeRepository implements Main.BookingRepository {
        String lastConfirmedId;

        @Override
        public void confirm(String bookingId) {
            lastConfirmedId = bookingId;
        }
    }

    static final class RecordingSender implements Main.NotificationSender {
        String lastRecipient;
        String lastMessage;

        @Override
        public void send(String recipient, String message) {
            lastRecipient = recipient;
            lastMessage = message;
        }
    }

    public static void main(String[] args) {
        FakeRepository repository = new FakeRepository();
        RecordingSender sender = new RecordingSender();
        Main.BookingService service = new Main.BookingService(repository, sender);

        service.confirm("B-002", "test@example.com");

        if (!"B-002".equals(repository.lastConfirmedId)) {
            throw new AssertionError("Repository was not called correctly");
        }
        if (!"test@example.com".equals(sender.lastRecipient)
                || !sender.lastMessage.contains("B-002")) {
            throw new AssertionError("Notification was not sent correctly");
        }
        System.out.println("PASS: BookingService used injected dependencies correctly");
    }
}
```

Recompile and run `java BookingServiceTest`. If no `AssertionError` occurs, the program prints `PASS: BookingService used injected dependencies correctly`.

This test example proves that **the service uses the supplied dependencies properly and passes the right data**. It does not test database failures, transactions, or whether notifications actually succeed against external systems; those cases belong to other test suites.

## 6. The Composition Root Decides Scope and Lifecycle

DI solves how an object **receives dependencies**. The **scope/lifecycle** problem answers how many times that object is created and how long it lives. In plain Java, developers make these decisions explicitly; there is no automatic scope just because constructor injection is used.

| Usage scope | Common wiring approach | Suitable when | Points to watch |
| --- | --- | --- | --- |
| **Application-wide** (*application/singleton-like*) | Create once at startup, pass the same reference to multiple consumers. | Shareable clients, services with no per-request mutable state. | Needs thread safety if accessed concurrently by multiple requests; close resources on shutdown. |
| **Per request** (*request-scoped*) | Create at the start of a request, pass to components handling that specific request. | State/transactions belonging strictly to a single request. | Do not retain this object inside a singleton after the request ends. |
| **Per creation** (*transient/prototype-like*) | Create a new object whenever wiring a consumer. | Lightweight objects or those needing independent state. | May increase instantiation cost; does not share data by default. |

In the `Main` example, the repository, sender, service, and controller are each created once for that run. `InMemoryBookingRepository` uses `HashMap` for illustration, so it is **not safe for concurrent access**; sharing it across requests should not be treated as valid production configuration without addressing synchronization or replacing it with an appropriate implementation.

If a dependency holds resources like connections or thread pools, the composition root (or the lifecycle manager it sets up) must have a way to release resources at the right time. Avoid closing a shared resource inside one consumer just because that consumer finished using it. For `AutoCloseable` dependencies, `try-with-resources` can be applied at the appropriate owning scope.

Do not push data known only **at request time** into a singleton's constructor. When an object needs to be created fresh from runtime parameters, the composition root can supply a *factory* to the consumer or orchestrator to instantiate that object; business code still does not need to call concrete infrastructure directly.

## 7. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "Having an interface means DI is being used." | An interface alone is not enough. What matters is that the consumer **receives** collaborators from outside rather than creating/choosing them itself. |
| "DI only works with Spring." | Constructor injection using `new` and parameter passing in plain Java is complete DI at the mechanism level. Containers help automate wiring when systems grow complex. |
| "The composition root must not use `new`." | The composition root **is where `new` should be used** to wire the system's collaborators. |
| "Every object must be injected." | Value objects or temporary data do not necessarily need injection; focus on collaborators with behavior, configuration, and distinct lifecycles. |
| "Every method parameter is an injected dependency." | `bookingId` is per-invocation data. `BookingRepository` is a persistent collaborator provided via the constructor. |
| "Using DI means you no longer need to care about scope." | DI does not automatically decide between sharing and creating new instances; the wiring decides lifecycle and associated risks. |
| "A service can fetch any dependency anytime from a global registry." | Calling `ServiceLocator.get(...)` inside a service hides dependencies, hurting readability and testability; constructors make them explicit. |

A sign that calls for revisiting the design is a consumer with a very long constructor or dependencies forming a cycle such as `A -> B -> A`. A DI container cannot fix mixed responsibilities or circular dependencies on its own; split responsibilities or rethink the dependency direction.

## 8. Self-Check Exercises

**Exercise 1 — Identify roles.** In the code from section 3, identify who wires `BookingService`, who receives `BookingService`, and who provides the `NotificationSender` implementation. Explain why the same `BookingService` can be both a consumer and a dependency.

**Exercise 2 — Swap implementations without changing business logic.** Add a nested class `SilentNotificationSender implements NotificationSender` to `Main` whose `send(...)` prints nothing. Change exactly one line in `main()` so `BookingService` uses this implementation. Verify that the `BookingService` class needs no edits.

**Exercise 3 — Lifecycle considerations.** If `Main` were moved to a server handling multiple concurrent requests, what risk comes with sharing `InMemoryBookingRepository`? Propose a safer repository or an appropriate scoping strategy. Distinguish creating a new repository per request from persisting booking data across requests.

### Self-Check Answers

- **Exercise 1:** `Main.main()` wires the service; `BookingController` receives the service; `Main.main()` chooses `ConsoleNotificationSender`. The service receives the repository/sender while also being passed into the controller.
- **Exercise 2:** replace the sender initialization line with `NotificationSender sender = new SilentNotificationSender();`. Coordination and confirmation logic still invoke the same `send` contract.
- **Exercise 3:** `HashMap` can suffer race conditions; a real server should use storage infrastructure with concurrency/transaction control. Creating a new repository per request **does not automatically** preserve data across requests if each repository holds its own separate `HashMap`.

The takeaway to master for subsequent topics is: **the composition root chooses and owns wiring; the consumer merely exposes and uses its requirements; the injected dependency is the collaborator supplied across that boundary**. Grasping these three roles will help you read DI container configurations, design scopes, and write tests in plain Java without confusing object construction with business execution.

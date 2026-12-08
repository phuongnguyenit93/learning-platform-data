# Reducing Coupling and Increasing Cohesion

## 1. Two design criteria answering two different questions

In software design, **coupling** indicates how strongly one component depends on another. **Cohesion** indicates whether the behaviors and data inside a single component work together toward a clear purpose.

The two questions should be asked separately:

- **Coupling:** If how data is stored, notifications are sent, or external systems are called changes, how many places need to be modified? Does the business component have to know implementation details of its collaborators?
- **Cohesion:** If a business rule changes, are the relevant lines of code concentrated in an easily identifiable responsibility? Is one class carrying unrelated reasons to change?

A common goal is **reasonable, minimal unnecessary dependencies** (*loose coupling*) and **highly unified responsibility** (*high cohesion*). These are characteristics of how source code is organized, not a count of classes, interfaces, or constructors.

In the **DEPENDENCY_INJECTION** module, we learn **Dependency Injection (DI)** and **Inversion of Control (IoC)** to separate *using* dependencies from *creating and wiring* objects. DI is a **tool that helps reduce certain forms of coupling**: the business object receives collaborators from outside so it does not have to choose or instantiate implementation classes itself. However, using DI does not automatically guarantee good cohesion; a class with ten responsibilities remains fragmented even if all ten dependencies are injected.

| Criterion | Where to look? | Signs needing improvement | Desired outcome |
| --- | --- | --- | --- |
| **Coupling** | Relationships between components | A service opens DB connections itself; knows the email provider's API; changing one detail requires editing many consumers. | Consumers depend on just-enough contracts; implementation details stay at the wiring boundary. |
| **Cohesion** | Relationships among behaviors inside one component | One service confirms bookings, calculates payroll, exports reports, and administers users. | Each component has a clearly expressible responsibility, with methods serving that responsibility. |

**Dependencies are not inherently bad.** A `BookingService` must collaborate with booking storage if the business requires it. What should be reduced is *coupling to irrelevant details*, *unnecessary relationships*, and *the ripple effect of changes*.

## 2. Identifying common forms of coupling

Not all dependency relationships carry equal risk. When inspecting a service, distinguish:

1. **Coupling to an implementation class:** `BookingService` calls `new JdbcBookingRepository(...)`, deciding the database driver or URL. When changing storage mechanisms, the service must be modified.
2. **Coupling to a specific provider API:** the service builds HTTP headers, tokens, and payloads for a notification service itself. Changing providers leaks into business logic.
3. **Coupling to internal data:** an external component relies directly on another module's table structure or private file format.
4. **Temporal/ordering coupling:** consumers must call `initialize()` before `confirm()`; forgetting a step causes a runtime error. Complete constructors help reduce this implicit coupling, though they do not eliminate all business ordering constraints.
5. **Lifecycle coupling:** a long-lived shared object holds a reference to state that should only exist within a single request. This is a scope constraint, not solved merely by adding an interface.

One sign of tight coupling is when changing an infrastructure decision forces edits to a business class that is not responsible for that decision. Conversely, wiring code at the application startup point (*composition root*) **is allowed to know implementation classes**: that is precisely where collaborators are chosen and connected.

### Why import count or constructor parameter count does not tell the whole story

A service with two dependencies that directly drives JDBC and SMTP details can be more tightly coupled than a service with three dependencies that each represent clear business contracts. A long constructor is a **signal to review**, not definitive proof. You must inspect responsibilities, change relationships, and actual contracts.

## 3. Identifying cohesion by reasons to change

A component has high cohesion when its members together serve **one coherent responsibility**. Responsibility is usually understood through **reasons why code must change**, not the number of methods.

For example, in a booking system:

- `BookingService` orchestrates the *confirm booking use case*: checking business conditions, requesting confirmation update, and emitting an event or requesting an appropriate notification. These coordinated steps can together form one responsibility: handling the use case.
- `BookingRepository` is responsible for providing booking save/retrieval operations for business logic. Table mapping and SQL generation belong in a repository implementation adapter.
- `BookingNotifier` is responsible for sending booking notifications per the application contract. A concrete adapter may use console, email, or an API.
- `MonthlyPayrollReporter` calculates and exports payroll reports; there is no clear reason to place it inside `BookingService` just because it is in the same application.

Do not go to the extreme of splitting **every method into its own class**. If multiple methods uphold the same business invariant or together complete one use case, grouping them inside one component can yield higher cohesion. Conversely, a class with a single method that does too many things does not naturally have high cohesion.

**Useful test question:** "When a booking confirmation rule changes, which class needs to change? When email-sending technology changes, which class needs to change?" If both changes force touching the same class, responsibilities may be mixed.

## 4. Before and after applying DI: a concrete scenario

Consider the following code (illustrative example; `JdbcBookingStore` and `SmtpGateway` are hypothetical infrastructure names, not standard JDK APIs):

```java
class BookingManager {
    private final JdbcBookingStore store =
            new JdbcBookingStore("jdbc:example:bookings");
    private final SmtpGateway smtp =
            new SmtpGateway("smtp.example.com");

    void confirmBooking(String bookingId, String customerEmail) {
        store.markConfirmed(bookingId);
        smtp.send(customerEmail, "Booking confirmed: " + bookingId);
    }

    void exportMonthlyPayrollReport() {
        // Calculate and export employee payroll data.
    }
}
```

There are **two independent problems**:

- **Tight coupling:** `BookingManager` knows the exact storage and email-sending infrastructure. The confirmation flow cannot be tested without confronting infrastructure initialization or deeply altering the code.
- **Low cohesion:** the payroll report method does not serve the booking confirmation responsibility. Changing payroll reporting rules can force editing and re-releasing the booking component.

One improvement step is **separating payroll reporting into its own responsibility** and **having the consumer receive collaborators via its constructor**. Business code still depends on the required behaviors, but does not decide how those behaviors are implemented.

### Relationship graph after adjustment

```mermaid
flowchart TD
    ROOT["Main.main() / Composition root"]
    SVC["BookingService<br/>Confirm booking"]
    REPO["BookingRepository<br/>Storage contract"]
    NOTIFY["BookingNotifier<br/>Notification contract"]
    MEM["InMemoryBookingRepository"]
    CONSOLE["ConsoleBookingNotifier"]
    PAYROLL["PayrollReportService<br/>Payroll reporting responsibility"]

    ROOT -. "Create and pass dependencies" .-> SVC
    ROOT -. "Wire independently when needed" .-> PAYROLL
    SVC -->|"Call contract"| REPO
    SVC -->|"Call contract"| NOTIFY
    MEM -. "implements" .-> REPO
    CONSOLE -. "implements" .-> NOTIFY
```

The diagram distinguishes two important directions: **the consumer calls contracts** at runtime, while **the composition root creates and connects implementations** at startup. This allows swapping adapters without reworking the business flow.

## 5. Complete plain Java example

Save the following code to `Main.java`. No framework, annotations, or DI container required.

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

public class Main {
    // Two small contracts describing only what BookingService needs.
    interface BookingRepository {
        void markConfirmed(String bookingId);
    }

    interface BookingNotifier {
        void confirmed(String bookingId, String customerEmail);
    }

    // Cohesion: handles one booking-confirmation use case.
    // Coupling: uses contracts; unaware of implementation classes.
    static final class BookingService {
        private final BookingRepository repository;
        private final BookingNotifier notifier;

        BookingService(BookingRepository repository, BookingNotifier notifier) {
            this.repository = Objects.requireNonNull(repository, "repository");
            this.notifier = Objects.requireNonNull(notifier, "notifier");
        }

        void confirm(String bookingId, String customerEmail) {
            if (bookingId == null || bookingId.isBlank()) {
                throw new IllegalArgumentException("Booking ID must not be blank");
            }
            if (customerEmail == null || customerEmail.isBlank()) {
                throw new IllegalArgumentException("Email must not be blank");
            }

            repository.markConfirmed(bookingId);
            notifier.confirmed(bookingId, customerEmail);
        }
    }

    // Infrastructure adapter responsible for storing booking status.
    static final class InMemoryBookingRepository implements BookingRepository {
        private final Map<String, Boolean> confirmed = new HashMap<>();

        InMemoryBookingRepository() {
            confirmed.put("B-101", false);
        }

        @Override
        public void markConfirmed(String bookingId) {
            if (!confirmed.containsKey(bookingId)) {
                throw new IllegalArgumentException(
                        "Booking does not exist: " + bookingId);
            }
            confirmed.put(bookingId, true);
        }

        boolean isConfirmed(String bookingId) {
            return Boolean.TRUE.equals(confirmed.get(bookingId));
        }
    }

    // Infrastructure adapter responsible for outputting notifications.
    static final class ConsoleBookingNotifier implements BookingNotifier {
        @Override
        public void confirmed(String bookingId, String customerEmail) {
            System.out.println(
                    "Notice to " + customerEmail + ": " + bookingId
                    + " has been confirmed.");
        }
    }

    public static void main(String[] args) {
        // Composition root: knows implementations and manages wiring.
        InMemoryBookingRepository repository =
                new InMemoryBookingRepository();
        BookingNotifier notifier = new ConsoleBookingNotifier();
        BookingService bookingService = new BookingService(repository, notifier);

        bookingService.confirm("B-101", "khach@example.com");

        System.out.println("Confirmation saved: "
                + repository.isConfirmed("B-101"));
    }
}
```

Compile and run with JDK 11 or later (the example uses `String.isBlank()`):

```bash
javac -encoding UTF-8 Main.java
java Main
```

Expected output:

```text
Notice to khach@example.com: B-101 has been confirmed.
Confirmation saved: true
```

**Responsibility boundaries in the code:**

| Component | What it knows | What it does not need to know |
| --- | --- | --- |
| `BookingService` | Confirmation flow, input data rules, repository and notifier contracts. | `HashMap`, console, SMTP address, how to open DB connections. |
| `InMemoryBookingRepository` | How to store confirmation state in memory. | Who receives notifications, how notification content is formatted. |
| `ConsoleBookingNotifier` | How to output notifications in the example. | Rules for storing confirmation status. |
| `Main.main()` | Which concrete implementations are instantiated and passed where. | Details of confirmation rules inside the service. |

Here `BookingService` is still **coupled** to two interfaces. That is intentional coupling because the service needs those two capabilities. What has been reduced is direct coupling to technology and instantiation decisions.

### Swapping implementations without modifying the consumer

To send notifications to a queue, we can write a new adapter:

```java
// Illustrative implementation snippet; QueueClient is a hypothetical contract.
final class QueueBookingNotifier implements Main.BookingNotifier {
    private final QueueClient queue;

    QueueBookingNotifier(QueueClient queue) {
        this.queue = queue;
    }

    @Override
    public void confirmed(String bookingId, String email) {
        queue.publish("booking.confirmed", bookingId + "|" + email);
    }
}
```

The composition root will create `QueueClient` and `QueueBookingNotifier` and pass them into `BookingService`. This snippet is not part of the standalone runnable example above because `QueueClient` is not in the JDK; its purpose is to show **where changes occur**. `BookingService` code does not need to depend on the queue API.

Note that "not modifying the consumer" only holds if the **business contract still fits**. If new requirements fundamentally alter the meaning of confirmation, the service itself may have to change; DI cannot eliminate genuine business changes.

## 6. Verifying with fakes: testing behavior, not internal wiring

Thanks to constructor injection, the service can be tested with call-recording collaborators. Add the following class to the end of `Main.java` in section 5 (do not mark it `public`):

```java
class BookingServiceTest {
    static final class RecordingRepository implements Main.BookingRepository {
        String confirmedId;

        @Override
        public void markConfirmed(String bookingId) {
            confirmedId = bookingId;
        }
    }

    static final class RecordingNotifier implements Main.BookingNotifier {
        String id;
        String email;
        int timesCalled;

        @Override
        public void confirmed(String bookingId, String customerEmail) {
            id = bookingId;
            email = customerEmail;
            timesCalled++;
        }
    }

    public static void main(String[] args) {
        RecordingRepository repo = new RecordingRepository();
        RecordingNotifier notifier = new RecordingNotifier();
        Main.BookingService service = new Main.BookingService(repo, notifier);

        service.confirm("B-202", "test@example.com");

        if (!"B-202".equals(repo.confirmedId)) {
            throw new AssertionError("Repository did not receive correct ID");
        }
        if (!"B-202".equals(notifier.id)
                || !"test@example.com".equals(notifier.email)
                || notifier.timesCalled != 1) {
            throw new AssertionError("Notifier did not receive correct data");
        }

        System.out.println("PASS: BookingService coordinated correctly");
    }
}
```

Run:

```bash
javac -encoding UTF-8 Main.java
java BookingServiceTest
```

Expected output:

```text
PASS: BookingService coordinated correctly
```

This check proves `BookingService` uses the supplied dependencies properly and coordinates them in the success case. It does not verify database transactions, email delivery time, or the scenario where the repository succeeds while the notifier fails. In real applications, reliability between persisting state and publishing notifications may require a **transactional outbox**, a queue, or a retry mechanism; that is a separate architectural problem, not automatically solved by DI.

**Low coupling aids testing:** we can swap real adapters for fakes at the test's composition root. **High cohesion aids testing:** test cases are described close to a specific responsibility, requiring less setup of unrelated features' state.

## 7. DI, IoC, and related design principles

DI is closely related to several design principles, yet these terms should not be treated as synonymous.

| Principle / technique | Connection to coupling and cohesion | Key distinction |
| --- | --- | --- |
| **Inversion of Control (IoC)** | The consumer does not control choosing/creating all collaborators; the application provides them from outside. | IoC is a broad idea; DI is one realization. |
| **Dependency Injection (DI)** | Constructor injection makes required dependencies explicit and enables swapping supplied objects. | Injection does not automatically guarantee a sound interface or a class with few responsibilities. |
| **Single Responsibility Principle (SRP)** | Encourages a module to have a single coherent reason to change, generally improving cohesion. | "Single responsibility" does not mean "single method." |
| **Dependency Inversion Principle (DIP)** | High-level policies should not depend directly on low-level details; both can depend on appropriate abstractions. | DIP is a principle about **source-code dependency direction**; DI is a runtime technique for supplying objects. They can be used separately. |
| **Interface Segregation Principle (ISP)** | Consumers only need to know the operations they actually use, reducing dependence on superfluous APIs. | Creating lots of single-method interfaces is not automatically good; abstractions must be meaningful. |
| **Open/Closed Principle (OCP)** | New adapters can be added without modifying stable business logic if contracts remain unchanged. | Does not mean no change ever requires touching existing code. |

### Dependency direction matters more than where interfaces live

In the example, the service depends on `BookingRepository` and `BookingNotifier`. To reduce architectural coupling, these contracts should express **application needs** (such as `markConfirmed`), rather than exposing operations specific to one technology like `executeSqlUpdate` or `sendSmtpPacket`.

If an interface merely copies a provider's API verbatim, the service remains conceptually coupled to that provider even without calling a concrete class. That is why **abstracting at the right boundary** matters more than adding the `interface` keyword.

### Cohesion and coupling support each other but do not replace each other

These two axes can vary independently:

- A `BookingService` focused solely on the confirmation use case yet calling JDBC directly can have **relatively high cohesion and tight coupling**.
- A `UniversalManager` injected with ten independent interfaces for booking, accounting, reporting, and login may have **no direct concrete-class dependencies, yet low cohesion**.
- A service focused on bookings, using just-enough repository and notifier contracts, has a good chance of achieving **both high cohesion and reasonable coupling**.

You cannot look at a snippet with constructor injection and conclude both criteria are already optimized.

## 8. When reducing coupling too far backfires

Reducing coupling is a goal with trade-offs. Certain practices that seem to increase flexibility end up making code harder to follow:

**Creating an interface for every class.** Interfaces are useful where there is a substitution boundary, a clear role, testing needs, or where policy must be independent of details. A simple immutable value object typically does not need `IAddress` and `AddressImpl`. Meaningless abstraction adds files and navigation steps without enabling independent change.

**Splitting one use case into too many tiny services.** If each step is used only once, holds minimal meaning, and continually passes data across many layers, over-splitting can increase coupling between components. Choose boundaries by responsibility and reasons to change.

**Using a service locator or global registry.** Consumers call `GlobalContainer.get(BookingRepository.class)` to look up objects themselves. This style hides dependencies from constructors; readers and test authors must know hidden registrations. Constructor injection explicitly states prerequisites for an object to function.

**Moving all business decisions into the composition root.** The composition root should choose wiring and lifecycles. It should not contain pricing rules, confirmation conditions, or per-request business logic. Otherwise, the startup point's cohesion degrades.

**Sharing request-stateful dependencies.** A singleton service holding mutable per-customer state introduces coupling across requests and can lead to race conditions. In concurrent programs, `HashMap` in the example is for illustration only; consider thread-safe storage, a real database, or an appropriate scope. DI does not choose scopes for the developer during manual wiring.

**Hiding everything behind abstractions regardless of cost.** There is no need to add a factory, adapter, and interface just to avoid writing `new StringBuilder()` once. Values, local data structures, and simple computations are not naturally dependencies needing injection.

## 9. How to evaluate whether a design is improving or getting more complex

Evaluate changes using concrete scenarios rather than mechanical rules:

| Change scenario | What does a good design show? | If multiple layers must be edited, reconsider |
| --- | --- | --- |
| Switch console notifier to email API | Swap adapter and wiring code; service keeps old contract. | Service knows sending APIs or provider payloads. |
| Switch `HashMap` to a database | Swap repository adapter and config, without changing confirmation flow. | Consumer directly manipulates storage structures. |
| Change eligibility conditions to confirm a booking | Edit business logic in the place responsible for those conditions. | Rules are scattered across controller, repository, and notifier. |
| Change payroll calculation policy | Only affects the payroll calculation component. | Booking class holds unrelated responsibilities. |
| Add a test for `BookingService` | Stand up fakes for needed contracts and invoke one use case. | Must boot all infrastructure or register hidden service locators. |

### Step-by-step refactoring process

1. **Find reasons to change.** List the main tasks of the current class; group closely related tasks belonging to the same use case or invariant. Do not split purely based on line count.
2. **Identify collaborators outside the boundary.** Distinguish repositories, external service clients, and configuration from per-call input data like `bookingId`.
3. **Create contracts tailored to the consumer's needs.** Favor business-meaningful names and operations; avoid passing through giant interfaces just because they already exist.
4. **Apply constructor injection.** The consumer accepts required dependencies from the constructor, validates valid state, and does not create adapters internally.
5. **Move implementation decisions to the composition root.** In `main()` or bootstrap, choose implementations, instantiate objects, pass them in, and arrange lifecycles.
6. **Verify through change scenarios and tests.** Substitute fakes for adapters to test a use case. Try swapping an infrastructure implementation: does the number of business classes requiring edits decrease? Also check whether class responsibilities are clearer.

## 10. Exercises

**Exercise 1 — Classify issues.** Given `PaymentManager` which validates payments, sends emails, exports access statistics, and creates `HttpPaymentGateway` itself. Point out what represents coupling to implementation details and what represents low cohesion. Must sending a payment completion notice necessarily be separated from the payment workflow? Explain in terms of use-case scope.

**Exercise 2 — Step-by-step refactoring.** Starting from `BookingManager` in section 4, build a `BookingService` that accepts `BookingRepository` and `BookingNotifier` via constructor. Let wiring code choose implementations. Move payroll reporting into a separate component. Try swapping the notifier without editing the service.

**Exercise 3 — Testing for change.** Modify the fake notifier in section 6 to throw `IllegalStateException`. Observe the call order of repository and notifier; if the repository already saved before the error, what state is the system in? Propose a realistic error-handling strategy, distinguishing this decision from the decoupling benefit of DI.

**Exercise 4 — Choosing scope.** If multiple requests share one `BookingService`, is the service thread-safe? What happens with `InMemoryBookingRepository` in the example? Distinguish state risk inside the service from state inside injected dependencies.

### Self-check hints

- **Exercise 1:** self-creating `HttpPaymentGateway` causes technology coupling; access statistics is a candidate for a separate responsibility. Sending notifications can remain a step within the payment use case, while the concrete sending mechanics should be handled by an adapter. Handling failures between steps requires a separate design.
- **Exercise 2:** the service knows only two contracts; the composition root decides concrete objects; payroll reporting is no longer inside the booking class.
- **Exercise 3:** if the update already succeeded while sending the notification failed, there is a risk the booking is confirmed yet the customer was not notified. Consider an outbox, retries with idempotency, or an event-driven architecture depending on requirements; injection only makes swapping and testing adapters easier.
- **Exercise 4:** the sample `BookingService` holds only `final` references and no per-request mutable state, yet **end-to-end** safety also depends on the repository, notifier, and how they are implemented. `HashMap` is unsafe under concurrent modification by multiple threads; a singleton service does not make its dependencies automatically safe.

When reading or designing a DI system, evaluate both **relationships between components** and **responsibilities inside each component**. *Reducing coupling* helps changes in technology, configuration, and testing stay isolated from business logic; *increasing cohesion* makes each component easier to understand with clear reasons to change. Constructor injection and the composition root establish a boundary for wiring; decisions about scope, lifecycle, and responsibility separation still need to be designed intentionally before introducing a DI container.

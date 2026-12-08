# Declaring All Required Dependencies for an Object to Operate Validly

## 1. Why Should a Constructor Express the Conditions for an Object to Be Ready to Operate?

In **Dependency Injection (DI)**, an object receives its required collaborators from the outside instead of creating them itself. When using **constructor injection**, the constructor signature becomes an important part of the **initialization contract**: readers can tell what the object needs before it is used.

Consider a booking confirmation service. To do its job, it needs a place to persist booking state, a channel to send confirmations, and a source of time. If any of these components are missing in this design, the service cannot fulfill its declared responsibility in full. Therefore, those dependencies should be declared as **required constructor parameters**.

```java
BookingService(
        BookingRepository repository,
        BookingNotifier notifier,
        Clock clock)
```

What this signature means:

- Anyone who wants to create `BookingService` must **explicitly provide all three dependencies**.
- The service does not need to know whether the repository uses memory or a database, whether the notifier sends via console or email, or where the clock gets its time from.
- Parameter validity can be checked **right at the construction boundary**, instead of waiting until the first business call.
- Collaborators can be stored in `private final` fields so that references cannot be changed after creation.

This topic belongs to the **Constructor Design** chapter of the **DEPENDENCY_INJECTION** module. It concretizes the learning goal for **DI and Inversion of Control (IoC)**: separating **using** dependencies from **creating and wiring** objects in plain Java before extending to a DI container.

> **Practical principle:** If an object cannot perform its responsibility properly without a collaborator, that collaborator should appear in the initialization contract and be checked upon construction.

This is a design guideline, not a rule that *every* value must go through the constructor. You need to distinguish long-lived dependencies, configuration, and per-call data.

## 2. What Does "Operate Validly" Mean?

An object is **validly initialized with respect to dependencies** when its own prerequisites are established: required references exist, initialization configuration is valid, and internal invariants that the constructor is responsible for are guaranteed.

An initialization invariant of `BookingService` might be:

```text
repository != null
notifier   != null
clock      != null
```

However, this **does not prove** that the database is up, that emails are guaranteed to succeed, or that transactions will not fail. A constructor only verifies what it can reasonably check at object creation time. Network state, database health, and runtime business conditions must be handled by appropriate mechanisms in other layers.

### Distinguishing Three Kinds of Inputs

| Kind | Examples | Where should it be declared? | Reason |
| --- | --- | --- | --- |
| **Required dependencies** | `BookingRepository`, `BookingNotifier`, `Clock` | Constructor | Used throughout the service's responsibility; without them, the service cannot fulfill its contract. |
| **Required initialization configuration** | Maximum retry count, constrained timeout threshold | Constructor or configuration object passed into constructor | Must be valid as soon as the object is created; values should be range-checked. |
| **Per-call data** | `bookingId`, `customerEmail` | Method parameters of `confirm(...)` | Each invocation processes different data; should not be kept as service-wide state. |

Dependencies **do not have to be interfaces**. `Clock` is an abstract JDK class and can still be passed into a constructor. An appropriate concrete class can also be injected. An interface is useful when it expresses a stable contract and enables swapping implementations, not as a prerequisite to call something DI.

## 3. Common Mistakes When Hiding Required Dependencies

### 3.1. Empty Constructor Plus Setters: Creating an Unready State

```java
class FragileBookingService {
    private BookingRepository repository; // Not yet initialized.
    private BookingNotifier notifier;

    void setRepository(BookingRepository repository) {
        this.repository = repository;
    }

    void setNotifier(BookingNotifier notifier) {
        this.notifier = notifier;
    }

    void confirm(String bookingId, String email) {
        repository.saveConfirmation(bookingId); // Possible NullPointerException.
        notifier.sendConfirmation(bookingId, email);
    }
}
```

This is an **anti-pattern illustration**, not standalone runnable code; the interfaces appear in the complete example in section 5. The object can be created and passed across multiple layers while forgetting to call a setter, only to fail during some later operation. Setter injection still has a place for **optional capabilities** or environments with specific constraints, but should not be used casually for dependencies that the object strictly requires.

### 3.2. Creating Dependencies Inside the Consumer

```java
class HardwiredBookingService {
    // Example implementation name; not a standard library class.
    private final BookingRepository repository =
            new JdbcBookingRepository();
}
```

The service cannot select an implementation when writing tests or configuring environments without modifying code. This increases **coupling to details**. The decision of instantiating the repository should be moved to the **composition root**.

### 3.3. Looking Up Dependencies Implicitly via a Global Registry

```java
// Pseudocode illustrating the service locator idea:
var repository = GlobalServices.get(BookingRepository.class);
```

Even without directly calling `new`, the service still has a dependency, yet the constructor signature does not reveal it. Tests may fail because `GlobalServices` has not been registered, and dependency relationships become harder to see. If the repository is required, express it in the constructor.

### 3.4. Allowing `null` and Silently Skipping Work

```java
if (notifier != null) {
    notifier.sendConfirmation(bookingId, email);
}
```

If sending a confirmation is a **required part of the service's contract**, this snippet can make the program report completion even though a mandatory feature did not run. That is a way of hiding wiring errors. If notification is truly optional, design an explicit policy rather than relying on an ambiguous `null`.

## 4. Constructor Contract: State Clearly, Check Early, Keep Stable

A constructor for required dependencies typically does three things:

1. **Declare completely** the required collaborators as parameters.
2. **Reject invalid state** with explicit checks and meaningful error messages.
3. **Store stable references** in `private final` fields if there is no need to change them after initialization.

Core example:

```java
import java.time.Clock;
import java.util.Objects;

final class BookingService {
    private final BookingRepository repository;
    private final BookingNotifier notifier;
    private final Clock clock;

    BookingService(BookingRepository repository,
                   BookingNotifier notifier,
                   Clock clock) {
        this.repository = Objects.requireNonNull(repository, "repository");
        this.notifier = Objects.requireNonNull(notifier, "notifier");
        this.clock = Objects.requireNonNull(clock, "clock");
    }

    // Business methods use the three ready fields.
}
```

Here `Objects.requireNonNull` throws a `NullPointerException` **immediately when calling the constructor** if a required dependency is `null`. The parameter name in the message helps identify where wiring is missing. For invalid configuration values (for example, a negative timeout), you can throw `IllegalArgumentException`; for invalid business inputs at the time `confirm` is called, validate in that method.

**What does `final` do?** A `final` field prevents reassigning the reference from inside the class after initialization. It **does not** make the dependency object itself immutable or safe for concurrent access across multiple threads. A repository backed by a mutable `HashMap` still needs an appropriate concurrency policy.

**Should the constructor open a database or send a test email?** Usually no. A constructor should be easy to understand, avoid heavy side effects, avoid network dependencies unless truly necessary, and avoid leaking `this` to threads or callbacks before construction finishes. Connection health checks and system error handling can live in startup routines and proper lifecycle management.

## 5. Self-Contained Plain Java Example

This example has all classes needed to compile in a **single `Main.java` file**, using Java 11 or later. `BookingService` requires three dependencies. `Main.main()` is the **composition root**, selecting implementations and passing them into the constructor.

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

public class Main {
    interface BookingRepository {
        void saveConfirmation(String bookingId, Instant confirmedAt);
    }

    interface BookingNotifier {
        void sendConfirmation(String bookingId, String customerEmail);
    }

    // CONSUMER: always has all dependencies after successful construction.
    static final class BookingService {
        private final BookingRepository repository;
        private final BookingNotifier notifier;
        private final Clock clock;

        BookingService(BookingRepository repository,
                       BookingNotifier notifier,
                       Clock clock) {
            this.repository = Objects.requireNonNull(repository, "repository");
            this.notifier = Objects.requireNonNull(notifier, "notifier");
            this.clock = Objects.requireNonNull(clock, "clock");
        }

        void confirm(String bookingId, String customerEmail) {
            // Per-call data is validated at the call site.
            if (bookingId == null || bookingId.isBlank()) {
                throw new IllegalArgumentException("bookingId must not be blank");
            }
            if (customerEmail == null || customerEmail.isBlank()) {
                throw new IllegalArgumentException("customerEmail must not be blank");
            }

            Instant confirmedAt = clock.instant();
            repository.saveConfirmation(bookingId, confirmedAt);
            notifier.sendConfirmation(bookingId, customerEmail);
        }
    }

    static final class InMemoryBookingRepository implements BookingRepository {
        private final Map<String, Instant> confirmations = new HashMap<>();

        @Override
        public void saveConfirmation(String bookingId, Instant confirmedAt) {
            confirmations.put(bookingId, confirmedAt);
        }

        Instant confirmedAt(String bookingId) {
            return confirmations.get(bookingId);
        }
    }

    static final class ConsoleBookingNotifier implements BookingNotifier {
        @Override
        public void sendConfirmation(String bookingId, String customerEmail) {
            System.out.println(
                    "Confirmation sent for " + bookingId + " to " + customerEmail);
        }
    }

    public static void main(String[] args) {
        // COMPOSITION ROOT: instantiate collaborators before the consumer.
        InMemoryBookingRepository repository =
                new InMemoryBookingRepository();
        BookingNotifier notifier = new ConsoleBookingNotifier();
        Clock clock = Clock.fixed(
                Instant.parse("2026-01-02T10:15:30Z"), ZoneOffset.UTC);

        BookingService service =
                new BookingService(repository, notifier, clock);

        service.confirm("B-101", "customer@example.com");

        System.out.println(
                "Saved confirmation time: " + repository.confirmedAt("B-101"));
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 Main.java
java Main
```

Sample output:

```text
Confirmation sent for B-101 to customer@example.com
Saved confirmation time: 2026-01-02T10:15:30Z
```

In this lesson, `Clock.fixed(...)` is solely to produce predictable output. In a real application, the composition root can supply `Clock.systemUTC()`; `BookingService` **does not need to change**, because the service only depends on the `Clock` contract. This is also an example of **testability enabled by injection**.

### Why Are All Three Dependencies Required?

| Dependency | Responsibility in `BookingService` | If missing |
| --- | --- | --- |
| `BookingRepository` | Persists the confirmation along with the timestamp | No place to record the outcome. |
| `BookingNotifier` | Sends confirmation notification to the customer under the current design | Fails to complete the committed workflow. |
| `Clock` | Supplies the confirmation timestamp | Cannot determine the time without implicitly picking a time source. |

If the product decides that sending notifications is only **optional**, the service contract must be **intentionally redesigned**. Simply removing `notifier` from the constructor while keeping a method that calls it will reintroduce an invalid state.

### Wiring Flow Diagram

```mermaid
flowchart TD
    ROOT["Main.main() / Composition root"]
    REPO["InMemoryBookingRepository"]
    NOTIFIER["ConsoleBookingNotifier"]
    CLOCK["Clock.fixed(...)"]
    SERVICE["BookingService<br/>3 required dependencies"]
    REQUEST["confirm(bookingId, email)"]
    ROOT -->|"new"| REPO
    ROOT -->|"new"| NOTIFIER
    ROOT -->|"create"| CLOCK
    REPO -->|"inject"| SERVICE
    NOTIFIER -->|"inject"| SERVICE
    CLOCK -->|"inject"| SERVICE
    ROOT -->|"orchestrate"| REQUEST
    REQUEST -->|"invoke on"| SERVICE
```

The composition root knows who creates the objects; the consumer only knows the capabilities it needs. This is the separation of responsibilities that DI/IoC aims for.

## 6. Testing Initialization Conditions and Behavior in Plain Java

Declaring dependencies through the constructor provides **two distinct levels of testing**:

- **Initialization invariant tests:** a `null` required dependency must be rejected immediately when creating the service.
- **Behavioral tests:** with fakes passed in, the service uses the repository, notifier, and clock properly.

Append the following **at the end of `Main.java`** from section 5, outside class `Main`, without adding the `public` keyword:

```java
class BookingServiceTest {
    static final class RecordingRepository implements Main.BookingRepository {
        String id;
        java.time.Instant when;

        @Override
        public void saveConfirmation(String bookingId, java.time.Instant confirmedAt) {
            id = bookingId;
            when = confirmedAt;
        }
    }

    static final class RecordingNotifier implements Main.BookingNotifier {
        String id;
        String email;
        int calls;

        @Override
        public void sendConfirmation(String bookingId, String customerEmail) {
            id = bookingId;
            email = customerEmail;
            calls++;
        }
    }

    public static void main(String[] args) {
        RecordingRepository repo = new RecordingRepository();
        RecordingNotifier notifier = new RecordingNotifier();
        java.time.Instant instant =
                java.time.Instant.parse("2026-05-06T07:08:09Z");
        java.time.Clock clock = java.time.Clock.fixed(
                instant, java.time.ZoneOffset.UTC);

        Main.BookingService service = new Main.BookingService(
                repo, notifier, clock);
        service.confirm("B-202", "test@example.com");

        if (!"B-202".equals(repo.id) || !instant.equals(repo.when)) {
            throw new AssertionError("Repository did not receive expected data");
        }
        if (!"B-202".equals(notifier.id)
                || !"test@example.com".equals(notifier.email)
                || notifier.calls != 1) {
            throw new AssertionError("Notifier did not receive expected data");
        }

        boolean nullRejected = false;
        try {
            new Main.BookingService(null, notifier, clock);
        } catch (NullPointerException expected) {
            nullRejected = true;
        }
        if (!nullRejected) {
            throw new AssertionError("Constructor must reject null repository");
        }

        System.out.println("PASS: required dependencies and behavior verified");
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
PASS: required dependencies and behavior verified
```

You can expand the test to verify that `notifier == null` and `clock == null` are also rejected, or call `confirm("", ...)` to check *per-call* data. Those tests differ in **when the check runs** and **scope of responsibility**.

Here we do not need to start a database, server, or DI container to test `BookingService`. The test code itself acts as a **composition root for testing**, supplying suitable fakes in place of real adapters.

## 7. Configuration Parameters, Optional Dependencies, and Design Exceptions

### 7.1. Configuration Affecting Invariants Must Also Be Checked

A notification worker might need a maximum retry count. Unlike `BookingRepository`, `maxRetries` is a **configuration value**, yet if it governs behavior across the object's lifetime, it is still appropriate for the constructor to accept and validate it:

```java
final class RetryPolicy {
    private final int maxRetries;

    RetryPolicy(int maxRetries) {
        if (maxRetries < 0 || maxRetries > 10) {
            throw new IllegalArgumentException(
                    "maxRetries must be in range 0..10");
        }
        this.maxRetries = maxRetries;
    }

    int maxRetries() {
        return maxRetries;
    }
}
```

This example can be used as a **configuration value object** to pass into any consumer that needs it. There is no need to create an interface just for `RetryPolicy` if there is no reasonable alternative contract.

### 7.2. What If a Dependency Is Truly Optional?

First, describe its semantics clearly:

- If the service **must** notify, `BookingNotifier` is a required parameter and `null` is rejected.
- If the service can operate in a **no-notification** mode, the composition root can supply a `NoOpBookingNotifier` implementation that fulfills the contract intentionally. Then `BookingService` still always has a notifier, while not notifying is the chosen configuration.
- If the two modes entail significantly different business logic, consider **two separate orchestrations** or an explicit policy instead of using `null` to represent multiple meanings.

Simple no-op example (place as a nested class inside `Main` from section 5 if you want to compile in the same file):

```java
static final class NoOpBookingNotifier implements BookingNotifier {
    @Override
    public void sendConfirmation(String bookingId, String customerEmail) {
        // Intentionally configured not to send notifications.
    }
}
```

**A no-op is not a default fix for hiding missing configuration.** If the system strictly requires sending confirmations, wiring `NoOpBookingNotifier` breaks the requirement. Only use it when "do nothing" is a valid, deliberate behavior.

### 7.3. Overly Long Constructors: A Signal to Inspect Responsibilities

A constructor with very many dependencies may indicate that a class is taking on too much work. Check:

1. Does every dependency serve the **same responsibility**?
2. Can related configuration parameters be grouped into a **configuration object with clear invariants**?
3. Are there independent groups of work that should be extracted into separate collaborators or coordinators?
4. Is there a dependency used only in one method that does not belong to the class's responsibility?

Do not default to replacing a long constructor with a `ServiceLocator` or `Map<String, Object>` just to hide the dependency list. That makes the contract harder to read and shifts errors from compile/construction time to runtime.

### 7.4. Avoid Heavy Work in Constructors

A constructor should establish invariants and receive references. Calling remote APIs, registering listeners, starting threads, or reading global configuration inside a constructor can make failures hard to recover from and tests hard to control. When resources require initialization or closing, the composition root can establish an explicit lifecycle; `AutoCloseable` and `try-with-resources` are useful for resources with well-defined ownership.

## 8. Scope and Lifecycle: A Complete Constructor Does Not Solve Everything

A valid constructor ensures **the consumer receives all required dependencies**. It does not itself decide how long those dependencies are shared. In plain Java, the composition root must decide the lifecycle:

| Provisioning style | Example | Risks to watch |
| --- | --- | --- |
| **Single shared object** | One `BookingService` created at application startup | Every shared dependency must be suitable for concurrent use; `final` does not make adapters thread-safe automatically. |
| **New object per request** | Creating a consumer per request | Avoid leaking state from another request or losing data that needs long-lived storage. |
| **Resource with its own lifecycle** | A repository adapter holding a connection pool | There must be a place managing opening/closing the resource; the consumer should not close a shared resource after each call. |

The `InMemoryBookingRepository` example uses a `HashMap`, which is not safe for unsynchronized concurrent updates. If converting the example into a multi-threaded application, you need to design appropriate storage, synchronization, or scoping mechanisms. Injecting `BookingRepository` does not solve that risk by itself.

When extending to a **DI container**, the container typically helps describe/wire dependencies and manage scopes and lifecycles. But the design decisions of **what is required**, **what is request data**, and **which contracts must exist** remain the developer's responsibility.

## 9. Constructor Design Checklist

| Question | If the answer is "no" |
| --- | --- |
| Can you look at the constructor signature and tell the required collaborators? | Add dependency parameters currently hidden in `new`, setters, or a locator. |
| Are all required parameters checked for proper constraints upon creation? | Add `requireNonNull` or validate configuration values properly. |
| Can the consumer perform its primary responsibility right after successful construction? | Review hidden configuration steps, setter call ordering, or global registration. |
| Does every parameter have a clear role: dependency, configuration, or per-call data? | Move per-request data out of long-lived service state. |
| Does the constructor focus on establishing invariants and avoid heavy side effects? | Move connections, startup tasks, or infrastructure checks into an appropriate lifecycle phase. |
| Can fakes be passed into the constructor for isolated testing? | Move implementation instantiation decisions out to the composition root. |
| Do dependency scopes match how the consumer is shared? | Review concurrent state, ownership, and when resources are closed. |

## 10. Practice Exercises and Self-Check Hints

**Exercise 1 — Spot hidden dependencies.** An `InvoiceService` has an empty constructor, instantiates `EmailClient` inside `sendInvoice()`, and fetches `InvoiceRepository` from a global registry inside `save()`. Write a new constructor signature and state which objects should be created at the composition root.

**Exercise 2 — Choose the right validation point.** Group the following inputs into *constructor* vs. *method parameters*: `PaymentGateway`, `Clock`, `orderId`, `customerEmail`, and a `retryLimit` shared across all invocations. Explain how to handle `null` or invalid values.

**Exercise 3 — Write constructor tests yourself.** Extend `BookingServiceTest` to ensure the constructor rejects both `notifier == null` and `clock == null`, while accepting valid fakes. Verify that an empty `bookingId` input is rejected in `confirm(...)`.

**Exercise 4 — Discuss scope.** A singleton `BookingService` is injected with a repository holding a `HashMap` and a notifier with an internal counter. If multiple requests call it concurrently, is using `final` in the constructor enough to guarantee safety? Propose how to manage scope or safe adapters.

### Hints

- **Exercise 1:** `InvoiceService(InvoiceRepository repository, EmailClient emailClient)` or an appropriate invoice-sending contract; the composition root creates the repository and email adapter and supplies them to the service. Avoid depending directly on infrastructure classes when a useful abstraction exists.
- **Exercise 2:** The constructor receives `PaymentGateway`, `Clock`, and `retryLimit` (range-checked); `orderId` and `customerEmail` are per-call inputs (validated at call time). `null` is invalid for required dependencies; configuration parameters must satisfy established invariants.
- **Exercise 3:** Pass each dependency as `null` individually and verify the exception is thrown immediately at `new BookingService(...)`; invalid business inputs should fail in `confirm(...)`.
- **Exercise 4:** `final` only keeps references stable; it does not make a `HashMap` or counter thread-safe. You need concurrency control, appropriate object creation scope, or infrastructure with proper synchronization.

The key takeaway is: **a constructor should publicly declare and establish all dependencies needed for the object to fulfill its contract**, while the composition root is responsible for supplying them. This design makes initialization state explicit, catches wiring errors early, and allows substituting fakes in tests; managing scope, lifecycle, and infrastructure failures still requires separate consideration.

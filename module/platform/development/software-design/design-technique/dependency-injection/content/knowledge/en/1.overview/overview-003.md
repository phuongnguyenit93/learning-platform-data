# Why Creating Every Dependency Inside a Class Makes Changes and Testing Harder

In a Java application, a class often relies on other objects to complete its work: accessing a database, calling an HTTP API, sending emails, reading the system clock, or writing logs. The objects used by that class to fulfill its responsibilities are called **dependencies**.

Problems arise when a class both executes business logic and decides **which dependency to create, with what configuration, and at what time**. When that happens, an infrastructure change can force edits to business code; even a simple business logic test may require a real database or network.

This is a key motivation behind **Dependency Injection (DI)** and **Inversion of Control (IoC)**: separating *using* dependencies from *creating and wiring* objects. We will look at the concrete problem first, then improve it using plain Java and constructor injection, without needing a DI container yet.

## 1. Scenario: An Order-Handling Class Creates All Its Dependencies

Suppose `OrderService` does two things when receiving an order:

1. Save the order.
2. Send a confirmation notification to the customer.

A seemingly convenient way to write it is:

```java
// Structural illustration example; infrastructure classes are assumed to exist.
public final class OrderService {
    private final OrderRepository repository =
            new JdbcOrderRepository("jdbc:postgresql://db:5432/shop");
    private final Notifier notifier =
            new SmtpNotifier("smtp.example.test");

    public void place(Order order) {
        repository.save(order);
        notifier.send(order.email(), "Received order " + order.id());
    }
}
```

Here `OrderRepository` and `Notifier` may already be interfaces. However, `OrderService` still hardcodes the implementation choice via `new JdbcOrderRepository(...)` and `new SmtpNotifier(...)`. Declaring fields with interface types **is not enough** to decouple the class from how its dependencies are instantiated.

```mermaid
flowchart TD
    S["OrderService"] -->|"creates with new and uses"| R["JdbcOrderRepository"]
    S -->|"creates with new and uses"| N["SmtpNotifier"]
    R --> DB["Database"]
    N --> SMTP["SMTP Server"]
```

`OrderService` is carrying two different kinds of decisions:

- **Business decisions:** when receiving an order, save the order and then send a notification.
- **Wiring decisions:** whether to use JDBC or another storage mechanism, SMTP or a message queue, what the server address is, and when to create or reuse connections.

The source of difficulty is that wiring decisions sit directly inside the business class. Not every `new` statement is problematic; the issue lies in a class creating the **collaborators** that it needs to have substituted, configured, or lifecycle-managed from the outside.

## 2. Why Does Changing One Dependency Force Edits to Business Code?

Consider three new requirements that come up during development:

| New requirement | When the class instantiates dependencies itself | Consequence |
| --- | --- | --- |
| Switch notifications from SMTP to a queue | Must edit the `new SmtpNotifier(...)` expression right inside `OrderService` | An infrastructure change touches business code |
| Use a test database for the test environment | Must change configuration inside the class or add conditional branches | Deployment environment is mixed with order-processing behavior |
| Share a single HTTP client or connection pool | Each service object may create its own separate resource | Hard to intentionally share, limit, or close resources |

The server address string could be replaced with an environment variable, but that only addresses **configuration values**; it does not answer the bigger questions: who chooses the implementation, who creates the object, and who owns its lifecycle? If you want to use an entirely different implementation, the class is still making the decision itself.

A system with many services creating their own repositories or clients also tends to duplicate configuration reading, initialization, and connection error handling. Changing a shared rule then requires hunting down multiple `new` sites, increasing the risk of missing some.

### Hidden Dependencies in Implementation Code

Looking at the `new OrderService()` API of the initial example, callers cannot see that the service needs a database and an email system. Only by reading the class body or running the program are those prerequisites discovered.

This creates **hidden dependencies**: the constructor signature does not reveal which collaborators the class requires. When dependencies change, the application assembler has no single explicit control point to reconfigure the entire object graph.

## 3. Why Does This Style Make Testing Harder?

Suppose we only want to verify the rule: *after saving an order successfully, the service requests sending the right notification*. This is `OrderService`'s behavior, not a test of JDBC or an SMTP server.

With the initial design, a test calls:

```java
OrderService service = new OrderService();
service.place(order);
```

but has no standard way to tell `OrderService` to use an in-memory repository and a notification recorder. Instantiation of the collaborators is locked inside the class.

Common impacts include:

1. **Unwanted infrastructure setup.** Tests may need a database, SMTP, credentials, and post-run data cleanup.
2. **Flaky results.** Slow networks, server downtime, changing database state, or misconfigured environments can cause tests to fail even though business rules have not changed.
3. **Hard to observe behavior.** A test wants to know which order `save` was called with and what the notification contained, yet real collaborators typically lack simple recording mechanisms.
4. **Hard to simulate rare failures.** For instance, testing the case where saving the order fails before sending email; it is not easy to instruct an internally created repository to throw an error on cue.
5. **High execution cost.** A logic test that should take a few milliseconds may have to boot services, wait for connections, and clean up resources.

This **does not mean testing is impossible**: one can still write integration tests or use tools that intercept constructors. However, those are unnecessarily complex solutions for a business logic unit test.

An important distinction:

| Test type | What to verify | Appropriate dependencies |
| --- | --- | --- |
| Unit test for `OrderService` | Sequence of actions, passed data, handling when a dependency fails | Fake / in-memory / call-recording collaborators |
| Integration test for `JdbcOrderRepository` | SQL queries, data mapping, database transactions | Real test database |
| Integration test for `SmtpNotifier` | Connection and notification protocol | Test SMTP server or equivalent integration environment |

DI makes swapping collaborators easy in unit tests; **it does not replace the need for integration testing** between the application and real infrastructure.

## 4. Self-Creating Dependencies Also Makes Scope and Lifecycle Hard to Control

Not all dependencies have the same cost and lifecycle:

- A `Clock` or ID generator may need to be controlled so test results are deterministic.
- An HTTP client or connection pool may need to be reused rather than duplicated.
- An object holding per-request state may be unsafe if accidentally shared across multiple requests.
- An object with `close()` needs a place that clearly defines responsibility for releasing resources.

If a business class calls `new` on these objects itself, it simultaneously dictates their creation time and usage scope. Switching from creating a new instance per service to sharing one instance usually requires editing the business class again. Creating dependencies inside every method call can be even worse:

```java
public void place(Order order) {
    OrderRepository repository = new JdbcOrderRepository(/* configuration */);
    repository.save(order);
    // ...
}
```

The example above is not only hard to swap when testing, it can also repeatedly allocate resources on every call. **One cannot conclude that every `new` is expensive**: actual impact depends on how the adapter is implemented. The more certain design flaw is that the business logic has taken over deciding instantiation policy as well.

## 5. Improvement: Moving Dependency Creation Outside via Constructor Injection

We keep the order-processing responsibility intact, while letting another place create and pass the collaborators into `OrderService`.

```java
import java.util.Objects;

public final class OrderService {
    private final OrderRepository repository;
    private final Notifier notifier;

    public OrderService(OrderRepository repository, Notifier notifier) {
        this.repository = Objects.requireNonNull(repository, "repository");
        this.notifier = Objects.requireNonNull(notifier, "notifier");
    }

    public void place(Order order) {
        repository.save(order);
        notifier.send(order.email(), "Received order " + order.id());
    }
}
```

`OrderService` now only knows the **behavioral contracts** of `OrderRepository` and `Notifier`. It does not know how JDBC is configured, whether emails are sent over SMTP or a queue, nor does it decide when to instantiate those objects.

Whoever creates `OrderService` must supply all collaborators through the constructor, so both dependencies are explicit in the API. The `final` fields preserve the references after construction; `requireNonNull` catches wiring mistakes early.

```mermaid
flowchart TD
    Root["Main / composition root"] -->|"creates"| R["JdbcOrderRepository"]
    Root -->|"creates"| N["SmtpNotifier"]
    Root -->|"passes R and N into constructor"| S["OrderService"]
    S -->|"uses via OrderRepository"| R
    S -->|"uses via Notifier"| N
```

The place that centralizes creating and connecting these objects is commonly called the **composition root** (the application's wiring point), such as `main()` or a service's startup code. In production, it can create JDBC and SMTP adapters with real configuration; in tests, it can pass fake objects. The `new` statements **do not vanish**: they are moved to the place responsible for wiring.

This is also an expression of **IoC**: `OrderService` no longer controls creating its collaborators. **DI** is the specific technique for providing those collaborators from the outside. Spring, Guice, or a DI container is not needed yet to apply this design.

## 6. Practice in Plain Java: Testing Without a Database or SMTP

The following example is a standalone `Main.java` file, runnable on Java 17 and above. It uses two small interfaces, a service receiving dependencies via constructor, and test implementations written as lambdas. No JUnit or DI library is required.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

record Order(String id, String email) {}

@FunctionalInterface
interface OrderRepository {
    void save(Order order);
}

@FunctionalInterface
interface Notifier {
    void send(String recipient, String message);
}

final class OrderService {
    private final OrderRepository repository;
    private final Notifier notifier;

    OrderService(OrderRepository repository, Notifier notifier) {
        this.repository = Objects.requireNonNull(repository, "repository");
        this.notifier = Objects.requireNonNull(notifier, "notifier");
    }

    void place(Order order) {
        Objects.requireNonNull(order, "order");
        repository.save(order);
        notifier.send(order.email(), "Received order " + order.id());
    }
}

public class Main {
    public static void main(String[] args) {
        List<Order> saved = new ArrayList<>();
        List<String> sent = new ArrayList<>();

        // Test doubles: store data and record notifications in memory.
        OrderRepository inMemoryRepository = order -> saved.add(order);
        Notifier recordingNotifier =
                (recipient, message) -> sent.add(recipient + ": " + message);

        OrderService service =
                new OrderService(inMemoryRepository, recordingNotifier);
        Order order = new Order("A-101", "buyer@example.test");

        service.place(order);

        check(saved.equals(List.of(order)), "Must save the right order");
        check(sent.equals(List.of(
                "buyer@example.test: Received order A-101")),
                "Must generate the right notification");

        // Failure path test: if saving fails, no notification must be sent.
        List<String> sentAfterFailure = new ArrayList<>();
        OrderRepository failingRepository = ignored -> {
            throw new IllegalStateException("Storage unavailable");
        };
        Notifier failureRecorder =
                (recipient, message) -> sentAfterFailure.add(message);

        boolean failed = false;
        try {
            new OrderService(failingRepository, failureRecorder).place(order);
        } catch (IllegalStateException expected) {
            failed = true;
        }

        check(failed, "Order save failure must propagate");
        check(sentAfterFailure.isEmpty(),
                "Do not send notification when order could not be saved");

        System.out.println("PASS");
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
```

Save the code to `Main.java` and run:

```bash
javac -encoding UTF-8 Main.java
java Main
```

Expected output:

```text
PASS
```

Two scenarios are tested using objects explicitly supplied by the test:

1. When saving succeeds, the repository receives the exact `Order` and the notifier receives the exact message.
2. When the repository throws `IllegalStateException`, the notifier is not called.

The decisive factor is not a mocking tool or lambda, but that **the service does not create its collaborators itself**. Consequently, the test changes the dependency's behavior without changing business code. In real systems, dedicated fake classes or mocking libraries can be used if they make tests more readable.

**Limitation of the example:** if saving the order succeeds but sending email fails, DI by itself does not handle data consistency, transactions, or retries. Those are business and architectural decisions that must be addressed separately.

## 7. When Is `new` Normal, and When Should You Inject Dependencies?

The goal is not to eliminate all `new` calls from Java code.

| Object creation | Appropriate perspective |
| --- | --- |
| `new Order("A-101", email)` to represent order data | Normal: a value object created for the current operation |
| `new ArrayList<>()` as a temporary list inside a method | Usually normal: a local implementation detail that does not need external substitution |
| `new JdbcOrderRepository(...)` inside `OrderService` | Should consider DI: this is an infrastructure collaborator needing substitution/configuration/faking |
| `new HttpClient...` or creating a connection pool per request | Needs consideration of resource ownership and reuse scope |
| `new OrderService(repository, notifier)` at the composition root | Appropriate: this place is responsible for creating and connecting objects |

Helpful questions when deciding:

- Is this a **local value** or a **service the class collaborates with**?
- When running tests, do we want to supply a different implementation or controlled failure behavior?
- Does the dependency have configuration, connections, state, resources, or a lifecycle that needs external management?
- If the implementation changes, is it reasonable to force editing the class using it?

If the answers lean toward a collaborator that needs substitution or control, constructor injection is usually a clear starting point. However, **it is not necessary to create an interface for every dependency**. A concrete class can also be passed through a constructor when there is no need for multiple implementations or abstraction; an interface is useful when it expresses a stable contract that the consumer genuinely needs.

## 8. Roadmap for Refactoring a Class That Instantiates Its Own Dependencies

With existing code, you can refactor step by step while preserving behavior:

1. **List the collaborators** created in field initializers, constructors, or methods, especially objects accessing I/O, clocks, or external systems.
2. **Identify responsibilities:** what operations the class needs from each collaborator; consider small interfaces at usage boundaries if multiple implementations or test doubles are needed.
3. **Add constructor parameters**, assign them to `final` fields, and validate required dependencies.
4. **Move the `new` calls to the wiring site** to configure and pass objects into the service; clearly decide who closes closeable resources.
5. **Write unit tests with controllable collaborators**, covering the happy path, error paths, and passed data.
6. **Keep appropriate integration tests** to ensure JDBC, SMTP adapters, or real components continue working properly.

Avoid two half-measures:

```java
// Still locks the implementation right inside the consuming class:
private final OrderRepository repository = new JdbcOrderRepository(/* ... */);

// Merely hides the new call behind a helper invoked from the service itself:
private final OrderRepository repository = RepositoryFactory.create();
```

In the second case, a factory can be useful at the wiring site, but if `OrderService` **calls a fixed factory itself**, selecting and swapping dependencies remains outside the control of the service's creator. What needs to change is **who holds the authority to supply which collaborator enters the class**.

## 9. Self-Check

**Scenario A.** `ReportService` calls `LocalDate.now()` to determine which month a report belongs to. A test run on the last day of a month often fails when the month rolls over. Consider passing a `Clock` through the constructor and using `LocalDate.now(clock)`. During tests, `Clock.fixed(...)` can be used to make the date and time deterministic.

**Scenario B.** `PaymentService` creates `new ArrayList<>()` to collect input validation errors and return the result. That `new` statement alone is not a reason to add DI: the temporary list is a local implementation detail, not an infrastructure collaborator needing injection.

**Scenario C.** `OrderService` already receives `Notifier` via constructor, yet `Main` still uses `new SmtpNotifier(...)`. This is a sound design: the wiring code needs to instantiate the real implementation in one place; `OrderService` only uses the `Notifier` contract.

## Key Takeaways

- **Creating collaborators inside a class** mixes business logic with implementation selection, configuration, and lifecycle.
- That coupling causes infrastructure changes to spill into business code; unit tests struggle to isolate side effects and simulate failure cases.
- **Constructor injection** makes dependencies explicit and lets the caller decide whether to pass real or test objects.
- The **composition root** is where objects are created, configured, and wired; DI can be practiced in plain Java before learning a DI container.
- Using `new` for value objects or temporary data remains normal; the goal is managing the boundary between **using** and **instantiating controllable collaborators**.

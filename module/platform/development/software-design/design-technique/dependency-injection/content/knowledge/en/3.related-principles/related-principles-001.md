# Inversion of Control (IoC) and Its Relationship to DI

**Inversion of Control (IoC)** is a design idea: a component does not retain all decisions about how the program is orchestrated; part of the orchestration responsibility is transferred outside that component. In object-oriented design, this inversion can involve **who decides when code is called** or **who decides to create and wire the objects that the code needs to use**.

**Dependency Injection (DI)** is a specific technique for realizing IoC in the second aspect: an object **receives its dependencies from the outside** instead of instantiating or looking up dependencies itself. DI does not require a framework or container; plain Java is sufficient to implement it.

This lesson belongs to the **Related Principles** chapter of the **Dependency Injection** module, focusing on the relationship between IoC and DI, responsibility boundaries when creating objects, the composition root, and common misconceptions before learning DI containers.

## 1. Understanding the word "Control" in IoC

The word "control" can easily cause confusion because it can refer to different decisions. When analyzing IoC, specify **which decision has been moved outside**.

| Aspect | How the component controls itself | Inversion of Control example |
| --- | --- | --- |
| **Execution flow** | The component decides when to run another piece of processing | A framework or event mechanism invokes a callback provided by the application |
| **Object instantiation and wiring** | The business class calls `new` itself to choose and create all collaborators | An external component creates dependencies and passes them into the business class's constructor |

Both aspects can appear separately or together. Therefore, IoC should neither be defined solely as "the framework calls our code" nor restricted to a DI container.

### IoC in execution flow: "register a handler, then get called back"

When writing an application with sequential flow, code typically calls a function directly to perform work. With events or frameworks, application code can **provide a handler function**, while the surrounding system decides when to invoke that function.

Plain Java example with a callback:

```java
import java.util.List;

List<String> names = new java.util.ArrayList<>(List.of("Bình", "An"));
names.sort((left, right) -> left.compareTo(right));
```

The application provides the comparison operation, while the sorting algorithm decides **when** to call `compare`. This is an example of transferring part of the orchestration authority to the algorithm. Similarly, an event loop or web framework can invoke a callback/handler when an event or request arrives.

Callbacks illustrate the IoC idea regarding **when code is called**; however, passing a callback does not automatically mean applying DI in the sense of managing an object's dependencies. To distinguish accurately, check whether the object is being **supplied with collaborators** or merely passing a temporary behavior for a single operation.

### IoC in object creation: "being supplied with collaborators"

Suppose `RegistrationService` needs a place to store users and a place to publish events. If it creates its collaborators itself, the class simultaneously decides:

- Whether to use a database or in-memory storage to save users.
- Whether to publish events directly, via a message broker, or merely log them.
- Whether to create dependencies once or recreate them on every call.
- Which configuration to use and who releases resources.

Those are **application wiring** decisions, not the business rule "save the user and then publish an event." Moving these decisions to the program's startup point is one way to implement IoC through DI.

## 2. From self-creating dependencies to constructor injection

Consider the initial approach below. The adapters `JdbcUserStore` and `KafkaEventPublisher` are just illustrative names for infrastructure implementations and do not need to be implemented in this snippet.

```java
// Illustrating the problem: the service chooses implementations and configuration itself.
final class RegistrationService {
    private final UserStore users = new JdbcUserStore(/* configuration */);
    private final EventPublisher events = new KafkaEventPublisher(/* configuration */);

    void register(User user) {
        users.save(user);
        events.publish("USER_REGISTERED:" + user.username());
    }
}
```

Even when the field types are the interfaces `UserStore` and `EventPublisher`, the `new` expressions still bind the service to concrete implementations. To test with in-memory storage, swap the message broker, or adjust lifecycles, callers of `RegistrationService` cannot choose dependencies from the outside in the normal way.

We move the instantiation decision outside:

```java
import java.util.Objects;

final class RegistrationService {
    private final UserStore users;
    private final EventPublisher events;

    RegistrationService(UserStore users, EventPublisher events) {
        this.users = Objects.requireNonNull(users, "users");
        this.events = Objects.requireNonNull(events, "events");
    }

    void register(User user) {
        users.save(user);
        events.publish("USER_REGISTERED:" + user.username());
    }
}
```

With this design:

1. `RegistrationService` decides **what to do** with `UserStore` and `EventPublisher`.
2. The wiring component decides **which instance to provide** for each contract.
3. Configuration and lifecycles of the instances can be managed from the wiring site.

Note: **`RegistrationService` still actively calls `users.save(...)` and `events.publish(...)`**. DI does not invert every method call direction; it transfers control over **creating and providing dependencies**. Confusing the two types of control often leads to the false conclusion that a class using DI must be called by a framework or is not allowed to call its dependencies.

## 3. Diagram of IoC, DI, and composition root relationships

```mermaid
flowchart TD
    Root["Composition root / startup site"]
    Store["UserStore implementation"]
    Events["EventPublisher implementation"]
    Service["RegistrationService"]

    Root -->|"creates and configures"| Store
    Root -->|"creates and configures"| Events
    Root -->|"injects via constructor"| Service
    Service -->|"calls save via contract"| Store
    Service -->|"calls publish via contract"| Events
```

The **Composition root** is the place where the application's objects are wired together. In a simple Java program, this is usually `main()`; in an application using a framework, it may reside in configuration or bootstrap code. The composition root knows the concrete implementations, while business code focuses on the behavior it needs.

The relationships among these concepts can be stated precisely as follows:

| Concept | Role | Requires a framework? |
| --- | --- | --- |
| **IoC** | The idea of transferring part of orchestration authority outside a component | No |
| **DI** | The technique of providing dependencies from outside a component | No |
| **Constructor injection** | A form of DI that receives dependencies via constructor parameters | No |
| **Composition root** | The place that creates, configures, and wires instances into an object graph | No |
| **DI container** | A tool that helps register, instantiate, wire dependencies, and manage lifecycles per configuration | Uses a container, but not mandatory for applying DI |

In short: **DI is one way to implement IoC**, but **IoC is not synonymous with DI**. An application can use IoC via callbacks without using DI; an application can perform manual DI without needing a framework to invert request call flow.

## 4. Practicing IoC with manual DI in Java

The following example is a standalone Java 17 program. `RegistrationService` only receives the `UserStore` and `EventPublisher` contracts; `Main` is responsible for wiring, while small implementations record calls to verify behavior. No Spring, Guice, Mockito, or database is required.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

record User(String username) {
    User {
        Objects.requireNonNull(username, "username");
        if (username.isBlank()) {
            throw new IllegalArgumentException("username is blank");
        }
    }
}

@FunctionalInterface
interface UserStore {
    void save(User user);
}

@FunctionalInterface
interface EventPublisher {
    void publish(String event);
}

final class RegistrationService {
    private final UserStore users;
    private final EventPublisher events;

    RegistrationService(UserStore users, EventPublisher events) {
        this.users = Objects.requireNonNull(users, "users");
        this.events = Objects.requireNonNull(events, "events");
    }

    void register(User user) {
        Objects.requireNonNull(user, "user");
        users.save(user);
        events.publish("USER_REGISTERED:" + user.username());
    }
}

public class Main {
    public static void main(String[] args) {
        // Composition root for a test scenario:
        List<String> calls = new ArrayList<>();
        UserStore recordingStore =
                user -> calls.add("save:" + user.username());
        EventPublisher recordingEvents =
                event -> calls.add("publish:" + event);

        RegistrationService service =
                new RegistrationService(recordingStore, recordingEvents);
        service.register(new User("lan"));

        List<String> expected = List.of(
                "save:lan",
                "publish:USER_REGISTERED:lan"
        );
        if (!calls.equals(expected)) {
            throw new AssertionError("Expected " + expected + ", got " + calls);
        }

        System.out.println("PASS: " + calls);
    }
}
```

Save the code to `Main.java` and run with JDK 17 or later:

```bash
javac -encoding UTF-8 Main.java
java Main
```

Expected output:

```text
PASS: [save:lan, publish:USER_REGISTERED:lan]
```

In the production version, the same wiring site can instantiate `JdbcUserStore` along with `KafkaEventPublisher` and pass them into the **same** constructor. `RegistrationService` code does not need to change based on the runtime environment.

### Additional experiment: controlling a failure in a dependency

Suppose saving a user fails. We can wire a `UserStore` that throws an exception to verify that the event is not published. The following snippet is an additional test that can be placed in `main()` after the example above:

```java
List<String> failureEvents = new ArrayList<>();
UserStore failingStore = user -> {
    throw new IllegalStateException("storage unavailable");
};
EventPublisher failureRecorder = failureEvents::add;

boolean caught = false;
try {
    new RegistrationService(failingStore, failureRecorder)
            .register(new User("minh"));
} catch (IllegalStateException expectedFailure) {
    caught = true;
}

if (!caught || !failureEvents.isEmpty()) {
    throw new AssertionError("Must not publish event when saving fails");
}
```

This is a direct benefit of DI: the test can **choose collaborator behavior**. However, DI does not automatically guarantee consistency if saving succeeds while publishing the event fails; that is a separate problem of transactions, reliability, and architecture.

## 5. How do IoC and DI differ from the Dependency Inversion Principle (DIP)?

These three phrases are easily confused because all relate to dependencies:

- **IoC (Inversion of Control):** describes transferring some orchestration authority outside a component.
- **DI (Dependency Injection):** describes *how dependencies are passed* into an object.
- **DIP (Dependency Inversion Principle):** a design principle stating that high-level and low-level modules should both depend on **abstractions**; abstractions should not depend on implementation details.

For example, the snippet below uses **constructor injection** because the dependency is supplied from outside, yet the service still depends directly on a concrete implementation type:

```java
final class ReportService {
    private final JdbcReportRepository repository;

    ReportService(JdbcReportRepository repository) {
        this.repository = repository;
    }
}
```

Thus, **having DI is not enough to conclude that a design follows DIP**. If `ReportService` depends on the `ReportRepository` interface, and `JdbcReportRepository` implements that interface, the boundary between reporting policy and JDBC details will be separated more cleanly.

The reverse distinction is also needed: a design that depends on an interface but still calls `new` on an implementation inside the service body has not achieved the goal of **granting the dependency choice** to the assembler. Using interfaces and using DI answer two different questions: **which contract to depend on** and **who provides the instance fulfilling that contract**.

There is no need to create an interface for every object. For example, a concrete `Clock` can also be injected via constructor to test time; and short-lived value objects can still be instantiated directly inside methods.

## 6. IoC container, DI container, and Service Locator

In many frameworks, the terms **IoC container** and **DI container** are used almost interchangeably because the tool both configures and supplies objects. A container typically supports registering implementations, resolving dependency relationships, building the object graph, and sometimes managing scopes, lifecycles, or initialization callbacks. That is the **automation of wiring work** that can still be written in plain Java.

For example, in an application without a container:

```java
UserStore store = new JdbcUserStore(/* configuration */);
EventPublisher publisher = new KafkaEventPublisher(/* configuration */);
RegistrationService service = new RegistrationService(store, publisher);
```

`JdbcUserStore` and `KafkaEventPublisher` here are hypothetical adapters, so this configuration-illustrating snippet **is not a standalone compilable example**. What to observe is the wiring location; a container, if used later, will help perform similar steps.

Another approach that sometimes appears is **Service Locator**:

```java
// Illustrating Service Locator, not constructor injection:
final class RegistrationService {
    private final UserStore users = Services.get(UserStore.class);
    private final EventPublisher events = Services.get(EventPublisher.class);
}
```

An external registry may decide the implementation, yet `RegistrationService` still **actively looks up** its dependencies, and the constructor does not show what the class needs. Therefore, Service Locator and constructor injection are not the same. Service Locator can be a way to offload object creation responsibility, but overusing it makes dependencies implicit, harder to test, and harder to recognize at instantiation time. When possible, declaring required dependencies explicitly via the constructor makes the API more transparent.

## 7. Benefits and limits to grasp before using a DI container

Manual DI offers practical benefits:

1. **Swapping implementations** at the wiring site while keeping how the service uses the contract unchanged.
2. **Isolated testing:** passing fakes/stubs into the service to control outcomes and observe calls, reducing reliance on external environments.
3. **Making prerequisites explicit:** the constructor shows how many collaborators the service needs and of what types.
4. **Intentional lifecycle management:** the wiring site can choose to share one instance, create an instance per request, or close resources at the right time.

However, DI does not automatically solve every design problem:

| Misconception | Accurate understanding |
| --- | --- |
| "To have IoC, you must use Spring." | DI in plain Java already inverts control over wiring; frameworks only help automate it. |
| "With DI, all dependencies are loosely coupled." | If a class still depends directly on a complex infrastructure API, coupling remains. |
| "Every `new` must be moved into the container." | Instantiating value objects or temporary data inside methods remains normal. |
| "Injecting a singleton is always safe." | Sharing an instance requires examining state and thread safety when multiple threads access it concurrently. |
| "DI handles transactions, retries, or network errors." | DI only provides collaborators; failure behavior and reliability policies must be designed separately. |
| "If a constructor has too many parameters, just add a container." | Too many dependencies may indicate a class carries too many responsibilities; a container does not fix that design by itself. |

As the application grows, clearly establish **who creates, who uses, and who closes** resource-holding objects such as connection pools, HTTP clients, or executors. Injecting a shared object into multiple services can benefit performance, but thread safety and scope must be verified. With circular dependency chains `A → B → A`, constructor injection usually exposes the issue at wiring time; revisit responsibility boundaries instead of hiding the cycle.

## 8. Self-check understanding

**Scenario 1.** A library calls a listener function whenever an event occurs. Is this IoC? In terms of **call orchestration**, yes: the library decides when the listener code runs. There is not enough information to conclude whether DI is used for the listener's dependencies.

**Scenario 2.** `BillingService` receives `PaymentClient` via constructor, while `Main` decides whether to create a real client or a fake client. Is this DI? **Yes**: the caller supplies the collaborator; the service does not create or look up the client itself. It is an implementation of IoC for instantiation/wiring.

**Scenario 3.** `BillingService` receives `StripePaymentClient` directly via constructor. Is DI present? **Yes**, because the instance is still supplied from outside; however, the high-level module remains coupled to a concrete type and thus has not achieved the same decoupling from infrastructure as depending on an appropriate contract.

**Scenario 4.** Does replacing `new` with `GlobalContainer.resolve()` inside every service improve things? It may centralize implementation registration, yet it still hides dependencies and preserves the habit of self-lookup. Prefer passing dependencies into the service from the composition root unless there is a clear reason for dynamic lookup.

## Takeaways

- **IoC is a broad principle:** transferring part of orchestration authority outside a component; it can apply to execution flow or to dependency creation/wiring.
- **DI is a specific technique:** an object receives dependencies from the outside, typically via constructor for required dependencies.
- **Composition root** owns the decision to create and wire implementations, while the service uses dependencies to carry out business logic.
- **DI, DIP, and DI container are not synonymous:** DI is about how dependencies are provided, DIP is about dependency direction between policies and details, and a container is a tool assisting with wiring and object management.
- DI can be learned and practiced thoroughly in **plain Java**—from injecting collaborators and writing tests to reasoning about scope and lifecycle—before expanding to a container.

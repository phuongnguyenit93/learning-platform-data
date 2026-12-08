# Foundations and Learning Roadmap: From Object References to Application Wiring

In Java, an application typically consists of many collaborating objects: a registration service uses a data store, the data store uses a connection, and a request handler uses a business service. As a program grows, the question is not only **what an object does**, but also **who creates that object, who supplies its dependencies, and how long objects are shared**.

This forms the foundation for learning **Dependency Injection (DI)** and **Inversion of Control (IoC)**. The goal of DI is to separate code that **uses** a dependency from code that **instantiates and wires** that dependency. We start with plain Java to see the mechanics clearly before learning how a DI container automates wiring.

After this lesson, you should be able to:

- Distinguish objects, reference variables, dependencies, instantiation operations, and usage operations.
- Look at a piece of code and identify where implementation classes are decided, where objects are created, and where their lifecycles are controlled.
- Explain the relationship among IoC, DI, and the Dependency Inversion Principle (DIP) without treating them as three names for the same thing.
- Wire a small object graph manually using **constructor injection**, test it in plain Java, and recognize what comes next regarding scope, lifecycle, factories, and DI containers.

## 1. Starting with Objects and References in Java

Consider two lines of code:

```java
Notifier notifier = new ConsoleNotifier();
SignupService signupService = new SignupService(notifier);
```

To understand these two lines, separate four concepts:

| Concept | Meaning in the example |
| --- | --- |
| **Object** | The `ConsoleNotifier` instance created when running `new ConsoleNotifier()`. |
| **Reference** | The variable `notifier` holds a reference to that object; the variable itself is not the object. |
| **Construction** | `new` invokes the constructor to create an object; the `new` expression returns a reference to the new object. |
| **Collaboration (usage)** | `SignupService` receives the `notifier` reference to invoke notification behavior when needed. |

In Java, passing a reference into a constructor is **passing the value of the reference**. The receiving object gets a reference to **the same object**, not a copy of the entire object. Therefore, two services can share one notifier or each use a separate notifier, depending on how we wire them.

A `final` field such as `private final Notifier notifier;` prevents the object from reassigning that field after construction. `final` **does not** make the `Notifier` object immutable, nor does it determine when the object is closed or garbage-collected.

## 2. From "Having a Reference" to "Having a Dependency"

A class has a **dependency** on another component when its behavior relies on that component. For example, account registration needs to save the username and send a notification. These two capabilities can be expressed as contracts:

```java
interface EventStore {
    void save(String username);
}

interface Notifier {
    void send(String message);
}
```

The `SignupService` class depends on the ability to **save** and **send**, without necessarily needing to know whether data is stored in memory or a database, or whether notifications are printed to the console or sent via email.

A common initial approach is to let the service itself decide instantiation:

```java
final class SignupService {
    private final InMemoryEventStore store = new InMemoryEventStore();
    private final ConsoleNotifier notifier = new ConsoleNotifier();

    void register(String username) {
        store.save(username);
        notifier.send("Welcome, " + username + "!");
    }
}
```

This code can work for a small prototype. However, `SignupService` simultaneously takes on three decisions: **executing business logic**, **choosing concrete dependency classes**, and **creating those dependencies**. When switching to a real database, changing notification delivery, or testing in isolation, we must edit the service's code. Creating a separate `InMemoryEventStore` for every `SignupService` may also unintentionally prevent data from being shared as expected.

Key point: **the problem is not the `new` keyword itself**. Creating objects has to happen somewhere. The problem is that decisions about instantiating and configuring external components are mixed into the place handling business logic.

## 3. Separating Usage, Instantiation, and Wiring

With **constructor injection**, an object declares what it needs through constructor parameters. External code takes responsibility for supplying those dependencies:

```java
import java.util.Objects;

final class SignupService {
    private final EventStore store;
    private final Notifier notifier;

    SignupService(EventStore store, Notifier notifier) {
        this.store = Objects.requireNonNull(store, "store");
        this.notifier = Objects.requireNonNull(notifier, "notifier");
    }

    void register(String username) {
        store.save(username);
        notifier.send("Welcome, " + username + "!");
    }
}
```

This design pattern shows three clear roles:

1. **Dependency contracts:** `EventStore` and `Notifier` describe capabilities the service requires.
2. **Consumer:** `SignupService` receives and uses the dependencies without selecting a concrete implementation class itself.
3. **Wiring code:** another place creates `InMemoryEventStore` and `ConsoleNotifier`, then passes them into `SignupService`'s constructor.

Constructor injection ensures the service is created in a **ready-to-use state**: both required dependencies must exist right at construction time. Checking for `null` inside the constructor also surfaces configuration errors early, close to their source. However, this approach does not replace designing clear contracts; the passed-in object still has to fulfill the promised behavior.

### How Do IoC, DI, and DIP Differ?

| Term | Core question | Applied in the example |
| --- | --- | --- |
| **Inversion of Control (IoC)** | Who decides and coordinates supplying components? | Choosing, creating, and connecting dependencies moves out of `SignupService` and is coordinated from outside. |
| **Dependency Injection (DI)** | How are dependencies delivered to an object? | `SignupService` receives `EventStore` and `Notifier` through its constructor. |
| **Dependency Inversion Principle (DIP)** | Does business code depend on abstractions or implementation details? | `SignupService` depends on the `EventStore` and `Notifier` contracts instead of depending directly on in-memory storage or console notifications. |

**DI is a technique that can be used to implement IoC; DIP is a dependency design principle.** We can certainly pass a concrete class via a constructor without creating an interface: that is still constructor injection. Conversely, adding an interface while still calling `new` on a concrete implementation inside the service fails to separate wiring responsibilities. A DI container is a tool for automating part of DI, not a prerequisite for having DI or IoC.

## 4. A Plain Java Application from Start to Finish

The example below uses Java 17 or higher and needs no libraries, annotations, or frameworks. Place the contents in `App.java`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

interface EventStore {
    void save(String username);
}

interface Notifier {
    void send(String message);
}

final class InMemoryEventStore implements EventStore {
    private final List<String> users = new ArrayList<>();

    @Override
    public void save(String username) {
        users.add(username);
    }

    List<String> snapshot() {
        return List.copyOf(users);
    }
}

final class ConsoleNotifier implements Notifier {
    @Override
    public void send(String message) {
        System.out.println(message);
    }
}

final class SignupService {
    private final EventStore store;
    private final Notifier notifier;

    SignupService(EventStore store, Notifier notifier) {
        this.store = Objects.requireNonNull(store, "store");
        this.notifier = Objects.requireNonNull(notifier, "notifier");
    }

    void register(String username) {
        if (username == null || username.isBlank()) {
            throw new IllegalArgumentException("username must not be blank");
        }

        store.save(username);
        notifier.send("Welcome, " + username + "!");
    }
}

public class App {
    public static void main(String[] args) {
        // Composition root: where implementations are chosen, objects created, and wired.
        InMemoryEventStore store = new InMemoryEventStore();
        Notifier notifier = new ConsoleNotifier();
        SignupService signupService = new SignupService(store, notifier);

        // Once wired, the application uses the business service.
        signupService.register("an");
        System.out.println(store.snapshot());
    }
}
```

Run in the directory containing the file:

```bash
javac App.java
java App
```

Expected output:

```text
Welcome, an!
[an]
```

Here, `App.main()` acts as the **composition root**: the high-level location where the program selects concrete implementations, instantiates objects, and wires them into a dependency graph (**object graph**). `SignupService` does not need to know who invokes its constructor, where the store comes from, or whether the program runs as a CLI or a web server.

```mermaid
flowchart TB
    root["App.main(): composition root"] -->|creates| store["InMemoryEventStore"]
    root -->|creates| notifier["ConsoleNotifier"]
    root -->|creates and passes dependencies| service["SignupService"]
    service -->|save| storeContract["EventStore"]
    service -->|send| notifyContract["Notifier"]
    store -.->|implements| storeContract
    notifier -.->|implements| notifyContract
```

The solid arrows from `SignupService` to interfaces represent **compile-time source dependencies**; the arrows from the composition root represent **runtime wiring**. A concrete `InMemoryEventStore` object is passed into the `EventStore` parameter, so the service can invoke `save` without knowing the concrete class. If later swapped for `DatabaseEventStore implements EventStore`, we update wiring configuration and the storage implementation; business code can remain untouched **provided the contract and behavioral guarantees stay the same**.

`App.main()` knowing the concrete classes is intentional. A composition root needs sufficient visibility to connect the application. Do not try to hide every `new` call or create interfaces solely to purge all concrete class names from the program.

## 5. Testing When an Object Receives Dependencies from Outside

A direct benefit of DI is being able to test `SignupService` independently of the console or a database. We supply simple **test doubles**: functions that accept data and record calls. In the same directory as `App.java`, create `SignupServiceTest.java`:

```java
import java.util.ArrayList;
import java.util.List;

public class SignupServiceTest {
    public static void main(String[] args) {
        List<String> savedUsers = new ArrayList<>();
        List<String> sentMessages = new ArrayList<>();

        EventStore store = savedUsers::add;
        Notifier notifier = sentMessages::add;
        SignupService service = new SignupService(store, notifier);

        service.register("an");

        if (!savedUsers.equals(List.of("an"))) {
            throw new AssertionError("User was not saved: " + savedUsers);
        }
        if (!sentMessages.equals(List.of("Welcome, an!"))) {
            throw new AssertionError("Notification mismatch: " + sentMessages);
        }

        System.out.println("PASS");
    }
}
```

```bash
javac App.java SignupServiceTest.java
java SignupServiceTest
```

Since `EventStore` and `Notifier` each have a single abstract method, method references can serve as test implementations. The test verifies both persistence outcomes and sent messages without connecting to real services. When a project uses a dedicated test framework like JUnit, we move these checks into test-case assertions, while **the DI mechanics in business code stay unchanged**.

To experiment with substitutability, create `SilentNotifier implements Notifier` or a `RecordingNotifier` that appends messages to a list, then wire it in at the composition root. If swapping the notifier forces edits to `SignupService`, revisit the boundary between business logic and wiring.

## 6. Shared References Lead to Scope and Lifecycle Questions

In the example, `store` is created **once** and passed to `SignupService`. Java does not automatically copy `store` when passed into a constructor. We can also wire two services to use that same object:

```java
InMemoryEventStore sharedStore = new InMemoryEventStore();
Notifier sharedNotifier = new ConsoleNotifier();

SignupService first = new SignupService(sharedStore, sharedNotifier);
SignupService second = new SignupService(sharedStore, sharedNotifier);

first.register("an");
second.register("binh");

System.out.println(sharedStore.snapshot()); // [an, binh]
```

Two distinct `SignupService` objects hold references to the same `sharedStore`. This leads to two separate design questions:

- **Scope (usage/reuse boundary):** Per application startup, per request, per task, or per usage—do we create a new object or reuse an existing one?
- **Lifecycle:** Who instantiates the object, who is responsible for managing its resources, and when are resources closed or released?

The in-memory example above only illustrates sharing references on a single execution thread. The `ArrayList` inside `InMemoryEventStore` is not safe if multiple threads write concurrently without synchronization. In real applications, choosing a scope must account for **mutable state, thread safety, instantiation cost, and held resources**. Services without per-request state can typically be reused, whereas per-request data must not be accidentally shared across requests.

Objects holding network connections, database connections, file handles, or thread pools also require resource-closing conventions. In plain Java, the code that creates and owns the resource generally needs to manage `close()` (for example using `try-with-resources` if the resource type implements `AutoCloseable`). **Garbage collection does not replace timely closing of off-heap resources.** A DI container can assist with scopes and lifecycle callbacks, yet the designer must still establish proper ownership.

## 7. Roadmap from Core Java to a DI Container

You can follow this sequence; each stage directly prepares the foundation for the next.

| Stage | What to master | Practice / sign of understanding |
| --- | --- | --- |
| **1. Class, object, reference** | Constructors, fields, `new`, parameter passing, interfaces, polymorphism; same reference means same object. | Create two services sharing one object, then using two separate objects; explain the difference in state. |
| **2. Dependency model** | Distinguish **uses-a** from **creates-a**, compile-time dependencies from runtime links. | Draw dependency arrows for a service currently calling `new` on other components itself. |
| **3. Constructor injection and DIP** | Declare required dependencies, check for `null`, depend on contracts when substitution is justified. | Move `EventStore` and `Notifier` creation out of `SignupService`. |
| **4. Composition root and object graph** | Choose implementations, determine creation order, connect components, detect dependency cycles. | Write `main()` yourself to wire an entire path from application entry point to storage. |
| **5. Plain Java testing** | Fakes, stubs, call recording, testing business logic independently of I/O. | Use `List` and method references to verify data saving and notification sending. |
| **6. Scope, lifecycle, factory** | Sharing vs. fresh creation, stateful objects, closing resources, cases needing runtime-parameterized dependencies. | Explain why a request-stateful object should not be shared across requests; try a simple factory. |
| **7. DI container / framework** | Component registration, implementation resolution rules, constructor resolution, scopes, lifecycle callbacks, configuration errors. | Rewire the example with a container and compare the resulting object graph against the plain Java version. |

### When Do You Need a Factory or Provider?

Constructor injection fits dependencies known at wiring time. If the program needs to **create a fresh object per task** or **select an implementation based on data that only exists at runtime**, a factory/provider can take charge of creating objects on demand. Avoid forcing a short-lived object into a long-lived shared dependency merely so everything gets passed directly through constructors.

### When Should You Move to a Container?

Start with `main()` or a small wiring configuration class. Once the number of components and lifecycle rules becomes complex enough, a container can help declare and build the object graph consistently. However, a container only automates managing the relationships you design; **it cannot fix unclear interfaces, circular dependencies, or wrong scope decisions on its own**. Hands-on experience with manual wiring is the basis for reading container errors and pinpointing where to fix them.

## 8. Early Misconceptions to Watch Out For

| Misconception | Accurate understanding |
| --- | --- |
| "Using DI means `new` is forbidden." | `new` still belongs at the composition root, in factories, or where internal values are created; separate wiring of **external dependencies** from business logic. |
| "Having an interface means DI is used." | Interfaces define contracts; passing dependencies **from outside** is what constitutes injection. |
| "DI always requires an interface for every class." | Concrete classes can be injected; create abstractions only when they serve a meaningful boundary or substitution need. |
| "DI, IoC, and DIP are the same thing." | IoC is transferring coordination control, DI is a technique for supplying dependencies, and DIP is a principle governing source-code dependency direction. |
| "Passing an object in automatically manages its lifecycle." | Constructors only receive references; wiring code still has to decide reuse, state synchronization, and resource closing. |
| "A container will resolve every dependency problem." | Containers can instantiate and wire objects, but they do not replace proper graph design, cycle removal, scope selection, and resource management. |

## 9. Hands-On Exercise Connecting the Concepts

Starting from `App.java` above, work through these steps in order:

1. **Read the graph:** Point out where `new` is called, where dependencies are declared, and where `SignupService` uses its dependencies. Mark which class knows about `ConsoleNotifier`.
2. **Change the wiring:** Create `RecordingNotifier` that appends messages to a `List<String>`. Change a single line choosing the notifier at the composition root while keeping `SignupService` unchanged.
3. **Experiment with lifecycle:** Wire two `SignupService` instances sharing the same `InMemoryEventStore`; verify that `snapshot()` contains data from both. Then use two separate stores and explain why their state stays isolated.
4. **Add an invalid-input test:** Call `register("  ")`, assert `IllegalArgumentException`, and verify that neither username saving nor notification sending occurred.
5. **Design before using a container:** Sketch an object graph adding a `SignupController` that receives `SignupService` via constructor. Indicate the application entry point, object creation order, and which objects are reused.

Check your understanding with three questions: **(1)** Must a service receiving `Notifier` via constructor know the `ConsoleNotifier` class? **(2)** Do two reference variables pointing to the same `InMemoryEventStore` create two independent stores? **(3)** Who should decide when to create and close a component holding a database connection: account registration code, or wiring/resource-management code?

Once you can answer and practice these questions, you have the foundational mental model to go deeper into constructor design, composition roots, object graphs, scopes, lifecycles, factories/providers, testing, and finally DI containers. The unifying thread is **letting objects focus on their own behavior while making dependency creation and wiring an explicit decision at the application boundary**.

# Constructor Injection

In a Java application, `BookingService` needs a place to store booking information and a component to send notifications. If the service creates these objects itself using `new`, the service both handles business logic and decides which data storage mechanism and notification method to use. When changing storage technology or testing, the business code is easily dragged into unrelated changes.

**Constructor injection** solves this problem by passing the collaborators an object needs into **constructor parameters**. The object receives dependencies that have already been created and wired from the outside, instead of instantiating those collaborators itself. This is a way of applying **Dependency Injection (DI)** to achieve **Inversion of Control (IoC)** in object creation and wiring. In plain Java, we can do this without Spring or any DI container.

This lesson belongs to the **Injection Methods** chapter and focuses on constructor injection: why to use it, how to write it properly, how to construct the object graph at the **composition root**, how to identify scope/lifecycle, and how to test using plain Java. Setter, field, or method injection are mentioned to put constructor injection into context, rather than being the primary focus.

## 1. How does constructor injection work?

A class that needs `BookingRepository` and `BookingNotifier` declares those requirements directly in its constructor:

```java
final class BookingService {
    private final BookingRepository repository;
    private final BookingNotifier notifier;

    BookingService(BookingRepository repository, BookingNotifier notifier) {
        this.repository = java.util.Objects.requireNonNull(repository, "repository");
        this.notifier = java.util.Objects.requireNonNull(notifier, "notifier");
    }

    // Business methods that use repository and notifier.
}
```

The constructor expresses two things:

1. A valid `BookingService` **requires both collaborators** before it can operate.
2. Whoever creates `BookingService` is responsible for providing those collaborators.

When running the program, one wiring location may choose an in-memory repository and a console notifier; another environment may choose a database storage adapter and an email notifier. The service's code does not need to know **who creates the objects**, nor does it have to decide on the **concrete implementation** itself.

```mermaid
flowchart TD
    Root["Composition root (main)"]
    Root --> Repo["InMemoryBookingRepository"]
    Root --> Notifier["ConsoleBookingNotifier"]
    Repo --> Service["new BookingService(repository, notifier)"]
    Notifier --> Service
    Service --> Controller["Application calls service.book(...)"]
```

The diagram shows the **wiring order**; whereas the source code dependency diagram points from `BookingService` to the `BookingRepository` and `BookingNotifier` contracts that the service uses:

```mermaid
flowchart LR
    S["BookingService"] --> R["BookingRepository (interface)"]
    S --> N["BookingNotifier (interface)"]
    IR["InMemoryBookingRepository"] -. "implements" .-> R
    CN["ConsoleBookingNotifier"] -. "implements" .-> N
```

Do not confuse the two perspectives: arrows on the **dependency** graph go from the consumer to the dependency; during **wiring**, dependency objects are usually created first and then passed up to the consuming object.

## 2. The problem when a class creates its own collaborators

Suppose a service is written as follows (the types are defined in the complete example below):

```java
final class TightlyCoupledBookingService {
    private final BookingRepository repository =
        new InMemoryBookingRepository();
    private final BookingNotifier notifier =
        new ConsoleBookingNotifier();

    Booking book(String id, int amount) {
        Booking booking = new Booking(id, amount);
        repository.save(booking);
        notifier.onCreated(booking);
        return booking;
    }
}
```

With this approach, the service hardcodes both implementations. To test without writing to the console or to use a different data store, we would have to modify the service, add conditional branches, or use tricks to replace internal state. The boundary between **business logic using collaborators** and **application configuration creating collaborators** becomes mixed.

Note: constructor injection does not mean forbidding every `new` statement in a service. Creating a new business data object such as `new Booking(id, amount)` is normal if that object falls under the service's responsibility. What should be avoided is letting the service choose and manage the **external collaborators** that it should receive from the wiring site.

## 3. Complete example in plain Java

We will build a booking creation feature. The service has two required dependencies: a repository for saving and a notifier for sending notifications. The example uses an in-memory data store and prints notifications to the console, so it can run without any framework, database, or external service.

Create the file `BookingApp.java` with the following full content:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

final class Booking {
    private final String id;
    private final int amount;

    Booking(String id, int amount) {
        this.id = id;
        this.amount = amount;
    }

    String id() {
        return id;
    }

    int amount() {
        return amount;
    }
}

interface BookingRepository {
    void save(Booking booking);
}

interface BookingNotifier {
    void onCreated(Booking booking);
}

final class BookingService {
    private final BookingRepository repository;
    private final BookingNotifier notifier;

    BookingService(BookingRepository repository, BookingNotifier notifier) {
        this.repository = Objects.requireNonNull(repository, "repository");
        this.notifier = Objects.requireNonNull(notifier, "notifier");
    }

    Booking book(String id, int amount) {
        if (id == null || id.trim().isEmpty()) {
            throw new IllegalArgumentException("id khong duoc rong");
        }
        if (amount < 0) {
            throw new IllegalArgumentException("amount phai >= 0");
        }

        Booking booking = new Booking(id, amount);
        repository.save(booking);
        notifier.onCreated(booking);
        return booking;
    }
}

final class InMemoryBookingRepository implements BookingRepository {
    private final Map<String, Booking> bookings = new HashMap<>();

    @Override
    public void save(Booking booking) {
        bookings.put(booking.id(), booking);
    }

    boolean contains(String id) {
        return bookings.containsKey(id);
    }
}

final class ConsoleBookingNotifier implements BookingNotifier {
    @Override
    public void onCreated(Booking booking) {
        System.out.println("Da tao booking " + booking.id());
    }
}

public class BookingApp {
    public static void main(String[] args) {
        // Composition root: choose implementations, create and wire objects.
        InMemoryBookingRepository repository = new InMemoryBookingRepository();
        BookingNotifier notifier = new ConsoleBookingNotifier();

        BookingService service = new BookingService(repository, notifier);

        // The usage part only calls business operations.
        Booking result = service.book("BK-001", 200);
        System.out.println("Tong tien: " + result.amount());
        System.out.println("Da luu: " + repository.contains("BK-001"));
    }
}
```

Compile and run:

```bash
javac BookingApp.java
java BookingApp
```

Output:

```text
Da tao booking BK-001
Tong tien: 200
Da luu: true
```

Let's examine each role in the example:

| Component | Responsibility | Does it create collaborators itself? |
| --- | --- | --- |
| `BookingService` | Validate requests, create bookings, coordinate saving and notification | No; receives repository and notifier via constructor |
| `BookingRepository`, `BookingNotifier` | Contracts required by the business logic | Do not decide implementations |
| `InMemoryBookingRepository` | In-memory booking storage implementation | Creates its own `HashMap` to manage its own internal state |
| `ConsoleBookingNotifier` | Console notification implementation | Does not need external dependencies |
| `BookingApp.main` | Choose implementations and wire objects | Yes; this serves as the illustrative composition root |

A class **does not have** to depend on an interface for it to be called constructor injection. We can still pass a concrete class into the constructor when that is the appropriate contract. Interfaces become useful when there are multiple implementations or when substitution at test boundaries is needed; you should not mechanically create an interface for every class.

## 4. Why prefer constructor injection for required dependencies?

### 4.1. The object is ready for use immediately after instantiation

With constructor injection, an object is only constructed successfully when the caller has passed all required dependencies. `Objects.requireNonNull` helps detect `null` early, right at the wiring site:

```java
new BookingService(null, new ConsoleBookingNotifier());
// Throws NullPointerException with message "repository" right at instantiation.
```

Detecting errors at initialization makes it easier to trace the root cause than creating the service and only encountering a `NullPointerException` on a later request. This does not mean being non-null guarantees the configuration is completely valid: for example, an adapter may still receive invalid configuration or connect to a resource that is not ready yet. The constructor should validate the basic invariants it can reasonably check.

### 4.2. Dependencies are explicit in the API

By looking at the signature `BookingService(BookingRepository, BookingNotifier)`, the reader immediately knows what the class needs. When a new required dependency is added, all places instantiating the service must be updated; the compiler helps point out the places that need review. This is often a good signal to evaluate whether the service's responsibilities are growing too broad.

### 4.3. Easy to hold stable references

Declaring fields as `private final` prevents the service from reassigning references to a different repository or notifier after initialization. However, **`final` does not make the referenced object immutable or thread-safe**: `InMemoryBookingRepository` in the example uses a `HashMap`, which still has mutable state.

### 4.4. Creates clear testing boundaries

To test the service, we pass in a fake/stub/spy through the exact two constructor parameters that declare its needs. There is no need to start the full application or use reflection to replace private fields. We can test the business coordination between collaborators without involving real adapters.

## 5. Testing without a DI container

The following example records what the service sends to the repository and notifier. Create the file `BookingServiceTest.java` **in the same directory** as `BookingApp.java`:

```java
public class BookingServiceTest {
    static final class RecordingRepository implements BookingRepository {
        Booking saved;

        @Override
        public void save(Booking booking) {
            saved = booking;
        }
    }

    static final class RecordingNotifier implements BookingNotifier {
        Booking notified;

        @Override
        public void onCreated(Booking booking) {
            notified = booking;
        }
    }

    public static void main(String[] args) {
        RecordingRepository repository = new RecordingRepository();
        RecordingNotifier notifier = new RecordingNotifier();

        BookingService service = new BookingService(repository, notifier);
        Booking result = service.book("BK-TEST", 350);

        if (!"BK-TEST".equals(result.id()) || result.amount() != 350) {
            throw new AssertionError("Sai ket qua nghiep vu");
        }
        if (repository.saved != result) {
            throw new AssertionError("Booking chua duoc luu");
        }
        if (notifier.notified != result) {
            throw new AssertionError("Booking chua duoc thong bao");
        }

        System.out.println("BookingServiceTest PASSED");
    }
}
```

Run:

```bash
javac BookingApp.java BookingServiceTest.java
java BookingServiceTest
```

Expected output:

```text
BookingServiceTest PASSED
```

Try replacing `RecordingRepository` with a fake that throws an error during `save` to test application behavior when saving fails. With the current order (`save` before `onCreated`), if `save` throws an exception, the notifier is not called. This is a property verifiable at the unit test level; the example does not address data consistency, retries, or transactions in a real system.

**Key takeaway:** it is `BookingService`'s constructor itself that allows supplying fakes without modifying business code. Swapping adapters does not necessarily require a mocking library or a DI container.

## 6. The composition root decides wiring and lifecycle

Constructor injection only specifies **how an object receives its dependencies**. It does not decide **who creates the object, how many instances are created, how long they are reused, or who releases resources**. Those concerns belong to the composition root and the application's lifecycle management mechanism.

In the example, `BookingApp.main` is the simplest form of a composition root. It instantiates the leaf nodes (repository, notifier), then creates `BookingService`, and finally passes the service into the usage flow:

```mermaid
flowchart LR
    R["new InMemoryBookingRepository()"] --> S["new BookingService(repo, notifier)"]
    N["new ConsoleBookingNotifier()"] --> S
    S --> U["service.book(...)"]
```

If an application has multiple services using the same repository, the composition root can pass **the same instance** to multiple services, or create separate instances if business logic and state boundaries require it. Passing an object into a constructor does not by default make it a singleton; **scope is a decision of the place that creates and provides the object**.

Examples of common scopes:

| Scope | Illustrative meaning | What to verify |
| --- | --- | --- |
| Application-scoped | One instance is reused throughout the application's lifetime | Is it safe under concurrent multi-threaded access, and are resources managed properly? |
| Request-scoped | Objects needed for a single request are created and discarded after the request | Is request data accidentally retained in a longer-lived object? |
| Transient (per-use) | A new object is created whenever another component requests it | What are the creation cost and resource disposal requirements? |

**Lifecycle warning:** If an application-lived `BookingService` directly receives a `RequestContext` belonging to a specific request and stores it in a `final` field, the service may hold stale data or data from the wrong request. The solution is to redesign scope boundaries, pass request data as call parameters when appropriate, or use a mechanism that provides objects according to the proper scope. Do not simply remove `final` to swap references arbitrarily.

For dependencies holding resources such as sockets or connections, you must determine **who owns the responsibility of closing them**. The object using the dependency is not necessarily the owner of the resource: for example, a service receiving a `DataSource` usually does not close the entire connection pool after each request. In a plain Java application, the composition root can manage its own resources with `try-with-resources` if the resource type supports `AutoCloseable` and the scope is appropriate.

## 7. Constructor injection compared to other ways of providing dependencies

| Injection method | Mechanism | When it fits | Considerations |
| --- | --- | --- | --- |
| **Constructor injection** | Supplies dependencies at object creation | Required dependencies used throughout the lifecycle | A long constructor may indicate the class has too many responsibilities |
| Setter injection | Calls methods to set dependencies after creation | Configuration or mutability that is genuinely optional | Can leave the object in a partially configured state |
| Field injection | Framework or reflection assigns directly to fields | Some framework environments that support it | Hard to see requirements from the API; hard to instantiate directly in tests |
| Method parameter | Passes data or collaborators per invocation | Values that vary by operation/request | Cannot replace stable dependencies needed across the entire lifecycle |

There is no rule that every parameter must be placed in the constructor. **Stable, required dependencies of an object** typically belong in the constructor; **operation-specific data** such as `bookingId` and `amount` should go into `book(id, amount)`. If every call passes the exact same repository into `book(...)` while the service always needs it, that may be a sign to reconsider the design.

## 8. Common mistakes and how to avoid them

### 8.1. Passing `null` to represent "no dependency needed"

```java
BookingService service = new BookingService(repository, null);
```

This makes a required dependency ambiguous. If notification is truly optional, you can supply a **no-op** implementation (null object) when the contract allows it, or redesign the service role to explicitly express the business variant. Avoid scattering `if (notifier != null)` throughout the service if the notifier is a required part of the designed contract.

### 8.2. A constructor creating default dependencies itself

```java
// Should not be used as a default initialization path for a service needing DI.
BookingService() {
    this(new InMemoryBookingRepository(), new ConsoleBookingNotifier());
}
```

A no-argument constructor like this puts implementation selection decisions back inside the service. If convenient configuration is needed for a small application, place a factory or initialization code in the composition root. When genuinely supporting multiple constructors with distinct meanings, clarify invariants and initialization paths to avoid leaving a construction path that omits required dependencies.

### 8.3. A constructor with too many dependencies

A constructor accepting ten or fifteen collaborators is not a DI syntax error, but it is usually a signal that the class is handling too many responsibilities. Examine which groups of operations can be extracted into separate services or turned into a genuinely meaningful specialized component. Do not bundle all dependencies into a "`DependencyBag`" just to shorten the parameter list: doing so hides the class's real needs.

### 8.4. Circular dependencies through constructors

```text
ServiceA needs ServiceB
ServiceB needs ServiceA
```

If both constructors require a complete instance of the other, the composition root cannot instantiate them in normal sequential order. This is a sign to review responsibility boundaries, call directions, or extract part of the task into a third object. Some containers have lazy creation mechanisms, but that is not inherently a design fix.

### 8.5. Assuming constructor injection guarantees thread safety

`final` fields stabilize references, but a repository with a `HashMap` or internal counters can still suffer race conditions when accessed by multiple requests concurrently. You must choose implementations, synchronization mechanisms, and scopes appropriate to the execution model; DI does not replace concurrency design.

### 8.6. Using a service locator instead of declaring requirements

```java
// Sketch of an anti-pattern: the service looks up its own dependency from a global store.
repository = GlobalContainer.get(BookingRepository.class);
```

With this approach, the repository requirement does not appear in the constructor signature; the test environment must configure the global store, and missing-dependency errors tend to surface late. Constructor injection makes the service's inputs explicit. The snippet above only illustrates an anti-pattern, not standalone compilable code.

## 9. From plain Java to a DI container

As an application grows in component count, manually writing many `new` statements can become verbose. A DI container can take over creating instances, mapping interfaces to implementations, managing scopes, and invoking constructors according to configuration.

**What stays unchanged** is the design of `BookingService`:

```java
BookingService(BookingRepository repository, BookingNotifier notifier) {
    this.repository = Objects.requireNonNull(repository);
    this.notifier = Objects.requireNonNull(notifier);
}
```

In a plain Java application, `main` calls the constructor and passes the objects. With a DI container, the container can invoke that exact constructor after locating or creating the corresponding dependencies. A container helps **automate composition**, but it does not replace understanding what each class actually needs, why it needs it, and how long instances live. Learning to wire objects manually first helps you diagnose missing bindings, multiple implementations of the same type, or circular dependencies when using a container later.

## 10. Workflow for applying it in a new feature

1. **Define the class's responsibility**, for example `BookingService` only coordinates booking creation.
2. **List the required collaborators** the class must use; distinguish them from per-request data.
3. **Declare the constructor** taking the exact collaborators, store `private final` references when reassignment is not needed, and validate invalid values early.
4. **Select implementations in the composition root**, create appropriate instances, and pass them into constructors according to the object graph.
5. **Write unit tests using fakes** for dependencies at the boundary; use integration tests to verify real adapters and external resources.
6. **Verify scope/lifecycle** if a dependency holds state, is shared across threads, or requires resource disposal.

## 11. Practice exercises

**Exercise 1.** `InvoiceService` creates `new PdfExporter()` and `new EmailSender()` inside its constructor. Refactor it so the service receives `InvoiceExporter` and `MessageSender` via its constructor; the application startup code decides whether to use PDF and email or test implementations. *Hint:* each interface only needs to describe the business operation the service actually uses.

**Exercise 2.** Suppose `BookingService` also takes `String bookingId` in its constructor so that each service holds a booking ID. In an application serving multiple requests, does this design make sense? *Hint:* if a service instance is reused, the ID becomes fixed at creation time. Operation-specific data normally belongs in the parameters of `book(...)`, not as a stable dependency of the service.

**Exercise 3.** Why does `new Booking(id, amount)` inside `book(...)` not violate the constructor injection principle? *Guided answer:* `Booking` is business data that the service is creating; DI primarily separates the provision of collaborators and infrastructure that the service uses. When data creation becomes complex, a separate factory can be considered based on actual need.

**Exercise 4.** Modify `BookingServiceTest` so the notifier records the number of times it is called. Verify that after a successful `book(...)` call, `onCreated(...)` is called exactly once; after a call with `amount = -1`, neither the repository nor the notifier is called. That is how you verify behavior at dependency boundaries without using a framework.

Once you master constructor injection, you can read constructor signatures to understand a class's requirements, place implementation choices at the composition root, test independently in plain Java, and have a solid foundation for managing scope and lifecycle before moving to a DI container.

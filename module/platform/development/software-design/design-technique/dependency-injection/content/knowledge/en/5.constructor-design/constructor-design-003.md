# Storing Dependencies in `final` Fields in Proper Java Design

In the **Constructor Design** chapter of the **Dependency Injection** module, a foundational practice is **receiving required dependencies via the constructor and storing them in `private final` fields**. As a result, an object clearly exposes what it needs to operate and keeps those references fixed throughout its lifetime.

This rule is especially helpful when learning **Dependency Injection (DI)** and **Inversion of Control (IoC)** in plain Java: the consuming class cares only about the contracts of its dependencies, while the **composition root** decides which objects are instantiated and wired together. However, `final` has a precise meaning, specific limits, and cannot replace scope management, lifecycle management, or thread safety.

After this lesson, you will be able to:

- Write constructor injection for required dependencies using `private final`.
- Distinguish **a non-reassignable reference** from **an immutable object**.
- Establish invariants in the constructor, reject invalid arguments, and avoid objects in a missing-dependency state.
- Test a dependency-receiving class using fakes or in-memory adapters in plain Java.
- Choose `final` fields, local variables, or short-lived objects according to their proper responsibilities.
- Avoid confusing `final` with singletons, thread safety, and DI container lifecycle management.

## 1. Why Use `private final` for Required Dependencies?

Consider a car rental booking service that needs a pricing policy and a booking persistence port. If each service operation calls `new` on an adapter itself or exposes setters allowing dependencies to be swapped at any time, readers struggle to know when the object is ready to operate and when dependencies might be replaced.

Instead, the constructor receives all collaborators upfront:

```java
interface PricingPolicy {
    long calculate(long dailyRate, int days);
}

interface BookingRepository {
    void save(Booking booking);
}

final class BookingService {
    private final PricingPolicy pricingPolicy;
    private final BookingRepository repository;

    BookingService(PricingPolicy pricingPolicy, BookingRepository repository) {
        this.pricingPolicy = java.util.Objects.requireNonNull(
                pricingPolicy, "pricingPolicy");
        this.repository = java.util.Objects.requireNonNull(
                repository, "repository");
    }
    // Business methods use pricingPolicy and repository.
}
```

The abbreviated snippet above assumes `Booking` is already defined in the application. A **self-contained, compilable, runnable** example appears in section 4.

The two `private final` fields express a design decision:

| Element | Meaning |
| --- | --- |
| `private` | External code cannot directly access or modify the field; the class controls its own state |
| `final` | Each instance field must be assigned during object construction and cannot be reassigned via ordinary Java code afterward |
| Constructor parameters | Whoever creates the object must provide the needed collaborators from the start |
| `Objects.requireNonNull(...)` | Detects missing references early; failures occur at the wiring site rather than during business request execution |
| Types `PricingPolicy` / `BookingRepository` | The service depends on the contracts it uses, without coupling to instantiating a concrete implementation |

Using `final` **does not perform DI by itself**. DI comes from **supplying dependencies to the constructor from the outside**. `final` complements this by indicating that the supplied reference is a fixed part of the object.

## 2. Understanding `final` Semantics Correctly in Java

### 2.1. A `final` Field: Assigned Once, Does Not Automatically Make the Referenced Object Immutable

For a reference-typed instance field:

```java
private final BookingRepository repository;
```

Once validly assigned during initialization, the `repository` reference cannot be reassigned to another repository via normal statements:

```java
// Inside a method of the class owning the field:
// this.repository = anotherRepository; // Compile error: final field
```

Yet the repository object itself **can still mutate internally**. For example:

```java
private final java.util.List<String> bookingIds = new java.util.ArrayList<>();

void addBooking(String id) {
    bookingIds.add(id); // Valid: mutates List contents, does not reassign the reference.
}
```

Therefore, distinguish carefully:

- **Reference stability:** `final` keeps the field pointing to the same object after construction.
- **Object immutability:** the object itself does not allow observable state to change; this depends on the object's own design, not merely on `final`.
- **Concurrency safety:** multiple threads accessing stateful dependencies must be synchronized or designed thread-safe; `final` does not resolve data races by itself.

Similarly, a `final long dailyRate` field preserves that **primitive value**. With `final List<Booking>`, only the **reference to the List** cannot change, while elements can still be added or removed.

### 2.2. `final` Is Not Synonymous with `static final`

`private final PricingPolicy pricingPolicy` is a **per-instance** field of `BookingService`. Two service instances can hold two different pricing policies:

```java
BookingService serviceA = new BookingService(standardPolicy, repositoryA);
BookingService serviceB = new BookingService(promotionPolicy, repositoryB);
```

By contrast, `static final` belongs to the **class**, usually suited for true constants like `private static final int MAX_RETRIES = 3;`. Putting stateful adapters, connections, or configurable clients into `static final` can create hidden global dependencies that are hard to replace in tests and hard to lifecycle-manage. A DI container managing a singleton does not require fields inside the consumer to be `static` either.

### 2.3. Why Must Values Be Fully Assigned in the Constructor?

A `final` instance field not initialized at declaration must be assigned exactly once along **every path that completes the constructor normally**. The compiler enforces this property:

```java
final class InvalidService {
    private final PricingPolicy policy;

    // Compile error: variable policy might not have been initialized.
    // InvalidService() { }
}
```

This helps avoid a "created but not yet configured" state. However, `final` does not forbid assigning `null`; that is why the constructor still needs input validation. `Objects.requireNonNull` is unnecessary for primitives; those values should be validated against their valid domain (`maxDays > 0`, `dailyRate > 0`, etc.).

### 2.4. Java Memory Model Guarantees Have Limits

The Java Memory Model provides **special initialization guarantees for `final` fields** if the object is properly constructed. The crucial condition is **not letting the `this` reference escape to other code before the constructor completes**. For example, registering a listener or starting a thread that accesses `this` inside the constructor can expose a partially constructed object.

Do not infer that "all `final` fields make the entire object graph thread-safe." This guarantee does not make mutable internal state inside `BookingRepository` immutable, does not make adding to an `ArrayList` safe across threads, and does not replace synchronization or resource management. In practice, finish construction before publishing the object to the application and choose an appropriate safe sharing strategy.

## 3. Rules for Choosing `final` Fields in Constructor Design

When designing a DI-receiving class, classify data before adding fields:

| Data needed | How to store? | Reason |
| --- | --- | --- |
| Required collaborators like `PricingPolicy`, `BookingRepository` | `private final`, provided via constructor | Every method needs a stable dependency |
| Immutable configuration objects like `BookingSettings` | Usually `private final` | Values are selected and validated when creating the service |
| Customer ID, rental days, per-call details | Method parameters and local variables | Avoid mixing per-request data into shared state |
| Resources opened/closed per operation like transactions or streams | Open/close in appropriate scope, often via port/factory | Do not bind a short-lived resource to the entire service lifecycle |
| State that genuinely changes over time | Create mutable fields only when needed, with clear invariants and synchronization | `final` does not replace state design |
| Optional dependencies | Model default policies or optional capabilities explicitly | Avoid ambiguous `null` forcing multiple methods to check |

Practical rule: **dependencies an object needs across its entire lifetime** are usually good candidates for `private final`. **Data that varies per request** should generally stay in method scope, not become a service field.

## 4. Plain Java Example: Constructor Injection with `private final`

The following complete example simulates a car rental booking workflow:

1. `BookingService` receives a pricing policy, persistence port, notification port, and settings.
2. All required dependencies are stored in `private final` fields.
3. Customer data and day count exist only during the `book(...)` call, not stored on the service.
4. `main` serves as the **composition root**, choosing concrete implementations and building the object graph.
5. A plain Java check replaces real adapters with fakes/in-memory implementations to test behavior.

Save all of the following into `FinalDependenciesDemo.java`. Compiles and runs on **Java 11 or later**:

```bash
javac FinalDependenciesDemo.java
java FinalDependenciesDemo
```

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public class FinalDependenciesDemo {
    // Business contract: compute total price from daily rate and number of days.
    interface PricingPolicy {
        long total(long dailyRate, int days);
    }

    static final class StandardPricing implements PricingPolicy {
        @Override
        public long total(long dailyRate, int days) {
            if (dailyRate <= 0 || days <= 0) {
                throw new IllegalArgumentException("Invalid pricing input");
            }
            return Math.multiplyExact(dailyRate, days);
        }
    }

    static final class WeeklyDiscountPricing implements PricingPolicy {
        @Override
        public long total(long dailyRate, int days) {
            if (dailyRate <= 0 || days <= 0) {
                throw new IllegalArgumentException("Invalid pricing input");
            }
            long gross = Math.multiplyExact(dailyRate, days);
            return days >= 7 ? gross - gross / 10 : gross;
        }
    }

    // Configuration values validated immediately upon construction.
    static final class BookingSettings {
        final long dailyRate;
        final int maxDays;

        BookingSettings(long dailyRate, int maxDays) {
            if (dailyRate <= 0 || maxDays <= 0) {
                throw new IllegalArgumentException("Invalid booking settings");
            }
            this.dailyRate = dailyRate;
            this.maxDays = maxDays;
        }
    }

    // Per-booking data, created anew for each invocation.
    static final class Booking {
        final String customerId;
        final int days;
        final long totalPrice;

        Booking(String customerId, int days, long totalPrice) {
            this.customerId = Objects.requireNonNull(customerId);
            this.days = days;
            this.totalPrice = totalPrice;
        }
    }

    // Infrastructure ports: service does not depend on concrete adapter types.
    interface BookingRepository {
        void save(Booking booking);
    }

    interface BookingNotifier {
        void bookingConfirmed(Booking booking);
    }

    // Simple in-memory adapter for demonstration and single-threaded testing.
    static final class InMemoryBookingRepository implements BookingRepository {
        private final List<Booking> saved = new ArrayList<>();

        @Override
        public void save(Booking booking) {
            saved.add(Objects.requireNonNull(booking));
        }

        int size() {
            return saved.size();
        }
    }

    static final class ConsoleBookingNotifier implements BookingNotifier {
        @Override
        public void bookingConfirmed(Booking booking) {
            System.out.println("Confirmed for " + booking.customerId);
        }
    }

    // Consumer declares all required dependencies with private final.
    static final class BookingService {
        private final PricingPolicy pricing;
        private final BookingRepository repository;
        private final BookingNotifier notifier;
        private final BookingSettings settings;

        BookingService(
                PricingPolicy pricing,
                BookingRepository repository,
                BookingNotifier notifier,
                BookingSettings settings) {
            this.pricing = Objects.requireNonNull(pricing, "pricing");
            this.repository = Objects.requireNonNull(repository, "repository");
            this.notifier = Objects.requireNonNull(notifier, "notifier");
            this.settings = Objects.requireNonNull(settings, "settings");
        }

        Booking book(String customerId, int days) {
            if (customerId == null || customerId.isBlank()) {
                throw new IllegalArgumentException("Customer ID required");
            }
            if (days < 1 || days > settings.maxDays) {
                throw new IllegalArgumentException("Invalid number of days");
            }

            // Local variables: do not store request state on the service.
            long amount = pricing.total(settings.dailyRate, days);
            Booking booking = new Booking(customerId, days, amount);
            repository.save(booking);
            notifier.bookingConfirmed(booking);
            return booking;
        }
    }

    public static void main(String[] args) {
        // Composition root: select and wire dependencies outside the service.
        BookingSettings settings = new BookingSettings(200_000L, 30);
        PricingPolicy pricing = new WeeklyDiscountPricing();
        InMemoryBookingRepository repository = new InMemoryBookingRepository();
        BookingNotifier notifier = new ConsoleBookingNotifier();
        BookingService service =
                new BookingService(pricing, repository, notifier, settings);

        Booking booking = service.book("KH-001", 7);
        if (booking.totalPrice != 1_260_000L || repository.size() != 1) {
            throw new AssertionError("Unexpected booking result");
        }
        System.out.println("Total price: " + booking.totalPrice + " VND");

        checkWithFakes();
    }

    static void checkWithFakes() {
        // Each test creates its own dependencies; no real database/email needed.
        BookingSettings settings = new BookingSettings(100_000L, 10);
        InMemoryBookingRepository repository = new InMemoryBookingRepository();
        List<Booking> notified = new ArrayList<>();
        BookingNotifier fakeNotifier = notified::add;
        BookingService service = new BookingService(
                new StandardPricing(), repository, fakeNotifier, settings);

        Booking booking = service.book("TEST-01", 2);
        if (booking.totalPrice != 200_000L
                || repository.size() != 1
                || notified.size() != 1
                || notified.get(0) != booking) {
            throw new AssertionError("Dependency injection test failed");
        }

        try {
            new BookingService(null, repository, fakeNotifier, settings);
            throw new AssertionError("Expected constructor to reject null");
        } catch (NullPointerException expected) {
            // Missing dependency errors can be verified right at construction time.
        }
        System.out.println("Plain Java: PASS");
    }
}
```

Expected output:

```text
Confirmed for KH-001
Total price: 1260000 VND
Plain Java: PASS
```

With 7 rental days, a daily rate of `200_000` VND/day, and a 10% discount, the result is `7 × 200_000 × 90% = 1_260_000` VND. The `checkWithFakes` method uses `StandardPricing` and `fakeNotifier` to verify substitutability right at the **constructor**, without a container. The `notified.get(0) == booking` check confirms the fake received the exact booking instance.

This is an example of storing dependencies, not a full transaction simulation. In a real application, cases where `repository.save` succeeds while `notifier.bookingConfirmed` fails need explicit handling (such as an outbox), rather than treating DI or `final` as an automatic solution.

## 5. Separating Object Creation From Object Usage

In the example, source-level dependency direction and wiring behavior can be illustrated as follows:

```mermaid
flowchart TB
    Root["main: composition root"]
    Service["BookingService<br/>private final: pricing, repository, notifier, settings"]
    Policy["PricingPolicy"]
    Repo["BookingRepository"]
    Notify["BookingNotifier"]
    Settings["BookingSettings"]
    PriceImpl["WeeklyDiscountPricing / StandardPricing"]
    RepoImpl["InMemoryBookingRepository"]
    NotifyImpl["ConsoleBookingNotifier / fake notifier"]

    Root -->|"new + pass via constructor"| Service
    Root --> PriceImpl
    Root --> RepoImpl
    Root --> NotifyImpl
    Root --> Settings
    Service --> Policy
    Service --> Repo
    Service --> Notify
    Service --> Settings
    PriceImpl -. "implements" .-> Policy
    RepoImpl -. "implements" .-> Repo
    NotifyImpl -. "implements" .-> Notify
```

**Dependency Injection** is about an object *receiving dependencies from outside*. **Inversion of Control** is the broader idea: the service does not decide the process of creating and connecting collaborators itself. When `BookingService` takes `PricingPolicy` and `BookingRepository` via its constructor, the composition root can pick implementations without modifying the service.

Note three distinct decisions:

- **Choosing dependencies:** `main` instantiates `WeeklyDiscountPricing` or `StandardPricing`.
- **Passing dependencies:** the constructor provides the chosen objects to `BookingService`.
- **Retaining references:** `private final` fields prevent the service from reassigning to other dependencies after initialization.

Adding a DI container later mainly helps with **declarative configuration and automatic wiring**, and can manage scopes and lifecycles; the container itself does not make `final` fields appear automatically, nor does it turn stateful adapters thread-safe.

## 6. Why Is a Constructor Better Than Setters for Required Dependencies?

Consider this design:

```java
class FragileService {
    private BookingRepository repository;

    void setRepository(BookingRepository repository) {
        this.repository = repository;
    }

    void run(Booking booking) {
        repository.save(booking); // Possible NullPointerException if setter is forgotten.
    }
}
```

`FragileService` can be created without all dependencies; the object passes through states of "unwired", "wired", and potentially "repository swapped." If the repository is **required throughout its lifetime**, those intermediate states have no business meaning.

With constructor injection:

```java
class CompleteService {
    private final BookingRepository repository;

    CompleteService(BookingRepository repository) {
        this.repository = Objects.requireNonNull(repository);
    }
}
```

Every successfully constructed instance holds a non-null repository reference. **Setter injection** still has legitimate uses when dependencies genuinely need to change after initialization, but that decision should be explicit and state transitions safely managed; it should not be used by default merely to avoid a multi-parameter constructor.

If a constructor has too many dependencies, re-examine the class's responsibilities instead of hiding the dependency list with field injection or a service locator. A long constructor often suggests the consumer is doing several unrelated jobs.

## 7. Design Scenarios to Consider

### 7.1. Dependencies Can Be Mutable Even When Fields Are `final`

In the example, `InMemoryBookingRepository.saved` has type `List<Booking>` and is mutable. The `saved` reference field is `final`, yet the `ArrayList` still accepts new elements. This structure fits **single-threaded demonstration** and is not automatically safe when multiple threads write concurrently.

If `BookingService` is shared across multiple requests, the dependencies it holds must also be suitable for that usage pattern. Adapters holding mutable state may require synchronization, thread-safe data structures, or a different lifecycle. Do not inspect only whether the consumer's fields are `final`.

### 7.2. Do Not Hold Request Data in Shared Fields

A risky design:

```java
class SharedBookingService {
    private final BookingRepository repository;
    private String currentCustomerId; // Per-request state in a shared service.

    SharedBookingService(BookingRepository repository) {
        this.repository = Objects.requireNonNull(repository);
    }
}
```

Two threads can overwrite each other's `currentCustomerId`. Usually `customerId` should be passed as a method parameter and temporary data kept in local variables. Put state on an instance only if the service is designed to be stateful with explicit lifecycle and synchronization policies.

### 7.3. Short-Lived Resources Should Not Be Held in the Wrong Lifecycle

A database connection or transaction typically has a lifecycle tied to an operation or request. You should not put a non-thread-safe connection into a `final` field of a singleton service and share it across every call. Instead, inject a suitable `DataSource`/repository and let the adapter manage acquiring, returning, and closing connections in the proper scope.

A `final` field can hold a long-lived **factory** or **pool**, while the actual resource is acquired and closed per operation. Choosing scope and resource ownership matters more than applying `final` mechanically.

### 7.4. Configuration That Changes at Runtime

`private final BookingSettings settings` holds a reference to the same object. If pricing tables must update dynamically, there are at least two design options depending on requirements:

- Create an **immutable configuration snapshot** for each operation to use consistently throughout a transaction.
- Inject a **provider/service** with a contract to read current configuration, then fetch a snapshot at the start of the method.

Do not silently mutate fields of a shared configuration object without defining synchronization and consistency mechanisms. Nor should configuration values hide business logic: prices determined by dynamic data may need a dedicated business lookup service.

### 7.5. Interaction with Inheritance and Callbacks

Avoid calling overridable methods or publishing `this` to listeners/threads inside a constructor. A subclass might not be fully initialized when the callback runs, even if superclass fields are assigned. Structuring around **composition** with constructor-supplied collaborators is usually easier to control than wiring through constructor chains with side effects.

### 7.6. `final` Fields with Immutable Objects and Java `record`

For simple immutable configuration values, Java 16 and later can use `record`:

```java
record BookingSettings(long dailyRate, int maxDays) {
    BookingSettings {
        if (dailyRate <= 0 || maxDays <= 0) {
            throw new IllegalArgumentException("Invalid booking settings");
        }
    }
}
```

Record components are stored in compiler-generated `private final` instance fields. Still, if a record component is a mutable `List`, the record does **not automatically become deeply immutable**; defensive copying and choosing appropriate types remain necessary. The Java 11 example in section 4 avoids records so it runs easily in common Java learning environments.

## 8. Common Mistakes and How to Fix Them

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Having `final` fields while instantiating adapters with `new` inside the consumer | Hard to swap adapters in tests; consumer still decides creation mechanism | Receive adapters via constructor; call `new` only in the composition root |
| Storing required dependencies in regular fields and using setters | Instances can exist unready or be swapped unexpectedly | Constructor injection and `private final` |
| Assigning `null` to a `final` field | `final` does not guarantee non-null; failures occur late | Validate in the constructor with `Objects.requireNonNull` |
| Using `public final` for dependencies | Clients access directly, reducing encapsulation | Use `private final`, expose needed behavior through methods |
| Using `static final` for all services | Creates global state and makes testing and resource management difficult | Let the composition root manage instances and inject via constructor |
| Assuming `final Repository` implies thread-safe database access | Prone to race conditions or connection errors | Evaluate adapter thread safety and scope |
| Placing per-request data into singleton fields | Data leaks and contention between requests | Method parameters, local variables, or per-request objects |
| Thinking multi-parameter constructors must be hidden with container lookup | Dependencies become implicit and harder to test | Review responsibilities; group truly cohesive concepts |

## 9. Self-Check Practice

**Exercise 1 — Distinguish reference immutability.** Given the code:

```java
private final List<String> messages = new ArrayList<>();
```

Which is valid: `messages = new ArrayList<>()`, `messages.add("ok")`, or both?

*Hint:* `add` is valid because it does not reassign the reference. Reassigning `messages` is invalid once the `final` field has been initialized.

**Exercise 2 — Required dependencies.** An `InvoiceService` class needs `TaxPolicy` and `InvoiceRepository` to run. Write a complete constructor and two `private final` fields, rejecting `null` right in the constructor.

*Hint:*

```java
final class InvoiceService {
    private final TaxPolicy taxPolicy;
    private final InvoiceRepository repository;

    InvoiceService(TaxPolicy taxPolicy, InvoiceRepository repository) {
        this.taxPolicy = Objects.requireNonNull(taxPolicy);
        this.repository = Objects.requireNonNull(repository);
    }
}
```

`TaxPolicy` and `InvoiceRepository` here are assumed contracts for the exercise.

**Exercise 3 — Swapping implementations.** You need to switch from `StandardPricing` to `WeeklyDiscountPricing` without editing `BookingService`. Where do you make the change?

*Hint:* The composition root instantiates the new policy and passes it into the constructor of a new `BookingService`. A `final` field in an existing instance is not reassigned.

**Exercise 4 — Scope.** `BookingService` has four `final` fields and is registered as a singleton. `BookingRepository` holds a mutable `ArrayList` without synchronization. Can you conclude the entire service is thread-safe?

*Hint:* No. You must examine the concurrent behavior of each dependency, shared data, and lifecycle policy. `final` only locks field reassignment.

**Exercise 5 — Designing request data.** A singleton service stores `customerId` into a field on every call. Choose a safer approach.

*Hint:* Use method parameters and local variables; do not keep the current request's `customerId` in a field of a shared service.

## 10. Checklist Before Finalizing a Constructor

- Do all **required dependencies** appear explicitly as constructor parameters?
- Are references that must remain stable over the instance lifecycle declared `private final`?
- Does the constructor reject `null` and invalid configuration at creation time?
- Does the class directly instantiate adapters, read environment variables, or call a container/service locator inside business logic? If so, move that to the composition root.
- Is per-request data kept in parameters/local variables, separated from shared state?
- Do dependency lifecycles match the consumer's lifecycle? Are resources and thread-safety concerns identified?
- Can you instantiate the service in plain Java with fake/in-memory adapters and verify behavior without starting a DI container?

Storing required collaborators in **`private final`** fields makes constructor design readable, catches wiring errors early, and keeps dependency references stable. Combined with **constructor injection**, a **composition root**, separation of per-request data, and scope/lifecycle management, this forms a solid foundation before using a DI container. Always remember the core limit: **`final` prevents reassigning the field; it does not automatically make dependency objects immutable or thread-safe**.

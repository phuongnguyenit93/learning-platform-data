# Business, Infrastructure, and Configuration Dependencies

In the **Dependency Model** chapter of Dependency Injection (DI), recognizing *what an object depends on* is just as important as knowing *how to pass dependencies in*. DI and Inversion of Control (IoC) help separate code that **uses** a dependency from code that **creates and wires** it. To apply them properly, you first need to distinguish three common roles: **business**, **infrastructure**, and **configuration**.

After this lesson, you will be able to classify dependencies in a processing flow, draw boundaries between rules and technical details, use constructor injection in plain Java, place wiring at the *composition root*, and reason about each object's scope and lifecycle.

## 1. Classification by Responsibility

A class `A` depends on `B` when `A` needs behavior or data provided by `B` to perform its work. A dependency can appear as a constructor parameter, method call, configuration value, or direct instantiation with `new`. The classification below is based on the dependency's **responsibility**, not merely its class name, package, or whether it has an interface.

| Dependency kind | Identifying question | Example in a car rental booking app | Reason to separate |
| --- | --- | --- | --- |
| **Business** (*business dependency*) | "Which rule or decision determines the business outcome?" | `PricingPolicy` calculates long-term rental discounts; `EligibilityPolicy` decides if a customer is eligible to rent | Rules can change independently and need to be tested against business scenarios |
| **Infrastructure** (*infrastructure dependency*) | "Which technical mechanism does the app use to store, send, access, or integrate?" | `JdbcBookingRepository`, `EmailBookingNotifier`, HTTP client, queue system | Allows swapping databases, delivery channels, or external services without rewriting the business flow |
| **Configuration** (*configuration dependency*) | "Which values are chosen at deployment/startup to tune behavior?" | Daily rental price, maximum rental days, service endpoint, timeout | Centralizes value sources, validates them, and avoids hardcoding or scattered environment-variable reads |

**The three groups are not completely disjoint.** For example, "do not allow rentals exceeding 30 days" is a **business constraint**; the number `30` may come from **configuration**. `PricingPolicy` still owns applying the rule, while `BookingSettings` merely supplies input values. Similarly, `BookingRepository` can be an abstract **port** defined by the application layer, even though actual persistence is handled by an **infrastructure adapter**.

### 1.1. Business Dependencies

These are components expressing domain-specific policies, rules, or algorithms: calculating prices, allocating quotas, checking eligibility, or applying promotions. They are often modeled as pure functions, policy objects, or domain services.

For instance, the rule "rentals of 7 days or more get a 10% discount" belongs to `PricingPolicy`. Choosing `WeeklyDiscountPricing` vs. `SeasonalPricing` is a choice of **business behavior**. Not every rule needs an interface: only introduce an abstraction when there is a need for substitution, clear variants, or isolation in testing.

### 1.2. Infrastructure Dependencies

These are components that interact with the outside world or provide technical mechanisms: databases, files, email, HTTP, caches, or the system clock. They typically involve I/O, network errors, state, or resources requiring management.

The application layer can call `BookingRepository.save(...)` without knowing whether the underlying implementation writes to PostgreSQL, memory, or a remote service. The `BookingRepository` interface is the **contract the business flow needs**; `JdbcBookingRepository` is the **infrastructure detail**. Do not confuse "having an interface" with "proper separation": if the interface exposes `Connection`, `ResultSet`, or HTTP status codes, the boundary still depends on the underlying technology.

### 1.3. Configuration Dependencies

Configuration is typically **data** rather than a service. For example, `BookingSettings(maxDays, pricePerDay)` is an immutable object holding values that have already been read and validated. Business code only receives this object rather than calling `System.getenv` or reading config files in scattered places.

Do not push every constant into configuration. A business decision still needs review, testing, and clear ownership even when its thresholds are configurable. Likewise, do not bundle passwords, tokens, and all environment variables into a single "config object" passed to every class: provide only the values a class actually needs and protect secrets according to system policy.

## 2. Seeing All Three Dependency Kinds in One Flow

Suppose an application has a **car rental booking** use case:

1. Check that the number of rental days is within the allowed limit.
2. Calculate the total price under the 7-day-or-more discount policy.
3. Save the booking information.
4. Send a confirmation notification.

If `BookingService` wrote the pricing formula itself, created a JDBC connection, read environment variables, and sent emails all at once, the class would change for too many reasons. Constructor injection lets us move object creation outside and keep the flow receiving only the dependencies it needs.

```mermaid
flowchart TB
    Root["main(): composition root"]
    Service["BookingService<br/>Coordinates use case"]
    Policy["PricingPolicy<br/>Business rule"]
    Repo["BookingRepository<br/>Storage port"]
    Notify["BookingNotifier<br/>Notification port"]
    Settings["BookingSettings<br/>Configuration values"]
    PriceImpl["WeeklyDiscountPricing"]
    RepoImpl["InMemory / JDBC adapter"]
    NotifyImpl["Console / Email adapter"]

    Root --> Service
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

Solid arrows from `BookingService` to interfaces/values indicate **source-code dependencies**. `main` creates the implementations and passes them into the service, forming the **runtime object graph**. This is the intersection of DI (supplying objects from outside) and IoC (the service does not decide how dependencies are instantiated).

## 3. Plain Java Example: Constructor Injection and Composition Root

The following example uses Java 11 or later, saved in a single file `DependencyKindsDemo.java` and run with `javac DependencyKindsDemo.java`, then `java DependencyKindsDemo`. `InMemoryBookingRepository` and `ConsoleBookingNotifier` are illustrative adapters requiring no framework or DI container.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public class DependencyKindsDemo {
    // Business: contract for price calculation.
    interface PricingPolicy {
        long quote(int days);
    }

    static final class WeeklyDiscountPricing implements PricingPolicy {
        private final long pricePerDay;

        WeeklyDiscountPricing(long pricePerDay) {
            if (pricePerDay <= 0) {
                throw new IllegalArgumentException("pricePerDay must be positive");
            }
            this.pricePerDay = pricePerDay;
        }

        @Override
        public long quote(int days) {
            if (days <= 0) {
                throw new IllegalArgumentException("days must be positive");
            }
            long gross = Math.multiplyExact(pricePerDay, days);
            return days >= 7 ? gross - gross / 10 : gross;
        }
    }

    // Business data.
    static final class Booking {
        final String customerId;
        final int days;
        final long totalPrice;

        Booking(String customerId, int days, long totalPrice) {
            this.customerId = customerId;
            this.days = days;
            this.totalPrice = totalPrice;
        }
    }

    // Ports needed by the use case; implementations are infrastructure details.
    interface BookingRepository {
        void save(Booking booking);
    }

    interface BookingNotifier {
        void booked(Booking booking);
    }

    static final class InMemoryBookingRepository implements BookingRepository {
        final List<Booking> saved = new ArrayList<>();

        @Override
        public void save(Booking booking) {
            saved.add(booking);
        }
    }

    static final class ConsoleBookingNotifier implements BookingNotifier {
        @Override
        public void booked(Booking booking) {
            System.out.println("Da xac nhan dat thue cho " + booking.customerId);
        }
    }

    // Configuration: immutable value, validated once at creation.
    static final class BookingSettings {
        final int maxDays;
        final long pricePerDay;

        BookingSettings(int maxDays, long pricePerDay) {
            if (maxDays <= 0 || pricePerDay <= 0) {
                throw new IllegalArgumentException("Invalid booking settings");
            }
            this.maxDays = maxDays;
            this.pricePerDay = pricePerDay;
        }
    }

    // Application service receives all dependencies via constructor.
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
            this.pricing = Objects.requireNonNull(pricing);
            this.repository = Objects.requireNonNull(repository);
            this.notifier = Objects.requireNonNull(notifier);
            this.settings = Objects.requireNonNull(settings);
        }

        Booking book(String customerId, int days) {
            if (customerId == null || customerId.isBlank()) {
                throw new IllegalArgumentException("Customer ID is required");
            }
            if (days < 1 || days > settings.maxDays) {
                throw new IllegalArgumentException("Days out of allowed range");
            }

            Booking booking = new Booking(customerId, days, pricing.quote(days));
            repository.save(booking);
            notifier.booked(booking);
            return booking;
        }
    }

    // Composition root: where implementations and values are chosen.
    public static void main(String[] args) {
        BookingSettings settings = new BookingSettings(30, 350_000L);
        PricingPolicy pricing = new WeeklyDiscountPricing(settings.pricePerDay);
        BookingRepository repository = new InMemoryBookingRepository();
        BookingNotifier notifier = new ConsoleBookingNotifier();
        BookingService service =
                new BookingService(pricing, repository, notifier, settings);

        Booking result = service.book("KH-01", 7);
        System.out.println("Tong tien: " + result.totalPrice + " VND");
        verifyWithoutContainer();
    }

    // Verify behavior with plain Java and substitute dependencies.
    static void verifyWithoutContainer() {
        BookingSettings settings = new BookingSettings(10, 1_000L);
        InMemoryBookingRepository fakeRepository = new InMemoryBookingRepository();
        List<Booking> notifications = new ArrayList<>();
        BookingNotifier fakeNotifier = booking -> notifications.add(booking);

        BookingService service = new BookingService(
                new WeeklyDiscountPricing(settings.pricePerDay),
                fakeRepository,
                fakeNotifier,
                settings);

        Booking result = service.book("KH-TEST", 7);
        if (result.totalPrice != 6_300L
                || fakeRepository.saved.size() != 1
                || notifications.size() != 1) {
            throw new AssertionError("Unexpected booking result");
        }
        System.out.println("Kiem thu Java thuan: PASS");
    }
}
```

With 7 days and `350_000` VND/day, the gross total is `2_450_000` VND; after a 10% discount it is **2_205_000 VND**. In the simple check, `1_000` VND/day for 7 days yields **6_300 VND**. We verify the calculation, persistence behavior, and notification behavior without starting a database, email server, or DI container.

This is a minimal example to clarify dependencies. A real system needs to consider transactions, the case where saving succeeds but sending a notification fails, retries/outbox, booking identifiers, concurrency, and an appropriate monetary representation. Those responsibilities should not be hidden behind a `new` call inside `BookingService`.

### Why Does Each Object Sit Where It Does?

| Component | Role | When does it change? |
| --- | --- | --- |
| `WeeklyDiscountPricing` | Pricing policy implementation (business) | Discount conditions or calculation formula change |
| `BookingRepository` and `BookingNotifier` | Ports describing behaviors needed by the use case | Use case's persistence or notification needs change |
| `InMemoryBookingRepository`, `ConsoleBookingNotifier` | Infrastructure adapters | Storage mechanism, notification channel, or protocol changes |
| `BookingSettings` | Configuration value object | Day limits or chosen price rates differ |
| `BookingService` | Coordinates execution order | Booking workflow changes |
| `main` | Composition root | Need to swap implementations, select configuration, or adjust object lifecycles |

The most important part is that `BookingService` **does not know** `InMemoryBookingRepository` or `ConsoleBookingNotifier`. When bringing real adapters into the system, you simply wire a new implementation satisfying the same contract at the composition root, provided the contract's behavior and invariants are preserved.

## 4. Where Is Configuration Passed In?

In the example, `main` uses direct literal values so learners can focus on the dependency diagram. When you have config files or environment variables, read and convert them in the startup region:

```java
// Example placed in the composition root, before creating BookingService:
String rawMaxDays = System.getenv().getOrDefault("BOOKING_MAX_DAYS", "30");
String rawDailyPrice = System.getenv().getOrDefault("BOOKING_DAILY_PRICE", "350000");

BookingSettings settings = new BookingSettings(
        Integer.parseInt(rawMaxDays),
        Long.parseLong(rawDailyPrice));
PricingPolicy pricing = new WeeklyDiscountPricing(settings.pricePerDay);
```

If configuration data is invalid, the application should fail clearly at startup rather than letting a booking request fail unexpectedly later. When price sources vary by customer, season, or timestamp, that price may become **business data to be looked up** through a dedicated port, no longer a fixed configuration value. Base your decision on the data's origin and lifecycle.

## 5. Dependency Model and Dependency Direction

A common way to organize this is:

- **Domain/application** defines required behaviors, rules, and ports expressed in business language.
- **Infrastructure** implements those ports to work with databases, HTTP, message brokers, or third parties.
- **Composition root** knows both sides and builds the actual objects.

From a source-code perspective, `BookingService` points to `BookingRepository`, not `JdbcBookingRepository`. From a runtime perspective, a `JdbcBookingRepository` instance is passed into `BookingService`. This is one way of applying the **Dependency Inversion Principle (DIP)** together with **Dependency Injection (DI)**:

**DIP** is the principle of aligning dependency direction toward appropriate contracts; **DI** is the technique of passing dependencies from outside; **IoC** is the broader idea of moving control over creating and connecting components out of the consuming code. The three concepts are related, not synonymous.

Some signs of poorly drawn boundaries:

```java
class BadBookingService {
    void book(int days) {
        int maxDays = Integer.parseInt(System.getenv("BOOKING_MAX_DAYS"));
        // new JdbcBookingRepository(...).save(...);
        // new EmailClient(...).send(...);
        // Reads config, creates adapters, and evaluates rules all here.
    }
}
```

This style forces tests to configure environment variables, databases, and email even when only verifying pricing policy. When you spot it, identify which part is the rule, which part is the adapter, and which part is input values, then move instantiation to the composition root.

## 6. Dependency Scope and Lifecycle

After classifying **roles**, ask how long **each instance lives**. These are two distinct decisions:

| Object | Suggested lifecycle | What to watch out for |
| --- | --- | --- |
| Immutable `BookingSettings` | One instance at startup, shared if config does not change | When dynamic config is needed, define update mechanisms and consistency |
| `WeeklyDiscountPricing` holding no per-request state | Can be reused | Avoid storing customer/request data in shared fields |
| `BookingService` holding no per-call state | Can be reused when all dependencies are safe | Share only after verifying thread safety of its dependencies |
| `Booking` | New value created per booking | Do not turn data from different requests into global state |
| Repository/database adapter | According to adapter design, connection pool, or transaction | Manage resource closing, connections, and concurrency; do not assume one connection for all threads |

For example, `InMemoryBookingRepository` containing an `ArrayList` works for a single-threaded demo, but is **not safe when multiple threads write concurrently**. When swapping to a real implementation, appropriate lifecycle and synchronization policies are needed. A DI container can support scopes like singleton/request/prototype, but it does not automatically make a stateful object thread-safe.

## 7. Design Principles and Common Mistakes

1. **Inject required dependencies via constructor.** Every `BookingService` instance is always created with complete contracts and valid configuration. Avoid field injection for mandatory requirements if you want easily observable invariants.
2. **Pass the exact type the consumer needs.** `BookingService` needs `BookingRepository`, not `DataSource`, `EntityManager`, or the entire "ApplicationContext".
3. **Do not instantiate adapters inside consumers.** `new JdbcBookingRepository(...)` or `new HttpClient(...)` scattered in use cases increases coupling.
4. **Do not hide dependencies behind a service locator.** Calling `Container.get(BookingRepository.class)` inside `BookingService` still forces the service to look up its dependency at runtime; the constructor no longer reveals actual requirements.
5. **Do not overuse interfaces or containers.** A simple, stable algorithm can be a plain class; plain Java with `new` at the composition root is enough to practice DI.
6. **Do not turn configuration into a global data store.** Pass the few needed values, or a narrowly scoped config object, so tests can easily construct edge cases and avoid implicit dependencies.
7. **Maintain consistency across I/O operations.** If a use case saves data and then sends an email, decide how an email failure affects the transaction; DI clarifies boundaries, it does not automatically solve distributed failures.

## 8. Self-Check

**Scenario 1.** A `RefundService` uses `RefundPolicy` to calculate the refund amount, `PaymentGateway` to call the payment provider, and `RefundSettings` to read the allowed refund window. Classify each dependency.

**Suggested answer:** `RefundPolicy` is business; `PaymentGateway` is a port toward an infrastructure adapter; `RefundSettings` is configuration. The refund window can be a parameter of the business policy, even though its value comes from configuration.

**Scenario 2.** A class calls `LocalDate.now()` to decide whether a customer is overdue on payment. What should change so the exact due-date boundary can be tested?

**Suggested answer:** Inject `java.time.Clock` or an appropriate time port via the constructor; the composition root supplies `Clock.systemDefaultZone()`, while tests supply `Clock.fixed(...)`. Reading the time is a technical dependency; the "overdue" rule remains business logic.

**Scenario 3.** The system switches from email to push notifications, while booking confirmation logic stays the same. Where do you expect to make changes?

**Suggested answer:** Replace the adapter implementing `BookingNotifier` and the wiring in the composition root. `BookingService` does not need edits if the contract still accurately expresses the booking confirmation need.

## 9. Checklist When Analyzing a New Use Case

Before adding a new constructor or introducing a DI container to a project, answer:

- Which rule determines the business outcome, and does that rule need a swappable policy?
- Which I/O operations, external services, or resources should sit behind a port?
- Which values come from deployment time, and where should they be parsed/validated?
- Who creates each object, who owns each resource, and within what scope does each instance live?
- Can the use case be instantiated with fake/in-memory adapters to verify valid, invalid, and error cases without real infrastructure?

When the three kinds of dependencies are identified by responsibility, **constructor injection** clearly exposes each class's requirements, the **composition root** takes charge of wiring, and testing in **plain Java** becomes straightforward. This is a solid foundation before scaling up to DI containers like Spring or CDI.

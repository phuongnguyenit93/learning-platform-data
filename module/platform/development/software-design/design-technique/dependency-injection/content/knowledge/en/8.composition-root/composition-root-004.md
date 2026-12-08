# Separating Configuration by Module While Keeping a Clear Coordination Point

In the **Composition Root** chapter of the **Dependency Injection** module, a common question as applications grow is: *Each module has dozens of its own dependencies—should we put every instantiation statement inside one gigantic `main` method?* The answer is **you can split configuration and internal wiring by module, while still keeping one application-level coordination point responsible for choosing and connecting the modules**.

The **composition root** is the startup region where the application decides which implementations to use, creates the needed objects, wires dependencies, and organizes their lifecycles. A composition root can consist of multiple helper functions or files; the "single" property here means **one place with clear coordination responsibility**, not one class holding every single `new` line.

This aligns with the goals of **Dependency Injection (DI)** and **Inversion of Control (IoC)**: separating code that **uses** collaborators from code that **creates and wires** objects. This lesson uses **constructor injection**, plain Java, per-module configuration objects, and small assembly functions before scaling up to a DI container.

After this lesson, you will be able to:

- Distinguish between **module configuration**, **internal module wiring**, and **cross-module coordination**.
- Design each module to accept minimal inputs and expose the ports/services it needs to publish.
- Place implementation selection and module wiring at the application-level composition root.
- Validate configuration at startup, manage scopes, and close resources according to their lifecycles.
- Use plain Java to test adapter swapping, verify execution flows, and detect wiring errors.
- Recognize mistakes such as hidden service locators, circular initialization, scattered environment reads, and multiple competing composition roots.

## 1. The Problem When an Application Has Multiple Modules

Suppose a car-rental application has three parts:

1. **Booking**: validates rental requests, calculates prices, and coordinates bookings.
2. **Storage**: provides an adapter to persist bookings, configured with storage location or storage resources.
3. **Notification**: sends confirmations, configured with delivery channel and message formatting.

An initially simple assembly approach:

```java
public static void main(String[] args) {
    // Illustrates the idea; types are defined in the application.
    BookingRepository repository = new JdbcBookingRepository(/* ... */);
    BookingNotifier notifier = new EmailBookingNotifier(/* ... */);
    PricingPolicy policy = new WeeklyPricing(/* ... */);
    BookingService booking = new BookingService(policy, repository, notifier);
    // Start application...
}
```

When adding a database pool, API clients, retry policies, metrics, caches, and dozens of services, placing all adapter creation directly inside `main` makes the code hard to read, hard to swap, and obscures who is responsible for closing resources.

Another problematic reaction is letting each module **look up everything it needs itself**:

```java
class BookingService {
    // Design example to avoid.
    // private final BookingRepository repository =
    //     GlobalContainer.get(BookingRepository.class);
    // private final BookingNotifier notifier =
    //     NotificationModule.getSingleton();
}
```

Now real dependencies are hidden. The Booking module implicitly knows how Storage/Notification are created, becomes hard to run standalone with fakes, and startup order is hard to control. The solution lies in **tiered assembly delegation**:

| Level | Responsible for | Should not be responsible for |
| --- | --- | --- |
| **Business classes** | Using contracts via constructor; executing use cases | Reading `System.getenv`, calling `new` on JDBC/email adapters, querying containers |
| **Module assembler / factory** | Creating and wiring *internal* module components; exposing explicit outputs | Deciding the entire app configuration, starting modules it does not own |
| **Application composition root** | Choosing config, connecting modules, supplying cross-module ports, deciding scopes and lifecycles | Containing detailed business algorithms or re-implementing module logic |

This way we avoid both a "giant `main`" and turning each module into a "mini application" that resolves dependencies on its own.

## 2. One Logical Composition Root, Multiple Local Assembly Functions

Example of delegating responsibilities:

```mermaid
flowchart TB
    Env["Environment variables / config files"]
    Root["ApplicationRoot<br/>application-level composition root"]
    Config["AppSettings<br/>Booking / Storage / Notification settings"]
    Storage["StorageModule.open(storageSettings)"]
    Notification["NotificationModule.create(notificationSettings)"]
    Booking["BookingModule.create(bookingSettings, ports)"]
    Repo["BookingRepository<br/>exported port"]
    Notify["BookingNotifier<br/>exported port"]
    Service["BookingService<br/>constructor injection"]
    Policy["PricingPolicy<br/>internal implementation in Booking module"]
    Env --> Config
    Config --> Root
    Root --> Storage
    Root --> Notification
    Root --> Booking
    Storage --> Repo
    Notification --> Notify
    Repo --> Booking
    Notify --> Booking
    Booking --> Service
    Booking --> Policy
```

Here:

- `ApplicationRoot` knows the **connection order**: initialize Storage, create Notification, and then assemble Booking using the provided ports.
- `StorageModule` knows **how to create the storage adapter** from `StorageSettings`, without needing to know `BookingService`.
- `NotificationModule` knows **how to create the notifier** from `NotificationSettings`, without creating or querying Storage.
- `BookingModule` knows **how to create internal pricing policies and services** from `BookingSettings` and the passed-in ports; it does not decide whether JDBC or email is used.

**A module assembler is not an independent application-wide composition root.** It is a helper invoked by the main composition root with explicit inputs. The code can live in separate packages/files, while cross-module coordination remains centralized.

## 3. Separating Configuration: Each Module Receives Only Its Own Values

Application configuration can come from environment variables, files, command-line arguments, or secret managers. Data sources at the outermost layer may vary widely, but modules should receive **parsed and validated configuration types** rather than reading configuration sources themselves.

For example:

```java
final class BookingSettings {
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

final class StorageSettings {
    final int maxEntries;

    StorageSettings(int maxEntries) {
        if (maxEntries <= 0) {
            throw new IllegalArgumentException("Invalid storage settings");
        }
        this.maxEntries = maxEntries;
    }
}
```

In this example, `BookingSettings` contains no database connection details, and `StorageSettings` contains no rental prices. Invalid inputs are caught at startup. Configuration names should reflect module scope, such as `BOOKING_MAX_DAYS`, `STORAGE_MEMORY_LIMIT`, and `NOTICE_PREFIX`.

**Avoid passing a `GlobalConfig` structure containing every secret and every option to all services.** Doing so creates unnecessary coupling, forces modules to know details of other modules, and widens exposure to sensitive data. The composition root can own the overall configuration for distribution; each module receives only its own slice.

If a business value varies per customer or per rental, it may be **business data to query** rather than fixed startup configuration. Classify values by origin and lifecycle, not by whether their type is `String` or `int`.

## 4. Plain Java 11 Example: Local Module Wiring, Central Root Coordination

The example below uses a single file `ModularCompositionRootDemo.java`, compatible with **Java 11 or later**. In real systems, `BookingModule`, `StorageModule`, and `NotificationModule` typically live in separate packages; nested classes are used here so the lesson is self-contained and easy to run.

```bash
javac ModularCompositionRootDemo.java
java ModularCompositionRootDemo
```

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class ModularCompositionRootDemo {
    // 1. Configuration: split by module, validated on creation.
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

    static final class StorageSettings {
        final int maxEntries;

        StorageSettings(int maxEntries) {
            if (maxEntries <= 0) {
                throw new IllegalArgumentException("Invalid storage settings");
            }
            this.maxEntries = maxEntries;
        }
    }

    static final class NotificationSettings {
        final String prefix;

        NotificationSettings(String prefix) {
            if (prefix == null || prefix.isBlank()) {
                throw new IllegalArgumentException("Invalid notification prefix");
            }
            this.prefix = prefix;
        }
    }

    static final class AppSettings {
        final BookingSettings booking;
        final StorageSettings storage;
        final NotificationSettings notification;

        AppSettings(
                BookingSettings booking,
                StorageSettings storage,
                NotificationSettings notification) {
            this.booking = Objects.requireNonNull(booking);
            this.storage = Objects.requireNonNull(storage);
            this.notification = Objects.requireNonNull(notification);
        }

        // Only the outermost layer parses raw configuration data.
        static AppSettings from(Map<String, String> source) {
            Objects.requireNonNull(source);
            BookingSettings booking = new BookingSettings(
                    Long.parseLong(source.getOrDefault(
                            "BOOKING_DAILY_RATE", "200000")),
                    Integer.parseInt(source.getOrDefault(
                            "BOOKING_MAX_DAYS", "30")));
            StorageSettings storage = new StorageSettings(
                    Integer.parseInt(source.getOrDefault(
                            "STORAGE_MEMORY_LIMIT", "100")));
            NotificationSettings notification = new NotificationSettings(
                    source.getOrDefault("NOTICE_PREFIX", "Confirmed"));
            return new AppSettings(booking, storage, notification);
        }
    }

    // 2. Domain model and contracts needed by the use case.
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

    interface PricingPolicy {
        long quote(int days);
    }

    interface BookingRepository {
        void save(Booking booking);
    }

    interface BookingNotifier {
        void confirmed(Booking booking);
    }

    // 3. Internal components, never querying global configuration.
    static final class WeeklyPricing implements PricingPolicy {
        private final long dailyRate;

        WeeklyPricing(long dailyRate) {
            if (dailyRate <= 0) {
                throw new IllegalArgumentException("dailyRate must be positive");
            }
            this.dailyRate = dailyRate;
        }

        @Override
        public long quote(int days) {
            if (days < 1) {
                throw new IllegalArgumentException("days must be positive");
            }
            long gross = Math.multiplyExact(dailyRate, days);
            return days >= 7 ? gross - gross / 10 : gross;
        }
    }

    static final class BookingService {
        private final BookingSettings settings;
        private final PricingPolicy pricing;
        private final BookingRepository repository;
        private final BookingNotifier notifier;

        BookingService(
                BookingSettings settings,
                PricingPolicy pricing,
                BookingRepository repository,
                BookingNotifier notifier) {
            this.settings = Objects.requireNonNull(settings);
            this.pricing = Objects.requireNonNull(pricing);
            this.repository = Objects.requireNonNull(repository);
            this.notifier = Objects.requireNonNull(notifier);
        }

        Booking book(String customerId, int days) {
            if (customerId == null || customerId.isBlank()) {
                throw new IllegalArgumentException("Customer ID is required");
            }
            if (days < 1 || days > settings.maxDays) {
                throw new IllegalArgumentException("Days out of range");
            }

            Booking booking = new Booking(customerId, days, pricing.quote(days));
            repository.save(booking);
            notifier.confirmed(booking);
            return booking;
        }
    }

    static final class MemoryBookingRepository
            implements BookingRepository, AutoCloseable {
        private final List<Booking> data = new ArrayList<>();
        private final int maxEntries;
        private boolean closed;

        MemoryBookingRepository(int maxEntries) {
            this.maxEntries = maxEntries;
        }

        @Override
        public void save(Booking booking) {
            if (closed) {
                throw new IllegalStateException("Storage already closed");
            }
            if (data.size() >= maxEntries) {
                throw new IllegalStateException("Storage full");
            }
            data.add(Objects.requireNonNull(booking));
        }

        int savedCount() {
            return data.size();
        }

        @Override
        public void close() {
            // Simulates a resource lifecycle; not a real database.
            closed = true;
        }
    }

    static final class ConsoleBookingNotifier implements BookingNotifier {
        private final String prefix;

        ConsoleBookingNotifier(String prefix) {
            this.prefix = Objects.requireNonNull(prefix);
        }

        @Override
        public void confirmed(Booking booking) {
            System.out.println(prefix + ": " + booking.customerId);
        }
    }

    // 4. Each module wires only what it owns.
    static final class StorageHandle implements AutoCloseable {
        private final MemoryBookingRepository repository;

        StorageHandle(StorageSettings settings) {
            this.repository = new MemoryBookingRepository(settings.maxEntries);
        }

        BookingRepository bookings() {
            return repository;
        }

        int savedCount() {
            return repository.savedCount();
        }

        @Override
        public void close() {
            repository.close();
        }
    }

    static final class StorageModule {
        static StorageHandle open(StorageSettings settings) {
            return new StorageHandle(Objects.requireNonNull(settings));
        }
    }

    static final class NotificationModule {
        static BookingNotifier create(NotificationSettings settings) {
            Objects.requireNonNull(settings);
            return new ConsoleBookingNotifier(settings.prefix);
        }
    }

    static final class BookingModule {
        static BookingService create(
                BookingSettings settings,
                BookingRepository repository,
                BookingNotifier notifier) {
            Objects.requireNonNull(settings);
            PricingPolicy pricing = new WeeklyPricing(settings.dailyRate);
            return new BookingService(settings, pricing, repository, notifier);
        }
    }

    // 5. Application-level runtime owns closeable resources.
    static final class AppRuntime implements AutoCloseable {
        private final BookingService booking;
        private final StorageHandle storage;

        AppRuntime(BookingService booking, StorageHandle storage) {
            this.booking = Objects.requireNonNull(booking);
            this.storage = Objects.requireNonNull(storage);
        }

        Booking book(String customerId, int days) {
            return booking.book(customerId, days);
        }

        int savedCount() {
            return storage.savedCount();
        }

        @Override
        public void close() {
            storage.close();
        }
    }

    // 6. Main composition root: connects modules, picks scopes, manages failures.
    static final class ApplicationRoot {
        static AppRuntime start(AppSettings settings) {
            Objects.requireNonNull(settings);
            StorageHandle storage = StorageModule.open(settings.storage);
            try {
                BookingNotifier notifier =
                        NotificationModule.create(settings.notification);
                BookingService booking = BookingModule.create(
                        settings.booking, storage.bookings(), notifier);
                return new AppRuntime(booking, storage);
            } catch (RuntimeException | Error failure) {
                storage.close(); // Clean up resources if startup fails.
                throw failure;
            }
        }
    }

    public static void main(String[] args) {
        // In real deployment: AppSettings.from(System.getenv()).
        // Example uses a fixed Map for reproducible output.
        AppSettings settings = AppSettings.from(Map.of(
                "BOOKING_DAILY_RATE", "200000",
                "BOOKING_MAX_DAYS", "30",
                "STORAGE_MEMORY_LIMIT", "100",
                "NOTICE_PREFIX", "Confirmed"));

        try (AppRuntime app = ApplicationRoot.start(settings)) {
            Booking booking = app.book("KH-001", 7);
            if (booking.totalPrice != 1_260_000L || app.savedCount() != 1) {
                throw new AssertionError("Incorrect booking result");
            }
            System.out.println("Total price: " + booking.totalPrice + " VND");
        }

        checkWithoutContainer();
    }

    static void checkWithoutContainer() {
        List<Booking> stored = new ArrayList<>();
        List<Booking> notified = new ArrayList<>();

        // Assemble BookingModule standalone with fakes at the module boundary.
        BookingRepository fakeRepository = stored::add;
        BookingNotifier fakeNotifier = notified::add;
        BookingService service = BookingModule.create(
                new BookingSettings(100_000L, 10),
                fakeRepository,
                fakeNotifier);

        Booking result = service.book("TEST-01", 2);
        if (result.totalPrice != 200_000L
                || stored.size() != 1 || notified.size() != 1
                || stored.get(0) != result || notified.get(0) != result) {
            throw new AssertionError("Incorrect module wiring");
        }
        try {
            service.book("INVALID", 11);
            throw new AssertionError("Expected invalid-day exception");
        } catch (IllegalArgumentException expected) {
            // Invalid request must not be saved or notified.
        }
        if (stored.size() != 1 || notified.size() != 1) {
            throw new AssertionError("Invalid request caused side effect");
        }
        System.out.println("Plain Java test: PASS");
    }
}
```

Expected output:

```text
Confirmed: KH-001
Total price: 1260000 VND
Plain Java test: PASS
```

For 7 days at `200_000` VND/day with a 10% discount, the total price is `1_400_000 - 140_000 = 1_260_000` VND. In the test, `100_000` VND/day for 2 days is `200_000` VND. The example uses memory and console so the wiring principles stand out clearly; it **does not simulate database durability, transactions, or reliable notification delivery**.

### Why Does the Example Still Have a Clear Coordination Point?

Look at the application's entry point: only `ApplicationRoot.start(settings)` decides the **order in which modules open** and **which module's outputs are passed into which module**. `StorageModule.open`, `NotificationModule.create`, and `BookingModule.create` own creating their internal classes. They are invoked from the root with parameters visible directly in their signatures.

`BookingModule.create(...)` has no `new MemoryBookingRepository(...)`, does not read `System.getenv`, and does not call a `GlobalRegistry.get(...)`. Therefore, we can test Booking independently with fakes **without starting Storage or Notification**. That is a sign the module boundary has been placed productively.

## 5. Designing Module Assembly APIs

A module assembly function should express concrete **inputs** and **outputs**. Several options:

| Form | Suitable when | Points to watch |
| --- | --- | --- |
| `BookingModule.create(config, repository, notifier)` | Module creates one primary service, input ports are few and clear | Do not silently query a service locator |
| `NotificationModule.create(config)` | Module has a simple adapter with no separate resources | If long-lived resources exist, declare how to close them |
| `StorageModule.open(config)` returning `StorageHandle` | Module initializes long-lived resources, provides ports, and needs closing | Handle should encapsulate infrastructure classes and define clear lifecycle ownership |
| `ModuleExports` containing several exported ports | Module provides multiple shared services | Export only the components other modules genuinely need |
| `RequestFactory.create(context)` | Objects scoped per request or transaction | Do not turn request state into a shared singleton |

Do not return an untyped `Map<Class<?>, Object>` from every module and let consumers look up services themselves. That approach tends to turn the composition root into a hidden **service locator** and makes dependency contracts hard to read. When there are many inputs, you can define a clearly named `BookingDependencies` type, but only when it clarifies structure—not to hide a class taking on too many responsibilities.

## 6. Dependency Direction and the Risk of Cycles Between Modules

When Booking needs Notification and Storage, it means **Booking depends on the ports describing those behaviors**. It does not mean Booking must import database or email implementation classes.

```text
                   ApplicationRoot
                  /       |        \
          StorageModule   |   NotificationModule
             |            |         |
       BookingRepository  |   BookingNotifier
                \         |        /
                  BookingModule
                       |
                 BookingService
```

In plain Java, ports can live in an application package or an appropriate contracts module. Infrastructure modules implement ports; the application root sees both sides to connect them. Avoid cycles where `BookingModule.create(...)` calls `PaymentModule.create(...)` while `PaymentModule.create(...)` creates `BookingModule`. Such cycles obscure initialization order, risk exposing unready objects, or encourage global singletons.

If two modules genuinely need two-way communication, revisit responsibilities, extract coordination into a higher-level use case, or introduce an appropriate port/event with clear contracts and lifecycles. Do not use callbacks or lazy initialization (*lazy init*) merely to mask an unexamined dependency cycle.

**Scope note:** "module" in this lesson can refer to a package, business subsystem, or module in a large application; it does not assume Java Platform Module System (JPMS) `module-info.java`. If a project uses JPMS, `exports` and `requires` must still align with the dependency direction; the composition root principles do not change.

## 7. Who Reads Configuration and When Should It Refresh?

An easy-to-control model is:

1. **Read raw data at the startup boundary** (e.g., `System.getenv()`).
2. **Parse and validate** into `BookingSettings`, `StorageSettings`, `NotificationSettings`.
3. **The composition root chooses implementations**, obtains ports, and builds the application runtime.
4. **Modules and services receive only the values/contracts they need**; they do not re-read environment variables on every request.

The advantage of this model is that configuration mistakes (`BOOKING_DAILY_RATE` is not a number, `BOOKING_MAX_DAYS <= 0`, blank prefix, etc.) are caught near startup. Sensitive values such as tokens or database credentials should be passed strictly to the infrastructure adapter responsible for using them, rather than distributed to every module.

For **dynamic configuration** (such as enabling a new discount campaign at runtime), you can use a provider or snapshot source:

```java
interface PricingSettingsProvider {
    // Provides a consistent snapshot of values for a single execution.
    PricingSettings current();
}

// PricingSettings is an immutable type suitable for a real application.
```

This is an extension-interface example, not part of the runnable Java file in Section 4. When using a provider, clarify caching behavior, refresh timing, consistency across steps of a transaction, and behavior when the config source is unavailable. **Do not automatically turn every static setting into a provider**, as that increases complexity and hides mutable state.

## 8. Scope and Lifecycle Remain Decided by the Coordinator

Splitting assemblers by module does not mean each module picks singletons arbitrarily. The root needs to know which resources live long and who has authority to close them.

| Component | Suggested lifecycle | Management responsibility |
| --- | --- | --- |
| `BookingSettings` and immutable settings | One snapshot at startup, shared if unchanging | Configuration loader and application root |
| `WeeklyPricing` with no per-request state | Reusable | Created by `BookingModule`; root decides module/service lifecycle |
| `BookingService` holding no customer data in fields | Reusable if all dependencies are safe | Application runtime |
| Connection pool / HTTP client | Lives with the app runtime, closed on shutdown | Module creates and exports handle; root calls close |
| Transaction / request context | Per request or transaction | Factory/scoped manager; released when operation ends |
| Per-request `Booking` | Created fresh for each `book` call | Use case creates data, no shared mutable state |

In the example code, `StorageHandle` lets the root own a closeable resource; `AppRuntime implements AutoCloseable` guarantees a centralized closing path via `try-with-resources`. `MemoryBookingRepository.close()` merely **simulates the lifecycle** of a long-lived resource. Real systems may have connection pools, message producers, file descriptors, or executors that must close in reverse creation order with careful shutdown error handling.

A `private final BookingRepository repository` field inside a service **does not guarantee the adapter is thread-safe**. The example's `ArrayList` is only suitable for single-threaded learning/testing scenarios. If a service is shared across multiple threads, verify shared state in adapters and select appropriate scoping, synchronization, or data structures.

### Partial Startup Failure and Resource Reclamation

Suppose Storage starts successfully, but Notification fails to construct. Without a coordinator, Storage resources are easily leaked. In `ApplicationRoot.start`, the `catch` branch closes `storage` before rethrowing the failure. With multiple resources, the root should close them in reverse order of opening and avoid letting a closing failure mask the original startup error (e.g., recording via `addSuppressed`).

Once the root returns `AppRuntime`, **closing responsibility** transfers to that runtime. Consumers do not close the repository themselves because other requests may still be using it. With a DI container, equivalent lifecycle hooks can be declared, but choosing scopes and ownership remains an application design responsibility.

## 9. Testing Individual Modules and Testing Assembly

Separating assembly by module also clarifies testing layers:

| Scope | What is instantiated? | What to verify |
| --- | --- | --- |
| **Internal Booking logic** | `BookingModule.create` with fake repository and notifier | Pricing, rental-day rules, save/notify counts, errors |
| **Storage adapter** | `StorageModule.open` with test settings | Adapter stores properly, enforces limits, rejects operations after close |
| **Notification adapter** | `NotificationModule.create` | Notifications carry right info, error and timeout handling for external integrations |
| **Application wiring** | `ApplicationRoot.start` with controlled settings | Ports connect properly, missing config rejected, resources closed |
| **Integration test** | Real adapters + external systems | Connectivity, transactions, retries, shutdown, behavior under I/O errors |

The `checkWithoutContainer` check in the example **does not need to run `StorageModule` or `NotificationModule`**. This proves `BookingModule` receives dependencies from outside and works with constructor-injected fakes.

For the root, you can add startup checks with controlled configs; testing real effects matters more than mocking every `new` call. If the system later adopts a DI container, add integration tests for container configuration and scopes, because a container can still be misconfigured even when every individual service passes unit tests.

## 10. When Does Module Configuration Need More Than One Class?

Not every module needs a separate `*Module` file. If a module is just a plain class with one constructor, the composition root can call `new` directly. A dedicated assembly function becomes helpful when a module has:

- **Multiple internal objects** that must be constructed in order or have dedicated configuration.
- **Multiple adapter/strategy choices** while exposing only a few stable ports.
- **Long-lived resources** requiring controlled startup and cleanup.
- **Clear ownership boundaries**: other teams/modules should not need to know its internal structure.

A good module assembler is not an all-purpose "mini-container." It should be a function or object with a clear signature, easy to use in plain Java, with validated inputs/outputs and no global dependency lookups. When adding a DI container such as Spring or CDI, these functions can become corresponding module configurations/providers while preserving the same ports and dependency direction.

## 11. Common Mistakes and How to Fix Them

| Design mistake | Why it is a problem | How to improve |
| --- | --- | --- |
| Creating every adapter and policy in a single hundred-line `main` | Hard to read, manage resources, and test each area | Move internal wiring into module assemblers, let the root coordinate |
| Each module calling `System.getenv` or reading scattered files | Hard to validate config consistently; errors appear late | Read at the boundary, parse into typed settings, distribute by module |
| `BookingModule` calling `new JdbcRepository`, `new EmailClient` | Business module gets tied to infrastructure | Receive `BookingRepository` and `BookingNotifier` as input ports |
| Multiple "roots" building the entire graph across modules | Unclear ownership and risk of unintended multiple singletons | One application-level root decides the final graph |
| Passing `GlobalConfig` into every service | Unnecessary coupling and exposed unrelated config | Scope configs per module or per responsibility |
| Calling `Container.get(...)` inside business logic | Hidden dependencies, tests forced to boot container | Constructor injection and assemblers that expose dependencies explicitly |
| Using `static` singletons to share connections | Hard to control environments, resources, and isolated tests | Root owns instances and closes them per lifecycle |
| Catching wiring errors and returning partially wired objects | Late failures, invalid runtime state | Fail fast at startup, reclaim already-opened resources |
| Assuming module assemblers create thread-safe instances by default | Lack of state and scope verification | Design scoping, transactions, and thread safety explicitly |

## 12. Self-Assessment Exercises

**Scenario 1 — Separating configuration.** `BookingService` currently receives `GlobalSettings` containing `dbPassword`, `smtpToken`, `dailyRate`, and `maxDays`. The service only uses the last two values. Improve this.

*Hint:* Create `BookingSettings` containing `dailyRate` and `maxDays`; the root reads overall config, builds sub-settings, and passes them via constructor. Storage and notification credentials go only to the infrastructure modules responsible for using them.

**Scenario 2 — Root or module?** Who should decide that tests use `InMemoryBookingRepository` while production uses `JdbcBookingRepository`?

*Hint:* The composition root or application-level configuration mechanism decides the implementation choice. `StorageModule` may contain a factory that creates the chosen adapter, while the Booking module only knows `BookingRepository`.

**Scenario 3 — Multiple helpers, one root.** An application has `StorageModule.open`, `NotificationModule.create`, and `BookingModule.create`. Does this violate the "single composition root" principle?

*Hint:* No, as long as helpers only perform local wiring based on explicit inputs and a single application root coordinates order, cross-module ports, and system-wide lifecycles.

**Scenario 4 — Connection scope.** A repository keeps a JDBC `Connection` in a `final` field of a singleton service shared across many requests. What must be examined?

*Hint:* `final` only stabilizes the reference; it does not make a connection thread-safe. Distinguish pools, transactions, request scopes, and connection closing ownership; consider injecting a `DataSource` or a repository managing resources appropriately.

**Scenario 5 — Startup failure.** Storage has already opened its pool, then Notification creation fails due to a missing token. Who is responsible for closing the pool and reporting the error?

*Hint:* The application root, because it coordinates startup and owns opened resources; it should fail fast and reclaim resources in reverse order while preserving the original error.

**Scenario 6 — Isolated testing.** How can `BookingModule` be tested if the database and email service are not ready yet?

*Hint:* Call `BookingModule.create(settings, fakeRepository, fakeNotifier)` in plain Java; verify outputs, interactions, and error paths. Later test real adapters separately at the integration layer.

## 13. Checklist for Organizing a Modular Composition Root

- Is there **one application-level coordinator** deciding connections between modules and startup order?
- Does each module provide an assembly function with **explicit inputs/outputs** instead of global lookups?
- Is raw configuration read, parsed, and validated at the boundary?
- Does each module receive only the configuration values and ports it actually needs?
- Do business services receive dependencies exclusively via constructors without instantiating infrastructure adapters?
- Are there any dependency cycles between modules or initialization cycles that need resolving?
- Has the root defined scopes, resource ownership, and shutdown paths, including when startup fails?
- Can critical modules be tested in plain Java with fake/in-memory adapters without needing a DI container?

**Separating configuration by module** means splitting **internal component creation responsibilities** and **configuration value scopes**, while the **application-level composition root** retains authority over selecting implementations, wiring cross-module ports, and managing lifecycles. This organization preserves the benefits of constructor injection and IoC, keeps plain Java testing straightforward, and builds a clean foundation for adopting a DI container later.

# Explicit Dependencies vs. Hidden Dependencies

In a Java program, a class often relies on other objects or services to complete its work: saving data, sending notifications, getting the current time, reading configuration, or calling an API. How that class **exposes and receives its dependencies** determines how easy the design is to understand, test, and replace.

This lesson belongs to the **Dependency Model** chapter of **Dependency Injection (DI)**. The focus is on distinguishing explicit dependencies from hidden dependencies, then using **constructor injection** and a **composition root** to separate *using* dependencies from *creating and wiring* objects. Examples use plain Java, without a DI container yet.

## 1. What Is a Dependency and What Makes It "Explicit"?

Suppose `ReservationService` confirms a reservation. It needs to save information to a store, send a notice, and record the confirmation timestamp. `ReservationStore`, `NoticeSender`, and a time source (`Clock`) are dependencies of that business operation.

A dependency is **explicit** when a reader can tell from the object's usage contract (typically the constructor or method parameters) which capabilities must be provided for the object to work. For example:

```java
ReservationService(ReservationStore store, NoticeSender sender, Clock clock)
```

Just by looking at the constructor signature, we know the class needs three collaborators. The caller decides which implementations to supply and when to create them.

A dependency is **hidden** when a class looks up, creates, or accesses a capability from the environment inside a method while the external contract gives no indication of that requirement. Examples include `new JdbcReservationStore(...)`, `System.getenv(...)`, `Instant.now()`, global singletons, or `ServiceLocator.get(...)` called right inside business logic.

> "Hidden" refers to the visibility and controllability of dependencies at the class boundary; it does not mean Java cannot see the type name in source code. Reading the method body can reveal hidden dependencies; the issue is that users of the class cannot easily see or intentionally replace them.

### Recognizing Through the Contract

| Approach | What does the creator of `ReservationService` see? | Consequence |
| --- | --- | --- |
| `ReservationService(ReservationStore store)` | Must provide a storage store | Can choose a real or fake version in tests |
| `confirm(String code, Clock clock)` | Must provide a time source on every call | Suitable when the dependency varies per call |
| `new FileReservationStore(...)` in `confirm()` | No storage requirement visible in constructor | Business logic is tied to how the store is created |
| `GlobalSender.INSTANCE.send(...)` | No notification requirement visible | Depends on global state/configuration |
| `ServiceLocator.get(NoticeSender.class)` | No requirement visible in signature | May fail at runtime if the service is unregistered |
| `Instant.now()` | No dependency on the real clock visible | Time-dependent tests are hard to reproduce |

**Note:** an explicit dependency does not have to be an `interface`. You can inject an appropriate concrete class, such as `java.time.Clock`. What matters is that the consumer receives the dependency from outside and has a clearly visible contract. Conversely, merely declaring an interface-typed field and calling `new` on an implementation inside the constructor still fails to separate object creation.

## 2. Example of Hidden Dependencies: Business Logic Deciding Infrastructure

The following Java snippet writes a confirmation to a user's local file and gets the time from the system clock:

```java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.time.Instant;

final class HiddenReservationService {
    void confirm(String code) {
        Instant confirmedAt = Instant.now(); // Hidden system clock
        Path file = Path.of(System.getProperty("user.home"), "reservations.log");

        try {
            Files.writeString(
                file,
                code + "," + confirmedAt + System.lineSeparator(),
                StandardOpenOption.CREATE,
                StandardOpenOption.APPEND
            );
        } catch (IOException error) {
            throw new UncheckedIOException(error);
        }

        System.out.println("Đã xác nhận: " + code); // Hardcoded notification target
    }
}
```

`new HiddenReservationService()` looks like it has no requirements, yet `confirm()` needs file-write permissions, the user's home directory, the real clock, and standard output. To test it, you must control files, environment state, and time; if multiple tests run concurrently, they also risk interfering with each other. Switching to a database or a notification service requires editing business code.

The main issue is not that calling `Files.writeString` is inherently wrong; the issue is that **the decisions of which file, which clock, and which notification channel to use are locked inside the business class**. In a small script or app, direct calls may be acceptable. When you need to swap runtime environments or test independently, that boundary becomes a friction point.

## 3. Declaring Dependencies With Constructor Injection

We separate the three capabilities the business logic needs: reservation storage, notification delivery, and a time source. `ReservationService` only coordinates confirmation rules; object-creation code lives in `main()`.

Save the following code in `ReservationExample.java`:

```java
import java.time.Clock;
import java.time.Instant;
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

public final class ReservationExample {
    public interface ReservationStore {
        void save(String code, Instant confirmedAt);
    }

    public interface NoticeSender {
        void sendConfirmation(String code);
    }

    public static final class ReservationService {
        private final ReservationStore store;
        private final NoticeSender sender;
        private final Clock clock;

        public ReservationService(
                ReservationStore store,
                NoticeSender sender,
                Clock clock) {
            this.store = Objects.requireNonNull(store, "store");
            this.sender = Objects.requireNonNull(sender, "sender");
            this.clock = Objects.requireNonNull(clock, "clock");
        }

        public void confirm(String code) {
            if (code == null || code.trim().isEmpty()) {
                throw new IllegalArgumentException("code must not be blank");
            }

            Instant confirmedAt = Instant.now(clock);
            store.save(code, confirmedAt);
            sender.sendConfirmation(code);
        }
    }

    public static final class InMemoryReservationStore implements ReservationStore {
        private final Map<String, Instant> reservations = new HashMap<>();

        @Override
        public void save(String code, Instant confirmedAt) {
            reservations.put(code, confirmedAt);
        }

        public Instant findConfirmedAt(String code) {
            return reservations.get(code);
        }
    }

    public static final class ConsoleNoticeSender implements NoticeSender {
        @Override
        public void sendConfirmation(String code) {
            System.out.println("Đã xác nhận: " + code);
        }
    }

    public static void main(String[] args) {
        // Composition root: where the object graph is created and wired.
        InMemoryReservationStore store = new InMemoryReservationStore();
        NoticeSender sender = new ConsoleNoticeSender();
        Clock clock = Clock.systemUTC();

        ReservationService service = new ReservationService(store, sender, clock);
        service.confirm("RSV-100");
        System.out.println("Thời điểm lưu: " + store.findConfirmedAt("RSV-100"));
    }
}
```

Run with JDK 11 or later:

```bash
javac ReservationExample.java
java ReservationExample
```

The printed timestamp depends on when it runs. Noticeably, `ReservationService` knows nothing about `HashMap`, the console screen, or how the system clock is initialized. It knows only the `ReservationStore`, `NoticeSender`, and `Clock` contracts.

There are three distinct design decisions:

1. **The business class specifies what it needs:** the constructor declares required collaborators.
2. **The business class specifies what it does:** `confirm()` validates input, gets the time, saves, and sends the notification in order.
3. **The composition root specifies which ones to use:** `main()` creates implementations and passes them into the constructor.

Relationship diagram:

```mermaid
flowchart TD
    Root["main(): composition root"] -->|"creates and passes in"| Service["ReservationService"]
    Root --> Store["InMemoryReservationStore"]
    Root --> Sender["ConsoleNoticeSender"]
    Root --> Clock["Clock.systemUTC()"]
    Service -->|"ReservationStore"| Store
    Service -->|"NoticeSender"| Sender
    Service -->|"Clock"| Clock
```

Dependencies enter through the constructor and are stored in `final` fields, ensuring the object always has everything it needs after construction. `Objects.requireNonNull()` exposes configuration errors right at creation time rather than late in a business branch. It does not replace full validation of real configuration, but it is a useful protective boundary.

## 4. Plain Java Testing: Swapping Dependencies Without Editing Business Logic

The goal of DI is not simply writing longer constructors. When dependencies are explicit, tests can pass in recording implementations instead of performing real I/O and use a fixed clock instead of waiting on wall-clock time.

Create `ReservationServiceCheck.java` in the same directory as the example above:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

public final class ReservationServiceCheck {
    static final class RecordingStore implements ReservationExample.ReservationStore {
        String savedCode;
        Instant savedAt;

        @Override
        public void save(String code, Instant confirmedAt) {
            savedCode = code;
            savedAt = confirmedAt;
        }
    }

    static final class RecordingSender implements ReservationExample.NoticeSender {
        String sentCode;

        @Override
        public void sendConfirmation(String code) {
            sentCode = code;
        }
    }

    public static void main(String[] args) {
        Instant expectedAt = Instant.parse("2026-01-10T10:15:30Z");
        Clock fixedClock = Clock.fixed(expectedAt, ZoneOffset.UTC);
        RecordingStore store = new RecordingStore();
        RecordingSender sender = new RecordingSender();

        ReservationExample.ReservationService service =
            new ReservationExample.ReservationService(store, sender, fixedClock);

        service.confirm("RSV-101");

        check("RSV-101".equals(store.savedCode), "Sai mã đã lưu");
        check(expectedAt.equals(store.savedAt), "Sai thời điểm xác nhận");
        check("RSV-101".equals(sender.sentCode), "Chưa gửi thông báo");

        boolean rejected = false;
        try {
            service.confirm(" ");
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }
        check(rejected, "Phải từ chối mã rỗng");

        System.out.println("PASS: mọi kiểm tra đều đúng");
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
```

```bash
javac ReservationExample.java ReservationServiceCheck.java
java ReservationServiceCheck
```

When everything is correct, the program prints `PASS: mọi kiểm tra đều đúng`. This is a plain Java check requiring no JUnit or DI container. `RecordingStore` and `RecordingSender` only record interactions without touching a database, file, or network. `Clock.fixed(...)` keeps time deterministic across runs; `check(...)` actively throws an error even when the JVM does not have `assert` enabled.

This check verifies that the confirmation code is saved, the timestamp comes from the injected clock, the notification is requested, and blank input is rejected. It does **not** verify integration with a real data store or real notification channel; those require separate integration tests in a real implementation.

## 5. Connections Between DI, Inversion of Control, and Composition Root

**Dependency Injection** is the technique of supplying collaborators from the outside to the object that uses them. **Inversion of Control (IoC)** is the broader principle: part of the control—such as deciding which services to create and wire—is moved out of the business object. DI is one way to express IoC, though IoC is not synonymous with using a DI library.

In the example above, `ReservationService` still actively controls the **save-then-send** order because that is a business rule. What is inverted is the authority to choose **where to save, how to send, and where to get the time**.

The **composition root** is the central place where objects are created and connected, typically in `main()`, application bootstrap, or the entry boundary of a request/job. Many `new` calls can live there because that is precisely the layer responsible for wiring. Business classes receive already-created collaborators instead of wiring them inside each method.

Containers like Spring can automate part of the composition root's work, but annotations alone do not create good design. If a class still calls a global singleton or calls `new` on an infrastructure client internally, that dependency remains hidden even when the app uses a framework.

## 6. How Dependency Explicitness Affects Scope and Lifecycle

Once object creation moves to the composition root, that location must also decide **how long an object lives** and whether it can be shared:

| Dependency | Illustrative lifecycle | What to watch out for |
| --- | --- | --- |
| `ReservationService` holding no per-booking state | Can be reused | Do not store `currentReservationCode` inside a shared service |
| `InMemoryReservationStore` | Lives for the duration of the example run | Each instance has its own `Map`; does not automatically become a global store |
| `ConsoleNoticeSender` | Can be shared | This implementation holds no business state |
| `Clock` | Usually shareable | `Clock.fixed` fits tests; `Clock.systemUTC` fits production runs |
| Objects holding data for a single request or transaction | Strictly per request/transaction | Do not retain them in a singleton if they hold mutable state |

Scope and lifecycle are **not automatically solved** by constructor injection alone. For example, if multiple threads share `InMemoryReservationStore` in the example, `HashMap` is not thread-safe; concurrent runs require an appropriate data structure or synchronization mechanism. The takeaway here is that the composition root clarifies where sharing decisions are made, rather than assuming every dependency can be a singleton.

## 7. When Should Dependencies Be Made Explicit, and When Need They Not Be Injected?

Prefer making explicit any capability that affects behavior or runtime environment: database access, sending HTTP/email, publishing messages, reading configuration, time, reproducible random numbers, and policies likely to vary. These boundaries often dictate testing cost and implementation replaceability.

There is no need to turn every `new` call into DI. Creating `new ArrayList<>()` as a temporary local variable in an algorithm, `new BigDecimal(...)` for calculation, or calling pure functions like `Math.max(...)` does not couple business code to external resources. Injecting such internal values/operations sometimes only bloats the API.

Common options:

- **Constructor injection:** for required dependencies used throughout the object's lifecycle. Suitable as the default for services with immutable configuration state.
- **Method parameter injection:** for data or capabilities that vary per call. For instance, passing `Clock` into a standalone calculation rather than storing it as a field if only one method needs it.
- **Setter injection:** usable when post-construction reconfiguration is genuinely needed, provided valid state is established before business methods are called. For required dependencies, setters easily create a window where the object is not yet ready.

A constructor with too many dependencies can signal that the class carries too many responsibilities. Do not mask that by bundling them into a giant `Dependencies` object or using a service locator just to shorten the signature; review responsibility boundaries first.

### Common Traps

**Hiding a dependency behind an interface:**

```java
class ReportService {
    private final ReportStore store = new JdbcReportStore();
}
```

`ReportStore` is an abstraction, yet how `JdbcReportStore` is created remains hardcoded inside `ReportService`. Choosing a fake requires editing the class. (This snippet illustrates structure only; `ReportStore` and `JdbcReportStore` are hypothetical type names.)

**Constructor merely relocating dependency creation:**

```java
class ReportService {
    private final ReportStore store;

    ReportService() {
        this.store = new JdbcReportStore();
    }
}
```

Because `ReportStore` is absent from the constructor signature, the caller creating the service still cannot choose the implementation. Proper separation means receiving `ReportStore store` from outside and placing `new JdbcReportStore()` at the composition root.

**Service locator giving an illusion of flexibility:** `ServiceLocator.get(ReportStore.class)` allows swapping registrations in a registry, but hides `ReportService`'s requirements from callers. It also introduces runtime configuration errors if the registry lacks the expected service. When possible, pass dependencies explicitly via constructor so missing arguments are caught right at the wiring site.

## 8. Step-by-Step Process for Turning a Hidden Dependency Into an Explicit One

1. **Draw the boundary to protect.** Inspect which external resources or collaborators the business class invokes or instantiates, including time, configuration, and singletons.
2. **Identify the capability actually needed.** Instead of passing an entire HTTP library, define a `NoticeSender` with the exact confirmation operation the business logic uses.
3. **Declare it via constructor or parameter.** Use `final` fields and validate required dependencies at initialization.
4. **Move creation calls to the composition root.** Choose production implementations, configuration, scope, and reuse strategy there.
5. **Test with substitute implementations.** Use stubs/fakes/recording implementations and fixed inputs to verify business rules.
6. **Run integration tests at the infrastructure boundary.** Separately verify that the real adapter connects properly to the database, network, or file system.

### Self-Check Scenario

You encounter an `InvoiceService` class with a no-arg constructor that internally calls `LocalDate.now()`, `new EmailClient(...)`, and `TaxPolicyRegistry.getDefault()`. Answer for yourself:

1. Which capabilities are hidden from someone instantiating `InvoiceService`?
2. Which capabilities belong in the constructor, and which could be passed per call?
3. Which objects must the composition root create and pass in?
4. How would you test an end-of-month invoice without sending real emails and without depending on a global registry?

A reasonable solution is to use `Clock` (or pass the business date when it is input data), a `NotificationSender`, and a `TaxPolicy` supplied from outside. The test injects a fixed clock, a recording sender, and a simulated tax policy covering boundary cases. Exact interface names may vary; the criterion is that someone reading the signature clearly sees what the class needs and can decide how to supply those capabilities.

**Takeaway:** Explicit dependencies reveal an object's requirements before use; DI shifts implementation choice to the wiring site; IoC explains that shift in control. In practice, business code becomes less tied to the runtime environment, tests become more reproducible, and collaborator lifecycles have a clear place to be decided.

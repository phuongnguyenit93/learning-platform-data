# Multiple Constructors and the Risk of Creating Partially Initialized Objects

A Java class can declare multiple constructors (constructor overloading). This is a useful feature when providing convenient ways to instantiate an object. However, with **Dependency Injection (DI)**, each constructor is also a **contract specifying the dependencies required** for the object to work properly. If overloaded constructors require different sets of dependencies without making the reason clear, a program may construct an object only to discover missing dependencies later when calling a method.

For example: `BookingService` strictly requires `BookingRepository` to persist data and `BookingNotifier` to notify. If a constructor exists that accepts only the repository and leaves notifier as `null`, callers can still create the service, yet the notification workflow fails late. The goal of constructor design is to make **valid state the default state after successful instantiation**, while keeping dependency creation and wiring in the **composition root**.

This lesson belongs to the **Constructor Design** chapter in the **Dependency Injection and Inversion of Control (IoC)** curriculum. We will analyze overlapping constructors, maintaining invariants, constructor chaining, designing required vs. optional dependencies, testing in plain Java, and connecting to scopes, lifecycles, and DI containers.

## 1. What Is a Partially Initialized Object?

An object is in a partially initialized (incomplete) state when a constructor returns an instance that **lacks sufficient data or collaborators to perform the behaviors its API promises**.

For `BookingService`, the following conditions may be object **invariants**:

- `repository` is non-null because every valid booking must be saved.
- `notifier` is non-null because booking creation requires notification.
- `clock` is non-null because the system must record the booking creation timestamp.
- These conditions hold **immediately after the constructor finishes**, and continue to hold throughout the instance's lifetime.

An object does not necessarily hold business data immediately upon creation. For instance, an empty repository is still a valid repository; a service that has not processed any bookings yet is still valid. **Having no data yet** and **not being sufficiently configured to operate** are two different states.

In Java, the compiler enforces only syntax rules and `final` field assignment, not whether a reference field is required to be non-null. A `final BookingRepository repository` field can still receive `null` if the constructor permits it. Therefore, API design and invariant checks remain the responsibility of the class author.

## 2. Typical Mistake: Multiple Constructors, Each Initialization Path Missing a Piece

Consider the following class (interfaces will be defined in the complete example in section 5):

```java
final class UnsafeBookingService {
    private BookingRepository repository;
    private BookingNotifier notifier;

    UnsafeBookingService() {
        // Does not assign repository or notifier.
    }

    UnsafeBookingService(BookingRepository repository) {
        this.repository = repository;
    }

    UnsafeBookingService(
            BookingRepository repository,
            BookingNotifier notifier) {
        this.repository = repository;
        this.notifier = notifier;
    }

    void create(Booking booking) {
        repository.save(booking);
        notifier.onCreated(booking);
    }
}
```

All of these statements **compile**:

```java
new UnsafeBookingService();
new UnsafeBookingService(repository);
new UnsafeBookingService(repository, notifier);
```

Yet:

| Construction call | State after constructor | Possible failure |
| --- | --- | --- |
| `new UnsafeBookingService()` | Missing both repository and notifier | `NullPointerException` on the first `create` call |
| `new UnsafeBookingService(repository)` | Has repository, missing notifier | May save first and then fail at the notification step |
| `new UnsafeBookingService(repository, notifier)` | Has both dependencies *if* caller passed valid values | Can still fail if `null` is passed |

Most dangerous is the second case: the repository may already have mutated state while the notifier was never invoked. That is no longer just a construction error; it can leave behind business side effects that must be reconciled. Incomplete constructors **push configuration errors from startup time to usage time**.

Adding setters afterward does not solve the problem by itself:

```java
UnsafeBookingService service = new UnsafeBookingService(repository);
// service.setNotifier(notifier);  // Who guarantees this line is always called?
service.create(booking);           // Still risks using an incomplete instance.
```

Setter injection has a place for genuinely optional properties or properties that change during the lifecycle. For **required dependencies** of a service, constructor injection expresses requirements directly on the API and reduces intermediate states that must be managed.

## 3. Core Principle: Every Public Constructor Must Preserve the Same Invariants

Ask before adding a new constructor: **after passing through this constructor, can the object be used safely under the class's shared contract?**

A clear design can choose **a single constructor taking all required dependencies**:

```java
final class BookingService {
    private final BookingRepository repository;
    private final BookingNotifier notifier;

    BookingService(
            BookingRepository repository,
            BookingNotifier notifier) {
        this.repository = java.util.Objects.requireNonNull(
            repository, "repository");
        this.notifier = java.util.Objects.requireNonNull(
            notifier, "notifier");
    }
}
```

Then callers cannot omit a required argument and still compile; if `null` is passed, the error triggers **right at initialization**. `Objects.requireNonNull` guards the boundary, while `final` keeps references stable after creation. However, `final` does not make the referenced objects immutable or thread-safe.

### Must Multiple Constructors Always Be Forbidden?

No. Multiple constructors can be reasonable if every construction path **leads to a complete state** and differs only by **a meaningful default** or an explicitly designed mode. For instance, repository and notifier are required; `Clock` is time configuration that can default to `Clock.systemUTC()`.

In that case, both constructors below are valid:

```java
BookingService(BookingRepository repository, BookingNotifier notifier) {
    this(repository, notifier, java.time.Clock.systemUTC());
}

BookingService(
        BookingRepository repository,
        BookingNotifier notifier,
        java.time.Clock clock) {
    this.repository = java.util.Objects.requireNonNull(
        repository, "repository");
    this.notifier = java.util.Objects.requireNonNull(
        notifier, "notifier");
    this.clock = java.util.Objects.requireNonNull(clock, "clock");
}
```

This is **constructor chaining**: the shorter constructor delegates to the full constructor via `this(...)`. In standard Java syntax prior to recent language changes, `this(...)` must be the first statement in the calling constructor. This centralizes field assignment and validation checks in one place, reducing the risk of constructors handling things inconsistently.

Not every default can be considered safe. For example, silently substituting a missing notifier with a no-op implementation can cause the system to quietly drop mandatory notifications. **A default is valid only if it fits the business contract**, not merely because it avoids a `NullPointerException`.

## 4. Distinguishing Required Dependencies from Optional Configuration

For each parameter planned for a constructor, identify its role:

| Role | Examples | Representation to consider |
| --- | --- | --- |
| Required dependency | `BookingRepository`, `BookingNotifier` | Constructor requires parameter; validate non-null and invariants |
| Configuration with valid default | `Clock` defaulting to UTC | Convenience constructor calling canonical constructor with default value |
| Per-call data | `bookingId`, requested amount | Parameter of method `book(...)` |
| Per-request state | Auth ID, user context | Pass per request or supply in an appropriate scope |
| Truly optional capability | Optional metrics sink, if allowed by contract | No-op implementation, clearly named factory method, or different role design |

Do not put per-request data into the constructor of a long-lived shared service. A service created at application startup with `bookingId = "BK-001"` cannot handle multiple bookings properly if the ID is fixed in a read-only field.

If two creation modes differ in *business meaning*, a **named static factory** is often clearer than adding hard-to-distinguish overloads:

```java
// Illustrates API naming only; whether default is valid depends on business rules.
static BookingService withStandardClock(
        BookingRepository repository,
        BookingNotifier notifier) {
    return new BookingService(repository, notifier, java.time.Clock.systemUTC());
}
```

In a real application, a factory can be a `static` method on an appropriate class or a helper in the composition root. Do not create factories just to hide a missing required collaborator. A single complete constructor may be all a class needs.

## 5. Complete Example: Two Constructors, One Valid State

The example below runs in **plain Java**, without any framework or DI container. `BookingService` always receives a repository and a notifier; the two-argument constructor supplies a default UTC clock, while the three-argument constructor allows passing a custom clock for testing.

Create file `BookingConstructorDemo.java`:

```java
import java.time.Clock;
import java.time.Instant;
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

final class Booking {
    private final String id;
    private final Instant createdAt;

    Booking(String id, Instant createdAt) {
        String normalizedId = Objects.requireNonNull(id, "id").trim();
        if (normalizedId.isEmpty()) {
            throw new IllegalArgumentException("id must not be blank");
        }
        this.id = normalizedId;
        this.createdAt = Objects.requireNonNull(createdAt, "createdAt");
    }

    String id() {
        return id;
    }

    Instant createdAt() {
        return createdAt;
    }
}

interface BookingRepository {
    void save(Booking booking);
}

interface BookingNotifier {
    void onCreated(Booking booking);
}

final class InMemoryBookingRepository implements BookingRepository {
    private final Map<String, Booking> items = new HashMap<>();

    @Override
    public void save(Booking booking) {
        items.put(booking.id(), booking);
    }

    Booking find(String id) {
        return items.get(id);
    }
}

final class ConsoleBookingNotifier implements BookingNotifier {
    @Override
    public void onCreated(Booking booking) {
        System.out.println("Notified booking " + booking.id());
    }
}

final class BookingService {
    private final BookingRepository repository;
    private final BookingNotifier notifier;
    private final Clock clock;

    // Convenience constructor: defaults Clock only, never omits required dependencies.
    BookingService(BookingRepository repository, BookingNotifier notifier) {
        this(repository, notifier, Clock.systemUTC());
    }

    // Canonical constructor: invariants validated in a single place.
    BookingService(
            BookingRepository repository,
            BookingNotifier notifier,
            Clock clock) {
        this.repository = Objects.requireNonNull(repository, "repository");
        this.notifier = Objects.requireNonNull(notifier, "notifier");
        this.clock = Objects.requireNonNull(clock, "clock");
    }

    Booking book(String id) {
        Booking booking = new Booking(id, clock.instant());
        repository.save(booking);
        notifier.onCreated(booking);
        return booking;
    }
}

public class BookingConstructorDemo {
    public static void main(String[] args) {
        // Composition root: create and wire dependencies.
        InMemoryBookingRepository repository = new InMemoryBookingRepository();
        BookingNotifier notifier = new ConsoleBookingNotifier();

        // Pick convenience constructor; Clock has a valid default.
        BookingService service = new BookingService(repository, notifier);

        Booking booking = service.book("BK-001");
        System.out.println("Saved: " + (repository.find("BK-001") == booking));
        System.out.println("UTC time: " + booking.createdAt());
    }
}
```

Run the program:

```bash
javac BookingConstructorDemo.java
java BookingConstructorDemo
```

Sample output (timestamp varies by run):

```text
Notified booking BK-001
Saved: true
UTC time: 2026-11-18T02:00:00Z
```

The timestamp in the sample output is illustrative. What matters is that **both constructors produce a `BookingService` with non-null repository, notifier, and clock**. If repository or notifier is omitted, there is no one-argument or zero-argument constructor to accidentally bypass the requirement.

### Initialization Paths of the Two Constructors

```mermaid
flowchart TD
    A["new BookingService(repository, notifier)"]
    B["new BookingService(repository, notifier, clock)"]
    D["Clock.systemUTC()"]
    C["Canonical constructor: check repository, notifier, clock"]
    E["Service in complete state"]
    X["Throw immediately on invalid argument"]
    A --> D
    D --> C
    B --> C
    C -->|"Valid"| E
    C -->|"null"| X
```

This diagram also highlights where **IoC** happens: `BookingService` does not create its repository or notifier. The composition root selects implementations and passes instances into the constructor. Having the constructor supply `Clock.systemUTC()` is reasonable only because it is a **well-defined default policy** of the API, not a hidden required infrastructure dependency.

## 6. Testing Every Construction Path in Plain Java

An important test when multiple constructors exist is: **every supported construction path preserves the same invariants**. Also test the full constructor using a fixed clock so results do not depend on real wall-clock time.

Create `BookingConstructorTest.java` in the same directory:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

public class BookingConstructorTest {
    static final class RecordingRepository implements BookingRepository {
        Booking saved;

        @Override
        public void save(Booking booking) {
            saved = booking;
        }
    }

    static final class RecordingNotifier implements BookingNotifier {
        Booking notified;
        int count;

        @Override
        public void onCreated(Booking booking) {
            notified = booking;
            count++;
        }
    }

    public static void main(String[] args) {
        RecordingRepository repository = new RecordingRepository();
        RecordingNotifier notifier = new RecordingNotifier();
        Instant expected = Instant.parse("2026-01-01T00:00:00Z");
        Clock fixedClock = Clock.fixed(expected, ZoneOffset.UTC);

        // Full three-argument constructor: time can be controlled.
        BookingService service =
            new BookingService(repository, notifier, fixedClock);
        Booking result = service.book("BK-TEST");

        check(result.createdAt().equals(expected), "Wrong timestamp");
        check(repository.saved == result, "Booking not saved");
        check(notifier.notified == result, "Booking not notified");
        check(notifier.count == 1, "Notifier must be called once");

        // Two-argument constructor still creates a working service.
        BookingService defaultClockService =
            new BookingService(repository, notifier);
        check(defaultClockService.book("BK-DEFAULT") != null,
            "Convenience constructor did not work");

        // Missing required dependency: fail immediately on new.
        boolean rejectedNull = false;
        try {
            new BookingService(null, notifier);
        } catch (NullPointerException expectedException) {
            rejectedNull = true;
        }
        check(rejectedNull, "Must reject null repository");

        boolean rejectedClock = false;
        try {
            new BookingService(repository, notifier, null);
        } catch (NullPointerException expectedException) {
            rejectedClock = true;
        }
        check(rejectedClock, "Must reject null clock");

        System.out.println("BookingConstructorTest PASSED");
    }

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
```

Compile and run:

```bash
javac BookingConstructorDemo.java BookingConstructorTest.java
java BookingConstructorTest
```

Expected output:

```text
BookingConstructorTest PASSED
```

`RecordingRepository` and `RecordingNotifier` are behavior-recording fakes. They let you test the service without creating DB connections or sending real notifications. `Clock.fixed(...)` verifies exact timestamps without sleeping or depending on the host clock. This test verifies **initialization semantics and service coordination**; it does not prove that a real DB adapter works properly. That requires separate integration testing.

## 7. When Constructors Multiply: A Sign to Review the API

A common pattern is *telescoping constructors*: adding optional parameters one after another.

```java
// Hypothetical API sketch, not a complete compilable example.
new ReportService(repository);
new ReportService(repository, clock);
new ReportService(repository, clock, locale);
new ReportService(repository, clock, locale, retryPolicy);
```

This can lead to:

1. **Exploding construction paths:** every overload must uphold the same set of invariants.
2. **Hard-to-guess arguments:** multiple parameters of the same type, such as `String region` and `String currency`, are easy to swap without the compiler catching it.
3. **Scattered defaults:** constructor A sets one default while constructor B sets another; when rules change, multiple places must be updated.
4. **Confusing DI integration:** if a class has several injectable constructors, clear rules are needed on which constructor gets selected.

To address this, first **cut unnecessary variants** and separate required dependencies from optional configuration. If there genuinely are many optional settings, consider a validated configuration object or a builder. A builder is **only safe when `build()` rejects configurations missing required fields**; do not merely move incomplete objects from constructors into builders and assume the problem disappeared.

For example, a configuration object should not allow `retryCount = -1` or a negative timeout if meaningless. You can use a constructor or static factory that validates configuration upon creation, then pass the valid configuration object into the service.

## 8. Common Pitfalls in Constructor Design

### 8.1. Assuming `final` Automatically Guarantees Non-Null

```java
final class BadExample {
    private final BookingRepository repository;

    BadExample() {
        repository = null; // Java allows one-time assignment, but breaks invariants.
    }
}
```

The `final` field will not be reassigned, yet the dependency is still missing. Enforce constraints in the constructor via required API parameters and value checks.

### 8.2. Keeping a No-Arg Constructor Just "For Convenience"

In Java, if a class **declares no constructors**, the compiler supplies a default no-arg constructor (with matching visibility). Once you declare any parameterized constructor, the compiler **no longer generates** a no-arg constructor.

Do not rush to add back an empty constructor to appease legacy instantiation code when a service has required dependencies. Update the composition root to match the new contract. If a framework genuinely requires a no-arg constructor, understand that framework's instantiation and property-binding model; do not apply that habit blindly to every DI service.

### 8.3. Using an Overload to Hide Implementation Selection

```java
// If notifier is required and has multiple delivery channels, this is an implicit choice.
BookingService(BookingRepository repository) {
    this(repository, new ConsoleBookingNotifier());
}
```

This overload does not leave the service without a notifier, yet it **pulls implementation selection inside the service**. If console notification is intended only for development, creating it by default can cause wrong behavior in other environments. Keep adapter selection in the composition root, and have constructors ask only for the collaborators they need.

### 8.4. Ambiguous Overload Selection When Passing `null`

```java
// Illustrative API:
ExampleService(BookingRepository repository, Clock clock) { ... }
ExampleService(BookingRepository repository, BookingNotifier notifier) { ... }
```

When a caller writes `new ExampleService(repository, null)`, Java cannot unambiguously choose whether the second constructor parameter is `Clock` or `BookingNotifier` because the types are unrelated; the call fails to compile as ambiguous. Even when casting could disambiguate an overload, passing `null` obscures intent. Expressive factory names and argument validation make APIs easier to use.

### 8.5. Calling Overridable Methods Inside Constructors

If a superclass constructor calls a method overridden by a subclass, the subclass method may run **before the subclass's own fields finish initializing**. Likewise, registering `this` with listeners or other threads inside a constructor can expose an incomplete object. This is a form of partial initialization happening *during object construction*, even when DI arguments are complete. Prefer keeping constructors simple: validate, assign fields, establish invariants; publish the instance only after completion.

## 9. Connection to Composition Root, Scope, and DI Containers

Constructor injection separates two responsibilities: **the service uses dependencies** while **the composition root creates and wires dependencies**. In the example, `main` picks `InMemoryBookingRepository` and `ConsoleBookingNotifier` and passes both into the service. When moving to a DI container, the concept stays identical, though the container can automate the wiring.

The number of constructors affects container wiring:

- Some containers pick constructors by convention; some require annotating the injected constructor or configuring bindings. **No single constructor-selection rule applies universally across all DI containers**.
- If a class has both an empty constructor and a full-dependency constructor, make sure the container selects the intended path; otherwise it may create improperly configured instances.
- When multiple constructors need disambiguation, **a single explicit injection constructor** is usually easier to control. Add overloads only if they preserve invariants and offer clear benefits.

At the same time, **constructor count does not determine scope**. Whether a `BookingService` is created once or per request depends on how the composition root or container manages its lifecycle. Having complete constructor parameters does not make a singleton safe if it directly holds per-request state or non-thread-safe dependencies.

A smell worth reviewing is a long-lived service receiving via constructor an object valid only for a single request. This should be solved at the scope boundary or via per-call method data, rather than adding ad-hoc overloads taking `RequestContext` and letting the service hold expired state.

## 10. Checklist Before Adding a Constructor

Before adding a new overload to a DI-receiving class, ask yourself:

1. **Which dependencies are truly required** for all public methods of the class to function properly?
2. Could the new constructor return an instance missing one of those dependencies?
3. Does every default value have **clear business meaning**, or is it merely masking a missing dependency?
4. Can **`this(...)` call a canonical constructor** to centralize invariant checks?
5. Are arguments easy to pass in the wrong order due to overloads or multiple parameters of the same type?
6. Will the composition root or DI container select the **intended construction path** by design?
7. Do tests cover **every supported constructor**, invalid input cases, and post-construction behavior?
8. Will created instances hold dependencies matching their **scope and lifecycle**?

## 11. Practice Exercises

**Exercise 1 — Spot the broken invariant.** A `PaymentService` has three constructors: empty, taking only `PaymentGateway`, and taking both `PaymentGateway` and `AuditLogger`. Method `pay(...)` always calls both collaborators. Point out which constructors risk creating incomplete instances and propose a safe constructor signature. *Solution direction:* if both gateway and logger are required, allow construction only with both dependencies or a delegating path with a genuinely valid default.

**Exercise 2 — Write constructor chaining.** Extend `BookingService` to include a `ZoneId` setting. The convenience constructor defaults to `ZoneOffset.UTC`; the full constructor requires a non-null `ZoneId`. Ensure every construction path goes through one canonical constructor. *Note:* if only `Clock` is used, consider whether `Clock.getZone()` already meets the requirement before adding a new field.

**Exercise 3 — The `null` trap.** Create two overloads taking `Clock` or `BookingNotifier` as the second parameter and try calling with `null`. Observe the compiler error and explain why the overload is ambiguous. Replace with named static factories or a clearer constructor API.

**Exercise 4 — Test construction paths.** Add a test asserting `new BookingService(repository, null)` fails immediately, and verify that after valid service construction, calling `book(...)` saves and notifies exactly once. Use recording fakes; no mocking library is needed.

The principle to carry throughout is that **every supported constructor must produce an object ready to fulfill its contract**. Constructor injection shines when required dependencies are declared explicitly, all construction paths uphold shared invariants, and implementation choices stay at the object wiring site.

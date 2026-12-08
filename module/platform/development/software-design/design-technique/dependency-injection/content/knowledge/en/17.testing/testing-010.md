# Separating Unit Tests from Container-Booting Integration Tests

One of the practical benefits of **Dependency Injection (DI)** is being able to test business logic **without starting the application or a DI container**. If testing every branch of `BookingService` required booting a Spring context, starting Jakarta CDI, or building a Guice injector, tests would depend far more than necessary on wiring configuration. Conversely, writing only fake-based unit tests does not prove the real container resolves interfaces, qualifiers, scopes, and factories accurately.

This lesson belongs to the **Testing** chapter of the **DEPENDENCY_INJECTION** module. Its goal is to separate two questions:

1. **Unit tests:** Given dependencies **that obey their contracts**, does the business object process requests properly?
2. **Container-booting integration tests:** Does the DI configuration actually **create and wire the right objects**, picking the intended implementations, scopes, and lifecycles in the target environment?

We use **constructor injection**, a **composition root**, and plain Java for fast, repeatable unit testing, and then introduce a separate **container smoke test**. This division keeps **Inversion of Control (IoC)** clear: services use collaborators, while the composition root/container decides how to create and wire them.

## 1. Different Boundaries: Business Behavior vs. Wiring Mechanics

Consider a booking confirmation system:

```mermaid
flowchart TD
    Root["Composition root / DI container"] --> Service["ReservationService"]
    Root --> Store["ReservationStore adapter"]
    Root --> Sender["NoticeSender adapter"]
    Root --> Clock["Clock"]
    Service -->|"interface"| Store
    Service -->|"interface"| Sender
    Service --> Clock
```

`ReservationService` enforces the rules: the booking ID must be valid, read the timestamp from `Clock`, persist the confirmation, and then send a notice. The wiring mechanism chooses which adapters handle storage and notification.

These two test groups answer distinct questions:

| Criterion | Unit Test Without Booting Container | Container-Booting Integration Test |
| --- | --- | --- |
| Subject to prove | Rules of one consumer or very small group | Wiring/binding, bean discovery, qualifiers, factories, scopes, and lifecycle |
| How service is built | `new ReservationService(fakeStore, fakeSender, fixedClock)` | Container creates or supplies the service |
| External dependencies | Usually boundary fakes/stubs/spies | Can use test adapters; sometimes wired to real resources |
| DI configuration | Not needed | Required, and should closely match the configuration under verification |
| Bugs caught best | Call ordering, outgoing data, input validation, exception handling | Missing/duplicate bindings, wrong qualifiers, broken producers, wrong scopes |
| What it does not prove | Whether the app boots properly with the container | Does not replace thorough coverage of all business branches |
| Execution cost | Usually low, minimal setup | Usually higher; depends on runtime and config |
| When to run | Frequently for business logic | When verifying DI integration, wiring changes, or lifecycles |

**Important:** “Integration test” does not necessarily require booting a DI container; for example, you can test a JDBC repository against a test database with no DI container. Conversely, a **container smoke test** might verify wiring using in-memory adapters without touching a database or network. Name tests by **the boundary they actually verify**, not by whether annotations appear.

### 1.1. Three Testing Layers Worth Separating

```mermaid
flowchart TD
    U["Unit tests: consumer + test doubles + Clock.fixed"]
    C["Container tests: beans/bindings + composition + scopes"]
    E["External integration: DB/HTTP/message broker + real adapters"]
    U --- C
    C --- E
```

These three layers complement one another without replacing each other:

- **Unit tests** can prove the service saves before sending; they do not prove a `ReservationStore` bean is registered.
- **Container tests** can prove the service receives the right store/sender in the container; they do not prove real SQL or external APIs work.
- **Adapter/external-resource tests** can prove a repository saves records to a test database; they do not prove the service validated the booking ID beforehand.

## 2. Designing Constructors So Unit Tests Need No Framework

The key prerequisite is that the service **never instantiates infrastructure dependencies itself** and never accesses a container inside business logic.

Hard-to-test design:

```java
final class BadReservationService {
    void confirm(String bookingId) {
        // Chooses implementation itself, reads system time, and causes side effects.
        DatabaseReservationStore store = new DatabaseReservationStore();
        store.save(bookingId, java.time.Instant.now());
    }
}
```

`DatabaseReservationStore` here is illustrative; this snippet is not a standalone program. It mixes **creating dependencies** with **using dependencies**, making swapping stores or fixing the clock in tests difficult.

A better design is:

```java
final class ReservationService {
    private final ReservationStore store;
    private final NoticeSender sender;
    private final java.time.Clock clock;

    ReservationService(
            ReservationStore store,
            NoticeSender sender,
            java.time.Clock clock) {
        this.store = java.util.Objects.requireNonNull(store, "store");
        this.sender = java.util.Objects.requireNonNull(sender, "sender");
        this.clock = java.util.Objects.requireNonNull(clock, "clock");
    }
}
```

The service declares only **the collaborators it needs**. They can be supplied via `new` at a composition root or by a DI container, while **the service's business rules stay identical**. Constructors also surface missing required dependencies right upon construction.

## 3. Complete Plain Java Example: A Service with Clear Boundaries

This example uses two small contracts:

- `ReservationStore` saves a confirmation record.
- `NoticeSender` requests sending a notification for a booking ID.

`Clock` is the built-in JDK abstraction letting tests control time. `Reservation` represents application data. In-memory adapters illustrate the flow without opening databases or network sockets.

Save the following as **`ReservationExample.java`**:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class ReservationExample {
    private ReservationExample() {}

    public interface ReservationStore {
        void save(Reservation reservation);
    }

    public interface NoticeSender {
        void send(String bookingId);
    }

    public static final class Reservation {
        private final String bookingId;
        private final Instant confirmedAt;

        public Reservation(String bookingId, Instant confirmedAt) {
            this.bookingId = Objects.requireNonNull(bookingId, "bookingId");
            this.confirmedAt = Objects.requireNonNull(confirmedAt, "confirmedAt");
        }

        public String bookingId() {
            return bookingId;
        }

        public Instant confirmedAt() {
            return confirmedAt;
        }
    }

    public static final class ReservationService {
        private final ReservationStore store;
        private final NoticeSender sender;
        private final Clock clock;

        public ReservationService(
                ReservationStore store, NoticeSender sender, Clock clock) {
            this.store = Objects.requireNonNull(store, "store");
            this.sender = Objects.requireNonNull(sender, "sender");
            this.clock = Objects.requireNonNull(clock, "clock");
        }

        public Reservation confirm(String bookingId) {
            if (bookingId == null || bookingId.trim().isEmpty()) {
                throw new IllegalArgumentException("bookingId must not be blank");
            }

            Reservation confirmed =
                new Reservation(bookingId, clock.instant());
            store.save(confirmed);
            sender.send(bookingId);
            return confirmed;
        }
    }

    public static final class InMemoryReservationStore
            implements ReservationStore {
        private final Map<String, Reservation> byId = new HashMap<>();

        @Override
        public void save(Reservation reservation) {
            byId.put(reservation.bookingId(), reservation);
        }

        public Reservation find(String bookingId) {
            return byId.get(bookingId);
        }
    }

    public static final class RecordingNoticeSender
            implements NoticeSender {
        private final List<String> sent = new ArrayList<>();

        @Override
        public void send(String bookingId) {
            sent.add(bookingId);
        }

        public List<String> sent() {
            return List.copyOf(sent);
        }
    }

    public static void main(String[] args) {
        // Plain Java composition root, no container.
        InMemoryReservationStore store = new InMemoryReservationStore();
        RecordingNoticeSender sender = new RecordingNoticeSender();
        Clock clock = Clock.fixed(
            Instant.parse("2026-01-10T10:15:30Z"), ZoneOffset.UTC);

        ReservationService service =
            new ReservationService(store, sender, clock);
        service.confirm("BK-001");

        System.out.println("Saved at: "
            + store.find("BK-001").confirmedAt());
        System.out.println("Notifications: " + sender.sent());
    }
}
```

Compile and run with JDK 11 or later:

```bash
javac ReservationExample.java
java ReservationExample
```

Expected output:

```text
Saved at: 2026-01-10T10:15:30Z
Notifications: [BK-001]
```

The `new ReservationService(...)` call inside `main()` is **manual constructor injection**. At this wiring point, we make explicit choices:

- Use `InMemoryReservationStore` instead of a database adapter.
- Use `RecordingNoticeSender` instead of a live messaging API.
- Use `Clock.fixed(...)` for deterministic timestamps.

`ReservationService` does not know whether Spring, CDI, or Guice exists. That lets unit tests **assemble only the fragment of the graph relevant to the behavior under test**.

## 4. Plain Java Unit Tests: Instantiating the Consumer via Constructor

No mocking library is needed for this example. Because each contract has one abstract method, lambdas serve cleanly as **test doubles**. Each test creates its own collaborators so state from one test never leaks into another.

Save **`ReservationUnitCheck.java`** in the same directory as `ReservationExample.java`:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;

public final class ReservationUnitCheck {
    private static final Instant FIXED_TIME =
        Instant.parse("2026-01-10T10:15:30Z");
    private static final Clock FIXED_CLOCK =
        Clock.fixed(FIXED_TIME, ZoneOffset.UTC);

    public static void main(String[] args) {
        validConfirmationUsesInjectedCollaborators();
        invalidIdDoesNotCallCollaborators();
        storeFailurePreventsNotification();
        senderFailureIsObservable();
        missingDependencyFailsAtConstruction();
        testFixturesKeepTheirOwnState();
        System.out.println("PASS: 6 pure-Java reservation unit checks");
    }

    private static void validConfirmationUsesInjectedCollaborators() {
        List<String> events = new ArrayList<>();
        List<ReservationExample.Reservation> saved = new ArrayList<>();
        ReservationExample.ReservationStore store = reservation -> {
            events.add("save");
            saved.add(reservation);
        };
        ReservationExample.NoticeSender sender = id -> {
            events.add("send");
            check("BK-100".equals(id), "Wrong notice id");
        };

        ReservationExample.ReservationService service =
            new ReservationExample.ReservationService(
                store, sender, FIXED_CLOCK);
        ReservationExample.Reservation result = service.confirm("BK-100");

        check(saved.size() == 1 && saved.get(0) == result,
            "Service must save and return the same confirmed reservation");
        check(FIXED_TIME.equals(result.confirmedAt()),
            "Service must take time from injected Clock");
        check(events.equals(Arrays.asList("save", "send")),
            "Store must be called before sender");
    }

    private static void invalidIdDoesNotCallCollaborators() {
        AtomicInteger calls = new AtomicInteger();
        ReservationExample.ReservationService service =
            new ReservationExample.ReservationService(
                reservation -> calls.incrementAndGet(),
                id -> calls.incrementAndGet(),
                FIXED_CLOCK);

        boolean rejected = false;
        try {
            service.confirm(" ");
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }
        check(rejected && calls.get() == 0,
            "Invalid input must not cause side effects");
    }

    private static void storeFailurePreventsNotification() {
        AtomicInteger sends = new AtomicInteger();
        ReservationExample.ReservationStore failingStore = reservation -> {
            throw new IllegalStateException("Storage unavailable");
        };
        ReservationExample.ReservationService service =
            new ReservationExample.ReservationService(
                failingStore, id -> sends.incrementAndGet(), FIXED_CLOCK);

        boolean failed = false;
        try {
            service.confirm("BK-FAIL");
        } catch (IllegalStateException expected) {
            failed = "Storage unavailable".equals(expected.getMessage());
        }
        check(failed && sends.get() == 0,
            "After save failure, sender must not be called");
    }

    private static void senderFailureIsObservable() {
        List<ReservationExample.Reservation> saved = new ArrayList<>();
        ReservationExample.ReservationService service =
            new ReservationExample.ReservationService(
                saved::add,
                id -> { throw new IllegalStateException("Sender unavailable"); },
                FIXED_CLOCK);

        boolean failed = false;
        try {
            service.confirm("BK-SEND-FAIL");
        } catch (IllegalStateException expected) {
            failed = "Sender unavailable".equals(expected.getMessage());
        }
        check(failed && saved.size() == 1,
            "Send failure must be visible; save already happened");
    }

    private static void missingDependencyFailsAtConstruction() {
        boolean rejected = false;
        try {
            new ReservationExample.ReservationService(
                null, id -> {}, FIXED_CLOCK);
        } catch (NullPointerException expected) {
            rejected = "store".equals(expected.getMessage());
        }
        check(rejected, "Missing required store must fail at construction");
    }

    private static void testFixturesKeepTheirOwnState() {
        ReservationExample.InMemoryReservationStore first =
            new ReservationExample.InMemoryReservationStore();
        ReservationExample.InMemoryReservationStore second =
            new ReservationExample.InMemoryReservationStore();

        ReservationExample.ReservationService service =
            new ReservationExample.ReservationService(
                first, id -> {}, FIXED_CLOCK);
        service.confirm("BK-ONLY-FIRST");

        check(first.find("BK-ONLY-FIRST") != null,
            "First fixture must receive the save");
        check(second.find("BK-ONLY-FIRST") == null,
            "Independent fixture must not receive the first fixture's state");
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
```

Run the business-logic tests independently:

```bash
javac ReservationExample.java ReservationUnitCheck.java
java ReservationUnitCheck
```

Expected output:

```text
PASS: 6 pure-Java reservation unit checks
```

The `check(...)` calls throw `AssertionError` directly, so they do not depend on Java's `-ea` flag. There is no `@SpringBootTest`, `SeContainerInitializer`, or `Guice.createInjector(...)`. Leaving out the container is **an intentional choice**: these tests verify only `ReservationService`'s responsibilities.

### 4.1. Conclusions Permitted from These Unit Tests

| Check | What It Actually Proves |
| --- | --- |
| `validConfirmationUsesInjectedCollaborators` | Data and clock are used properly; save runs before send |
| `invalidIdDoesNotCallCollaborators` | Invalid input is rejected before any side effects |
| `storeFailurePreventsNotification` | Store errors halt the flow before sending |
| `senderFailureIsObservable` | Sender failures are not swallowed, though save already ran |
| `missingDependencyFailsAtConstruction` | Constructor enforces required dependencies |
| `testFixturesKeepTheirOwnState` | Separate fake/in-memory fixtures do not leak state |

Unit tests **do not prove** production bindings exist, that the database adapter persists durably, or that notices reach users. Notably, the example intentionally exposes **save succeeded while send failed**. If reliable delivery is required, a transaction/outbox or retry/idempotency design is needed; DI does not solve consistency automatically.

## 5. What Should Container-Booting Tests Prove?

When replacing manual composition roots with a container, new bugs can arise even when every unit test passes:

- An interface has multiple implementations with no clear qualifier or precedence.
- The container cannot locate a bean/binding or producer for a required dependency.
- A `@Provides` factory returns `null` or throws an exception.
- Environment configuration picks the wrong adapter.
- Singleton or request scopes create/retain the wrong instances; resources close before consumers finish.
- A new component is omitted from bean discovery, module bindings, or scan configuration.

A **container smoke test** should boot the runtime with a **meaningful wiring configuration**, ask the container for an entry point, and verify a few critical connections and scopes. Do not repeat every unit test scenario: the goals are different.

```mermaid
flowchart LR
    Test["Container smoke test"] --> Bootstrap["Bootstrap CDI / Guice / Spring"]
    Bootstrap --> Resolve["Resolve ReservationService"]
    Resolve --> Exercise["Invoke one representative behavior"]
    Exercise --> Check["Observe adapters and scopes"]
    Check --> Cleanup["Close resources/container per contract"]
```

### 5.1. A Smoke Test Must Stay Close Enough to Real Configuration

If production uses `ApplicationModule` while a container test constructs an unrelated `FakeTestModule`, passing only proves **that test-only module** works. It does not prove production wiring is right.

Two effective design approaches:

1. **Reuse the real configuration/module** and deliberately override **external infrastructure boundaries** (such as a test database, test sink, or an app-supported in-memory profile). The test then exercises production wiring.
2. **Test a single isolated module with a focused scope**, such as a notification module, and name the test strictly for that scope. Never claim it validates the entire application.

Using fakes inside a container test **is not wrong**, provided you track which bindings are being tested and which were overridden. Whenever a change touches qualifiers or scopes, verify the test actually exercises that configuration.

## 6. Separate Container Smoke Test Example with Guice

To illustrate a container, we use **Google Guice**. `ReservationExample` from Section 3 **still does not import Guice**; only the wiring test brings in Guice. That distinction matters: unit tests compile with the plain JDK, whereas DI integration tests require the Guice library.

Create **`GuiceWiringCheck.java`** next to `ReservationExample.java`:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import com.google.inject.AbstractModule;
import com.google.inject.Guice;
import com.google.inject.Injector;
import com.google.inject.Provides;
import com.google.inject.Singleton;

public final class GuiceWiringCheck {
    // Application module for the in-memory profile under test.
    // In real projects, smoke tests should reuse deployment modules/profiles.
    public static final class InMemoryAppModule extends AbstractModule {
        @Override
        protected void configure() {
            bind(Clock.class).toInstance(Clock.fixed(
                Instant.parse("2026-01-10T10:15:30Z"), ZoneOffset.UTC));
        }

        @Provides
        @Singleton
        ReservationExample.ReservationStore store() {
            return new ReservationExample.InMemoryReservationStore();
        }

        @Provides
        @Singleton
        ReservationExample.NoticeSender sender() {
            return new ReservationExample.RecordingNoticeSender();
        }

        @Provides
        ReservationExample.ReservationService service(
                ReservationExample.ReservationStore store,
                ReservationExample.NoticeSender sender,
                Clock clock) {
            // Service constructor needs no Guice annotations.
            return new ReservationExample.ReservationService(
                store, sender, clock);
        }
    }

    public static void main(String[] args) {
        Injector injector = Guice.createInjector(new InMemoryAppModule());

        ReservationExample.ReservationService service =
            injector.getInstance(ReservationExample.ReservationService.class);
        ReservationExample.ReservationStore store =
            injector.getInstance(ReservationExample.ReservationStore.class);
        ReservationExample.NoticeSender sender =
            injector.getInstance(ReservationExample.NoticeSender.class);

        check(store == injector.getInstance(
                ReservationExample.ReservationStore.class),
              "Store binding must reuse the scoped instance");
        check(sender == injector.getInstance(
                ReservationExample.NoticeSender.class),
              "Sender binding must reuse the scoped instance");

        ReservationExample.Reservation result = service.confirm("BK-GUICE");

        ReservationExample.InMemoryReservationStore actualStore =
            (ReservationExample.InMemoryReservationStore) store;
        ReservationExample.RecordingNoticeSender actualSender =
            (ReservationExample.RecordingNoticeSender) sender;

        check(actualStore.find("BK-GUICE") == result,
              "Service must receive the store bound by injector");
        check(actualSender.sent().equals(List.of("BK-GUICE")),
              "Service must receive the sender bound by injector");
        check(result.confirmedAt().equals(
                Instant.parse("2026-01-10T10:15:30Z")),
              "Injector must provide the configured Clock");

        System.out.println("PASS: Guice container wiring checks");
    }

    private static void check(boolean ok, String message) {
        if (!ok) {
            throw new AssertionError(message);
        }
    }
}
```

The Guice file **cannot compile with the JDK alone**: you must add Guice and its dependencies to the classpath, then compile `ReservationExample.java` and `GuiceWiringCheck.java` inside a project configured with those libraries. The `PASS` line is the **expected output when the test passes**, not an observed run output within this article:

```text
PASS: Guice container wiring checks
```

`InMemoryAppModule` binds three dependencies. Two `@Provides @Singleton` methods supply the store and sender shared within the injector. The third `@Provides` method builds the service via its plain Java constructor. The test:

1. **Boots the Guice injector** instead of assembling the graph manually.
2. Requests the injector to resolve `ReservationService`.
3. Checks repeated lookups of store/sender to verify the scope of **the two singleton-configured bindings**.
4. Invokes one representative behavior and observes that the service truly uses the container-supplied instances.
5. Verifies the fixed `Clock` was bound properly.

If `InMemoryAppModule` is replaced by a production module using a database or HTTP client, the test environment must supply suitable test resources. Never turn a wiring check into a test that hits live production services.

### 6.1. Why Does the Example Need No `@Inject` on the Service?

Because `@Provides` invokes the constructor directly:

```java
return new ReservationExample.ReservationService(store, sender, clock);
```

Guice resolves the three parameters for the provider method; the service is instantiated via its constructor just like plain Java. That is **DI at the configuration layer**, not a service locator inside business logic. If you remove the provider and want Guice to instantiate `ReservationService` from its constructor directly, configure constructor injection per Guice's API (e.g., `@Inject` or an explicit constructor binding) while ensuring bindings exist for every parameter.

### 6.2. The Same Principle Applies in Jakarta CDI or Spring

With **Jakarta CDI**, a container test using a compatible CDI runtime can start `SeContainer`, resolve beans by type/qualifier, execute a short flow, and close the container/context. With **Spring**, a test loading an `ApplicationContext` can verify bean registration, qualifiers, profiles, scopes, and lifecycles. Bootstrap syntax differs, yet **the questions remain identical**:

- Does the container find every required component?
- Does every single-valued injection point resolve to exactly one implementation?
- Do scopes create or reuse instances as expected?
- Are configuration profiles and property values applied properly?
- When the test finishes, who closes the container and the resources it owns?

Never conclude “unit tests must use `@SpringBootTest`” just because a project uses Spring. Service logic that needs no framework should be tested via constructor injection and fakes. Boot a context only when **what needs proving belongs to the context**.

## 7. Scope and Lifecycle Are Valid Reasons for Container Tests

A unit test constructing `new ReservationService(...)` proves the consumer uses the objects passed to it. It is **not enough** to prove the container configured singletons, request scopes, or producers/disposers accurately.

For example, if an application-scoped service holds onto a request-bound dependency, bugs may appear only across consecutive requests. If a shared client gets closed inside one service, remaining consumers break. Hence, to verify scopes:

| Rule to Verify | Meaningful Check |
| --- | --- |
| Two consumers must share an immutable instance or shareable adapter | Resolve both consumers from the same container and observe identity/behavior in scope |
| Two requests must never share request state | Create two valid request scopes and verify independent state |
| Provider/factory must create a fresh resource per task | Invoke twice per contract, tracking IDs, lifecycle, and cleanup |
| Container must clean up managed beans when scope ends | Close context/container and inspect close/callback hooks on a test adapter |
| Shared client must not close when one consumer finishes | Call a second consumer after the first finishes, before the owner closes |

**Be careful with proxies:** for certain scopes, containers inject **client proxies** forwarding to contextual instances. Comparing two references with `==` may compare the same proxy rather than proving the underlying target instances match. When testing CDI/Spring scopes, rely on framework semantics and contextual instance identity/behavior inside the active context rather than comparing proxies blindly.

### 7.1. Container and Resource Ownership

In unit tests, tests create fakes and clean them up if a fake implements `close()`. In container tests, **the runtime manages components within its scope** according to its rules, though you cannot assume every external resource closes automatically.

CDI SE provides `SeContainer` implementing `AutoCloseable`, allowing `try-with-resources`. In **Guice**, `Injector` itself has no universal `AutoCloseable` contract covering all bindings; applications must organize cleanup for owned resources. In Spring, closing contexts and triggering lifecycle callbacks depends on how the test creates/manages the context.

If two tests share a context holding mutable state, establish a reset strategy or create separate scopes/fixtures. Avoid sharing one mutable singleton across every test just to save container startup time; a fast test polluted by stale state is less trustworthy.

## 8. Pick Tests by Risk Instead of Booting the Container Everywhere

A practical strategy is **placing each rule at the nearest testing layer with enough information to prove it**.

| Scenario | Preferred Test Layer | Explanation |
| --- | --- | --- |
| Validating blank booking ID | Unit test | Needs only the service and fakes |
| Proving service calls store before sender | Unit test | Observe call order via test doubles |
| Changing a pure fee calculation | Unit test | Unrelated to bean registration mechanics |
| Adding a new implementation and qualifier | Container test | Must verify resolution policy |
| Modifying a Guice module or CDI producer | Container test | Directly modifies wiring mechanics |
| Changing scope of a mutable dependency | Container/scope test | Must verify behavior inside the actual context |
| Changing JDBC SQL or mappings | Adapter integration test | Needs a test DB or matching resource |
| Changing real notification delivery | Adapter/integration or E2E test | Must observe real protocols and failure modes |
| Changing an entire HTTP request route | HTTP integration or E2E test | Multiple layers must collaborate |

There is no mandatory fixed ratio of unit/container/integration tests. Favor checks with **fast feedback and clear fault localization** for local rules, supplemented by integration tests at risky boundaries.

### 8.1. Test Doubles Must Be Simple Without Hiding Contract Bugs

A fake repository in a unit test can append to a `List` to observe outputs, yet will not reproduce transactions, unique constraints, or concurrent consistency. Whenever a service depends on those guarantees, add tests against real adapters or an integration environment.

Never mock **the service under test itself** and merely verify the mock returns what you configured. Unit tests only add value when executing **the real consumer code** against controlled collaborators.

Likewise, tests tied tightly to the call order of every internal method become fragile under valid refactors. Assert call order only when ordering is **an observable contract** or business invariant—such as never sending a notice before saving succeeds.

## 9. Common Mistakes When Mixing Both Test Groups

### 9.1. Booting the Entire Framework to Test One `if`

A `@SpringBootTest` or CDI container test exercising `bookingId == null` pulls in dozens of beans, configuration properties, profiles, and sometimes external resources. When the goal is just input validation, use a plain unit test.

### 9.2. Testing Only with Fakes and Assuming Production Wiring Works

A unit test creating `new ReservationService(fakeStore, fakeSender, fixedClock)` passes even if production forgot to bind `NoticeSender`. Only a container test running the **relevant deployment configuration** catches that wiring omission.

### 9.3. Using a Test Module Completely Unrelated to Production

If a container test re-declares every fake in an isolated module disconnected from production modules, it never validates production bindings or qualifiers. Reuse or compose the real configuration with targeted, documented overrides, making clear what was replaced.

### 9.4. Using `Clock.systemUTC()` in Every Unit Test

Timestamps will vary across runs and make tests environment-sensitive. Inject `Clock.fixed(...)` for repeatable assertions. Test real system-clock interaction only where genuine integration requires it.

### 9.5. Failing to Clean Up Scopes/Containers After Tests

A lingering context, connection pool, thread, or subscription can pollute subsequent tests or hang the process. Tests must identify **the owner** and call runtime-appropriate cleanup. Never assume the garbage collector will close resources.

### 9.6. Overlooking Late-Triggered Errors

A container can start cleanly while a provider only instantiates an object on invocation, or a request context only activates inside a request. Therefore, container tests should **resolve the right entry point and exercise one short behavior**, rather than merely checking that bootstrap throws no exception.

### 9.7. Pulling the Container into Business Logic

If a service calls `injector.getInstance(...)` or `applicationContext.getBean(...)` deep inside a method, real dependencies become hidden. That makes unit tests awkward and recreates a service locator. Keep container lookups in bootstrap/adapters and inject dependencies via constructors.

## 10. Workflow for Organizing Tests in a DI Module

1. **Map the consumer's dependencies.** Identify direct collaborators: stores, senders, clocks, policies.
2. **Keep constructors easy to invoke in plain Java.** Never require a container to instantiate a service when testing logic.
3. **Write unit tests for rules and error paths.** Create fresh doubles per test; fix time; assert data and required side effects.
4. **Centralize DI configuration in the composition root.** For containers, define clear modules/bean configs and qualifiers.
5. **Write a focused container smoke test.** Reuse relevant config; resolve entry points via the container; check key wiring and scopes.
6. **Add integration tests for real adapters.** Verify databases, HTTP, queues, transactions, or lifecycles in test environments.
7. **Ensure isolation and cleanup.** Each test controls the state, contexts, and resources it owns.
8. **Classify failures by layer.** Data assertions indicate business bugs; unsatisfied bindings indicate composition bugs; SQL timeouts indicate infrastructure/integration issues.
9. **Run at the right feedback cadence.** Unit tests usually run continuously on edits; container and external integration tests run on wiring/infrastructure changes and in appropriate project CI stages.

### Self-Check Exercise

A payment application has `PaymentService` taking `PaymentGateway`, `FraudRule`, and `Clock`. Production selects `CardGateway` via a qualifier; the service lives for the application lifetime, while each payment requires a fresh transaction. Currently, every test boots the Spring context and shares one database.

Try redesigning the test suite:

1. Does rejecting invalid payment data belong in a **unit test** or a **container test**? Which test doubles are needed?
2. To prove the qualifier selects `CardGateway`, which boundary must be tested?
3. How can you verify each transaction has its own lifecycle and closes properly when business logic throws?
4. If all unit tests shared one mutable singleton fake, what errors could arise?
5. Container bootstrap passes, yet the first request fails due to a lazy transaction provider. What step should the container smoke test add?
6. Which tests need a real database or test environment, and which should stay decoupled from it?

One possible solution: unit-test `PaymentService` with a fake gateway, fake fraud rule, and `Clock.fixed`; use container tests to verify production qualifiers/bindings and transaction scope/providers in a valid context; use adapter integration tests for real transactions and databases against test infrastructure. Build independent fixtures, clean up via the proper owner, and boot the container only when container mechanics themselves are what need proving.

**Key takeaway:** **Unit tests prove consumer behavior once dependencies are supplied; container tests prove the mechanism supplying and wiring dependencies works accurately.** Constructor injection lets both test layers stay separate: plain Java verifies business rules fast, while CDI/Guice/Spring contexts are used selectively to check bindings, qualifiers, scopes, and lifecycles. Real-resource or test-environment integration tests then confirm infrastructure guarantees that neither unit tests nor container smoke tests cover.

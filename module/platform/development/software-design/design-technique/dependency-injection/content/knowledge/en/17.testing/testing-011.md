# Keeping Data and Dependency State Independent Across Tests

A test can **pass when run alone yet fail when the full suite runs**. Often the root cause is not the logic under test, but **leftover state from an earlier run**: a fake repository retaining data, a mock preserving call counts, an uncleared static cache, an unreturned shared connection, or a clock tied to wall-clock time.

**Dependency Injection (DI)** helps solve this by letting each test **supply its own collaborators**. However, receiving dependencies through constructors does not automatically make tests independent: if multiple tests inject **the exact same stateful instance**, they can still interfere with one another. You must explicitly design *fixture creation boundaries, sharing scope, input data, and resource ownership*.

This lesson belongs to the **Testing** chapter of **Dependency Injection and Inversion of Control (IoC)**. We will practice constructor injection in plain Java, build fresh fixtures for each test, manage stateful fakes, control time with `Clock`, separate business tests from wiring tests, and prepare for scenarios involving DI containers, databases, or parallel test execution.

## 1. What Makes Two Tests Independent?

A test is independent when **its outcome does not depend on whether another test ran, ran before or after it, or left any state behind**. It must prepare its own data, exercise the behavior under test, evaluate the outcome, and clean up any resources it owns.

For example, suppose two tests share one `InMemoryBookingRepository`:

```text
Test A:
  save("BK-001")
  assert find("BK-001") != null

Test B:
  assert find("BK-001") == null
```

If both use the **same repository**, Test B passes only when run before Test A. That is **test pollution**: a test is affected by state left behind by another test. If each test instantiates a fresh repository, both pass in any order.

Sources of state that can cause pollution:

| Where State Lives | Examples | Typically Appropriate Measure |
| --- | --- | --- |
| Fake/mock objects | Recorded `save(...)` calls, `send(...)` counters | Instantiate fresh fakes in each test |
| In-memory repositories | `Map<String, Booking>` holding bookings from an earlier test | Create a fresh repository or isolated data store |
| Mutable `static`/singleton fields | Global caches, counters, registries | Avoid shared state; if unavoidable, isolate and clean explicitly |
| Clocks/random/IDs | `Instant.now()`, fresh UUIDs, unfixed random seeds | Inject `Clock`, ID generators, or controllable random sources |
| External resources | Files, databases, queues, servers, environment variables | Use test-dedicated resources with explicit cleanup and ownership |
| DI containers | Stateful singleton beans, cached contexts | Understand scopes, isolate test data, and verify reset/cleanup |

**Independence does not mean every object in every test must be distinct.** An immutable constant, enum definition, or read-only dataset causes no pollution and can be shared. What to avoid is **unintentionally shared mutable state**.

## 2. How Does DI Support Test Isolation?

With constructor injection, `BookingService` declares the collaborators it needs:

```java
final class BookingService {
    private final BookingRepository repository;
    private final BookingNotifier notifier;
    private final java.time.Clock clock;

    BookingService(BookingRepository repository,
                   BookingNotifier notifier,
                   java.time.Clock clock) {
        this.repository =
            java.util.Objects.requireNonNull(repository, "repository");
        this.notifier =
            java.util.Objects.requireNonNull(notifier, "notifier");
        this.clock =
            java.util.Objects.requireNonNull(clock, "clock");
    }
}
```

In production, the **composition root** builds the real repository and notifier and injects them into the service. In unit tests, **each test acts as a miniature composition root**: it creates its own fake/repository, picks a fixed clock, and calls that exact constructor.

```mermaid
flowchart TB
    subgraph A["Test A — fixture A"]
        RA["Repository A"]
        NA["Notifier A"]
        CA["Clock.fixed(...) A"]
        RA --> SA["BookingService A"]
        NA --> SA
        CA --> SA
    end
    subgraph B["Test B — fixture B"]
        RB["Repository B"]
        NB["Notifier B"]
        CB["Clock.fixed(...) B"]
        RB --> SB["BookingService B"]
        NB --> SB
        CB --> SB
    end
```

In this diagram, Test A and Test B share no edges between stateful objects. When A saves a booking into repository A, B cannot observe that record. Both tests also have separate notifier call counters. This is a practical benefit of **IoC**: the service holds no authority to create or look up global collaborators; the constructor caller controls the graph used in each test run.

An important distinction: **DI is the dependency-passing mechanism; independence is the policy for creating and using instances in tests**. Simply adding `@Inject` or using a mocking framework does not make that policy right automatically.

## 3. A Small Yet Easy-to-Hit Anti-Pattern

Consider these tests:

```java
// Illustrative anti-pattern: classes are defined in the example sections below.
final class SharedTests {
    static final InMemoryBookingRepository REPOSITORY =
        new InMemoryBookingRepository();
    static final BookingAppTest.RecordingNotifier NOTIFIER =
        new BookingAppTest.RecordingNotifier();

    static void testCreate() {
        BookingService service = new BookingService(
            REPOSITORY, NOTIFIER, java.time.Clock.systemUTC());
        service.create("BK-001", 100);
    }

    static void testEmptyRepository() {
        // Fails if testCreate runs first!
        if (REPOSITORY.findById("BK-001") != null) {
            throw new AssertionError("Repository must be empty");
        }
    }
}
```

Even though each test constructs a new `BookingService`, **both services share the same static repository and notifier**. The notifier's counter also accumulates, breaking “called only once” assertions because an earlier test incremented it.

Replace with:

```java
static void testCreate() {
    InMemoryBookingRepository repository =
        new InMemoryBookingRepository();
    BookingAppTest.RecordingNotifier notifier =
        new BookingAppTest.RecordingNotifier();
    BookingService service = new BookingService(
        repository, notifier,
        java.time.Clock.fixed(
            java.time.Instant.parse("2026-01-01T00:00:00Z"),
            java.time.ZoneOffset.UTC));
    // ... execute this test ...
}

static void testEmptyRepository() {
    InMemoryBookingRepository repository =
        new InMemoryBookingRepository();
    // Repository has not been mutated by any other test.
}
```

This is an illustrative pattern, not a standalone compilable file; `BookingAppTest.RecordingNotifier` is the fake defined in the test file in Section 6. When you see a field declared `static final`, **never assume it is immutable**: `final` only prevents reassigning the **reference**, not mutating the `Map` or counters inside it.

## 4. Designing Test Data, Fakes, and Fixtures per Test Scope

A fixture is the **set of objects and data required to run one test**. For the booking service, a fixture might consist of:

- A fresh `InMemoryBookingRepository`, initially empty.
- A fresh `RecordingNotifier`, initially with zero recorded calls.
- `Clock.fixed(...)` for a predictable timestamp.
- A fresh `BookingService`, receiving those three collaborators via its constructor.

A fixture should not silently perform a flurry of surprising actions upon construction. It should **set up a clear starting state**; the test decides when to call business methods and what scenario data to add.

```mermaid
flowchart LR
    Setup["Create fresh fixture"] --> Arrange["Arrange: prepare test data"]
    Arrange --> Act["Act: call method under test"]
    Act --> Assert["Assert: compare output + interactions"]
    Assert --> Cleanup["Cleanup: test-owned resources"]
```

This is the **Arrange – Act – Assert – Cleanup** structure. With plain Java fakes and in-memory objects without `close()`, explicit cleanup is rarely needed; instances become eligible for collection once the test ends and references drop. For files, connections, sockets, threads, or containers, cleanup must be explicit.

A small yet vital note: do not dump everything into a monolithic `BaseTest` that auto-configures dozens of dependencies when a test only needs two. Fixtures should be **small, clearly named, and transparent** so readers know each test's exact initial state.

## 5. Plain Java Application Example

We use `BookingService` with three dependencies. The repository persists bookings; the notifier records creation events; the clock supplies time. Business rules:

1. A booking must have an ID containing letters, digits, or hyphens, and a positive amount.
2. Duplicate booking IDs must not overwrite existing entries.
3. Notify only **after** the repository saves successfully.

Create `BookingApp.java` in a dedicated directory for this example to avoid class-name collisions with other lessons:

```java
import java.time.Clock;
import java.time.Instant;
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

final class Booking {
    private final String id;
    private final int amount;
    private final Instant createdAt;

    Booking(String id, int amount, Instant createdAt) {
        if (id == null || !id.matches("[A-Za-z0-9-]+")) {
            throw new IllegalArgumentException("Invalid bookingId");
        }
        if (amount <= 0) {
            throw new IllegalArgumentException("amount must be > 0");
        }
        this.id = id;
        this.amount = amount;
        this.createdAt = Objects.requireNonNull(createdAt, "createdAt");
    }

    String id() {
        return id;
    }

    int amount() {
        return amount;
    }

    Instant createdAt() {
        return createdAt;
    }
}

interface BookingRepository {
    void save(Booking booking);
    Booking findById(String id);
}

interface BookingNotifier {
    void onCreated(Booking booking);
}

final class InMemoryBookingRepository implements BookingRepository {
    // HashMap suffices for sequential test demo; not thread-safe by default.
    private final Map<String, Booking> bookings = new HashMap<>();

    @Override
    public void save(Booking booking) {
        Objects.requireNonNull(booking, "booking");
        if (bookings.containsKey(booking.id())) {
            throw new IllegalStateException("bookingId already exists");
        }
        bookings.put(booking.id(), booking);
    }

    @Override
    public Booking findById(String id) {
        return bookings.get(id);
    }

    int count() {
        return bookings.size();
    }
}

final class ConsoleBookingNotifier implements BookingNotifier {
    @Override
    public void onCreated(Booking booking) {
        System.out.println("NOTIFY " + booking.id());
    }
}

final class BookingService {
    private final BookingRepository repository;
    private final BookingNotifier notifier;
    private final Clock clock;

    BookingService(BookingRepository repository,
                   BookingNotifier notifier, Clock clock) {
        this.repository =
            Objects.requireNonNull(repository, "repository");
        this.notifier =
            Objects.requireNonNull(notifier, "notifier");
        this.clock = Objects.requireNonNull(clock, "clock");
    }

    Booking create(String id, int amount) {
        Booking booking = new Booking(id, amount, clock.instant());
        repository.save(booking);
        notifier.onCreated(booking);
        return booking;
    }
}

public class BookingApp {
    public static void main(String[] args) {
        // Composition root of the live program.
        InMemoryBookingRepository repository =
            new InMemoryBookingRepository();
        BookingNotifier notifier = new ConsoleBookingNotifier();
        BookingService service = new BookingService(
            repository, notifier, Clock.systemUTC());

        Booking result = service.create("BK-001", 250);
        System.out.println("CREATED " + result.id());
        System.out.println("SAVED "
            + (repository.findById(result.id()) == result));
    }
}
```

Compile and run with JDK 8 or later:

```bash
javac BookingApp.java
java BookingApp
```

Output:

```text
NOTIFY BK-001
CREATED BK-001
SAVED true
```

In the live program, the composition root explicitly picks `ConsoleBookingNotifier` and `Clock.systemUTC()`. In tests, we swap the notifier for a recording fake and the clock for a fixed instant, while **`BookingService`'s code stays untouched**.

## 6. Complete Tests: Creating a Fresh Fixture in Every Test

Create `BookingAppTest.java` in the same directory as `BookingApp.java`. This is a plain Java test suite using `main` and `AssertionError` to avoid dependencies on JUnit or mocking libraries.

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

public class BookingAppTest {
    // Immutable data safe to share across tests.
    private static final Instant FIXED_TIME =
        Instant.parse("2026-01-01T00:00:00Z");

    static final class RecordingNotifier implements BookingNotifier {
        int calls;
        Booking lastBooking;

        @Override
        public void onCreated(Booking booking) {
            calls++;
            lastBooking = booking;
        }
    }

    static final class Fixture {
        final InMemoryBookingRepository repository =
            new InMemoryBookingRepository();
        final RecordingNotifier notifier = new RecordingNotifier();
        final Clock clock = Clock.fixed(FIXED_TIME, ZoneOffset.UTC);
        final BookingService service =
            new BookingService(repository, notifier, clock);
    }

    public static void main(String[] args) {
        testCreateSavesAndNotifies();
        testDuplicateDoesNotNotifyAgain();
        testInvalidInputDoesNotTouchDependencies();
        testRepositoryFailureDoesNotNotify();
        testSeparateFixturesDoNotShareState();
        System.out.println("BookingAppTest PASSED");
    }

    static void testCreateSavesAndNotifies() {
        Fixture f = new Fixture(); // Created fresh; inherits no state from other tests.

        Booking booking = f.service.create("BK-001", 250);

        check(f.repository.findById("BK-001") == booking,
            "Did not save newly created booking");
        check(f.repository.count() == 1, "Store must contain one booking");
        check(booking.amount() == 250, "Incorrect amount");
        check(booking.createdAt().equals(FIXED_TIME), "Incorrect timestamp");
        check(f.notifier.calls == 1, "Must notify exactly once");
        check(f.notifier.lastBooking == booking,
            "Must notify with the right booking");
    }

    static void testDuplicateDoesNotNotifyAgain() {
        Fixture f = new Fixture();
        Booking first = f.service.create("BK-DUP", 100);

        boolean rejected = false;
        try {
            f.service.create("BK-DUP", 500);
        } catch (IllegalStateException expected) {
            rejected = true;
        }

        check(rejected, "Must reject duplicate bookingId");
        check(f.repository.findById("BK-DUP") == first,
            "Must not overwrite existing booking");
        check(f.repository.count() == 1, "Must not create a second booking");
        check(f.notifier.calls == 1,
            "Failed save must not send a notification");
    }

    static void testInvalidInputDoesNotTouchDependencies() {
        Fixture f = new Fixture();
        boolean rejected = false;

        try {
            f.service.create("", 100);
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }

        check(rejected, "Must reject invalid ID");
        check(f.repository.count() == 0, "Must not save invalid data");
        check(f.notifier.calls == 0, "Must not notify on invalid data");
    }

    static void testRepositoryFailureDoesNotNotify() {
        // Dedicated fake dependency for the repository-failure scenario.
        BookingRepository failingRepository = new BookingRepository() {
            @Override
            public void save(Booking booking) {
                throw new IllegalStateException("storage failed");
            }

            @Override
            public Booking findById(String id) {
                return null;
            }
        };
        RecordingNotifier notifier = new RecordingNotifier();
        BookingService service = new BookingService(
            failingRepository, notifier,
            Clock.fixed(FIXED_TIME, ZoneOffset.UTC));

        boolean failed = false;
        try {
            service.create("BK-FAIL", 120);
        } catch (IllegalStateException expected) {
            failed = true;
        }

        check(failed, "Repository error must propagate");
        check(notifier.calls == 0,
            "Must not notify when repository did not save");
    }

    static void testSeparateFixturesDoNotShareState() {
        Fixture a = new Fixture();
        Fixture b = new Fixture();

        a.service.create("BK-SAME", 100);
        check(b.repository.findById("BK-SAME") == null,
            "Fixture B must not see A's data");
        check(b.notifier.calls == 0,
            "Notifier B must not receive calls from A");

        // Same ID can be used since the two stores are distinct instances.
        b.service.create("BK-SAME", 200);
        check(a.repository.findById("BK-SAME").amount() == 100,
            "A's data must not be overwritten by B");
        check(b.repository.findById("BK-SAME").amount() == 200,
            "B must retain its own data");
        check(a.notifier.calls == 1 && b.notifier.calls == 1,
            "Each notifier records only its own fixture's calls");
    }

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
```

Run:

```bash
javac BookingApp.java BookingAppTest.java
java BookingAppTest
```

Expected output:

```text
BookingAppTest PASSED
```

The tests share the same **immutable `FIXED_TIME`** yet never share repositories or notifiers. The first test creates a booking; the second prepares its own duplicate booking; the third deliberately supplies invalid input; the fourth injects a failing repository; and the last proves two fixtures keep independent data and call counters.

**Key takeaway:** every test can run without another test preparing data beforehand. `testCreateSavesAndNotifies()` does not have to run for `testDuplicateDoesNotNotifyAgain()` to have data; the duplicate test creates its own state.

## 7. Why Creating Fresh Fixtures Beats Calling `reset()`

You could write a fake with a clear method and reuse that fake across tests:

```java
// Illustrates an approach where fields are easy to miss.
sharedRepository.clear();
sharedNotifier.resetCount();
sharedNotifier.resetLastBooking();
```

This carries several risks:

1. When a new field like `lastError` or `events` is added to the fake, maintainers must remember to update `reset()`.
2. A test can forget to reset, making results order-dependent.
3. If tests run in parallel, Test A can reset right while Test B is using the instance.
4. If services or other objects retain references, resetting the fake might not clear all related state.

**Creating fresh instances per test is usually simpler and clearer** for lightweight in-memory fakes/repositories. Resetting can still fit when a dependency is extremely expensive or a framework defines a reliable cleanup mechanism. Even then, control ownership, reset scope, and concurrency rather than treating reset as the default.

With mocking libraries, resetting recorded invocations also does not automatically clean up databases, files, caches, message queues, or other changes the mock does not own.

## 8. Isolate Input Data Too, Not Just Mocks

A test with its own fake can still share **mutable input data**:

```java
// Illustrative anti-pattern:
static final java.util.List<String> SHARED_ITEMS =
    new java.util.ArrayList<>();

static void testA() {
    SHARED_ITEMS.add("BK-001");
}

static void testB() {
    if (!SHARED_ITEMS.isEmpty()) {
        throw new AssertionError("Expected fresh test to have empty data");
    }
}
```

Instead of mutating a shared static list across tests, create fresh input data in setup:

```java
java.util.List<String> ids = new java.util.ArrayList<>();
ids.add("BK-001");
// ids belongs to the running test; other tests create fresh lists.
```

If a fixture receives a mutable domain object and a fake stores that exact reference, mutating the object after the call can make assertions about **what was sent earlier** unreliable. When contracts demand snapshots, fakes or test DTOs can capture immutable copies upon recording. You do not need to deep-copy everything: decide based on data contracts, and prefer **immutable value objects** for values you assert on.

**Test names and IDs** can also collide when touching external resources. Reusing `BK-001` across two fresh repositories is valid because the two in-memory stores are separate. Yet if two tests both insert `BK-001` into **the same shared DB table**, they collide even though their Java services and fakes are separate instances.

## 9. Clocks, Randomness, and Execution Order Must Be Controllable

Many seemingly independent tests actually depend on unstable data sources:

```java
// Flaky test if asserting an exact timestamp:
java.time.Instant now = java.time.Instant.now();
```

If logic needs time, have the service accept `Clock` and pass `Clock.fixed(...)` in tests:

```java
java.time.Instant expected =
    java.time.Instant.parse("2026-01-01T00:00:00Z");
java.time.Clock testClock =
    java.time.Clock.fixed(expected, java.time.ZoneOffset.UTC);
```

A fixed clock **does not simulate a full time system**; to test step-by-step expiration, use an advanceable `Clock` or create fresh fixtures at specific timestamps.

Similarly, for system-generated IDs, inject an `IdGenerator` or a factory taking a fixed seed/configuration in tests. When randomness is involved, avoid tying assertions to **unpredictable values** unless randomness itself is what is being verified.

As for ordering, never fix test pollution by “making Test A run before B” or calling `Thread.sleep(...)` to wait on another test. That merely hides the coupling. Each test should create its own data, and async synchronization should rely on explicit signals or conditions.

## 10. When Using JUnit or a Testing Framework

The `main` examples above show fixture creation clearly in plain Java. In JUnit, the equivalent idea is initializing dependencies inside **each test method** or `@BeforeEach`.

JUnit 5 skeleton example:

```java
// Illustrates JUnit Jupiter; requires JUnit 5 dependencies.
// Business classes are those from BookingApp.java.
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class BookingServiceJUnitTest {
    private InMemoryBookingRepository repository;
    private BookingService service;

    @BeforeEach
    void setUp() {
        repository = new InMemoryBookingRepository();
        BookingNotifier noOpNotifier = booking -> { };
        service = new BookingService(repository, noOpNotifier,
            java.time.Clock.fixed(
                java.time.Instant.parse("2026-01-01T00:00:00Z"),
                java.time.ZoneOffset.UTC));
    }

    @Test
    void savesBooking() {
        Booking result = service.create("BK-JUNIT", 90);
        assertSame(result, repository.findById("BK-JUNIT"));
    }
}
```

`@BeforeEach` makes fixture boundaries explicit. Still, **having the framework create a new test class instance does not guarantee state outside the class is isolated**. A mutable `static` field, shared database, or singleton bean in a cached application context can survive across test methods. Inspect the true scope of every object, not just test annotations.

With mocking frameworks, creating fresh mocks in `@BeforeEach` or equivalent hooks resets call counts per test. If a test has to swap out numerous mocks mid-method, that may signal the fixture owns too many responsibilities or a single test is cramming multiple scenarios together.

## 11. When Testing with a DI Container: Context Caching Is Not Isolated Test Data

DI containers often manage **shared objects** per scope; test runners may cache application contexts to reduce startup overhead. This is a useful optimization, yet it can mislead test authors into assuming every test automatically starts with an empty repository or fresh singletons.

Distinguish carefully:

| What Can Be Reused | Risk | How to Control |
| --- | --- | --- |
| Application context/injector | Singleton beans retain state from earlier tests | Keep beans stateless, or organize isolated data / explicit resets |
| In-memory repository bean | Map data persists across multiple tests | Create per-test repositories, override bindings, or clear data deliberately |
| Test database | Records/sequences linger after transactions | Transaction rollbacks where appropriate, isolated schemas/test data, cleanup |
| Simulated external service | Request logs or fault scripts linger | Reset stub server or spin up isolated per-test servers |
| Request-scoped bean | Request scope inactive or leaked outside scope | Set up proper test request contexts and tear down after the test |

Containers may support **overriding bindings, dedicated profiles, resetting contexts, or marking contexts dirty**. API names and performance tradeoffs differ across Spring, Jakarta CDI, Guice, and similar tools. In Spring, for example, `@DirtiesContext` exists for cases where a context was mutated and must leave the cache; avoid sprinkling it everywhere just to paper over tests carrying excessive shared state.

**Singleton scope does not mean test independence.** If a singleton bean holds an `ArrayList` of processed events, later tests reuse that context and see stale events. Either remove unnecessary state from singletons or provision an isolated environment per test.

Moreover, a service unit test using fakes only proves service behavior. It **does not check** whether the container selects the right bean, qualifier, scope, or lifecycle; those require dedicated wiring/container tests.

## 12. Isolating External Resources: Files, Databases, Message Queues

### 12.1. Dedicated Temp Files per Test

If an adapter test writes files, never have every test write to the same `data/output.txt`. Use a dedicated temporary path and clean up in `finally`:

```java
// Standalone plain Java snippet: illustrates test file ownership.
java.nio.file.Path file =
    java.nio.file.Files.createTempFile("booking-test-", ".txt");
try {
    java.nio.file.Files.write(
        file,
        "BK-001".getBytes(java.nio.charset.StandardCharsets.UTF_8));
    String content = new String(
        java.nio.file.Files.readAllBytes(file),
        java.nio.charset.StandardCharsets.UTF_8);
    if (!"BK-001".equals(content)) {
        throw new AssertionError("Incorrect file content");
    }
} finally {
    java.nio.file.Files.deleteIfExists(file);
}
```

This snippet belongs inside a method declaring or handling `IOException`. It is not part of the two runnable files in Sections 5–6. If an adapter opens streams or connections, close them before deleting the file; some operating systems refuse to delete files still open.

### 12.2. Databases

For integration tests, you can use isolated databases/schemas, transaction rollbacks, unique test IDs, or suite-managed ephemeral environments. Each has limits:

- **Rollbacks** work when all operations run inside **the same controlled transaction**; they do not automatically undo work on other threads, separately committed transactions, sent emails, or published messages.
- **Truncating shared tables** can break concurrent tests; isolated databases/schemas or proper coordination are required.
- **Per-test unique IDs** reduce key collisions yet do not isolate sequences, global constraints, caches, or related tables.
- **Testcontainers or ephemeral databases** have startup cost, yet let you verify real schemas/SQL and reduce the risk of touching production data.

When testing repositories, verify outcomes via data actually written and read back, not just that a `JdbcBookingRepository` object instantiated cleanly.

### 12.3. Queues, Networks, and Asynchrony

If a test publishes events to a shared queue, messages may remain when the next test starts. Pick isolated queue/topic namespaces, dedicated consumer groups, or controlled queue draining, and wait for **an appropriate completion signal** before asserting. Avoid guessing delays with `sleep`.

Faking a gateway in unit tests isolates side effects, yet integration tests must still confirm real gateway calls work in a test environment with safe credentials and synthetic data.

## 13. Parallel Test Execution Exposes Hidden Dependencies

Two tests can pass sequentially yet fail in parallel if they share static caches, network ports, temporary directories, hardcoded IDs on a shared database, or mutable singletons.

```text
Test A: clears booking table
Test B: inserts booking BK-002
Test A: asserts table is empty      -> may fail
Test B: asserts booking exists      -> may fail if A cleared after B's insert
```

In independent testing, **never take sequential passes as proof of parallel safety**. Parallel execution requires isolating external resources and synchronizing any truly unavoidable shared state.

Nor should you “fix” it by locking the entire suite if you can supply separate databases, schemas, topics, or file paths: coarse locks reintroduce hidden coupling and mask unintended sharing. Locking or sequential execution may be necessary for genuinely exclusive resources, yet should be a documented decision.

The `HashMap` in our sequential example is not a thread-safe repository. Two tests using **two distinct `HashMap` instances** never conflict; yet if multiple threads touch **one** instance simultaneously, appropriate data structures and synchronization are required.

## 14. Independence Does Not Mean Avoiding Integration Tests

A test architecture should keep layers distinct:

| Test Layer | Subject Verified | Dependencies Used | Isolation Strategy |
| --- | --- | --- | --- |
| **Unit test** | `BookingService` rules | Fake repository/notifier, fixed clock | Fresh instances per test, self-prepared data |
| **Wiring test** | Composition root/container selects and wires right implementations | Controlled configuration, context/injector | Separate bindings/profiles, no polluted state |
| **Integration test** | Repository, DB, file, or gateway fulfills contract | Real test resources | Isolated DB/schema/path, reliable cleanup |
| **End-to-end test** | Full flow from input to outcome | Multiple real components | Isolated test environment, accounts, and data; managed side effects |

When a unit test fails, focus on service code and fake calls. When a wiring test fails, investigate bindings/scopes. When an integration test fails, examine schemas, configurations, transactions, and resource state. Separating objectives speeds up diagnosis and keeps tests from booting the whole system unnecessarily.

Not every test should run at the same level: **isolation and dependency realism should match the question the test is trying to answer**.

## 15. Common Pitfalls and Remedies

| Test Design Mistake | Consequence | Remedy |
| --- | --- | --- |
| Using `static final` for mutable fakes | Data and call counts leak across tests | Create fresh fakes/fixtures for each test |
| Test B relies on data created by Test A | Order-dependent results | Test B arranges all data it needs |
| Creating a new service while injecting the old repository | Still shares state through the dependency | Recreate **the entire stateful subgraph** per test |
| Calling `reset()` yet forgetting a new field | Leftover state, unpredictable tests | Prefer fresh instantiation or contract-complete resets |
| Using `Instant.now()` and comparing exact timestamps | Flaky due to wall-clock timing | Inject `Clock.fixed(...)` |
| Two integration tests share one file or DB ID | Collisions, overwrites, accidental deletes | Dedicated resources/namespaces and cleanup |
| Container caches mutable singletons without reset | Later tests observe earlier state | Adjust scope, bindings, or context isolation |
| Mocking only the repository and assuming SQL works | Adapter bugs go undetected | Integration-test repositories against a test DB |
| Enabling parallel execution over shared state | Race conditions and intermittent failures | Isolate resources or synchronize intentionally |
| Forgetting to close test-opened resources | Leaks handles, ports, connections, threads | `try-with-resources`, `finally`, or proper lifecycle hooks |

## 16. Checklist Before Adding a Test

1. **Identify what is under test:** service, wiring, adapter, or end-to-end flow?
2. **List all stateful dependencies:** repositories, fakes, caches, clocks, ID generators, files, DBs, queues, container contexts.
3. **Define fixture boundaries:** which mutable components are created fresh for this test?
4. **Prepare own inputs:** can this test pass even if no other test runs first?
5. **Use predictable data sources:** fixed clock, explicit IDs, test-defined inputs.
6. **Assert the right targets:** return values, saved state, and required interactions; avoid hidden log or order assumptions.
7. **Clean up owned resources:** temp files, transactions, connections, stub servers, and background work.
8. **Test repeatability:** does it pass alone, repeatedly, and in reversed order?
9. **If running in parallel:** are external resources, IDs, caches, and mutable singletons isolated or synchronized?
10. **When using a DI container:** could this test accidentally reuse a context or singleton bean from an earlier test?

## 17. Self-Practice Exercises

**Exercise 1 — Locate the pollution source.** A test class declares `static final RecordingNotifier NOTIFIER`. The first test calls the service twice; the second expects `NOTIFIER.calls == 0`. Explain why the second test depends on execution order, then refactor so each test gets its own notifier.

**Exercise 2 — Independent fixtures.** Extend `BookingAppTest` with `testCreateSecondBooking`. Create a `new Fixture()` and reuse the ID `BK-001` used by an earlier test. Assert the booking count is 1 and the notifier was called once. Explain why reusing the same ID causes no conflict here.

**Exercise 3 — Failing dependency.** Write a `FailingNotifier` that throws an exception in `onCreated(...)`. After calling `service.create(...)`, the repository may already hold the saved booking even though the request reports an error. Write a test proving this behavior and name stronger mechanisms (transactions/outbox or retry policy) if strong consistency is required. Tests alone do not create atomicity.

**Exercise 4 — Clock.** Replace `Clock.systemUTC()` with `Clock.fixed(...)` in a unit test checking `createdAt`. Explain why the test needs no `Thread.sleep(...)` and why a fixed clock produces repeatable results.

**Exercise 5 — Temp files.** Swap the fake repository for a file-writing adapter. Give each test a path created by `Files.createTempFile(...)`; read back the contents and delete in `finally`. Run two tests using the same booking ID and confirm they never touch the same file.

**Exercise 6 — Cached container.** An integration test uses a singleton `InMemoryBookingRepository` bean in a cached application context. Test A adds a booking; Test B assumes an empty repository. Propose two fixes: redesigning repository/context isolation, or clearing data explicitly before each test. Note limitations under parallel execution.

**Exercise 7 — Arbitrary order.** Reorder the test calls in `BookingAppTest.main(...)`. With proper fixtures, all tests still pass because each constructs its own state. Try introducing one shared static `savedBooking` variable to see how order becomes a problem.

**Exercise 8 — Distinguishing test levels.** A test uses `RecordingRepository` and checks the service called `save` once. Can you conclude the `INSERT` SQL statement in `JdbcBookingRepository` is right? *Answer:* no; an adapter integration test against a test schema and database is required.

**Conclusion:** constructor injection makes **supplying different dependencies per test** straightforward, yet true independence appears only when **mutable data and state are never shared unintentionally**. Create fresh fixtures, keep time and IDs controllable, define scope and ownership cleanly, and clean up external resources. With those principles, plain Java test suites run repeatably in any order and stay reliable as an application moves to a DI container.

# Creating the Object Under Test by Passing Dependencies Directly

In the **Testing** chapter of the **Dependency Injection (DI)** module, a practical benefit of **constructor injection** is that you can instantiate the class under test with `new` and **pass in dependencies controlled directly by the test**. There is no need to start a web server, open a database connection, or spin up a DI container just to verify a business rule.

This also illustrates **Inversion of Control (IoC)** clearly: the business class does not decide how to create its collaborators; an external component decides and provides them. In production, that component is usually the **composition root** or a DI container. During testing, **the test code itself handles the minimal wiring**, choosing simple, observable implementations.

This lesson focuses on the topic **“Creating the Object Under Test by Passing Dependencies Directly”**. We will build a **plain Java** example using constructor injection and small test doubles, test success, rejection, and failure branches, and then connect this to scope, lifecycle, and when to use integration tests.

After this lesson, you will be able to:

- Identify the **SUT (System Under Test)** and the collaborators it needs.
- Instantiate the SUT directly via its constructor and pass hand-written fakes/stubs/spies or lambdas conforming to the interface contracts.
- Structure a test using **Arrange – Act – Assert**, verifying **return values**, **side effects**, and **cases where dependencies must not be called**.
- Actively control time and nondeterministic inputs through dependencies such as `Clock`.
- Isolate state between tests and distinguish unit tests from integration tests that use a container or real resources.
- Explain why a DI container helps with wiring in production but is **not required** for unit testing a well-designed consumer.

## 1. Creating the SUT Is Assembling a Minimal Object Graph

The **SUT** is the object or unit of behavior that a test aims to verify. For example, a `BookingService` that confirms bookings needs:

1. `SeatAvailability`: answers whether a seat is still available.
2. `BookingStore`: saves booking information.
3. `ConfirmationSender`: sends a notification after saving succeeds.
4. `Clock`: determines the booking creation timestamp without depending on the test machine's real clock.

In production, the graph might look like this:

```mermaid
flowchart TB
    Root["Composition root / DI container"]
    Service["BookingService (SUT)"]
    Available["SeatAvailability"]
    Store["BookingStore"]
    Sender["ConfirmationSender"]
    Clock["Clock"]
    Real1["Availability API adapter"]
    Real2["Database adapter"]
    Real3["Email / queue adapter"]
    Root -->|creates and injects dependencies| Service
    Service --> Available
    Service --> Store
    Service --> Sender
    Service --> Clock
    Real1 -.->|implements| Available
    Real2 -.->|implements| Store
    Real3 -.->|implements| Sender
```

In a unit test, we **keep the SUT as is** and replace the I/O-related branches with objects controlled by the test:

```mermaid
flowchart LR
    Test["Test method"]
    SUT["new BookingService(...)"]
    Stub["Stub availability"]
    Fake["Fake store / recording list"]
    Spy["Recording sender"]
    Time["Clock.fixed(...)"]
    Test -->|Arrange| Stub
    Test -->|Arrange| Fake
    Test -->|Arrange| Spy
    Test -->|Arrange| Time
    Test -->|new + inject| SUT
    SUT --> Stub
    SUT --> Fake
    SUT --> Spy
    SUT --> Time
```

The test does not “fake” or alter the business code: it **supplies valid implementations of the published contracts**. The `BookingService` class does not need to know whether its dependencies come from production or a test.

### What Does a Test Need to Assemble?

Only what **the SUT's constructor or API actually requires**, plus the input data for the behavior under test. When testing an order confirmation rule, you should not boot an entire HTTP router, connection pool, scheduler, and email client.

**Note:** Not every class needs its own interface just for testing. An immutable value object like `Money` or a simple `DiscountPolicy` can be instantiated directly. Create an abstraction when it expresses a responsibility boundary, replaceable behavior, or a source of nondeterminism; do not introduce interfaces mechanically.

## 2. Why Creating Dependencies Inside a Service Makes Testing Hard

Here is an example of a design coupled to infrastructure:

```java
// Illustrates the problem; the infrastructure classes below are hypothetical.
final class TightlyCoupledBookingService {
    void book(String bookingId) {
        JdbcBookingStore store = new JdbcBookingStore();
        store.save(bookingId);

        SmtpConfirmationSender sender = new SmtpConfirmationSender();
        sender.confirmed(bookingId);
    }
}
```

To test `book`, the test might be forced to access a database, configure SMTP, intercept network traffic, or modify the code to plant special hooks. Even if a powerful mocking framework could be used, the root issue remains that the consumer **decides how to create its dependencies**.

The alternative:

```java
interface BookingStore {
    void save(Booking booking);
}

interface ConfirmationSender {
    void confirmed(Booking booking);
}

final class BookingService {
    private final BookingStore store;
    private final ConfirmationSender sender;

    BookingService(BookingStore store, ConfirmationSender sender) {
        this.store = java.util.Objects.requireNonNull(store);
        this.sender = java.util.Objects.requireNonNull(sender);
    }

    void persistAndNotify(Booking booking) {
        store.save(booking);
        sender.confirmed(booking);
    }
}
```

This snippet illustrates the structure, with the `Booking` type defined in the complete example later. The consumer now has **two explicit dependencies in its constructor**. Unit tests can supply two implementations that simply record calls, while the production composition root provides real adapters.

**Constructor injection does not force a test to use a mock framework:** if an interface has a single method, a lambda is a very concise test double; if you need to store state or support more complex behavior, you can write a dedicated fake class.

## 3. Choosing the Right Kind of Test Double

*Test double* is the general term for an object that stands in for a collaborator in a test. Some commonly used terms are:

| Kind | Purpose | Example in this lesson |
| --- | --- | --- |
| **Dummy** | Fills a required parameter but is never used in that scenario | A sender with an empty body when testing only validation errors that occur before I/O |
| **Stub** | Returns preprogrammed results to steer the SUT into a branch | `seatId -> false` causes the request to be rejected |
| **Fake** | Has a simple, working implementation, often replacing real infrastructure | A repository that stores `Booking` instances in an `ArrayList` |
| **Spy / recording double** | Records calls or arguments so the test can inspect them | `booking -> notifications.add(booking)` |
| **Mock** | An object with programmed interaction expectations verified via a framework or by the test | Expecting `confirmed` not to run when saving fails |

These names help **express intent**, rather than forming a rigid taxonomy with hard boundaries. An in-memory fake can both store data and act as a spy if the test inspects the recorded list.

Choose the **simplest option that adequately expresses the contract**:

```java
SeatAvailability alwaysAvailable = seatId -> true;
SeatAvailability neverAvailable = seatId -> false;
```

For a port with multiple methods, a small fake can be clearer than configuring dozens of mocking expectations. Avoid stubbing numerous methods that do not serve the scenario under test, and avoid asserting every internal call in exact order if that order is **not a business requirement**.

## 4. The Arrange – Act – Assert Workflow

A readable test typically has three phases:

| Step | What to do | Example |
| --- | --- | --- |
| **Arrange** | Prepare test data, test doubles, a fixed clock, and **instantiate the SUT via its constructor** | `BookingService service = new BookingService(available, store, sender, clock)` |
| **Act** | Invoke the **single primary behavior** under test | `Booking result = service.book("B-01", "S-01")` |
| **Assert** | Verify the result and the side effects relevant to the requirement | Result has the right timestamp; one save and one notification occurred |

Constructing the SUT should be visible right in the Arrange phase so readers know which dependencies the test is actually supplying. Create **a fresh fake for each test** if it holds state; never let a recording `List` from a previous test affect a subsequent test.

A test should verify **observable behavior** from the SUT's contract, without relying on reflection into private fields, internal method names, or how the SUT splits work into helpers. If the requirement is “do not send a confirmation when saving fails,” check that the sender receives no calls; do not check irrelevant details such as how many times a private method ran.

## 5. Complete Example: Instantiating the SUT Directly and Running Tests with the JDK

This example uses **Java 17 or later** for `record` and `String.isBlank()`. It does not use Spring, CDI, JUnit, Mockito, or a real server/database. Instead of JUnit, `main` invokes the test methods and throws `AssertionError` to report failures. The goal is to clearly show **how to assemble the SUT**; when moving to JUnit, the way dependencies are prepared via the constructor **remains unchanged**.

Save the entire contents into a single file `DirectInjectionTestingDemo.java`:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public class DirectInjectionTestingDemo {
    record Booking(String bookingId, String seatId, Instant createdAt) { }

    @FunctionalInterface
    interface SeatAvailability {
        boolean isAvailable(String seatId);
    }

    @FunctionalInterface
    interface BookingStore {
        void save(Booking booking);
    }

    @FunctionalInterface
    interface ConfirmationSender {
        void confirmed(Booking booking);
    }

    static final class SeatUnavailableException
            extends RuntimeException {
        SeatUnavailableException(String seatId) {
            super("Seat unavailable: " + seatId);
        }
    }

    // This is the SUT. No framework or infrastructure adapter dependencies.
    static final class BookingService {
        private final SeatAvailability availability;
        private final BookingStore store;
        private final ConfirmationSender sender;
        private final Clock clock;

        BookingService(
                SeatAvailability availability,
                BookingStore store,
                ConfirmationSender sender,
                Clock clock) {
            this.availability =
                    Objects.requireNonNull(availability, "availability");
            this.store = Objects.requireNonNull(store, "store");
            this.sender = Objects.requireNonNull(sender, "sender");
            this.clock = Objects.requireNonNull(clock, "clock");
        }

        Booking book(String bookingId, String seatId) {
            if (bookingId == null || bookingId.isBlank()
                    || seatId == null || seatId.isBlank()) {
                throw new IllegalArgumentException(
                        "Booking id and seat id must not be blank");
            }

            if (!availability.isAvailable(seatId)) {
                throw new SeatUnavailableException(seatId);
            }

            Booking booking = new Booking(
                    bookingId, seatId, Instant.now(clock));
            store.save(booking);
            sender.confirmed(booking);
            return booking;
        }
    }

    static Clock fixedClock() {
        return Clock.fixed(
                Instant.parse("2026-02-15T10:30:00Z"), ZoneOffset.UTC);
    }

    static void check(boolean condition, String reason) {
        if (!condition) {
            throw new AssertionError(reason);
        }
    }

    // 1. Happy path: verify the return value and two side effects.
    static void testSuccessfulBooking() {
        // Arrange: each test owns its own recording lists.
        List<Booking> saved = new ArrayList<>();
        List<Booking> notified = new ArrayList<>();
        SeatAvailability available = seatId -> true;
        BookingStore store = saved::add;
        ConfirmationSender sender = notified::add;
        BookingService sut = new BookingService(
                available, store, sender, fixedClock());

        // Act.
        Booking result = sut.book("B-01", "S-01");

        // Assert.
        Booking expected = new Booking(
                "B-01", "S-01",
                Instant.parse("2026-02-15T10:30:00Z"));
        check(result.equals(expected), "Incorrect result");
        check(saved.equals(List.of(expected)), "Expected one save");
        check(notified.equals(List.of(expected)),
                "Expected one confirmation");
    }

    // 2. Rejection: do not save and do not send a notification.
    static void testUnavailableSeat() {
        List<String> calls = new ArrayList<>();
        SeatAvailability unavailable = seatId -> {
            calls.add("availability");
            return false;
        };
        BookingStore store = booking -> calls.add("save");
        ConfirmationSender sender =
                booking -> calls.add("notify");
        BookingService sut = new BookingService(
                unavailable, store, sender, fixedClock());

        boolean rejected = false;
        try {
            sut.book("B-02", "S-02");
        } catch (SeatUnavailableException expected) {
            rejected = true;
        }
        check(rejected, "Unavailable seat should be rejected");
        check(calls.equals(List.of("availability")),
                "No save or notification should run");
    }

    // 3. Save failure: do not send a success notification.
    static void testStoreFailureDoesNotNotify() {
        List<String> calls = new ArrayList<>();
        SeatAvailability available = seatId -> {
            calls.add("availability");
            return true;
        };
        BookingStore failingStore = booking -> {
            calls.add("save");
            throw new IllegalStateException("storage unavailable");
        };
        ConfirmationSender sender =
                booking -> calls.add("notify");
        BookingService sut = new BookingService(
                available, failingStore, sender, fixedClock());

        boolean failed = false;
        try {
            sut.book("B-03", "S-03");
        } catch (IllegalStateException expected) {
            failed = "storage unavailable".equals(expected.getMessage());
        }
        check(failed, "Storage error should propagate");
        check(calls.equals(List.of("availability", "save")),
                "Notification must not run after failed save");
    }

    // 4. Invalid input: do not touch any adapters.
    static void testInvalidInputCallsNoDependencies() {
        List<String> calls = new ArrayList<>();
        BookingService sut = new BookingService(
                seatId -> {
                    calls.add("availability");
                    return true;
                },
                booking -> calls.add("save"),
                booking -> calls.add("notify"),
                fixedClock());

        boolean rejected = false;
        try {
            sut.book("  ", "S-04");
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }
        check(rejected, "Blank booking id must be rejected");
        check(calls.isEmpty(),
                "Invalid input must be rejected before I/O");
    }

    // 5. Constructor contract: required dependencies must not be null.
    static void testConstructorRejectsMissingDependency() {
        boolean rejected = false;
        try {
            new BookingService(
                    null,
                    booking -> { },
                    booking -> { },
                    fixedClock());
        } catch (NullPointerException expected) {
            rejected = true;
        }
        check(rejected, "Constructor must reject missing availability");
    }

    public static void main(String[] args) {
        testSuccessfulBooking();
        testUnavailableSeat();
        testStoreFailureDoesNotNotify();
        testInvalidInputCallsNoDependencies();
        testConstructorRejectsMissingDependency();
        System.out.println(
                "PASS: 5 tests with direct constructor injection");
    }
}
```

Compile and run:

```bash
javac DirectInjectionTestingDemo.java
java DirectInjectionTestingDemo
```

Expected output:

```text
PASS: 5 tests with direct constructor injection
```

**Analyzing the key call:**

```java
BookingService sut = new BookingService(
        available, store, sender, fixedClock());
```

- `sut` is the object under test; it is **instantiated directly**, with no bean registration or container resolution needed.
- `available` determines which business branch the test takes.
- `store` and `sender` record interactions so the test can observe the outcome without performing real I/O.
- `fixedClock()` makes timestamps deterministic; the test does not depend on CPU execution timing, machine timezone, or network latency.
- Each test constructs its own dependencies, so list state never leaks into other tests.

The example checks **important business ordering** by ensuring the sender does not run if the store throws an exception. It does not solve distributed transaction atomicity: in a real system, if `save` succeeds and `confirmed` fails, you need retry/outbox rules or a different contract. **Do not assume constructor injection creates transactions by itself.**

## 6. Choosing Data and Behavior for Each Branch

A solid unit testing strategy starts from the **behavioral contract**, then chooses test doubles to put the SUT into the right state:

| Scenario | `SeatAvailability` Setup | `BookingStore` | `ConfirmationSender` | What to Assert |
| --- | --- | --- | --- | --- |
| Success | Returns `true` | Records into a list | Records into a list | Correct booking, saved and confirmed once |
| Seat unavailable | Returns `false` | Spy recording calls | Spy recording calls | Rejected, neither saved nor sent |
| Save failure | Returns `true` | Throws expected error | Spy recording calls | Error propagates, nothing sent |
| Invalid data | Can record calls if used | Can record calls if used | Can record calls if used | Validation error occurs **before** any I/O |
| Missing required dependency | Omit one collaborator | Irrelevant | Irrelevant | Constructor rejects immediately |

**Key point:** Do not use “always succeed” fake dependencies for every test if doing so prevents you from noticing that a branch accidentally triggered I/O. For branches that should not touch infrastructure, you can use a fake that **throws `AssertionError` if called**:

```java
BookingStore forbiddenStore = booking -> {
    throw new AssertionError("Store must not be called");
};
```

This makes the test fail immediately on a forbidden interaction. When you need to inspect multiple interactions or arguments, a recording double backed by a `List` is usually easier to observe.

## 7. Why Inject Clock Instead of Calling Instant.now() Directly?

The system clock is a nondeterministic dependency. If the SUT calls `Instant.now()` directly, tests often have to check that “the timestamp is within a few milliseconds,” which can become flaky on slow machines, under scheduler changes, or on heavily loaded CI runners.

In Java, `java.time.Clock` lets you swap the time source:

```java
Clock productionClock = Clock.systemUTC();

Clock testClock = Clock.fixed(
        Instant.parse("2026-02-15T10:30:00Z"),
        ZoneOffset.UTC);
```

Both production and tests pass a `Clock` via the constructor, and the SUT calls `Instant.now(clock)`. The business code still speaks in standard Java time concepts rather than test-mocking mechanisms. Other sources of nondeterminism include:

- Generating IDs or random numbers: inject an appropriate `IdGenerator`/`RandomSource`.
- Calling HTTP or a database: inject an application port and swap it with a fake in unit tests.
- Reading environment variables/files: parse at the composition root and inject validated configuration values.
- Receiving event/request context: pass it via method parameters or an intentional scope.

There is no need to create a separate interface for every plain data value; the goal is to **control inputs and isolate side effects**, not to multiply abstraction layers.

## 8. Should a Test Fixture Build the Whole Graph Automatically?

When the SUT has only a few dependencies, you can construct it directly in each test:

```java
BookingService sut = new BookingService(
        seatId -> true,
        saved::add,
        notified::add,
        fixedClock());
```

If many tests repeat the same initialization, you can write a **test-only fixture or factory** with sensible defaults and methods to swap out individual dependencies. However, a fixture should **make clear** which dependencies are in use rather than hiding them behind a global registry.

Conceptual example:

```java
static BookingService newService(
        SeatAvailability availability,
        BookingStore store,
        ConfirmationSender sender) {
    return new BookingService(
            availability, store, sender, fixedClock());
}
```

A good fixture usually has these traits:

1. **Per-test state:** creates fresh lists, fakes, and SUTs; never shares mutable state across the suite.
2. **Clear defaults:** defaults do not silently permit every operation in hard-to-spot ways.
3. **Easy to swap one dependency:** a test can supply a failing store without assembling 20 extra components.
4. **No business rules:** the fixture only supports Arrange; it does not “recompute” the expected result using the same algorithm under test.

Some teams use `TestDataBuilder` for input data and `ObjectMother` for common data templates. Those are test-organization choices, **not** prerequisites for DI; prioritize clarity when reading the test.

## 9. Unit Tests Are Not Integration Tests

Testing the SUT directly with fakes answers the question: **“When collaborators obey their contracts in the constructed scenario, does the use case behave correctly?”** It does not prove that real adapters can talk to a database, HTTP server, or queue.

| Test Type | How Components Are Built | Focus | Limitation |
| --- | --- | --- | --- |
| **Consumer unit test** | `new BookingService(fake1, fake2, ..., fixedClock)` | Business branches, validation, return values, important side-effect ordering | Does not test real JDBC/HTTP/SMTP |
| **Adapter contract test** | Runs the real implementation against suitable test infrastructure | Does the adapter honor the port contract? | Requires test resources or environment |
| **Composition integration test** | Wires multiple real adapters via the root or container | Bindings, configuration, migrations, serialization, resource lifecycle | Slower, infrastructure-dependent |
| **End-to-end test** | Executes a flow through real entry points | End-user interaction, routing, multi-system integration | Harder to pinpoint root cause on failure |

You should usually have **many small unit tests**, alongside a targeted set of integration/contract tests. Do not use unit tests to claim the whole system works; likewise, do not force every unit test to boot a container just to check a status validation.

### When Does a Test Need a DI Container?

When the goal is to test **the wiring itself**, for example:

- A qualifier selects the right implementation among multiple adapters.
- A request-scoped bean is freshly created per request context as expected.
- Framework resource initialization/shutdown callbacks actually run.
- AOP, transaction proxies, or interceptors are applied at framework boundaries.
- Profiles or configuration properties construct the right production graph.

Those are **integration tests of container configuration**, not pure unit tests of business rules. Both kinds of tests can coexist; there is no need to force one kind to replace the other.

## 10. Scope, Lifecycle, and Ownership in Tests

The test doubles in the example hold `ArrayList` instances and are intended for **sequential** use only; they are not automatically thread-safe. If the production service is shared across concurrent requests, thread safety must be verified on real adapters and tested concurrently when required.

A test using real JDBC/HTTP clients must clean up resources at the proper scope:

```java
// Illustrates integration test structure:
// try (TestApplicationGraph graph = TestApplicationGraph.start()) {
//     graph.bookingService().book("B-01", "S-01");
//     // Assert results through real adapters/infrastructure.
// }
// graph.close() is responsible for closing resources owned by the graph.
```

The snippet above is commented pseudocode, not an existing class in this lesson. The principles are:

- **When a test creates a fake, the test manages the fake**, and each test should get its own instance if the fake holds state.
- **When the composition root or container owns pools/clients**, the integration test setup/teardown must close the root/container according to contract.
- **A consumer injected with a borrowed resource** must not arbitrarily call `close()` if that resource is shared.
- **Request/job data** should be passed per call; do not store it inside a singleton service just for testing convenience.
- **Do not use `Thread.sleep` to wait on simulated time** when you can inject a `Clock`, testable executor, or scheduler as needed.

Constructor injection exposes ownership **at the reference level**, but it **does not automatically decide** who closes a resource, instance scopes, or thread safety. Those rules must be verified at the appropriate layer.

## 11. Common Mistakes

| Mistake | Why It Is a Problem | Fix |
| --- | --- | --- |
| Using `new JdbcBookingStore()` inside the SUT | Couples SUT to infrastructure, hard to control in tests | Inject `BookingStore` via constructor; choose adapter at composition root |
| Booting the whole container for every business test | Slow tests and hard to isolate configuration errors | For unit tests, use `new SUT(fake, stub, ...)` |
| Sharing one mutable fake across the entire suite | Order-dependent tests and state leakage | Create fresh fixtures/fakes for each test |
| Fakes always succeed | Misses error branches and forbidden interactions | Write scenario-specific stubs; add recording/throwing doubles |
| Asserting on private fields or internal helper call counts | Fragile tests that break on behavior-preserving refactors | Verify outcomes and interactions at ports |
| Asserting too many non-contract interactions | Couples tests to implementation rather than behavior | Verify only business-meaningful interactions |
| Calling `Instant.now()` in the SUT and comparing approximate times | Flaky, environment-dependent tests | Inject `Clock` and use `Clock.fixed(...)` |
| Mocking simple value types | Unnecessary test setup noise | Construct real immutable data objects |
| Assuming fake-based unit tests prove real integration works | Misses SQL mappings, client config, and transactions | Maintain separate contract/integration tests |
| Confusing dependency injection with `close()` ownership | May prematurely close shared clients/pools | Clarify the owner and clean up resources at the right scope |

## 12. Hands-On Exercises and Self-Check Questions

### Exercise 1 — Write Your First Test with Constructor Injection

Run `DirectInjectionTestingDemo.java` and locate the exact line that creates `BookingService sut = new BookingService(...)`. Identify the SUT, the four dependencies, the input data, and where the output is verified. Change the availability port from `true` to `false` and predict the test result.

### Exercise 2 — Verify a Branch Never Touches I/O

With an empty `bookingId` input, replace `BookingStore` and `ConfirmationSender` with lambdas that throw `AssertionError` if invoked. Prove that validation occurs before any side effects.

### Exercise 3 — Add a Notification Failure Case

Write a `ConfirmationSender` that always throws an exception while the fake store saves successfully. Verify that the current service has already saved the booking before the send failure occurs. Explain why this is a **transaction/reliability design** issue requiring solutions like an outbox, not a defect in the test double.

### Exercise 4 — Fixed-Time Testing

Change `fixedClock()` to `2030-01-01T00:00:00Z` and assert the exact timestamp in `Booking` without using `Thread.sleep` or tolerance-window comparisons.

### Exercise 5 — State Isolation and Container Tests

Create two tests, each with its own `List<Booking> saved`. Run them in both orders and confirm they do not affect each other. Then describe an integration test using a DI container to verify that the intended `BookingStore` implementation is registered; explain how that differs from testing `BookingService` logic.

### Self-Check Questions

- Why is `new BookingService(fake1, fake2, ...)` still an application of DI?
- Who acts as the composition root when testing an object directly in plain Java?
- When is a lambda sufficient as a stub, and when do you need a stateful fake class?
- Why is `Clock.fixed(...)` better than reading time from the system clock?
- Why is checking “sender was not called” important when `store.save` fails?
- Does a passing unit test guarantee that the JDBC adapter or DI container is configured properly?
- Does constructor injection automatically determine scope and resource ownership for tests?

When a business class **does not instantiate its own dependencies**, tests can construct that exact class via its constructor and pass **small, controllable collaborators**. This is the most direct way to see the value of DI and IoC in practice: production uses a composition root or container to select real adapters, while tests use fakes/stubs/spies to isolate behavior. Mastering how to build the SUT in **plain Java** first will help you write fast, clear unit tests and reach for a DI container only when you genuinely want to verify wiring or integration.

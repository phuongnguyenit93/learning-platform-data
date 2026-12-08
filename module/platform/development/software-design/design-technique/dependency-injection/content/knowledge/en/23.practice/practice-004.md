# Designing Unit Tests with Fakes Without Starting a Framework

## 1. Practice Goal: Test Business Logic, Not Container Startup

In **Dependency Injection (DI)**, a service receives its collaborators from outside instead of creating them itself. This creates a very practical opportunity: **testing the service with small implementations controlled by the test**, without starting Spring, without connecting to a database, and without sending real notifications.

This lesson is in the **Practice** chapter of the **DEPENDENCY_INJECTION** module. The module teaches **Dependency Injection and Inversion of Control (IoC)** to separate dependency usage from object creation and wiring; practicing **constructor injection, composition root, scope/lifecycle**, and **plain Java** testing before expanding to a DI container.

Running scenario: when confirming a booking, `BookingService` needs to:

1. Ask `BookingStore` to record a state transition from **unconfirmed** to **confirmed**.
2. Only when the state actually changes, ask `NotificationPort` to send a notification.
3. Obtain the timestamp from `Clock` to construct the outgoing message.
4. Use the `bookingId`, `recipient`, and `requestId` **of the current call**, without storing them in shared fields.

We will write a **fake store** with in-memory state and simple rules, a **recording notifier** that records calls, and run tests via `main` and `AssertionError`. No JUnit, Mockito, Spring, or DI container is used.

### Expected Outcomes

After this lesson, you will be able to:

- Identify **which boundaries must be injected** so the service can be tested independently.
- Design fakes according to the **contract used by the consumer**, not database or SDK details.
- Write **Given–When–Then** cases: success, repeat, invalid input, missing booking, multiple requests, and dependency failures.
- Assert **results, state, and interactions** without coupling tests to implementation classes.
- Know **when fakes are not enough** and when contract tests, integration tests, or wiring/container tests are needed.

> **Key message:** Framework-free unit tests are the result of **cleanly designed dependency boundaries**. You do not need to remove frameworks from the entire project; just ensure the use case can be instantiated and observed through the contracts it needs.

## 2. Why Are Some Services So Hard to Unit Test?

A service might initially be written like this:

```java
// Anti-example: illustrates coupling, not part of the runnable program in Section 6.
final class BookingService {
    private final JdbcBookingStore store = new JdbcBookingStore();
    private final RealNotificationClient client =
            new RealNotificationClient();

    boolean confirm(String bookingId, String recipient) {
        if (store.confirmIfPending(bookingId)) {
            client.send(recipient, "Booking confirmed");
            return true;
        }
        return false;
    }
}
```

Any test calling `confirm` simultaneously depends on:

- Configuration and connections required by `JdbcBookingStore`;
- Accounts or servers required by `RealNotificationClient`;
- Network latency and external service availability;
- Resetting data between test runs;
- Real implementation behavior that the test cannot fully control.

If instead of calling `new`, the service calls `ApplicationContext.getBean(...)` inside the method, you have only changed the form of hidden dependency: the test still needs a container or complex fake container just to run a simple use case.

### Separate at the Right Boundary, Don't Just "Mock Everything"

Business code needs the **behaviors** "confirm if pending" and "send notification," without knowing JDBC or SMTP. Hence we extract two contracts:

```java
interface BookingStore {
    boolean confirmIfPending(String bookingId);
}

interface NotificationPort {
    void send(ConfirmationMessage message);
}
```

The service receives both ports along with `Clock` via its constructor. At runtime, the composition root passes real adapters. In unit tests, we pass fakes/recorders.

**Substitution happens at the exact same injection point.** Do not modify `BookingService` with "if test use fake, if production use JDBC"; that mixes test code into business logic.

## 3. Minimal Contract Before Writing Fakes

A good fake follows the **semantics the service is allowed to rely on**. For this lesson:

| Component | Contract Needed by Consumer | Not Part of the Contract |
| --- | --- | --- |
| `BookingStore.confirmIfPending(id)` | Returns `true` if booking exists and transitions PENDING -> CONFIRMED; returns `false` if already CONFIRMED; throws `NoSuchElementException` if not found. | Whether SQL is used, which tables, which cache, or query count. |
| `NotificationPort.send(message)` | Receives exact notification data; may throw a runtime exception if sending fails. | Specific SMTP, HTTP, JSON, or queue details. |
| `Clock` | Supplies the timestamp when needed; tests may supply fixed time. | That the OS clock must run in real time during unit tests. |
| `BookingCommand` | Holds valid `bookingId`, `recipient`, and `requestId` for one call. | Does not look up containers or create databases. |
| `BookingService.confirm(command)` | Calls store first; if `true`, creates message and sends; if `false`, does not send; if store throws, does not send. | Does not automatically guarantee a distributed transaction between store and external sender. |

In this example, PENDING and CONFIRMED states are **simplified** to a boolean in the fake. In a real application, there may be CANCELLED, EXPIRED, and more complex conditions; the contract and tests must then be adjusted accordingly.

**Crucial meaning of the `boolean`:** returning `true` means **a state transition occurred in this call**, not "the booking is currently confirmed." If a fake returns `true` on every call, the service would send duplicate notifications. A fake must not only compile—it must honor this meaning.

### Do Not Let Tests Assume More Than the Contract

If a port does not guarantee ordering of a returned list, do not write assertions depending on order. If the contract only requires one send, the test should verify the send count and required payload; it should not inspect private method names, internal collection types, or internal adapter log lines.

## 4. Designing a Test Matrix Before Writing Code

A solid unit test suite starts from **observable business branches**, not from picking a mocking framework.

| Case | Given (Setup) | When (Action) | Then (Expectation) |
| --- | --- | --- | --- |
| **1. First confirmation** | Booking `B-101` is pending. | Call `confirm(commandA)`. | Returns `true`, store records confirmation, notifier receives exact message and time. |
| **2. Repeated confirmation** | Booking `B-101` is processed twice. | Call `confirm` twice. | Second call returns `false`, notifier is called **once**. |
| **3. Missing booking** | Store does not contain `B-404`. | Call `confirm(command404)`. | Throws `NoSuchElementException`, notifier not called. |
| **4. Invalid input** | Command missing ID or service receives `null`. | Construct command/call service. | Fails early, no interaction with store/notifier. |
| **5. Two requests with different data** | `B-101` and `B-202` exist. | Confirm both commands. | Matching ID–recipient–requestId, no data cross-talk. |
| **6. Notifier fails** | Store confirms; fake notifier configured to throw. | Call `confirm`. | Failure propagates to caller; store **may already have changed**. |
| **7. Missing required dependency** | Pass `null` to constructor. | Construct `BookingService`. | Fails fast with `NullPointerException`. |

The table above describes only the **example's contract**. It tells us what fakes to build and what to record. Case 6 is especially important: it separates "DI lets you swap dependencies" from "DI magically makes multiple side effects transactional" — the latter is **false**.

## 5. Small Object Graphs in Test and Production

The same consumer can receive two different sets of implementations:

```mermaid
flowchart TB
    subgraph PROD["Composition root when running the application"]
        P["BookingService"]
        DB["BookingStore adapter"]
        EXT["NotificationPort adapter"]
        PC["Clock.systemUTC()"]
        P --> DB
        P --> EXT
        P --> PC
    end
    subgraph TEST["Plain-Java unit test fixture"]
        T["BookingService"]
        FS["RecordingStore fake"]
        FN["RecordingNotifier fake/spy"]
        FC["Clock.fixed(...)"]
        T --> FS
        T --> FN
        T --> FC
    end
```

**The service does not need to know** which set it receives. In both cases, the constructor only asks for three collaborators:

```java
BookingService(BookingStore store, NotificationPort notifier, Clock clock)
```

Two clear benefits follow:

- **Speed and determinism:** unit tests do not start the application or call external infrastructure.
- **Controlled failure scenarios:** fakes can deliberately simulate "booking missing," "already confirmed," or "sender throws," instead of waiting for real network failures.

### Distinguishing Fake, Stub, and Spy

- **Fake:** a lightweight working implementation at small scale, e.g., a map tracking PENDING/CONFIRMED states.
- **Stub:** returns canned data solely to steer the consumer down a specific branch.
- **Spy/recording fake:** records calls so tests can assert arguments, counts, and ordering.
- **Mock:** an object configured with expectations, typically generated by a mocking library.

One test double can combine roles: `RecordingStore` is both a **state-holding fake** and records `confirmIfPending` calls. You do not have to use a mocking library to write good unit tests.

## 6. Complete Plain-Java Program: A Container-Independent Service

Save the code below into **`Main.java`**. It runs on **JDK 11 or later**; no Spring, JUnit, Mockito, or external libraries are needed.

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.HashMap;
import java.util.Map;
import java.util.NoSuchElementException;
import java.util.Objects;

public class Main {
    private static String required(String value, String name) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Invalid " + name);
        }
        return value;
    }

    // Per-request data; not a dependency of a shared service.
    static final class BookingCommand {
        final String bookingId;
        final String recipient;
        final String requestId;

        BookingCommand(String bookingId, String recipient, String requestId) {
            this.bookingId = required(bookingId, "bookingId");
            this.recipient = required(recipient, "recipient");
            this.requestId = required(requestId, "requestId");
        }
    }

    static final class ConfirmationMessage {
        final String bookingId;
        final String recipient;
        final String requestId;
        final Instant confirmedAt;

        ConfirmationMessage(
                String bookingId,
                String recipient,
                String requestId,
                Instant confirmedAt) {
            this.bookingId = Objects.requireNonNull(bookingId);
            this.recipient = Objects.requireNonNull(recipient);
            this.requestId = Objects.requireNonNull(requestId);
            this.confirmedAt = Objects.requireNonNull(confirmedAt);
        }
    }

    // Ports needed by the use case; expose no SQL, HTTP, or container details.
    interface BookingStore {
        boolean confirmIfPending(String bookingId);
    }

    interface NotificationPort {
        void send(ConfirmationMessage message);
    }

    static final class BookingService {
        private final BookingStore store;
        private final NotificationPort notifier;
        private final Clock clock;

        BookingService(
                BookingStore store,
                NotificationPort notifier,
                Clock clock) {
            this.store = Objects.requireNonNull(store, "store");
            this.notifier = Objects.requireNonNull(notifier, "notifier");
            this.clock = Objects.requireNonNull(clock, "clock");
        }

        boolean confirm(BookingCommand command) {
            Objects.requireNonNull(command, "command");

            boolean changed = store.confirmIfPending(command.bookingId);
            if (!changed) {
                return false;
            }

            ConfirmationMessage message = new ConfirmationMessage(
                    command.bookingId,
                    command.recipient,
                    command.requestId,
                    Instant.now(clock));
            notifier.send(message);
            return true;
        }
    }

    // Demo adapter. Needs no database; for sequential practice only.
    static final class InMemoryBookingStore implements BookingStore {
        private final Map<String, Boolean> confirmed = new HashMap<>();

        void addPending(String bookingId) {
            confirmed.put(required(bookingId, "bookingId"), false);
        }

        @Override
        public boolean confirmIfPending(String bookingId) {
            Boolean old = confirmed.get(bookingId);
            if (old == null) {
                throw new NoSuchElementException(
                        "Booking not found: " + bookingId);
            }
            if (old) {
                return false;
            }
            confirmed.put(bookingId, true);
            return true;
        }

        boolean isConfirmed(String bookingId) {
            return Boolean.TRUE.equals(confirmed.get(bookingId));
        }
    }

    static final class ConsoleNotificationAdapter
            implements NotificationPort {
        @Override
        public void send(ConfirmationMessage message) {
            System.out.println(
                    "Sent confirmation " + message.bookingId
                    + " to " + message.recipient
                    + " (request=" + message.requestId
                    + ", at=" + message.confirmedAt + ")");
        }
    }

    public static void main(String[] args) {
        // COMPOSITION ROOT: create adapters and inject dependencies.
        InMemoryBookingStore store = new InMemoryBookingStore();
        store.addPending("B-101");

        NotificationPort notifier = new ConsoleNotificationAdapter();
        Clock clock = Clock.fixed(
                Instant.parse("2026-01-02T03:04:05Z"), ZoneOffset.UTC);

        BookingService service = new BookingService(store, notifier, clock);
        BookingCommand command = new BookingCommand(
                "B-101", "a@example.com", "REQ-A");

        boolean first = service.confirm(command);
        boolean repeated = service.confirm(command);

        System.out.println("First confirmation? " + first);
        System.out.println("Repeated confirmation? " + repeated);
        System.out.println("Store confirmed? " + store.isConfirmed("B-101"));
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 Main.java
java Main
```

**Expected** output:

```text
Sent confirmation B-101 to a@example.com (request=REQ-A, at=2026-01-02T03:04:05Z)
First confirmation? true
Repeated confirmation? false
Store confirmed? true
```

This program has no annotations and makes no container API calls. Yet it is still **Dependency Injection**: `Main.main()` **creates and connects** dependencies, while `BookingService` **uses** dependencies through interfaces.

**Limitations:** `HashMap` in the demo adapter is not safe for concurrent updates; data is not persisted; the example does not validate sender permissions or real email validity. In production, adapters must fulfill storage and concurrency requirements matching the runtime environment.

## 7. Creating Fakes and Running a Framework-Free Unit Test Suite

Append the class below **after the closing `}` of `Main`** in the same `Main.java` file from Section 6. Only `Main` is `public`; `BookingServiceTest` is package-private and can still be run directly with `java BookingServiceTest`.

The fakes deliberately simulate behavior and record events. To keep each test independent, we create a **fresh `Fixture`** per scenario.

```java
class BookingServiceTest {
    private static final java.time.Instant FIXED =
            java.time.Instant.parse("2026-01-02T03:04:05Z");

    // Fake: tracks PENDING/CONFIRMED state and records calls.
    static final class RecordingStore implements Main.BookingStore {
        final java.util.List<String> events;
        final java.util.Map<String, Boolean> confirmed =
                new java.util.HashMap<>();

        RecordingStore(java.util.List<String> events) {
            this.events = events;
        }

        void addPending(String bookingId) {
            confirmed.put(bookingId, false);
        }

        boolean isConfirmed(String bookingId) {
            return Boolean.TRUE.equals(confirmed.get(bookingId));
        }

        @Override
        public boolean confirmIfPending(String bookingId) {
            events.add("store:" + bookingId);

            Boolean old = confirmed.get(bookingId);
            if (old == null) {
                throw new java.util.NoSuchElementException(
                        "Booking does not exist: " + bookingId);
            }
            if (old) {
                return false;
            }

            confirmed.put(bookingId, true);
            return true;
        }
    }

    // Recording fake: captures messages and can simulate send errors.
    static final class RecordingNotifier implements Main.NotificationPort {
        final java.util.List<String> events;
        final java.util.List<Main.ConfirmationMessage> messages =
                new java.util.ArrayList<>();
        boolean fail;

        RecordingNotifier(java.util.List<String> events) {
            this.events = events;
        }

        @Override
        public void send(Main.ConfirmationMessage message) {
            events.add("send:" + message.bookingId);
            messages.add(message);

            if (fail) {
                throw new IllegalStateException("Simulated notifier failure");
            }
        }
    }

    // Each scenario starts with a small, isolated graph.
    static final class Fixture {
        final java.util.List<String> events = new java.util.ArrayList<>();
        final RecordingStore store = new RecordingStore(events);
        final RecordingNotifier notifier = new RecordingNotifier(events);
        final Main.BookingService service = new Main.BookingService(
                store,
                notifier,
                java.time.Clock.fixed(FIXED, java.time.ZoneOffset.UTC));
    }

    private static Main.BookingCommand command(
            String bookingId, String recipient, String requestId) {
        return new Main.BookingCommand(bookingId, recipient, requestId);
    }

    private static void check(boolean condition, String description) {
        if (!condition) {
            throw new AssertionError(description);
        }
    }

    private static void equal(
            Object expected, Object actual, String description) {
        if (!java.util.Objects.equals(expected, actual)) {
            throw new AssertionError(
                    description + " | expected=" + expected
                    + ", actual=" + actual);
        }
    }

    private static void expectThrows(
            Class<? extends Throwable> expected,
            Runnable action,
            String description) {
        try {
            action.run();
        } catch (Throwable caught) {
            if (expected.isInstance(caught)) {
                return;
            }
            throw new AssertionError(
                    description + ": wrong exception type", caught);
        }
        throw new AssertionError(
                description + ": did not throw " + expected.getSimpleName());
    }

    private static void testFirstConfirmation() {
        Fixture f = new Fixture();
        f.store.addPending("B-101");

        boolean changed = f.service.confirm(
                command("B-101", "alice@example.com", "REQ-A"));

        check(changed, "First confirmation must return true");
        check(f.store.isConfirmed("B-101"), "Store did not confirm");
        equal(java.util.List.of("store:B-101", "send:B-101"),
                f.events, "Wrong order/interactions");
        equal(1, f.notifier.messages.size(), "Must send one notification");

        Main.ConfirmationMessage sent = f.notifier.messages.get(0);
        equal("B-101", sent.bookingId, "Wrong ID");
        equal("alice@example.com", sent.recipient, "Wrong recipient");
        equal("REQ-A", sent.requestId, "Wrong requestId");
        equal(FIXED, sent.confirmedAt, "Wrong confirmation timestamp");
    }

    private static void testRepeatedConfirmation() {
        Fixture f = new Fixture();
        f.store.addPending("B-101");
        Main.BookingCommand command =
                command("B-101", "alice@example.com", "REQ-A");

        check(f.service.confirm(command), "First call must succeed");
        check(!f.service.confirm(command), "Repeated call must return false");

        equal(1, f.notifier.messages.size(),
                "Repeated confirmation must not send again");
        equal(java.util.List.of(
                "store:B-101", "send:B-101", "store:B-101"),
                f.events, "Wrong interaction sequence on repeat");
    }

    private static void testMissingBooking() {
        Fixture f = new Fixture();

        expectThrows(java.util.NoSuchElementException.class,
                () -> f.service.confirm(
                        command("B-404", "a@example.com", "REQ-X")),
                "Missing booking");

        equal(java.util.List.of("store:B-404"),
                f.events, "Must not send when store fails");
        equal(0, f.notifier.messages.size(),
                "Must have no message for missing ID");
    }

    private static void testInvalidInput() {
        Fixture f = new Fixture();

        expectThrows(IllegalArgumentException.class,
                () -> new Main.BookingCommand(
                        "  ", "a@example.com", "REQ-X"),
                "Blank booking ID");
        expectThrows(IllegalArgumentException.class,
                () -> new Main.BookingCommand(
                        "B-101", "", "REQ-X"),
                "Empty recipient");
        expectThrows(NullPointerException.class,
                () -> f.service.confirm(null),
                "Null command");

        check(f.events.isEmpty(),
                "Invalid input must not call collaborators");
    }

    private static void testTwoIndependentRequests() {
        Fixture f = new Fixture();
        f.store.addPending("B-101");
        f.store.addPending("B-202");

        check(f.service.confirm(
                command("B-101", "a@example.com", "REQ-A")),
                "Request A was not processed");
        check(f.service.confirm(
                command("B-202", "b@example.com", "REQ-B")),
                "Request B was not processed");

        equal(2, f.notifier.messages.size(),
                "Must send separately for two bookings");

        Main.ConfirmationMessage a = f.notifier.messages.get(0);
        Main.ConfirmationMessage b = f.notifier.messages.get(1);

        equal("B-101", a.bookingId, "A: wrong booking");
        equal("a@example.com", a.recipient, "A: wrong recipient");
        equal("REQ-A", a.requestId, "A: wrong request");
        equal("B-202", b.bookingId, "B: wrong booking");
        equal("b@example.com", b.recipient, "B: wrong recipient");
        equal("REQ-B", b.requestId, "B: wrong request");
    }

    private static void testNotifierFailure() {
        Fixture f = new Fixture();
        f.store.addPending("B-101");
        f.notifier.fail = true;

        expectThrows(IllegalStateException.class,
                () -> f.service.confirm(
                        command("B-101", "a@example.com", "REQ-A")),
                "Notifier failure must propagate to caller");

        check(f.store.isConfirmed("B-101"),
                "Store may have already changed before notifier failed");
        equal(1, f.notifier.messages.size(),
                "Fake must record one send attempt");

        // Does not automatically retry sending after store confirmed.
        check(!f.service.confirm(
                command("B-101", "a@example.com", "REQ-RETRY")),
                "Subsequent call must see confirmed state");
        equal(java.util.List.of(
                "store:B-101", "send:B-101", "store:B-101"),
                f.events, "Wrong outcome after notifier failure");
    }

    private static void testRequiredDependencies() {
        Fixture f = new Fixture();
        expectThrows(NullPointerException.class,
                () -> new Main.BookingService(
                        null, f.notifier,
                        java.time.Clock.systemUTC()),
                "Missing store");
        expectThrows(NullPointerException.class,
                () -> new Main.BookingService(
                        f.store, null,
                        java.time.Clock.systemUTC()),
                "Missing notifier");
        expectThrows(NullPointerException.class,
                () -> new Main.BookingService(
                        f.store, f.notifier, null),
                "Missing clock");
    }

    public static void main(String[] args) {
        testFirstConfirmation();
        testRepeatedConfirmation();
        testMissingBooking();
        testInvalidInput();
        testTwoIndependentRequests();
        testNotifierFailure();
        testRequiredDependencies();

        System.out.println("PASS: 7 framework-free unit-test scenarios");
    }
}
```

Run the test suite with plain Java:

```bash
javac -encoding UTF-8 Main.java
java BookingServiceTest
```

**Expected** output:

```text
PASS: 7 framework-free unit-test scenarios
```

This example is runnable by design; the lesson does not claim to have executed the suite in the learner's environment. When run on your machine, any `AssertionError` or unexpected exception will cause the program to fail instead of printing `PASS`.

## 8. Reading a Unit Test via Given–When–Then

Examine `testFirstConfirmation()`:

```java
Fixture f = new Fixture();
f.store.addPending("B-101");   // Given: booking is pending.

boolean changed = f.service.confirm(
        command("B-101", "alice@example.com", "REQ-A")); // When.

check(changed, "First confirmation must return true"); // Then.
equal(1, f.notifier.messages.size(), "Must send one notification");
```

**Given** constructs a **small object graph** with fakes: `BookingService -> RecordingStore, RecordingNotifier, Clock.fixed`. No container performs wiring; the fixture calls the constructor directly.

**When** executes only the business action the test cares about. Per-call data is passed in `BookingCommand`, not written to a `currentRecipient` field on the service.

**Then** observes the **returned result**, **relevant state**, and **calls to the notification port**. It does not access private service fields or check implementation class names.

### Why Assert Both Results and Interactions?

If you only assert `changed == true`, a buggy implementation could return the right boolean without sending a notification. If you only assert the notifier was called, the service could send even when the store did not change, or send multiple times. Combining **business-meaningful** assertions catches both kinds of defects.

However, do not turn every unit test into a mirror of internal algorithmic details: asserting call counts on private helpers or the ordering of internal calculations makes tests brittle. Only assert ordering **when it is a contract requirement**, such as "the store must confirm successfully before sending."

## 9. Designing Small, Independent, Readable Fixtures

A fixture should create enough dependencies for **one test case**, never reusing state from a previous case:

```java
Fixture f = new Fixture();
f.store.addPending("B-101");
```

In the test code in Section 7, every `new Fixture()` creates:

- A new `events` list;
- A new `RecordingStore`;
- A new `RecordingNotifier`;
- A `BookingService` receiving those objects;
- A `Clock.fixed(...)` so time cannot drift unexpectedly.

This prevents **test order dependency**: if test 2 relies on test 1 running first to seed data, the suite becomes hard to maintain and can fail if reordered.

### Avoid Arbitrary Global Singleton Fakes

Anti-example:

```java
// Easily couples tests to each other.
static final RecordingStore SHARED_STORE = new RecordingStore(...);
```

A fake that lives for the entire suite can retain IDs from earlier scenarios. A repeat test could then return `false` not because the logic is right, but because the data is polluted. For unit tests, prefer **a fresh graph per test**, unless shared fixtures are tightly controlled.

### Avoid Complex Startup Configuration in Tests

If a fixture must build an application context, read environment variables, register profile beans, or open a database just to invoke one method, the boundary under test may not be cleanly separated yet. That said, **seeing a framework does not automatically mean the design is wrong**; integration tests have valid reasons to start a real context.

## 10. Fakes Must Have Meaningful Behavior—Do Not "Lie" About the Contract

A fake is usually short, but oversimplifying it can let tests pass even when the production implementation is broken.

Anti-example:

```java
// Semantically wrong fake if confirmIfPending must return true only once.
final class AlwaysSuccessfulStore implements BookingStore {
    @Override
    public boolean confirmIfPending(String id) {
        return true;
    }
}
```

If the service handles a repeated confirmation, this fake always reports a change and causes the notifier to send repeatedly. It may work as an **intentional stub** to exercise a single branch, but **not** as a full replacement fake for `BookingStore` with a PENDING/CONFIRMED contract.

### Contract Testing Fakes and Real Adapters

When a fake is used in many places as a valid port implementation, run the **same contract test suite** against both the fake and applicable production adapters:

```text
BookingStoreContract
   ├── InMemoryFakeStore
   ├── JdbcBookingStore
   └── FileBookingStore
```

Contract scenarios can include:

1. First confirmation of a PENDING booking returns `true`.
2. Repeated confirmation of a CONFIRMED booking returns `false`.
3. Missing booking ID throws the agreed exception type.
4. Invalid input leaves state unchanged.
5. Consistency/atomicity rules are verified at the level required by the port.

**Consumer unit tests with fakes and adapter contract tests answer two different questions**: does the consumer use the port properly, and does the implementation fulfill the port properly? If the fake differs semantically from the real adapter, unit tests can give false confidence.

For JDBC, calling `new JdbcBookingStore()` multiple times **does not guarantee clean test data**, because instances may point to the same database. Contract tests for real adapters need a fixture that owns the database/schema/transaction and cleans up properly.

## 11. Testing Exceptions Without Swallowing Failures

To test a failure path, distinguish:

- **Contractual errors:** e.g., `NoSuchElementException` when a booking does not exist.
- **Unexpected errors:** e.g., `NullPointerException` from a bug in the fake or service.
- **Errors after a side effect:** the notifier throws after the store has already changed.

The `expectThrows(...)` helper in Section 7 checks the **exact expected exception type** and fails if nothing was thrown or the wrong type was thrown. Do not write:

```java
try {
    service.confirm(command);
} catch (Exception ignored) {
    // Catching all and ignoring -> test can PASS for the wrong reason.
}
```

In the notifier-failure case, the test intentionally verifies:

```java
check(f.store.isConfirmed("B-101"),
        "Store may have already changed before notifier failed");
```

This does **not** mean a production system should accept lost notifications. It proves a current property of the algorithm: the store is called before the notifier. If reliable notification delivery is required, you need mechanisms such as a **transactional outbox, controlled retries, idempotency keys**, or a separate delivery state. DI does not turn two external systems into one atomic transaction.

### Should You Force Fakes to Throw From Every Method?

No. Simulate **the error cases the consumer's behavior must handle**. A fake with too many modes, flags, and branches can itself become hard to verify. When a fake grows complex, consider small per-test stubs or narrowing the committed contract.

## 12. When Should You Assert Call Ordering?

In booking confirmation, the `store -> notifier` order is meaningful: a notification must not be sent when the store refuses to transition state.

The `events` list lets you verify:

```text
store:B-101
send:B-101
```

On repeated confirmation:

```text
store:B-101
send:B-101
store:B-101
```

There is no `send` entry on the second call.

However, not every order is part of the contract. If two independent reads can occur in either order and still be business-correct, tests should not enforce one order merely because the current implementation happens to be written that way.

Ask one question before every interaction assertion:

> "If a developer refactors internally while preserving every caller-observable behavior, should this test fail?"

If the answer is **no**, the assertion may be testing implementation details rather than the contract.

## 13. Scope and Concurrency: Sequential Tests Are Not Enough for Shared Dependencies

In unit tests, each `Fixture` has its own store/notifier. That is good for test isolation, but production may share **one instance** of `BookingService` or repository across concurrent requests.

If multiple threads call the same `HashMap`-backed `InMemoryBookingStore`, the tests in Section 7 **do not prove thread safety**. Constructor injection and `private final` only make dependency references explicit/non-reassignable; they do not turn `HashMap` into a safe concurrent structure.

When a system handles concurrent requests:

- Identify which objects are shared in the **object graph**.
- Specify **atomicity** and **thread-safety** contracts for the store/notifier.
- Use database transactions/constraints or appropriate concurrent structures in the implementation.
- Test concurrency, without treating a single PASS run as proof across all interleavings.
- Distinguish multiple service instances from multiple data sources: two distinct adapters can still write to the same database.

For instance, replacing `HashMap` with `ConcurrentHashMap` **may still be insufficient** if the algorithm performs "read state -> check -> write" as separate operations. You must protect the **entire first-confirmation decision**, not just individual collection calls.

## 14. Asynchrony and Test Double Lifecycles

With `CompletableFuture`, `ExecutorService`, or a message queue, a call may complete **after the test method returns**. Asserting immediately risks checking too early:

```java
// Async sketch only; do not merge into Main.java in Section 6.
CompletableFuture<Void> future = CompletableFuture.runAsync(
        () -> notifier.send(message), executor);

// Must wait for the state required by the test contract.
future.join();
```

In real tests:

1. Wait for task completion via `Future.get(...)`/`join()`, latches, or appropriate synchronization; set a timeout when needed to avoid hanging indefinitely.
2. Do not use arbitrary `Thread.sleep(...)` calls to guess when a task finishes.
3. Capture exceptions from the task and assert per contract.
4. Do not share an unsynchronized `ArrayList` recorder across threads.
5. Close executors, clients, files, or resources created by the fixture, even if assertions fail.

**Ownership:** if a test fixture opens a resource, the fixture is responsible for closing it. If a service only **borrows** an injected executor or HTTP client, it must not call `shutdown()`/`close()` in every use case. For real test resources, use `try-with-resources` or guaranteed teardown.

**Context:** `requestId` data in `BookingCommand` belongs to each call. DI does not automatically propagate `ThreadLocal`, security context, or request scope to another worker thread. If an async task needs data, pass the appropriate values explicitly; do not let fakes read global state that mutates per request.

## 15. Exact Boundary Between Unit Tests, Contract Tests, and Integration Tests

Not starting a framework is the **right choice for business unit tests** in this exercise. Still, we must recognize what these tests **cannot verify**.

| What Needs to Be Proven | Appropriate Test | Why? |
| --- | --- | --- |
| Service sends notification with right payload when store returns `true`. | **Unit test** with recording fake. | Checks orchestration logic across ports. |
| Service does not send when store returns `false` or throws. | **Unit test** with fake/stub. | Easy to drive controlled branches. |
| Fake and JDBC adapter both obey `confirmIfPending` semantics. | **Contract test** running shared suite. | Verifies implementation substitutability. |
| JDBC adapter uses transactions and maps SQL errors properly. | **Integration test** with real database. | Requires real infrastructure and mapping. |
| Spring detects beans and picks right implementation per profile. | **Wiring/context test**. | Direct unit tests do not run the container. |
| Transaction/security advice on proxies takes effect. | **Integration test** through real proxy. | `new BookingService(fake)` bypasses interceptors. |
| Scope/lifecycle closes resources at the right time. | **Lifecycle/integration test**. | Depends on actual framework, scope, and adapter. |
| Data does not mix across concurrent requests. | **Concurrency test** plus contract analysis. | Sequential unit tests do not cover concurrency. |

Do not turn every test into `@SpringBootTest` just because the app uses Spring. Conversely, do not treat a plain-Java suite PASS as proof that the container registered beans properly, the database is ready, or transactions are active.

### When a DI Container Enters, What Changes?

`BookingService` still only needs `BookingStore`, `NotificationPort`, and `Clock`. The container can instantiate real adapters and pass them to the constructor per configuration. **Unit tests do not need to change** if contract boundaries are sound.

One caveat: some containers inject **proxies** for lazy, transactional, or request-scoped beans. Direct unit tests with fakes do not exercise those mechanisms. Test them at the integration layer **when proxy behavior is part of the requirements**.

## 16. Common Mistakes When Writing Unit Tests with Fakes

| Mistake | Why It Makes Tests Unreliable | How to Improve |
| --- | --- | --- |
| Calling `new JdbcBookingStore()` inside the service. | Unit tests get dragged into DB/configuration setup. | Inject `BookingStore` via constructor. |
| Service calls `ApplicationContext.getBean(...)`. | Tests must simulate the container instead of collaborators. | Use typed dependencies/selectors; pick implementations at composition root. |
| Fake always returns `true` for every confirmation. | Masks duplicate-notification bugs. | Write stateful fakes honoring the contract or narrow intentional stubs. |
| Reusing one global fake for the entire suite. | Data from earlier tests pollutes later tests. | Create a fresh `Fixture` per scenario. |
| Relying on `System.currentTimeMillis()` in assertions. | Tests become flaky depending on execution timing. | Inject `Clock.fixed(...)`. |
| Asserting only return values, ignoring side effects. | Notification logic could be wrong even if return value matches. | Assert both outcomes and key interactions. |
| Asserting every private helper call. | Behavior-preserving refactors break tests. | Stick to observable contracts. |
| Catching and ignoring all exceptions. | Test PASSes due to an unrelated error. | Verify exact exception type, postconditions, and calls. |
| Sharing an `ArrayList` in fakes during multithreaded tests. | Recorder itself has race conditions. | Use concurrent/synchronized collections and await task completion. |
| Using `Thread.sleep(100)` to wait for async tasks. | Flaky on slow machines or under load. | Use `Future`, latches, or bounded completion conditions. |
| Assuming fakes prove production adapters work. | Fakes do not run real SQL, network, or transactions. | Write separate contract and integration tests. |
| Thinking constructor injection fixes notifier failure after store write. | Two side effects remain non-atomic. | Design outbox/retry/idempotency as required. |
| Starting the container in tests just to inject fakes. | Slows tests and blurs unit/wiring boundaries. | Use `new BookingService(fakeStore, fakeNotifier, fixedClock)`. |
| Thinking "framework-free" means "never test the framework." | Misses bean registration, proxies, and lifecycle checks. | Layer tests according to what must be proven. |

## 17. End-to-End Practice Workflow

If you redo this exercise from scratch without looking at the sample code, follow this sequence:

1. **State the use-case contract in words:** first confirmation sends, repeat confirmation does not send, missing booking throws.
2. **Define ports** `BookingStore` and `NotificationPort`. Include only methods `BookingService` genuinely needs.
3. **Write `BookingService` using constructor injection**, with no infrastructure `new` inside.
4. **Create immutable `BookingCommand`**, holding per-call data.
5. **Create a fake store** with a small data structure and contract-compliant state.
6. **Create a recording notifier** to capture received messages and simulate send failures.
7. **Inject `Clock.fixed(...)`** to assert timestamps without depending on the system clock.
8. **Create a fresh fixture per scenario**, seeding data in Given.
9. **Write Then assertions** covering return value, message payload, send count, and error paths.
10. **Run directly via `javac`/`java`**, observing how failures surface when an assertion breaks.
11. **Swap adapters at the composition root** without touching `BookingService`.
12. **Add contract/integration tests** when implementing real JDBC, email APIs, or a DI container.

### Self-Assessment Checklist

- [ ] Unit tests instantiate the service via constructor **without an application context**.
- [ ] The fake stores at least two states and preserves `confirmIfPending` semantics.
- [ ] Each test has isolated data, independent of suite execution order.
- [ ] A fixed clock is used instead of reading wall-clock time in assertions.
- [ ] Tests cover first confirmation, repeat confirmation, missing booking, and invalid input.
- [ ] Tests cover two requests with unmixed data.
- [ ] Tests cover notifier throwing an exception and verify post-failure state.
- [ ] Assertions check key behaviors without locking down implementation details.
- [ ] What unit tests prove is clearly separated from what needs integration tests.

## 18. Extension Exercises

### Exercise 1 — Write Tests Before Completing the Service

Clear the body of `BookingService.confirm(...)` (keep the signature) and write `testFirstConfirmation()` first. From the test, deduce which collaborators the service must call and what it must return. Complete the method so the test passes without mentioning concrete class names in the service.

### Exercise 2 — Catch Duplicate Sends

Change `RecordingStore.confirmIfPending(...)` to a broken implementation that always returns `true` if the ID exists. Run `testRepeatedConfirmation()`. Which test catches the defect and why? Rewrite the contract clearly explaining the meaning of `true`.

### Exercise 3 — Add Notification Channels

Suppose the command includes `Channel.EMAIL` or `Channel.SMS`. Use a strongly typed selector injected via the constructor, while `channel` stays in the command. Write tests verifying that the right fake strategy is chosen and an unconfigured channel is rejected without calling the wrong store/sender.

### Exercise 4 — From Fake to JDBC

Design a `JdbcBookingStore` satisfying the same PENDING/CONFIRMED contract. List which contract test scenarios can be reused from the fake, and which integration tests specifically require a database (such as unique constraints, transactions, and exception mapping).

### Exercise 5 — When the Notifier Fails

Currently, the store transitions to CONFIRMED before the notifier throws. If the business requires notifications to be reliably retried, sketch an outbox or separate delivery status. What fake needs to be added to verify writing the pending notification? Do not assume sending email and writing to a database share a transaction just because both sit in the service.

### Exercise 6 — Multiple Threads Sharing a Store

Use one service and store across multiple `ExecutorService` tasks confirming the same ID concurrently. What does the contract require so only one call returns `true`? Why is the example's `HashMap` insufficient, and how must the entire "check then update state" operation be protected?

### Exercise 7 — Test the Container at the Right Layer

If you later switch from manual DI to Spring, propose a wiring test that only checks: the container instantiates `BookingService`, selects the right `BookingStore` for production, and closes resources according to scope. Why should you not delete the plain-Java unit tests when adding wiring tests?

### Self-Check Hints

- **Exercise 1:** the service only needs the three constructor dependencies, returns `true` after the store transitions state, and passes the message to the notifier; no adapters instantiated in the method.
- **Exercise 2:** `testRepeatedConfirmation` fails because the notifier is called a second time; this is a **store contract violation**, not a DI bug.
- **Exercise 3:** the selector is a stable collaborator, while `Channel` is request data; test with fake strategies and never pass user-supplied bean names into a container lookup.
- **Exercise 4:** reuse the same state, outcome, and error scenarios; the JDBC adapter needs additional real-DB integration tests and cleanup fixtures.
- **Exercise 5:** you can write an outbox record in the same transaction as the state change, then let a worker send idempotently; exact choices depend on business requirements.
- **Exercise 6:** an atomic/transactional operation preserving the first-confirmation contract is needed—either a conditional database update or proper concurrent synchronization within one JVM.
- **Exercise 7:** wiring tests verify container/configuration, whereas unit tests protect business logic quickly and independently; the two layers provide different evidence.

**Key takeaway:** unit tests do not need a framework when **a service depends only on swappable contracts** and **per-call data is passed explicitly**. Fakes control state and error scenarios; recorders observe side effects; `Clock.fixed(...)` makes tests deterministic. Keep fakes faithful to contracts, build independent fixtures, and assert behaviors callers truly care about. When you need to verify real databases, containers, proxies, scopes, or lifecycles, add contract/integration tests at the appropriate layer—without sacrificing the benefits of plain-Java unit tests.

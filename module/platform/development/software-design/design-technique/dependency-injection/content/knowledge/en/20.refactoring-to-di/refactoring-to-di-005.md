# Separating Per-Call Data from Dependencies That Live with the Object

## 1. Refactoring to DI is not just moving `new` into constructors

When migrating a system to **Dependency Injection (DI)**, a familiar step is stopping services from instantiating repositories or clients themselves and passing them via constructors instead:

```java
BookingStore store = new InMemoryBookingStore();
ConfirmationSender sender = new ConsoleConfirmationSender();
BookingService service = new BookingService(store, sender);
```

Yet another design flaw often survives even after this step: **putting data that changes per call into a service's constructor or long-lived fields**.

An application may keep one `BookingService` alive for its entire runtime. Meanwhile, each confirmation request carries its own `bookingId`, recipient address, and `requestId`. Storing those values inside a shared service risks letting a later request accidentally read data from an earlier request. When multiple threads or asynchronous tasks share the service, the consequences become even harder to trace.

**This lesson belongs to the "Refactoring to DI" chapter of the DEPENDENCY_INJECTION module.** The module's goal is learning **Dependency Injection and Inversion of Control (IoC)** to separate using dependencies from creating and wiring objects; practicing **constructor injection, composition roots, scope/lifecycles, and plain Java testing** before adopting a DI container.

> **Principle:** Pass **collaborators and configuration stable across the object's lifecycle** into the constructor; pass **values belonging to a single execution** as method parameters or commands. Do not use DI to extend the lifetime of data that should only live for one request.

Understand this as a **distinction by role and lifetime**, not a rigid rule that "every string goes into methods and every object goes into constructors." A `Clock` is an object passed via constructor; a `ConfirmationCommand` is also an object, yet it is data for a single call.

## 2. Two axes to distinguish: "what is it?" and "how long does it live?"

We must answer **two separate questions** for every value:

1. Is it a **collaborator/dependency** the service needs to do its work, or **data of the current business operation**?
2. Is it valid for the **entire lifetime of the service**, a narrow scope like a request, or just a single call?

| Value | Role | Usually appropriate place | Reason |
| --- | --- | --- | --- |
| `BookingStore` | Collaborator: performs persistence | Service constructor | Service needs persistence capability across many calls. |
| `ConfirmationSender` | Collaborator: sends notifications | Constructor | Implementation is chosen and managed by the composition root. |
| `Clock` | Collaborator providing time | Constructor | Enables deterministic time testing via `Clock.fixed(...)`. |
| `bookingId` | Data for one confirmation | Method parameter / `ConfirmationCommand` | Changes on every request. |
| `recipient` | Target destination for one send | Method parameter / command | Should not be retained inside a shared service. |
| `requestId` | Correlation data for one execution | Method parameter / command | Used to trace a request, not fixed configuration. |
| `Instant createdAt` | Timestamp value of one operation | Local variable / command / result | Unlike `Clock`, this is a specific point in time. |
| Fixed adapter `apiEndpoint`, `timeout` | Adapter configuration in an environment | Adapter constructor/configuration | Typically stable across the adapter's lifetime. |
| `tenantId` | Depends on tenancy model | Usually per-request command/context | If a service serves multiple tenants, never hold "current tenant" in a mutable field. |
| `Transaction` or `RequestContext` | Scope-bound data/resource | Managed request/transaction scope | Never retain inside a singleton after the scope ends. |

### Do not equate data type with role

`String apiEndpoint` is configuration living alongside the adapter; `String bookingId` is per-call data. `BookingStore` is a collaborating object; `ConfirmationCommand` is a data object. Deciding what enters a constructor must rely on **when a value becomes available, its stability, and ownership**, not on whether it is a `String` or a `class`.

### Valid exceptions exist

If a design deliberately creates **a dedicated handler object per request**, a request-scoped object's constructor may accept request data, provided its lifetime is properly bounded and it is never reused. For example, an immutable `BookingConfirmationJob` can hold the `bookingId` of a single job.

In this lesson, `BookingService` is designed for **reuse across many calls**, so request data must be passed to its method. Do not mechanically apply "constructors may never accept data" to every class type.

## 3. Anti-pattern: a service holding "current request" fields

A common legacy pattern:

```java
// Counterexample: shared service holding per-request state.
final class LegacyBookingService {
    private final BookingStore store;
    private final ConfirmationSender sender;

    private String currentBookingId;
    private String currentRecipient;

    LegacyBookingService(BookingStore store, ConfirmationSender sender) {
        this.store = store;
        this.sender = sender;
    }

    void setRequest(String bookingId, String recipient) {
        currentBookingId = bookingId;
        currentRecipient = recipient;
    }

    void confirmCurrent() {
        store.confirmFirstTime(currentBookingId);
        // Sends to currentRecipient; another request may just have overwritten the fields.
    }
}
```

This is an **illustrative counterexample**, not part of the complete runnable program in section 6. Even though both dependencies are injected via constructor, placing `currentBookingId` and `currentRecipient` in fields makes the service depend on **call order** and **leftover state**:

- Forgetting to call `setRequest(...)` makes behavior depend on stale data or `null`.
- Calling `setRequest(...)` for request B before request A's `confirmCurrent()` lets A process B's data.
- A singleton instance can handle concurrent requests; their state **overwrites one another**.
- Unit tests must prepare the object via multiple calls, easily missing invalid intermediate states.
- Moving work to another thread makes field-read timing unpredictable.

### Interleaving causes data mixing

Suppose the service is shared between two threads:

| Time | Thread A | Thread B | Fields on shared service |
| --- | --- | --- | --- |
| T1 | `setRequest("B-101", "a@example.com")` | | `B-101`, `a@example.com` |
| T2 | | `setRequest("B-202", "b@example.com")` | `B-202`, `b@example.com` |
| T3 | `confirmCurrent()` | | A may read B's values |
| T4 | | `confirmCurrent()` | B also reads B's values |

The result can be **confirming the wrong booking, sending to the wrong recipient, or logging the wrong request**. Adding `volatile` to those two fields does not prevent them from being overwritten by another call; it does not make the pair of values an "atomic request."

### Another variant: injecting request data into a singleton

```java
// Also a counterexample if BookingService lives across multiple requests.
new BookingService(store, sender, "B-101", "a@example.com");
```

If every confirmation had to construct a new `BookingService`, we would conflate **collaborator instantiation cost** with **use-case data**. If the instance is shared instead, the first request's data gets "frozen" inside the service. Both obscure the boundary.

## 4. Refactoring target: fixed dependencies, data passed per call

A clearer design:

```java
final class BookingService {
    private final BookingStore store;
    private final ConfirmationSender sender;
    private final java.time.Clock clock;

    BookingService(
            BookingStore store,
            ConfirmationSender sender,
            java.time.Clock clock) {
        this.store = java.util.Objects.requireNonNull(store);
        this.sender = java.util.Objects.requireNonNull(sender);
        this.clock = java.util.Objects.requireNonNull(clock);
    }

    boolean confirm(ConfirmationCommand command) {
        // Validate command and execute business logic.
        // No currentBookingId/currentRecipient fields.
        return false; // Structural skeleton only; see runnable example in section 6.
    }
}
```

This is a **skeleton to illustrate the API boundary**. The complete runnable code in section 6 implements the real `confirm` method.

The new structure separates cleanly:

- **Constructor:** the service needs `BookingStore`, `ConfirmationSender`, and `Clock` capabilities across its lifetime.
- **Method:** the current confirmation provides a `ConfirmationCommand` containing `bookingId`, `recipient`, and `requestId`.
- **Local variables:** the `firstConfirmation` flag and execution timestamp exist only within the running call.
- **Composition root:** creates adapters and supplies them to the constructor; never puts request data into startup configuration.
- **Controller/consumer:** receives each request's data, validates permissions/input, and calls `service.confirm(command)`.

```mermaid
flowchart TD
    ROOT["Main.main() / Composition root"]
    STORE["BookingStore #1"]
    SENDER["ConfirmationSender #1"]
    CLOCK["Clock #1"]
    SERVICE["BookingService #1<br/>holds no request data"]
    A["Command A<br/>B-101, a@example.com"]
    B["Command B<br/>B-202, b@example.com"]

    ROOT -. "creates/injects" .-> STORE
    ROOT -. "creates/injects" .-> SENDER
    ROOT -. "creates/injects" .-> CLOCK
    ROOT -. "creates/injects" .-> SERVICE
    SERVICE -->|"field"| STORE
    SERVICE -->|"field"| SENDER
    SERVICE -->|"field"| CLOCK
    A -->|"confirm(command)"| SERVICE
    B -->|"confirm(command)"| SERVICE
```

The two commands are **passed into separate calls**. They never become mutable fields on `BookingService`. The service can be reused repeatedly without needing a "reset request" call before accepting new requests.

## 5. When to use multiple parameters vs. a command object?

For a method with just two clear values, this style may be good enough:

```java
boolean confirm(String bookingId, String recipient);
```

When the flow also needs `requestId`, context info, or related options, a **command/value object** groups data belonging to one request:

```java
boolean confirm(ConfirmationCommand command);
```

A command should be:

1. **Immutable after creation**: use `final` fields and no setters in Java 11 examples.
2. **Validated early**: disallow blank IDs/recipients if required by the API.
3. **Meaningful to the domain**: not merely an arbitrary `Map<String, Object>`.
4. **Free of long-lived dependencies**: do not stuff `ConnectionPool` or `HttpClient` into a command and call it request data.
5. **Not assumed safe to log in full**: recipient addresses, tokens, or personal data must follow security policies.

`ConfirmationCommand` is **data**; `BookingStore` is a **dependency**. Both can be Java objects, yet their roles differ. Using `record` is unnecessary in this lesson so it compiles on JDK 11; records are newer Java syntax.

### Why does `Clock` go in the constructor while `Instant` belongs in the method?

`Clock` is **the supplied source of time**. It lets the service ask "what time is it now?" and lets tests pass `Clock.fixed(...)`. `Instant.now(clock)` is **the value of one execution**; storing it in a service field would cause subsequent requests to share an outdated timestamp.

Similarly, a notification adapter can be long-lived and shared when safe; **the notification payload** must be constructed fresh from each request's data.

## 6. Complete plain Java example: refactoring before adopting a DI container

The following program has one `BookingService` reused across multiple confirmations. It receives three dependencies from the composition root yet **stores neither `bookingId`, `recipient`, nor `requestId` in service fields**.

The example's repository uses `ConcurrentHashMap.newKeySet()` to perform an atomic "confirm first time" operation per ID **within the same JVM set instance**. This is a simplification for illustration and to make section 8's concurrency test meaningful; it does not replace a real database, transactions, or production confirmation rules.

Save the complete code in **`Main.java`**, running on **JDK 11 or later**:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Objects;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;

public class Main {
    private static String requiredText(String value, String name) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(name + " must not be blank");
        }
        return value;
    }

    // One command for ONE call, not a singleton dependency.
    static final class ConfirmationCommand {
        final String bookingId;
        final String recipient;
        final String requestId;

        ConfirmationCommand(
                String bookingId, String recipient, String requestId) {
            this.bookingId = requiredText(bookingId, "bookingId");
            this.recipient = requiredText(recipient, "recipient");
            this.requestId = requiredText(requestId, "requestId");
        }
    }

    // Outgoing data built from each command.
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

    // Collaborators living across the service/adapter lifecycle.
    interface BookingStore {
        boolean confirmFirstTime(String bookingId);
    }

    interface ConfirmationSender {
        void send(ConfirmationMessage message);
    }

    static final class BookingService {
        private final BookingStore store;
        private final ConfirmationSender sender;
        private final Clock clock;

        BookingService(BookingStore store,
                       ConfirmationSender sender,
                       Clock clock) {
            this.store = Objects.requireNonNull(store, "store");
            this.sender = Objects.requireNonNull(sender, "sender");
            this.clock = Objects.requireNonNull(clock, "clock");
        }

        boolean confirm(ConfirmationCommand command) {
            Objects.requireNonNull(command, "command");

            // Local variables: each call has isolated execution state.
            boolean changed = store.confirmFirstTime(command.bookingId);
            if (!changed) {
                return false;
            }

            Instant confirmedAt = Instant.now(clock);
            ConfirmationMessage message = new ConfirmationMessage(
                    command.bookingId,
                    command.recipient,
                    command.requestId,
                    confirmedAt);
            sender.send(message);
            return true;
        }
    }

    static final class InMemoryBookingStore implements BookingStore {
        private final Set<String> confirmedIds =
                ConcurrentHashMap.newKeySet();

        @Override
        public boolean confirmFirstTime(String bookingId) {
            return confirmedIds.add(
                    requiredText(bookingId, "bookingId"));
        }

        boolean isConfirmed(String bookingId) {
            return confirmedIds.contains(bookingId);
        }
    }

    static final class ConsoleConfirmationSender
            implements ConfirmationSender {
        @Override
        public void send(ConfirmationMessage message) {
            System.out.println(
                    "Send " + message.bookingId
                    + " to " + message.recipient
                    + " [request=" + message.requestId
                    + ", at=" + message.confirmedAt + "]");
        }
    }

    public static void main(String[] args) {
        // COMPOSITION ROOT: select implementations and supply dependencies.
        InMemoryBookingStore store = new InMemoryBookingStore();
        ConfirmationSender sender = new ConsoleConfirmationSender();
        Clock clock = Clock.fixed(
                Instant.parse("2026-01-02T03:04:05Z"), ZoneOffset.UTC);
        BookingService service = new BookingService(store, sender, clock);

        // Request data does not enter the service constructor.
        ConfirmationCommand first = new ConfirmationCommand(
                "B-101", "a@example.com", "REQ-A");
        ConfirmationCommand second = new ConfirmationCommand(
                "B-202", "b@example.com", "REQ-B");

        System.out.println("B-101 first time? " + service.confirm(first));
        System.out.println("B-202 first time? " + service.confirm(second));
        System.out.println("B-101 repeat confirm? "
                + service.confirm(first));
        System.out.println("Store has B-202? "
                + store.isConfirmed("B-202"));
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 Main.java
java Main
```

Expected output:

```text
Send B-101 to a@example.com [request=REQ-A, at=2026-01-02T03:04:05Z]
B-101 first time? true
Send B-202 to b@example.com [request=REQ-B, at=2026-01-02T03:04:05Z]
B-202 first time? true
B-101 repeat confirm? false
Store has B-202? true
```

### Observing responsibility boundaries

| Component | Created when? | State retained |
| --- | --- | --- |
| `InMemoryBookingStore` | Once at bootstrap | Set of confirmed IDs; this is adapter state. |
| `ConsoleConfirmationSender` | Once at bootstrap | Holds no request recipient. |
| `Clock.fixed(...)` | Once at bootstrap | Stable time source for demo/tests. |
| `BookingService` | Once at bootstrap | Three `final` dependency references, **no `currentRequest`**. |
| `ConfirmationCommand` | Per request | Booking ID, recipient, request ID for that request. |
| `ConfirmationMessage` | When first confirmation succeeds | Details of the specific message sent. |

`Clock.fixed` intentionally yields the same timestamp on every call for deterministic output. In production, the composition root typically supplies `Clock.systemUTC()` or an appropriate clock. What matters is that **time is read inside the method from the time source**, rather than storing "first request's time" on the service.

### Limitations of the example

- `InMemoryBookingStore` only holds a set of IDs; it does not check database record existence or caller authorization.
- `requiredText` only rejects empty/whitespace strings; it is not email validation, sender identity verification, or access control.
- If `store.confirmFirstTime` succeeds yet `sender.send` fails, state changed while no notification was sent. Real systems need appropriate transaction, outbox, retry, and idempotency policies.
- Thread safety of this simple repository **does not automatically prove** real notifiers, real clients, or the entire workflow are thread-safe or distributed-safe.

What the program proves is that **DI supplies stable collaborators, while methods receive data specific to each execution**.

## 7. Plain Java unit test: each call uses its own command

One benefit of refactoring is that tests do not call setters to "prepare the current request" before running business logic. We construct the service with fake collaborators and pass each command explicitly.

Append class `BookingServiceTest` after the closing `}` of `Main` in the **same `Main.java` file** from section 6:

```java
class BookingServiceTest {
    static final class RecordingStore implements Main.BookingStore {
        final java.util.Set<String> confirmed =
                new java.util.HashSet<>();
        final java.util.List<String> calls =
                new java.util.ArrayList<>();

        @Override
        public boolean confirmFirstTime(String bookingId) {
            calls.add(bookingId);
            return confirmed.add(bookingId);
        }
    }

    static final class RecordingSender implements Main.ConfirmationSender {
        final java.util.List<Main.ConfirmationMessage> messages =
                new java.util.ArrayList<>();

        @Override
        public void send(Main.ConfirmationMessage message) {
            messages.add(message);
        }
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        RecordingStore store = new RecordingStore();
        RecordingSender sender = new RecordingSender();
        java.time.Instant fixed =
                java.time.Instant.parse("2026-01-02T03:04:05Z");

        Main.BookingService service = new Main.BookingService(
                store,
                sender,
                java.time.Clock.fixed(
                        fixed, java.time.ZoneOffset.UTC));

        Main.ConfirmationCommand a = new Main.ConfirmationCommand(
                "B-101", "alice@example.com", "REQ-1");
        Main.ConfirmationCommand b = new Main.ConfirmationCommand(
                "B-202", "bob@example.com", "REQ-2");

        check(service.confirm(a), "A must be confirmed the first time");
        check(service.confirm(b), "B must be confirmed the first time");
        check(!service.confirm(a), "Repeat confirm of A must return false");

        check(store.calls.equals(java.util.List.of(
                "B-101", "B-202", "B-101")), "Store received wrong IDs");
        check(sender.messages.size() == 2,
                "Must send exactly two notifications");

        Main.ConfirmationMessage first = sender.messages.get(0);
        Main.ConfirmationMessage second = sender.messages.get(1);

        check("B-101".equals(first.bookingId)
                        && "alice@example.com".equals(first.recipient)
                        && "REQ-1".equals(first.requestId)
                        && fixed.equals(first.confirmedAt),
                "Notification A has mixed data");
        check("B-202".equals(second.bookingId)
                        && "bob@example.com".equals(second.recipient)
                        && "REQ-2".equals(second.requestId)
                        && fixed.equals(second.confirmedAt),
                "Notification B has mixed data");

        boolean rejected = false;
        try {
            new Main.ConfirmationCommand(
                    "   ", "bob@example.com", "REQ-3");
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }
        check(rejected, "Invalid command must be rejected early");

        // Constructor must still enforce required dependencies.
        boolean missingDependencyRejected = false;
        try {
            new Main.BookingService(null, sender,
                    java.time.Clock.systemUTC());
        } catch (NullPointerException expected) {
            missingDependencyRejected = true;
        }
        check(missingDependencyRejected,
                "Must not accept missing BookingStore");

        System.out.println("PASS: per-call data separated from dependencies");
    }
}
```

Run:

```bash
javac -encoding UTF-8 Main.java
java BookingServiceTest
```

Expected output:

```text
PASS: per-call data separated from dependencies
```

The test verifies:

1. **The same service** handles two commands carrying different data.
2. The store receives the **exact booking IDs in call order**.
3. Notifications for A and B keep their exact `bookingId / recipient / requestId` tuples without stale values.
4. Repeat confirmation produces no third notification per the example's simple contract.
5. Invalid command data is rejected on construction; missing required dependencies are rejected in the constructor.

This is a **sequential unit test** using fakes not designed for multithreaded sharing. It proves the data boundary for these cases—it does **not** automatically prove the entire system is thread-safe or resilient to external failures.

## 8. When multiple threads share the service: testing data isolation

Removing fields holding request data eliminates one source of race conditions, yet **does not automatically make every dependency thread-safe**. You still must pick appropriate implementations when multiple threads share them.

Section 6's `InMemoryBookingStore` uses a concurrent set. To verify a scenario with many concurrent requests having distinct IDs and recipients, append this class **outside `Main`** at the end of `Main.java`:

```java
class PerCallConcurrencyTest {
    static final class ConcurrentSender
            implements Main.ConfirmationSender {
        final java.util.Queue<Main.ConfirmationMessage> messages =
                new java.util.concurrent.ConcurrentLinkedQueue<>();

        @Override
        public void send(Main.ConfirmationMessage message) {
            messages.add(message);
        }
    }

    public static void main(String[] args) throws Exception {
        Main.InMemoryBookingStore store =
                new Main.InMemoryBookingStore();
        ConcurrentSender sender = new ConcurrentSender();
        Main.BookingService service = new Main.BookingService(
                store, sender, java.time.Clock.systemUTC());

        java.util.concurrent.ExecutorService executor =
                java.util.concurrent.Executors.newFixedThreadPool(6);
        java.util.concurrent.CountDownLatch start =
                new java.util.concurrent.CountDownLatch(1);
        java.util.List<java.util.concurrent.Future<Boolean>> futures =
                new java.util.ArrayList<>();

        final int requestCount = 30;

        try {
            for (int i = 0; i < requestCount; i++) {
                final int index = i;
                futures.add(executor.submit(() -> {
                    start.await();
                    return service.confirm(new Main.ConfirmationCommand(
                            "B-" + index,
                            "user" + index + "@example.com",
                            "REQ-" + index));
                }));
            }

            start.countDown();

            for (java.util.concurrent.Future<Boolean> future : futures) {
                if (!future.get(10,
                        java.util.concurrent.TimeUnit.SECONDS)) {
                    throw new AssertionError(
                            "Each distinct ID must confirm the first time");
                }
            }
        } finally {
            start.countDown();
            executor.shutdownNow();
            executor.awaitTermination(
                    5, java.util.concurrent.TimeUnit.SECONDS);
        }

        java.util.Map<String, Main.ConfirmationMessage> byId =
                new java.util.HashMap<>();
        for (Main.ConfirmationMessage message : sender.messages) {
            if (byId.put(message.bookingId, message) != null) {
                throw new AssertionError("Duplicate ID notification");
            }
        }

        if (byId.size() != requestCount) {
            throw new AssertionError("Missing notifications: " + byId.size());
        }
        for (int i = 0; i < requestCount; i++) {
            Main.ConfirmationMessage message = byId.get("B-" + i);
            if (message == null
                    || !("user" + i + "@example.com")
                            .equals(message.recipient)
                    || !("REQ-" + i).equals(message.requestId)) {
                throw new AssertionError(
                        "Two requests mixed data at ID B-" + i);
            }
        }

        System.out.println("PASS: data across 30 calls remained isolated");
    }
}
```

Run:

```bash
javac -encoding UTF-8 Main.java
java PerCallConcurrencyTest
```

Expected output:

```text
PASS: data across 30 calls remained isolated
```

The test **does not rely on message order** because tasks can finish under different schedules. Instead, it checks data keyed by `bookingId`. This is a practical check for the bug where "request A's recipient goes out with B's booking ID."

**Limitation:** only a subset of schedules runs; the test does not prove all interleavings, timeouts, multi-process setups, or safety of real notifiers. The real foundation is a design holding no request data in shared fields, concurrent contracts of concurrent sets/queues, and analysis of relevant invariants.

## 9. Step-by-step refactoring workflow instead of changing everything at once

In a codebase with active users, split the work into verifiable steps:

| Step | Change | How to verify |
| --- | --- | --- |
| **1. Lock current behavior** | List inputs, outputs, errors, and side effects of the existing flow. | Write characterization tests for key success/failure cases. |
| **2. Classify data** | Mark which fields are stable dependencies and which are per-request data. | Build a constructor/method/scope table as in section 2. |
| **3. Create explicit command or parameters** | Move `bookingId`, recipient, requestId into `confirm(...)`. | Test two consecutive calls using the same service with different data. |
| **4. Remove transient state on the service** | Remove `setRequest(...)` and `current...` fields. | Test that "set first, confirm second" ordering is no longer needed. |
| **5. Extract dependency contracts** | Service accepts `BookingStore` and `ConfirmationSender` via constructor. | Unit-test with fakes without booting database/mail client. |
| **6. Move `new` to composition root** | Bootstrap creates adapters and provides them to the service. | Audit the graph and test swapping implementations at bootstrap. |
| **7. Preserve business rules** | Only change how data and dependencies are received; avoid accidentally changing confirmation rules. | Run characterization tests against recorded expectations. |
| **8. Verify scope & concurrency** | Do not hold request context in singletons; choose thread-safe adapters properly. | Test multiple calls; add concurrency/contract tests. |
| **9. Check async/lifecycle** | Pass request commands into tasks; manage executors and resources under proper owners. | Test delayed tasks, errors, timeouts, and shutdown as required. |

**You do not have to create interfaces for every class** in step 5. Only extract abstractions when they mark meaningful boundaries or substitutability used by consumers. JDK's `Clock` is already a suitable abstraction for many time needs; do not create `MyClock` just to prove DI.

### An intentional transition step

When legacy APIs still have many callers, keep a temporary compatibility adapter:

```java
// Illustrative at a migration boundary, not a recommended long-term API.
final class LegacyConfirmationFacade {
    private final BookingService service;

    LegacyConfirmationFacade(BookingService service) {
        this.service = service;
    }

    boolean confirm(
            String bookingId, String recipient, String requestId) {
        return service.confirm(
                new ConfirmationCommand(bookingId, recipient, requestId));
    }
}
```

Type names here follow the types presented above but are written short for readability; outside the example's `Main` class, use nested names such as `Main.BookingService`. Point to remember: **the facade passes data into each call** instead of recreating the two-method `setRequest` stateful mechanism. Mark the legacy API for removal and retain it only during controlled migration.

## 10. Do not confuse request data with dependency scope

DI containers support scopes such as singleton, request, or prototype, yet scopes **cannot fix choosing the wrong data boundary**.

### Case A — Shared service, per-call command

```text
Application scope:
    BookingService #1
       -> BookingStore #1
       -> ConfirmationSender #1
       -> Clock #1

Request A:
    ConfirmationCommand A -> BookingService #1.confirm(A)

Request B:
    ConfirmationCommand B -> BookingService #1.confirm(B)
```

This is the design in the Java example. It fits well when the service holds no request state and shared dependencies are designed for concurrency requirements.

### Case B — Separate service per request

`BookingService` can be created per request when frameworks or designs call for it. Yet if the service **holds no request state**, creating a new instance every time offers little intrinsic benefit. Moreover, request-scoped services may still share databases, caches, or clients; thus they **do not automatically guarantee** every operation is safe.

### Case C — Supplying request data to a singleton via provider/proxy

Some frameworks support scoped proxies so singletons can look up objects for the active request. That mechanism helps when integration genuinely requires contextual scoping. However:

- A long-lived proxy reference **does not turn request data into stable configuration**.
- Calls outside a request scope can fail because no context exists.
- Thread hops or background execution do not necessarily carry scope/`ThreadLocal`.
- An object retaining a stale reference to a request target after the request ends still suffers lifecycle bugs.

For required use-case inputs like `bookingId`, passing them explicitly via command/method is generally clearer and easier to test than hiding them behind scoped lookups.

## 11. Asynchronous work: capture the task's own command

A bug after partial refactoring is pushing work to the background while letting the task read a service field:

```java
// Counterexample: currentCommand is a mutable field on a shared service.
executor.submit(() -> process(currentCommand));
```

The task may run **after another request has updated that field**. From the outside it looks like request A was processed, while inside it reads command B.

Instead, construct a dedicated command value and capture it:

```java
// Illustrative inside a method that already has executor and service:
ConfirmationCommand command = new ConfirmationCommand(
        bookingId, recipient, requestId);

java.util.concurrent.CompletableFuture<Boolean> future =
        java.util.concurrent.CompletableFuture.supplyAsync(
                () -> service.confirm(command), executor);
```

`ConfirmationCommand` in this lesson has final immutable fields, so the task holds the data for that specific call. This is only a **usage illustration** of the existing types; outside `Main` use `Main.ConfirmationCommand` for nested types. `executor` must be provided and managed by an owner at bootstrap/lifecycle; the example does not mean creating a new executor per request.

### What DI does not handle for async execution

- It does not automatically propagate `ThreadLocal`, transaction context, security context, or request scope across threads.
- It does not extend file/socket/session validity simply because a task retains a reference.
- It does not decide timeouts, cancellation, retries, or how background errors return to callers.
- It does not guarantee at-most-once delivery if a task fails and is retried.

If a task runs after a request finishes, pass **minimal, already-authorized data appropriate for background work** and design a separate lifecycle. Do not enqueue an entire request object, a closing connection/transaction, or unnecessary sensitive data simply because it is convenient to capture.

### Request data is not authorization

Putting `tenantId` or `userId` in a command does not replace **authentication and authorization checks**. In multi-tenant systems, stores also need boundary-enforcing contracts and access checks. Never assume that because a command is immutable its data is trustworthy or cannot cross tenant boundaries.

## 12. When adapter selection depends on per-call data

Suppose request A sends email and request B sends SMS. `ConfirmationSender` may not be a single fixed implementation if request data picks the channel.

There are two ways to assign roles:

1. **Environment-fixed strategy:** the composition root injects one `ConfirmationSender` suited for the deployment; the method still receives each request's recipient and content.
2. **Per-request varying strategy:** the composition root injects a **selector/factory** with a clear contract; the method receives `channel` in the command and selects a strategy during handling.

Do not regress to:

```java
final class BookingService {
    private String currentChannel; // Wrong on a shared service.
    private String currentRecipient;
    // ...
}
```

Instead, include `channel` in the command data and provide a stable selector via constructor:

```java
// Standalone design pattern, not part of Main.java in section 6.
interface SenderSelector {
    ConfirmationSender forChannel(Channel channel);
}

final class MultiChannelBookingService {
    private final SenderSelector senderSelector;

    MultiChannelBookingService(SenderSelector senderSelector) {
        this.senderSelector =
                java.util.Objects.requireNonNull(senderSelector);
    }

    void send(ConfirmationCommand command, Channel channel) {
        ConfirmationSender sender = senderSelector.forChannel(channel);
        // Build message from command and send via sender.
    }
}
```

`Channel` here is a hypothetical application-defined enum. With multiple channels, consider folding `channel` into the command if it is an inherent part of the request. Never create a global service locator `Object get(String)` letting any class grab arbitrary dependencies.

The injected selector is a **long-lived collaborator**; `channel` and `recipient` are **per-call data**. Both remain explicit in the public API and testable in plain Java.

## 13. Common mistakes during refactoring

| Approach | Why is it wrong? | Improvement |
| --- | --- | --- |
| Moving repository to constructor while keeping `currentBookingId` in a field. | Uses DI yet still shares request state. | Pass booking ID via method/command. |
| Making `BookingService` accept `bookingId` in constructor and using it as a singleton. | Holds one call's data for the object's entire lifetime. | Constructor provides stable collaborators; methods accept varying data. |
| Creating a new service per request just to vary recipient. | Mixes service lifecycle with request data and adds unnecessary wiring cost. | Use explicit commands, unless a request-scoped service has a real reason. |
| Putting every parameter in the constructor because "constructor injection is good." | Confuses dependencies with inputs. | Classify by role and when values become available. |
| Storing requests in `static`/global singletons. | Concurrent requests read/overwrite each other's data. | Never use global mutable state for request inputs. |
| Using `ThreadLocal` instead of parameters everywhere. | Async/thread pools can switch threads or retain stale contexts. | Pass commands explicitly; use scope propagation only where truly needed. |
| Marking individual request fields `volatile`. | Does not create atomic consistency across multiple fields. | Do not store different calls' data on a shared object. |
| Stateless service yet store uses unsynchronized `HashMap`. | Request boundary is right, yet dependencies can still race. | Audit the entire object graph; choose proper adapters/scopes. |
| Command contains `HttpClient` or `DataSource`. | Puts dependencies/lifecycles inside single-call data. | Provide collaborators via constructor/factory; keep only needed data in commands. |
| Request ID placed in startup configuration. | All requests share one ID, losing correlation. | Generate/accept request ID at each request boundary per policy. |
| Changing business rules, DI, and retry logic all at once. | Hard to tell if errors came from refactoring or policy changes. | Change step by step, keeping characterization/contract tests. |
| Assuming sequential unit tests prove thread safety. | Races may appear only under concurrency. | Test multiple concurrent calls and verify implementation guarantees. |
| Accidentally using `Clock.fixed` in production. | Every event gets the same timestamp, breaking operations. | Production composition root provides a real clock; tests use fixed clock. |
| Assuming request commands validate permissions themselves. | Input data can still be untrusted. | Validate and authorize at appropriate application boundaries. |
| Assuming DI solves save-succeeded-then-notify-failed. | Two side effects may not be atomic. | Design separate outbox/transaction/retry/idempotency mechanisms. |

## 14. Checklist for reviewing a service after refactoring

When inspecting a class migrated to DI, verify you can answer:

1. **Which dependencies are required for the service's lifetime?** Do they appear in the constructor?
2. **Which fields hold single-request values?** Are there `current...`, `last...`, or personal data caches?
3. **Does each call receive all its inputs?** Must callers invoke setters or reset state before calling?
4. **Which values belong in an immutable command?** Are invariants or input constraints validated upon creation?
5. **Are point-in-time values confused with time sources?** `Instant` belongs to a call; `Clock` can be an injected collaborator.
6. **Does the composition root select implementations?** Does the service still `new` JDBC/HTTP clients or read global config to pick adapters?
7. **Can the same service handle two different requests?** Is the outcome determined solely by the command and valid dependency state?
8. **Can you pass fake dependencies and run plain Java tests?** Do tests have to boot a container just to swap a request ID?
9. **If multiple threads invoke concurrently, is the object graph safe?** Not just the service, but also repositories, notifiers, and caches.
10. **If async is used, is the command captured properly and do resources remain valid?**
11. **Are tenants, permissions, and sensitive data handled appropriately?**
12. **Are there multi-step side effects needing transactions/outbox/retries?** DI refactoring alone does not mask that issue.

## 15. Exercises and self-check hints

### Exercise 1 — Classifying data and dependencies

A `PaymentService` uses `PaymentGateway`, `Clock`, `orderId`, `paymentAmount`, `requestId`, and an unchanging `PaymentPolicy` across its lifetime. Decide which values belong in the constructor and which in `PaymentCommand`. Why doesn't an object of type `PaymentCommand` automatically become a dependency just because it is a class?

### Exercise 2 — Fixing dangerous call ordering

Legacy code calls `setRequest(String bookingId, String email)` followed by `process()` on a singleton. Redesign it as `process(ConfirmationCommand command)` and trace how data flows from the controller to the service, repository, and notification adapter.

### Exercise 3 — Spotting races

Two threads share a service with a `currentRecipient` field. Thread A assigns `a@example.com`, thread B assigns `b@example.com`, and then A sends. Does adding `volatile` guarantee A sends to `a@example.com`? Why is redesigning with local variables and separate commands better?

### Exercise 4 — Preserving contracts when swapping adapters

Replace `InMemoryBookingStore` with a `JdbcBookingStore` (no SQL needed here) and `ConsoleConfirmationSender` with a real email adapter. Which class changes if `BookingService`'s constructor accepts only `BookingStore` and `ConfirmationSender`? What about tests verifying the JDBC adapter's behavior?

### Exercise 5 — Testing non-mixing data

Using `BookingServiceTest` from section 7 as a template, add request C with ID `B-303`, a different recipient, and a different request ID. Verify the notification list for A/B/C matches each command's exact details and verify repeat confirmation emits no extra message.

### Exercise 6 — Async execution after a request ends

A request spawns a receipt-sending task that runs only after the HTTP request closes. Should the task retain the `HttpServletRequest`, transaction, or request session? Propose an immutable command holding only the validated values needed and specify where executor/lifetime management lives.

### Exercise 7 — Boundaries of DI

In `BookingService.confirm`, the store returns `true` yet `sender.send(...)` throws an error. Can we conclude confirmation completely failed? Did moving `recipient` into the command solve this failure mode? What extra design is needed for reliable notification delivery?

### Self-check hints

- **Exercise 1:** Stable `PaymentGateway`, `Clock`, and `PaymentPolicy` are collaborators; `orderId`, `paymentAmount`, and `requestId` are single-operation data fitting a command.
- **Exercise 2:** The controller creates/receives a command for the request and calls `service.process(command)`; the service passes specific data to collaborators via methods without storing "current request" in fields.
- **Exercise 3:** `volatile` provides visibility guarantees but does not stop B from overwriting A's value. Keeping inputs in separate commands and local variables eliminates this class of data mixing.
- **Exercise 4:** Change implementations and wiring in the composition root/configuration, keeping the service API intact if contracts hold; new adapters need dedicated contract/integration tests.
- **Exercise 5:** Three notifications match their exact booking/recipient/requestId tuples; repeating confirmation for an ID emits no fourth notification under the example contract.
- **Exercise 6:** Never drag expired request-scoped resources along; capture only needed immutable data, enforce permissions at the proper boundary, and manage executors in a lifecycle owner.
- **Exercise 7:** The store may already have mutated despite the send failure; DI and commands do not turn two side effects into a transaction. Outbox, retry/idempotency, error handling, and operational observability are needed.

**Key takeaway:** refactoring to DI does not stop at moving `new` calls to the composition root. Good design also separates **collaborators living alongside the service** from **data of a single invocation**, expressing that clearly via constructors and method/command APIs. This organization reduces hidden state, simplifies plain Java testing, prevents data mixing under concurrency or async work, and sets a clear foundation for later using a DI container to manage graphs, scopes, and lifecycles.

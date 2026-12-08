# Choosing Change Boundaries and Adding Tests to Protect Existing Behavior

In the **Refactoring to DI** chapter of the **Dependency Injection** module, the goal is not to replace every `new` call with a DI container as fast as possible. The goal is to **separate using dependencies from creating and wiring them**, while the system continues to honor the contracts that users and other components rely on.

A successful refactoring may alter constructors, class structures, adapter implementations, and where the **composition root** lives without **accidentally changing observable behavior**. Therefore, before introducing **Dependency Injection (DI)** and **Inversion of Control (IoC)** into legacy code, we need to do two things: **choose a change boundary that is small enough to control** and **add tests describing existing behavior**.

The focus of this lesson is using **plain Java** to demonstrate protecting behavior with characterization tests, then gradually moving to constructor injection. A DI container is merely an extension to automate wiring; it is not a prerequisite for starting to refactor.

After this lesson, you will be able to:

- Identify hardcoded dependencies in code and choose useful **seams/boundaries** to replace them.
- Distinguish **characterization tests** protecting existing behavior from tests verifying a **desired specification**.
- Identify aspects to preserve: outputs, exceptions, side effects, meaningful operation ordering, state, and resource ownership.
- Refactor step by step from `new ConcreteDependency()` inside consumers to **constructor injection** and a **composition root**.
- Write tests using fakes/stubs/recording doubles and verify against old results without spinning up a DI container.
- Spot changes that shift scope, lifecycle, transactions, or compatibility contracts and decide when integration tests are needed.

## 1. What does "preserving behavior" mean during refactoring?

In practical terms, **refactoring** changes **internal structure** to make code easier to maintain, extend, or test, while preserving the external behaviors chosen as the contract of that change.

For example, a legacy service might:

1. Accept a booking ID and number of rental days.
2. Reject blank IDs or day counts outside the supported range.
3. Calculate the amount according to current rules.
4. **Save** the booking before **sending confirmation**.
5. Return booking details or propagate an error to the caller when a step fails.

When migrating to DI, we are free to change how the repository and notification sender are created, but accidentally swapping send-and-save order, altering error messages, or changing the calculated amount means it is **no longer just a structural refactoring**.

Things you may need to protect:

| Behavior category | Practical observation | Risk when introducing DI |
| --- | --- | --- |
| **Return values** | Booking ID, amount, status | Changing pricing rules or default configuration |
| **Validation** | Which inputs are rejected, exception/status code types | Reordering checks, altering the returned error |
| **Side effects** | Saved records, emitted events, sent notifications | Missing calls or duplicate calls when wiring new adapters |
| **Semantic ordering** | Save first, send confirmation second | Sending success notification even when save failed |
| **Error handling** | Which errors propagate, retry counts, what was written before failing | Swallowing exceptions or retrying a non-idempotent side-effecting call |
| **Configuration** | Endpoints, timeouts, default policies | DI root picking the wrong implementation or value |
| **Scope and state** | Dedicated vs. shared instances across requests/jobs | Sharing mutable state causing concurrency bugs |
| **Resource lifecycle** | Who opens and closes pools/clients and when | Closing too early, double-closing, or leaking resources |

Not every implementation detail is a contract to lock down. Private method names, call counts of pure internal helpers, or how classes are split should normally **not** become assertions if consumers do not depend on them.

### "Existing behavior" does not mean "guaranteed correct behavior"

**Characterization tests** document *what the system currently does*, imperfections included. They are especially useful when requirements documentation is incomplete. However, if you uncover an old bug, do not blindly preserve that bug forever:

- Document the current state and assess its impact on callers.
- Separate the **behavior-preserving refactoring step** from the **bug fix/business rule change step**.
- When fixing the bug, add tests for the **newly approved behavior** and update expectations intentionally.

Doing both changes in one large commit makes regressions very hard to pinpoint.

## 2. Choosing a change boundary: where to start?

A legacy system often mixes multiple kinds of responsibilities:

```text
HTTP handler / CLI command
    -> OrderService
        -> new JdbcOrderRepository(...)
        -> new MailClient(...)
        -> System.getenv(...)
        -> LocalDateTime.now()
        -> business validation
```

There is no need to turn the entire chain into a multi-layered architecture on the first pass. Instead, look for a **seam**: a place where you can swap an implementation or how a dependency is created while **barely touching the business algorithm**.

A suitable boundary is often **the point where a consumer creates an I/O-inducing or environment-dependent collaborator**:

```java
// Before:
final class BookingService {
    private final JdbcBookingStore store = new JdbcBookingStore();
}

// After: same persistence need, but implementation chosen by caller.
final class BookingService {
    private final BookingStore store;

    BookingService(BookingStore store) {
        this.store = java.util.Objects.requireNonNull(store);
    }
}
```

At this step, we only move **the responsibility of choosing and creating the adapter** outward. Business rules remain in `BookingService` and can continue calling `store.save(...)` as before.

### Criteria for selecting a seam

| Criterion | Question to ask | Significance |
| --- | --- | --- |
| **Observable?** | Is there an API, response, business log, or stored state to compare before and after? | Provides evidence against regressions |
| **Small change scope?** | Can you modify just one consumer and one bootstrap area? | Easy to review, easy to rollback |
| **Clear contract?** | What behavior does the consumer need, rather than which SDK class name? | Enables a consumer-owned port |
| **Low testing cost?** | Can a fake replace the database, email, or clock? | Fast and stable unit tests |
| **Clear ownership?** | Who creates/closes pools, clients, and executors? | Avoids silently shifting lifecycles |
| **No cycles?** | Do port and adapter depend back on each other? | Easy-to-wire object graph |
| **Incremental rollout?** | Can parts be deployed and verified incrementally? | Limits risk |

**Not every `new` needs to be injected.** Creating a `Money`, `BookingId`, or plain data object that holds no resources and is not a replaceable collaborator is normal business behavior. Extracting interfaces for every tiny class bloats code without improving testability.

## 3. Starting with characterization tests at observable surfaces

When a legacy consumer still creates its own dependencies, injecting fakes may not yet be easy. Do not **skip testing before making changes** because of that. Test through whatever surface currently exists, such as:

- Public APIs of the service/CLI/web handler.
- Return values and exceptions.
- Rows written to a test database or an existing in-memory repository.
- Messages pushed to a test queue/sandbox or events recorded by the system.
- Side effects observable through existing public interfaces.

If only real integration reveals behavior, you may need **a few integration tests** before extracting interfaces. Once seams exist, add fast unit tests with fakes to cover more branches.

### Selecting a minimal test matrix

For a booking confirmation flow, a useful matrix is:

| Case | Input / condition | Currently observed outcome | Side effects to protect |
| --- | --- | --- | --- |
| Valid | ID `B-01`, 2 days | Receipt with accurate price | Save once, then send confirmation |
| Blank ID | `" "` | Validation error matching contract type/message | No write, no send |
| Below min days | `0` | Rejected | No write, no send |
| Above max days | `31` if current limit is 30 | Rejected | No write, no send |
| Save failure | Repository throws error | Storage error reported per policy | Must not send success confirmation |
| Notify failure | Sender fails after save | Current behavior documented | Clarify whether saved, whether retry duplicates |

Include **boundary failure tests** because altering wiring easily alters dependency call order. For example, sending an email before writing to the DB could leave a user with a confirmation for a nonexistent booking.

### Do not build an "algorithm duplicate" in tests

A good test relies on **observed outputs or events**, plus independently computed expected values. If a test calls the very pricing function under refactoring to compute its **expected value**, the test may miss the exact same bug on both sides.

**Golden master / snapshot** testing can compare large outputs, provided non-deterministic fields such as timestamps, random IDs, or meaningless ordering are filtered out. Blindly snapshotting entire JSON/log dumps creates brittle tests that fail on non-contract details.

## 4. A small refactoring workflow with clear stopping points

Suppose a legacy service uses concrete repository and sender implementations. Instead of a "big-bang DI surgery":

```mermaid
flowchart TD
    A["Identify observable behavior"]
    B["Write characterization tests before changes"]
    C["Pick one seam: save / send boundary"]
    D["Extract port and inject via constructor"]
    E["Move adapter instantiation to composition root"]
    F["Re-run tests and compare"]
    G{"Behavior still equivalent?"}
    H["Review, roll out small change, and observe"]
    I["Roll back or fix regression before expanding"]
    A --> B --> C --> D --> E --> F --> G
    G -->|Yes| H
    G -->|No| I --> F
```

Step-by-step details:

1. **Freeze the external boundary** of one slice: keep the `book(...)` signature, return type, and behaviors selected as the contract.
2. **Capture baseline tests** at the lowest level the legacy code allows. Prioritize happy paths, validation, and critical side effects.
3. **Extract a consumer-owned port**, such as `BookingStore` and `ConfirmationSender`; do not leak full JDBC/SMTP APIs into the port if business logic does not need them.
4. **Keep the existing implementation** underneath the new adapter or have the old implementation implement the port. Avoid rewriting SQL queries, mail protocols, and pricing algorithms at the same time.
5. **Move creation to the composition root**, passing dependencies via constructor. During transition, you may keep a temporary compatibility adapter/overload at the boundary if many callers cannot update immediately, with a plan to remove it.
6. **Re-run the same tests** and add direct unit tests for the SUT using fakes. Whenever differences appear, classify them as regressions or intentional business changes.
7. **Move to the next seam** once the current class is stable; do not introduce a global service locator as a shortcut for dozens of classes at once.

To keep rollbacks simple, each step should be a small change that builds and deploys independently. If public APIs must change, separate the caller-compatibility step from the internal structural refactoring.

## 5. Java 17 example: comparing legacy and DI-enabled services

This example models a vehicle booking service. The **legacy** version instantiates its own repository and sender; the **refactored** version accepts two ports via its constructor. Both share the same pricing rule: `150_000` minor units per day, valid days `1..30`, **save before sending confirmation**.

To make side effects visible without a real database or SMTP server, the legacy adapters write to an `AuditTrail`, and the service exposes `auditTrail()` representing an **existing observable interface**. In real systems, observation might come from database tables, test queues, responses, or lookup APIs. **Do not add getters to production code solely to expose private fields** if behavior can be verified through another public boundary.

Save the complete code to `RefactoringBoundaryDemo.java` (Java 17 or later):

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public class RefactoringBoundaryDemo {
    record BookingReceipt(
            String bookingId, int days, long totalCents) { }

    interface BookingStore {
        void save(BookingReceipt receipt);
    }

    interface ConfirmationSender {
        void confirmed(String bookingId);
    }

    // Helper for observing side effects in this sequential demo.
    static final class AuditTrail {
        private final List<String> events = new ArrayList<>();

        void record(String event) {
            events.add(event);
        }

        List<String> snapshot() {
            return List.copyOf(events);
        }
    }

    static final class InMemoryBookingStore implements BookingStore {
        private final AuditTrail audit;

        InMemoryBookingStore(AuditTrail audit) {
            this.audit = Objects.requireNonNull(audit);
        }

        @Override
        public void save(BookingReceipt receipt) {
            audit.record("save:" + receipt.bookingId());
        }
    }

    static final class RecordingSender implements ConfirmationSender {
        private final AuditTrail audit;

        RecordingSender(AuditTrail audit) {
            this.audit = Objects.requireNonNull(audit);
        }

        @Override
        public void confirmed(String bookingId) {
            audit.record("notify:" + bookingId);
        }
    }

    // BEFORE: consumer chooses and instantiates collaborators itself.
    static final class LegacyBookingService {
        private final AuditTrail audit = new AuditTrail();
        private final BookingStore store = new InMemoryBookingStore(audit);
        private final ConfirmationSender sender = new RecordingSender(audit);

        BookingReceipt book(String bookingId, int days) {
            if (bookingId == null || bookingId.isBlank()) {
                throw new IllegalArgumentException("booking id required");
            }
            if (days < 1 || days > 30) {
                throw new IllegalArgumentException("days must be 1..30");
            }

            BookingReceipt receipt = new BookingReceipt(
                    bookingId, days, 150_000L * days);
            store.save(receipt);
            sender.confirmed(bookingId);
            return receipt;
        }

        List<String> auditTrail() {
            return audit.snapshot();
        }
    }

    // AFTER: consumer only holds and uses injected ports.
    static final class BookingService {
        private final BookingStore store;
        private final ConfirmationSender sender;

        BookingService(BookingStore store, ConfirmationSender sender) {
            this.store = Objects.requireNonNull(store, "store");
            this.sender = Objects.requireNonNull(sender, "sender");
        }

        // Preserves signature, rules, and side-effect ordering.
        BookingReceipt book(String bookingId, int days) {
            if (bookingId == null || bookingId.isBlank()) {
                throw new IllegalArgumentException("booking id required");
            }
            if (days < 1 || days > 30) {
                throw new IllegalArgumentException("days must be 1..30");
            }

            BookingReceipt receipt = new BookingReceipt(
                    bookingId, days, 150_000L * days);
            store.save(receipt);
            sender.confirmed(bookingId);
            return receipt;
        }
    }

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    static void expectInvalid(Runnable action, String message) {
        try {
            action.run();
        } catch (IllegalArgumentException expected) {
            check(message.equals(expected.getMessage()),
                    "Wrong validation message");
            return;
        }
        throw new AssertionError("Expected validation rejection");
    }

    // 1. Characterization test: locks observed legacy behavior.
    static void testLegacyBaseline() {
        LegacyBookingService legacy = new LegacyBookingService();
        BookingReceipt result = legacy.book("B-01", 2);

        check(result.equals(
                new BookingReceipt("B-01", 2, 300_000L)),
                "Legacy price/result changed");
        check(legacy.auditTrail().equals(
                List.of("save:B-01", "notify:B-01")),
                "Legacy side effects or order changed");
    }

    // 2. Compare both result and event sequence before vs. after.
    static void testRefactoredParity() {
        LegacyBookingService legacy = new LegacyBookingService();

        AuditTrail audit = new AuditTrail();
        BookingService refactored = new BookingService(
                new InMemoryBookingStore(audit),
                new RecordingSender(audit));

        BookingReceipt before = legacy.book("B-02", 3);
        BookingReceipt after = refactored.book("B-02", 3);

        check(after.equals(before), "Return value differs");
        check(after.totalCents() == 450_000L, "Unexpected price");
        check(audit.snapshot().equals(legacy.auditTrail()),
                "Side effects differ from baseline");
    }

    // 3. Preserve error types, messages, and zero I/O on failure.
    static void testValidationParity() {
        LegacyBookingService legacy = new LegacyBookingService();
        AuditTrail audit = new AuditTrail();
        BookingService refactored = new BookingService(
                new InMemoryBookingStore(audit),
                new RecordingSender(audit));

        expectInvalid(
                () -> legacy.book(" ", 2), "booking id required");
        expectInvalid(
                () -> refactored.book(" ", 2), "booking id required");
        expectInvalid(
                () -> legacy.book("B-03", 0), "days must be 1..30");
        expectInvalid(
                () -> refactored.book("B-03", 0), "days must be 1..30");
        expectInvalid(
                () -> legacy.book("B-03", 31), "days must be 1..30");
        expectInvalid(
                () -> refactored.book("B-03", 31), "days must be 1..30");

        check(legacy.auditTrail().isEmpty()
                        && audit.snapshot().isEmpty(),
                "Invalid input must not produce side effects");
    }

    // 4. New test: simulate save failure, verify no confirmation sent.
    static void testFailedSaveDoesNotNotify() {
        List<String> calls = new ArrayList<>();
        BookingStore failingStore = receipt -> {
            calls.add("save");
            throw new IllegalStateException("storage unavailable");
        };
        ConfirmationSender sender = id -> calls.add("notify");
        BookingService refactored =
                new BookingService(failingStore, sender);

        boolean failed = false;
        try {
            refactored.book("B-04", 1);
        } catch (IllegalStateException expected) {
            failed = "storage unavailable".equals(expected.getMessage());
        }

        check(failed, "Expected storage failure");
        check(calls.equals(List.of("save")),
                "Notification must not run if save failed");
    }

    // 5. Two composition roots do not accidentally share mutable state.
    static void testIsolatedGraphs() {
        AuditTrail leftAudit = new AuditTrail();
        AuditTrail rightAudit = new AuditTrail();
        BookingService left = new BookingService(
                new InMemoryBookingStore(leftAudit),
                new RecordingSender(leftAudit));
        BookingService right = new BookingService(
                new InMemoryBookingStore(rightAudit),
                new RecordingSender(rightAudit));

        left.book("LEFT", 1);
        right.book("RIGHT", 1);

        check(leftAudit.snapshot().equals(
                List.of("save:LEFT", "notify:LEFT")),
                "Left graph contains wrong events");
        check(rightAudit.snapshot().equals(
                List.of("save:RIGHT", "notify:RIGHT")),
                "Right graph contains wrong events");
    }

    public static void main(String[] args) {
        testLegacyBaseline();
        testRefactoredParity();
        testValidationParity();
        testFailedSaveDoesNotNotify();
        testIsolatedGraphs();
        System.out.println("PASS: 5 refactoring safety tests");
    }
}
```

Compile and run:

```bash
javac RefactoringBoundaryDemo.java
java RefactoringBoundaryDemo
```

Expected output:

```text
PASS: 5 refactoring safety tests
```

### Reading the results against refactoring goals

**Test 1 — Baseline:** Checks not only the calculated price, but also locks the **order** of `save` before `notify`. This observes behavior through the existing simulated interface. The test uses an expected value of `300_000` independent of the pricing code, preventing both old and new versions from sharing the same bug while still comparing equal.

**Test 2 — Parity:** Identical inputs must yield the same `BookingReceipt` and the same event sequence. The two services differ in how dependencies are created, while core logic remains unchanged.

**Test 3 — Validation:** Invalid inputs are rejected the same way without producing stored data or notifications. Exception messages are asserted here assuming callers currently depend on them; if the contract only specifies the error type, avoid locking exact message text to keep tests less brittle.

**Test 4 — Infrastructure failure:** Once constructor injection is in place, it is easy to supply a deliberately failing `BookingStore`. This test protects the invariant **do not send confirmation after a failed save**. It **does not replace** integration tests for the real JDBC adapter.

**Test 5 — Graph isolation:** Two independent combinations of fake/store/sender do not share mutable lists. This is critical when refactoring risks accidentally turning a dependency into a singleton or static global.

The example intentionally **does not** change pricing strategies, add database updates, or open network connections. `ArrayList` and `AuditTrail` are only suitable for sequential tests; production with concurrent requests requires separate thread-safety and transaction decisions. The goal is to observe a **test-protected structural refactoring**, not a complete booking system.

## 6. Extracting ports at the right boundary instead of copying infrastructure APIs

When choosing a seam, let **the consumer state what it needs**, rather than letting the old implementation force technical details onto the consumer.

Good example:

```java
interface BookingStore {
    void save(BookingReceipt receipt);
}
```

A JDBC adapter can implement `save` with SQL, while a fake in unit tests appends receipts to a list. If instead you write:

```java
// Anti-pattern: port API exposes JDBC and Connection ownership.
interface BookingStore {
    java.sql.ResultSet execute(
            java.sql.Connection connection, String sql)
            throws java.sql.SQLException;
}
```

then even though `BookingStore` is an interface, business code still knows storage structure and JDBC-level transactions. That makes swapping adapters and building fakes much harder.

### Avoid rushing into overly broad interfaces

If a service only needs `save`, do not inject an interface managing bookings, authorization, payments, email, reporting, and backups. A good boundary is usually **behavior tied to the consumer's need**, narrow enough for reliable fakes and clear about business guarantees.

However, splitting too finely also carries a cost. An operation requiring atomicity across multiple steps may demand a **higher-level contract** such as `BookingCommitter.tryReserveAndSave(...)`, rather than splitting and assuming check-then-save forms one transaction.

## 7. Moving dependency creation to the composition root without changing scope

**Before refactoring**, `LegacyBookingService` instantiated its own store and sender. **After refactoring**, an external place creates the implementations:

```java
// Composition root in plain Java:
AuditTrail audit = new AuditTrail();
BookingStore store = new InMemoryBookingStore(audit);
ConfirmationSender sender = new RecordingSender(audit);
BookingService service = new BookingService(store, sender);

BookingReceipt result = service.book("B-05", 2);
```

This is a structural example that fits inside `RefactoringBoundaryDemo`, where the nested types are already declared. In a real program, the root can instantiate `JdbcBookingStore` and `EmailConfirmationSender` instead of in-memory adapters; `BookingService` logic remains unchanged.

Moving creation to the root **does not automatically preserve the same lifecycle**. Consider:

| Before refactoring | After refactoring: must preserve or decide explicitly |
| --- | --- |
| Each `LegacyBookingService` has its own store/sender | Will the root create separate dependencies per service or share a singleton? |
| Each method call has a short-lived resource | Root must not inject a short-lived resource into a singleton and hold it indefinitely |
| Adapter closes a JDBC connection after one operation | Must preserve transaction boundaries and `try-with-resources` |
| HTTP client/pool created once | If the root owns the client/pool, the root is responsible for shutdown when requests/jobs finish |
| Logger, Clock, random source access the environment directly | Can be injected for testability, while preserving production default semantics |

**Scope mismatch warning:** a singleton service holding a `Connection` or request context created for the first request may pass single-threaded tests yet fail in a web app. If a connection is needed per transaction, inject a long-lived repository/factory and borrow a connection at the operation boundary. When sharing a component, evaluate mutable state and thread safety across all underlying dependencies.

## 8. Hard-to-refactor spots: statics, large constructors, and deep infrastructure

In legacy code, seams are not always `new` fields. You may encounter:

**Static calls accessing the environment**

```java
// Before:
Instant createdAt = Instant.now();

// After: same production behavior, controllable time in tests.
Instant createdAt = Instant.now(clock);
```

The composition root injects `Clock.systemUTC()`, while tests inject `Clock.fixed(...)`. Preserve timezone semantics and capture timing; do not simultaneously alter business date/time rules.

**SDK or network calls directly inside use cases**

Define a port in the application's terminology, write an adapter wrapping the SDK, and configure the client at the root. Preserve observed data mapping and error handling before considering retry/timeout changes. For external providers, add contract tests verifying the adapter does not misinterpret real responses.

**Constructors with too many parameters**

Do not immediately hide all dependencies inside a `ServiceRegistry` or "god context" just to shorten the constructor. A parameter-heavy constructor may signal that the class carries too many responsibilities. Identify cohesive groups of behavior, extract smaller services when truly needed, and proceed in test-protected steps.

**Legacy objects hard to instantiate in unit tests**

If production code only boots through a web server or batch job, test at the **existing entry point** first, then introduce seams gradually. Avoid demanding that the legacy system instantly morph into an ideal design before any safety net exists.

## 9. Testing scope: what belongs in unit vs. integration tests?

After introducing DI, unit tests typically become clearer and faster. That does not mean a fake proves the real adapter works properly.

| Question | Appropriate test type | Example |
| --- | --- | --- |
| Did pricing rules and validation change? | Unit/characterization test | `book("B-01", 2)` returns expected receipt |
| Must save happen before notification? | Unit test with recording doubles | `["save:B-01", "notify:B-01"]` |
| If the repository throws, is a confirmation wrongly sent? | Unit test with failing fake | Only `save` call observed |
| Does the JDBC adapter bind parameters and match the schema? | Integration/contract test | Test DB, rollback, and constraints |
| Does the DI root select the right implementation and config? | Composition/integration test | Resolve service in bootstrap or container |
| Do pool and executor lifecycles shut down cleanly? | Lifecycle integration test | Drain in-flight tasks, then close |
| Do caller HTTP responses/status codes remain intact? | API characterization/integration test | Before–after response for identical input |
| Does the system deliver events/emails once per contract? | Appropriate integration or end-to-end test | Queue/sandbox and idempotency keys |

Tests inside `RefactoringBoundaryDemo` alone do not prove the production system is unchanged because the example has no real DB/email integration. In real projects, the baseline must **cover the actual boundaries serving users** and retain essential integration tests.

### Which tests to write first vs. later?

1. **Before seams:** tests at observable surfaces of the legacy system, even if integration-based.
2. **As soon as ports exist:** consumer unit tests with fakes/spies for key branches.
3. **When swapping implementations:** contract tests on real adapters ensuring the new port preserves semantics.
4. **When moving wiring to root/container:** integration tests for configuration, scope, and lifecycle.
5. **After deployment:** monitor error counts, latency, written records, and emitted events against operational baselines.

This does not mean starting every refactoring with ultra-slow end-to-end tests. Based on cost, choose a **minimal trustworthy test suite** and expand isolation as seams emerge.

## 10. Be careful when "preserving behavior" involves transactions

The sequence of two calls:

```java
store.save(receipt);
sender.confirmed(receipt.bookingId());
```

does not by itself guarantee **atomicity**. If saving succeeds but notification fails, the booking may already exist. Retrying the whole call risks duplicate saves or duplicate sends.

A DI refactoring can preserve call order yet alter transactions if it moves a `Connection` or transaction manager to a different scope. Clarify before editing:

- Where does the unit of work begin and end?
- Who commits or rolls back?
- Is the sender synchronous or enqueueing a message?
- If the operation can be retried, is there an idempotency key?
- Is there an atomic boundary in the DB or broker?

If the current system already suffers from "saved then failed to send", **document that characteristic** first. Introducing an outbox or changing transactional protocols is a **significant behavioral and architectural change** that should be done and tested as a separate step once the DI structure is stable.

## 11. Incremental refactoring when multiple callers use the old class

In a large project, `BookingService` may be called from web controllers, CLI commands, and background workers. Changing its constructor immediately could force dozens of instantiation sites to change at once.

A controlled migration plan:

1. **Scope callers:** list instantiation sites, current configuration, and current scopes—only inspect those relevant to the chosen slice.
2. **Extract the port-accepting constructor** and update one composition root first.
3. **Migrate remaining callers to the root/factory** incrementally so they share the new contract.
4. **Keep a compatibility path at the boundary** during transition if required, backed by parity tests.
5. **Remove the legacy creation path** once no callers remain and tests provide full protection.

During transition, avoid giving every use case a "default constructor" that secretly reaches into a global container. That pattern preserves hidden coupling and forces unit tests to configure global state.

**You do not need to jump straight to Spring/CDI to finish this step.** A plain Java composition root calling `new Adapter(...)` and `new Service(port)` is sufficient to practice DI properly; adopt a container when the number of bindings, scopes, or framework integrations makes manual wiring hard to maintain.

## 12. Review and acceptance checklist for refactoring

Before considering a refactoring slice complete, verify:

| Area | Decision question |
| --- | --- |
| **Boundary** | Are the consumer, port, adapter, and composition root under change clearly identified? |
| **Baseline tests** | Were outputs, validation, side effects, and key failures tested before editing? |
| **Behavior** | Do you have independent expected values and before–after comparisons rather than two versions calling a shared helper? |
| **Dependencies** | Has the consumer stopped instantiating I/O collaborators and calling global service locators? |
| **Compatibility** | Are public signatures, exceptions/statuses, and default policies still compatible? |
| **Scope** | Was a per-request instance accidentally turned into a singleton or vice versa? |
| **Ownership** | Who closes pools/clients/connections, and is shutdown order still valid? |
| **Concurrency** | Was thread safety evaluated when sharing instances across requests/jobs? |
| **Integration** | Do real adapters and root/container configuration have corresponding tests? |
| **Rollout** | Can you roll back, monitor metrics, and distinguish refactoring bugs from external outages? |

**"Code compiles" is not enough.** Broken wiring can still construct the right object types while selecting the wrong adapter or scope. Conversely, green unit tests do not prove real infrastructure is wired correctly. Test types must complement one another along responsibility boundaries.

## 13. Common anti-patterns

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Refactoring the entire system in one giant commit | Impossible to tell which change caused a regression | Split into small seams with tests and checkpoints |
| Introducing DI while rewriting pricing algorithms | Parity tests cannot distinguish change types | Separate structural refactoring from business changes |
| Creating interfaces for every class using `new` | Hollow abstractions, harder-to-read code | Prioritize boundaries with I/O, environment, replaceable policies |
| Moving `new` out while consumer still calls `GlobalContainer.get` | Dependencies remain hidden, not truly constructor-injected | Inject concrete ports/factories from the root |
| Unit tests only asserting return values, ignoring side effects | Misses sending notifications before saving | Use recording fakes for meaningful interactions |
| Test assertions tied to every internal detail | Tests break on purely structural changes | Protect observable contracts rather than implementation |
| Using fakes to completely replace integration tests | Misses DB schema, credentials, HTTP mapping issues | Keep contract/integration tests at infrastructure boundaries |
| Turning a dedicated adapter into a singleton without checking mutable state | Concurrent access bugs or cross-request data leaks | Preserve or redesign scope and thread safety intentionally |
| Converting `SQLException` to another error without a policy | Callers receive incompatible failures | Document and test error contracts at the boundary |
| Closing an injected resource inside the service | Prematurely closes a shared dependency | Assign clear ownership and manage lifecycle at root/adapter |

## 14. Practice exercises

### Exercise 1 — Identifying the boundary before editing

Given a `PaymentService` that instantiates `new JdbcPaymentRepository()`, `new HttpBankClient()`, and reads `System.getenv`. Propose **one** seam to extract first. Specify the observable behaviors requiring tests before editing, three boundaries that can temporarily stay as-is, and why transactions and HTTP adapters should not be changed together.

### Exercise 2 — Creating independent baseline tests

Run `RefactoringBoundaryDemo.java`. In `testLegacyBaseline`, add cases for 1-day and 30-day rentals with expected values written directly from the observed contract. Add a validation check for `bookingId == null`. Do not compute expected values by calling the new version's `book` method.

### Exercise 3 — Breaking ordering to prove tests work

Temporarily modify `BookingService.book` to call `sender.confirmed` **before** `store.save`. Observe which tests fail. Restore the original order and explain why this test protects business behavior rather than private implementation details.

### Exercise 4 — Swapping adapters with fakes

Write a `BookingStore` storing `BookingReceipt` instances in a `List` and a `ConfirmationSender` recording IDs. Construct `BookingService` directly via constructor injection, verify it works without a database/SMTP, then make the fake store throw an error and verify the sender receives no calls.

### Exercise 5 — Scope and lifecycle

Suppose the real repository uses a JDBC connection pool in a multithreaded web application. Draw the post-refactoring graph marking the pool as application scope, connections as transaction scope, and request data as request scope. State who returns connections, who closes the pool, and the proper shutdown order.

### Exercise 6 — Classifying a discovered change

Suppose characterization tests reveal that when sending notifications fails, the booking is still saved. You want to use an outbox to ensure reprocessing. Split this into **two plans**: (a) structural refactoring to inject `BookingStore`/`ConfirmationSender`, (b) changing the workflow with an outbox and retry contract. Which test groups does each plan need?

## 15. Self-check questions

1. Why are characterization tests needed **before** extracting dependencies from legacy code?
2. How does a "seam" differ from creating an interface for every class?
3. When moving from `new JdbcStore()` to constructor injection, what must change in the consumer and composition root?
4. Why might comparing only return values miss regressions in side-effect ordering?
5. When fakes cannot yet be injected into legacy code, at which boundary can you test first?
6. Does DI automatically guarantee identical scope, thread safety, or transactions between two versions?
7. When should a difference be marked as a **regression** versus an **approved behavioral change**?
8. What evidence about infrastructure adapters and container configuration is missing from direct unit tests with fakes?

**Choosing small change boundaries and adding tests for existing behavior** reduces risk when refactoring to Dependency Injection. First observe and record the active contract; next choose a seam where business code creates dependencies; then extract ports, move creation to the composition root, and inject via constructors. Before–after tests demonstrate that structure improved **without inadvertently altering key behavior**. Once you master this workflow in plain Java, adopting a DI container is simply a change in how the object graph is registered and resolved—not an excuse to skip characterization, scope analysis, or integration testing.

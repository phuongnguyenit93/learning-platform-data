# Contract Testing to Verify Implementation Substitutability

## 1. The Problem: Sharing an Interface Doesn't Guarantee Substitutability

A key benefit of **Dependency Injection (DI)** is that a business class accepts a collaborator via a **contract** rather than instantiating a concrete implementation directly:

```java
BookingStore store = new InMemoryBookingStore();
BookingService service = new BookingService(store);
```

Later, at the **composition root**, we can swap `InMemoryBookingStore` for `JdbcBookingStore`, `FileBookingStore`, or a test stand-in. Yet having two classes both implement `BookingStore` only proves they have **compiler-compatible method signatures**. It does **not** prove their return values, state transitions, or error reporting behave the way the consumer expects.

For instance, given the same `confirm(String bookingId)` method:

- Adapter A returns `false` when the booking was already confirmed;
- Adapter B always returns `true` even when nothing changed;
- Adapter C silently creates a booking if the ID does not exist;
- Adapter D throws an exception on repeated confirmation calls.

If `BookingService` relies on `true` to send a notification **only when state actually changed**, only some of those implementations fit. Sharing an interface is not enough to make them **substitutable**.

**Contract testing** solves this by running **the same behavioral verification suite** against multiple implementations of a port/interface. This lesson belongs to the **Testing** chapter in the **DEPENDENCY_INJECTION** module, continuing the **Dependency Injection** and **Inversion of Control (IoC)** sequence: separating dependency usage from object construction/wiring, practicing constructor injection, composition roots, scope/lifecycle management, and plain Java testing before moving to a DI container.

> **Core idea:** One implementation can substitute for another at a consumer only if it upholds **the observable guarantees promised by the contract**, not merely because it shares a Java type.

## 2. What Does a “Contract” Include?

An interface expresses **structure**, whereas a contract for substitutability also requires **semantics**.

Suppose the application defines:

```java
interface BookingStore {
    void saveNew(String bookingId);
    boolean confirm(String bookingId);
    Optional<BookingStatus> find(String bookingId);
}
```

The signatures tell us only method names, parameters, and return types. To use it reliably, consumers also need to know:

| Contract Aspect | Example Requiring Clear Specification |
| --- | --- |
| **Preconditions** | `bookingId` must not be `null` or blank. |
| **Postconditions** | After `saveNew("B-1")` succeeds, `find("B-1")` returns status `NEW`. |
| **Return semantics** | `confirm(id)` returns `true` **only** when status transitions from `NEW` to `CONFIRMED`; repeated calls return `false`. |
| **Error semantics** | Saving a duplicate ID throws `IllegalStateException`; confirming a nonexistent ID throws `NoSuchElementException`. |
| **Invariants** | No duplicate records per key; reads never mutate state. |
| **Consistency and visibility** | In this single-threaded model, after a write returns successfully, subsequent reads from the same store see the new state. |
| **Data isolation** | Two independent tests need isolated data; never assume two real adapter instances automatically access separate databases. |
| **Non-functional requirements (if any)** | Thread safety, transactions, timeouts, or durability guarantees must be stated explicitly if truly part of the contract. |

Good contracts are **specific enough** for consumers to rely on and **technology-neutral enough** for adapters to use different mechanisms. Do not leak `ResultSet`, `SQLException`, SQL table names, HTTP endpoints, or vendor retry mechanics into a port when the consumer only cares about booking operations.

### Connection to the Liskov Substitution Principle (LSP)

In practical terms, the Liskov Substitution Principle means: when replacing an object with another conforming to the same abstraction, the correctness of code using that abstraction is preserved.

An implementation should not:

- **Strengthen preconditions** beyond the contract without a specified mechanism: e.g., the interface allows any non-blank ID, yet an adapter accepts only IDs starting with `VIP-`.
- **Weaken postconditions**: e.g., claiming confirmation succeeded while `find` still returns `NEW` when immediate read visibility is required.
- **Alter error semantics** in ways the consumer cannot anticipate: e.g., confirming a missing ID auto-creates a record instead of raising the specified error.
- **Break invariants** relied upon by consumers: e.g., repeated confirmation triggers two notifications because `confirm` returns `true` twice.

Contract testing **cannot prove LSP across every conceivable case**, yet it turns essential rules into repeatable executable checks that expose adapter drift.

## 3. How Do Contract Tests Differ from Other Test Types?

The term *contract test* is also used for **consumer-driven contract tests** across HTTP services. This lesson focuses on the **contract of a Java port and its injected implementations**. Both share the aim of verifiable agreements, though tools, scopes, and failure modes differ slightly.

| Test Type | Subject Verified | Primary Question |
| --- | --- | --- |
| **Consumer unit test** | `BookingService` + fake/stub | Does the service orchestrate properly given specific dependency outputs? |
| **Port contract test** | **Every implementation** of `BookingStore` | Do all adapters share the same input, state, output, and error semantics? |
| **Adapter integration test** | Adapter + real DB/file/API | Do SQL statements, mappings, connections, transactions, and real data work? |
| **Wiring/configuration test** | Composition root or DI container | Does the environment inject the intended implementation, scope, and config? |
| **End-to-end test** | Multiple layers together | Does a full business flow work in the assembled system? |
| **HTTP consumer-driven contract test** | Distributed API consumer and provider | Does the provider honor the interactions/API agreed upon with the consumer? |

If unit tests rely solely on mocks, we may have **programmed mocks with the behavior we wish for** rather than what the real adapter provides. A reusable contract suite run against the real adapter bridges that gap.

Conversely, a contract test running over a `HashMap` cannot prove `JdbcBookingStore` works against a real database. To gather evidence for the JDBC adapter, run that **same contract** on a suitable database fixture, supplemented by integration tests for JDBC-specific concerns.

## 4. Workflow for Designing a Reusable Contract Suite

Instead of writing separate test suites with diverging expectations for each implementation:

1. **Define a single port** that the use case depends on.
2. **Specify observable behavior** for valid inputs, invalid inputs, post-operation state, and errors.
3. **Write one scenario suite against the interface type**, never casting to concrete classes.
4. **Pass a factory/fixture per implementation** so each scenario gets isolated data.
5. **Run all scenarios against every implementation** pledged to that port.
6. **Test the consumer separately using a fake**, without duplicating every adapter check at the consumer layer.
7. **Add targeted integration tests** for concerns outside the port or requiring real resources.
8. **When adding a new implementation**, register it in the contract suite before letting the composition root wire it for production.

Diagram:

```mermaid
flowchart TD
    CONTRACT["BookingStore: contract + semantics"]
    TESTS["BookingStoreContract: shared assertions"]
    MAP["MapBookingStore"]
    LIST["ListBookingStore"]
    JDBC["JdbcBookingStore (later)"]
    CONSUMER["BookingService"]

    CONSUMER -->|"constructor injection"| CONTRACT
    MAP -. "implements" .-> CONTRACT
    LIST -. "implements" .-> CONTRACT
    JDBC -. "implements" .-> CONTRACT
    TESTS -->|"runs via Map factory"| MAP
    TESTS -->|"runs via List factory"| LIST
    TESTS -. "runs with real DB fixture" .-> JDBC
```

**The test suite itself must be implementation-independent**, rather than forcing every implementation to use the same library, memory model, or internal data structure.

## 5. Make the Contract Precise Enough to Write Assertions

This lesson's example covers a compact workflow: **registering a new booking, confirming it, and looking up its status**.

Expected contract:

| Call | Prior State | Outcome / Error | Resulting State |
| --- | --- | --- | --- |
| `find("B-1")` | ID absent | `Optional.empty()` | Unchanged |
| `saveNew("B-1")` | ID absent | Returns normally | `B-1` exists in `NEW` |
| `saveNew("B-1")` | ID already present | `IllegalStateException` | Existing record preserved |
| `confirm("B-1")` | `NEW` | `true` | `CONFIRMED` |
| `confirm("B-1")` | `CONFIRMED` | `false` | Remains `CONFIRMED` |
| `confirm("B-404")` | Does not exist | `NoSuchElementException` | Must not auto-create record |
| Any method with `null`/blank ID | Any | `IllegalArgumentException` | No data changes |

This table reflects **design choices for this learning example**; in real applications, teams may pick different error or return types, provided every implementation of the contract obeys those choices consistently.

### Do Not Over-Specify the Contract

The contract suite **must not** require:

- `MapBookingStore` to use `HashMap`, or `ListBookingStore` to use `ArrayList`;
- Exception messages to match character-for-character unless wording is part of the published API;
- Fixed SQL query counts, fixed internal ordering, or fixed implementation class names;
- Two repository instances to maintain separate storage automatically; in databases, two instances may point to the same backend;
- All adapters to exhibit identical latencies or network metrics unless those belong to the contract.

Instead, verify **behavior observable through the interface**. Technology-specific details belong in adapter integration tests when important.

## 6. Complete Plain Java Example: Running One Contract Suite on Two Implementations

This example includes two adapters with different storage internals:

- `MapBookingStore` stores state in a `HashMap`.
- `ListBookingStore` stores entries in an `ArrayList` and searches by ID.

Neither adapter **contains consumer business logic**; both strictly fulfill the storage contract. `BookingService` receives `BookingStore` and `BookingNotifier` via constructor injection. On the first successful confirmation, the service notifies; on repeated confirmation, it does not notify again.

To run standalone, save the entire listing in **`Main.java`**. Requires **JDK 11 or later**, with no JUnit, Mockito, or DI container needed.

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.NoSuchElementException;
import java.util.Objects;
import java.util.Optional;
import java.util.function.Consumer;
import java.util.function.Supplier;

public class Main {
    enum BookingStatus {
        NEW, CONFIRMED
    }

    // PORT: semantics specified in the lesson and checked below.
    interface BookingStore {
        void saveNew(String bookingId);
        boolean confirm(String bookingId);
        Optional<BookingStatus> find(String bookingId);
    }

    interface BookingNotifier {
        void confirmed(String bookingId);
    }

    // Example accepts only non-null and non-blank IDs.
    private static String validId(String id) {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("Invalid bookingId");
        }
        return id;
    }

    // ADAPTER A: stores data in a Map.
    static final class MapBookingStore implements BookingStore {
        private final Map<String, BookingStatus> data = new HashMap<>();

        @Override
        public void saveNew(String bookingId) {
            String id = validId(bookingId);
            if (data.putIfAbsent(id, BookingStatus.NEW) != null) {
                throw new IllegalStateException("Already exists: " + id);
            }
        }

        @Override
        public boolean confirm(String bookingId) {
            String id = validId(bookingId);
            BookingStatus current = data.get(id);

            if (current == null) {
                throw new NoSuchElementException("Not found: " + id);
            }
            if (current == BookingStatus.CONFIRMED) {
                return false;
            }

            data.put(id, BookingStatus.CONFIRMED);
            return true;
        }

        @Override
        public Optional<BookingStatus> find(String bookingId) {
            return Optional.ofNullable(data.get(validId(bookingId)));
        }
    }

    // ADAPTER B: deliberately uses a List to vary storage internals.
    static final class ListBookingStore implements BookingStore {
        private static final class Entry {
            final String id;
            BookingStatus status;

            Entry(String id) {
                this.id = id;
                this.status = BookingStatus.NEW;
            }
        }

        private final List<Entry> entries = new ArrayList<>();

        private Entry locate(String id) {
            for (Entry entry : entries) {
                if (entry.id.equals(id)) {
                    return entry;
                }
            }
            return null;
        }

        @Override
        public void saveNew(String bookingId) {
            String id = validId(bookingId);
            if (locate(id) != null) {
                throw new IllegalStateException("Already exists: " + id);
            }
            entries.add(new Entry(id));
        }

        @Override
        public boolean confirm(String bookingId) {
            String id = validId(bookingId);
            Entry found = locate(id);

            if (found == null) {
                throw new NoSuchElementException("Not found: " + id);
            }
            if (found.status == BookingStatus.CONFIRMED) {
                return false;
            }

            found.status = BookingStatus.CONFIRMED;
            return true;
        }

        @Override
        public Optional<BookingStatus> find(String bookingId) {
            Entry found = locate(validId(bookingId));
            return found == null
                    ? Optional.empty()
                    : Optional.of(found.status);
        }
    }

    // CONSUMER: does not care whether data lives in a Map or a List.
    static final class BookingService {
        private final BookingStore store;
        private final BookingNotifier notifier;

        BookingService(BookingStore store, BookingNotifier notifier) {
            this.store = Objects.requireNonNull(store, "store");
            this.notifier = Objects.requireNonNull(notifier, "notifier");
        }

        void register(String bookingId) {
            store.saveNew(bookingId);
        }

        // Port confirm() semantics ensure notification is sent only once.
        boolean confirmAndNotify(String bookingId) {
            boolean changed = store.confirm(bookingId);
            if (changed) {
                notifier.confirmed(bookingId);
            }
            return changed;
        }
    }

    static final class RecordingNotifier implements BookingNotifier {
        final List<String> sentIds = new ArrayList<>();

        @Override
        public void confirmed(String bookingId) {
            sentIds.add(bookingId);
        }
    }

    // Single suite taking an implementation FACTORY rather than concrete classes.
    static final class BookingStoreContract {
        static void check(boolean condition, String message) {
            if (!condition) {
                throw new AssertionError(message);
            }
        }

        static void expectThrows(
                Class<? extends RuntimeException> expected,
                Runnable operation) {
            try {
                operation.run();
            } catch (RuntimeException actual) {
                if (expected.isInstance(actual)) {
                    return;
                }
                throw new AssertionError(
                        "Wrong exception type; expected "
                                + expected.getSimpleName(),
                        actual);
            }
            throw new AssertionError(
                    "Expected to throw " + expected.getSimpleName());
        }

        // Factory must provide clean data for EACH scenario.
        static void scenario(
                Supplier<? extends BookingStore> factory,
                Consumer<BookingStore> assertions) {
            BookingStore store = Objects.requireNonNull(
                    factory.get(), "factory returned null");
            assertions.accept(store);
        }

        static void run(String implementation,
                        Supplier<? extends BookingStore> factory) {
            scenario(factory, store -> {
                check(store.find("B-404").isEmpty(),
                        "find on missing ID must return empty");
            });

            scenario(factory, store -> {
                store.saveNew("B-101");
                check(store.find("B-101").orElseThrow()
                                == BookingStatus.NEW,
                        "saveNew must create NEW status");
                check(store.find("B-101").orElseThrow()
                                == BookingStatus.NEW,
                        "find must not alter status");
            });

            scenario(factory, store -> {
                store.saveNew("B-102");
                expectThrows(IllegalStateException.class,
                        () -> store.saveNew("B-102"));
                check(store.find("B-102").orElseThrow()
                                == BookingStatus.NEW,
                        "duplicate saveNew must preserve existing data");
            });

            scenario(factory, store -> {
                store.saveNew("B-103");
                check(store.confirm("B-103"),
                        "First confirm must return true");
                check(!store.confirm("B-103"),
                        "Repeated confirm must return false");
                check(store.find("B-103").orElseThrow()
                                == BookingStatus.CONFIRMED,
                        "Final status must be CONFIRMED");
            });

            scenario(factory, store -> {
                expectThrows(NoSuchElementException.class,
                        () -> store.confirm("B-404"));
                check(store.find("B-404").isEmpty(),
                        "confirm on missing ID must not create a record");
            });

            scenario(factory, store -> {
                expectThrows(IllegalArgumentException.class,
                        () -> store.saveNew(null));
                expectThrows(IllegalArgumentException.class,
                        () -> store.saveNew("   "));
                expectThrows(IllegalArgumentException.class,
                        () -> store.confirm(null));
                expectThrows(IllegalArgumentException.class,
                        () -> store.find("\t"));
                check(store.find("B-404").isEmpty(),
                        "Invalid input must not persist data");
            });

            System.out.println("PASS contract: " + implementation);
        }
    }

    // Verify service behavior remains intact when root swaps adapters.
    static void verifyConsumer(
            String implementation, Supplier<? extends BookingStore> factory) {
        BookingStore store = factory.get();
        RecordingNotifier notifier = new RecordingNotifier();
        BookingService service = new BookingService(store, notifier);

        service.register("B-201");
        BookingStoreContract.check(service.confirmAndNotify("B-201"),
                "First confirm must report a change");
        BookingStoreContract.check(!service.confirmAndNotify("B-201"),
                "Repeated confirm must not report a change");

        BookingStoreContract.check(notifier.sentIds.equals(List.of("B-201")),
                "Consumer must send notification exactly once");
        BookingStoreContract.check(
                store.find("B-201").orElseThrow()
                        == BookingStatus.CONFIRMED,
                "Repository must hold CONFIRMED status");

        System.out.println("PASS consumer: " + implementation);
    }

    public static void main(String[] args) {
        // COMPOSITION ROOT: swap implementations without editing BookingService.
        BookingStoreContract.run("MapBookingStore", MapBookingStore::new);
        BookingStoreContract.run("ListBookingStore", ListBookingStore::new);

        verifyConsumer("MapBookingStore", MapBookingStore::new);
        verifyConsumer("ListBookingStore", ListBookingStore::new);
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
PASS contract: MapBookingStore
PASS contract: ListBookingStore
PASS consumer: MapBookingStore
PASS consumer: ListBookingStore
```

These are **expected outputs** from the illustrative code, not execution results verified within this document.

### Why Pass `Supplier<? extends BookingStore>`?

`BookingStoreContract.run(...)` never calls `new MapBookingStore()` inside the test suite. Instead, it accepts a **factory**:

```java
BookingStoreContract.run("MapBookingStore", MapBookingStore::new);
BookingStoreContract.run("ListBookingStore", ListBookingStore::new);
```

Each scenario invokes `factory.get()` to obtain a **clean starting store**. For the two in-memory classes here, each `new` yields independent storage. For a real database adapter, constructing a new Java instance **does not necessarily yield a clean database**: the fixture must allocate a clean schema, transaction, namespace, or data-reset mechanism per contract.

Crucially, **tests focus on `BookingStore` behavior** and never use `instanceof MapBookingStore`, cast to `ListBookingStore`, or read internal fields. That allows the same test suite to apply across diverse storage implementations.

### Why Test the Consumer with Both Stores Too?

The contract suite proves each adapter satisfies the agreed semantics across scenarios. `verifyConsumer(...)` confirms that `BookingService` uses that contract as intended: sending a notification only when `confirm` returns `true`.

These provide **complementary evidence**. Testing the service solely with a hand-written fake might miss a real adapter wrongly returning `true` on repeated confirmations. Testing only the adapter leaves unverified whether the service actually inspects the `changed` flag to prevent duplicate notices.

## 7. How the Contract Suite Catches Drift

Suppose a new implementation has a bug:

```java
// Counter-example only; do not merge into Main.java in Section 6.
@Override
public boolean confirm(String bookingId) {
    updateConfirmationInDatabase(bookingId);
    return true;  // Wrong if ID is already CONFIRMED.
}
```

If the adapter always returns `true` on repeated calls, the scenario:

```java
check(!store.confirm("B-103"),
        "Repeated confirm must return false");
```

fails. Passing this faulty adapter into `BookingService` would cause the notifier to fire **twice**—a business defect invisible from the `boolean confirm(String)` signature alone.

Other drift caught by the suite:

| Adapter Drift | Catching Scenario |
| --- | --- |
| `find` returns `NEW` for nonexistent ID | `find("B-404").isEmpty()` |
| `saveNew` allows duplicate writes | Checking exception on second `saveNew` |
| Confirmation fails to update status | Checking `find(...).orElseThrow() == CONFIRMED` |
| Repeated confirm still reports a change | Checking `!store.confirm(...)` on the second call |
| Confirming a missing ID auto-creates a record | Checking `NoSuchElementException` and `find` afterward |
| Accepting `null`/blank IDs differently from contract | Invalid-input scenarios |
| Read calls accidentally mutate state | Two consecutive `find` calls after creation |

There is no need to **compare internal data directly** between two adapters. Each adapter is evaluated independently against **one shared set of expectations**. This prevents treating the Map implementation as the “reference” and forcing the List implementation to mimic accidental bugs in the Map version.

## 8. Designing Fixtures and Cleanup for Real Adapters

In the in-memory example, the factory creates new stores without opening sockets, files, or external connections. Real adapters may need to:

- Provision an isolated database/schema per scenario;
- Open a connection or client with an explicit lifecycle;
- Run migrations/seed initial test data;
- Clean up tables, transactions, files, or resources after assertions complete;
- Ensure concurrent tests do not collide on the same data namespace.

In such cases, you can model a **resource-owning fixture**:

```java
// Illustrates test-fixture design, NOT part of Main.java in Section 6.
interface StoreFixture extends AutoCloseable {
    BookingStore store();

    @Override
    void close() throws Exception;
}

interface StoreFixtureFactory {
    StoreFixture open() throws Exception;
}

void executeScenario(StoreFixtureFactory factory) throws Exception {
    try (StoreFixture fixture = factory.open()) {
        BookingStore store = fixture.store();
        // Run the same contract assertions against store.
    }
    // Fixture releases resources and scenario-specific data automatically.
}
```

The types above are shown as if placed in a module/package with access to `BookingStore`. In a real project, place them in valid Java classes or files rather than pasting directly into Section 6's `Main.java`.

**Ownership rule:** the fixture takes ownership of the resources it creates and must clean them up when the test finishes, even if an assertion throws `AssertionError` or the adapter throws an exception. `try-with-resources` guarantees `close()` runs upon scope exit. If the factory fails **after opening partial resources before returning a fixture**, the factory itself must clean up what was not handed over.

### A New Factory Instance Does Not Guarantee an Isolated Data Store

Two `JdbcBookingStore` instances can point to the exact same database. This snippet:

```java
BookingStore first = new JdbcBookingStore(sharedDataSource);
BookingStore second = new JdbcBookingStore(sharedDataSource);
```

does not isolate data between `first` and `second`. Sharing the same tables and schema means state is shared. Creating a new Java object solves **instance identity**, not **data isolation**.

For databases, use rollback-based fixtures where appropriate, isolated schemas, ephemeral databases, or unique test keys with cleanup. If an adapter exhibits asynchronous or eventual consistency behavior, re-examine the **consistency contract** before reusing read-after-write scenarios verbatim; avoid inserting arbitrary `Thread.sleep(...)` calls to mask design discrepancies.

## 9. Test Doubles: Fakes Must Uphold the Contract Parts Relied Upon

Several kinds of test doubles exist:

| Kind | Role | Example |
| --- | --- | --- |
| **Stub** | Returns preset outputs to test one consumer branch. | `confirm(id)` returns `false` to check the service skips notifying. |
| **Spy** | Records calls/arguments for interaction checks. | `RecordingNotifier` records received IDs. |
| **Fake** | Simple working in-memory implementation. | `MapBookingStore` in this lesson. |
| **Mock** | Configured with call expectations, often via a mocking framework. | Mock verifies `notifier.confirmed("B-1")` is called once. |
| **Real adapter** | Production implementation requiring external infrastructure. | `JdbcBookingStore` backed by a transactional database. |

A fake should not be treated as the “spec” simply because it was easy to write. Whenever a fake serves as a **full stand-in for a port** across many tests, consider running **the same contract suite** on that fake. If a fake supports only one narrow scenario, test documentation should state its limits explicitly; never let unsupported methods silently return defaults that mislead test readers.

For example:

```java
// Illustrates an intentional stub solely for the repeated-confirm branch.
BookingStore stub = new BookingStore() {
    @Override
    public void saveNew(String id) {
        throw new UnsupportedOperationException(
                "This stub only tests the confirm branch");
    }

    @Override
    public boolean confirm(String id) {
        return false;
    }

    @Override
    public Optional<BookingStatus> find(String id) {
        throw new UnsupportedOperationException(
                "This stub is not used for find");
    }
};
```

Such a stub is **not a valid full `BookingStore` implementation** to register for production or run through the contract suite. It tests a single narrow consumer branch and must be used intentionally. Placed outside `Main`, this illustrative snippet would reference nested types such as `Main.BookingStore` and `Main.BookingStatus`; it is conceptual, not part of the complete runnable file.

The best safeguard against false conclusions is always distinguishing **tests verifying service-to-stub interactions** from **tests verifying an adapter fully implements a port**.

## 10. Testing Errors, State, and Consistency

Contract tests shine brightest beyond the happy path. Where adapters diverge most often is in **failures** and **consistency boundaries**.

### 10.1. Checking Error Types and Postconditions

For duplicate `saveNew`:

```java
expectThrows(IllegalStateException.class,
        () -> store.saveNew("B-102"));

check(store.find("B-102").orElseThrow() == BookingStatus.NEW,
        "Duplicate write must preserve existing state");
```

Do not check only that an exception was thrown; confirm **data was not corrupted**. When multiple side effects occur (database + event), postcondition verification becomes even more vital.

### 10.2. Idempotency Must Be Specified Explicitly

In the example, `confirm` is **state-idempotent**: calling it a second time produces no state change and returns `false`. If an adapter emitted an internal event anyway, duplicate events could still cause unwanted side effects. A solid contract test spells out **which side effects are permitted and which are forbidden**.

**Never assume API-level idempotency automatically ensures downstream email/HTTP calls run only once.** Crossing network boundaries often requires idempotency keys, an outbox, or deduplication per business rules.

### 10.3. Timing and Eventual Consistency

If `find` immediately after `confirm` can return stale data due to eventual consistency, that is a **different contract** from this lesson's immediate read-after-write rule. There are two transparent paths:

1. **Preserve the strong contract:** the adapter must provide reads/writes meeting the consistency the consumer requires.
2. **Adopt a revised contract intentionally:** specify pending states, polling/event mechanisms, timeouts, and maximum acceptable lag; write a new contract suite reflecting those semantics.

Never patch a test by adding “sleep 3 seconds” so it passes by luck on one machine. That creates flaky tests and hides an undefined contract.

### 10.4. Concurrency Is Not Proved Automatically

`MapBookingStore` and `ListBookingStore` in the example use mutable collections that are **not thread-safe**. The suite executes sequentially, so a PASS result **does not** prove suitability under concurrent access to a single instance.

If production contracts demand atomic confirmation, linearizability, or multi-threaded access, add concurrency tests and storage/adapter-level guarantees. Never run a sequential unit suite alone and declare concurrency safe.

## 11. Swapping Implementations at the Composition Root

DI does not forbid `new`. The **composition root** is the right place to construct and choose implementations:

```java
// Two contract-equivalent wirings.
BookingService withMap = new BookingService(
        new MapBookingStore(), new RecordingNotifier());

BookingService withList = new BookingService(
        new ListBookingStore(), new RecordingNotifier());
```

Here, **`BookingService`'s constructor does not change**, nor does notification logic. When a JDBC adapter is added later, the composition root can supply `JdbcBookingStore`, and the contract suite must run against the JDBC adapter under an appropriate fixture.

### Swapping Implementations Can Expose Non-Contract Differences

A file adapter may be slower; a database adapter may throw network errors; an in-memory adapter loses data on restart. **Substitutability within a contract does not mean every operational characteristic of the adapters is identical.**

If the consumer needs guarantees around durability, transactions, SLAs, ordering, or fault tolerance, elevate those essential needs into **explicit contract clauses** or **explicit architectural requirements**, and test them at the appropriate layer. Otherwise, “substitutable” holds only within the promised behaviors.

## 12. When a DI Container Appears: Contract Suites Keep Their Value

In manual DI:

```java
BookingStore store = new MapBookingStore();
BookingService service = new BookingService(store, notifier);
```

With a DI container, the container resolves `BookingStore` from bean registrations, profiles, or qualifiers and injects it into `BookingService`. What changes is the **instance creation/selection mechanism**, not the contractual guarantees expected by the consumer.

Testing can be organized into three layers:

```mermaid
flowchart TD
    PURE["BookingService unit tests<br/>fakes/stubs, plain Java"]
    CONTRACT["BookingStore contract suite<br/>every implementation"]
    WIRING["Container/configuration integration<br/>bean selection, scope, lifecycle"]
    PURE -->|"consumer relies on contract"| CONTRACT
    CONTRACT -->|"adapter obeys contract"| WIRING
```

Contract tests **do not prove** the container selects the right bean in production; you need wiring/configuration tests for that. Conversely, a container starting cleanly **does not prove** the selected adapter implements repeated `confirm` semantics accurately.

Some containers inject **proxies** (lazy, request-scoped, AOP) instead of raw targets. When consumers rely on proxy-provided behavior such as transactions or authorization, test through the real proxy at the integration layer; plain Java suites only verify what is observable through direct invocations.

**Scope and lifecycle also affect fixtures:** adapters holding connections, resources, or per-request objects must be opened and closed at the proper level. Never let a contract suite accidentally share state across tests and blame the adapter, nor finish a test without closing opened resources.

## 13. Common Mistakes

| Mistake | Why Is It Dangerous? | How to Fix |
| --- | --- | --- |
| “Sharing an interface guarantees substitutability.” | The compiler checks types, not semantics. | Specify contracts via rules and a shared test suite. |
| Writing two different test suites for two adapters. | Can silently allow diverging behavior. | Reuse the same assertions via a factory/fixture. |
| Testing only successful saves. | Misses duplicate keys, missing IDs, repeated confirms, and postconditions. | Cover error cases and state transitions too. |
| Treating the first adapter as the spec by copying its quirks. | Bugs in the first adapter become shared expectations. | Derive the contract from consumer and domain needs. |
| Asserting exact character-by-character exception messages. | Breaks when wording changes without semantic change. | Assert exception types or error codes per contract. |
| Instantiating a new repository and assuming clean DB data. | Two instances may share the same database/schema. | Fixtures manage namespaces, rollbacks, or isolated cleanup. |
| Using mocks alone to assert the production adapter works. | Mocks only echo test-configured answers. | Run the contract suite against the real adapter under controlled fixtures. |
| Treating a single-method fake as a full replacement. | Tests may skip unsupported methods or misread semantics. | Document stub limits; contract-test fakes used as full adapters. |
| Ignoring side effects after exceptions. | Data may be mutated despite an error. | Check postconditions and transaction policies. |
| Using `Thread.sleep` to hope past eventual consistency. | Flaky tests and vague timing contracts. | Define semantics and poll with bounded conditions if appropriate. |
| Treating sequential PASS as thread safety. | The example Map/List are not thread-safe. | Add contract/concurrency tests when concurrency is required. |
| Testing contracts without testing wiring. | Container can still inject the wrong adapter. | Add configuration/integration tests. |
| Failing to close resources after test failures. | Leaks connections, files, and threads. | Fixtures own resources and use `try-with-resources`. |

## 14. Hands-On Exercises

### Exercise 1 — Build a Broken Implementation and Watch the Suite Catch It

Write `BrokenBookingStore` such that `confirm(id)` always returns `true` if the ID exists, even when already confirmed. Run `BookingStoreContract.run("Broken", BrokenBookingStore::new)` against it.

Identify which scenario fails and explain the consequence when `BookingService.confirmAndNotify(...)` runs with that adapter.

### Exercise 2 — Switch the Contract to a Domain-Specific Error Type

Replace `NoSuchElementException` with an application/domain-defined `BookingNotFoundException`. What must change in port documentation, both adapters, and the contract suite? Should the application be forced to import `SQLException` instead?

### Exercise 3 — Add Booking Cancellation

Suppose the contract requires `cancel(id)`, permitting only `NEW -> CANCELLED` and forbidding confirming a canceled record. Propose a complete state-transition table before coding, and list the scenarios to add to the suite so all adapters share identical semantics.

### Exercise 4 — Design a JDBC Fixture

A `JdbcBookingStore` uses a configured `DataSource` and a `bookings` table. Sketch a `StoreFixtureFactory` capable of supplying clean data per scenario, guaranteeing rollback/cleanup, and closing connections. Why is calling `new JdbcBookingStore(sharedDataSource)` repeatedly not enough for isolation?

### Exercise 5 — Classify Unit, Contract, Integration, and Wiring Tests

Categorize each question:

- Does the service notify only if `confirm` returns `true`?
- Does `ListBookingStore` return `false` on repeated confirmation?
- Does the real JDBC repository map duplicate-key errors properly?
- Does the production container select `JdbcBookingStore` rather than a fake?
- Do two concurrent requests confirming the same ID produce two transitions or one?
- Does the connection pool close at the right time when the application context shuts down?

### Exercise 6 — Limits of Substitutability

A file adapter and a database adapter both pass sequential scenarios, yet the file adapter lacks multi-operation transactions and supports only one process writing. Can you conclude they are **completely** interchangeable in a production server? What additional conditions or tests are needed?

### Self-Check Hints

- **Exercise 1:** the repeated-confirm case in `BookingStoreContract` fails; the service receives a wrong `true` and can send duplicate notifications.
- **Exercise 2:** the contract can specify a domain exception; adapters translate technical exceptions into those semantics. `SQLException` should not leak through the port merely because one adapter uses JDBC.
- **Exercise 3:** first define states `NEW`, `CONFIRMED`, and `CANCELLED`; test valid transitions, forbidden transitions, repeated calls, and failure postconditions.
- **Exercise 4:** the fixture owns the namespace/transaction and cleanup, not merely the repository instance. A shared backend still shares data unless isolated.
- **Exercise 5:** the first two correspond to consumer unit and contract tests; the JDBC question is integration/contract on the real adapter; bean selection is wiring; concurrency is a concurrency test per operational contract; closing the pool is a lifecycle integration test.
- **Exercise 6:** not completely interchangeable yet. Explicitly specify transaction, concurrency, durability, failure, and operational requirements, then design tests for those guarantees.

**Key takeaway:** DI enables swapping implementations in the **composition root**, yet **contract testing** provides empirical proof that implementations uphold the behaviors consumers depend on. Define port semantics clearly, run **one shared suite across every adapter**, unit-test services with fakes, and add integration/wiring/lifecycle tests at the right boundaries. That keeps constructor injection and the Dependency Inversion Principle meaningful in both plain Java and DI containers.

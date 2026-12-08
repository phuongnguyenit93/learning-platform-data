# Choosing Real Dependencies or Test Doubles Based on Test Scope

## 1. Dependency Injection Makes Dependencies Choice-Driven, But Doesn't Choose for You

In **Dependency Injection (DI)**, a class receives its collaborators from the outside—usually through its constructor—instead of calling `new` itself or querying a global container. The **composition root** is responsible for choosing implementations, building the object graph, and managing scope and lifecycle. This is one way to realize **Inversion of Control (IoC)**.

When testing, we also build a small composition root for the test. Yet being able to inject a fake or mock **does not mean every dependency must be replaced with a stand-in**. The more important question is:

> **Inside which boundary** does this test aim to verify behavior, and which components must remain real for the result to be meaningful?

For example, a report-generation service might depend on:

- `ReportFormatter`: plain Java string manipulation and formatting rules, no I/O.
- `ReportStore`: reads and writes reports to files or a database.
- `ReportNotifier`: sends notifications via email or an external API.
- `Clock`: source of the current time.

In a **unit test** of `ReportService`, we typically keep the real `ReportFormatter` because its logic is small, fast, and deterministic; we use an in-memory fake store and a recording notifier to avoid I/O; and we use `Clock.fixed(...)` for stable time. In an **integration test**, we might replace the fake store with the real file-writing adapter while still replacing the notifier to avoid sending unwanted emails.

**Learning objectives:**

1. Choose real dependencies or test doubles based on the **goal and scope** of each test.
2. Distinguish dummy, stub, fake, spy, and mock by role rather than calling everything a “mock.”
3. Write unit and integration tests in **plain Java**, without needing a DI container or mocking library.
4. Understand when contract tests are needed to keep fakes from diverging from real implementations.
5. Control errors, state, resources, determinism, and reliability in tests.

## 2. Test Scope Determines the Substitution Boundary

There is no rigid rule that unit tests must use 100% fakes or integration tests must use 100% real dependencies. Identify **what is being verified** before selecting collaborators.

| Scope | What You Want to Prove | Typically Real Dependencies | Typically Replaced Dependencies |
| --- | --- | --- | --- |
| **Unit test** | Business rules and coordination of a small unit. | Pure functions, value objects, simple formatters/strategies, Java collections. | Databases, network, email, nondeterministic clocks, costly external connections. |
| **Component/service test** | A group of services/adapters within one component work together properly. | Multiple application classes, mappers, validators, and sometimes local stores. | Systems outside the component boundary, third-party APIs. |
| **Contract test** | Implementations of a contract obey the same defined behavior. | The implementations under verification, including real adapters. | Infrastructure outside the contract; suitable test environments may be used. |
| **Integration test** | Wiring with real adapters, files, databases, HTTP clients, or transactions actually works. | The real adapter and integrated system under test. | Out-of-scope external systems to isolate failures and avoid side effects. |
| **End-to-end (E2E)** | A complete user flow running across deployed components. | Main components along the verified path. | Only external services needing controlled sandboxes/simulators, if test policy permits. |

This boundary is a **deliberate choice**, not a label determined solely by class count or mocking framework usage. A test calling a real repository against a fake database may still fail to verify SQL syntax; a test using a real database while mocking every business class may still fail to verify the use case.

A practical selection rule is to ask: *“If this component broke in production, would this test be expected to catch it?”* If yes, at least one test needs to let that component run for real.

## 3. When to Keep Real, When to Replace?

### 3.1. Prefer Real Dependencies When They Are Simple and Deterministic

A plain Java formatter, price calculation, immutable rule, or parser runs fast and needs no external connections. Replacing it with a mock can weaken the test:

```java
// Mocking the formatter to always return "expected" can hide formatting bugs.
when(formatter.format(...)).thenReturn("expected");
```

This is mocking-API *pseudocode*, not standalone plain Java. If `ReportService` needs to verify that report content is formatted accurately, mocking the formatter skips the very behavior that matters.

Use the real implementation when it:

- Runs fast, uses minimal resources, and causes no side effects outside the test boundary.
- Produces consistent outputs for controlled inputs.
- Has straightforward input state setup and output state inspection.
- Does not force unnecessary infrastructure or operational configuration onto the test.

### 3.2. Replace at Slow, Volatile, or Dangerous Boundaries

Production databases, real SMTP servers, payment gateways, external HTTP APIs, shared queues, or system clocks make unit tests nondeterministic and hard to isolate. Test doubles let you verify **what the service decides to send across that boundary**.

For example:

- A fake `ReportStore` writing to a `Map` to verify the content requested for storage.
- A spy `ReportNotifier` recording notification counts and IDs.
- `Clock.fixed(...)` supplying deterministic time without altering the machine clock.
- A stub returning a value or throwing a predefined error to exercise an error-handling branch.

This does not eliminate the need to test real adapters. It simply states that **unit tests are not the place to verify connectivity and protocols for every external system**.

### 3.3. Keep Real the Risky Parts Inside Scope

If the goal is to verify that `FileReportStore` writes UTF-8 and reads it back accurately, do not inject `InMemoryReportStore` and call it a file-store integration test. You must use the **real file adapter** and a filesystem temporary directory.

If the goal is to verify SQL queries, migrations, or transactions, a `HashMap` fake is insufficient. You need to run the SQL adapter against a compatible test database with isolated data and explicit teardown. If the goal is to test HTTP mapping, a test must traverse the actual serializer, router/client, and response mapping.

## 4. What Kinds of Test Doubles Exist?

**Test double** is the umbrella term for an object replacing a collaborator in tests. The labels are practical; a single concrete object may take on more than one role.

| Kind | How It Works | Purpose |
| --- | --- | --- |
| **Dummy** | Passed to satisfy a signature, never used in the test path. | Supplies an irrelevant parameter; avoid if the dependency is truly required and may be called. |
| **Stub** | Returns preset data or throws a preset error. | Controls execution branches, e.g., “store returns empty.” |
| **Fake** | Simple working implementation, e.g., an in-memory repository. | Runs business flows without real infrastructure. |
| **Spy** | Records calls, arguments, or interaction order for inspection. | Verifies a notification is sent only once or skipped when saving fails. |
| **Mock** | Object configured with interaction expectations, often via a framework. | Tests an interaction protocol when that interaction itself is the behavior to prove. |

A fake repository can also record call counts and act as a spy. A spy can be written in plain Java; Mockito or a container is not required. Conversely, **a mock is not automatically better than a fake**: if every test locks down internal method call counts, behavior-preserving refactors can break tests.

Favor verifying **observable outcomes**: persisted data, generated reports, returned errors, and whether expected side effects occurred. Verify specific interactions only when the interaction itself is a vital part of the contract, such as “do not send a notification if saving fails.”

## 5. Example Object Graph: Choosing Different Dependencies per Test

Consider a report-generation service:

```text
                     ReportService
                     /    |     \
                    v     v      v
             Formatter  Store  Notifier
                |         |       |
                +----- Clock -----+   (Clock is injected directly into the service)

Unit test:
  REAL Formatter + FAKE Store + SPY Notifier + Clock.fixed

File integration test:
  REAL Formatter + REAL FileReportStore + SPY Notifier + Clock.fixed

Demo program composition root:
  REAL Formatter + REAL FileReportStore + ConsoleNotifier + Clock.fixed
```

`ReportService` does not know whether an implementation is fake or real. It receives the same contracts via its constructor; **each test assembles the object graph that fits its purpose**.

Business rules illustrated: `generate(id, body)` validates the ID, builds the content using the formatter and the date from the clock, **saves first**, and only then notifies. If saving throws an exception, the notification must not be sent.

### 5.1. Runnable Plain Java Application Code

Save all of the following into `ReportExample.java` (JDK 11 or later):

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.Objects;

interface ReportFormatter {
    String format(String reportId, String body, LocalDate day);
}

final class PlainTextReportFormatter implements ReportFormatter {
    @Override
    public String format(String reportId, String body, LocalDate day) {
        return "Report: " + reportId
                + "\nDate: " + day
                + "\n" + body + "\n";
    }
}

interface ReportStore {
    void save(String reportId, String content) throws IOException;

    String load(String reportId) throws IOException;
}

interface ReportNotifier {
    void reportSaved(String reportId);
}

// Extract ID validation into a pure helper; no need to inject every function.
final class ReportIds {
    static void requireValid(String id) {
        if (id == null || !id.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException("INVALID_REPORT_ID");
        }
    }
}

final class ReportService {
    private final ReportFormatter formatter;
    private final ReportStore store;
    private final ReportNotifier notifier;
    private final Clock clock;

    ReportService(ReportFormatter formatter, ReportStore store,
                  ReportNotifier notifier, Clock clock) {
        this.formatter = Objects.requireNonNull(formatter, "formatter");
        this.store = Objects.requireNonNull(store, "store");
        this.notifier = Objects.requireNonNull(notifier, "notifier");
        this.clock = Objects.requireNonNull(clock, "clock");
    }

    String generate(String id, String body) throws IOException {
        ReportIds.requireValid(id);
        Objects.requireNonNull(body, "body");

        String content = formatter.format(
                id, body, LocalDate.now(clock));

        // If store fails, notifier must not be called.
        store.save(id, content);
        notifier.reportSaved(id);
        return content;
    }
}

// Real adapter: interacts with the filesystem rather than just a Map.
final class FileReportStore implements ReportStore {
    private final Path directory;

    FileReportStore(Path directory) {
        this.directory = Objects.requireNonNull(directory, "directory");
        if (!Files.isDirectory(directory)) {
            throw new IllegalArgumentException(
                    "REPORT_DIRECTORY_NOT_FOUND");
        }
    }

    @Override
    public void save(String id, String content) throws IOException {
        ReportIds.requireValid(id); // Guard in case adapter is called directly.
        Objects.requireNonNull(content, "content");
        Files.writeString(
                directory.resolve(id + ".txt"),
                content,
                StandardCharsets.UTF_8);
    }

    @Override
    public String load(String id) throws IOException {
        ReportIds.requireValid(id);
        return Files.readString(
                directory.resolve(id + ".txt"),
                StandardCharsets.UTF_8);
    }
}

final class ConsoleReportNotifier implements ReportNotifier {
    @Override
    public void reportSaved(String id) {
        System.out.println("Saved report: " + id);
    }
}

public class ReportExample {
    public static void main(String[] args) throws IOException {
        Path directory = Files.createTempDirectory("di-report-example-");

        try {
            // Composition root: select implementations and wire them.
            ReportFormatter formatter = new PlainTextReportFormatter();
            ReportStore store = new FileReportStore(directory);
            ReportNotifier notifier = new ConsoleReportNotifier();
            Clock clock = Clock.fixed(
                    Instant.parse("2026-01-02T00:00:00Z"),
                    ZoneOffset.UTC);

            ReportService service =
                    new ReportService(formatter, store, notifier, clock);

            service.generate("DEMO", "Hello DI");
            System.out.print(store.load("DEMO"));
        } finally {
            // main owns the temp directory and is responsible for cleanup.
            Files.deleteIfExists(directory.resolve("DEMO.txt"));
            Files.deleteIfExists(directory);
        }
    }
}
```

Run:

```bash
javac ReportExample.java
java ReportExample
```

Expected output:

```text
Saved report: DEMO
Report: DEMO
Date: 2026-01-02
Hello DI
```

Key design decisions:

- `PlainTextReportFormatter` is the **real implementation**, pure Java, usable in unit tests.
- `FileReportStore` performs real I/O; an integration test for it needs real files.
- `ConsoleReportNotifier` merely prints to the console for the demo; it is **not a substitute for testing real email/HTTP connectivity**.
- `Clock.fixed` is a real JDK `Clock` instance providing a **fixed time**, keeping tests independent of today's date.
- `ReportService` uses constructor injection and contains no environment-based adapter selection logic.

Note: `FileReportStore` writes files by overwriting content for the same ID. The example does not provide transactions or atomic writes; do not assume it handles crashes, race conditions, file permissions, or safe concurrent access from multiple processes.

## 6. Unit Test: Real for Computation, Fake at I/O Boundaries

A unit test of `ReportService` must prove: content is formatted properly; the store is called with the expected data; the notifier is called only **after saving succeeds**; invalid input is rejected before any side effects.

We use `InMemoryReportStore` as a fake, `RecordingNotifier` as a spy, keep the real `PlainTextReportFormatter`, and use `Clock.fixed`.

Save the following in `ReportTests.java` in the same directory as `ReportExample.java`:

```java
import java.io.FileNotFoundException;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.HashMap;
import java.util.Map;

final class InMemoryReportStore implements ReportStore {
    private final Map<String, String> data = new HashMap<>();
    int saveCount;

    @Override
    public void save(String id, String content) {
        ReportIds.requireValid(id);
        data.put(id, content);
        saveCount++;
    }

    @Override
    public String load(String id) throws IOException {
        ReportIds.requireValid(id);
        if (!data.containsKey(id)) {
            throw new FileNotFoundException(id);
        }
        return data.get(id);
    }
}

final class RecordingNotifier implements ReportNotifier {
    int calls;
    String lastReportId;

    @Override
    public void reportSaved(String reportId) {
        calls++;
        lastReportId = reportId;
    }
}

public class ReportTests {
    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    static Clock fixedClock() {
        return Clock.fixed(
                Instant.parse("2026-01-02T00:00:00Z"),
                ZoneOffset.UTC);
    }

    static void unitTest() throws IOException {
        InMemoryReportStore fakeStore = new InMemoryReportStore();
        RecordingNotifier spyNotifier = new RecordingNotifier();

        // Keep the real formatter and deterministic clock; replace both I/O boundaries.
        ReportService service = new ReportService(
                new PlainTextReportFormatter(),
                fakeStore,
                spyNotifier,
                fixedClock());

        String expected = "Report: U1\nDate: 2026-01-02\nhello\n";
        String actual = service.generate("U1", "hello");

        check(expected.equals(actual), "Incorrect returned content");
        check(expected.equals(fakeStore.load("U1")),
                "Incorrect data sent to store");
        check(fakeStore.saveCount == 1, "Must save exactly once");
        check(spyNotifier.calls == 1
                        && "U1".equals(spyNotifier.lastReportId),
                "Must notify once for the right report");

        // Invalid ID is rejected before any side effects.
        boolean invalidRejected = false;
        try {
            service.generate("../escape", "bad");
        } catch (IllegalArgumentException expectedFailure) {
            invalidRejected = true;
        }
        check(invalidRejected, "Did not reject invalid ID");
        check(fakeStore.saveCount == 1 && spyNotifier.calls == 1,
                "Side effect occurred after validation failure");

        // Control I/O failure: notifier must not be called if save fails.
        ReportStore failingStore = new ReportStore() {
            @Override
            public void save(String id, String content)
                    throws IOException {
                throw new IOException("Simulated store failure");
            }

            @Override
            public String load(String id) throws IOException {
                throw new FileNotFoundException(id);
            }
        };

        RecordingNotifier notifierAfterFailure = new RecordingNotifier();
        ReportService failingService = new ReportService(
                new PlainTextReportFormatter(),
                failingStore,
                notifierAfterFailure,
                fixedClock());

        boolean saveFailureObserved = false;
        try {
            failingService.generate("FAIL", "body");
        } catch (IOException expectedFailure) {
            saveFailureObserved = true;
        }
        check(saveFailureObserved, "Did not propagate storage error");
        check(notifierAfterFailure.calls == 0,
                "Must not notify if save fails");

        System.out.println("UNIT PASS");
    }

    // A shared set of behaviors for every ReportStore implementation.
    static void storeContract(ReportStore store) throws IOException {
        store.save("CONTRACT", "first");
        check("first".equals(store.load("CONTRACT")),
                "Store did not read back saved content accurately");

        store.save("CONTRACT", "second");
        check("second".equals(store.load("CONTRACT")),
                "Store did not overwrite per example contract");

        boolean missingReported = false;
        try {
            store.load("MISSING");
        } catch (IOException expected) {
            missingReported = true;
        }
        check(missingReported,
                "Store must report an error when report does not exist");
    }

    static void contractAndFileIntegrationTest() throws IOException {
        // Contract test running on the fake.
        storeContract(new InMemoryReportStore());
        System.out.println("FAKE CONTRACT PASS");

        // A small integration test using the REAL FILE STORE.
        Path directory = Files.createTempDirectory("di-report-test-");
        try {
            FileReportStore actualStore = new FileReportStore(directory);
            storeContract(actualStore); // Same contract on the real implementation.

            RecordingNotifier spyNotifier = new RecordingNotifier();
            ReportService service = new ReportService(
                    new PlainTextReportFormatter(),
                    actualStore,
                    spyNotifier,
                    fixedClock());

            String expected = "Report: INT1\nDate: 2026-01-02\nbody\n";
            service.generate("INT1", "body");

            // Read directly from the filesystem, not just via the fake.
            String persisted = Files.readString(
                    directory.resolve("INT1.txt"),
                    StandardCharsets.UTF_8);
            check(expected.equals(persisted),
                    "Adapter did not write UTF-8 file properly");
            check(spyNotifier.calls == 1,
                    "Service did not notify after writing file");

            System.out.println("FILE INTEGRATION PASS");
        } finally {
            Files.deleteIfExists(directory.resolve("CONTRACT.txt"));
            Files.deleteIfExists(directory.resolve("INT1.txt"));
            Files.deleteIfExists(directory);
        }
    }

    public static void main(String[] args) throws IOException {
        unitTest();
        contractAndFileIntegrationTest();
        System.out.println("ALL PASS");
    }
}
```

Compile and run:

```bash
javac ReportExample.java ReportTests.java
java ReportTests
```

Expected output:

```text
UNIT PASS
FAKE CONTRACT PASS
FILE INTEGRATION PASS
ALL PASS
```

### 6.1. Why These Dependency Choices Make Sense

**In `unitTest()`:**

- The real formatter executes, so the test catches formatting bugs.
- The fixed clock eliminates dependence on the test execution date.
- The fake store captures content so the test can verify **what was requested to be saved** without touching the filesystem.
- The spy notifier checks intentional side effects.
- A failing store is constructed to exercise the **failure branch**; the notifier is expected not to run.

**In `contractAndFileIntegrationTest()`:**

- A single `storeContract` suite runs against both the **fake** and the **real file adapter**.
- When testing the file adapter, the test uses `Files.readString` to read the **real file on the filesystem**. This is the integration boundary that the unit test deliberately avoided.
- The notifier remains a spy because sending real notifications is **out of scope** for a file integration test.
- An isolated temporary directory is created and cleaned up in `finally`, avoiding reliance on pre-existing data or leaving shared files behind.

**What is not yet proved:** the test does not verify real email/HTTP, SQL databases, transactions, file permissions across operating systems, notification behavior when the notifier fails, or concurrency when multiple requests write the same report ID simultaneously. Separate tests are needed if those are production risks.

## 7. Contract Tests: How Close Does a Fake Behavior Need to Be?

An in-memory fake often differs from a real database or filesystem in critical ways:

- **Durability:** a `Map` loses data when the process exits; a database/file persists across restarts.
- **Transactions:** a fake may write immediately, whereas a database uses commit/rollback.
- **Unique constraints:** a database has unique keys, foreign keys, and isolation; a fake may not simulate them.
- **Ordering and consistency:** a SQL query without `ORDER BY` has no guaranteed order; Java collections may iterate differently.
- **Concurrency:** a `HashMap` fake is not thread-safe and does not simulate locking/transactions.
- **Error semantics:** a file may throw `NoSuchFileException`, a database another exception, while a fake might simply return `null`.

Therefore, a **contract test** confirms a shared set of behaviors that every implementation must satisfy. In the example, three behaviors are checked: **save then read back**, **overwrite on the same ID**, and **error on reading a missing ID**.

Still, the example's contract test **does not prove** every critical property of a production repository. A fuller contract might need to specify atomicity, duplicate-key errors, transactions, read ordering, `null` handling, concurrency, and large data. As requirements grow, add tests running against the **real adapter with realistic test infrastructure** rather than trying to reimplement an entire database inside a fake.

A sound rule: **the simpler the fake, the easier it is to understand—but every assumption from the fake that business logic depends on must be re-verified at the real boundary**.

## 8. Choosing Test Doubles to Test Errors and Rare Branches

Failures such as timeouts, database connection refusals, email send errors, or missing data are hard to reproduce safely on a live system. Stubs and fakes can simulate them to test **how the service reacts**:

```java
// A stub deliberately throwing an error to verify service logic.
ReportStore failingStore = new ReportStore() {
    public void save(String id, String data) throws IOException {
        throw new IOException("simulated failure");
    }

    public String load(String id) throws IOException {
        throw new FileNotFoundException(id);
    }
};
```

This is the pattern that appeared in the test above. An error produced by a stub **does not prove** the real adapter throws the exact same exception, status code, or timing. It only lets us verify behavior when receiving **an error type described in the contract**.

Cases commonly worth adding:

1. **Save failure:** do not send a notification; propagate or translate to an appropriate business error.
2. **Notification failure after save:** data is already persisted, yet notification fails; a consistent handling policy is needed.
3. **Formatting failure:** do not write invalid data and do not send a notification.
4. **Duplicate ID:** decide whether to overwrite or reject; fake and real adapters must obey the same rule.
5. **Request or task cancellation:** resources must be closed within their scope even when processing fails.

**Note:** in the example, saving and notifying are two independent side effects with no distributed transaction. Checking `notifier.calls == 0` when saving fails is valid for the current execution order, yet it **does not solve** the case where saving succeeds and sending fails. A real application may need an outbox, retries, idempotency, or an appropriate business state model.

## 9. Common Mistakes When Choosing Real vs. Double

### 9.1. Mocking Everything

If you mock formatters, business rules, and simple value objects, tests often prove only that a class invoked preprogrammed methods rather than proving real outcomes. Keep real implementations where behavior under test is **fast, deterministic, and I/O-free**.

### 9.2. Treating a Fake Database as SQL Verification

`InMemoryReportStore` does not execute migrations, SQL queries, transactions, or real database constraints. Maintain integration tests using the appropriate test database when those properties matter.

### 9.3. Using Production Services in Tests

Routine unit and integration tests should never spend real money, email real customers, or write to production databases. When an external system must be verified, use a sandbox, dedicated tenant/test account, synthetic data, and least-privilege credentials with clear cleanup and blast-radius limits.

### 9.4. Using `Thread.sleep` or Wall-Clock Time Everywhere

System clocks, schedulers, and networks make tests flaky. Inject `Clock`, a scheduler/fake executor, or a suitable abstraction to control time; reserve real integration tests for system-level timeouts, scheduling, and concurrency.

### 9.5. Sharing Fake State Between Tests

If a fake repository is a singleton shared across a suite, later tests can depend on state left by earlier tests. Each test should build its own object graph or reset state by clear rules. **Independence and repeatability** matter far more than saving a few `new` calls.

### 9.6. Testing Implementation Details Instead of Behavior

A test asserting that `formatter.format` is called exactly once can fail after a caching or optimization refactor, even when the report output is identical. Only assert call counts when that is a **business or performance requirement**. For a pure formatter, asserting on the formatted string is usually much more resilient.

### 9.7. Building an Overly Clever Fake

A fake trying to replicate every constraint, retry, lock, and protocol turns into a second implementation that is hard to maintain. If a fake gets too complex, trim the simulated logic; add contract tests and real integration tests instead of building a miniature database.

## 10. Scope, Ownership, and Resources in DI Testing

Choosing real vs. double is also a decision about **object lifecycles**.

| Dependency | Unit Test | Integration Test | What Must Be Cleaned Up |
| --- | --- | --- | --- |
| Plain Java formatter | Fresh real instance per test, or shared if immutable. | Real instance. | Usually no external resources. |
| In-memory fake repository | Fresh per test to avoid state leakage. | Used only if the repository is outside the integration target. | Drop references or reset state. |
| File/database adapter | Usually replaced by a fake. | Real adapter inside an isolated/temp environment. | Files, transactions, connections, containers, or test data. |
| HTTP/email adapter | Spy/stub/fake. | Real against a sandbox or test server when integration path is in scope. | Clients, sockets, in-flight requests, test data. |
| Clock and scheduler | `Clock.fixed`, virtual clock/scheduler as appropriate. | Real or controlled according to test goal. | Executors/threads if any. |

A test fixture can serve as its own **dedicated composition root**: it creates real or fake dependencies, wires the service, and takes responsibility for cleanup. Never let a business service close a shared client on its own just because a test happened to construct it.

For `AutoCloseable` resources, use `try-with-resources` when ownership is clear. For filesystem test data, use dedicated temporary directories, valid filenames, and cleanup in `finally`. For databases, use transaction rollbacks or isolated schemas/instances per system contract—never assume every DDL statement or external operation can be rolled back.

**Real application scopes must still be tested:** if a singleton holds request state or a non-thread-safe fake is accessed concurrently, sequential tests with fakes will miss those bugs. Write concurrency and integration tests when real use cases share dependencies across concurrent requests or jobs.

## 11. Designing a Balanced Test Suite

A practical strategy is placing tests at different boundaries rather than forcing one test to prove everything:

```text
Many unit tests
   - fast, deterministic
   - keep rules/formatters real, fake I/O
             |
             v
Contract + component tests
   - verify implementations obey the same contract
   - verify collaboration within a component
             |
             v
Selective integration tests
   - real files/databases/HTTP/queues in test environments
   - verify wiring, serialization, transactions, lifecycle
             |
             v
A few critical E2E flows
   - confirm end-to-end paths and deployment configuration
   - run in a safe, isolated environment
```

This describes how to allocate effort, **not a fixed numerical test ratio**. High-risk changes in infrastructure adapters may warrant more integration tests. Pure calculation rules are usually well covered by fast unit tests across edge cases.

Before adding a mock or using a real adapter, ask:

- **What is the object under verification?** A service, an adapter, a contract, or an entire flow?
- **Which behavior must run for real for this test to have value?** Computation, mapping, SQL, HTTP, persistence, or configuration?
- **Which side effects must be avoided?** Production data, money, emails, shared infrastructure.
- **Are nondeterministic inputs controlled?** Time, randomness, schedulers, network, and iteration order.
- **Who owns test data and resources?** Are they isolated and cleaned up even if the test fails?
- **If the fake diverges from the real implementation, which test catches it?** Are there contract/integration tests covering key assumptions?

## 12. Hands-On Exercises

**Context:** `CheckoutService` has four dependencies: `TaxCalculator` (pure Java tax computation), `OrderRepository` (saves orders to a database), `PaymentGateway` (calls a payment system), and `Clock` (provides time). The requirement is never to charge real money in regular tests.

1. **Build a selection table:** for unit tests, component tests, integration tests, and E2E tests, which dependencies should be real vs. doubles? Explain using the boundary being verified, not just the test label.
2. **Write a unit test:** use a real `TaxCalculator`, a fake `OrderRepository`, a spy `PaymentGateway`, and a fixed clock; verify the calculated total and required calls.
3. **Simulate a failure:** make the repository throw an exception. State the side-effect ordering to check and the difference between “tested the error branch” and “guaranteed real transactions.”
4. **Design a contract test:** define the `OrderRepository` invariants that both the fake and SQL adapter must uphold—such as save/load, duplicate IDs, and not-found errors—and add a real-database integration test for transactions/concurrency.
5. **Plan an integration test for the payment adapter:** use a controlled sandbox/test server without hitting production; test request mapping, authentication, timeouts, and error responses without leaking secrets into logs.
6. **Manage lifecycle:** specify who creates and closes the database connection pool, clients, and transactions, and how tests isolate multiple cases.
7. **Analyze a weak test:** if a unit test mocks `TaxCalculator` as well and asserts that `CheckoutService` calls `calculateTax` once, what kinds of bugs does it miss?
8. **Analyze a false-green test:** if a fake repository permits two orders with the same ID while the production database has a unique constraint, where can the system break? Propose a test that exposes the discrepancy.

**Reference hints:** Pure `TaxCalculator` should typically stay real in unit tests; `Clock.fixed` keeps time deterministic. Repositories and gateways are normally replaced by fakes/stubs/spies in unit tests, while SQL and payment protocols need dedicated integration tests when those risks matter. Critical E2E flows should run with realistic configuration in a safe test environment. Contract tests catch semantic drift in fakes, yet do not replace real transaction and concurrency checks.

**Key takeaway:** DI lets the same business class receive **real dependencies or test doubles** according to each test's composition root. Choose based on **the scope and behavior you want to prove**, not out of a habit to “mock everything” or “keep everything real.” Unit tests focus on fast, deterministic logic; contract tests protect abstraction semantics; integration/E2E tests verify essential real-world boundaries. Always manage scopes, lifecycles, and test data clearly before moving from plain Java to a DI container.

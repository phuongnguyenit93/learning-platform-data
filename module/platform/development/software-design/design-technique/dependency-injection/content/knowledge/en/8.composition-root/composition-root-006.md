# Plugging Infrastructure Adapters into Business Ports

An application might store data in files today, switch to a database tomorrow, or call an external API when deployed in a different environment. If a business class creates `FileWriter`, `DataSource`, or an HTTP client itself, every infrastructure change forces changes inside the business class.

In **Dependency Injection (DI)**, we define **ports** according to business needs, write **infrastructure adapters** to implement those ports, and then **wire** objects together at a centralized initialization point called the **composition root**. This organization demonstrates **Inversion of Control (IoC)**: business logic decides what capabilities it requires, while the outside decides which concrete objects supply those capabilities.

This lesson belongs to the **Composition Root** chapter of the **DEPENDENCY_INJECTION** module. We will practice in plain Java using constructor injection, define dependency ownership and lifecycles, and test with fakes before considering a DI container.

## 1. What Do Ports, Adapters, and the Composition Root Do?

Suppose a reservation application handles **creating a booking and sending a notification**. Business logic only needs two capabilities:

- Persist a newly created booking.
- Send a notification once the booking has been persisted successfully in the storage layer.

Business logic does not need to know whether data is written to a file, a database, or a cloud service. Nor does it need to know whether notifications travel through the console, email, or a message queue.

| Component | Responsibility | Example |
| --- | --- | --- |
| **Port** | Describes the operations and contract needed by business logic | `BookingRepository.save(...)`, `BookingNotifier.bookingCreated(...)` |
| **Business class** | Orchestrates rules and invokes ports | `BookingService.create(...)` |
| **Infrastructure adapter** | Implements a port using concrete technology | `FileBookingRepository`, `ConsoleBookingNotifier` |
| **Composition root** | Selects adapters, creates instances, passes them to services, and arranges lifecycles | `BookingApp.main(...)` |

Dependency diagram among **types in source code**:

```mermaid
flowchart TB
    Root["Composition root<br/>BookingApp.main"]
    Service["BookingService<br/>business logic"]
    RepoPort["BookingRepository<br/>port"]
    NotifyPort["BookingNotifier<br/>port"]
    FileAdapter["FileBookingRepository<br/>infrastructure adapter"]
    ConsoleAdapter["ConsoleBookingNotifier<br/>infrastructure adapter"]
    FileSystem["File system"]
    Console["Console"]

    Service -->|"uses API"| RepoPort
    Service -->|"uses API"| NotifyPort
    FileAdapter -.->|"implements"| RepoPort
    ConsoleAdapter -.->|"implements"| NotifyPort
    FileAdapter --> FileSystem
    ConsoleAdapter --> Console

    Root -->|"new and inject"| Service
    Root -->|"new"| FileAdapter
    Root -->|"new"| ConsoleAdapter
```

**Important dependency direction:** `BookingService` source code knows the ports, but **never imports or calls constructors of adapters**. Adapter code knows the port types in order to implement them. The composition root is allowed to know both services and adapters because its exact job is connecting them.

There is no contradiction between these two facts:

- **At the type level:** `BookingService` depends on the `BookingRepository` interface.
- **At runtime:** a `BookingService` object holds a reference to an externally created `FileBookingRepository` instance.

A port does not create an adapter on its own. Nor does writing `implements BookingRepository` inject a dependency automatically. Actual **wiring** must be performed by code or a container.

## 2. Start from the Ports Needed by Business Logic

A common design mistake is creating an interface simply by copying the technical API of the library currently in use:

```java
// Not ideal for a business port:
interface BookingRepository {
    java.sql.ResultSet executeQuery(String sql)
            throws java.sql.SQLException;
}
```

This interface still forces the service to understand JDBC and SQL. Even though the business class does not `new` a database client itself, it remains coupled to infrastructure via **data types and exceptions**.

Design ports in the language of the business task:

```java
interface BookingRepository {
    void save(Booking booking);
}

interface BookingNotifier {
    void bookingCreated(Booking booking);
}
```

These two contracts separate concerns:

- `save(Booking)` describes **saving** a booking; it does not promise whether data lives in a file, RAM, or a database.
- `bookingCreated(Booking)` describes **sending a notification**; it makes no mention of SMTP or HTTP clients.
- The `Booking` type belongs to the application model, not a `ResultSet` or an external vendor DTO.
- Contracts should explain when `save` reports errors, when `bookingCreated` may fail, and the nature of side effects.

In large applications, ports are typically defined in a module/layer close to the **consumer** or business layer that needs them, so infrastructure depends inward on abstractions. Ports do not all have to sit inside a package literally named `port`; what matters is **contract ownership and dependency direction**.

## 3. Complete Plain Java Example: File Storage and Notification

To make copying and running easy, the example places classes as nested types in a single file. When building a real project, split services, ports, adapters, and the composition root into packages/modules by responsibility.

Create `BookingApp.java`:

```java
import java.io.BufferedWriter;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.Objects;

public class BookingApp {

    // Business data, independent of persistence mechanism.
    static final class Booking {
        private final String id;
        private final String email;

        Booking(String id, String email) {
            this.id = Objects.requireNonNull(id, "id");
            this.email = Objects.requireNonNull(email, "email");
        }

        String getId() {
            return id;
        }

        String getEmail() {
            return email;
        }
    }

    // Ports needed by business logic.
    interface BookingRepository {
        void save(Booking booking);
    }

    interface BookingNotifier {
        void bookingCreated(Booking booking);
    }

    // Stable error type at the storage boundary.
    static final class BookingStorageException extends RuntimeException {
        BookingStorageException(String message, Throwable cause) {
            super(message, cause);
        }
    }

    // Business class: unaware of File, Path, JDBC, or console.
    static final class BookingService {
        private final BookingRepository repository;
        private final BookingNotifier notifier;

        BookingService(BookingRepository repository, BookingNotifier notifier) {
            this.repository =
                    Objects.requireNonNull(repository, "repository");
            this.notifier = Objects.requireNonNull(notifier, "notifier");
        }

        Booking create(String id, String email) {
            // Simple constraint so tab-delimited demo storage stays safe.
            if (invalid(id) || invalid(email)) {
                throw new IllegalArgumentException(
                        "id and email must be nonblank without tabs/newlines");
            }

            Booking booking = new Booking(id, email);
            repository.save(booking);
            notifier.bookingCreated(booking);
            return booking;
        }

        private static boolean invalid(String value) {
            return value == null || value.isBlank()
                    || value.indexOf('\t') >= 0
                    || value.indexOf('\r') >= 0
                    || value.indexOf('\n') >= 0;
        }
    }

    // Infrastructure adapter 1: writes UTF-8 file, one line of ID + TAB + email.
    static final class FileBookingRepository
            implements BookingRepository, AutoCloseable {

        private final BufferedWriter writer;

        FileBookingRepository(Path file) throws IOException {
            writer = Files.newBufferedWriter(
                    file,
                    StandardCharsets.UTF_8,
                    StandardOpenOption.CREATE,
                    StandardOpenOption.APPEND
            );
        }

        @Override
        public void save(Booking booking) {
            try {
                writer.write(booking.getId());
                writer.write('\t');
                writer.write(booking.getEmail());
                writer.newLine();
                writer.flush();
            } catch (IOException cause) {
                throw new BookingStorageException(
                        "Could not save booking", cause);
            }
        }

        @Override
        public void close() throws IOException {
            writer.close();
        }
    }

    // Infrastructure adapter 2: prints notification to console.
    static final class ConsoleBookingNotifier implements BookingNotifier {
        @Override
        public void bookingCreated(Booking booking) {
            System.out.println(
                    "Booking notification: " + booking.getId()
                            + " -> " + booking.getEmail());
        }
    }

    public static void main(String[] args) throws IOException {
        // COMPOSITION ROOT: select adapters and manage lifecycles.
        Path storage = Path.of("bookings.tsv");

        try (FileBookingRepository repository =
                new FileBookingRepository(storage)) {
            BookingNotifier notifier = new ConsoleBookingNotifier();

            // Constructor injection: service receives only ports.
            BookingService service = new BookingService(repository, notifier);

            service.create("B-001", "reader@example.test");
        } // Repository is closed after service finishes using it.
    }
}
```

Run with **JDK 11 or later**:

```bash
javac BookingApp.java
java BookingApp
```

Console displays:

```text
Booking notification: B-001 -> reader@example.test
```

The file `bookings.tsv` is created in the working directory (if not present) and receives a line like:

```text
B-001	reader@example.test
```

Running multiple times appends lines because the adapter opens the file with `CREATE` and `APPEND`. This example teaches wiring and is **not a production storage engine**: it lacks duplicate ID checks, transaction support, concurrent write protection, partial-write recovery, or reliable notification delivery.

### 3.1. Role of Each Piece of Code

**`BookingRepository` and `BookingNotifier` are ports.** They express the two capabilities business logic needs. There are no `java.nio.file` imports or email-library dependencies inside the ports.

**`BookingService` is the consumer.** Both dependencies are declared in its constructor; the service has no `new FileBookingRepository(...)` or `BookingRegistry.getInstance()` call. Therefore, adapters can be swapped without editing `create`.

**`FileBookingRepository` is an adapter.** It translates port calls `save(Booking)` into file writes via `BufferedWriter`. If an `IOException` occurs, the adapter wraps it in `BookingStorageException` while preserving `cause`. Consuming logic does not need to know file-API exceptions.

**`ConsoleBookingNotifier` is another adapter.** The same `BookingNotifier` port can be implemented via email, HTTP, or a message queue in a real application.

**`BookingApp.main` is the composition root.** It selects `FileBookingRepository` and `ConsoleBookingNotifier`, constructs one instance of each adapter, passes them via constructor, and manages when the file is closed.

### 3.2. Object Graph at Runtime

After assembly, the key references are:

```mermaid
flowchart LR
    Main["main / composition root"]
    Service["service#1<br/>BookingService"]
    Repo["repository#1<br/>FileBookingRepository"]
    Notifier["notifier#1<br/>ConsoleBookingNotifier"]
    Writer["writer#1<br/>BufferedWriter"]

    Main -->|"creates, holds, manages"| Service
    Main -->|"creates, closes"| Repo
    Main -->|"creates"| Notifier
    Service -->|"repository field"| Repo
    Service -->|"notifier field"| Notifier
    Repo -->|"writer field"| Writer
```

`BookingService` holds a reference to a **concrete object** while still compiling against an **interface type**. `FileBookingRepository` owns the writer and exposes `close()` so the root can close it at the right time. The service only sees `BookingRepository.save` and is not responsible for closing the repository itself.

## 4. "Plugging Adapters into Ports" Means Wiring at the Composition Root

The core of DI sits in these lines:

```java
FileBookingRepository repository = new FileBookingRepository(storage);
BookingNotifier notifier = new ConsoleBookingNotifier();
BookingService service = new BookingService(repository, notifier);
```

- The first line **creates a concrete infrastructure implementation**.
- The next line creates the notification adapter.
- The last line **passes concrete objects into port-typed parameters** of the constructor.

There is no "magic" registration inside an interface. Java allows passing `FileBookingRepository` to a parameter of type `BookingRepository` because the adapter **implements** the port. However, **no instance is ever created automatically merely via `implements`**.

In a system with many classes, the composition root connects an **object graph**. For example:

```java
// Illustrative example as the application grows an orchestration layer.
BookingRepository repository = createRepository(config);
BookingNotifier notifier = createNotifier(config);

BookingService service = new BookingService(repository, notifier);
BookingController controller = new BookingController(service);
ApplicationServer server = new ApplicationServer(controller);
```

*This is a code sketch and is not part of the runnable `BookingApp.java` file above; `config`, controller, and server classes are illustrative components.*

The composition root usually sits near the application's **entry point**: `main`, web server bootstrap, CLI initialization, or where a request/scope starts. In a large application there may be a main root and smaller nested creation boundaries. What to preserve is that **implementation choices are intentionally centralized**, rather than scattered across business classes.

### Avoid Creating Adapters Inside Business Classes

The snippet below hardwires infrastructure into business code:

```java
final class TightlyCoupledBookingService {
    void create(/* ... */) throws java.io.IOException {
        // Service chooses technology and when to open resources itself:
        var repository = new FileBookingRepository(
                java.nio.file.Path.of("bookings.tsv"));
        // ...
    }
}
```

Here, the service must know the infrastructure class name, file path, and how to instantiate the resource. It must also handle closing the resource properly or risk leaks if `close()` is forgotten. Swapping the repository to JDBC or a fake requires modifying the service itself. The snippet above is intentionally **incomplete** regarding closing; it illustrates the ownership issue when consumers instantiate resources themselves.

The fix is for the service to **accept interfaces** and for the composition root to **supply implementations**, as shown in the complete example in Section 3.

## 5. Package/Module Layout to Enforce Dependency Direction

In the learning file, all classes sit together for simple compilation. A real project should reflect boundaries directly in its code structure. One possible layout is:

```text
src/main/java/com/example/booking/
├── app/
│   ├── Booking.java
│   ├── BookingService.java
│   └── port/
│       ├── BookingRepository.java
│       └── BookingNotifier.java
├── infrastructure/
│   ├── file/FileBookingRepository.java
│   └── notification/ConsoleBookingNotifier.java
└── bootstrap/
    └── Main.java
```

Desired dependency rules:

- `app.BookingService` uses `app.port.BookingRepository` and `app.port.BookingNotifier`.
- Adapters in `infrastructure` import the ports and business types needed to implement them.
- `bootstrap.Main` knows both services and adapters in order to instantiate them.
- Package `app` does not import from `infrastructure`.

Separate Java modules are not strictly required for every package. However, as projects grow, splitting build modules and enforcing dependency rules prevents reverse imports more reliably than documented conventions alone.

**Source-code dependency direction** differs from **runtime call direction**. At runtime, `BookingService` invokes methods on a `FileBookingRepository` instance; that does not require `BookingService`'s source code to import the concrete class name.

## 6. Swapping Adapters Simply by Changing Wiring

Suppose we want to store bookings in memory during test runs; we can supply another adapter:

```java
// Example added inside BookingApp for learning purposes.
static final class InMemoryBookingRepository implements BookingRepository {
    private final java.util.List<Booking> saved =
            new java.util.ArrayList<>();

    @Override
    public void save(Booking booking) {
        saved.add(booking);
    }

    java.util.List<Booking> snapshot() {
        return java.util.List.copyOf(saved);
    }
}
```

The composition root changes to:

```java
BookingRepository repository = new InMemoryBookingRepository();
BookingNotifier notifier = new ConsoleBookingNotifier();
BookingService service = new BookingService(repository, notifier);

service.create("B-002", "reader@example.test");
```

**`BookingService` code does not change.** The new adapter satisfies `BookingRepository` and can step right into the constructor parameter slot. That is the payoff of **consumer-defined ports, contract-fulfilling adapters, and composition-root instance selection**.

This does not mean adapters may behave arbitrarily differently. If the port promises that a failed `save` throws an error instead of silently dropping data, every adapter must obey that promise. If an in-memory adapter ignores duplicate-ID rules enforced by a database, tests using only fakes can create a false sense of safety. Contract tests or integration tests are needed to verify real adapters.

### Selecting Implementations Based on Configuration

When multiple adapters exist, you can extract a method in the bootstrap region:

```java
// Illustrative bootstrap code, not part of the runnable example in Section 3.
BookingRepository createRepository(AppConfig config) {
    if (config.isLocalDemo()) {
        return new InMemoryBookingRepository();
    }
    return new JdbcBookingRepository(config.dataSource());
}
```

`AppConfig` and `JdbcBookingRepository` illustrate extension and are not defined in the standalone runnable file. Ensure configuration sources are validated early; if config is invalid, the application should fail clearly during **startup** rather than waiting until a request arrives.

If an implementation holds closeable resources, the `BookingRepository` return type **does not express ownership by itself**. The root must keep a separate handle/lifecycle manager, or design a bootstrap structure holding both the service and resources for later closing. Do not force every business port to extend `AutoCloseable` simply because one concrete adapter holds resources.

## 7. Testing Services with Fakes Through the Same Ports

You do not need to open files or send real notifications to test `BookingService`'s execution order. Provide fakes implementing the ports via the constructor.

Create `BookingAppTest.java` in the same directory as `BookingApp.java`:

```java
import java.util.ArrayList;
import java.util.List;

public class BookingAppTest {

    static final class RecordingRepository
            implements BookingApp.BookingRepository {
        private final List<String> calls;
        BookingApp.Booking saved;

        RecordingRepository(List<String> calls) {
            this.calls = calls;
        }

        @Override
        public void save(BookingApp.Booking booking) {
            calls.add("save");
            saved = booking;
        }
    }

    static final class RecordingNotifier
            implements BookingApp.BookingNotifier {
        private final List<String> calls;
        BookingApp.Booking notified;

        RecordingNotifier(List<String> calls) {
            this.calls = calls;
        }

        @Override
        public void bookingCreated(BookingApp.Booking booking) {
            calls.add("notify");
            notified = booking;
        }
    }

    public static void main(String[] args) {
        List<String> calls = new ArrayList<>();
        RecordingRepository repository = new RecordingRepository(calls);
        RecordingNotifier notifier = new RecordingNotifier(calls);

        BookingApp.BookingService service =
                new BookingApp.BookingService(repository, notifier);

        BookingApp.Booking created =
                service.create("B-200", "test@example.test");

        if (!List.of("save", "notify").equals(calls)
                || repository.saved != created
                || notifier.notified != created
                || !"B-200".equals(created.getId())) {
            throw new AssertionError("Incorrect service/port interaction");
        }

        // If saving fails, notification must not proceed.
        List<String> failedCalls = new ArrayList<>();
        BookingApp.BookingRepository failingRepository = booking -> {
            failedCalls.add("save-failed");
            throw new BookingApp.BookingStorageException(
                    "storage unavailable",
                    new java.io.IOException("simulated I/O error"));
        };
        BookingApp.BookingNotifier accidentalNotifier =
                booking -> failedCalls.add("unexpected-notify");

        try {
            new BookingApp.BookingService(
                    failingRepository, accidentalNotifier)
                    .create("B-201", "test@example.test");
            throw new AssertionError("Expected storage failure");
        } catch (BookingApp.BookingStorageException expected) {
            if (!List.of("save-failed").equals(failedCalls)) {
                throw new AssertionError("Notifier ran after storage failure");
            }
        }

        System.out.println("PASS");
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
PASS
```

This test verifies **boundary behavior**: the service invokes the repository before the notifier, passes the same `Booking` object, and stops notification if saving throws an exception. Because the service uses only ports, fakes do not have to subclass or tamper with `FileBookingRepository`.

This is a business-layer unit test; it does not confirm that the file adapter writes data properly in all conditions. A real application still needs integration tests for file/JDBC/HTTP adapters, error contracts, resource closing, and concurrent execution behavior.

## 8. The Composition Root Manages Adapter Scope and Lifecycle

The question "which adapter plugs into which port?" must go hand in hand with "**how long does that object live?**" Even without a DI container, the composition root must still decide when to instantiate fresh objects, share them, and close them.

| Adapter characteristic | Typical suitable wiring | What to safeguard |
| --- | --- | --- |
| Immutable config, service with no mutable state | Can be shared for the application lifetime | Verify thread safety if used concurrently |
| Shared HTTP client or connection pool | Root creates one instance and manages closing at app shutdown | Do not close while requests are still using it |
| Object holding per-request state | Create within request scope and pass to consumers in that scope | Avoid letting singletons hold short-lived dependencies |
| Transaction or stream used for one operation | Factory/operation creates and closes within the operation's scope | Do not reuse after closing |
| Fakes in unit tests | Create fresh per test when state isolation is needed | Tests must not affect one another |

The main example uses:

```java
try (FileBookingRepository repository =
        new FileBookingRepository(Path.of("bookings.tsv"))) {
    BookingService service = new BookingService(
            repository, new ConsoleBookingNotifier());
    service.create("B-001", "reader@example.test");
}
```

The composition root **owns** `FileBookingRepository` and closes it via `try-with-resources`. `BookingService` merely borrows the `BookingRepository` interface to call `save`. Passing an object through a constructor does not automatically transfer ownership to the service.

When sharing a long-lived adapter across multiple services, ensure the adapter supports concurrent use if the program has multiple threads. `BufferedWriter` in the example **is not equipped with locking or transactions suitable for multithreading**; do not use this demo adapter as a concurrent store in a real server.

### When Dependencies Must Be Created Per Operation

Not every resource is created at startup. A service can accept an injected **factory port** and request resources during each operation:

```java
interface ExportTargetFactory {
    java.io.OutputStream open(String name) throws java.io.IOException;
}

final class ExportService {
    private final ExportTargetFactory targets;

    ExportService(ExportTargetFactory targets) {
        this.targets = java.util.Objects.requireNonNull(targets);
    }

    void write(String name, byte[] data) throws java.io.IOException {
        // Contract: caller owns the returned stream and must close it.
        try (java.io.OutputStream out = targets.open(name)) {
            out.write(data);
        }
    }
}
```

The composition root decides the implementation of `ExportTargetFactory`; the service knows only the contract. Calling `open` inside the service method does not break DI, because **the decision of how to open streams** still resides in the supplied adapter. The factory contract must state clearly who owns the returned stream.

This is how you avoid a singleton holding a dependency valid for only one request (**captive dependency**), or opening a batch of resources prematurely before they are needed.

## 9. Distinguishing Adapter Errors from Business Outcomes

A good port must cover error semantics, not just Java method signatures.

In the main example, `BookingRepository.save` can throw `BookingStorageException` when writing to the file fails. The adapter keeps `IOException` as `cause` for diagnostics, while the service does not depend directly on file exception types.

Consider a trickier scenario:

1. `repository.save(booking)` succeeds.
2. `notifier.bookingCreated(booking)` fails.

At that moment, **the data has been persisted, yet the notification has not been sent**. Two consecutive calls do not automatically form a single atomic transaction just because they run back to back. If the service retries from the start, it may create duplicates; if the caller believes the entire operation failed or succeeded, notifications may be lost.

For real systems, define explicit contracts and consistency policies:

- Should bookings be guaranteed saved only once via ID/idempotency key?
- Must notification be synchronous with booking creation, or can it be sent asynchronously later?
- If sending fails, is there a retry mechanism, queue, or **transactional outbox** for safe replay?
- Can the adapter confirm the save failed, or is the outcome indeterminate due to a timeout?

Do not catch every exception and return "success," or convert infrastructure failures into "not found." **The composition root chooses implementations**, while **port contracts and business logic define the meaning of results and failures**.

## 10. Common Wiring Mistakes

| Sign | Problem | Corrective direction |
| --- | --- | --- |
| `BookingService` calls `new FileBookingRepository(...)` | Business logic coupled to infrastructure and resource ownership | Move `new` to composition root, inject `BookingRepository` |
| Port returns `ResultSet` or accepts SQL | Port leaks infrastructure API, consumer cannot easily swap adapters | Use domain types and operations matching consumer needs |
| Adapter has `implements` but nowhere is it instantiated | No real instance available for service to use | Write explicit wiring in bootstrap/root |
| Root creates repository without closing pool/writer | Resource leaks or improper shutdown order | Define owner, use `try-with-resources` or shutdown hooks |
| Root closes adapter while service is still running | Service holds references to expired-lifecycle resources | Align owner scope with all consumers |
| Recreating expensive HTTP clients/pools on every call | High creation cost, hard to manage connections | Consider sharing clients at an appropriate scope |
| Singleton holds a per-request adapter | Retains stale request state or expired resources | Inject factory/provider or pass dependency per operation |
| Using static singletons / service locators inside business code | Dependencies and configuration are hidden from constructor | Explicit constructor/method injection |
| Fake adapter ignores port rules | Tests with fakes pass while real adapters fail | Use contract tests and integration tests |
| Root knows all business logic and contains business rules | Bootstrap bloats, hard to change and test | Root handles config/wiring only; rules live in services/domain |

The opposite mistake is forcing **every** `new` statement into the composition root. Data objects or small internal buffers like `new ArrayList<>()` inside methods are normal implementation details. What belongs in configuration/wiring are **collaborators** that business logic needs to swap, share, lifecycle-manage, or test independently.

## 11. Process for Designing a Port and Plugging In an Adapter

When integrating a new dependency, you can proceed in this order:

1. **Identify the business need.** Does the service want to "save a booking," "find a customer," "send a notification," or "get the current time"? Name operations after that need.
2. **Define the port on the consumer side.** Choose business-meaningful parameters and return types; specify missing data, errors, and resource responsibilities.
3. **Pass the port into the constructor.** The service accepts the abstraction and never looks up implementations itself.
4. **Write the adapter.** The adapter maps port operations to files/DB/HTTP, translating data and infrastructure errors appropriately.
5. **Wire at the composition root.** Instantiate adapters with environment-appropriate configuration, pass instances via constructor, and define scope and closing locations.
6. **Test in plain Java.** Fake ports to test service logic; test adapters separately to verify contracts and infrastructure interactions.
7. **Scale when needed.** When introducing a DI container, move creation/registration and scope management into container configuration; keep dependency direction and business contracts unchanged.

### Exercise 1 — Swap Infrastructure Without Editing Business Logic

Write `NoOpBookingNotifier` implementing `BookingNotifier` that prints no notifications. Replace `ConsoleBookingNotifier` with the new adapter in `main`. Verify `BookingService` remains completely unchanged.

**What to observe:** the root changes implementations, while `create` needs only the port.

### Exercise 2 — Identify Ownership

Suppose `FileBookingRepository` is injected into both `BookingService` and a `ReportingService`. If `BookingService` calls `close()` itself after every `create` call, what risk occurs?

**Hint:** the service is not the owner of a shared resource. The root must close it only after **all consumers** are done using the repository.

### Exercise 3 — Handle Failures Across Two Ports

Create a `BookingNotifier` that always throws an exception. Run `BookingService.create` with the file-writing repository and observe the state of persisted data. Propose how to ensure reliable notification once saving has succeeded.

**Hint:** examine the difference between "save succeeded, notify failed" and "nothing saved"; consider an outbox, idempotency, or a controlled retry workflow.

### Exercise 4 — Spot Reverse Dependencies

In a sample project, inspect `BookingService`'s imports. If you see an import from `infrastructure.file` or a call to `GatewayRegistry.get()`, describe where responsibilities are mixed and propose the corresponding port and wiring.

## 12. Key Takeaways

**Plugging infrastructure adapters into business ports** is a three-part process working together: **business logic defines ports**, **infrastructure implements ports**, and the **composition root creates and passes concrete adapters into consumers**. Constructor injection makes these relationships explicit, while IoC keeps business classes from deciding how dependencies are created and wired.

The composition root is also the right place to decide sharing scopes and manage the lifecycle of shared dependencies. Using fakes, plain Java suffices to test business logic against contracts; later, a DI container can automate assembly without changing the meaning of ports or dependency direction.

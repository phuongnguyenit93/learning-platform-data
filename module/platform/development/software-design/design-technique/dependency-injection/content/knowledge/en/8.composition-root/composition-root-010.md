# Keeping the Path from Entry Point to Dependencies Traceable

In a Java application, a request may begin in `main(...)`, an HTTP controller, or a message consumer. From that entry point, the execution flow passes through services, repositories, and infrastructure components. When an error occurs, a developer needs to answer: **which service does the entry point use, which implementation did the service receive, where was that implementation created, and what is the lifecycle of the dependencies behind it?**

The **composition root** makes those answers clear. It is the place where collaborators are instantiated and connected into an object graph. With **Dependency Injection (DI)**, business classes declare their needs through constructors; with **Inversion of Control (IoC)**, creation and implementation choices move to the assembly point. When connections are structured cleanly, we can trace from the **application entry point** to the **actual dependencies in use** without hunting for object-creation statements scattered throughout business code.

This lesson belongs to the **Composition Root** chapter. We will learn how to keep dependency paths traceable, wire manually in plain Java, place configuration and scopes in the right spots, test a flow across multiple layers, and see what to preserve when migrating to a DI container.

## 1. What Does "Traceable" Mean?

Consider a booking application:

```mermaid
flowchart LR
    Entry["BookingEndpoint"] --> Service["BookingService"]
    Service --> Repo["BookingRepository"]
    Service --> Audit["AuditSink"]
    Service --> Clock["Clock"]
    Repo --> File["FileBookingRepository"]
    Repo --> Memory["MemoryBookingRepository"]
```

The graph above shows that `BookingService` knows the **contracts** `BookingRepository`, `AuditSink`, and `Clock`. It **does not tell us** which repository was chosen in a particular run. To trace a running application accurately, we must also look at the assembly point:

```mermaid
flowchart TD
    Main["TraceableBookingApp.main"] --> Root["CompositionRoot.build(mode)"]
    Root --> Choose{"mode"}
    Choose -->|"memory"| Mem["new MemoryBookingRepository()"]
    Choose -->|"file"| File["new FileBookingRepository(path)"]
    Root --> Audit["new ConsoleAuditSink()"]
    Root --> Clock["Clock.systemUTC()"]
    Mem --> Assemble["CompositionRoot.assemble(...)"]
    File --> Assemble
    Audit --> Assemble
    Clock --> Assemble
    Assemble --> Service["new BookingService(repo, audit, clock)"]
    Service --> Endpoint["new BookingEndpoint(service)"]
    Endpoint --> Handle["endpoint.handleCreate(...)"]
```

There are **three distinct paths to separate**:

| Path type | Question answered | Example |
| --- | --- | --- |
| **Static dependency path** | Which roles or types does a class need? | `BookingService → BookingRepository` |
| **Startup assembly path** | Who creates instances, picks implementations, and connects them? | `main → CompositionRoot → FileBookingRepository → BookingService` |
| **Runtime call path** | Which methods did a specific request actually run through? | `BookingEndpoint.handleCreate → BookingService.create → repository.save` |

A static diagram shows *possible dependencies*; an assembly diagram shows *which objects were actually configured*; a runtime trace shows *which calls actually occurred*. Having a repository wired in does not mean every request calls `save`. Conversely, when a service calls `save` through an interface, you need to know which concrete instance was injected to investigate bugs in the implementation class.

**Traceability** does not mean an automated tool displaying the entire graph. It is a design property: a reader can follow named connections, constructors, and implementation-selection sites to explain what the system is using.

## 2. Keeping a Clear Path from Entry Point to Collaborators

Suppose the program starts via `TraceableBookingApp.main(...)`. An easy-to-follow path should be structured as:

1. **Entry point** reads startup arguments and invokes the graph-building function.
2. **Composition root** chooses implementations per configuration and creates lower-level dependencies.
3. **Composition root** passes objects into constructors of services and then endpoints.
4. **Endpoint** calls only the service; **service** calls only its dependency contracts.
5. **Infrastructure objects** perform saving, sending notifications, or accessing resources.

Crucially, never force a service to "find" a repository via a global registry or read environment variables to choose an adapter. When dependencies are passed through constructors, every edge has an explicit declaration site in code and a provisioning site in the composition root.

A short dependency chain is not always better. For example, `Endpoint → Service → Repository → DatabaseClient` has four layers yet remains easy to understand if each layer has a clear responsibility. Conversely, `Service → GlobalRegistry.get(...)` looks short, yet hides configuration sites and multiple indirect dependencies.

## 3. Plain Java Example: Wiring from the Entry Point

Let us build a small application supporting two ways to save bookings: in memory or appending to a file. Main components:

- `BookingEndpoint` is the entry point for a booking creation operation.
- `BookingService` validates data, constructs a booking, saves it, and records an audit event.
- `BookingRepository` and `AuditSink` are two service contracts; `Clock` supplies timestamps.
- `MemoryBookingRepository` and `FileBookingRepository` are two implementations selectable at startup.
- `CompositionRoot` chooses, creates, and wires dependencies into a ready-to-use `BookingEndpoint`.

To stay focused on DI, the example uses console for auditing and a simple text file for storage. It does not provide transactions, concurrency-safe writes, or duplicate-record prevention like a production system.

Create `TraceableBookingApp.java`:

```java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.nio.file.StandardOpenOption;
import java.time.Clock;
import java.time.Instant;
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

final class Booking {
    private final String id;
    private final Instant createdAt;

    Booking(String id, Instant createdAt) {
        if (id == null || !id.matches("[A-Za-z0-9-]+")) {
            throw new IllegalArgumentException("Invalid bookingId");
        }
        this.id = id;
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

interface AuditSink {
    void record(String bookingId, String event);
}

final class MemoryBookingRepository implements BookingRepository {
    private final Map<String, Booking> bookings = new HashMap<>();

    @Override
    public void save(Booking booking) {
        bookings.put(booking.id(), booking);
    }
}

final class FileBookingRepository implements BookingRepository {
    private final Path path;

    FileBookingRepository(Path path) {
        this.path = Objects.requireNonNull(path, "path");
    }

    @Override
    public void save(Booking booking) {
        String line = booking.id() + "," + booking.createdAt()
            + System.lineSeparator();
        try {
            Path parent = path.getParent();
            if (parent != null) {
                Files.createDirectories(parent);
            }
            Files.write(path, line.getBytes(StandardCharsets.UTF_8),
                StandardOpenOption.CREATE, StandardOpenOption.APPEND);
        } catch (IOException exception) {
            throw new UncheckedIOException("Could not write booking", exception);
        }
    }
}

final class ConsoleAuditSink implements AuditSink {
    @Override
    public void record(String bookingId, String event) {
        System.out.println("AUDIT " + bookingId + " " + event);
    }
}

final class BookingService {
    private final BookingRepository repository;
    private final AuditSink auditSink;
    private final Clock clock;

    BookingService(BookingRepository repository, AuditSink auditSink,
                   Clock clock) {
        this.repository = Objects.requireNonNull(repository, "repository");
        this.auditSink = Objects.requireNonNull(auditSink, "auditSink");
        this.clock = Objects.requireNonNull(clock, "clock");
    }

    Booking create(String bookingId) {
        Booking booking = new Booking(bookingId, clock.instant());
        repository.save(booking);
        auditSink.record(booking.id(), "CREATED");
        return booking;
    }
}

final class BookingEndpoint {
    private final BookingService service;

    BookingEndpoint(BookingService service) {
        this.service = Objects.requireNonNull(service, "service");
    }

    Booking handleCreate(String bookingId) {
        return service.create(bookingId);
    }
}

final class CompositionRoot {
    private CompositionRoot() {
        // Utility class holding wiring methods only.
    }

    static BookingEndpoint build(String mode) {
        BookingRepository repository = repositoryFor(mode);
        AuditSink audit = new ConsoleAuditSink();
        Clock clock = Clock.systemUTC();

        // Announce selection at startup; never print passwords or sensitive config.
        System.out.println("WIRING mode=" + mode
            + " repository=" + repository.getClass().getSimpleName());

        return assemble(repository, audit, clock);
    }

    static BookingRepository repositoryFor(String mode) {
        if ("memory".equalsIgnoreCase(mode)) {
            return new MemoryBookingRepository();
        }
        if ("file".equalsIgnoreCase(mode)) {
            return new FileBookingRepository(
                Paths.get("data", "bookings.csv"));
        }
        throw new IllegalArgumentException(
            "mode must be 'memory' or 'file': " + mode);
    }

    static BookingEndpoint assemble(BookingRepository repository,
                                    AuditSink audit, Clock clock) {
        BookingService service = new BookingService(repository, audit, clock);
        return new BookingEndpoint(service);
    }
}

public class TraceableBookingApp {
    public static void main(String[] args) {
        // Application entry point.
        String mode = args.length == 0 ? "memory" : args[0];
        BookingEndpoint endpoint = CompositionRoot.build(mode);

        Booking result = endpoint.handleCreate("BK-001");
        System.out.println("DONE " + result.id()
            + " at " + result.createdAt());
    }
}
```

Compile and run with JDK 8 or later:

```bash
javac TraceableBookingApp.java
java TraceableBookingApp memory
```

Example output (actual timestamp varies across runs):

```text
WIRING mode=memory repository=MemoryBookingRepository
AUDIT BK-001 CREATED
DONE BK-001 at 2026-11-18T02:00:00Z
```

Switch to file storage:

```bash
java TraceableBookingApp file
```

The console reports `repository=FileBookingRepository`, and the program creates/appends a line such as `BK-001,2026-11-18T02:00:00Z` to `data/bookings.csv` relative to the working directory. On repeated runs, this example appends another line rather than updating existing records. Do not use this illustrative file-writing approach for data requiring transactions or concurrent access without designing appropriate guarantees.

What to observe in the code is not the number of `new` calls, but **where they sit**: both repositories are instantiated **only** inside `CompositionRoot.repositoryFor(...)`; the service has no conditional depending on `mode`. `BookingEndpoint` does not know which repository class is running.

## 4. Tracing the Entire Path from a Booking

Suppose the program runs with `java TraceableBookingApp file`. We can write out the assembly and call paths as follows:

| Step | Statement or location | What can be confirmed |
| --- | --- | --- |
| 1 | `TraceableBookingApp.main(args)` | `mode = "file"` is passed to the composition root |
| 2 | `CompositionRoot.build("file")` | Begins configuring the process graph |
| 3 | `CompositionRoot.repositoryFor("file")` | Returns a `FileBookingRepository` with the chosen path |
| 4 | `new ConsoleAuditSink()`, `Clock.systemUTC()` | Creates the service's other collaborators |
| 5 | `CompositionRoot.assemble(...)` | Passes repo, audit, clock into `BookingService`'s constructor |
| 6 | `new BookingEndpoint(service)` | Connects the operation entry point with the created service |
| 7 | `endpoint.handleCreate("BK-001")` | Entry point calls service without picking storage itself |
| 8 | `service.create(...)` | Creates `Booking`, calls `repository.save(...)` and `auditSink.record(...)` |
| 9 | `FileBookingRepository.save(...)` | Writes file; this is the live implementation for the `file` branch |

Starting from the question "Why did this run write to a file?", simply trace from `main` to `repositoryFor` to see the choice, then follow constructors down to `save`. **There is no guessing** the implementation from an interface-typed variable in the service.

Starting from the question "Which components use `FileBookingRepository`?", trace **backward** from instance creation to where it is passed into `BookingService`, then to `BookingEndpoint` and the entry point. This reverse trace is especially helpful when editing an adapter and needing to identify affected usage paths.

Each edge should answer two questions:

- **Who needs it?** Constructor or method signatures express the need.
- **Who supplies it?** The composition root or a factory invoked by the composition root reveals the concrete instance.

For branches with multiple implementations, inspect **configuration conditions** to select the exact edge active in the current run.

## 5. Distinguishing Assembly Paths from Actual Runtime Call Paths

An object graph existing after startup does not guarantee every operation exercises every branch. For example, suppose `BookingService.create` has a branch checking for duplicate bookings and returning early. Then a read repository method might run, whereas `save` and `auditSink.record` might not execute. The runtime call path contains only the methods that actually execute.

An easily overlooked case:

```java
// Assume BookingService has repo and auditSink injected.
Booking createIfValid(String id) {
    if (id == null || id.isEmpty()) {
        throw new IllegalArgumentException("blank id");
    }
    // Calls down to repository and audit sit after validation.
    // ...
}
```

With invalid input, the wired graph still contains the repository and audit sink, yet the request is rejected before touching either collaborator. Therefore, when investigating bugs or designing tests, clarify whether you are proving **the graph is wired properly** or **a specific execution branch was invoked**.

A helpful distinction table:

| Activity | Primary information | Tools/ways to observe |
| --- | --- | --- |
| Reading constructors | Direct dependencies needed to construct a class | IDE, constructor signatures |
| Reading composition root | Instances and implementations supplied | Bootstrap code, deployment config |
| Tracing a request | Execution branches actually invoked, errors, timing | Debugger, logs with correlation IDs, tracing |
| Testing with fakes | Service obeys contracts and passes right args | Fakes/spies recording calls |
| Integration testing | Adapters work properly with real resources | Repository tests + temporary files/test DB |

DI makes dependency paths **clear at the design level**, yet does not automatically generate distributed traces. For multi-process services, following a request across HTTP, queues, and databases requires adding appropriate observability mechanisms such as correlation IDs, structured logging, or distributed tracing.

## 6. Keeping Configuration Decisions in a Traceable Place

In the example, choosing between `memory` and `file` sits in a single composition-root method with an error branch for invalid configuration. That is **fail-fast**: instead of silently falling back to memory when an operator types `flie`, the program refuses to start.

To read the mode from an environment variable, only `main` changes:

```java
String mode = System.getenv("BOOKING_STORAGE");
if (mode == null || mode.trim().isEmpty()) {
    throw new IllegalStateException("Missing BOOKING_STORAGE");
}
BookingEndpoint endpoint = CompositionRoot.build(mode);
```

In this lesson, defaulting to `memory` when no argument is passed makes quick trials convenient. For programs needing durable persistence, **never fall back to memory automatically** when missing configuration could cause data loss on exit. Pick a policy requiring explicit configuration.

When configuration grows more complex, gather and validate config data **before building the graph**. Pass only the needed details to each adapter: file path to the file repository, URL to the database client, timeout to the corresponding client. Avoid passing a `GlobalConfig` object carrying all secrets into every service just so each service can pick implementations itself.

Logging choices at startup is also helpful. Outputting `WIRING mode=file repository=FileBookingRepository` lets you cross-check config against the live graph. In production, logs should record **role names, implementations, or safe settings**, strictly avoiding passwords, tokens, connection strings with credentials, and sensitive user data.

## 7. When the Graph Grows Large: Keep Wiring Boundaries Clear

Large applications may contain dozens or hundreds of objects. The composition root does not have to be one giant `main` method; you can split it into **wiring functions with clear responsibilities**:

```java
// Sketch; types AppConfig, DatabaseClient, ... are not defined here.
DatabaseClient buildDatabaseClient(AppConfig config) { ... }
BookingRepository buildRepository(DatabaseClient client) { ... }
BookingEndpoint buildBookingEndpoint(
        BookingRepository repository, AuditSink audit, Clock clock) { ... }
```

These functions are still invoked from **a single graph-construction flow coordinated by the composition root**. Each function shows its inputs, output, and created dependencies. Thus, to learn which `DatabaseClient` `DatabaseBookingRepository` receives, you can trace from `buildRepository(client)` back to `buildDatabaseClient(config)`.

Note: a dedicated factory **injected to create objects per business need** can be a valid design. Problems arise when classes sneakily access a global service locator or pick adapters from environment config themselves, scattering the assembly path.

**Do not turn the composition root into a place that runs business logic.** It should focus on choosing implementations, creating objects, configuring lifecycles, and handing control to entry points. Logic like pricing, approving bookings, and enforcing business rules remains in services or the domain.

## 8. Scope and Lifecycle Are Also Part of the Traceable Path

Two instances of the same class do not necessarily share state. This matters for the in-memory repository:

```java
BookingRepository first = new MemoryBookingRepository();
BookingRepository second = new MemoryBookingRepository();
// Two MemoryBookingRepository instances hold two independent Maps.
```

If two entry points must share data, the composition root must supply **the same instance** to the appropriate services; if state must be isolated, it can create two separate instances. That decision is invisible in the interface signature.

When tracing a dependency path, beyond class and implementation, note down:

- **Scope:** does the instance live for the app lifetime, per request, or per creation?
- **Identity:** do multiple services use the exact same object or separate objects?
- **Ownership:** where is the resource owned and who is responsible for releasing it?
- **Concurrency:** is a shared object safe across multiple threads?

The `MemoryBookingRepository` using `HashMap` above is strictly for sequential demonstration; if multiple threads write concurrently, design synchronization or use appropriate data structures and consistency rules. Constructor injection does not automatically make an instance thread-safe.

Another risk is an application-wide service holding in a field a `RequestContext` valid for only one request. Tracing `main → singleton service → request context` exposes the lifecycle mismatch. Typically, pass per-request data via method arguments or use properly scoped dependency mechanisms rather than holding potentially expired instances.

For clients holding sockets, file handles, or thread pools, the composition root must also define **who closes resources on shutdown**. For example:

```java
// Illustrative template, not part of the compilable example in Section 3.
try (DatabaseClient client = new DatabaseClient(config)) {
    BookingRepository repository = new DatabaseBookingRepository(client);
    BookingService service = new BookingService(repository, audit, clock);
    runApplication(service);
} // client.close() runs when exiting the try scope.
```

`DatabaseClient` in this template is assumed to implement `AutoCloseable`. In long-running web applications, the composition root or framework shutdown mechanism may retain the resource until server stop. A service sharing a client must not close the client after a single request, because other services may still need it.

## 9. Testing to Prove Dependency Paths

We want to verify two distinct things:

1. `CompositionRoot` actually picks the expected implementation given configuration.
2. The `BookingEndpoint → BookingService → BookingRepository/AuditSink` path passes the right data and calls the right branches.

Create `TraceableBookingAppTest.java` in the same directory:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

public class TraceableBookingAppTest {
    static final class RecordingRepository implements BookingRepository {
        Booking saved;
        int saveCount;

        @Override
        public void save(Booking booking) {
            saved = booking;
            saveCount++;
        }
    }

    static final class RecordingAuditSink implements AuditSink {
        String bookingId;
        String event;
        int recordCount;

        @Override
        public void record(String bookingId, String event) {
            this.bookingId = bookingId;
            this.event = event;
            recordCount++;
        }
    }

    public static void main(String[] args) {
        RecordingRepository repository = new RecordingRepository();
        RecordingAuditSink audit = new RecordingAuditSink();
        Instant instant = Instant.parse("2026-01-01T00:00:00Z");
        Clock clock = Clock.fixed(instant, ZoneOffset.UTC);

        // Publicly wire fakes through the exact service -> endpoint path.
        BookingEndpoint endpoint = CompositionRoot.assemble(
            repository, audit, clock);

        Booking booking = endpoint.handleCreate("BK-TEST");
        check(booking.createdAt().equals(instant), "Wrong timestamp");
        check(repository.saved == booking, "Wrong booking passed to repository");
        check(repository.saveCount == 1, "Must save exactly once");
        check("BK-TEST".equals(audit.bookingId), "Wrong audit ID");
        check("CREATED".equals(audit.event), "Wrong audit event");
        check(audit.recordCount == 1, "Must record audit exactly once");

        // Implementation selection: creates adapter only, writes no file yet.
        check(CompositionRoot.repositoryFor("memory")
                instanceof MemoryBookingRepository,
            "Wrong repository for memory mode");
        check(CompositionRoot.repositoryFor("file")
                instanceof FileBookingRepository,
            "Wrong repository for file mode");

        boolean rejected = false;
        try {
            CompositionRoot.repositoryFor("unknown");
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }
        check(rejected, "Must reject invalid mode");

        // When repository fails, downstream audit after save must not run.
        RecordingAuditSink secondAudit = new RecordingAuditSink();
        BookingRepository failingRepository = new BookingRepository() {
            @Override
            public void save(Booking item) {
                throw new IllegalStateException("storage failed");
            }
        };
        BookingEndpoint failingEndpoint = CompositionRoot.assemble(
            failingRepository, secondAudit, clock);
        boolean failed = false;
        try {
            failingEndpoint.handleCreate("BK-FAIL");
        } catch (IllegalStateException expected) {
            failed = true;
        }
        check(failed, "Repository error must propagate");
        check(secondAudit.recordCount == 0,
            "Must not record audit when save fails");

        System.out.println("TraceableBookingAppTest PASSED");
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
javac TraceableBookingApp.java TraceableBookingAppTest.java
java TraceableBookingAppTest
```

Expected output:

```text
TraceableBookingAppTest PASSED
```

In this test, `CompositionRoot.assemble(...)` acts as a reusable wiring seam to supply fakes to the service. We test the call path from endpoint to repository/audit without creating real resources. Additionally, checking `repositoryFor("file")` only verifies the **implementation-selection path**; it does not prove file writing works properly. A separate **integration test** using a temporary file, calling `save(...)`, reading back and verifying content, and cleaning up the file is still needed.

The failing-repository test also reveals a limitation: calling `save` followed by `auditSink.record` can leave persistence succeeded while auditing failed. When a system requires atomicity, design appropriate transactions or an outbox; tracing the call path clearly helps spot this boundary, without solving data consistency by itself.

## 10. Attaching Logs and Correlation IDs to the Flow

For real applications, the assembly path explains **which components** are running, while logs/tracing explain **which request** passed through those components. A simple log format might look like:

```text
startup: storage=file repository=FileBookingRepository
requestId=req-123 endpoint=createBooking start
requestId=req-123 service=createBooking bookingId=BK-001
requestId=req-123 repository=FileBookingRepository action=save success
requestId=req-123 endpoint=createBooking success
```

This is an example of an **intended log format**, not automatic output from the Section 3 program. To produce these lines, add logging explicitly at appropriate boundaries. In systems handling concurrent requests, use a dedicated correlation/request ID (independent of booking ID) passed via request context or appropriate APIs. Avoid logging secrets or personal data.

When startup logs and request logs share the necessary fields, seeing an error in a repository allows you to link **where the request traveled** with **which wired implementation was active**. Do not treat DI as a substitute for observability: they are complementary capabilities.

## 11. Anti-Patterns That Make Dependency Paths Hard to Trace

| Code style that obscures tracing | Why it is hard to trace | How to fix |
| --- | --- | --- |
| Service calls `new FileBookingRepository(...)` | Implementation selection sits inside business code | Pass `BookingRepository` via constructor, choose in composition root |
| Calling `GlobalRegistry.get(...)` across classes | Dependencies hidden, hard to tell who supplies instances | Declare collaborators directly in constructors |
| Every method re-reads environment variables | One app may pick different execution paths unpredictably | Read and validate config at the application edge |
| Creating multiple stateful objects assuming they are one | Execution paths see inconsistent state | Specify identity and scope explicitly in wiring code |
| Arbitrary factories scattered across the codebase | No single clear graph-building flow | Consolidate adapter selection into factories coordinated by the composition root |
| Container auto-picks among multiple unclearly configured implementations | Hard to tell which instance gets injected | Declare explicit bindings/qualifiers, validate startup config |
| Logging without a request ID | Cannot correlate calls of a single request under concurrency | Propagate correlation ID across processing boundaries |

A **circular dependency** also makes building and tracing harder: `A → B → C → A` has no leaf node to instantiate first via standard constructors. Rather than hiding cycles with global lookups or arbitrary lazy creation, revisit class responsibilities and consider extracting an independent role.

## 12. Moving from Manual DI to a DI Container

A DI container can instantiate and connect the graph from configured bindings. Even then, the path from entry point to dependencies must still answer: **why did the container choose this implementation, what scope does it belong to, and where does its configuration come from?**

Preserve the practiced principles:

- Service constructors declare direct dependencies accurately; business code does not depend on container APIs without clear reason.
- Interface → implementation bindings and scope configurations sit in discoverable configuration/startup classes.
- Missing or ambiguous bindings should fail early when building the application.
- Dependencies holding resources must have clear lifecycles and ownership.
- Service tests can still use plain Java and fakes; wiring/container tests verify bean/binding selection and scopes.

Containers differ in constructor-selection rules, handling multiple implementations, and scope lifetimes. Never assume one framework's rule applies to every container. The core rule remains unchanged: **traceability must be preserved from configuration source to injected instance, and from entry point to executed behavior**.

## 13. Practice Exercises

**Exercise 1 — Swap implementations without touching business logic.** Add a `RejectingBookingRepository` throwing `IllegalStateException` in `save(...)`. Have `CompositionRoot.repositoryFor("reject")` select it. Run the program, identify where the error originates, and trace the exception path from repository through service and endpoint to `main`. Do not add a `mode` check to `BookingService`.

**Exercise 2 — Separate startup configuration.** Write `AppConfig` accepting `memory` or `file`, validating it before calling `CompositionRoot.build(...)`. With an invalid mode, the program must fail before invoking business logic. Explain why this is easier to investigate than having the service read environment variables itself.

**Exercise 3 — Trace lifecycles.** Have two distinct endpoints share one `MemoryBookingRepository` instance. Then change it so each endpoint gets its own instance. Describe the observable difference in data and point out which line in the composition root controls that sharing.

**Exercise 4 — Distinguish wiring from invocation.** Add input validation so `BookingService.create(...)` rejects invalid IDs before calling `repository.save(...)`. Write a fake recording call counts and prove invalid input never reaches the repository, even though the repository was still instantiated at startup.

**Exercise 5 — Draw the dependency path.** Given `Main → Controller → Service → Repository → DatabaseClient`, mark which classes have constructors accepting collaborators, where concrete implementations are selected, and where closing the client must be managed. If `DatabaseClient` is shared across two repositories, explain who is responsible for closing it.

To keep the dependency path from entry point to infrastructure layers traceable, let every component **state clearly what it needs**, let the composition root **select, create, and wire instances**, and manage configuration, scopes, and lifecycles in the proper place. When investigating issues, combine the assembly graph with runtime call paths and per-request logs; that way, scaling the system or adopting a DI container still preserves the ability to explain where every dependency comes from.

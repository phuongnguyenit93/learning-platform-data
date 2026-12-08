# Choosing Concrete Implementations at Application Startup

When learning **Dependency Injection (DI)** in plain Java, an important question arises: **who decides which concrete implementation to use for each dependency?** Suppose `BookingService` needs to save a booking through the `BookingRepository` contract. In a test run, we want to store data in memory; in another run, we want to write it to a file. If `BookingService` chooses `InMemoryBookingRepository` or `FileBookingRepository` itself, every runtime environment change will require editing business logic.

The approach in **manual dependency injection (manual DI)** is to **select the implementation at application startup**, create the objects, and pass them via constructors. This central place where objects are created and wired together is commonly called the **composition root**. It can be `main(...)` in a console application, the initialization code of a web application, or an equivalent entry point.

This lesson focuses on **selecting concrete implementations at the composition root**, separating implementation selection from business classes, controlling configuration and lifecycle, and testing with plain Java. This lays the groundwork for **Inversion of Control (IoC)**: the component using a dependency does not decide how to create its collaborators. Only after understanding manual assembly should you evaluate a DI container to automate similar work.

## 1. Which layer owns the “choose implementation” decision?

Suppose we have three types:

```java
interface BookingRepository {
    void save(Booking booking);
}

final class InMemoryBookingRepository implements BookingRepository {
    // In-memory storage implementation.
}

final class FileBookingRepository implements BookingRepository {
    // File-writing storage implementation.
}
```

`BookingService` only needs to know **what it requires**: an object capable of saving a booking. The service does not need to know whether the data lives in memory, a file, or a database:

```java
final class BookingService {
    private final BookingRepository repository;

    BookingService(BookingRepository repository) {
        this.repository = java.util.Objects.requireNonNull(repository);
    }

    void create(Booking booking) {
        repository.save(booking);
    }
}
```

The application startup layer decides **which implementation to use**:

```java
BookingRepository repository = new InMemoryBookingRepository();
BookingService service = new BookingService(repository);
```

Or, when switching the storage location:

```java
BookingRepository repository =
    new FileBookingRepository(/* file path */);
BookingService service = new BookingService(repository);
```

In both illustrative snippets, the `BookingService` class stays unchanged. How objects are assembled changes at the startup point; this is a direct benefit of constructor injection and Dependency Inversion: **business code relies on the contracts it needs, while execution-detail choices are pushed to the edge of the application**.

To distinguish the perspectives:

| Question | Responsible place | Example |
| --- | --- | --- |
| What must the service do? | Business code and dependency contract | `BookingRepository.save(...)` |
| How does the service receive its dependency? | Service constructor | `new BookingService(repository)` |
| Which concrete implementation is used? | Composition root and startup configuration | Choosing `InMemoryBookingRepository` or `FileBookingRepository` |
| How many instances are created and how long do they live? | Wiring point or scope management mechanism | One shared repository or one repository per session |
| Who manages closing resources? | Lifecycle/resource owner | Composition root closes resources when the application stops |

Not every class needs an interface. A concrete class can be passed through a constructor when appropriate. However, when *a role has multiple implementations chosen by configuration*, a contract like `BookingRepository` keeps business logic independent of individual implementation choices.

## 2. The composition root model

The **composition root** is where the application knows both **the contracts to wire** and **the concrete implementations allowed**. It usually sits near the program entry point, where it has access to read startup configuration and create infrastructure objects.

```mermaid
flowchart TD
    C["Startup configuration"] --> Root["Composition root: main()"]
    Root --> Choice{"Storage mode"}
    Choice -->|"memory"| Mem["new InMemoryBookingRepository()"]
    Choice -->|"file"| File["new FileBookingRepository(path)"]
    Mem --> S["new BookingService(repository, notifier)"]
    File --> S
    Root --> N["new ConsoleBookingNotifier()"]
    N --> S
    S --> Run["Invoke business operation book(...)"]
```

The arrows in the diagram depict the **selection and wiring flow at startup**. At the source-code dependency level, the dependency direction goes from `BookingService` to the `BookingRepository` and `BookingNotifier` **contracts** it uses.

A practical guideline: **technology selection decisions should be centralized**, not scattered as `if (storageMode.equals("file"))` across multiple services. Business methods do not need to be told “whether we are running in file or memory mode” if both implementations satisfy the same contract.

The composition root can also split initialization code into small helper functions, such as `selectRepository(...)` or `buildApplication(...)`. That does not turn every factory function into an independent composition root; **the final coordinating point** remains responsible for assembling the entire object graph.

## 3. Why not let the service choose based on configuration?

Consider an unfavorable design example:

```java
final class CoupledBookingService {
    private final BookingRepository repository;

    CoupledBookingService(String storageMode) {
        if ("file".equals(storageMode)) {
            repository = new FileBookingRepository(
                java.nio.file.Paths.get("data", "bookings.txt"));
        } else {
            repository = new InMemoryBookingRepository();
        }
    }
}
```

Even though the service has a field of type `BookingRepository`, it **still has a source-code dependency on two concrete implementation classes**, knows storage mode names, and instantiates infrastructure itself. Configuration concerns have leaked into the business class.

Consequences:

- Changing the storage mechanism or adding a third implementation requires modifying and retesting the service code.
- In unit tests, it is hard to pass a recording repository because the constructor does not accept an object from outside.
- The service must know file paths and resource initialization policies, even though its real responsibility is only saving bookings.
- Configuration selection logic may be duplicated across multiple services, leading the application to choose inconsistent implementations.

Moving the choice to the composition root does not mean the application **no longer depends on concrete implementation classes**. That dependency still exists, but is confined to the place that needs to know the details to build the system. This is how architectural boundaries are controlled, rather than making all dependencies disappear.

## 4. Complete plain Java example: choosing memory or file storage

We will write a console program with the following components:

1. `BookingService` creates a booking, asks the repository to save it, and asks the notifier to send a notification.
2. `BookingRepository` is the contract for saving bookings.
3. `InMemoryBookingRepository` keeps bookings in the process's memory.
4. `FileBookingRepository` writes each booking as a line into a file.
5. `ManualDiApp.main(...)` reads the storage mode, picks an implementation, and wires the objects together.

The example is intentionally simple to highlight the **implementation selection point**; a file repository is not a sufficient storage solution for multi-process systems or systems needing transactions.

Create `ManualDiApp.java`:

```java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.nio.file.StandardOpenOption;
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

final class Booking {
    private final String id;
    private final int amount;

    Booking(String id, int amount) {
        if (id == null || !id.matches("[A-Za-z0-9-]+")) {
            throw new IllegalArgumentException("invalid id");
        }
        if (amount < 0) {
            throw new IllegalArgumentException("amount must be >= 0");
        }
        this.id = id;
        this.amount = amount;
    }

    String id() {
        return id;
    }

    int amount() {
        return amount;
    }
}

interface BookingRepository {
    void save(Booking booking);
}

interface BookingNotifier {
    void onCreated(Booking booking);
}

final class BookingService {
    private final BookingRepository repository;
    private final BookingNotifier notifier;

    BookingService(BookingRepository repository, BookingNotifier notifier) {
        this.repository = Objects.requireNonNull(repository, "repository");
        this.notifier = Objects.requireNonNull(notifier, "notifier");
    }

    Booking book(String id, int amount) {
        Booking booking = new Booking(id, amount);
        repository.save(booking);
        notifier.onCreated(booking);
        return booking;
    }
}

final class InMemoryBookingRepository implements BookingRepository {
    private final Map<String, Booking> bookings = new HashMap<>();

    @Override
    public void save(Booking booking) {
        bookings.put(booking.id(), booking);
    }

    boolean contains(String id) {
        return bookings.containsKey(id);
    }
}

final class FileBookingRepository implements BookingRepository {
    private final Path path;

    FileBookingRepository(Path path) {
        this.path = Objects.requireNonNull(path, "path");
    }

    @Override
    public void save(Booking booking) {
        Objects.requireNonNull(booking, "booking");
        Path parent = path.getParent();
        String line = booking.id() + "," + booking.amount()
            + System.lineSeparator();

        try {
            if (parent != null) {
                Files.createDirectories(parent);
            }
            Files.write(
                path,
                line.getBytes(StandardCharsets.UTF_8),
                StandardOpenOption.CREATE,
                StandardOpenOption.APPEND
            );
        } catch (IOException exception) {
            throw new UncheckedIOException("Cannot save booking to file", exception);
        }
    }
}

final class ConsoleBookingNotifier implements BookingNotifier {
    @Override
    public void onCreated(Booking booking) {
        System.out.println("NOTIFY " + booking.id());
    }
}

public class ManualDiApp {
    public static void main(String[] args) {
        // Composition root: read configuration only once at startup.
        String mode = System.getenv("BOOKING_STORAGE");
        if (mode == null || mode.trim().isEmpty()) {
            mode = "memory"; // Default value only for convenience when running the lesson.
        }

        Path filePath = Paths.get("data", "bookings.txt");
        BookingRepository repository = selectRepository(mode, filePath);
        BookingNotifier notifier = new ConsoleBookingNotifier();
        BookingService service = new BookingService(repository, notifier);

        // The usage layer does not need to know which repository implementation is active.
        Booking booking = service.book("BK-001", 240);
        System.out.println("CREATED " + booking.id() + " total=" + booking.amount());
    }

    // Factory called by the composition root during wiring.
    static BookingRepository selectRepository(String mode, Path filePath) {
        Objects.requireNonNull(mode, "mode");
        if ("memory".equalsIgnoreCase(mode)) {
            return new InMemoryBookingRepository();
        }
        if ("file".equalsIgnoreCase(mode)) {
            return new FileBookingRepository(filePath);
        }
        throw new IllegalArgumentException(
            "BOOKING_STORAGE only accepts 'memory' or 'file': " + mode);
    }
}
```

Compile with JDK 8 or later:

```bash
javac ManualDiApp.java
java ManualDiApp
```

Without setting the environment variable, the application uses `memory`. Output:

```text
NOTIFY BK-001
CREATED BK-001 total=240
```

Run in file-writing mode on PowerShell:

```powershell
$env:BOOKING_STORAGE = "file"
java ManualDiApp
```

Or on a Unix shell environment:

```bash
BOOKING_STORAGE=file java ManualDiApp
```

In `file` mode, the program creates or appends to `data/bookings.txt`, adding the line:

```text
BK-001,240
```

Running it again will append another line because the example uses `APPEND`. Relative paths are resolved from the **working directory at runtime**. In a real application, the file path should be an explicitly specified configuration with write permissions handled, while also considering duplicate writes, consistency, and concurrent access.

The key point of the example is that **the exact same `BookingService`** works with both repositories without any `if` or `switch` inside `book(...)`. The selection happens in `main(...)`, while business logic works solely against the `BookingRepository` contract.

## 5. Reading configuration at the application edge and failing fast

In the example, `BOOKING_STORAGE` is an environment variable used to select an implementation. This is a **deployment configuration parameter**, not booking data. You can replace it with command-line arguments, a configuration file, or deployment config while keeping `BookingService` unchanged.

**You must choose a policy when configuration is missing.** The learning example allows a `memory` default for easy execution. However, in an application that needs persistent storage, falling back to memory by default can lose data when the process stops. In such cases, **require explicit configuration and refuse to start** if it is missing or invalid:

```java
String mode = System.getenv("BOOKING_STORAGE");
if (mode == null || mode.trim().isEmpty()) {
    throw new IllegalStateException("Missing BOOKING_STORAGE variable");
}
BookingRepository repository = selectRepository(mode, filePath);
```

The `selectRepository(...)` method in the example accepts only the two declared values. If the configuration specifies `memoryy`, the application fails at startup rather than silently picking another implementation. **Do not take a class name from an environment variable and load it arbitrarily via reflection** just to avoid writing controlled selection: that makes auditing allowed implementations hard and unnecessarily bloats the configuration surface.

Distinguish three moments:

| Moment | Appropriate work | What does not belong here |
| --- | --- | --- |
| Startup | Read configuration, choose adapters, create and wire objects, validate configuration invariants | Business rules for individual bookings |
| Request handling | Call `service.book(...)` with request data | Creating a repository just to select based on fixed configuration |
| Shutdown | Close resources owned by the composition root, if any | Neglecting to release open connections/files/sockets |

If a decision genuinely needs to change **per request** (for example, each tenant uses a different storage backend), picking a single fixed adapter at startup may not fit. In that case, model an **explicitly contracted router** or an injected factory, define who owns the scope, and test the routing policy. Do not let services scatter adapter creation or environment variable reads inside every request.

## 6. When the dependency graph has multiple layers

Real applications can have longer dependency paths:

```mermaid
flowchart TD
    Root["main(): composition root"] --> Client["DatabaseClient"]
    Client --> Repo["DatabaseBookingRepository"]
    Root --> Clock["Clock"]
    Repo --> Service["BookingService"]
    Clock --> Service
    Service --> Controller["BookingController"]
```

For instance, the composition root might create `DatabaseClient`, pass it to `DatabaseBookingRepository`, pass the repository and `Clock` to `BookingService`, and finally pass the service to the controller. Intermediate classes only need to know their **direct dependencies** via constructors, without knowing how many layers deep the path is.

When an implementation needs additional specific configuration such as a database URL, table name, or credentials, that configuration is supplied to the implementation at the composition root. It **should not leak through the constructors of controllers or services** if they do not use that information directly.

An illustrative startup code snippet:

```java
// Pseudocode; Database* classes are not defined in the runnable example.
DatabaseClient client = new DatabaseClient(databaseConfig);
BookingRepository repository = new DatabaseBookingRepository(client);
BookingService service = new BookingService(repository, notifier);
BookingController controller = new BookingController(service);
```

Pay attention to the creation order from the **leaf nodes** up to the consuming objects. With manual DI, the author of the composition root must keep sight of the whole graph to ensure every constructor receives all required collaborators, there are no dependency cycles, and an object is not accidentally shared with the wrong lifecycle.

## 7. Scope, instance sharing, and resource release responsibility

Constructor injection only states how a service **receives** an object. It does not dictate whether a repository is a singleton, created per request, or reused. In manual DI, **the composition root decides** by where it creates an instance and who it passes it to.

For example, if two services use the same repository:

```java
BookingRepository sharedRepository = new InMemoryBookingRepository();
BookingService bookingService = new BookingService(sharedRepository, notifier);
// ReportingService reportingService = new ReportingService(sharedRepository);
```

Both services can observe the same repository state if both receive the same instance and the repository API allows it. If each service receives its own `new InMemoryBookingRepository()`, they hold two independent data stores. This choice must be intentional, not a side effect of scattering `new`.

For adapters that own resources such as connections or thread pools, clearly establish:

- **Scope:** one instance for the whole application, per request, or per operation?
- **Concurrency:** is a shared instance safe when used by multiple threads simultaneously? `HashMap` in the example is only suitable for sequential demonstrations; never assume it is thread-safe.
- **Ownership:** who creates and who closes the resource? If the composition root creates a shared client, services normally **do not close the client themselves** after each business call.
- **Shutdown order:** components using a resource must stop working before the resource is released.

One way to manage composition-root-owned resources in plain Java is `try-with-resources`:

```java
// Illustrative pattern: assume client implements AutoCloseable.
try (DatabaseClient client = new DatabaseClient(config)) {
    BookingRepository repository = new DatabaseBookingRepository(client);
    BookingService service = new BookingService(repository, notifier);
    runApplication(service);
} // client.close() is called when exiting the try block.
```

The snippet above is a **design pattern**, not part of the compilable program in section 4. For long-running applications, lifecycle may be managed by startup infrastructure and shutdown hooks or a framework. In every case, the author must clarify who is responsible for closing resources, rather than putting `close()` in every service simply because the service holds a reference to it.

## 8. Testing: swapping implementations without editing business logic

Selecting implementations at the composition root creates two separate test layers:

1. **Business tests** using a fake repository and fake notifier: prove that `BookingService` coordinates properly.
2. **Wiring/configuration tests**: prove that configuration modes select the right implementation and reject invalid modes.

Create `ManualDiAppTest.java` in the same directory as `ManualDiApp.java`:

```java
import java.nio.file.Paths;

public class ManualDiAppTest {
    static final class RecordingRepository implements BookingRepository {
        Booking saved;
        int saves;

        @Override
        public void save(Booking booking) {
            saved = booking;
            saves++;
        }
    }

    static final class RecordingNotifier implements BookingNotifier {
        Booking notified;
        int notifications;

        @Override
        public void onCreated(Booking booking) {
            notified = booking;
            notifications++;
        }
    }

    public static void main(String[] args) {
        RecordingRepository repository = new RecordingRepository();
        RecordingNotifier notifier = new RecordingNotifier();

        BookingService service = new BookingService(repository, notifier);
        Booking booking = service.book("BK-TEST", 200);

        check(repository.saved == booking, "Wrong booking saved");
        check(repository.saves == 1, "Must save once");
        check(notifier.notified == booking, "Wrong booking notified");
        check(notifier.notifications == 1, "Must notify once");

        // Test selection at the composition root: no file writing needed.
        BookingRepository selectedMemory = ManualDiApp.selectRepository(
            "memory", Paths.get("unused.txt"));
        check(selectedMemory instanceof InMemoryBookingRepository,
            "Memory mode must choose InMemoryBookingRepository");

        BookingRepository selectedFile = ManualDiApp.selectRepository(
            "file", Paths.get("data", "test-bookings.txt"));
        check(selectedFile instanceof FileBookingRepository,
            "File mode must choose FileBookingRepository");

        boolean rejected = false;
        try {
            ManualDiApp.selectRepository("unknown", Paths.get("unused.txt"));
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }
        check(rejected, "Must reject invalid mode");

        System.out.println("ManualDiAppTest PASSED");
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
javac ManualDiApp.java ManualDiAppTest.java
java ManualDiAppTest
```

Expected output:

```text
ManualDiAppTest PASSED
```

The test above does not touch the filesystem because it only **creates** `FileBookingRepository` without calling `save(...)`. To verify actual file writing, write an **integration test** using a temporary path, call `save(...)`, read the contents back, and clean up the test file. Do not treat a unit test checking class selection as proof that the file storage adapter operates correctly.

For the service, what to observe is behavior through **dependency contracts**. Unit tests do not need to verify which concrete class name the service is using; that is the responsibility of wiring tests at the application edge.

## 9. When to create a factory instead of writing everything in `main`?

Small applications with only a few components can instantiate directly in `main`. When the graph grows larger, extracting helper code makes sense:

```java
// Conceptual example, not a required API addition to the program above.
static BookingRepository createRepository(AppConfig config) {
    if (config.useFileStorage()) {
        return new FileBookingRepository(config.bookingFile());
    }
    return new InMemoryBookingRepository();
}
```

The factory sits **near the composition root** and receives the required configuration. The service does not accept `AppConfig` and search for an implementation itself; configuration remains at the edge of the application. Note that `AppConfig` is an illustrative type not defined in the runnable code in section 4.

Do not confuse an adapter-creating factory with a **global service locator**:

```java
// Illustrative anti-pattern: service hides its requirement in a global lookup.
BookingRepository repository =
    GlobalRegistry.get(BookingRepository.class);
```

Global lookup prevents the constructor from explicitly stating what the service needs and makes testing depend on external configuration state. Passing the repository via the constructor is a clearer way to expose dependencies.

A factory also does not automatically replace a DI container. Manual DI gives fine-grained control over wiring, but the author must manage object counts, creation order, scope, and cleanup. At larger scale, a container can automate part of this while keeping the same principle: **contracts in the consuming class, implementation choice where the application is configured**.

## 10. Common mistakes when choosing implementations at startup

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Reading environment variables inside each service | Business code knows deployment configuration and easily makes inconsistent choices | Read and validate configuration centrally at startup |
| Invalid configuration mode silently falls back to default | System might accidentally write to memory and lose data upon shutdown | Reject invalid configuration; use defaults only when intentionally allowed |
| Service constructor calls `new` on an implementation | Hard to swap adapters during testing and deployment | Inject contracts via constructor, instantiate at the composition root |
| Putting all config in a `GlobalConfig` object that services query | Dependencies become hidden and spread | Pass only the collaborators or parameters truly needed |
| Creating a stateful repository per call when sharing is required | State is fragmented and inconsistent | Decide scope and share the instance at the wiring point |
| Sharing a non-thread-safe adapter | Race conditions, corrupted data | Pick an appropriate implementation or state-management mechanism |
| Not closing resources at the end of their lifecycle | Socket, connection, or thread leaks | Define explicit ownership and shutdown mechanisms |
| Unit testing only the service while skipping selection and adapter tests | Configuration errors or real persistence bugs go unnoticed | Add configuration tests and integration tests for adapters |

## 11. Practical workflow for a new application

1. **Define the contracts needed** in business logic, such as `BookingRepository.save(...)`, adding interfaces only where boundaries are clear.
2. **Write business classes that receive dependencies directly** through constructors. Do not read environment modes or create adapters in business logic.
3. **Implement concrete adapters** for the environments to support, ensuring they obey the same contract.
4. **Write the composition root** to read configuration, validate it, pick concrete implementations, create leaf nodes, and wire up to the consuming layer.
5. **Decide scope and ownership**, especially for stateful adapters, connections, and resource closing.
6. **Test each boundary**: the service with fakes; the adapter selection function with configurations; real adapters with integration tests.

## 12. Practice questions

**Scenario A.** `EmailService` has constructor `EmailService(String environment)`. Inside, it uses an `if` to create `SmtpSender` or `ConsoleSender`. Move the implementation-selection condition to `main(...)` and make `EmailService` accept `MessageSender`. *Hint:* change the constructor signature, create senders at the composition root, and test the service with a fake sender.

**Scenario B.** An application is expected to persist data durably, yet the `BOOKING_STORAGE` variable is missing. Should it silently fall back to memory like the learning example? *Answer:* no, if doing so violates the durability requirement; it should fail at startup or use a well-defined default that is safe for the business domain.

**Scenario C.** Two services access the in-memory repository, but `main(...)` creates two separate `InMemoryBookingRepository` instances. What happens? *Answer:* each service sees its own dataset because each repository has its own `Map`. Create a single shared instance only if the requirement is to share data and access patterns support it.

**Scenario D.** A different repository needs to be selected per tenant. Should a global environment variable be used to create a new repository inside every `book(...)` call? *Hint:* model a per-tenant routing policy that manages the adapters and their lifecycles; inject an explicitly contracted routing component into the service where appropriate.

**Scenario E.** You verified that `selectRepository("file", path)` returns `FileBookingRepository`. Is that enough to conclude that files are written properly? *Answer:* no; you must execute `save(...)` with a test file and verify the written data, error handling, and resource cleanup.

**Key takeaway:** in manual DI, business code **declares dependencies** and uses contracts; application startup **chooses implementations, creates, and wires objects**. This separation makes changing runtime environments easier, keeps unit tests focused on behavior, and prepares you for using a DI container when the number of dependencies grows.

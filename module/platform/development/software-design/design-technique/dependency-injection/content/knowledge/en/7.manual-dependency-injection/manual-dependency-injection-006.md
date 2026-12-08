# Swapping Implementations by Environment Without Editing Business Code

## 1. The goal of manual DI across multiple environments

An application may run in multiple environments: a developer's machine (*development*), an integration testing environment (*integration/staging*), and production. The **business rule** for confirming a booking remains “record confirmation and request sending a notification,” yet **how** those two tasks are carried out can change:

| Environment | Where confirmations are stored | How notifications are sent | Goal |
| --- | --- | --- | --- |
| Local development | `InMemoryBookingStore` | `ConsoleConfirmationSender` | Fast execution, observable behavior, no external services needed. |
| Simulated integration testing | `FileBookingStore` | `FileConfirmationSender` | Observe file-written data with plain Java, try deployment steps. |
| Production (design direction) | Database adapter with connection/transaction management | Real email, queue, or API adapter | Work with real infrastructure and operational requirements. |

The first two rows have **runnable code** in this lesson. The production row shows **the direction for swapping adapters**, not an implication that file-writing adapters are a safe choice for production.

In the **DEPENDENCY_INJECTION** module, we learn **Dependency Injection (DI)** and **Inversion of Control (IoC)** to separate *using dependencies* from *creating, choosing, and wiring dependencies*. This lesson belongs to the **Manual DI** group: we achieve that in plain Java, without Spring or a DI container.

**Desired outcome:** the `BookingService` class runs the exact same business flow in every environment. Selecting the repository and notifier happens at the **composition root**, where the application boots and assembles the object graph.

## 2. Why does selecting implementations inside the service cause problems?

Consider this common pattern (classes like `JdbcBookingStore` are illustrative names only):

```java
class BookingService {
    private final BookingStore store;
    private final ConfirmationSender sender;

    BookingService() {
        if ("prod".equals(System.getenv("APP_PROFILE"))) {
            store = new JdbcBookingStore(/* database configuration */);
            sender = new ApiConfirmationSender(/* API configuration */);
        } else {
            store = new InMemoryBookingStore();
            sender = new ConsoleConfirmationSender();
        }
    }

    // ...
}
```

The snippet above has several problems:

1. **Business logic knows implementation details.** Changing the email provider or database requires editing `BookingService`.
2. **Required dependencies are hidden.** An empty constructor signature does not tell readers that the service needs `BookingStore` and `ConfirmationSender`.
3. **Hard to test in isolation.** Tests must manipulate environment variables or intercept how the service constructs objects itself.
4. **Hard to catch misconfiguration.** The `else` branch can silently route an unconfigured environment to the in-memory adapter. The application keeps running, yet data meant to be persisted may never be saved.
5. **Infrastructure lifecycle is mixed with business logic.** If the repository holds a connection pool, who closes it and when?

Adding interfaces while keeping `new` statements inside the service **does not achieve implementation swapping via injection**. We need to change **where the decision is made**.

### Role-appropriate design

- **`BookingService`:** uses the `BookingStore` and `ConfirmationSender` contracts, without reading `APP_PROFILE`.
- **Adapters:** implement the contracts using memory, files, databases, or APIs.
- **Composition root:** reads/supplies the profile, selects adapters, instantiates objects, passes them into constructors, and manages resources.

What changes per environment is the **assembled object graph**, while business rules remain expressed in one place.

## 3. Swap only the object graph at the composition root

One way to read the diagram:

```mermaid
flowchart TD
    ENV["APP_PROFILE: dev / integration-demo"]
    ROOT["Main.main(): composition root"]
    DEV["dev: InMemoryBookingStore + ConsoleConfirmationSender"]
    INT["integration-demo: FileBookingStore + FileConfirmationSender"]
    SVC["BookingService(BookingStore, ConfirmationSender)"]
    USE["confirm(bookingId, email)"]

    ENV --> ROOT
    ROOT -->|"selects dev"| DEV
    ROOT -->|"selects integration-demo"| INT
    DEV -. "passes two dependencies" .-> SVC
    INT -. "passes two dependencies" .-> SVC
    SVC --> USE
```

**The exact same build** can run under different profiles if all required implementations are present. There is no need to edit or recompile `BookingService` when switching profiles. In real environments, deployment configuration can come from environment variables, CLI arguments, config files, or deployment systems; the specific config source is a startup-layer decision.

Some terms to distinguish:

| Term | What does it mean in this lesson? |
| --- | --- |
| **Dependency Injection** | `BookingService` receives `BookingStore` and `ConfirmationSender` through its constructor. |
| **Inversion of Control** | The service does not choose or create collaborators itself; startup code supplies them. |
| **Composition root** | `Main.main()` and the helper `wire(...)` centralize selecting, creating, and connecting objects. |
| **Abstraction / contract** | Interfaces describing what the service needs, carrying no info about which environment it runs in. |
| **Environment configuration** | The `APP_PROFILE` value drives **wiring**, not the confirmation rules inside the service. |

## 4. Complete example: two profiles, one BookingService

The following example uses **JDK 11 or later**. Both profiles actually run: `dev` keeps state in memory and prints notifications to the console; `integration-demo` writes confirmations and “notifications to send” into two separate files. The files are merely inspectable simulations, not a real email delivery system.

Save the entire snippet as `Main.java`:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.HashSet;
import java.util.Objects;
import java.util.Set;

public class Main {
    // Use-case-meaningful abstractions, exposing no technology details.
    interface BookingStore {
        void markConfirmed(String bookingId);
    }

    interface ConfirmationSender {
        void sendConfirmed(String bookingId, String customerEmail);
    }

    // Identical business code across all profiles.
    static final class BookingService {
        private final BookingStore store;
        private final ConfirmationSender sender;

        BookingService(BookingStore store, ConfirmationSender sender) {
            this.store = Objects.requireNonNull(store, "store");
            this.sender = Objects.requireNonNull(sender, "sender");
        }

        void confirm(String bookingId, String customerEmail) {
            if (bookingId == null || bookingId.isBlank()) {
                throw new IllegalArgumentException("bookingId must not be blank");
            }
            if (customerEmail == null || customerEmail.isBlank()) {
                throw new IllegalArgumentException(
                        "customerEmail must not be blank");
            }

            store.markConfirmed(bookingId);
            sender.sendConfirmed(bookingId, customerEmail);
        }
    }

    // Adapters for the development environment.
    static final class InMemoryBookingStore implements BookingStore {
        private final Set<String> confirmed = new HashSet<>();

        @Override
        public void markConfirmed(String bookingId) {
            confirmed.add(bookingId);
        }

        boolean isConfirmed(String bookingId) {
            return confirmed.contains(bookingId);
        }
    }

    static final class ConsoleConfirmationSender
            implements ConfirmationSender {
        @Override
        public void sendConfirmed(String bookingId, String customerEmail) {
            System.out.println(
                    "Console: confirmed " + bookingId + " for " + customerEmail);
        }
    }

    // File-based adapters simulating an integration environment.
    static final class FileBookingStore implements BookingStore {
        private final Path outputFile;

        FileBookingStore(Path outputFile) {
            this.outputFile = Objects.requireNonNull(outputFile, "outputFile");
        }

        @Override
        public void markConfirmed(String bookingId) {
            appendLine(outputFile, "CONFIRMED: " + bookingId);
        }
    }

    static final class FileConfirmationSender
            implements ConfirmationSender {
        private final Path outboxFile;

        FileConfirmationSender(Path outboxFile) {
            this.outboxFile = Objects.requireNonNull(outboxFile, "outboxFile");
        }

        @Override
        public void sendConfirmed(String bookingId, String customerEmail) {
            appendLine(outboxFile,
                    "TO: " + customerEmail + " | BOOKING: " + bookingId);
        }
    }

    // Helper for adapters; business service never calls this method.
    private static void appendLine(Path file, String line) {
        try {
            Files.writeString(
                    file,
                    line + System.lineSeparator(),
                    StandardCharsets.UTF_8,
                    StandardOpenOption.CREATE,
                    StandardOpenOption.APPEND);
        } catch (IOException exception) {
            throw new IllegalStateException(
                    "Cannot write simulation file: " + file, exception);
        }
    }

    // Composition root may extract part of wiring logic into a helper method.
    static BookingService wire(String profile, Path outputDirectory)
            throws IOException {
        BookingStore store;
        ConfirmationSender sender;

        switch (profile) {
            case "dev":
                store = new InMemoryBookingStore();
                sender = new ConsoleConfirmationSender();
                break;

            case "integration-demo":
                Files.createDirectories(outputDirectory);
                store = new FileBookingStore(
                        outputDirectory.resolve("bookings.log"));
                sender = new FileConfirmationSender(
                        outputDirectory.resolve("notifications.log"));
                break;

            default:
                throw new IllegalArgumentException(
                        "Unsupported APP_PROFILE: " + profile);
        }

        return new BookingService(store, sender);
    }

    public static void main(String[] args) throws IOException {
        String profile = System.getenv("APP_PROFILE");

        if (profile == null || profile.isBlank()) {
            throw new IllegalStateException(
                    "Missing APP_PROFILE. Choose dev or integration-demo.");
        }

        BookingService service = wire(profile, Path.of("demo-output"));
        service.confirm("B-101", "khach@example.com");

        System.out.println("Processed with APP_PROFILE=" + profile);
    }
}
```

### Why does this example meet the goal?

**All of `BookingService` has no** `System.getenv`, `switch(profile)`, `new InMemoryBookingStore`, or `new FileBookingStore`. It only sees two contracts. When implementation choices change, the business code is reused untouched.

`wire(...)` still uses `new`; that is completely normal because **the composition root is the place responsible for instantiation**. Manual DI does not mean banning `new` across the entire application.

### Running both environments on Windows PowerShell

Compile once:

```powershell
javac -encoding UTF-8 Main.java
```

Run in development mode:

```powershell
$env:APP_PROFILE = "dev"
java Main
```

Expected output:

```text
Console: confirmed B-101 for khach@example.com
Processed with APP_PROFILE=dev
```

Switch to integration simulation **without editing or recompiling the service**:

```powershell
$env:APP_PROFILE = "integration-demo"
java Main
```

Console output:

```text
Processed with APP_PROFILE=integration-demo
```

The program creates a `demo-output` directory next to where you ran the command, containing:

```text
demo-output/
  bookings.log       # CONFIRMED: B-101
  notifications.log   # TO: khach@example.com | BOOKING: B-101
```

Each run of `integration-demo` **appends lines** to the two files rather than overwriting them. This merely helps observe differences between adapters. The demo files **do not** provide transactions, real delivery, deduplication, or safety when multiple processes write concurrently.

If running on a Bash-style shell, you can pass the profile like this:

```bash
APP_PROFILE=dev java Main
APP_PROFILE=integration-demo java Main
```

### Why not default automatically to dev?

Missing or mistyped `APP_PROFILE` must be handled at the **configuration boundary**. The example deliberately throws an error instead of silently falling back to `dev`. In a real system, a misconfigured production deployment must not switch to an in-memory repository where data vanishes once the program exits.

Likewise, do not place database passwords, API tokens, or credentials directly in source code. The composition root or adapter configuration system is responsible for fetching, validating, and supplying them appropriately for the deployment environment.

## 5. Swap multiple dependencies together or one by one?

In `wire`, the profile selects **a pair** of `BookingStore` and `ConfirmationSender`. However, these choices **do not have to depend on each other**. Reasonable combinations include:

| Scenario | Store | Sender |
| --- | --- | --- |
| Local business verification | In-memory | Console |
| Data-writing verification | File demo | Console |
| Notification-content verification | In-memory | Recording fake |
| Controlled real integration | Dedicated test database | Sandbox notification adapter |
| Production | Real database adapter | Real email/API/queue adapter |

In larger applications, wiring can be split into small functions:

```java
// Illustrative when configuration grows more complex (not in the runnable example in section 4).
BookingStore chooseStore(AppConfig config) { /* ... */ }
ConfirmationSender chooseSender(AppConfig config) { /* ... */ }
BookingService wire(AppConfig config) {
    return new BookingService(
            chooseStore(config),
            chooseSender(config));
}
```

Here `AppConfig` is a **hypothetical** configuration type. The benefit of this organization appears as the number of choices grows, though you should not extract extra factories/registries just to handle a small `switch`.

Avoid invalid configuration combinations: for example, a profile should allow the real sender only if the environment provides an API key and the system has an error-handling policy. **Adapter selection rules** belong to bootstrap/configuration; **booking confirmation rules** belong to the service.

## 6. Testing in plain Java: replacing adapters with fakes

Swapping implementations is only truly valuable when consumers do not need to launch external technology to be tested. Constructor injection allows a test to build its own **small composition root** with fakes.

Add the following class **outside `Main`**, at the end of `Main.java` from section 4:

```java
class BookingServiceTest {
    static final class RecordingStore implements Main.BookingStore {
        String bookingId;
        int calls;

        @Override
        public void markConfirmed(String bookingId) {
            this.bookingId = bookingId;
            calls++;
        }
    }

    static final class RecordingSender implements Main.ConfirmationSender {
        String bookingId;
        String email;
        int calls;

        @Override
        public void sendConfirmed(String bookingId, String customerEmail) {
            this.bookingId = bookingId;
            email = customerEmail;
            calls++;
        }
    }

    public static void main(String[] args) {
        RecordingStore store = new RecordingStore();
        RecordingSender sender = new RecordingSender();

        Main.BookingService service = new Main.BookingService(store, sender);
        service.confirm("B-202", "test@example.com");

        if (!"B-202".equals(store.bookingId) || store.calls != 1) {
            throw new AssertionError("Store was not called properly");
        }
        if (!"B-202".equals(sender.bookingId)
                || !"test@example.com".equals(sender.email)
                || sender.calls != 1) {
            throw new AssertionError("Sender was not called properly");
        }

        System.out.println("PASS: service works with fake dependencies");
    }
}
```

Run:

```powershell
javac -encoding UTF-8 Main.java
java BookingServiceTest
```

Expected output:

```text
PASS: service works with fake dependencies
```

**Key point:** this test does not call `Main.main()` and does not require `APP_PROFILE`. In unit tests, we pass fakes directly into `BookingService`. If you need to test mapping `APP_PROFILE` to the right adapters, that is a **separate wiring test**; if you need to test writing to files or a database, that is an **adapter/integration test**.

The test above proves the success path and data flow through dependencies. It does not prove the correctness of real storage, real notifications, transactions, or retry behavior.

## 7. Environments should not dictate business rules

A practical boundary is distinguishing **business policy** from **infrastructure mechanism**.

Example to avoid:

```java
void confirm(String bookingId, String email) {
    if ("prod".equals(System.getenv("APP_PROFILE"))) {
        // Apply different confirmation condition.
    } else {
        // Skip business condition in dev.
    }
}
```

If a condition is a business invariant, tests and development environments should check that condition too. If requirements genuinely call for different policies by market, service tier, or customer type, model an **explicitly named and contracted business policy** (e.g., `ConfirmationPolicy`), then choose the selected policy via valid configuration. Do not embed environment checks inside every business method.

Example of receiving a policy through a constructor:

```java
// Conceptual illustration, not part of the standalone example in section 4.
interface ConfirmationPolicy {
    void validate(Booking booking);
}

class BookingServiceWithPolicy {
    private final ConfirmationPolicy policy;

    BookingServiceWithPolicy(ConfirmationPolicy policy) {
        this.policy = java.util.Objects.requireNonNull(policy);
    }
}
```

`Booking` is a hypothetical domain type. The goal here is to point out: **deciding which policy is used** can be wired from the outside, while **the meaning of the policy** must still be designed inside the business domain.

Do not “lower the quality” of business logic merely because the profile is dev or test. Only peripheral dependencies/behaviors that are legitimately meant to be simulated should be swapped.

## 8. Lifecycle and scope when switching environments

Two adapters sharing the same interface can have **very different lifecycle characteristics**:

- `InMemoryBookingStore` in the example holds a `HashSet`. When the process ends, state is lost; `HashSet` is not inherently safe when multiple threads access it concurrently.
- `FileBookingStore` stores data in a file, opening and closing the file per write via `Files.writeString(...)`. This does not automatically solve concurrent writes, atomic updates, deduplication, or consistency across multiple files.
- Real database repositories typically rely on a connection pool, transaction manager, or externally supplied client. The composition root (or lifecycle management system) must decide who creates, shares, and closes those resources.
- Notification adapters using an HTTP client/queue may require timeouts, retries, security config, and error-handling rules. Swapping the class alone does not automatically supply these operational properties.

With **manual DI**, the developer manages scope manually. If a service is created at startup and shared, every dependency inside it must be suitable for sharing. `private final` only keeps the reference stable; it **does not** turn a `HashSet`, HTTP client, or request state into a thread-safe object.

When an adapter owns an `AutoCloseable` resource, bootstrap logic can be structured like this:

```java
// Illustrative resource management pattern, not part of the standalone runnable example.
try (DatabaseClient client = createDatabaseClient(config)) {
    BookingStore store = new JdbcBookingStore(client);
    BookingService service = new BookingService(store, sender);
    runServer(service);
}
```

The names `DatabaseClient`, `JdbcBookingStore`, `config`, `sender`, and `runServer` are **hypothetical**. The point to remember: shared resources are closed at the **appropriate ownership boundary**, not closed by the service on every request.

## 9. Common mistakes when swapping implementations by environment

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| `BookingService` reads the profile and calls `new` on adapters itself. | Service is coupled to implementations and configuration. | Select adapters at the composition root; consumers only accept interfaces. |
| `if (prod)` appears in multiple services. | Scatters environment selection logic; hard to ensure consistent configuration. | Consolidate implementation selection at the startup boundary. |
| Missing profile falls back to `dev`. | Risks accidentally using in-memory storage where durable persistence is required. | Validate required profile and reject unknown values. |
| Test environment uses different business rules than production. | Tests fail to catch real bugs. | Keep the same business logic; swap only adapters or explicitly designed policies. |
| Fake adapter fails to capture the real contract accurately. | Tests pass while real implementations have different failure modes. | Define clear semantics; write contract/integration tests for critical adapters. |
| Using a simple log file as production storage. | Lacks transactions, concurrency control, and full crash recovery. | Use proper infrastructure and dedicated production adapters. |
| Tests depend on global environment variables. | Tests are hard to run in parallel and hard to isolate. | Pass fakes directly to consumers; test wiring separately. |
| Switching profiles at runtime using global state. | Object graph can become inconsistent and lifecycles hard to control. | Choose configuration at bootstrap; if dynamic switching is needed, design a dedicated mechanism with synchronization and resource management. |
| Adapter returns infrastructure types like `ResultSet` across an interface. | Business logic still depends on technology despite using DI. | Design contracts around consumer needs and appropriate domain types. |

In particular, **DI does not make two side effects atomic**. In `BookingService.confirm`, `store` is called before `sender`. If saving succeeds but sending fails, the system can end up in a “confirmed but not notified” state. For production requirements, transactions, an outbox, retries, idempotency, or compensating policies may be needed. This is a reliability decision requiring explicit design, not something obtained automatically by swapping adapters.

## 10. From manual DI to a DI container

When an application has a few dependencies, `Main.main()` and a couple of `wire(...)` methods can stay quite readable. As the number of classes, scopes, and configurations grows, manual assembly can get verbose and error-prone. A DI container can help:

- Register/bind contracts to implementations based on configuration.
- Build dependency graphs from constructors and detect missing configuration.
- Manage scopes, lifecycles, and startup/shutdown hooks according to the container's capabilities.
- Swap implementation selections by profile or container configuration.

However, a container **does not replace design decisions**: interfaces must express accurate contracts; services still need clear required dependencies; profile choices must be valid; scopes must fit; infrastructure errors and transactions must be handled.

You can migrate this example to a container later: replace `wire(...)` with container configuration while keeping `BookingService` and the interfaces as they are. **The core architectural benefits already exist in the plain Java version.**

## 11. Hands-on exercises and self-check

**Exercise 1 — Add a profile.** Add `record-demo` to `wire(...)` using `InMemoryBookingStore` and `FileConfirmationSender`. The goal is to write notifications to a file while keeping booking data in memory. Confirm no line in `BookingService` needs changing.

**Exercise 2 — Catch invalid configuration.** Run the program when `APP_PROFILE` is unset and when its value is `production` (unsupported). Describe when the errors occur and why rejecting immediately at bootstrap is safer than a default `dev` branch.

**Exercise 3 — Swap adapter in a unit test.** Write `FailingSender implements ConfirmationSender` throwing `IllegalStateException` from `sendConfirmed(...)`. Pass it into the service via its constructor alongside `RecordingStore` and observe the call order. Explain why this result does not prove atomicity of the two operations.

**Exercise 4 — Design real adapters.** Draw a production wiring diagram using `JdbcBookingStore`, `EmailConfirmationSender`, and a `DatabaseClient` or HTTP client with its own lifecycle. Indicate where config is read, environment variables are validated, connection pools are created, and resources are closed. You do not need to write a real driver/database.

**Exercise 5 — Choose scope.** If running a multithreaded server, is a shared `InMemoryBookingStore` backed by a `HashSet` sufficient? Should a fresh repository be created per request if confirmations must persist across requests? Propose suitable storage and synchronization.

### Self-check hints

- **Exercise 1:** create the new adapter pair in the `record-demo` branch of bootstrap; the business service keeps the same constructor and `confirm(...)`.
- **Exercise 2:** missing profile throws `IllegalStateException`; unknown profile throws `IllegalArgumentException`. Both are caught at the startup boundary, avoiding silent misconfiguration.
- **Exercise 3:** `RecordingStore` is called before the sender; when the sender throws, the store may already have recorded the write. Determine transaction/outbox/retry policies per business requirements; DI only isolates collaborator provisioning.
- **Exercise 4:** bootstrap supplies clients, config, and adapters to the service; adapters know SQL/email APIs, while `BookingService` knows only the two contracts. Resources are managed at the appropriate scope.
- **Exercise 5:** `HashSet` is unsafe for unsynchronized concurrent updates. Creating a fresh in-memory repository per request would also lose state across requests. Consider durable storage with transactions or proper synchronization/consistency mechanisms.

**Core takeaway:** swapping implementations by environment in manual DI means **changing how the composition root wires dependencies**, without forcing business services to modify code to know which environment they run in. This model puts constructor injection, plain-Java testing, and clear thinking about scope/lifecycle into practice before moving to a DI container.

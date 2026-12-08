# Identifying `new` Calls, `static` Variables, and Global Access That Harm Testability

## 1. The problem is not the `new` keyword, but hidden dependencies

When a business class **creates or looks up its external dependencies on its own**, its constructor does not reveal all the prerequisites needed for the class to operate. To test a simple behavior, a test author may sometimes have to open files, prepare a database, change environment variables, wait on the system clock, or modify a global singleton.

That is a sign to consider **Dependency Injection (DI)**: separating the *use* of a dependency from the *creation, configuration, and wiring* of objects. **Inversion of Control (IoC)** moves creation/wiring decisions to an appropriate boundary, typically the **composition root**. In plain Java, DI does not require a DI container.

Illustrative sketch:

~~~java
final class OrderService {
    void place(String customerId, long amountVnd) {
        PaymentClient client = new PaymentClient(
                System.getenv("PAYMENT_ENDPOINT"));
        client.charge(customerId, amountVnd);

        AuditRegistry.getInstance().record(
                customerId, java.time.Instant.now());
    }
}
~~~

The types `PaymentClient` and `AuditRegistry` are hypothetical components; the snippet only illustrates the coding style, not a standalone program. The `place` method has at least four dependencies **hidden from the constructor**: the payment client, environment configuration, the audit singleton, and the system clock.

Tests struggle to substitute a fake client, a fixed clock, or an isolated audit sink. Real side effects may occur; results depend on the environment and shared state.

**Refactoring goal:** make dependencies that affect behavior, I/O, and lifecycle visible, controllable, and replaceable from the outside while **preserving the business rules**. The goal is not to ban every `new` call or every `static` member.

## 2. Three groups of signals to identify

| Signal | Common pattern | Testing risk | Question to ask |
| --- | --- | --- | --- |
| Self-instantiating collaborators | `new HttpClient(...)`, `new JdbcRepository(...)` | Touches network/DB, cannot choose a fake, hard to close resources | Is this a value object or an infrastructure adapter? |
| Static state or global singleton | `GlobalCache.INSTANCE`, `AppRegistry.getInstance()` | Tests share state, unsafe for parallel execution | Who actually owns and closes this state? |
| Accessing the environment via global APIs | `System.getenv`, `Instant.now`, `UUID.randomUUID` | Non-deterministic results, hard to reproduce | Should we inject a configuration value or a capability to read/generate data? |

The three groups can overlap: a database connection singleton is both global state and an I/O manager. During review, trace the **actual call paths** rather than only searching for keywords.

### Do not equate all system calls with design flaws

`Math.max(a, b)` is a pure computation. `String.valueOf(...)`, `List.of(...)`, or immutable constants rarely cause tests to touch the environment. Conversely, a seemingly simple method that calls `CurrentUserHolder.get()` depends on state tied to a request, thread, or session.

**Side effects** and **non-determinism** are the two characteristics to observe: sending emails, writing files, and calling databases are side effects; wall-clock time, randomness, default locale, or default timezone cause results to vary. A single dependency can have both.

## 3. Classifying `new` calls: business object or infrastructure?

`new` is normal Java syntax. Constructor injection is not meant to eliminate every object creation. What matters is **where the creation responsibility belongs**.

| Creation call | Usually reasonable handling | Reason |
| --- | --- | --- |
| `new OrderSummary(...)`, `new Money(...)` | Keep in the use case | Creates a business value/result |
| `new ArrayList<>()`, `new StringBuilder()` | Keep local | No external lifecycle scope needs managing |
| `new PriceCalculator(config)` | Evaluate based on need for change | Stable pure logic can use a concrete type |
| `new HttpPaymentGateway(...)` | Usually move to composition root | Configurable I/O adapter, needs faking or sharing |
| `new FileOutputStream(...)` | Define clear factory/owner | Resource requires closing and may fail on open |
| `Executors.newFixedThreadPool(...)` | Usually manage at application boundary | Must be shut down and coordinate tasks |
| `new Random()` inside a rule requiring deterministic tests | Consider injecting a random source | Hard to control test outcomes |

Example of **keeping `new`**:

~~~java
OrderSummary result = new OrderSummary(orderId, amountVnd, issuedAt);
~~~

This is creating a result. There is no clear benefit to adding an `OrderSummaryFactory` just to avoid the `new` keyword.

Example that **needs consideration for extraction**:

~~~java
// Illustrative code: the service creates an HTTP adapter on every call.
HttpPaymentGateway gateway = new HttpPaymentGateway(url, token);
gateway.charge(orderId, amountVnd);
~~~

In this case, the use case is deciding the provider, network configuration, and lifecycle. Constructor-injecting a `PaymentGateway` separates those responsibilities. If a fresh instance is needed per task, inject a factory with a clear contract rather than holding an open client for too long.

## 4. `static` is not necessarily bad: distinguishing immutable and mutable

| Static pattern | Assessment |
| --- | --- |
| `static final int LIMIT = 100` | Immutable constant, usually safe |
| Pure `static long sum(long a, long b)` | Usually safe; no need for an interface just to avoid static |
| `static final List<String> EVENTS = new ArrayList<>()` | Holds **global mutable state** even though the reference is final |
| `static Map<String, Session> ACTIVE` | Risks state bleed, leaks, and races |
| `static final ApiClient CLIENT = ...` | May hide connections, configuration, and ownership |
| `static ThreadLocal<RequestContext> CURRENT` | Requires scope, cleanup, and context propagation management |

A common misconception:

~~~java
final class SharedEvents {
    static final java.util.List<String> EVENTS =
            new java.util.ArrayList<>();
}
~~~

`final` only prevents reassigning the `EVENTS` reference; it does not prevent `EVENTS.add(...)`. Two tests running in the same JVM can observe each other's data. Under parallel execution, `ArrayList` is also not designed for unsynchronized concurrent writes.

Conversely:

~~~java
final class MoneyMath {
    private MoneyMath() {}

    static long add(long baseVnd, long feeVnd) {
        return Math.addExact(baseVnd, feeVnd);
    }
}
~~~

There is no clear reason to create a `MoneyMathInterface`. The function neither reads/writes shared state nor calls infrastructure; tests can call it directly.

### Global singleton vs. deliberately wired singleton

Two objects can share **one instance**, yet their dependency relationships differ drastically:

- `GlobalNotifier.instance().send(...)`: the business class **looks up** a global dependency itself, and its constructor does not declare it.
- `new OrderService(sharedNotifier)`: the composition root chooses and passes the dependency, and the constructor declares it explicitly.

DI does not require every service to have its own separate instance. It allows **sharing and lifecycle to be managed where responsibility belongs**, rather than scattered across business classes.

## 5. Which global accesses should move to the boundary?

| Access in business logic | Consequence | Usually reasonable seam |
| --- | --- | --- |
| `Instant.now()`, `LocalDate.now()` | Tests depend on wall-clock time and timezone | Inject JDK's `Clock` |
| `UUID.randomUUID()` | ID changes on every run | Inject `IdGenerator`/`Supplier<String>` with a clear contract |
| `System.getenv(...)` / `System.getProperty(...)` | Depends on deployment environment | Read and validate at startup; inject a configuration value object |
| `DriverManager.getConnection(...)` | Opens a real DB, needs closing/transactions | Repository adapter and pool/factory |
| `Files.writeString(...)`, `new FileWriter(...)` | Touches filesystem, write permissions, and cleanup | Storage port and file adapter |
| `Services.get(SomeType.class)` | Service locator hides dependencies | Constructor injection or dedicated factory |
| `ThreadLocal.get()` | Per-thread state, can drift across requests | Pass context via method or scope manager |
| `System.out.println(...)` for sending notifications | Output tied to the console | Purpose-built sender/adapter |

There is no need to wrap every JDK API in a custom interface. `Clock` is already an abstraction for time. Configuration that does not change per request can be represented by a value object instead of a generic `ConfigProvider`.

`ThreadLocal` requires special care: thread pools reuse threads. Without clearing it in a `finally` block, data from an old request can be read by a new request. Handing work off to another thread also does not automatically carry context along. Replacing global state with a `ThreadLocal` does not guarantee the right scope.

## 6. Diagramming hidden dependencies before refactoring

Before:

~~~mermaid
flowchart TB
    Service["OrderService"]
    Env["System.getenv"]
    Time["Instant.now"]
    IDs["UUID.randomUUID"]
    Static["GlobalNotifier.instance"]
    Store["new FileOrderRepository"]
    Service --> Env
    Service --> Time
    Service --> IDs
    Service --> Static
    Service --> Store
~~~

After:

~~~mermaid
flowchart TB
    Root["App.main / Composition root"]
    Service["OrderService"]
    Repo["OrderRepository port"]
    Notify["NoticeSender port"]
    Clock["Clock"]
    ID["IdGenerator port"]
    File["FileOrderRepository"]
    Console["ConsoleNoticeSender"]
    Root -->|"creates, selects, injects"| Service
    Root -->|"opens and owns"| File
    Root -->|"creates"| Console
    Root -->|"provides"| Clock
    Root -->|"provides"| ID
    Service --> Repo
    Service --> Notify
    Service --> Clock
    Service --> ID
    File -.->|"implements"| Repo
    Console -.->|"implements"| Notify
~~~

**The key shift:** the service only knows the capabilities it needs; the composition root knows **how to create** and **which concrete objects** to use. This is constructor injection in plain Java, without needing a DI container.

## 7. Before refactoring: a service that is hard to isolate

The snippet below is an **illustrative sketch**, not a standalone compilable program because the adapter/global registry types are application-defined:

~~~java
final class LegacyOrderService {
    void place(String customerId, long amountVnd) throws Exception {
        String file = System.getenv("ORDER_FILE");
        String id = java.util.UUID.randomUUID().toString();
        java.time.Instant createdAt = java.time.Instant.now();

        FileOrderRepository repo = new FileOrderRepository(file);
        repo.save(new OrderRecord(id, customerId, amountVnd, createdAt));

        GlobalNotificationService.getInstance()
                .send(customerId, "Order received " + id);
    }
}
~~~

The signals:

1. `System.getenv` makes behavior depend on process-wide configuration.
2. `UUID.randomUUID` and `Instant.now` make exact output assertions difficult.
3. `new FileOrderRepository` opens infrastructure inside the use case with no visible closing rule.
4. `GlobalNotificationService` is a hidden service locator/singleton; tests struggle to replace it with an isolated fake.
5. If saving succeeds but sending the notification fails, no business consistency handling is expressed.

Instead of writing tests that mutate global fields via reflection or hit real files/networks, turn those boundaries into **explicit dependencies**.

## 8. After refactoring: a plain Java example with constructor injection

This is a complete program that runs on **Java 11 or later**, with no Spring or mocking frameworks. Save it as **`RefactorToDiDemo.java`**:

~~~java
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicLong;

public final class RefactorToDiDemo {

    public interface OrderRepository {
        void save(OrderRecord order) throws IOException;
    }

    public interface NoticeSender {
        void send(String customerId, String message);
    }

    public interface IdGenerator {
        String nextId();
    }

    // Value object created by business logic: new in the use case remains appropriate.
    public static final class OrderRecord {
        private final String id;
        private final String customerId;
        private final long amountVnd;
        private final Instant createdAt;

        public OrderRecord(
                String id, String customerId,
                long amountVnd, Instant createdAt) {
            if (id == null || id.isBlank()) {
                throw new IllegalArgumentException("Invalid id");
            }
            if (customerId == null || customerId.isBlank()) {
                throw new IllegalArgumentException("Invalid customerId");
            }
            if (amountVnd <= 0) {
                throw new IllegalArgumentException("amountVnd must be positive");
            }
            this.id = id;
            this.customerId = customerId;
            this.amountVnd = amountVnd;
            this.createdAt = Objects.requireNonNull(createdAt, "createdAt");
        }

        public String id() { return id; }
        public String customerId() { return customerId; }
        public long amountVnd() { return amountVnd; }
        public Instant createdAt() { return createdAt; }
    }

    public static final class OrderService {
        private final OrderRepository repository;
        private final NoticeSender notices;
        private final Clock clock;
        private final IdGenerator ids;
        private final long minimumVnd;

        public OrderService(
                OrderRepository repository,
                NoticeSender notices,
                Clock clock,
                IdGenerator ids,
                long minimumVnd) {
            this.repository =
                    Objects.requireNonNull(repository, "repository");
            this.notices = Objects.requireNonNull(notices, "notices");
            this.clock = Objects.requireNonNull(clock, "clock");
            this.ids = Objects.requireNonNull(ids, "ids");
            if (minimumVnd <= 0) {
                throw new IllegalArgumentException("minimumVnd must be positive");
            }
            this.minimumVnd = minimumVnd;
        }

        public OrderRecord place(String customerId, long amountVnd)
                throws IOException {
            if (customerId == null || customerId.isBlank()) {
                throw new IllegalArgumentException("Invalid customerId");
            }
            if (amountVnd < minimumVnd) {
                throw new IllegalArgumentException("Amount below minimum");
            }

            String id = Objects.requireNonNull(ids.nextId(), "id");
            OrderRecord record = new OrderRecord(
                    id, customerId, amountVnd, clock.instant());

            repository.save(record);
            notices.send(customerId, "Order received " + record.id());
            return record;
        }
    }

    // Adapter owns the writer and is responsible for closing it.
    public static final class FileOrderRepository
            implements OrderRepository, AutoCloseable {
        private final BufferedWriter writer;

        public FileOrderRepository(Path file) throws IOException {
            writer = Files.newBufferedWriter(
                    Objects.requireNonNull(file, "file"),
                    StandardCharsets.UTF_8,
                    StandardOpenOption.CREATE,
                    StandardOpenOption.APPEND);
        }

        @Override
        public void save(OrderRecord order) throws IOException {
            writer.write(order.id() + "," + order.customerId()
                    + "," + order.amountVnd()
                    + "," + order.createdAt());
            writer.newLine();
            writer.flush();
        }

        @Override
        public void close() throws IOException {
            writer.close();
        }
    }

    public static final class ConsoleNoticeSender implements NoticeSender {
        @Override
        public void send(String customerId, String message) {
            System.out.println("TO " + customerId + ": " + message);
        }
    }

    public static final class SequentialIdGenerator implements IdGenerator {
        private final AtomicLong counter = new AtomicLong();

        @Override
        public String nextId() {
            return "ORDER-" + counter.incrementAndGet();
        }
    }

    public static void main(String[] args) throws IOException {
        // Composition root: new is used for its proper wiring responsibility.
        try (FileOrderRepository repository =
                new FileOrderRepository(Path.of("refactor-orders.csv"))) {
            OrderService service = new OrderService(
                    repository,
                    new ConsoleNoticeSender(),
                    Clock.systemUTC(),
                    new SequentialIdGenerator(),
                    1_000);

            OrderRecord result = service.place("customer-123", 150_000);
            System.out.println(
                    "SAVED " + result.id() + " AT " + result.createdAt());
        }
    }
}
~~~

Compile and run:

~~~bash
javac RefactorToDiDemo.java
java RefactorToDiDemo
~~~

Illustrative console output (actual timestamp varies):

~~~text
TO customer-123: Order received ORDER-1
SAVED ORDER-1 AT <UTC timestamp at runtime>
~~~

The program appends one line to `refactor-orders.csv`. The sequential generator is for illustration only: when a new process starts, it restarts from `ORDER-1`, so **it does not guarantee unique IDs across runs or processes**. Real systems require an appropriate ID strategy and idempotency.

### What was decoupled

- `OrderService` knows nothing about file paths, reads no environment variables, and knows nothing about the console sender.
- `Clock` and `IdGenerator` are injected, making test results deterministic.
- `OrderRepository` and `NoticeSender` are ports replaceable with fakes.
- `minimumVnd` is a configuration value validated in the constructor.
- `FileOrderRepository` is created and closed at the composition root via `try-with-resources`.
- `OrderService` still uses `new OrderRecord(...)` to create a **business result**, and there is nothing wrong with that `new` call.

**Example limitation:** if `repository.save(...)` succeeds and then `notices.send(...)` fails, the order may still have been saved. DI does not create a transaction spanning two side effects. A real application may need an outbox, processing status, and business-appropriate retry/idempotency.

## 9. Testing after refactoring in plain Java

After replacing hidden dependencies with constructor injection, unit tests can use fakes without opening files, modifying environment variables, or touching global singletons.

Create **`RefactorToDiDemoTest.java`** in the same directory:

~~~java
import java.io.IOException;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;

public final class RefactorToDiDemoTest {

    static final class MemoryOrders implements RefactorToDiDemo.OrderRepository {
        final List<RefactorToDiDemo.OrderRecord> saved = new ArrayList<>();
        boolean failNext;

        @Override
        public void save(RefactorToDiDemo.OrderRecord record)
                throws IOException {
            if (failNext) {
                throw new IOException("Simulated storage error");
            }
            saved.add(record);
        }
    }

    static final class RecordingNotices implements RefactorToDiDemo.NoticeSender {
        int calls;
        String lastCustomer;
        String lastMessage;

        @Override
        public void send(String customerId, String message) {
            calls++;
            lastCustomer = customerId;
            lastMessage = message;
        }
    }

    static void check(boolean valid, String message) {
        if (!valid) {
            throw new AssertionError(message);
        }
    }

    static void expectInvalid(Runnable action) {
        try {
            action.run();
        } catch (IllegalArgumentException expected) {
            return;
        }
        throw new AssertionError("Must reject invalid input");
    }

    public static void main(String[] args) throws IOException {
        MemoryOrders repository = new MemoryOrders();
        RecordingNotices notices = new RecordingNotices();

        Clock fixed = Clock.fixed(
                Instant.parse("2026-01-01T00:00:00Z"),
                ZoneOffset.UTC);
        RefactorToDiDemo.IdGenerator ids = () -> "TEST-001";
        RefactorToDiDemo.OrderService service =
                new RefactorToDiDemo.OrderService(
                        repository, notices, fixed, ids, 1_000);

        RefactorToDiDemo.OrderRecord result =
                service.place("customer-A", 150_000);

        check("TEST-001".equals(result.id()), "ID must be fixed");
        check(result.createdAt().equals(
                Instant.parse("2026-01-01T00:00:00Z")),
                "Time must be fixed");
        check(repository.saved.size() == 1,
                "Must save exactly one order");
        check(repository.saved.get(0) == result,
                "Must save the same returned result");
        check(notices.calls == 1, "Must send one notice");
        check("customer-A".equals(notices.lastCustomer),
                "Wrong recipient");
        check(notices.lastMessage.contains("TEST-001"),
                "Notice does not contain ID");

        // Invalid input is rejected before touching adapters.
        expectInvalid(() -> {
            try {
                service.place(" ", 150_000);
            } catch (IOException unexpected) {
                throw new AssertionError(unexpected);
            }
        });
        expectInvalid(() -> {
            try {
                service.place("customer-A", 500);
            } catch (IOException unexpected) {
                throw new AssertionError(unexpected);
            }
        });
        check(repository.saved.size() == 1,
                "Invalid input must not be saved");
        check(notices.calls == 1,
                "Invalid input must not trigger send");

        // Repository failure must not trigger notification.
        repository.failNext = true;
        try {
            service.place("customer-B", 200_000);
            throw new AssertionError("Must throw IOException");
        } catch (IOException expected) {
            check(notices.calls == 1,
                    "Do not send if saving fails");
        }

        System.out.println("All tests passed.");
    }
}
~~~

Run:

~~~bash
javac RefactorToDiDemo.java RefactorToDiDemoTest.java
java RefactorToDiDemoTest
~~~

The test fixes time and ID, uses an in-memory list for the repository, and uses a recording sender for calls. It verifies business outcomes, invalid input handling, side-effect ordering, and failure paths **without a DI container**.

The fake `ids = () -> "TEST-001"` returns a fixed ID to test a single order placement; it is not suitable for testing uniqueness across multiple calls. When a test requires distinct codes, build a fake generator emitting a predetermined sequence of IDs.

Unit tests for `OrderService` also do not prove that the file adapter actually writes data correctly. Separate integration tests are needed for `FileOrderRepository`, writer lifecycle, and filesystem factors. Separating the two test levels prevents environment failures from masking business logic bugs.

## 10. Refactoring step by step to preserve existing behavior

Avoid replacing every `new`, `static`, and global access all at once. Refactoring can inadvertently alter side-effect ordering, configuration semantics, ownership, or scope.

A practical sequence:

1. **Pick one hard-to-test flow.** Document why running tests currently requires touching a DB/file/network or resetting static state.
2. **Write characterization tests for existing behavior** in an isolated environment without unintended side effects. Capture inputs/outputs, notifications, state, and failure cases.
3. **Map actual dependencies.** Trace from the use case through constructors, `new` calls, static factories, singletons, service locators, and global APIs.
4. **Classify dependencies.** Keep value objects and pure functions; prioritize seams for I/O, time, randomness/IDs, configuration, and shared state.
5. **Move one non-deterministic source first**, such as injecting `Clock` and using `Clock.fixed` in tests.
6. **Extract one adapter**, such as `OrderRepository`, and instantiate it at the composition root. If a legacy API cannot be changed, wrap it in an adapter implementing the port.
7. **Turn static globals into explicitly provided dependencies**, without turning short-lived request context into a singleton field.
8. **Preserve behavior and test continuously**, verifying happy paths, invalid inputs, and side-effect ordering.
9. **Define lifecycle**, including where files/clients/pools are created, borrowed, and closed, even when startup fails midway.
10. **Repeat** at the next boundary; do not create abstractions merely to satisfy a keyword-removal quota.

Even switching `Instant.now()` to `clock.instant()`, supplying `Clock.systemUTC()` at startup and `Clock.fixed(...)` in tests, substantially improves time testability.

## 11. Choosing the right seam: constructor, method, factory, or adapter?

| Need | Suitable tool | Things to watch |
| --- | --- | --- |
| Service always needs a configured repository/client | Constructor injection | Ensure the dependency lives long enough |
| Each request has a different identity/tenant | Method injection or request-scoped service | Do not hold request state in a singleton |
| Each task needs a new session/transaction | Factory creating per-task resources | Caller/scope manager must close it |
| Resolve dependency for the active scope | Scoped provider/proxy if environment supports it | Do not cache stale request objects |
| Replace a hard-to-modify legacy API | Adapter implementing a port | Contain legacy details at the boundary |
| Need deterministic time | Java's `Clock` | No need for a custom interface |
| Read configuration at startup | Configuration value object | Validate at startup; avoid global reads in use cases |
| Scattered mutable static cache | Injected owner/instance | Define thread safety and scope |

A common mistake is fixing `GlobalCurrentUser.get()` by injecting **one concrete `RequestContext`** into a shared service. Constructor injection is present, yet a **captive dependency** still occurs. Pass the information per call or construct the graph per request.

A DI container can later manage resolution, scope, and lifecycle; it does not replace decisions about contracts, ownership, and business data.

## 12. Forms of "refactoring" that do not solve the problem

| Change | Remaining problem | Better direction |
| --- | --- | --- |
| `new HttpClient` → `HttpClient.INSTANCE` | Global dependency remains hidden | Inject adapter/client |
| Adding `static setClientForTest` | Tests can interfere with each other, races | Per-test-instance fake |
| Using reflection to mutate private static fields | Coupled to implementation details | Seam via constructor/factory |
| Replacing `new` with `ServiceLocator.get(...)` | Only changes where the dependency is hidden | Declare contract in constructor |
| Generic `Object create(String)` factory | Loses static typing, requires casts | Typed dedicated factory |
| Keeping `static final` mutable cache and resetting after tests | State is still shared across tests | Move to instance/scope |
| Turning a singleton into a bean while keeping request state | Scope is still wrong | Pass via method or request factory |
| Letting garbage collector "close" files | Resource leaks | `try-with-resources`/clear owner |
| Mocking pure computations too | Tests couple to implementation details | Use real implementation for deterministic logic |
| Changing both business logic and infrastructure in one commit | Hard to pinpoint root cause of bugs | Swap one seam at a time and run corresponding tests |

The right question is not "are there any `static` or `new` left?" but **"have the elements that cause side effects, depend on the environment, or vary behavior been brought under the assembler's control?"**

## 13. Checklist for reading a hard-to-test class

Inspect in order:

- **Constructor:** Are required dependencies visible? Does the constructor `new` HTTP/DB/files or read the environment directly?
- **Fields:** Are there static mutable state, global singletons, caches holding request data, or expired resources?
- **Methods:** Are there adapter `new` calls, `Instant.now`, `UUID.randomUUID`, `ThreadLocal.get`, `System.getenv`, or service locators?
- **Composition root:** Who selects implementations, configures them, creates them, and shares instances?
- **Lifecycle:** Who opens, who borrows, who closes; how does cleanup work on partial startup failure; who guarantees safety across threads?
- **Tests:** Can the use case be instantiated with `new` and plain Java fakes? Are there separate tests for adapters, wiring, and resources?
- **Scope boundaries:** Are value objects and pure helpers kept as-is instead of creating pointless interfaces/factories?

A concrete audit table:

| Discovered dependency | Current source | Should extract? | Destination |
| --- | --- | --- | --- |
| Time | `Instant.now()` | Yes if deterministic testing is needed | `Clock` |
| ID | `UUID.randomUUID()` | Yes if behavior/tests need control | `IdGenerator` |
| File repository | `new` inside use case | Yes | Port + adapter at composition root |
| Notifications | Global singleton | Yes | Injected `NoticeSender` |
| Order result | `new OrderRecord(...)` | Usually no | Keep in use case |
| Temporary string builder | `new StringBuilder()` | No | Keep local |

## 14. Practice exercises

**Exercise 1 — Classifying `new`.** A method contains `new ArrayList<>()`, `new Invoice(...)`, `new HttpClient(...)`, and `new FileWriter(...)`. Choose which calls to keep vs. move to the composition root, explaining based on responsibility and I/O rather than class names alone.

**Exercise 2 — `static final` yet mutable.** A service has `static final Map<String, Cart> CARTS`. Why does `final` fail to keep tests independent? Design an injected `CartRepository` and determine its appropriate business scope.

**Exercise 3 — `Clock` and characterization tests.** A `ReportService` calls `Instant.now()` and writes a file. Record current behavior in a temporary directory, then switch to `Clock` and `ReportStore` so business tests run without files.

**Exercise 4 — Notification singleton.** An `EmailService` calls `GlobalMailer.instance().send(...)`. Design a `MailSender` port, inject it via constructor, instantiate the adapter at the composition root, and write a fake recording calls.

**Exercise 5 — Executor lifecycle.** A class creates an `ExecutorService` in its constructor without calling `shutdown()`. Identify the owner, scope, and sequence for stopping intake/awaiting tasks/closing the executor.

**Exercise 6 — DI with the wrong scope.** A singleton `AuditService` stores a concrete `RequestContext` in a field via constructor. Reproduce the bug where request B uses request A's context, then fix it with method injection or a request factory.

**Exercise 7 — Partial side effects.** Modify the fake sender to throw an error after the repository saves successfully. Observe the remaining state and propose retry/idempotency or an outbox. Why doesn't DI handle consistency automatically?

**Exercise 8 — Refactoring in small commits.** Plan four steps for a service currently using `System.getenv`, `UUID.randomUUID`, `Files.writeString`, and a notification singleton. Each step must describe the seam created and its accompanying test.

**Conclusion:** Refactoring to Dependency Injection is not a witch hunt against every `new` and `static`. Identify dependencies that **cause side effects, depend on the environment, hold shared state, or require lifecycle management**. Moving creation/selection decisions to the composition root, declaring required dependencies via constructors, and testing in plain Java makes code easier to change even before adopting a DI container.

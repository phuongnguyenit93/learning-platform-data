# Selecting an Implementation from Startup Configuration

## 1. The problem: one contract, multiple implementations

An application may need to send events to the console when running locally, yet write events to a file in another deployment. Even as the environment changes, business code should only perform `publish` against a unified contract.

If a service reads environment variables itself and calls `new` on concrete classes, it ends up both executing business logic and knowing how to select and create dependencies. This makes it harder to add new implementations, test the service in isolation, or manage resources such as file writers, connection pools, and HTTP clients.

In the **Component Selection** chapter of the **Dependency Injection (DI)** module, we solve this problem by:

1. Reading, normalizing, and validating **startup configuration** at the application boundary.
2. Selecting **one concrete implementation** that satisfies the same abstraction.
3. Creating objects and wiring dependencies at the **composition root**.
4. Injecting the abstraction into the service via constructor, and keeping that selection stable for the intended lifetime.
5. Managing resource lifecycles and testing with plain Java before needing a DI container.

This applies **Inversion of Control (IoC)**: the service receives dependencies chosen externally, while decisions about *which implementation to pick, where to create it, and when to close it* live in the wiring layer.

**Lesson objectives:** distinguish startup implementation selection from runtime per-call selection; learn how to fail fast on invalid configuration; implement a framework-free Java example; and identify the right places to manage scope, ownership, shutdown, and testing.

## 2. What is startup configuration?

**Startup configuration** is the data an application reads when it starts up to decide how to wire the system. It can come from environment variables, command-line arguments, config files, or a preloaded configuration source. After reading and validating it, we usually convert it into a **strongly typed configuration object**, avoiding letting services read arbitrary strings directly.

For example:

| Setting | Example value | Meaning |
| --- | --- | --- |
| `ORDER_EVENT_SINK` | `console` | Selects the adapter that writes events to stdout |
| `ORDER_EVENT_SINK` | `file` | Selects the adapter that writes events to a file |
| `ORDER_EVENT_FILE` | `orders.log` | File path, required only when in `file` mode |

These values can vary across deployment environments; the business service still depends on an `EventSink` interface, not directly on environment variable names or file paths.

### 2.1. "Selecting at startup" vs. "selecting while processing"

Suppose a service is created once when the application starts:

```java
EventSink sink = selectAndCreate(config); // selected once
OrderService service = new OrderService(sink);
```

If `config` selects `file`, then every call to `service.place(...)` during that instance's lifetime uses the injected file sink. An operator modifying an external environment variable **does not automatically switch the implementation of a running instance**. Applying new configuration requires a dedicated reload/rebuild mechanism or restarting the application.

If the requirement is to choose a separate sink for **each request**, **tenant**, or **event type**, that is a runtime selection problem: you can pass parameters per call, inject a router/factory, or build a routing policy. Do not force a service to call `System.getenv` in every method to simulate runtime configurability.

## 3. Why select at the composition root?

### 3.1. Config-coupled design: hard to test and hard to extend

```java
// Example to avoid: selecting infrastructure inside a business service.
final class OrderService {
    private final EventSink sink;

    OrderService() {
        String mode = System.getenv("ORDER_EVENT_SINK");
        if ("file".equalsIgnoreCase(mode)) {
            sink = new FileEventSink(/* path from environment */);
        } else {
            sink = new ConsoleEventSink();
        }
    }
}
```

This is **pseudocode**, not independently compilable because file creation and `IOException` handling are omitted. It illustrates three problems:

- The service is tightly coupled to environment variables and infrastructure classes; tests must manipulate the real environment or produce unintended output.
- Misconfigured values like `fiel` easily fall into the default branch and cause the application to write to the wrong destination.
- Responsibility for closing `FileEventSink` is unclear, because the service both uses and creates a resource with its own lifecycle.

### 3.2. Separating selection into two layers

A clearer structure has two parts:

- **Configuration + composition root layer:** reads configuration, validates it, decides on the implementation, creates the instance, and passes it into the constructor.
- **Business layer:** knows only the abstraction and the operations it needs, such as `EventSink.publish(...)`.

```mermaid
flowchart TD
    Env["Environment variables / startup args"]
    Config["AppConfig: parse + validate"]
    Root["Composition root"]
    Console["ConsoleEventSink"]
    File["FileEventSink"]
    Service["OrderService"]

    Env --> Config
    Config --> Root
    Root -->|"mode=console: create"| Console
    Root -->|"mode=file: create"| File
    Root -->|"inject EventSink"| Service
    Service -.->|"publish(...)"| Console
    Service -.->|"publish(...)"| File
```

The two dashed edges represent **two possible implementations**, not that a single `OrderService` instance must call both sinks. At startup, the root selects one branch and injects the chosen instance.

## 4. Designing an environment-independent contract

We use the contract:

```java
interface EventSink {
    void publish(String orderId, java.time.Instant createdAt)
            throws java.io.IOException;
}
```

`OrderService` depends on `EventSink`, unaware of whether the sink is console or file:

```java
final class OrderService {
    private final EventSink sink;
    private final java.time.Clock clock;

    OrderService(EventSink sink, java.time.Clock clock) {
        this.sink = java.util.Objects.requireNonNull(sink, "sink");
        this.clock = java.util.Objects.requireNonNull(clock, "clock");
    }

    void place(String orderId) throws java.io.IOException {
        if (orderId == null || orderId.trim().isEmpty()) {
            throw new IllegalArgumentException("orderId must not be blank");
        }
        sink.publish(orderId, java.time.Instant.now(clock));
    }
}
```

Constructor injection shows that the service **needs two dependencies**: an `EventSink` and a `Clock`. `Clock` is built into the JDK, allowing the real clock to be replaced with `Clock.fixed` during testing. `orderId` is **per-operation data**, not a parameter for selecting an implementation at startup.

What must remain consistent is the **semantic meaning of the contract**. If the console sink and file sink have different semantics (for example, one is best-effort while the other guarantees durable storage), the contract must clearly specify reliability, error handling, and event ordering; matching method signatures alone does not guarantee substitutability.

## 5. Complete example: selecting console or file at startup

The example below runs on **JDK 11 or later**. Configuration must specify `console` or `file` mode. If `file` is chosen, the application also requires a file path. `App` reads the configuration once, then wires `OrderService` and keeps resources alive until execution finishes.

Create **`App.java`**:

```java
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.time.Clock;
import java.time.Instant;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;

interface EventSink {
    void publish(String orderId, Instant createdAt) throws IOException;
}

// Adapter holds no closeable resources.
final class ConsoleEventSink implements EventSink {
    @Override
    public void publish(String orderId, Instant createdAt) {
        System.out.println(orderId + " at " + createdAt);
    }
}

// Stateful-lifecycle adapter: the owner must call close().
final class FileEventSink implements EventSink, AutoCloseable {
    private final BufferedWriter writer;

    FileEventSink(Path path) throws IOException {
        writer = Files.newBufferedWriter(
            path,
            StandardCharsets.UTF_8,
            StandardOpenOption.CREATE,
            StandardOpenOption.APPEND
        );
    }

    @Override
    public void publish(String orderId, Instant createdAt) throws IOException {
        writer.write(orderId + " at " + createdAt);
        writer.newLine();
    }

    @Override
    public void close() throws IOException {
        writer.close();
    }
}

final class OrderService {
    private final EventSink sink;
    private final Clock clock;

    OrderService(EventSink sink, Clock clock) {
        this.sink = Objects.requireNonNull(sink, "sink");
        this.clock = Objects.requireNonNull(clock, "clock");
    }

    void place(String orderId) throws IOException {
        if (orderId == null || orderId.trim().isEmpty()) {
            throw new IllegalArgumentException("orderId must not be blank");
        }
        sink.publish(orderId, Instant.now(clock));
    }
}

enum SinkMode {
    CONSOLE, FILE
}

// Configuration object parsed and validated at startup.
final class AppConfig {
    final SinkMode mode;
    final Path filePath; // Only populated when mode == FILE.

    private AppConfig(SinkMode mode, Path filePath) {
        this.mode = mode;
        this.filePath = filePath;
    }

    static AppConfig fromEnvironment(Map<String, String> env) {
        Objects.requireNonNull(env, "env");
        String raw = env.get("ORDER_EVENT_SINK");
        if (raw == null || raw.trim().isEmpty()) {
            throw new IllegalArgumentException(
                "Missing ORDER_EVENT_SINK (console or file)");
        }

        String normalized = raw.trim().toLowerCase(Locale.ROOT);
        switch (normalized) {
            case "console":
                return new AppConfig(SinkMode.CONSOLE, null);
            case "file":
                String file = env.get("ORDER_EVENT_FILE");
                if (file == null || file.trim().isEmpty()) {
                    throw new IllegalArgumentException(
                        "ORDER_EVENT_FILE is required for file mode");
                }
                return new AppConfig(SinkMode.FILE, Path.of(file.trim()));
            default:
                throw new IllegalArgumentException(
                    "Unsupported ORDER_EVENT_SINK: " + raw);
        }
    }
}

public final class App {
    public static void main(String[] args) throws IOException {
        // Read environment only once at the application startup boundary.
        AppConfig config = AppConfig.fromEnvironment(System.getenv());
        Clock clock = Clock.systemUTC();

        if (config.mode == SinkMode.CONSOLE) {
            runApplication(new ConsoleEventSink(), clock);
        } else {
            // Composition root owns FileEventSink and closes it after use.
            try (FileEventSink ownedSink =
                     new FileEventSink(config.filePath)) {
                runApplication(ownedSink, clock);
            }
        }
    }

    private static void runApplication(EventSink sink, Clock clock)
            throws IOException {
        // Same constructor across both configurations.
        OrderService orders = new OrderService(sink, clock);
        orders.place("O-100");
    }
}
```

### 5.1. Running on Windows PowerShell

Compile in the directory containing `App.java`:

```powershell
javac App.java
```

Run in console mode:

```powershell
$env:ORDER_EVENT_SINK = "console"
java App
```

Output looks like:

```text
O-100 at 2026-01-01T12:34:56Z
```

The timestamp above is just for format illustration; in a real run, it is the current UTC time provided by `Clock.systemUTC()`.

Switch to file mode by running **a new process**:

```powershell
$env:ORDER_EVENT_SINK = "file"
$env:ORDER_EVENT_FILE = "orders.log"
java App
```

The file `orders.log` is created if absent and event `O-100` is appended. Because `StandardOpenOption.APPEND` is used, running multiple times appends rather than overwriting the file. On Linux/macOS, you can configure equivalently with `ORDER_EVENT_SINK=console java App`, or `ORDER_EVENT_SINK=file ORDER_EVENT_FILE=orders.log java App`.

### 5.2. Reading the wiring flow

```mermaid
sequenceDiagram
    participant Env as Environment
    participant Root as App / composition root
    participant Sink as Concrete EventSink
    participant Service as OrderService

    Root->>Env: read environment variables
    Env-->>Root: ORDER_EVENT_SINK, ORDER_EVENT_FILE
    Root->>Root: parse + validate AppConfig
    Root->>Sink: create ConsoleEventSink or FileEventSink
    Root->>Service: new OrderService(sink, clock)
    Root->>Service: place("O-100")
    Service->>Sink: publish(orderId, now)
    opt FILE mode
      Root->>Sink: close() after service finishes
    end
```

Note three boundaries:

1. **The implementation selection decision** happens only at startup. There is no `if (mode)` inside `OrderService`.
2. **Creation and injection** are two consecutive steps: the root picks/creates `ConsoleEventSink` or `FileEventSink`, then passes it into the constructor.
3. **Lifecycle**: the root owns the file sink and uses `try-with-resources`; the service only borrows `EventSink`. The interface it uses does not expose `close()`, preventing the service from closing a shared resource on its own.

In a long-lived server application, the composition root must keep `FileEventSink` open for the entire time consumers are using it, and close it only after stopping new requests and waiting for related tasks to complete. The console example above executes one operation and exits immediately to make the scope easy to observe.

## 6. Handling invalid configuration: fail fast with clear messages

A configuration error at startup should normally be caught **before the application accepts work**. `AppConfig.fromEnvironment` enforces these rules:

| Configuration | Expected outcome |
| --- | --- |
| Missing `ORDER_EVENT_SINK` | Throw missing-selection error |
| `ORDER_EVENT_SINK=console` | Select `ConsoleEventSink` |
| `ORDER_EVENT_SINK=  ConSole  ` | Normalize whitespace and casing, then select console |
| `ORDER_EVENT_SINK=file` with a valid path | Select `FileEventSink` |
| `ORDER_EVENT_SINK=file` but missing `ORDER_EVENT_FILE` | Throw missing-path error |
| `ORDER_EVENT_SINK=consol` | Throw unsupported-value error; do not silently pick a default |
| File path cannot be opened/written | Creating `FileEventSink` throws `IOException` and the app does not start business processing |

Whether configuration is **required** or **has a default** is a design decision. This example requires `ORDER_EVENT_SINK` so that a typo does not turn into a silent selection. In internal developer tools, defaulting to `console` might be acceptable if explicitly documented and safe. For endpoints, critical recording policies, or security modes, a wrong default can have severe consequences.

### 6.1. Normalize first, branch later

Instead of scattering string comparisons like `"file".equals(System.getenv(...))` across multiple services, parse them once into `SinkMode`. Initialization logic then operates on a validated enum. Adding a new mode requires updating the parser and composition root, without forcing changes to `OrderService` as long as the `EventSink` contract still meets its needs.

### 6.2. Do not log secrets in error messages

The example uses a mode name and a file path for illustration. For passwords, tokens, or private keys, report only **the missing or invalid property name**; never print secret values directly into exceptions, logs, or test outputs. Alongside validation, proper secret provisioning and environment access controls are needed.

### 6.3. Separating validation from real resource checks

`AppConfig` validates whether configuration values are well-formed and complete. Checking whether a file can be opened, whether disk space remains, or whether write permissions are valid happens **when infrastructure is created/used**. Putting all I/O inside a business service's constructor obscures configuration errors; placing it at the root makes startup failures easy to pinpoint and keeps unit tests from touching real files.

## 7. Writing tests independent of environment variables and real files

Implementation selection has at least two parts that should be tested **separately**:

- **Configuration:** string inputs are parsed into the right choice, and missing/invalid cases are rejected.
- **Business logic:** the service uses the injected abstraction properly and behaves correctly for its inputs.

We do not need to mutate global `System.getenv` in tests. `AppConfig.fromEnvironment` accepts a `Map`, so tests pass controlled values. `OrderService` also needs no real file or console: it uses a fake `EventSink` and `Clock.fixed`.

Create **`AppTest.java`** next to `App.java`:

```java
import java.io.IOException;
import java.nio.file.Path;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

public final class AppTest {
    static final class RecordingSink implements EventSink {
        final List<String> received = new ArrayList<>();

        @Override
        public void publish(String orderId, Instant createdAt) {
            received.add(orderId + " at " + createdAt);
        }
    }

    public static void main(String[] args) throws IOException {
        // Configuration: test with a Map, independent of machine env vars.
        AppConfig console = AppConfig.fromEnvironment(
            Map.of("ORDER_EVENT_SINK", "  CoNsOlE "));
        check(console.mode == SinkMode.CONSOLE, "wrong console mode");
        check(console.filePath == null, "console must not need a file");

        AppConfig file = AppConfig.fromEnvironment(
            Map.of("ORDER_EVENT_SINK", "file",
                   "ORDER_EVENT_FILE", "orders.log"));
        check(file.mode == SinkMode.FILE, "wrong file mode");
        check(Path.of("orders.log").equals(file.filePath), "wrong path");

        expectBadConfig(Map.of("ORDER_EVENT_SINK", "consol"));
        expectBadConfig(Map.of("ORDER_EVENT_SINK", "file"));
        expectBadConfig(Map.of());

        // Business logic: same constructor as the app, but fake + fixed Clock.
        RecordingSink fake = new RecordingSink();
        Instant fixed = Instant.parse("2025-01-01T00:00:00Z");
        Clock clock = Clock.fixed(fixed, ZoneOffset.UTC);
        OrderService orders = new OrderService(fake, clock);
        orders.place("O-test");

        check(fake.received.equals(
            List.of("O-test at 2025-01-01T00:00:00Z")),
            "wrong published event: " + fake.received);

        try {
            orders.place(" ");
            throw new AssertionError("expected invalid orderId");
        } catch (IllegalArgumentException expected) {
            // Do not publish an event when id is blank.
        }
        check(fake.received.size() == 1, "invalid order was published");
        System.out.println("PASS");
    }

    private static void expectBadConfig(Map<String, String> env) {
        try {
            AppConfig.fromEnvironment(env);
            throw new AssertionError("expected invalid config: " + env);
        } catch (IllegalArgumentException expected) {
            // Expected parse/validation failure.
        }
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
```

Run:

```bash
javac App.java AppTest.java
java AppTest
```

Expected output:

```text
PASS
```

This test proves `OrderService` does not depend on console/file implementations and `AppConfig` handles inputs properly. **It is not yet an integration test for the file sink**. If you must guarantee data is actually written to disk, write a separate integration test using a temporary file, read back its contents, and clean up the resource afterward. There is no need to duplicate all service logic in that kind of test.

## 8. Combining with a Factory when creation becomes complex

Initially, two `if` branches in the composition root are enough. As the number of adapters grows, creating an implementation might require endpoints, credentials, retry policies, or multiple child resources. You can then extract a **factory for the wiring step**:

```java
// Pseudocode: the types here are already illustrated in App.java.
final class SinkFactory {
    // Can also accept infrastructure config via constructor.
    EventSink create(AppConfig config) throws java.io.IOException {
        if (config.mode == SinkMode.CONSOLE) {
            return new ConsoleEventSink();
        }
        return new FileEventSink(config.filePath);
    }
}
```

A factory encapsulates **creation logic**; DI is **passing the instance into the service**. If the product created by the factory is `AutoCloseable`, ownership information must be retained so the root closes it at the right time. In the `SinkFactory` example above, returning `EventSink` hides the close capability; therefore **do not use that factory as-is in production** without adding a proper ownership/handle contract. The root can work with a `CloseableSink` in the wiring layer, or create an `ApplicationHandle` wrapping both the service and the closeable resource.

Do not create a factory just to hide two `new` statements. Use one when selection/initialization logic is complex enough to warrant its own abstraction, or when you need to **create a new instance per operation**, instead of fixing one instance at startup.

### 8.1. Example of a resource-owning handle

If a unified lifecycle entry point is needed, the root can return a handle holding both the service and the close operation:

```java
// Concept sketch, not meant to be merged into App.java.
final class ApplicationHandle implements AutoCloseable {
    final OrderService orders;
    private final AutoCloseable ownedResource;

    ApplicationHandle(OrderService orders, AutoCloseable ownedResource) {
        this.orders = orders;
        this.ownedResource = ownedResource;
    }

    @Override
    public void close() throws Exception {
        ownedResource.close();
    }
}
```

When using this pattern, ensure `ownedResource` is genuinely created and owned by the root and not closed prematurely by another component. Avoid transferring close responsibility to `OrderService` simply because it holds a reference to `EventSink`.

## 9. How does startup selection relate to Strategy, DIP, and IoC?

| Concept | Role in the example |
| --- | --- |
| **DI** | `OrderService` receives `EventSink` and `Clock` via constructor |
| **Composition root** | Reads `AppConfig`, picks the adapter, and wires the service |
| **DIP (Dependency Inversion Principle)** | Business service depends on `EventSink` rather than the two adapter classes |
| **Factory** | Can encapsulate adapter creation when initialization becomes complex |
| **Strategy** | Can also be an implementation chosen from config when the abstraction represents interchangeable algorithms/policies |
| **IoC** | The service delegates creation and collaborator selection to wiring code |

Not every pair of implementations sharing an interface is automatically the Strategy pattern. Here `EventSink` represents an **output/infrastructure port**; picking an adapter is component selection. If you swap tax or discount calculation algorithms via configuration, the corresponding abstraction can be a **Strategy** supplied via DI, and the composition root still decides which instance to select.

Later, a DI container may allow registering bindings by profile, qualifier, or conditional configuration. Those mechanisms automate creation and injection, while the design questions remain the same: **which configurations are allowed, when does a selection take effect, what is the instance's scope, and who is responsible for closing it?**

## 10. Lifecycle boundaries, concurrency, and configuration changes

### 10.1. A selected instance has a specific scope

In the example, `FileEventSink` lives within the root's `try-with-resources` block. `OrderService` uses the sink only while the root keeps it open. If multiple services share the same sink, the root closes it after **all** consumers stop using it.

Conversely, a component valid only for one request or transaction should not be injected as a fixed instance into an application-scoped service. In that case, design a factory/provider or an operation-scoped creation mechanism. **Selecting an implementation at startup** does not mean every created object must be a singleton.

### 10.2. Sharing an instance does not automatically guarantee thread safety

`FileEventSink` is illustrated with `BufferedWriter`, without synchronization for concurrent writes or closes by multiple threads. If the root injects one sink into multiple workers, ensure the implementation supports concurrency or synchronize access properly. Marking a dependency field `final` only prevents reassigning the reference—it does not make internal state thread-safe.

### 10.3. Reloading configuration requires a dedicated design

A system that needs to switch from console to file **while running** must also address:

- Who receives the reload signal and validates the new configuration?
- Who creates the new adapter and verifies its readiness?
- How are in-flight requests using the old adapter handled?
- When is it safe to close the old adapter to avoid use-after-close?
- If the switch fails, is the old implementation retained?

This is a runtime component-replacement workflow, more complex than static startup selection. Do not add `System.getenv` inside `OrderService` expecting environment changes to immediately swap already-injected dependencies.

## 11. Common mistakes

| Symptom | Consequence | Fix |
| --- | --- | --- |
| Service reads env and calls `new` on adapters | Couples business logic with config/infra; hard to isolate tests | Parse at startup, inject abstraction |
| Unsupported config values silently fall back to console | Misconfigurations are hidden; may write to the wrong target | Fail fast or use a clearly documented default |
| Re-reading config on every service call | Behavior shifts unexpectedly and is hard to reproduce | Select once at the root if startup selection is required |
| `switch` selecting implementations scattered across classes | Selection rules are fragmented and inconsistent | Centralize selection at the composition root or an appropriate factory |
| Untyped string-heavy configuration | Typos or unit mismatches surface only during processing | Parse into enums/immutable value objects and validate upfront |
| Selecting a short-lived resource and holding it in a singleton | Resource expires before the consumer does | Inject a factory/provider or align scopes |
| Service calls `close()` on an injected dependency | Prematurely closes a shared resource | Let the root manage ownership |
| Switching config at runtime without managing old workers | Use-after-close or race conditions | Design reload with coordinated lifecycle management |
| Introducing a DI container just to choose between two adapters | Unnecessary complexity when plain Java suffices | Start with constructor injection and a composition root |
| Tests depend directly on machine environment variables | Results vary across machines and CI | Pass a `Map` to the parser and inject fakes |

## 12. Practice exercises

**Exercise 1 — Add a sink.** The application needs to support `memory` for test/dev. Design `InMemoryEventSink` implementing `EventSink`, add `SinkMode.MEMORY`, and update `AppConfig` and the composition root. Check whether `OrderService` needs any changes.

*Hint:* if the `EventSink` contract does not change, the service stays untouched. A new mode only needs parsing rules and an adapter creation branch; tests should verify the new config mapping.

**Exercise 2 — Missing configuration.** `ORDER_EVENT_SINK=file` but `ORDER_EVENT_FILE` is blank. What should happen and when?

*Hint:* `AppConfig` should reject the configuration immediately at startup with a message naming the missing field; do not wait until the first order is processed.

**Exercise 3 — Per-request behavior.** A multi-tenant platform wants tenant A to use file and tenant B to use console simultaneously. Should `AppConfig.fromEnvironment` be called inside `OrderService.place`?

*Hint:* no, this is selection by runtime data. Design a router mapping tenant -> sink or a factory/provider with a clear lifecycle; separate per-request tenant info from startup configuration.

**Exercise 4 — Shutdown management.** Three workers borrow the same `FileEventSink`. The root calls `close()` while the last worker is still writing. Why does it fail, and how should the shutdown sequence change?

*Hint:* stop accepting new work, wait for or cancel in-flight operations using the sink per contract, and then close the resource. Add synchronization if the implementation is shared across threads.

**Exercise 5 — Unit test.** Write a test verifying `OrderService` uses `Clock.fixed` and records the right timestamp to a fake `EventSink`, then test that `AppConfig` rejects the value `fil`. Which part requires an integration test?

*Hint:* service logic and config parsing can be tested in plain Java without touching files. Opening, writing to, and closing a real file should be tested against the filesystem to verify adapter behavior.

## 13. Pre-production checklist

1. **Where is configuration read?** Is there a clear startup boundary instead of being scattered across services?
2. **Is it parsed into strong types?** Are valid modes, defaults, and error messages explicitly defined?
3. **Do implementations preserve contract semantics?** Are there differing failure/success behaviors that need documentation?
4. **Does the composition root create and inject a single selection?** Does the service stay unaware of concrete modes?
5. **Is the scope appropriate?** Does the selected instance live long enough for all consumers?
6. **Who closes resources?** Does a shared resource have a single owner and a proper shutdown sequence?
7. **Does configuration need to change at runtime?** If so, have reload, work handoff, and closing old instances been designed?
8. **Are tests environment-independent?** Can you inject fakes, parse a `Map`, and test invalid configuration without opening real files?

## 14. Key takeaways

**Selecting an implementation from startup configuration is a composition-root decision.** The root reads and validates configuration, instantiates the corresponding implementation, and injects the abstraction via constructor. Business services use the received dependency, focus on domain logic, and remain unaware of which adapter the runtime environment chose.

With manual DI, this principle clearly demonstrates IoC, Dependency Inversion, and lifecycle management: the choice stays fixed within its intended scope, resources have an explicit owner, configuration errors surface early, and tests can swap out all infrastructure with fakes. DI containers later automate selection and wiring, but do not replace these foundational design decisions.

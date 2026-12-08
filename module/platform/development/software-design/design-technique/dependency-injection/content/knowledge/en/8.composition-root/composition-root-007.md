# Assembling Reusable Libraries Through an Explicit Configuration API

A **reusable library** is often used by many applications, environments, and tests. A library may implement algorithms or coordinate a workflow, yet it cannot assume which database an application uses, where data is sent, which clock supplies time, or how long resources are managed.

If a library reads environment variables itself, creates HTTP clients itself, and connects to external systems on its own, calling code struggles to change configuration, struggles to test, and may hit conflicts when two applications want different settings. **Dependency Injection (DI)** offers a solution: the library exposes its required dependencies through an **explicit configuration API**, while the application chooses concrete implementations and wires them at its **composition root**.

This lesson belongs to the **Composition Root** chapter of the **Dependency Injection** module. We will design the API of a plain Java library, divide decision-making between application and library, practice constructor injection, test without a DI container, and examine scope, lifecycle, and API compatibility requirements.

## 1. The Problem: A Library Deciding the Application's Infrastructure

Suppose a reporting library is named `ReportKit`. Many applications want to reuse the same report-exporting workflow, yet each application may load reports from a different store and want a different output format.

An approach that tightly couples the library to an environment:

```java
// Illustrates a design that hinders reuse. Adapters here are hypothetical.
public final class ReportKit {
    private final ReportStore store = new JdbcReportStore(
            System.getenv("REPORT_DB_URL"));
    private final ReportRenderer renderer = new HtmlReportRenderer();

    public String export(String reportId) {
        return renderer.render(store.load(reportId));
    }
}
```

Here the library decides where configuration comes from, the type of data source, and the report format. Problems appear immediately when new requirements arrive:

- One application needs plain-text reports and another needs HTML: you have to edit or branch inside the library.
- Unit tests want fake in-memory reports: the library attempts to open a database connection upon construction.
- One process needs two `ReportKit` instances with different configurations: direct reliance on shared environment variables becomes hard to control.
- When the library creates resources like a connection pool or HTTP client, who is responsible for closing them becomes ambiguous.

Hiding `new JdbcReportStore(...)` inside a static factory inside the library does not solve the problem if that factory still picks configuration from the environment itself. The problem lies in **who decides concrete dependencies** and **where wiring happens**, not merely the `new` syntax.

## 2. The Composition Root Boundary Between Application and Library

The **composition root** is where an application's objects are created and connected. In plain Java applications, that is usually `main()` or bootstrap code. It knows the runtime environment and has authority to decide which infrastructure implementations should be used.

A library can still have an **internal factory** to assemble its own internal components, while receiving **application-level decisions** from the outside. That creates two tiers of responsibility:

| Component | What should it decide? | Example |
| --- | --- | --- |
| Application composition root | Environment config, adapters connecting external systems, instance count, scopes, and lifecycles | Use `DatabaseReportStore`, HTML renderer, and `Clock.systemUTC()` |
| Public library API | Which contracts the library needs and how callers supply them | `ReportKit.create(ReportKitConfig)` |
| Internal library factory | How internal classes connect, initialization order, and config validation | Create `ReportLoader`, `ReportPublisher`, `ReportService` |
| Internal library services | How to execute the reporting workflow on the received contracts | Load report, format, and record audit event |

```mermaid
flowchart TD
    Root["Application composition root"]
    Store["ReportStore adapter"]
    Renderer["ReportRenderer adapter"]
    Audit["AuditSink adapter"]
    Clock["Clock"]
    Config["ReportKitConfig"]
    Facade["ReportKit factory/facade"]
    Internal["Internal library components"]
    Root -->|"chooses and creates"| Store
    Root -->|"chooses and creates"| Renderer
    Root -->|"chooses and creates"| Audit
    Root -->|"chooses and creates"| Clock
    Store --> Config
    Renderer --> Config
    Audit --> Config
    Clock --> Config
    Root -->|"provides"| Config
    Config -->|"passed to create"| Facade
    Facade -->|"assembles"| Internal
```

In the diagram, `ReportKit.create(...)` is the **configuration entry point** provided by the library. It is not an application-independent composition root in the sense of deciding external infrastructure itself. The application retains authority over selecting adapters and operational policies; the library merely encapsulates creating internal objects that callers do not need to know about.

## 3. Designing an Explicit Configuration API

We build the reporting library with three **ports** (contracts for external collaborators) and a time source:

1. `ReportStore`: loads report data from an application-chosen source.
2. `ReportRenderer`: converts a report into formatted string output as configured.
3. `AuditSink`: records report-export events. In this example, the contract requires callers to supply an explicit implementation; it does not silently skip auditing.
4. `Clock`: provides event timestamps, which can be a real clock or a fixed clock in tests.

These components are grouped into `ReportKitConfig`. The configuration contains **only what the library needs**, without database URLs or implementation details unrelated to the library's contracts:

```java
record ReportKitConfig(
        ReportStore store,
        ReportRenderer renderer,
        AuditSink audit,
        java.time.Clock clock) {

    ReportKitConfig {
        java.util.Objects.requireNonNull(store, "store");
        java.util.Objects.requireNonNull(renderer, "renderer");
        java.util.Objects.requireNonNull(audit, "audit");
        java.util.Objects.requireNonNull(clock, "clock");
    }
}
```

This snippet illustrates the structure of a configuration type; a complete standalone example follows in the next section. `requireNonNull` helps **catch wiring mistakes right when constructing the configuration**. A good configuration API should answer:

- Which dependencies are required for the library to operate?
- Who supplies instances? May instances be shared with other components?
- Does the library only use caller-provided resources, or does it have authority to close them?
- Which errors are reported immediately at initialization versus only when executing operations?
- Can multiple `ReportKit` instances with independent configurations be created in one process?

**Being explicit does not mean the API must expose every internal class.** Callers only need to see `ReportKit`, `ReportKitConfig`, configurable port interfaces, and data exchange types. Internal classes can evolve without forcing callers to change how they use the library.

## 4. Complete Java 17 Example: Application Configures, Library Wires Internally

The example below is **a standalone runnable `Main.java` file**. For convenient single-file compilation, types other than `Main` are declared package-private. When extracted into a real library, types used by library consumers (`ReportKit`, `ReportKitConfig`, port interfaces, and public data types) reside in appropriate files with `public` visibility; internal classes can remain hidden within internal packages/modules.

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

record Report(String id, String title, String body) {
    Report {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(title, "title");
        Objects.requireNonNull(body, "body");
    }
}

record ExportRequest(String reportId, String actor) {
    ExportRequest {
        Objects.requireNonNull(reportId, "reportId");
        Objects.requireNonNull(actor, "actor");
        if (reportId.isBlank() || actor.isBlank()) {
            throw new IllegalArgumentException("Blank export request field");
        }
    }
}

@FunctionalInterface
interface ReportStore {
    Report load(String id);
}

@FunctionalInterface
interface ReportRenderer {
    String render(Report report);
}

@FunctionalInterface
interface AuditSink {
    void record(String event);
}

// Conceptually public configuration: external caller provides all required ports.
record ReportKitConfig(
        ReportStore store,
        ReportRenderer renderer,
        AuditSink audit,
        Clock clock) {

    ReportKitConfig {
        Objects.requireNonNull(store, "store");
        Objects.requireNonNull(renderer, "renderer");
        Objects.requireNonNull(audit, "audit");
        Objects.requireNonNull(clock, "clock");
    }
}

// Facade: small operational API without exposing internal object graph.
final class ReportKit {
    private final ReportService service;

    private ReportKit(ReportService service) {
        this.service = service;
    }

    static ReportKit create(ReportKitConfig config) {
        Objects.requireNonNull(config, "config");

        // Library factory creates and wires internal components only.
        ReportLoader loader = new ReportLoader(config.store());
        ReportPublisher publisher = new ReportPublisher(
                config.renderer(), config.audit(), config.clock());
        return new ReportKit(new ReportService(loader, publisher));
    }

    String export(ExportRequest request) {
        return service.export(request);
    }
}

// Internal classes that do not need to appear in the public API.
final class ReportLoader {
    private final ReportStore store;

    ReportLoader(ReportStore store) {
        this.store = store;
    }

    Report load(String id) {
        return store.load(id);
    }
}

final class ReportPublisher {
    private final ReportRenderer renderer;
    private final AuditSink audit;
    private final Clock clock;

    ReportPublisher(ReportRenderer renderer, AuditSink audit, Clock clock) {
        this.renderer = renderer;
        this.audit = audit;
        this.clock = clock;
    }

    String publish(Report report, String actor) {
        String output = renderer.render(report);
        String event = "export:" + report.id()
                + ":by:" + actor
                + ":at:" + Instant.now(clock);
        audit.record(event);
        return output;
    }
}

final class ReportService {
    private final ReportLoader loader;
    private final ReportPublisher publisher;

    ReportService(ReportLoader loader, ReportPublisher publisher) {
        this.loader = loader;
        this.publisher = publisher;
    }

    String export(ExportRequest request) {
        Objects.requireNonNull(request, "request");
        return publisher.publish(loader.load(request.reportId()), request.actor());
    }
}

public class Main {
    public static void main(String[] args) {
        // Application composition root: explicitly select adapters and config.
        List<String> events = new ArrayList<>();
        ReportStore store = id -> new Report(id, "Revenue", "June");
        ReportRenderer textRenderer = report ->
                report.title() + ": " + report.body();
        AuditSink audit = events::add;
        Clock fixedClock = Clock.fixed(
                Instant.parse("2026-06-01T00:00:00Z"), ZoneOffset.UTC);

        ReportKitConfig config = new ReportKitConfig(
                store, textRenderer, audit, fixedClock);
        ReportKit kit = ReportKit.create(config);

        String result = kit.export(new ExportRequest("R-01", "lan"));
        check(result.equals("Revenue: June"), "Incorrect exported content");
        check(events.equals(List.of(
                "export:R-01:by:lan:at:2026-06-01T00:00:00Z")),
                "Incorrect audit event");

        // Another instance of the same library with different format configuration.
        ReportRenderer htmlRenderer = report ->
                "<h1>" + report.title() + "</h1>";
        ReportKit htmlKit = ReportKit.create(new ReportKitConfig(
                store, htmlRenderer, event -> { }, fixedClock));
        check(htmlKit.export(new ExportRequest("R-02", "minh"))
                        .equals("<h1>Revenue</h1>"),
                "Second kit configuration must be independent");
        check(events.size() == 1,
                "Second kit must not affect first kit's audit adapter");

        // Missing required port is caught immediately when creating configuration.
        boolean rejected = false;
        try {
            new ReportKitConfig(null, textRenderer, audit, fixedClock);
        } catch (NullPointerException expected) {
            rejected = true;
        }
        check(rejected, "Must reject configuration missing ReportStore");

        // Load error must not cause the library to record a false success.
        List<String> failureEvents = new ArrayList<>();
        ReportStore failingStore = id -> {
            throw new IllegalStateException("Store unavailable");
        };
        ReportKit failingKit = ReportKit.create(new ReportKitConfig(
                failingStore, textRenderer, failureEvents::add, fixedClock));
        boolean failed = false;
        try {
            failingKit.export(new ExportRequest("R-03", "hoa"));
        } catch (IllegalStateException expected) {
            failed = true;
        }
        check(failed, "Must propagate store failure outward");
        check(failureEvents.isEmpty(),
                "Must not record audit when report loading failed");

        System.out.println("PASS");
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
```

Run with JDK 17 or later:

```bash
javac -encoding UTF-8 Main.java
java Main
```

Expected output:

```text
PASS
```

The example demonstrates four properties of an explicit configuration API:

1. **The library does not pick external adapters itself.** `ReportStore`, `ReportRenderer`, `AuditSink`, and `Clock` are all supplied by the application.
2. **The library keeps internal wiring encapsulated.** Callers do not need to know `ReportLoader`, `ReportPublisher`, or `ReportService` exist.
3. **Multiple independently configured instances can be created.** `kit` and `htmlKit` are the same library type yet use different renderers and audits without mutating global settings. In the example they intentionally share `store` and `fixedClock`; independence here means **each kit's configuration and object graph**, not necessarily that every dependency must be a distinct instance.
4. **Tests are easy to control.** The clock is fixed, fake data is supplied via lambdas, and load errors are reproduced accurately without a network or database.

### Audit in the Example Is a Contract with Business Consequences

The snippet records the event **after** the renderer succeeds. If `AuditSink.record(...)` throws an exception, `export` throws even though data was already loaded and formatted; it does **not** create an atomic transaction between report export and auditing. This only illustrates DI boundaries, not a durable production auditing solution. If a system requires mandatory auditing, you must design guaranteed delivery policies, retries, or appropriate event persistence. `event -> { }` in `htmlKit` is solely to demonstrate a lesson adapter; do **not** use a No-Op audit in systems requiring mandatory audit trails.

## 5. What Should a Configuration API Expose vs. Hide?

A reusable library should expose **contract boundaries** rather than forcing applications to depend on volatile internal classes.

| Should expose publicly | Should keep internal when possible |
| --- | --- |
| `ReportKit.create(ReportKitConfig)` or an equivalent factory | How `ReportLoader` wires to `ReportPublisher` |
| Ports callers must supply: `ReportStore`, `ReportRenderer`, `AuditSink` | Detailed internal implementations callers do not need to select |
| Communication data types such as `ExportRequest` and `Report` | Temporary data and helpers serving only internal algorithms |
| Ownership, error, thread-safety, and scope conventions | Internal package organization and helper names |

In a real library, each public type should fit its module/package design and be documented. Do not make every internal class constructor public just so callers can wire all internal details manually. Conversely, do not hide choices that library users **genuinely need to control** inside global variables or library-only config files.

One possible layout:

```text
com.example.reportkit.api
  ReportKit.java
  ReportKitConfig.java
  ReportStore.java
  ReportRenderer.java
  AuditSink.java
  Report.java
  ExportRequest.java

com.example.reportkit.internal
  ReportLoader.java
  ReportPublisher.java
  ReportService.java

com.example.app
  Main.java                // Application composition root
  JdbcReportStore.java     // Adapter chosen by the application
```

This is an **architectural diagram**, not a requirement to create extra files in the practice exercise. The goal is for the API to stay stable as internal implementations evolve.

## 6. Explicit Configuration: Constructor, Factory, or Builder?

No single form fits every library. What matters more than syntax is that **callers clearly see which decisions they must provide** and have validation before use.

| Option | Suitable when | Considerations |
| --- | --- | --- |
| `new ReportKit(store, renderer, audit, clock)` | Few dependencies, no need to hide internal assembly logic | Exposes constructor and grows parameter count as it expands |
| `ReportKit.create(new ReportKitConfig(...))` | Has an internal object graph, wants a clear single config point | Requires defining and maintaining a `Config` type |
| `ReportKit.builder().store(...).renderer(...).build()` | Many named options and valid defaults | `build()` must verify all required parts; a builder does not fix a missing contract |
| `ReportKit.create(factoryOrProvider)` | Adapters must be created on demand or per scope | Must document how often the factory is called and ownership of created instances |

For example, a builder can make call sites readable:

```java
// Illustrative API sketch; this builder is not defined in Main.java.
ReportKit kit = ReportKit.builder()
        .store(reportStore)
        .renderer(htmlRenderer)
        .audit(auditSink)
        .clock(clock)
        .build();
```

A builder must reject missing `store`, `renderer`, or any declared required port. When supplying defaults, **name and document the behavior**: for instance, `Clock.systemUTC()` is only appropriate when using system time is intentional. Important defaults should not silently change across library version upgrades.

### Separate Application Configuration from Library Configuration

Values like database URLs, passwords, topic names, or file paths are usually **details of application-owned adapters**:

```java
// Illustrates the boundary; hypothetical adapters are assumed provided.
ReportStore store = new JdbcReportStore(databaseDataSource);
AuditSink audit = new QueueAuditSink(messagePublisher);

ReportKit kit = ReportKit.create(new ReportKitConfig(
        store, renderer, audit, Clock.systemUTC()));
```

The library receives the contracts it needs, rather than reading `REPORT_DB_URL` directly or requiring every application to use the same configuration format. When providing a convenient built-in adapter shipped by the library itself, let callers **explicitly choose to use it** via the API rather than making it a hidden mandatory default.

## 7. Testing Configuration and Reusability

With an explicit API, three distinct layers of responsibility can be tested:

**First: testing the library's business behavior.** Supply fake `ReportStore`, renderer, and audit recorder implementations. Verify the library calls the right collaborators, processes data properly, and propagates appropriate exceptions. The complete example in Section 4 demonstrates this style of testing without any framework.

**Second: testing configuration validation.** Omit a required port, pass `null`, or supply an invalid configuration combination. Failures should appear early in `ReportKitConfig` or `ReportKit.create(...)`, rather than surfacing only at request time.

**Third: testing the application's composition root.** Construct the library with real adapters and verify connectivity, formatting, lifecycles, and error management. Unit tests using fakes do not replace integration tests against real databases, queues, or external services.

A vital test for reusable libraries is **isolation between two configurations**: create two distinct `ReportKit` instances in the same process with independent store/renderer/audit implementations, and verify that changing behavior in one kit does not affect the other. If a static singleton or mutable global registry lurks inside the library, this test will usually expose configuration leakage.

## 8. Scope, Identity, and Resource Lifecycle

**An explicit configuration API does not automatically determine the scope of every dependency.** A `ReportStore` may be a shared stateless adapter; a transaction or request context may be valid for only a single operation. The caller supplying an instance to the library does not guarantee that instance is safe for concurrent multi-request use.

| Question | Example to clarify |
| --- | --- |
| Is one `ReportKit` used application-wide or created per request? | Reusable if injected dependencies support concurrent access |
| Does `ReportStore` hold per-transaction state? | If so, do not accidentally share the same instance across all requests |
| Who creates/closes connection pools or clients? | Typically owned by the composition root or lifecycle manager; the library borrows them for use |
| Does the library spawn internal threads or buffers? | If cleanup is needed, the API must document how to close the library |
| Can two `ReportKit` instances share one adapter? | Yes, if the adapter's contract allows sharing and the caller manages its lifecycle properly |

When an application creates an `AutoCloseable` to inject into a library, the safe and predictable convention is **creator retains ownership**; the library does not close caller-supplied objects unless the contract explicitly transfers ownership. Structural example with hypothetical `SharedClient` and adapters:

```java
// Lifecycle sketch; the types below are purely illustrative.
try (SharedClient client = new SharedClient(/* config */)) {
    ReportStore store = new RemoteReportStore(client);
    ReportKit kit = ReportKit.create(new ReportKitConfig(
            store, renderer, auditSink, Clock.systemUTC()));

    // Use kit only while client remains open.
    kit.export(new ExportRequest("R-01", "lan"));
}
// Composition root closes client after consumers finish using it.
```

If the library **owns** internal resources itself, the facade can implement `AutoCloseable` and document exactly what `close()` releases. Never close a resource that the application is still using elsewhere unless the API explicitly defines ownership transfer.

An important distinction: **sharing the same instance** is not always the goal. If two `ReportKit` instances have separate configurations, each kit may need a different store. If they need to share a connection pool, the composition root can create the pool once and inject adapters that use that pool. Decisions about identity and scope belong to application architecture.

## 9. Designs to Avoid

### 9.1. Reading Environment Variables Inside the Library as a Config API

```java
// Library reads System.getenv or a fixed config file itself:
String databaseUrl = System.getenv("REPORT_DB_URL");
```

This creates an implicit dependency on the environment. Callers struggle to create multiple configurations in one process and struggle to test in isolation. Instead, startup code reads configuration, builds adapters, and passes them through the public API.

### 9.2. Using a Mutable Global Registry

```java
// Anti-pattern illustration: process-wide config unintentionally shared.
GlobalServices.set(ReportStore.class, storeForTenantA);
ReportKit kitA = ReportKit.create();
GlobalServices.set(ReportStore.class, storeForTenantB);
ReportKit kitB = ReportKit.create();
```

If the library queries the registry at call time rather than binding dependencies at initialization, `kitA` may accidentally use tenant B's store. Constructor injection into an object graph binds each kit explicitly to its supplied dependencies.

### 9.3. Stuffing All Operational Config into One Giant "Parameter Bag"

A `Map<String, Object>` packed with URLs, timeouts, repositories, renderers, and tokens causes type mismatches and missing dependencies to surface only at runtime. Use **configuration types with named fields and validation**. When there are many related settings, group them into meaningful sub-types.

### 9.4. Creating Defaults That Break Contracts

If audit logging is mandatory, the library must not silently substitute `null` with a no-op `AuditSink`. A default is only valid when "not performing that action" is allowed by business rules. If a default varies by deployment, the composition root should decide it.

### 9.5. Forcing Callers to Wire Every Internal Class

When an API forces applications to know `ReportLoader`, `ReportPublisher`, `ReportService`, and their exact wiring order, any internal refactoring in the library can break calling applications. The library's factory should encapsulate internal decisions that are stable details relative to callers.

### 9.6. Failing to Specify Concurrency or Resource Closing Rules

A `ReportKit` shared across requests might contain a non-thread-safe adapter. If the facade or adapters hold state, API documentation must clearly state safe usage boundaries. For closeable resources, document whether the caller or the library owns them and when they close.

## 10. API Compatibility as a Library Evolves

Once a library has users, configuration API changes must be treated as contract changes:

- **Adding a required dependency** to `record ReportKitConfig`'s constructor forces existing call sites to update and can cause binary compatibility issues. Consider overloaded/versioned config adapters or builders if the API evolves frequently.
- **Adding an option with a valid default** can be less disruptive, provided the default's meaning is documented and behavioral changes are checked against existing users.
- **Changing how the library owns resources** can affect callers sharing adapters or closing them at the application root.
- **Modifying public ports** may force application-written adapters to change; keeping contracts small and focused on genuine needs limits impact.

Having multiple dependencies does not automatically demand a builder; when an API is small and stable, a `record`/constructor with argument checks is very clear. Builders shine when a library truly has many named configuration options or plans significant API evolution.

## 11. Practice Exercises

**Exercise 1 — Remove hidden dependencies.** A library `CsvImportKit` currently reads `System.getenv("CSV_INPUT_DIR")` and creates `FileReader` itself. Design an `InputSource` port and `ImportKitConfig` so applications can choose file, memory, or network sources. Distinguish how the library processes CSV from how the application chooses where data comes from.

**Exercise 2 — Two independent configurations.** Starting from the `ReportKit` example, create one kit with a `ReportStore` returning report A and a text renderer, and a second kit returning report B with an HTML renderer. Verify both run in the same process without sharing mutable global state.

**Exercise 3 — Ownership rules.** Suppose `ReportStore` uses an application-created connection pool and `ReportKit` shares that pool with another service. Who should close the pool? When? If the library wants to own the pool instead, how must the API contract change?

**Exercise 4 — Upgrading an API.** The library wants to add a `Clock` so timestamps are deterministic in tests. Compare calling `Instant.now()` directly against accepting `Clock` in config. If `ReportKitConfig` is already publicly released, propose a way to add the field while minimizing breakage for existing callers.

## 12. Self-Check

**Question 1.** Can a library instantiate internal classes with `new`? **Yes.** It can assemble internal implementations that callers do not need to choose; application-level infrastructure decisions should be passed in from the outside.

**Question 2.** Does merely replacing `new JdbcReportStore(...)` with `GlobalRegistry.get(ReportStore.class)` yield an explicit configuration API? **No.** Dependencies remain hidden and the library still actively looks up a shared registry.

**Question 3.** Why does passing `Clock` into a library help testing? **Because** tests can inject `Clock.fixed(...)` so results do not depend on system time.

**Question 4.** Does two `ReportKit` instances sharing a single `ReportStore` violate the principle? **Not necessarily.** An application may intentionally share a store if the store's contract and thread safety allow it; the composition root holds that decision.

**Question 5.** Is a DI container required to support a `ReportKit.create(config)` API? **No.** Plain Java constructors and factories are enough to separate dependency usage from assembly. A container can help automate wiring as the application grows.

## Key Takeaways

- **The application's composition root** chooses environment adapters and config; **the library's factory** is allowed to wire the library's internal classes.
- **An explicit configuration API** publishes required ports and dependencies, catches wiring mistakes early, and lets multiple library instances run with independent configurations.
- **Encapsulating the internal object graph** allows applications to use the library through a stable facade without coupling to every internal implementation class.
- **Scope, thread safety, and resource ownership** must be defined in contracts; injecting the same instance does not make it thread-safe or specify who closes it.
- This entire pattern can be implemented in **plain Java with constructor injection and factories** before scaling up to a DI container.

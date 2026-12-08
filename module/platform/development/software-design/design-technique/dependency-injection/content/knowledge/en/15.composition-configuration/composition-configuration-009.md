# Reducing Configuration Combinations and Testing Supported Variants

In **Dependency Injection (DI)**, the composition root is where we decide *which implementation is supplied to which port*, *which objects are shared*, and *which resources must be closed*. When an application has multiple configuration options, wiring is no longer a few lines of `new`: some choices are valid in one environment yet dangerous or nonsensical in another.

For example, consider a booking application with four theoretically independent parameters:

- Runtime environment: `LOCAL`, `QA`, `PRODUCTION` (3 choices).
- Data store: `MEMORY` or `REMOTE` (2 choices).
- Notification channel: `CONSOLE` or `REMOTE` (2 choices).
- Audit logging: enabled or disabled (2 choices).

If we try every combination, we get **3 × 2 × 2 × 2 = 24 configurations**. Yet does the product genuinely permit `PRODUCTION` to use an in-RAM repository and disable auditing? Does `LOCAL` need to run against a real notification service? If only three configurations are supported by the product, allowing all 24 combinations to be wired leaves **21 unsupported configurations** able to sneak into the system.

The topic **"Reducing Configuration Combinations and Testing Supported Variants"**, part of the **Composition Configuration** chapter in the **DEPENDENCY_INJECTION** module, helps you:

- Distinguish the **Cartesian product of options** from the **set of supported variants**.
- Narrow configuration using profiles, constraints, grouped decisions, and API designs that make invalid states hard to represent.
- Centralize implementation selection at the **composition root**, keeping business classes using only injected dependencies.
- Test **correct adapters, identity, behavior order, scope, and lifecycle** for each variant.
- Practice in plain Java before moving to a DI container.

## 1. Why Do Combinations Grow So Fast?

If a system has \(n\) independent choice groups, and group \(i\) has \(k_i\) values, the theoretical number of combinations is:

\[
N_{\text{theoretical}} = \prod_{i=1}^{n} k_i
\]

Simply adding one independent boolean flag doubles the number of combinations. With six boolean flags, there are \(2^6=64\) configurations; adding three storage options and two notification channels yields \(64\times3\times2=384\). The count explodes even though many combinations are invalid or carry no business meaning.

It is important to distinguish three sets:

| Concept | Meaning | Example |
| --- | --- | --- |
| **All representable combinations** | Values that the technical config structure allows creating | 24 value sets across four axes |
| **Constraint-valid combinations** | Violate no technical/business rules | Production does not use RAM as its primary store |
| **Supported variants** | Configurations the team commits to deploying, testing, and operating | Defined `LOCAL`, `QA`, `PRODUCTION` |

Do not confuse "representable" with "supported." A configuration can pass every Java type check and still wire the wrong adapter, lose data, or skip mandatory auditing.

### 1.1. Intentional Configuration Matrix

To make the problem concrete, suppose the product accepts **exactly three profiles**:

| Profile | Repository | Notifier | Audit | Purpose |
| --- | --- | --- | --- | --- |
| `LOCAL` | In-memory | Console | Off | Fast execution on developer machines |
| `QA` | In-memory | Console | On | Verify business flow and auditing without external services |
| `PRODUCTION` | Remote adapter | Remote adapter | On | Official deployment configuration |

Here, "remote adapter" in the Java example below is **simulated** without network access; in a real project, it must be replaced with the corresponding infrastructure adapter and integration tested.

From this table, we can state **configuration invariants**:

1. `LOCAL` creates no remote connections and records no audit events.
2. `QA` records audit events without needing remote connections.
3. `PRODUCTION` uses remote repository/notifier, enables auditing, and must have a valid endpoint.
4. Every profile supplies all three dependencies to the service via constructor injection.
5. Shared remote resources have **one owner** and are closed when the graph ends.

### 1.2. Combinations That Must Be Rejected

Examples:

- `PRODUCTION + MEMORY + CONSOLE + audit=false`: risks violating durability and audit requirements.
- `LOCAL + REMOTE notifier`: could trigger external side effects if the endpoint is misconfigured.
- `PRODUCTION` without an endpoint address: graph cannot be fully configured.
- `QA` pointing to a production endpoint: outside the QA profile contract in this example.

Instead of scattering `if` branches for every flag across every class, **define a set of profiles** and let the composition root build the single corresponding valid graph.

## 2. Three Ways to Reduce Combinatorial Explosion

### 2.1. Use Meaningful Profiles Instead of Arbitrary Flag Sets

A design prone to invalid combinations:

```java
// Four axes can be combined arbitrarily.
Config config = new Config(
    environment, storageKind, notifierKind, auditEnabled);
```

If only three combinations exist in practice, the API above expresses 24 states when only 3 are needed. A cleaner option:

```java
enum Profile {
    LOCAL,
    QA,
    PRODUCTION
}
```

The composition root uses `Profile` to pick the matching set of adapters together. For the production profile, configuration still requires **parameter values** like the endpoint. Parameter values are *configuration data*; do not turn every endpoint into a separate business variant.

Benefits: reduces scattered decision branches and clearly expresses operational modes. Limitation: if axes genuinely combine independently and are all supported, collapsing them into a single enum can cause duplication or too many profiles.

### 2.2. Group Coupled Decisions into One Decision

For instance, a database adapter simultaneously needs a `DataSource`, mapper, transaction policy, and timeout configuration. Rather than making each an independent flag, build a **coherent infrastructure bundle**:

```java
// Sketch code; types are illustrative.
StorageBundle storage = storageFactory.create(storageSettings);

BookingService service = new BookingService(
    storage.repository(),
    notifier,
    auditTrail
);
```

`StorageBundle` should contain objects that must be mutually compatible plus a single owner responsible for closing resources if needed. Grouping reduces the risk of the repository using source A while the transaction manager uses source B.

Do not mechanically lump every dependency into a "super object" that services must query. In business code, prefer injecting **specific ports**; a bundle is a wiring tool at the bootstrap layer.

### 2.3. Constrain and Fail Early at the Configuration Boundary

If a product requires some flexible combinations, keep the separate axes and write a **centralized validator**:

```java
// Idea: validate before opening connections or initializing resources.
void validate(DeploymentConfig config) {
    if (config.isProduction() && !config.auditEnabled()) {
        throw new IllegalArgumentException(
            "Production requires audit");
    }
}
```

The validator must run **before creating resources with side effects**. Never let a service discover mid-request that an endpoint is unconfigured or a notifier mismatches the environment. Failing early keeps errors clear, reproducible, and prevents a half-assembled graph.

All three techniques can be combined. For our fixed three-profile example, the primary solution is **explicitly named profiles + input validation + an explicit graph-building root**.

## 3. Wiring Rule: Keep Profiles Out of Business Logic

Desired diagram:

```mermaid
flowchart TB
    Config["Profile and config values"]
    Root["Composition root<br/>validate + compose"]
    Service["BookingService"]
    RepoPort["BookingRepository"]
    NotifyPort["BookingNotifier"]
    AuditPort["AuditTrail"]
    Memory["MemoryBookingRepository"]
    RemoteRepo["RemoteBookingRepository"]
    Console["ConsoleNotifier"]
    RemoteNotify["RemoteNotifier"]
    Audit["RecordingAuditTrail / NoOpAuditTrail"]
    Connection["Simulated RemoteConnection"]

    Config --> Root
    Root -->|"create and inject"| Service
    Service --> RepoPort
    Service --> NotifyPort
    Service --> AuditPort
    Memory -.-> RepoPort
    RemoteRepo -.-> RepoPort
    Console -.-> NotifyPort
    RemoteNotify -.-> NotifyPort
    Audit -.-> AuditPort
    RemoteRepo -->|"shared"| Connection
    RemoteNotify -->|"shared"| Connection
```

Design points:

- `BookingService` receives only `BookingRepository`, `BookingNotifier`, and `AuditTrail`.
- `BookingService` has no `if (profile == PRODUCTION)` and never calls `new RemoteConnection(...)`.
- The composition root knows the profile, chooses implementations, and decides to share one connection.
- When moving to a DI container, bindings can be automated, yet **port contracts and profile rules** must still be protected by tests.

## 4. Plain Java Example: Three Profiles, One Service, One Composition Root

Create `CompositionVariantsDemo.java`. The program simulates adapters using an event trace list so learners can verify behavior **without sending emails or touching the network**. Because remote adapters are models only, the `.invalid` URLs in the lesson are not real endpoints.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public class CompositionVariantsDemo {

    enum Profile {
        LOCAL, QA, PRODUCTION
    }

    // Normal path: use named factories to construct supported configs.
    static final class Settings {
        final Profile profile;
        final String endpoint;

        Settings(Profile profile, String endpoint) {
            this.profile = profile;
            this.endpoint = endpoint;
        }

        static Settings local() {
            return new Settings(Profile.LOCAL, null);
        }

        static Settings qa() {
            return new Settings(Profile.QA, null);
        }

        static Settings production(String endpoint) {
            return new Settings(Profile.PRODUCTION, endpoint);
        }
    }

    // Business logic knows only three contracts, not which adapter is active.
    interface BookingRepository {
        void save(String id);
    }

    interface BookingNotifier {
        void bookingCreated(String id);
    }

    interface AuditTrail {
        void record(String event);
    }

    static final class BookingService {
        private final BookingRepository repository;
        private final BookingNotifier notifier;
        private final AuditTrail audit;

        BookingService(BookingRepository repository,
                       BookingNotifier notifier,
                       AuditTrail audit) {
            this.repository =
                    Objects.requireNonNull(repository, "repository");
            this.notifier = Objects.requireNonNull(notifier, "notifier");
            this.audit = Objects.requireNonNull(audit, "audit");
        }

        void create(String id) {
            if (id == null || id.isBlank()) {
                throw new IllegalArgumentException("Invalid booking ID");
            }

            repository.save(id);
            audit.record("created:" + id);
            notifier.bookingCreated(id);
        }
    }

    static final class MemoryBookingRepository
            implements BookingRepository {
        private final List<String> trace;

        MemoryBookingRepository(List<String> trace) {
            this.trace = trace;
        }

        @Override
        public void save(String id) {
            trace.add("memory-save:" + id);
        }
    }

    static final class ConsoleNotifier implements BookingNotifier {
        private final List<String> trace;

        ConsoleNotifier(List<String> trace) {
            this.trace = trace;
        }

        @Override
        public void bookingCreated(String id) {
            trace.add("console-notify:" + id);
        }
    }

    static final class NoOpAuditTrail implements AuditTrail {
        @Override
        public void record(String event) {
            // Audit is intentionally disabled in LOCAL.
        }
    }

    static final class RecordingAuditTrail implements AuditTrail {
        private final List<String> trace;

        RecordingAuditTrail(List<String> trace) {
            this.trace = trace;
        }

        @Override
        public void record(String event) {
            trace.add("audit:" + event);
        }
    }

    // Shared resource simulating a remote connection.
    // send() only appends to trace; no real network connection.
    static final class RemoteConnection implements AutoCloseable {
        final String endpoint;
        private final List<String> trace;
        boolean closed;
        int closeCalls;

        RemoteConnection(String endpoint, List<String> trace) {
            this.endpoint = endpoint;
            this.trace = trace;
        }

        void send(String operation, String id) {
            if (closed) {
                throw new IllegalStateException(
                        "Remote connection is closed");
            }
            trace.add(operation + ":" + id);
        }

        @Override
        public void close() {
            if (!closed) {
                closed = true;
                closeCalls++;
                trace.add("connection-close");
            }
        }
    }

    static final class RemoteBookingRepository
            implements BookingRepository {
        final RemoteConnection connection;

        RemoteBookingRepository(RemoteConnection connection) {
            this.connection =
                    Objects.requireNonNull(connection, "connection");
        }

        @Override
        public void save(String id) {
            connection.send("remote-save", id);
        }
    }

    static final class RemoteNotifier implements BookingNotifier {
        final RemoteConnection connection;

        RemoteNotifier(RemoteConnection connection) {
            this.connection =
                    Objects.requireNonNull(connection, "connection");
        }

        @Override
        public void bookingCreated(String id) {
            connection.send("remote-notify", id);
        }
    }

    // Graph handle: root holds both the service and closeable resources.
    static final class AppGraph implements AutoCloseable {
        final BookingService service;
        final BookingRepository repository;
        final BookingNotifier notifier;
        final AuditTrail audit;
        final RemoteConnection connection; // null in LOCAL/QA
        final List<String> trace;

        private boolean closed;

        AppGraph(BookingService service,
                 BookingRepository repository,
                 BookingNotifier notifier,
                 AuditTrail audit,
                 RemoteConnection connection,
                 List<String> trace) {
            this.service = service;
            this.repository = repository;
            this.notifier = notifier;
            this.audit = audit;
            this.connection = connection;
            this.trace = trace;
        }

        @Override
        public void close() {
            if (closed) {
                return;
            }
            closed = true;

            if (connection != null) {
                connection.close();
            }
        }
    }

    // Validate before creating adapters that hold resources.
    static void validate(Settings settings) {
        Objects.requireNonNull(settings, "settings");

        if (settings.profile == null) {
            throw new IllegalArgumentException("Profile is required");
        }

        if (settings.profile == Profile.PRODUCTION) {
            if (settings.endpoint == null
                    || !settings.endpoint.startsWith("https://")
                    || settings.endpoint.length() <= "https://".length()) {
                throw new IllegalArgumentException(
                        "Production requires an HTTPS endpoint");
            }
        } else if (settings.endpoint != null) {
            throw new IllegalArgumentException(
                    "Endpoint is not allowed for LOCAL/QA");
        }
    }

    // COMPOSITION ROOT: select the entire dependency set by profile.
    static AppGraph compose(Settings settings) {
        validate(settings);

        List<String> trace = new ArrayList<>();
        BookingRepository repository;
        BookingNotifier notifier;
        AuditTrail audit;
        RemoteConnection connection = null;

        switch (settings.profile) {
            case LOCAL:
                repository = new MemoryBookingRepository(trace);
                notifier = new ConsoleNotifier(trace);
                audit = new NoOpAuditTrail();
                break;

            case QA:
                repository = new MemoryBookingRepository(trace);
                notifier = new ConsoleNotifier(trace);
                audit = new RecordingAuditTrail(trace);
                break;

            case PRODUCTION:
                connection = new RemoteConnection(settings.endpoint, trace);
                repository = new RemoteBookingRepository(connection);
                notifier = new RemoteNotifier(connection);
                audit = new RecordingAuditTrail(trace);
                break;

            default:
                throw new IllegalArgumentException(
                        "Unsupported profile: " + settings.profile);
        }

        BookingService service =
                new BookingService(repository, notifier, audit);

        return new AppGraph(
                service, repository, notifier, audit, connection, trace);
    }

    public static void main(String[] args) {
        try (AppGraph local = compose(Settings.local())) {
            local.service.create("L-1");
            System.out.println("LOCAL: " + local.trace);
        }

        try (AppGraph qa = compose(Settings.qa())) {
            qa.service.create("Q-1");
            System.out.println("QA: " + qa.trace);
        }

        AppGraph production =
                compose(Settings.production("https://service.invalid"));

        try (AppGraph scope = production) {
            scope.service.create("P-1");
        }
        System.out.println("PRODUCTION: " + production.trace);
    }
}
```

Run with **JDK 11 or higher**:

```bash
javac CompositionVariantsDemo.java
java CompositionVariantsDemo
```

Expected output:

```text
LOCAL: [memory-save:L-1, console-notify:L-1]
QA: [memory-save:Q-1, audit:created:Q-1, console-notify:Q-1]
PRODUCTION: [remote-save:P-1, audit:created:P-1, remote-notify:P-1, connection-close]
```

### 4.1. Why Do Profiles Not Appear Inside the Service?

`BookingService` performs only three steps:

1. Save the booking.
2. Record audit via the `AuditTrail` contract.
3. Send notification.

There is no `LOCAL` or `PRODUCTION` branch inside `create`. Under the LOCAL profile, the manual container supplies `NoOpAuditTrail`; under QA and production, it supplies `RecordingAuditTrail`.

This is an example of **Inversion of Control**: bootstrap decides implementation selection and assembly; business logic uses only the collaborators supplied via **constructor injection**.

### 4.2. Validate Configuration Before Creating Resources

`compose` calls `validate(settings)` right at the start, **before creating `RemoteConnection`**. Thus, a production configuration missing an endpoint cannot proceed to using the service.

The example uses only a simple check that the endpoint is non-null and starts with `https://`. This **is not a full URL validator**: a real application must check URI syntax, hostname, allowed hosts, certificates, timeouts, and applicable security policies. Do not assume that a string starting with `https://` is already safe enough for production connections.

### 4.3. Sharing Exactly One Resource in the Production Profile

In the production branch:

```java
connection = new RemoteConnection(settings.endpoint, trace);
repository = new RemoteBookingRepository(connection);
notifier = new RemoteNotifier(connection);
```

Both repository and notifier hold references to the **same `RemoteConnection` instance**. `AppGraph` is the owner and closes the resource on scope exit. The adapters only use the connection; they **do not close** the shared connection after each operation.

This alone does not prove a real-world connection is suitable for sharing between a repository and a notifier. The simulated code has no sockets or transactions. In a real system, check contracts, concurrency characteristics, and which client types can be shared rather than assuming "sharing is always optimal."

### 4.4. Graph by Profile

```mermaid
flowchart LR
    Root["Composition root"]
    Local["LOCAL"]
    Qa["QA"]
    Prod["PRODUCTION"]
    M["Memory repo"]
    C["Console notifier"]
    N["NoOp audit"]
    A["Recording audit"]
    R["Remote repo"]
    T["Remote notifier"]
    Conn["Remote connection"]

    Root --> Local
    Root --> Qa
    Root --> Prod
    Local --> M
    Local --> C
    Local --> N
    Qa --> M
    Qa --> C
    Qa --> A
    Prod --> R
    Prod --> T
    Prod --> A
    R --> Conn
    T --> Conn
```

This diagram shows **structure by component type**; it does not mean LOCAL and QA share a single `MemoryBookingRepository` instance. Each call to `compose` creates its own graph. To assert instance sharing within a graph, check **actual reference equality with `==`**, not just two arrows pointing to the same type name in a diagram.

## 5. Testing Each Supported Variant in Plain Java

To ensure the three profiles do not accidentally swap implementations or lose behavior when refactoring the root, create `CompositionVariantsTest.java` alongside the demo file.

The test **does not hit the network**: remote adapters only record traces. It verifies:

- Each profile picks the right set of adapters.
- Operation and audit ordering is correct.
- The production profile supplies **one shared connection** to repository and notifier.
- Closing the graph closes the connection once; reusing after close is rejected.
- Invalid configurations are rejected before any graph exists.

```java
import java.util.List;

public class CompositionVariantsTest {

    static void check(boolean ok, String message) {
        if (!ok) {
            throw new AssertionError(message);
        }
    }

    static void expectInvalid(CompositionVariantsDemo.Settings settings) {
        try {
            CompositionVariantsDemo.compose(settings);
            throw new AssertionError("Expected invalid configuration");
        } catch (IllegalArgumentException expected) {
            // Configuration was blocked at bootstrap.
        }
    }

    static void testLocal() {
        try (CompositionVariantsDemo.AppGraph graph =
                CompositionVariantsDemo.compose(
                        CompositionVariantsDemo.Settings.local())) {

            check(graph.repository instanceof
                    CompositionVariantsDemo.MemoryBookingRepository,
                    "LOCAL must use memory repository");
            check(graph.notifier instanceof
                    CompositionVariantsDemo.ConsoleNotifier,
                    "LOCAL must use console notifier");
            check(graph.audit instanceof
                    CompositionVariantsDemo.NoOpAuditTrail,
                    "LOCAL audit must be disabled");
            check(graph.connection == null,
                    "LOCAL must not create remote connection");

            graph.service.create("L-10");

            check(graph.trace.equals(List.of(
                    "memory-save:L-10",
                    "console-notify:L-10")),
                    "Wrong LOCAL behavior: " + graph.trace);
        }
    }

    static void testQa() {
        try (CompositionVariantsDemo.AppGraph graph =
                CompositionVariantsDemo.compose(
                        CompositionVariantsDemo.Settings.qa())) {

            check(graph.repository instanceof
                    CompositionVariantsDemo.MemoryBookingRepository,
                    "QA must use memory repository");
            check(graph.notifier instanceof
                    CompositionVariantsDemo.ConsoleNotifier,
                    "QA must use console notifier");
            check(graph.audit instanceof
                    CompositionVariantsDemo.RecordingAuditTrail,
                    "QA audit must be enabled");
            check(graph.connection == null,
                    "QA must not create remote connection");

            graph.service.create("Q-10");

            check(graph.trace.equals(List.of(
                    "memory-save:Q-10",
                    "audit:created:Q-10",
                    "console-notify:Q-10")),
                    "Wrong QA behavior: " + graph.trace);
        }
    }

    static void testProduction() {
        CompositionVariantsDemo.AppGraph graph =
                CompositionVariantsDemo.compose(
                        CompositionVariantsDemo.Settings.production(
                                "https://service.invalid"));

        try (CompositionVariantsDemo.AppGraph scope = graph) {
            check(graph.repository instanceof
                    CompositionVariantsDemo.RemoteBookingRepository,
                    "PRODUCTION must use remote repository");
            check(graph.notifier instanceof
                    CompositionVariantsDemo.RemoteNotifier,
                    "PRODUCTION must use remote notifier");
            check(graph.audit instanceof
                    CompositionVariantsDemo.RecordingAuditTrail,
                    "PRODUCTION audit must be enabled");

            var repository = (CompositionVariantsDemo.RemoteBookingRepository)
                    graph.repository;
            var notifier = (CompositionVariantsDemo.RemoteNotifier)
                    graph.notifier;

            check(graph.connection != null
                            && repository.connection == graph.connection
                            && notifier.connection == graph.connection,
                    "Production adapters must share one connection");

            graph.service.create("P-10");

            check(graph.trace.equals(List.of(
                    "remote-save:P-10",
                    "audit:created:P-10",
                    "remote-notify:P-10")),
                    "Wrong PRODUCTION behavior before close");
        }

        check(graph.connection.closed,
                "Remote connection must be closed");
        check(graph.connection.closeCalls == 1,
                "Remote connection must close exactly once");

        graph.close(); // idempotent by graph contract.
        check(graph.connection.closeCalls == 1,
                "Repeated graph close must not close resource twice");

        check(graph.trace.equals(List.of(
                "remote-save:P-10",
                "audit:created:P-10",
                "remote-notify:P-10",
                "connection-close")),
                "Wrong PRODUCTION lifecycle: " + graph.trace);

        boolean rejected = false;
        try {
            graph.service.create("P-after-close");
        } catch (IllegalStateException expected) {
            rejected = true;
        }
        check(rejected, "Closed resource must reject later use");
    }

    static void testInvalidSettings() {
        expectInvalid(new CompositionVariantsDemo.Settings(
                CompositionVariantsDemo.Profile.LOCAL,
                "https://service.invalid"));

        expectInvalid(new CompositionVariantsDemo.Settings(
                CompositionVariantsDemo.Profile.QA,
                "https://service.invalid"));

        expectInvalid(new CompositionVariantsDemo.Settings(
                CompositionVariantsDemo.Profile.PRODUCTION,
                null));

        expectInvalid(new CompositionVariantsDemo.Settings(
                CompositionVariantsDemo.Profile.PRODUCTION,
                "http://not-secure.invalid"));

        expectInvalid(new CompositionVariantsDemo.Settings(
                null, null));
    }

    public static void main(String[] args) {
        testLocal();
        testQa();
        testProduction();
        testInvalidSettings();
        System.out.println("PASS: supported profiles, invalid config, lifecycle");
    }
}
```

Compile and run:

```bash
javac CompositionVariantsDemo.java CompositionVariantsTest.java
java CompositionVariantsTest
```

Expected output:

```text
PASS: supported profiles, invalid config, lifecycle
```

In the tests, `instanceof` checks **profile-specific wiring decisions**, which is not something a regular business unit test needs to know. `==` checks that both adapters hold the **same connection instance**. The trace list verifies the ordering of side effects. These are complementary layers of evidence, not substitutes for one another.

### 5.1. Test Suite Coverage Table

| Group | Configuration | Primary Expectation |
| --- | --- | --- |
| Positive | `LOCAL` | Memory + console, no audit/remote |
| Positive | `QA` | Memory + console + audit, no remote |
| Positive | `PRODUCTION` | Remote + remote + audit, one shared connection |
| Negative | `LOCAL` with endpoint | Rejected |
| Negative | `QA` with endpoint | Rejected |
| Negative | `PRODUCTION` missing endpoint | Rejected |
| Negative | `PRODUCTION` with HTTP | Rejected |
| Negative | No profile | Rejected |
| Lifecycle | Closing production graph | Connection closes once, cannot be reused |

This coverage table **does not exhaustively test 24 combinations**. It tests all three documented profiles, high-risk configuration rules, and critical resource lifecycles. If the product adds another supported profile, update both the table and the tests accordingly.

### 5.2. Why Test Both Structure and Behavior?

A test comparing only traces could miss a new adapter accidentally logging the same string. A test checking only `instanceof` could miss the service failing to invoke the adapter, skipping audit, or invoking in the wrong order. Therefore:

- **Structure:** right adapters selected, right shared-dependency identity.
- **Behavior:** right ports called with right inputs and order.
- **Lifecycle:** resources closed at graph end and rejected if used afterward.
- **Constraints:** unsupported cases fail to produce a valid graph.

For real production, add integration tests to verify URLs, connectivity, persistence, access permissions, retries, and consistency; the simulated suite here cannot prove those properties.

## 6. When Can Pairwise Testing Replace Testing Every Combination?

Not every system has only three profiles. Sometimes axes are genuinely **independent and simultaneously supported**. For instance, the same system might support two locales, three report formats, and two browser types, where every combination is valid.

When the total grows too large, you can use **pairwise testing** or a *covering array* strategy to pick a test suite such that every pair of values across axes appears in at least one test.

Pairwise is useful when defects stem from **two-factor interactions**, though its limits must be understood:

- Pairwise **does not prove** interactions among three or more factors are correct.
- Pairwise **does not replace** mandatory business or system-safety tests.
- Configuration constraints must be fed into test generation; otherwise impossible cases will be generated.
- For a **small, fixed set of profiles**, testing every profile is usually simpler and more reliable than pairwise.

A combined strategy:

1. **Test all committed supported variants** when the count is moderate.
2. **Write negative tests** at rule boundaries: missing endpoints, wrong credentials, out-of-range values, forbidden combinations.
3. Use **pairwise** for remaining axes that are truly independent and numerous.
4. Add **multi-way interaction tests** for critical capabilities such as transactions, authorization, security, and data durability.
5. Run **contract tests and integration tests** with real infrastructure adapters for production configurations.

Do not use pairwise as an excuse to skip an important production variant the system commits to supporting.

## 7. Reducing Combinations Without Turning Profiles into a "God Configuration"

If a profile absorbs too many unrelated decisions, it can swell into an enum of dozens of values. For example:

```text
LOCAL_VI_PDF
LOCAL_EN_PDF
LOCAL_VI_CSV
LOCAL_EN_CSV
QA_VI_PDF
...
```

Here, locale and report format may be **per-request data** or independent choices that do not need **separate DI graphs**.

Distinguish three kinds of options:

| Kind | Examples | Usually Reasonable Place |
| --- | --- | --- |
| **Wiring decisions** | Storage adapter, email-sending implementation, connection pool | Composition root / DI container |
| **Per-operation business policies** | Report type, promotion, export format | Parameters or strategies decided by business logic |
| **Operational values** | URL, timeout, pool size, topic name | Configuration objects validated at bootstrap |

Not every new parameter needs an `if` branch in the composition root. Moving policies that genuinely vary per request into appropriate classes/structures keeps the **object graph stable** and reduces infrastructure variants to build and test.

Still, do not "push everything to runtime" just to avoid guarding dangerous differences. If a choice involves credentials, closeable resources, or adapters with production write access, control it in the bootstrap/configuration zone with explicit constraints.

## 8. Invalid States: How to Make Them Hard to Create at the API Level

In the example, the `new Settings(Profile, endpoint)` constructor is package-private so tests can build invalid configs to test the validator. In a real application, you can improve this by:

- Exposing only clearly named factories: `Settings.local()`, `Settings.qa()`, `Settings.production(endpoint)`.
- Disallowing arbitrary direct construction when unnecessary.
- Using distinct types per config variant when constraints diverge sharply.
- Using validated value objects for URLs, credential IDs, or timeouts.
- Applying sealed hierarchies/records when the Java version fits and the benefit is clear.

Example type model (Java 17+, illustrative only):

```java
sealed interface Deployment permits Local, Qa, Production {}

record Local() implements Deployment {}
record Qa() implements Deployment {}
record Production(Endpoint endpoint) implements Deployment {
    Production {
        java.util.Objects.requireNonNull(endpoint);
    }
}
```

*`Endpoint` here is an illustrative value object, undefined in this snippet. This snippet is not part of the JDK 11 example in Section 4.*

This model binds the endpoint solely to the production variant, eliminating the possibility of `LOCAL` carrying an endpoint at the type-system level. Even so, validation is still needed for the endpoint's **value**, and the assembled graph must still be tested.

## 9. Lifecycle: A Valid Configuration Can Still Mismanage Resources

A graph can select the right adapters and still have the **wrong scope**:

- A repository backed by a connection pool gets recreated needlessly on every request.
- An application-lived service holds an object valid only for a single request.
- Two adapters share one client, yet one adapter calls `close()` when a single call finishes.
- When bootstrap fails partway through, an already-opened resource is not closed.
- When switching profiles, an old graph still serving requests is closed too early.

In the example, `AppGraph` holds the connection and implements `AutoCloseable` for the root to manage:

```java
try (CompositionVariantsDemo.AppGraph graph =
        CompositionVariantsDemo.compose(
                CompositionVariantsDemo.Settings.production(
                        "https://service.invalid"))) {

    graph.service.create("P-100");
}
// End of scope: graph.close() then connection.close().
```

`try-with-resources` ensures `close()` runs even if code inside the block throws. However, the demo code **does not simulate a failure occurring partway through opening multiple resources**. In a multi-resource system, the root must guarantee that if opening resource A succeeds and creating B fails, A is closed too; use multiple resources in `try-with-resources` or an appropriate `try/finally` block.

Another note: `RemoteConnection` in the example uses a plain `closed` flag and an `ArrayList`, so it is **not safe for concurrent multithreaded use**. Real adapters require proper concurrency and lifecycle policies; having the root hand out the same instance does not automatically make a resource thread-safe.

## 10. Common Mistakes When Growing a Configuration Matrix

| Symptom | Consequence | Fix |
| --- | --- | --- |
| Four independent flags when only three combinations are supported | Many invalid states can be wired | Use profiles or centralized constraints |
| Root has duplicated nested `if` blocks | Hard to review; missed branches | Group coupled decisions, use bootstrap factories |
| Business service checks `isProduction()` to pick adapter | Violates separating use from creation/wiring | Inject ports, move selection to root |
| New profile added without tests | New execution path is unproven | Add positive test per supported profile |
| Tests use only fakes and never real adapters | Misses network, transaction, or config bugs | Contract/integration tests with target infrastructure |
| Invalid config caught only on first request | False startup success, late failure | Validate before building graph; consider bootstrap connect/probe |
| Checking `repository != null` and calling it done | Fails to detect wrong adapter or instance | Verify type, identity, and behavior |
| Forbidden combination defaults to LOCAL | Can silently alter behavior and safety | Fail fast with clear error message |
| Separate connections built for two adapters meant to share one | Wastes resources, diverges from expected behavior | Assert identity and scope |
| Resource closed while another consumer still uses it | Dangling invalidated reference | Shared owner closes after all consumers |

Never blindly "pick a safe default" for every configuration mistake. Some defaults help with non-sensitive data, yet **silently downgrading from a production adapter to in-memory** can cause data loss or mislead operators about system state.

## 11. Practical Workflow When Adding a New Variant

Suppose the application wants to support a `STAGING` profile with a remote repository, console notifier, and audit enabled. The workflow should be:

1. **Confirm this is an intentionally supported configuration**, not merely a representable combination.
2. **Write down the STAGING binding table**: which repository, notifier, audit, scope, and closeable resources apply.
3. **Identify key differences from QA/production**: staging uses its own endpoint and data, and avoids sending unintended notifications.
4. **Add the profile and validation** in the configuration layer without editing `BookingService` logic.
5. **Build the graph in order from foundational resources to services**, giving the root clear ownership.
6. **Write a positive test** for STAGING: right adapters, identity, trace, and scope.
7. **Write negative tests** for high-risk points: blank endpoint, accidentally pointing to production, or disallowed notification setup.
8. **Run contract/integration tests** with the real staging adapter in a controlled environment.
9. **Update support docs and the deployment matrix** so operations does not improvise uncommitted combinations.

Adding a profile grows **supported variants** from three to four instead of blowing open every new flag combination. Conversely, if a variant differs only by a per-request value such as display language, do not treat it as a separate DI wiring graph.

## 12. Self-Check Exercises

**Exercise 1 — Counting combinations.** There are four axes: three environments, two stores, three notifier types, and two audit modes. Calculate total theoretical combinations. If the product supports only five value sets, what should be tested among the remaining ones? **Hint:** total is `3 × 2 × 3 × 2 = 36`; constraints should reject unsupported configs, focusing negative tests on risky entry paths rather than mechanically listing 31 identical negative tests.

**Exercise 2 — Invalid profile creation.** Try calling `compose(new Settings(Profile.LOCAL, "https://service.invalid"))` in the example. Predict the error type and when it occurs. **Hint:** validation must reject it before creating any remote resource.

**Exercise 3 — Missing audit bug.** Replace `RecordingAuditTrail` in the QA branch with `NoOpAuditTrail`. Which test fails? If you removed the `instanceof` checks, would the trace still catch the bug?

**Exercise 4 — Resource sharing bug.** Modify the production branch so `RemoteBookingRepository` and `RemoteNotifier` each receive a different `RemoteConnection`. Why might the code still type-check? How must the owner structure change to avoid leaking one connection? **Hint:** the `==` check catches the wrong identity; if two connections are intentional, `AppGraph` must own and close **both**.

**Exercise 5 — Designing a new variant.** Add `STAGING` following the workflow in Section 11. Present the profile table and positive/negative tests to add; `BookingService` should not need changes.

**Exercise 6 — Is pairwise enough?** A bug triggers only when `storage=REMOTE`, `audit=true`, and `notifier=REMOTE` simultaneously. If the current pairwise set does not contain this exact triple, is pairwise guaranteed to catch the bug? **Hint:** no; you need three-way interaction tests or explicit tests for every supported product profile.

## 13. Key Takeaways

**Reducing configuration combinations** does not mean skipping tests. The goal is to **reduce the states the application allows to be wired**, explicitly define **supported variants**, and thoroughly test each critical variant: right dependencies, right behavior, invalid config blocked, and resources managed through proper lifecycles.

Constructor injection keeps services independent of profiles; the **composition root** translates profiles into concrete object graphs and decides scope/ownership. In plain Java, we can already test the profile matrix, fail-fast constraints, `==` identity, and behavioral traces before moving registrations/bindings into a DI container.

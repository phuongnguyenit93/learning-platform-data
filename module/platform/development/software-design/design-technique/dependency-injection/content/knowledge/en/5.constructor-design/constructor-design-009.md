# Avoiding Implicit Default Dependencies Created Inside Constructors

## 1. Why Is the Constructor an Important Boundary for Dependency Injection?

In **Dependency Injection (DI)**, an object receives the collaborators (dependencies) it needs from the outside instead of deciding how to create them itself. This is one way to practice **Inversion of Control (IoC)**: authority to choose implementations, configure, and wire them moves outside the business class.

**Constructor injection** expresses this idea clearly: the constructor receives required dependencies and establishes an object ready to operate. For instance, `OrderService` needs an `AuditRecorder` to record confirmed-order events. When the dependency is passed via the constructor, whoever creates `OrderService` must make a concrete choice.

An easily overlooked design flaw is **a constructor silently creating a default implementation** when the caller does not provide a dependency. At first the code seems convenient, yet it obscures who decides which object is used, where it is configured, and who owns resource lifecycles.

**Lesson objectives:**

- Recognize common forms of implicit default dependencies created inside constructors.
- Explain their impact on implementation substitutability, configuration, testing, and lifecycle management.
- Write explicit constructor injection in plain Java, with a composition root responsible for wiring.
- Distinguish required dependencies, valid defaults, and truly optional dependencies.
- Know when to use factories, startup configuration, or a DI container.

## 2. Example of the Problem: Passing `null` Triggers Implicit Behavior

Consider the following design, where `OrderService` needs a place to record activity logs:

```java
// Illustrates a design flaw; related interfaces/classes
// are defined completely in the runnable example in section 4.
final class OrderService {
    private final AuditRecorder recorder;

    OrderService(AuditRecorder recorder) {
        this.recorder = recorder != null
                ? recorder
                : new ConsoleAuditRecorder();
    }

    void confirm(String orderId) {
        recorder.record("ORDER_CONFIRMED:" + orderId);
    }
}
```

These two calls produce two different behaviors:

```java
new OrderService(customRecorder); // Records audit wherever the caller chose.
new OrderService(null);           // Silently switches to console.
```

The constructor signature is `OrderService(AuditRecorder recorder)`, yet `recorder` is effectively treated as optional. Someone reading the signature cannot tell that `null` means "use console." An accidental wiring bug that passes `null` also turns into a service silently running with an unintended adapter.

If auditing is mandatory, silently falling back to console instead of the real audit system can lose events where tracking is required. If the dependency is a database connection, HTTP client, or email sender, an implicit default can also pull in I/O, credentials, connections, threads, or unmanaged resources.

The issue is **not every `new` expression appearing inside a constructor**. The issue lies in a business class choosing and instantiating an *independent-role collaborator* that should have been selected at the wiring site.

## 3. Common Forms of Implicit Defaults

### 3.1. Falling Back When a Dependency Is `null`

```java
this.recorder = recorder == null
        ? new ConsoleAuditRecorder()
        : recorder;
```

This pattern turns `null` into an undocumented configuration option. If a caller accidentally omits the dependency, the error does not surface at instantiation time.

Even if `ConsoleAuditRecorder` opens no external resources, `OrderService` still knows a concrete implementation. Switching to another audit library risks forcing edits to business code.

### 3.2. No-Arg Constructor Creating Collaborators Itself

```java
// Illustrative example of an approach requiring caution.
OrderService() {
    this(new ConsoleAuditRecorder());
}
```

A no-arg constructor often appears for "quick initialization," yet it hides implementation selection inside the business class itself. As a result, `new OrderService()` can behave differently depending on hardcoded choices.

If an API intentionally offers a sample configuration for library users, document its contract and limits clearly. For business services with required dependencies, a **factory placed at the application boundary** usually keeps default choices more transparent.

### 3.3. Unconditionally Creating the Dependency Despite Having a Parameter

```java
OrderService(AuditRecorder recorder) {
    // Parameter is ignored: the injection point is merely cosmetic.
    this.recorder = new ConsoleAuditRecorder();
}
```

This is no longer genuine constructor injection for `AuditRecorder`, because the supplied value does not govern which object gets used. Tests passing a fake cannot isolate the side effects of the real adapter either.

### 3.4. Using a Service Locator or Global State as the Default

```java
this.recorder = recorder != null
        ? recorder
        : GlobalRegistry.get(AuditRecorder.class);
```

This pattern may avoid `new`, yet the dependency is still **looked up implicitly** inside the constructor. Tests must prepare the global registry, and wiring becomes scattered. This is a manifestation of the Service Locator pattern; controlling the object graph becomes harder to follow.

### 3.5. Defaults That Mask Configuration or Resource Failures

```java
// Pseudocode: example of an idea to avoid.
try {
    this.recorder = createRemoteAuditRecorder();
} catch (RuntimeException ex) {
    this.recorder = new ConsoleAuditRecorder();
}
```

If a remote audit system is a mandatory requirement, this fallback turns a connection failure into a silent behavioral failure. When genuine failover is needed, design explicit retry/fallback policies, error observability, degraded-mode acceptance criteria, and clear ownership; do not let a constructor improvise operational policy.

## 4. The Clear Approach: Required Dependencies Passed Explicitly

Put all of the following code in `App.java`; the program uses plain Java with no DI container.

```java
import java.util.Objects;

// Contract that business logic genuinely needs.
interface AuditRecorder {
    void record(String event);
}

// Demo adapter, does not connect to external services.
final class ConsoleAuditRecorder implements AuditRecorder {
    @Override
    public void record(String event) {
        System.out.println("AUDIT " + event);
    }
}

final class OrderService {
    private final AuditRecorder recorder;

    OrderService(AuditRecorder recorder) {
        // Fail at object creation time if misconfigured.
        this.recorder = Objects.requireNonNull(recorder, "recorder");
    }

    void confirm(String orderId, long amountVnd) {
        if (orderId == null || orderId.trim().isEmpty()) {
            throw new IllegalArgumentException("Invalid order ID");
        }
        if (amountVnd <= 0) {
            throw new IllegalArgumentException("Amount must be positive");
        }

        recorder.record("ORDER_CONFIRMED:" + orderId + ":" + amountVnd);
    }
}

public class App {
    public static void main(String[] args) {
        // Composition root: selects, instantiates, and wires objects.
        AuditRecorder recorder = new ConsoleAuditRecorder();
        OrderService orders = new OrderService(recorder);

        orders.confirm("ORDER-123", 250_000);
    }
}
```

Run:

```bash
javac App.java
java App
```

Expected output:

```text
AUDIT ORDER_CONFIRMED:ORDER-123:250000
```

In this example:

1. `OrderService` knows only the `AuditRecorder` contract, not how `ConsoleAuditRecorder` is constructed.
2. `App.main` is the **composition root**, selecting the demo adapter and passing it to the constructor.
3. If a caller passes `null`, `Objects.requireNonNull` throws `NullPointerException` right at construction; there is no hidden default behavior.
4. Field `recorder` is `final`, expressing that the collaborator reference is fixed after initialization. This **does not automatically guarantee** that the implementation itself is immutable or thread-safe.

Switching from `ConsoleAuditRecorder` to a file, database, or API adapter can be done in the composition root as long as the new adapter satisfies the `AuditRecorder` contract. When swapping adapters, integration tests are still needed for real persistence behavior, configuration, and I/O errors.

### 4.1. Illustrating Decision Boundaries

```text
               Composition root (App.main)
                /                    \
         select implementation    create OrderService
         create AuditRecorder     pass recorder
                \                    /
                 v                  v
             AuditRecorder <---- OrderService
              (contract)            (consumer)
                 ^
                 |
          ConsoleAuditRecorder
          (demo implementation)
```

**Using dependencies** is separated from **creating and wiring** them. This is precisely why constructor injection is usually the first step before considering automation with a DI container.

## 5. Testing with Fakes: Implicit Default Bugs Become Obvious

Create file `OrderServiceTest.java` in the same folder as `App.java`:

```java
final class RecordingAuditRecorder implements AuditRecorder {
    int calls;
    String lastEvent;

    @Override
    public void record(String event) {
        calls++;
        lastEvent = event;
    }
}

public class OrderServiceTest {
    public static void main(String[] args) {
        RecordingAuditRecorder fake = new RecordingAuditRecorder();
        OrderService orders = new OrderService(fake);

        orders.confirm("TEST-001", 75_000);

        if (fake.calls != 1
                || !"ORDER_CONFIRMED:TEST-001:75000".equals(fake.lastEvent)) {
            throw new AssertionError("Did not invoke injected dependency properly");
        }

        boolean rejectedMissingDependency = false;
        try {
            new OrderService(null);
        } catch (NullPointerException expected) {
            rejectedMissingDependency = true;
        }

        if (!rejectedMissingDependency) {
            throw new AssertionError("Constructor must reject null dependency");
        }

        System.out.println("PASS");
    }
}
```

Run:

```bash
javac App.java OrderServiceTest.java
java OrderServiceTest
```

Output: `PASS`.

The test proves `OrderService` uses the exact injected object and **does not silently replace the fake with a default adapter**. It also verifies that missing-dependency errors happen in the constructor rather than surfacing late during business processing.

However, testing with fakes only verifies how the business class collaborates with `AuditRecorder`. It does not prove that a real audit adapter connects properly, persists complete data, or handles outages; integration tests and proper startup configuration are also needed.

## 6. Where Should Valid Defaults Be Declared?

"Defaults" are not inherently bad. What matters is **who makes the choice and whether that choice is explicit**.

### 6.1. Choosing Default Adapters at the Composition Root

If demos use console, test environments use fakes, and production uses a remote adapter, those selections can live in startup wiring:

```java
// Configuration example at the application boundary.
static OrderService createForDemo() {
    return new OrderService(new ConsoleAuditRecorder());
}
```

This factory lives **outside `OrderService`**. The name `createForDemo` shows callers the purpose of the choice. Real applications can place similar factories in configuration modules with dependencies, credentials, and lifecycles managed centrally.

When multiple environments exist, the composition root can read valid configuration and select the implementation. Missing or invalid configuration should fail clearly, especially for dependencies serving mandatory requirements.

### 6.2. Not Every Default Value Is a Dependency

Creating immutable, strictly internal values can be a normal responsibility of a constructor:

```java
final class SearchRequest {
    private final int pageSize;

    SearchRequest(Integer requestedSize) {
        // Default for input data: does not create external collaborators.
        this.pageSize = requestedSize == null ? 20 : requestedSize;
        if (pageSize <= 0) {
            throw new IllegalArgumentException("pageSize must be positive");
        }
    }

    int pageSize() {
        return pageSize;
    }
}
```

Here, `20` is a **default rule for input data**, not an adapter with behavior, I/O, or its own lifecycle. If that rule belongs to `SearchRequest`'s contract, placing it in the constructor can be sensible and easy to test.

Similarly, creating `new ArrayList<>()`, `new Money(...)`, or an internal value object does not automatically violate DI. Distinguish **data objects owned by the class** from **independent collaborators** that the class uses to get work done.

### 6.3. A Truly Optional Dependency

If business requirements permit **not sending telemetry**, an explicit way to express it is creating a `NoOpTelemetry` adapter and letting the wiring site intentionally choose it:

```java
interface Telemetry {
    void track(String event);
}

final class NoOpTelemetry implements Telemetry {
    @Override
    public void track(String event) {
        // Intentionally collect no telemetry.
    }
}

final class ReportService {
    private final Telemetry telemetry;

    ReportService(Telemetry telemetry) {
        this.telemetry = java.util.Objects.requireNonNull(
                telemetry, "telemetry");
    }
}
```

The composition root can call `new ReportService(new NoOpTelemetry())` when skipping telemetry is acceptable. Thus, the decision "do not send" is **an explicit choice**. Never use a No-Op to mask mandatory audit logging, notifications, or persistence.

Another option is modeling optionality in the API, such as via a configuration object or an appropriate value type. Either way, clearly document whether "no dependency" is a valid business case or a configuration error.

## 7. Why Do Implicit Defaults Create Costs in Real Systems?

| Risk | When constructors pick defaults implicitly | With explicit wiring |
| --- | --- | --- |
| **Catching misconfiguration** | `null` can turn into an unintended adapter. | Missing required dependencies fail early at object creation. |
| **Testability** | Tests may accidentally hit real files, network, clock, console, or global registry. | Tests intentionally pass fakes, stubs, or fixed clocks. |
| **Swapping implementations** | Business class needs editing because it references the default implementation. | Swap adapters in the composition root or DI config. |
| **Observing behavior** | Two callers use the same constructor yet behavior hinges on hidden `null` handling. | Choices appear directly at the wiring site. |
| **Scope management** | Constructor might create private resources when sharing is needed, or vice versa. | Wiring site decides single shared instance vs. per-request instance. |
| **Lifecycle management** | Unclear who closes connections, streams, or thread pools created inside constructors. | Resource owner is defined at the initialization boundary. |
| **Cost of change** | Configuration and adapter selection policies scatter across business classes. | Choices are centralized and easy to audit. |

### 7.1. Lifecycle-Managed Resources: Risks Hidden Behind Constructors

For instance, if each `OrderService` instantiation creates a new HTTP client or thread pool, the system may allocate far more resources than needed. If a dependency implements `AutoCloseable`, designers must define who owns and calls `close()`.

DI **does not automatically close resources**. The composition root or a lifecycle manager must do so according to the dependency's contract. A DI container can provide lifecycle hooks, yet it cannot guarantee proper cleanup if scope or configuration is wrong.

### 7.2. Defaults for Stateful Objects

A collaborator remembering `currentUser`, session, request ID, or temporary data cannot casually be created once and shared across all users. Conversely, a thread-safe component managing a connection pool may need sharing to avoid opening too many connections.

Moving dependency creation out of business service constructors makes deciding **scope** straightforward: shared singleton, fresh instance per injection, or per-request object. No single scope fits every dependency; you must inspect statefulness, concurrency, and ownership for each implementation.

### 7.3. Hiding Errors Can Be Worse Than Throwing Them

If a mandatory notification provider fails to configure, silently falling back to console makes the app look healthy while users never receive notifications. If operations intentionally permit a degraded mode, enforce an explicit, monitored policy decided at the appropriate boundary. A constructor should not guess operational policy from encountering `null` or an exception.

## 8. Context-Dependent Exceptions to Evaluate

There is no absolute rule saying "a constructor may never call `new`." Evaluate the role and scope of the instantiated object.

- **Creating internal data:** `new ArrayList<>()` for private state or creating immutable value objects is usually fine; those are not necessarily injectable dependencies.
- **Delegating to a primary constructor:** a convenience constructor may call `this(...)` with clearly published pure configuration values. Yet if it implicitly creates a database client, system clock, or SMTP sender, re-check substitutability and testability.
- **Dependencies needing dynamic runtime arguments on each call:** consider injecting a **factory** or contextual creator; the factory itself should be supplied externally if it encapsulates replaceable dependency choices.
- **Libraries offering public default APIs:** a convenience constructor intentionally picking an implementation can be acceptable in a small SDK if behavior is clearly documented and injection points remain available for customization. That is an API trade-off, not something to copy blindly into every business class.

A useful signal is **whether the new object's behavior depends on the environment**. System clocks, random generators, external network clients, file systems, email senders, and database repositories usually deserve explicit injection if tests verify decisions sensitive to time, data, or I/O. Plain data objects can usually be constructed locally.

## 9. Process for Refactoring a Constructor with Implicit Defaults

Suppose existing code looks like this:

```java
// Pseudocode: JdbcInvoiceRepository/SmtpInvoiceSender
// represent real adapters of the application.
InvoiceService(InvoiceRepository repository, InvoiceSender sender) {
    this.repository = repository == null
            ? new JdbcInvoiceRepository()
            : repository;
    this.sender = sender == null
            ? new SmtpInvoiceSender()
            : sender;
}
```

You can refactor in steps:

1. **Identify required dependencies:** can `InvoiceService` operate validly without repository or sender? If not, `null` should never be treated as valid.
2. **Turn the constructor into a clear contract:** assign `this.repository = Objects.requireNonNull(repository, "repository")` and similarly for `sender`. For genuinely skippable dependencies, express optionality explicitly in the API.
3. **Move adapter selection to the composition root:** startup reads configuration, creates the corresponding repository and sender, and calls the constructor with both objects.
4. **Clarify ownership and scope:** ensure database pools/clients are closed on application shutdown; do not mistake per-request objects for globally shared ones.
5. **Add meaningful tests:** business tests with fakes, startup tests catching missing config, integration tests verifying real adapters.
6. **Remove old fallbacks:** once all instantiation paths are migrated, delete obsolete no-arg constructors or implicit fallback helpers.

You do not need a DI container for these steps. When the object graph grows large, a container can assist with wiring; the mindset of controlling dependencies and failing fast remains the same.

## 10. Practice Exercise and Self-Assessment Questions

**Context:** `ReportService` generates reports, using `ReportRepository` to fetch data and `ReportPublisher` to publish them. Its current constructor has two fallbacks:

```java
// Pseudocode: illustrates two dependencies only.
ReportService(ReportRepository repository, ReportPublisher publisher) {
    this.repository = repository != null
            ? repository
            : new SqlReportRepository();
    this.publisher = publisher != null
            ? publisher
            : new LocalFilePublisher();
}
```

Tasks:

1. Identify two decisions currently hidden inside the constructor; explain why passing `null` makes configuration errors likely.
2. Rewrite constructor injection using `Objects.requireNonNull`; if both dependencies are required, what types and visibility should the two fields have?
3. Sketch a `main` method acting as the composition root selecting `SqlReportRepository` and `LocalFilePublisher`. Indicate which object might own closable resources.
4. Create a fake `ReportRepository` returning fixed data and a fake `ReportPublisher` recording published reports; write a test verifying `ReportService` uses them properly.
5. Suppose a demo environment wants an in-memory repository. Show how to select it in the composition root without modifying `ReportService`.
6. If `ReportPublisher` is optional in only one use case, propose how to express that optionality explicitly and state when a No-Op publisher would be inappropriate.

**Guidance check:** `ReportService` should depend on repository and publisher contracts; concrete implementations belong at the wiring site. Fake-based tests verify business logic without replacing SQL, file, or runtime-config testing. If reports are strictly required to be published, `NoOpReportPublisher` must never be used to silently hide missing configuration.

**Takeaway:** Constructor injection is valuable because it **forces callers to publicly declare choices for required dependencies** and helps objects start in a valid state. Fail early when dependencies are missing, move implementation selection and resource management to the composition root, and keep defaults inside constructors only when they truly belong to the object's value contract. This gives you a solid foundation for learning scope management, lifecycles, and scaling up to DI containers later.

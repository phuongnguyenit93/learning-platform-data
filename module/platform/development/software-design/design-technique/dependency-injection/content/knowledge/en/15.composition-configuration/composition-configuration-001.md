# Distinguishing Value Configuration from Dependency Registration

When starting a Java application, we often read values such as `notice.mode=memory`, `notice.prefix=BOOKING`, connection timeouts, or the runtime environment name. At the same time, the application must decide which objects to use: a storage adapter, a notification sender, a time source, or business services. These two groups of decisions are related, yet they are **not the same kind of configuration**.

- **Value configuration** describes the data, parameters, and choices that can vary by runtime environment.
- **Dependency registration** describes which implementations can be created, how to create them, and which object is supplied to a consumer via **Dependency Injection (DI)**.

For example, the string `notice.mode=memory` is a **value**. Registering `MEMORY → RecordingNoticeSender::new` is a **component creation rule**. A value can be used to select a registration rule, but the string `memory` itself is not an already-created sender object.

This lesson belongs to the **Composition Configuration** chapter of the **DEPENDENCY_INJECTION** module. We will build a **composition root** in plain Java, clearly distinguish value configuration from registration rules and dependency selection, practice **constructor injection** and **Inversion of Control (IoC)**, determine scope/lifecycle, and test without starting a DI container.

## 1. Two Different Kinds of Information at Application Startup

Consider a booking confirmation feature. `BookingService` needs to send notifications through the `NoticeSender` contract. Upon deployment, the application receives two values:

```properties
notice.mode=memory
notice.prefix=BOOKING
```

Their meanings:

- `notice.mode` indicates a **configuration choice**: use `memory` mode instead of `console`. This value must be mapped to a valid option.
- `notice.prefix` is **data used to construct the notification content**; changing the prefix does not necessarily require writing a new class.

In startup code, the application can define two registrations:

```java
registry.register(NoticeMode.CONSOLE, ConsoleNoticeSender::new);
registry.register(NoticeMode.MEMORY, RecordingNoticeSender::new);
```

These lines do not declare two configuration values. They provide **two dependency creation capabilities** corresponding to the two modes, so the composition root can choose one. The type and variable names in this snippet will be defined in the complete Java example in Section 4.

| Question | Value Configuration | Dependency Registration |
| --- | --- | --- |
| What does it describe? | Environment parameters and choices | Components that can be created/supplied to the graph |
| Examples | `notice.mode=memory`, `notice.prefix=BOOKING` | `MEMORY → RecordingNoticeSender::new` |
| Common data types | `String`, `int`, `Duration`, enum, immutable settings object | Constructor, factory, `Supplier<T>`, interface → implementation binding |
| What needs validation? | Format, value domain, required/default, relationships between values | Valid registration exists, no duplicate keys, sufficient dependencies, appropriate scope |
| When does it take effect? | When reading and converting values; may be a startup snapshot | During initialization or when a provider creates/retrieves an instance |
| Who uses it directly? | Composition root, adapter, or consumer that needs the value | Composition root/container to assemble objects |
| Common errors | `timeout=abc`, unsupported mode, missing required value | No sender for the selected mode, duplicate registration, or instance shared with wrong scope |

**Not every configuration value needs its own DI object.** A string prefix can be a valid constructor parameter. Conversely, a `NoticeSender` cannot be replaced by a class-name string and left for a business service to instantiate via reflection.

## 2. Transformation Flow: Raw Values → Typed Configuration → Registration Selection → Object Graph

We should separate the steps at the composition point:

```mermaid
flowchart TD
    Raw["Raw values: Properties / env / CLI"] --> Parse["Parse + validate"]
    Parse --> Typed["AppSettings: mode, prefix"]
    Typed --> Root["Composition root"]
    Reg["Registration: mode → NoticeSender factory"] --> Root
    Root --> Selected["Concrete selected NoticeSender"]
    Root --> Service["BookingService"]
    Selected -->|"constructor injection"| Service
    Typed -->|"prefix passed into constructor"| Service
    Clock["Clock from composition root"] --> Service
```

This process has clear boundaries:

1. **Read configuration:** receive values from files, environment variables, command-line arguments, or a configuration system. Those sources usually return strings.
2. **Convert and validate:** convert strings into enums, numbers, `Duration`, or a typed settings object. Reject invalid values right at this boundary.
3. **Register components:** specify which implementations and factories are *allowed* to be used; check for duplicate keys if the application requires uniqueness.
4. **Select and instantiate:** use settings to pick a registration, invoke the factory according to the creation policy, and wire the graph.
5. **Inject dependencies:** the consumer's constructor receives the objects along with the values it actually needs; the consumer does not read `System.getenv(...)` or look up adapters in a global registry.

Placing these decisions in the composition root embodies **IoC**: the business object does not decide which implementation to use or how to create it. **DI** is the mechanism for passing the selected instance into the consumer.

### 2.1. Typed Configuration Is a Useful Boundary

The string `notice.mode=memory` can be converted into the enum `NoticeMode.MEMORY`. The string `notice.prefix=BOOKING` is checked to be non-blank and kept as an immutable value. From there, internal application components use a valid `AppSettings` instead of repeating parsing logic in multiple places.

**Fail fast** differs by error source:

- Invalid value, e.g. `notice.mode=unknown` → **value configuration** error.
- Valid value `MEMORY` but the registry has no matching factory → **registration/wiring** error.
- Registry has two factories with the same key `MEMORY` → **duplicate registration** error.
- Factory returns `null` or misses a constructor dependency → **object creation** error.
- Adapter has valid configuration but external connection fails during use → **runtime or integration** error, needing separate handling.

Surfacing errors at the right layer helps operators understand whether to fix a config file, fix component registration, or inspect an external resource.

## 3. Value Configuration: Defining Sources, Precedence, and Defaults

Applications often have multiple configuration sources: defaults in code, environment-specific files, environment variables, and runtime arguments. **Precedence must be specified** rather than letting business logic choose a source on its own. An illustrative policy might be:

```text
defaults < config file < environment variables < command-line arguments
```

The `<` sign in the diagram indicates that a source on the right is allowed to override a value with the same key from a source on the left. This is **only an illustrative rule**, not the default rule of `java.util.Properties` or every framework.

When merging configuration sources, you should clearly define:

| Policy | Question to Answer |
| --- | --- |
| Required values | Does a missing key halt startup? |
| Default values | Are defaults safe and explicitly documented? |
| Overriding | Which source wins when the same key has multiple values? |
| Format | Does the string need to become an enum, integer, `Duration`, URL, or list? |
| Bounds | Are negative or excessively large timeouts allowed? |
| Sensitive values | Where are secrets fetched from, who has read access, could they be logged accidentally? |
| Application timing | Read once at startup or support dynamic updates? |

For example, timeout configuration should be parsed into a `Duration` with an explicit unit; if you only use the number `5000`, readers can hardly tell whether it means milliseconds or seconds. For paths or endpoints, syntax validation alone does not prove the external resource is operational. A separate connectivity check is needed.

**Do not use configuration to mask missing required components.** If the system is required to persist data, a missing repository cannot be "resolved" by defaulting to a no-op repository, unless the business domain explicitly defines such an operating mode.

## 4. Complete Java Example: Separating `AppSettings` from `SenderRegistry`

This example intentionally has only two notification modes:

- `CONSOLE`: notifications are printed to standard output.
- `MEMORY`: notifications are recorded in an in-memory list for observation and testing.

`AppSettings` is responsible for **parsing and validating values**. `SenderRegistry` is responsible for **registering factories by mode**. `compose(...)` receives both sources of information, selects a sender, and injects the sender along with the prefix and `Clock` into `BookingService`.

Save the entire code into **`CompositionConfigExample.java`**, using JDK 11 or higher:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Properties;
import java.util.function.Supplier;

public final class CompositionConfigExample {
    private CompositionConfigExample() {}

    public enum NoticeMode {
        CONSOLE, MEMORY
    }

    // Holds only parsed and validated VALUES.
    public static final class AppSettings {
        private final NoticeMode mode;
        private final String prefix;

        private AppSettings(NoticeMode mode, String prefix) {
            this.mode = mode;
            this.prefix = prefix;
        }

        public static AppSettings from(Properties raw) {
            Objects.requireNonNull(raw, "raw");

            String modeValue = raw.getProperty(
                "notice.mode", "console").trim();
            NoticeMode mode;
            try {
                mode = NoticeMode.valueOf(
                    modeValue.toUpperCase(Locale.ROOT));
            } catch (IllegalArgumentException error) {
                throw new IllegalArgumentException(
                    "Unsupported notice.mode: " + modeValue, error);
            }

            String prefix = raw.getProperty(
                "notice.prefix", "booking").trim();
            if (prefix.isEmpty()) {
                throw new IllegalArgumentException(
                    "notice.prefix must not be blank");
            }
            return new AppSettings(mode, prefix);
        }

        public NoticeMode mode() {
            return mode;
        }

        public String prefix() {
            return prefix;
        }
    }

    public interface NoticeSender {
        void send(String message);
    }

    public static final class ConsoleNoticeSender
            implements NoticeSender {
        @Override
        public void send(String message) {
            System.out.println("Notice: " + message);
        }
    }

    public static final class RecordingNoticeSender
            implements NoticeSender {
        private final List<String> messages = new ArrayList<>();

        @Override
        public void send(String message) {
            messages.add(Objects.requireNonNull(message, "message"));
        }

        public List<String> messages() {
            return List.copyOf(messages);
        }
    }

    // Holds factory REGISTRATIONS; not a place to store mode/prefix values.
    public static final class SenderRegistry {
        private final Map<NoticeMode, Supplier<? extends NoticeSender>>
            factories = new EnumMap<>(NoticeMode.class);

        public void register(
                NoticeMode mode, Supplier<? extends NoticeSender> factory) {
            Objects.requireNonNull(mode, "mode");
            Objects.requireNonNull(factory, "factory");
            if (factories.putIfAbsent(mode, factory) != null) {
                throw new IllegalArgumentException(
                    "Duplicate NoticeSender registration for " + mode);
            }
        }

        public NoticeSender create(NoticeMode mode) {
            Objects.requireNonNull(mode, "mode");
            Supplier<? extends NoticeSender> factory = factories.get(mode);
            if (factory == null) {
                throw new IllegalStateException(
                    "Missing NoticeSender registration for " + mode);
            }
            return Objects.requireNonNull(
                factory.get(), "NoticeSender factory returned null for " + mode);
        }
    }

    public static final class BookingService {
        private final NoticeSender sender;
        private final String prefix;
        private final Clock clock;

        public BookingService(
                NoticeSender sender, String prefix, Clock clock) {
            this.sender = Objects.requireNonNull(sender, "sender");
            Objects.requireNonNull(prefix, "prefix");
            if (prefix.trim().isEmpty()) {
                throw new IllegalArgumentException("prefix must not be blank");
            }
            this.prefix = prefix;
            this.clock = Objects.requireNonNull(clock, "clock");
        }

        public void confirm(String bookingId) {
            if (bookingId == null || bookingId.trim().isEmpty()) {
                throw new IllegalArgumentException(
                    "bookingId must not be blank");
            }
            sender.send(prefix + ":" + bookingId + "@" + clock.instant());
        }
    }

    // In this exercise, graph allows observing the wiring.
    public static final class AppGraph {
        public final AppSettings settings;
        public final NoticeSender sender;
        public final BookingService bookingService;

        private AppGraph(
                AppSettings settings, NoticeSender sender,
                BookingService bookingService) {
            this.settings = settings;
            this.sender = sender;
            this.bookingService = bookingService;
        }
    }

    // Composition root: parse first, then select/create dependencies.
    public static AppGraph compose(
            Properties raw, SenderRegistry registry, Clock clock) {
        Objects.requireNonNull(registry, "registry");
        Objects.requireNonNull(clock, "clock");
        AppSettings settings = AppSettings.from(raw);
        NoticeSender sender = registry.create(settings.mode());
        BookingService service =
            new BookingService(sender, settings.prefix(), clock);
        return new AppGraph(settings, sender, service);
    }

    public static void main(String[] args) {
        Properties raw = new Properties();
        raw.setProperty("notice.mode", "memory");
        raw.setProperty("notice.prefix", "BOOKING");

        SenderRegistry registry = new SenderRegistry();
        registry.register(NoticeMode.CONSOLE, ConsoleNoticeSender::new);
        registry.register(NoticeMode.MEMORY, RecordingNoticeSender::new);

        Clock clock = Clock.fixed(
            Instant.parse("2026-01-10T10:15:30Z"), ZoneOffset.UTC);
        AppGraph graph = compose(raw, registry, clock);
        graph.bookingService.confirm("BK-101");

        System.out.println("Selected mode: " + graph.settings.mode());
        System.out.println("Selected adapter: "
            + graph.sender.getClass().getSimpleName());
        System.out.println("Messages: "
            + ((RecordingNoticeSender) graph.sender).messages());
    }
}
```

Compile and run:

```bash
javac CompositionConfigExample.java
java CompositionConfigExample
```

Expected output:

```text
Selected mode: MEMORY
Selected adapter: RecordingNoticeSender
Messages: [BOOKING:BK-101@2026-01-10T10:15:30Z]
```

Here, the cast in `main()` is only used to **observe the demo's MEMORY adapter** that the composition root explicitly selected. `BookingService` does not cast or know the `RecordingNoticeSender` class; it only calls the `NoticeSender` contract. In a real application, such observation belongs in adapters/tests or telemetry, without forcing business logic to depend on an implementation.

### 4.1. What Belongs to Value Configuration?

`AppSettings.from(raw)` processes the strings `memory` and `BOOKING`. Once `AppSettings` is created, both are typed and validated:

- `NoticeMode` is an enum with two supported values.
- `prefix` is a non-empty string after trimming leading/trailing whitespace.
- Defaults are declared in code: `console` and `booking`.

`AppSettings` is a **value-immutable** object after creation. If the caller modifies `Properties` afterward, the existing graph's settings still retain the parsed selection. That is the **snapshot at composition time** convention, not an automatic synchronization between `Properties` and the created graph.

### 4.2. What Belongs to Object Registration?

`SenderRegistry.register(...)` stores factories for each `NoticeMode`. The registry rejects duplicate mode registrations. `SenderRegistry.create(...)` checks that the mode is registered and that the factory does not return `null`.

In the example, registrations use the method references `ConsoleNoticeSender::new` and `RecordingNoticeSender::new`. Each call to such a factory creates a new adapter, but `compose(...)` invokes the factory **only once per graph**. Therefore, multiple calls to `bookingService.confirm(...)` within the same graph share one sender.

Do not assume that "having a `Supplier` means every business call to the service gets a new instance." A new object is created **when the composition root calls `registry.create(...)`**, not on every `confirm(...)` call. If you register `() -> sharedSender`, two compositions can even receive the **same instance**. Lifecycle rules depend on the factory and where it is called.

### 4.3. Why Is the Registry Not Passed into the Service?

If `BookingService` received `SenderRegistry` and called `create(settings.mode())` on every confirmation, it would become responsible for implementation selection, creation timing, and registration error handling. Those responsibilities belong to the **composition root** in this example.

Instead of letting the service read `notice.mode` and know which adapters exist, the composition root passes **a single selected `NoticeSender`** into the constructor. As a result, the service does not depend on environment names, selection logic, or configuration libraries. This is a crucial DI/IoC boundary.

## 5. Testing in Plain Java: Separating Value Errors from Wiring Errors

A useful check suite should verify both **value configuration** and **registration/selection policies**. The following tests run directly via `main()`, without needing Spring, JUnit, file access, or environment variables.

Save the code as **`CompositionConfigCheck.java`** in the same directory as the example above:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import java.util.Properties;
import java.util.concurrent.atomic.AtomicInteger;

public final class CompositionConfigCheck {
    private static final Clock FIXED_CLOCK = Clock.fixed(
        Instant.parse("2026-01-10T10:15:30Z"), ZoneOffset.UTC);

    private static Properties config(String mode, String prefix) {
        Properties properties = new Properties();
        properties.setProperty("notice.mode", mode);
        properties.setProperty("notice.prefix", prefix);
        return properties;
    }

    private static void check(boolean ok, String message) {
        if (!ok) {
            throw new AssertionError(message);
        }
    }

    private static void expectFailure(
            Runnable action, Class<? extends Throwable> type,
            String messageFragment) {
        try {
            action.run();
        } catch (Throwable failure) {
            if (type.isInstance(failure)
                    && failure.getMessage() != null
                    && failure.getMessage().contains(messageFragment)) {
                return;
            }
            throw new AssertionError(
                "Unexpected failure: " + failure, failure);
        }
        throw new AssertionError(
            "Expected failure containing: " + messageFragment);
    }

    private static void selectsRegisteredAdapter() {
        Properties raw = config("memory", "APP");
        AtomicInteger memoryCreates = new AtomicInteger();
        AtomicInteger consoleCreates = new AtomicInteger();
        CompositionConfigExample.RecordingNoticeSender memory =
            new CompositionConfigExample.RecordingNoticeSender();

        CompositionConfigExample.SenderRegistry registry =
            new CompositionConfigExample.SenderRegistry();
        registry.register(CompositionConfigExample.NoticeMode.MEMORY, () -> {
            memoryCreates.incrementAndGet();
            return memory;
        });
        registry.register(CompositionConfigExample.NoticeMode.CONSOLE, () -> {
            consoleCreates.incrementAndGet();
            return message -> {};
        });

        CompositionConfigExample.AppGraph graph =
            CompositionConfigExample.compose(raw, registry, FIXED_CLOCK);
        check(memoryCreates.get() == 1 && consoleCreates.get() == 0,
              "Must instantiate only the selected registration");
        graph.bookingService.confirm("BK-A");
        check(memory.messages().equals(
                List.of("APP:BK-A@2026-01-10T10:15:30Z")),
              "Sender and prefix must match settings");
    }

    private static void defaultsAreTypedAndApplied() {
        Properties raw = new Properties();
        CompositionConfigExample.AppSettings settings =
            CompositionConfigExample.AppSettings.from(raw);
        check(settings.mode() == CompositionConfigExample.NoticeMode.CONSOLE,
              "Expected declared default mode");
        check("booking".equals(settings.prefix()),
              "Expected declared default prefix");
    }

    private static void invalidValueFailsBeforeFactoryCall() {
        AtomicInteger creates = new AtomicInteger();
        CompositionConfigExample.SenderRegistry registry =
            new CompositionConfigExample.SenderRegistry();
        registry.register(CompositionConfigExample.NoticeMode.MEMORY, () -> {
            creates.incrementAndGet();
            return message -> {};
        });

        expectFailure(
            () -> CompositionConfigExample.compose(
                config("unknown", "APP"), registry, FIXED_CLOCK),
            IllegalArgumentException.class, "Unsupported notice.mode");
        expectFailure(
            () -> CompositionConfigExample.compose(
                config("memory", " "), registry, FIXED_CLOCK),
            IllegalArgumentException.class,
            "notice.prefix must not be blank");
        check(creates.get() == 0,
              "Bad values must fail before creating dependencies");
    }

    private static void missingRegistrationFailsClearly() {
        CompositionConfigExample.SenderRegistry registry =
            new CompositionConfigExample.SenderRegistry();
        registry.register(
            CompositionConfigExample.NoticeMode.CONSOLE,
            CompositionConfigExample.ConsoleNoticeSender::new);
        expectFailure(
            () -> CompositionConfigExample.compose(
                config("memory", "APP"), registry, FIXED_CLOCK),
            IllegalStateException.class,
            "Missing NoticeSender registration for MEMORY");
    }

    private static void duplicateRegistrationFailsClearly() {
        CompositionConfigExample.SenderRegistry registry =
            new CompositionConfigExample.SenderRegistry();
        registry.register(
            CompositionConfigExample.NoticeMode.MEMORY,
            CompositionConfigExample.RecordingNoticeSender::new);
        expectFailure(
            () -> registry.register(
                CompositionConfigExample.NoticeMode.MEMORY,
                CompositionConfigExample.RecordingNoticeSender::new),
            IllegalArgumentException.class,
            "Duplicate NoticeSender registration for MEMORY");
    }

    private static void inputChangeDoesNotRewireExistingGraph() {
        Properties raw = config("memory", "OLD");
        CompositionConfigExample.RecordingNoticeSender memory =
            new CompositionConfigExample.RecordingNoticeSender();
        CompositionConfigExample.RecordingNoticeSender console =
            new CompositionConfigExample.RecordingNoticeSender();
        CompositionConfigExample.SenderRegistry registry =
            new CompositionConfigExample.SenderRegistry();
        registry.register(
            CompositionConfigExample.NoticeMode.MEMORY, () -> memory);
        registry.register(
            CompositionConfigExample.NoticeMode.CONSOLE, () -> console);

        CompositionConfigExample.AppGraph existing =
            CompositionConfigExample.compose(raw, registry, FIXED_CLOCK);
        raw.setProperty("notice.mode", "console");
        raw.setProperty("notice.prefix", "NEW");

        existing.bookingService.confirm("BK-OLD");
        check(memory.messages().equals(
                List.of("OLD:BK-OLD@2026-01-10T10:15:30Z")),
              "Existing graph must keep parsed snapshot and sender");
        check(console.messages().isEmpty(),
              "Changing raw values must not silently rewire old graph");

        CompositionConfigExample.AppGraph next =
            CompositionConfigExample.compose(raw, registry, FIXED_CLOCK);
        next.bookingService.confirm("BK-NEW");
        check(console.messages().equals(
                List.of("NEW:BK-NEW@2026-01-10T10:15:30Z")),
              "Recomposition should use updated values");
    }

    private static void registrationCanControlInstanceScope() {
        Properties raw = config("memory", "APP");
        CompositionConfigExample.SenderRegistry fresh =
            new CompositionConfigExample.SenderRegistry();
        fresh.register(
            CompositionConfigExample.NoticeMode.MEMORY,
            CompositionConfigExample.RecordingNoticeSender::new);
        CompositionConfigExample.AppGraph first =
            CompositionConfigExample.compose(raw, fresh, FIXED_CLOCK);
        CompositionConfigExample.AppGraph second =
            CompositionConfigExample.compose(raw, fresh, FIXED_CLOCK);
        check(first.sender != second.sender,
              "Constructor factory should create one sender per graph");

        CompositionConfigExample.RecordingNoticeSender shared =
            new CompositionConfigExample.RecordingNoticeSender();
        CompositionConfigExample.SenderRegistry reused =
            new CompositionConfigExample.SenderRegistry();
        reused.register(
            CompositionConfigExample.NoticeMode.MEMORY, () -> shared);
        check(CompositionConfigExample.compose(
                raw, reused, FIXED_CLOCK).sender == shared,
              "Factory may return a pre-existing instance");
        check(CompositionConfigExample.compose(
                raw, reused, FIXED_CLOCK).sender == shared,
              "Supplier itself does not promise a fresh object");
    }

    private static void invalidFactoryResultFailsClearly() {
        CompositionConfigExample.SenderRegistry registry =
            new CompositionConfigExample.SenderRegistry();
        registry.register(
            CompositionConfigExample.NoticeMode.MEMORY, () -> null);
        expectFailure(
            () -> CompositionConfigExample.compose(
                config("memory", "APP"), registry, FIXED_CLOCK),
            NullPointerException.class,
            "NoticeSender factory returned null for MEMORY");
    }

    public static void main(String[] args) {
        selectsRegisteredAdapter();
        defaultsAreTypedAndApplied();
        invalidValueFailsBeforeFactoryCall();
        missingRegistrationFailsClearly();
        duplicateRegistrationFailsClearly();
        inputChangeDoesNotRewireExistingGraph();
        registrationCanControlInstanceScope();
        invalidFactoryResultFailsClearly();
        System.out.println("PASS: 8 composition configuration checks");
    }
}
```

Run:

```bash
javac CompositionConfigExample.java CompositionConfigCheck.java
java CompositionConfigCheck
```

Output when all checks pass:

```text
PASS: 8 composition configuration checks
```

These checks use `AssertionError` via `check(...)`, so enabling the `-ea` flag is not required. These are **plain Java** tests focused on configuration rules, instance selection, and graph scope.

| Check | Verified Behavior |
| --- | --- |
| `selectsRegisteredAdapter` | Mode is a value, factory is a registration, and only the selected factory is called |
| `defaultsAreTypedAndApplied` | Default values are converted into typed settings |
| `invalidValueFailsBeforeFactoryCall` | Invalid mode/prefix is rejected before creating any adapter |
| `missingRegistrationFailsClearly` | Valid mode without a binding causes a wiring error |
| `duplicateRegistrationFailsClearly` | Two registrations for the same mode do not silently overwrite each other |
| `inputChangeDoesNotRewireExistingGraph` | A running graph uses a settings snapshot; recomposition is needed to apply changes |
| `registrationCanControlInstanceScope` | A factory can create a new instance or return an existing one per policy |
| `invalidFactoryResultFailsClearly` | Invalid factory results are caught at the composition root |

These tests do not yet prove that a real network or database adapter can connect or handle multiple threads. Those guarantees require separate **integration tests** with test resources and corresponding deployment configurations.

## 6. Runtime Configuration Changes Do Not Automatically Rewire an Assembled Graph

Once the composition root has created:

```java
AppSettings settings = AppSettings.from(raw);
NoticeSender sender = registry.create(settings.mode());
BookingService service =
    new BookingService(sender, settings.prefix(), clock);
```

`BookingService` holds a reference to the provided sender and prefix string. Modifying `raw.setProperty("notice.mode", "console")` afterward **does not automatically replace the sender** inside the service. This is reasonable behavior for an application that reads configuration once at startup.

If a product requires **dynamic configuration**, an explicit application mechanism must be designed:

- Build and validate a new configuration snapshot; if valid, construct a new graph and swap the entry point in a controlled manner.
- Or inject an object providing the current configuration with clear semantics, ensuring reads/writes and adapter swaps remain consistent.
- For adapters holding resources, close the old graph only after in-flight operations finish or via a safe handoff mechanism.

Do not let multiple services call `System.getenv(...)` or read mutable `Properties` to "self-update," as this can cause one service to see the old configuration while another sees the new configuration within the same transaction.

### 6.1. Do Not Mix Values and Registrations into a Class-Name String

A configuration style that introduces design risks is:

```properties
notice.implementation=com.example.mail.CustomNoticeSender
```

and then letting `BookingService` use reflection to load the class and instantiate it. This makes the service depend on object construction details, making constructors, scope, and closing ownership hard to verify; configuration must also know concrete class names. Plugin/reflection mechanisms should only be used when intentionally required, with a validation pipeline, an allowlist of loadable classes, and a clear lifecycle owner.

For the current example, **mode is a validated business/configuration key** and the registry allows only factories programmatically registered by the application. The composition root is responsible for connecting the two sides, while the service receives only the `NoticeSender` contract.

## 7. Scope, Lifecycle, and Ownership Do Not Live in Configuration Strings

Try putting `notice.mode=memory` twice in two configuration files: that **does not tell you** whether the application creates one or two `RecordingNoticeSender` instances. How many instances are created depends on the registration, when the factory is called, and the scope of the composition root.

| Component | Nature | Lifecycle Decision in Example |
| --- | --- | --- |
| `AppSettings` | Immutable value | One snapshot per `compose(...)` call |
| `SenderRegistry` | Registered factories | Created by the caller and can be reused to compose multiple graphs |
| `NoticeSender` | Selected dependency | `registry.create(...)` called **once per graph** |
| `BookingService` | Injected consumer | One new service per graph, keeping the selected sender |
| `Clock` | Abstraction for time | Caller decides sharing; tests use `Clock.fixed(...)` |
| `RecordingNoticeSender` | In-memory stateful adapter | Each instance has its own list; not thread-safe in the demo |

The `RecordingNoticeSender::new` factory creates a new sender on each composition, whereas `() -> sharedSender` returns the same instance across multiple graphs. If a factory returns an **`AutoCloseable`** adapter, the composition root must also manage ownership and closing points. A graph sharing a resource must not allow one service to close the resource while another service still needs it.

In real applications, a `DataSource` or HTTP client can be shared if the implementation allows it; connections or transactions typically have shorter scopes. A **DI container** helps automate creation, sharing, and cleanup according to configuration, but it cannot determine business policies on scope and ownership unless you design them.

### 7.1. When Partial Initialization Fails

If the composition root has already created a client holding a socket before discovering that another registration is missing, the already-created resource must be cleaned up. Therefore, you should **validate values and check required registrations before opening expensive resources**, insofar as possible.

When multiple resources are genuinely opened during graph assembly, you must organize rollback/cleanup if a subsequent step throws an error. You can use `try-with-resources` during initialization and transfer ownership to the successfully built graph under a clear contract. The `CompositionConfigExample` uses adapters that do not need external resource closing, so it does not implement this cleanup block.

## 8. Which Layer Should Receive Configuration?

Not every configuration needs to be passed into `BookingService`. Classify by **the party that actually needs the value**:

| Value | Component That Should Receive It | Reason |
| --- | --- | --- |
| `notice.mode` | Composition root | Used only to select the adapter |
| `notice.prefix` | `BookingService` or formatter | Affects how business messages are built |
| `http.timeout` | HTTP adapter/client factory | Infrastructure connection detail |
| `db.poolSize` | DataSource/pool factory | Not a business service decision |
| `Clock` | Service that needs time | Injectable capability so tests are reproducible |
| Secret paths, sensitive tokens | Authorized adapter or factory | Do not expose widely in a settings object visible to every class |

In large projects, use small purpose-specific settings objects such as `HttpClientSettings`, `RetrySettings`, or `BillingRules` instead of injecting a `GlobalConfig` containing all environment variables into every service. A service should receive only the dependencies or values it genuinely needs.

### 8.1. Configuration Data and Secrets

`Properties`, environment variables, or a secret manager are **sources of values**, not proof that those values are safe to send to every logger. Avoid printing entire settings objects when they contain passwords, API keys, or tokens. Reading secrets should be restricted to the components that need them, with access and revocation managed per deployment environment.

`AppSettings` in the example holds only public mode and prefix values, so it can be used simply. When extending to real endpoints/tokens, avoid confusing **value format validation** with **verifying access permissions to the real service**.

## 9. Connection to DI Containers and Frameworks

In Spring or another DI container, these concepts typically appear as two configuration groups:

- **Value/configuration binding:** mapping properties into typed settings objects, declaring defaults, or performing validation.
- **Bean/service registration:** declaring implementations, factories, qualifiers, scopes, and lifecycles, after which the container injects instances into consumers.

For instance, a `notice.mode` property may determine which bean is registered or selected at startup. However, you must distinguish **reading a property**, **registration conditions**, **resolving a dependency**, and **instantiating by scope**. Exact mechanisms and failure modes depend on the container and configuration; do not assume that merely having a valid property guarantees the container has exactly one matching bean.

Learning plain Java first preserves the core questions when moving to a framework: where do values come from, who parses/validates them, which registrations are valid, who chooses the implementation, within what scope is an instance shared, and who closes resources?

## 10. Common Mistakes

**Reading configuration in every business class.** When `BookingService` calls `System.getenv("NOTICE_MODE")` itself, it mixes business logic with fetching configuration and selecting infrastructure. This becomes hard to test and produces environment-dependent behavior. Centralize selection decisions in the composition root.

**Passing raw strings throughout the graph.** Methods accepting `String mode` in multiple places must each interpret what `"memory"` means. Parsing once into an enum or typed settings object surfaces errors early.

**Treating valid configuration as valid wiring.** `notice.mode=memory` may parse into a valid enum while the registry has no factory for it. Check both values and registrations.

**Duplicate registrations that silently overwrite.** If a registry uses `put(key, factory)` without checking, a later registration can replace an earlier one. When keys must be unique, detect duplicates before running business logic.

**Confusing creation count with usage count.** A registered factory is not necessarily invoked; a factory may return a new instance or an existing one. Scope depends on invocation and factory policy, not merely on the `Supplier` type.

**Using dangerous defaults.** A system required to send real notifications that silently falls back to `memory` when configuration is missing can lose critical events. Defaults are appropriate only when business requirements allow them and they are explicitly documented.

**Changing raw values and expecting the graph to auto-update.** With snapshot settings, you must rebuild the graph or provide an explicit dynamic update mechanism. Do not assume mutable `Properties` updates propagate automatically.

**Ignoring lifecycle when swapping adapters.** Switching from an in-memory adapter to a network client may bring pools, connections, thread-safety requirements, and `close()`. Mode configuration alone does not guarantee safe cleanup.

## 11. Practical Workflow at the Composition Root

1. **List configuration values** and their sources. Document required values, defaults, formats, and override policies.
2. **Parse into typed settings and validate early.** Error messages should name the relevant key while avoiding printing secrets.
3. **List dependencies to assemble.** Identify the contracts consumers need, valid implementations, and selection keys/qualifiers.
4. **Register factories/instances explicitly.** Check for missing or duplicate registrations and selection conditions.
5. **Use settings to select components.** Keep selection in the composition root rather than inside business services.
6. **Decide scope and ownership.** Specify once-per-graph vs. per-call creation, who shares the instance, and when it is closed.
7. **Inject dependencies via constructors.** Consumers receive interfaces along with values matching their responsibilities.
8. **Test in plain Java.** Separate value errors, registration errors, correct wiring, snapshot changes, instance sharing, and error paths.
9. **Integration test.** Verify real adapters, environment configuration, pools, timeouts, and lifecycle when the application actually runs.

### Self-Check Exercise

A payment processing application receives these values:

```properties
payment.mode=card
payment.currency=VND
payment.timeoutSeconds=3
```

The application has `CardPaymentGateway` and `BankTransferGateway`, both implementing `PaymentGateway`. Answer for yourself:

1. Which value determines **implementation selection**, and which values are business or infrastructure data?
2. If `payment.mode=card` is valid but the composition root did not register a card gateway, which error category does that belong to?
3. If the card gateway has two factories under the same key `card`, how should it be handled to avoid arbitrary selection?
4. Should the entire `Properties` object be passed into `PaymentService` so the service reads timeout and mode itself, or should only the capabilities/values it needs be passed?
5. When switching mode from card to bank while the application is running, how do you ensure in-flight transactions retain a consistent adapter and lifecycle?

One approach is to parse the strings into a typed `PaymentSettings`; use the validated mode to select a single gateway registration at the composition root; and pass `PaymentGateway` via constructor to `PaymentService`. Timeout is configured on the appropriate client/gateway adapter; currency is passed as a business value if the service needs to process it. When changing mode at runtime, build a validated new graph and transition workflow traffic only when in-flight transactions are guaranteed to use resources that remain valid.

**Key takeaway:** **Value configuration** answers *which parameters and choices the environment requires*; **dependency registration** answers *which components can be created and supplied to consumers*. The composition root bridges both worlds: parsing and validating values, selecting a registration, creating instances according to scope, and injecting them into business classes. Clearly distinguishing these two concerns makes Dependency Injection easier to test, easier to adapt across environments, and safer when scaling to a DI container.

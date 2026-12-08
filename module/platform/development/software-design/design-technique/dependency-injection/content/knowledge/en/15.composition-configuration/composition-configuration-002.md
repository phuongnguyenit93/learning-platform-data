# Typed Configuration Objects and Validation

When learning **Dependency Injection (DI)**, we usually start with constructor injection: a business class receives its dependencies through its constructor, while the **composition root** creates and wires the objects together. In real-world applications, however, the composition root must also decide **which implementation to create and with what parameters**. Those parameters may come from environment variables, command-line arguments, configuration files, or a configuration management system. Passing these raw strings directly throughout the application makes error checking and understanding each value's meaning difficult.

A **typed configuration object** converts untrusted input data into a meaningful Java model: timeouts become `Duration`, endpoints become `URI`, operating modes become `enum`, and retry counts become bounded `int` values. Once validated, the assembly code can use those values to construct adapters without re-interpreting configuration strings in multiple places.

This lesson belongs to the **Composition Configuration** chapter in the **DEPENDENCY_INJECTION** module. We focus on **reading → type conversion → validation → composition** in plain Java, separating operational configuration from business logic, and then connecting this to scope, lifecycle, and the configuration mechanisms provided by a DI container.

## 1. Learning Outcomes

After this lesson, you will be able to:

- Explain why you should not pass `Map<String, String>`, `System.getenv()`, or scattered configuration strings into business classes.
- Design **typed, immutable configuration objects with enforced invariants** to represent startup requirements.
- Distinguish **syntax validation**, **type conversion**, **range validation**, and **cross-field validation**.
- Determine which values may have **explicit defaults**, which are required, and when to **fail fast**.
- Use validated configuration at the composition root to select and create dependencies via constructor injection.
- Avoid leaking secrets in error messages, logs, or configuration displays.
- Test parsers, validators, and wiring independently of any DI container, and understand what still requires integration testing.

## 2. Why Is Raw Configuration a Hard-to-Control Dependency?

Look at a business class reading the environment directly:

```java
// Anti-pattern illustration; RemoteNotifier is a hypothetical adapter.
final class RegistrationService {
    void register(String email) {
        String mode = System.getenv("NOTIFY_MODE");
        String endpoint = System.getenv("NOTIFY_ENDPOINT");
        int timeout = Integer.parseInt(System.getenv("NOTIFY_TIMEOUT_MS"));

        if ("remote".equals(mode)) {
            new RemoteNotifier(endpoint, timeout).send(email);
        }
        // Other registration rules...
    }
}
```

There are several independent problems here:

1. **Mixed responsibilities:** `RegistrationService` handles business logic, knows environment variable names, chooses the adapter, and converts the timeout string into a number.
2. **Errors appear late:** an invalid timeout value might only be discovered when the first user registers, rather than at application startup.
3. **Unclear units:** is `"2500"` 2,500 milliseconds, seconds, or something else? The `int` type does not say.
4. **Hard to distinguish missing from invalid:** `null` can cause a parse failure; a mistyped mode can cause the service to silently send nothing.
5. **Hard to test:** business tests must manipulate environment state or replace instantiation code instead of passing a simple test double.
6. **Scattered ownership:** if the adapter holds sockets or threads, creating it on every registration makes lifecycle and cleanup hard to manage.

Instead, separate responsibilities:

```text
Raw configuration source
    -> reader / parser / validator
    -> typed, valid configuration object
    -> composition root selects and creates adapter
    -> constructor injection into business service
    -> service uses only the contract
```

**Note:** a class reading `System.getenv()` is not automatically wrong. It makes sense at the **bootstrap/configuration boundary**. The problem is letting environment decisions **leak into the dependency consumer** and repeat on every business operation.

## 3. What Does Typed Configuration Solve?

A raw configuration typically looks like this:

```text
mode=remote
endpoint=https://notify.example.test/api
timeout-ms=2500
max-attempts=2
```

After parsing and validation, we want an object with clear meaning:

```java
// API sketch; complete classes are in the example in Section 7.
enum NotifyMode { CONSOLE, REMOTE }

final class RemoteSettings {
    final java.net.URI endpoint;
    final java.time.Duration timeout;
    final int maxAttempts;
    // Credentials are kept private and never printed to logs.
}
```

Comparison:

| Raw Configuration | Typed Configuration | Benefit |
| --- | --- | --- |
| `"remote"` | `NotifyMode.REMOTE` | Only declared modes exist; unknown values are easily caught |
| `"https://..."` | `URI endpoint` | Parsed once, scheme/host and security rules checked |
| `"2500"` | `Duration.ofMillis(2500)` | Units are explicitly represented |
| `"2"` | Bounded `int maxAttempts` | Invalid strings are not carried further |
| Missing token | Startup error with safe message | Does not build an incomplete remote adapter |

A data type is only valuable if its **constructor/factory enforces the necessary invariants**. Naming a class `ValidatedConfig` while allowing it to be constructed with an insecure HTTP endpoint, a negative timeout, or a nonsensical field combination does not solve the problem.

### 3.1. Immutability and Validity Are Two Different Properties

- **Immutable:** configuration state cannot be changed after creation. `private final` fields and no setters are one way to achieve this for immutable values.
- **Valid:** state satisfies all conditions required by the application. A `final` object can still hold `timeout = -1` if unchecked.

Both properties should go together so the composition root can trust that a validated object **does not change meaning between validation and assembly**.

However, `final` locks only the **reference**; it does not turn a mutable `Map` or `List` into an immutable one. If configuration contains collections, consider making defensive copies with `List.copyOf(...)`/`Map.copyOf(...)` and never returning internal mutable collections.

### 3.2. Do Not Turn Every String into Its Own Type

It is not necessary to create a new class for every single parameter. `Duration`, `URI`, `enum`, and standard numeric types already convey rich meaning. A dedicated value object should only be added when it protects an important concept or invariant, such as `PositivePort`, `RetryPolicySettings`, or `RemoteEndpoint`.

The goal is to **reduce invalid configuration states**, not to multiply classes or annotations at all costs.

## 4. Four Layers of Configuration Validation

Separate validation steps so error messages pinpoint the right root cause:

| Layer | Examples | What Should Happen if Invalid? |
| --- | --- | --- |
| **Syntax/format** | Flags must be `--key=value`, no duplicate keys, no unknown keys | Report invalid configuration; do not silently ignore |
| **Type conversion** | `"2500"` → `int` → `Duration`; URL string → `URI` | Report parse error with field name; do not use corrupted value |
| **Value range** | Timeout must be > 0 and within threshold; attempt count within allowed range | Report constraint error instead of relying on external libraries to fail arbitrarily |
| **Cross-field conditions** | Remote mode requires HTTPS endpoint and token; console mode rejects remote settings | Reject nonsensical or dangerous combinations |

We can visualize this as:

```mermaid
flowchart TD
    Raw["Raw source: args / env / file"]
    Syntax{"Valid syntax?"}
    Convert{"Convertible to types?"}
    Range{"Values within bounds?"}
    Cross{"Fields compatible?"}
    Typed["Immutable, valid AppConfig"]
    Compose["Composition root wires graph"]
    Err["Fail fast with safe config error"]

    Raw --> Syntax
    Syntax -->|"No"| Err
    Syntax -->|"Yes"| Convert
    Convert -->|"No"| Err
    Convert -->|"Yes"| Range
    Range -->|"No"| Err
    Range -->|"Yes"| Cross
    Cross -->|"No"| Err
    Cross -->|"Yes"| Typed
    Typed --> Compose
```

This is a **logical chain of responsibility**. In code, conditions can live inside a parser and value object constructors/factories, as long as they are easy to follow and every path creating the object is guarded.

### 4.1. Avoid Duplicate or Missing Checks

A common division of responsibility:

- **Parser/loader** is responsible for understanding the input format, supported keys, reporting parse errors, and converting to Java types.
- **Typed config/value object** is responsible for preserving its **intrinsic invariants**: positive timeout, policy-compliant URL, attempts within range.
- **Composite config** is responsible for **cross-field conditions**: remote mode must have remote settings; console mode must not carry remote options.
- **Composition root** uses validated values to select adapters and wire the object graph. It does not need to re-parse strings or "silently" fix configuration data.

Some rules must be checked further when the adapter starts operating, such as whether the endpoint is actually reachable, credentials are accepted, or TLS certificates are valid. That is a **connectivity/readiness check** at the operational boundary, not `URI` syntax validity. Do not equate "configuration valid" with "remote service healthy."

## 5. Default Values Must Have Clear Scope

Allowing sensible defaults when parameters are omitted **is a design decision**, not a cure-all for errors.

| Case | Intentional Handling |
| --- | --- |
| Mode omitted in a learning tool | Use `CONSOLE` if documented as the default |
| `--mode=remtoe` specified (typo) | Report error; do not fall back to console |
| Remote mode without endpoint | Report error; do not guess a URL |
| Remote mode without required credential | Report error; do not create a "pretend success" adapter |
| Console mode with `--endpoint` | Report conflicting or leftover configuration error |
| Valid timeout exceeding allowed limit | Report range error |
| Timeout omitted in remote mode | May use documented default, e.g., 2 seconds |

Do not use patterns like `catch (Exception) { return defaultConfig(); }`. They turn configuration errors into an execution mode the operator never asked for.

Some options **have no safe default**: production database names, payment credentials, tenant IDs, or durable storage targets. Their absence must be caught early. A default suitable for local/dev is not necessarily permissible in production.

## 6. Protecting Secrets at the Configuration Boundary

Credentials, tokens, and secrets are often supplied via environment variables or a secret manager. Regardless of source, they are **sensitive data**. Typed config does not create security on its own; how it is used determines the risk:

- Do not log all of `System.getenv()`, and do not log a config object via an auto-generated `toString()` if it contains secrets.
- Do not include tokens in exception messages, URL query strings, or real CLI command examples: command lines can appear in shell history and process listings.
- Separate **displayable config key names** from **secret values**; e.g., an error `"APP_NOTIFY_TOKEN is required"` does not reveal the token.
- Pass secrets only to the adapter that **actually needs** them; do not inject an `AppConfig` containing every secret into every service.
- In real deployments, account for token expiration, rotation, access permissions, TLS, and environment secret-management policies.

In Java, `String` is immutable, and secret contents may remain in memory until reclaimed by the JVM. Switching to `char[]` does not automatically solve this if downstream libraries still require `String`. Rely on your threat model and appropriate secret manager APIs rather than treating a data type alone as sufficient protection.

## 7. Plain Java Example: Parse, Validate, and Assemble

We will build a demo application that sends welcome notifications upon registration. There are two ways to provide `WelcomeNotifier`:

- **CONSOLE:** prints a message to the console. This is an **allowed default for this lesson**, not a production default.
- **REMOTE:** requires an HTTPS endpoint, timeout, retry count, and token. In this demo, the remote adapter **only simulates sending**; it does not open network connections or actually authenticate with the token.

`RegistrationService` knows only the `WelcomeNotifier` contract. All configuration reading and validation live in `ConfigLoader` and typed objects; implementation selection lives in `compose(...)`.

### 7.1. Complete `Main.java` Program

This example uses **JDK 11 or higher** and can be saved as **a single `Main.java` file**:

```java
import java.net.URI;
import java.time.Duration;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public class Main {
    enum NotifyMode {
        CONSOLE, REMOTE
    }

    // Value object for remote adapter configuration.
    static final class RemoteSettings {
        final URI endpoint;
        final Duration timeout;
        final int maxAttempts;
        private final String apiToken;

        RemoteSettings(
                URI endpoint,
                Duration timeout,
                int maxAttempts,
                String apiToken) {
            Objects.requireNonNull(endpoint, "endpoint");
            Objects.requireNonNull(timeout, "timeout");

            // Accept only HTTPS URLs with a host, without credentials or query.
            if (!"https".equalsIgnoreCase(endpoint.getScheme())
                    || endpoint.getHost() == null
                    || endpoint.getUserInfo() != null
                    || endpoint.getRawQuery() != null
                    || endpoint.getFragment() != null) {
                throw new IllegalArgumentException(
                        "endpoint must be a valid HTTPS URL without "
                        + "credentials, query or fragment");
            }
            if (timeout.isNegative()
                    || timeout.isZero()
                    || timeout.compareTo(Duration.ofSeconds(30)) > 0) {
                throw new IllegalArgumentException(
                        "timeout-ms must be between 1 and 30000");
            }
            if (maxAttempts < 1 || maxAttempts > 5) {
                throw new IllegalArgumentException(
                        "max-attempts must be between 1 and 5");
            }
            if (apiToken == null || apiToken.isBlank()) {
                throw new IllegalArgumentException(
                        "APP_NOTIFY_TOKEN is required for remote mode");
            }

            this.endpoint = endpoint;
            this.timeout = timeout;
            this.maxAttempts = maxAttempts;
            this.apiToken = apiToken;
        }

        // Do not generate toString() printing fields containing secrets.
    }

    // Composite configuration: remote settings exist only in REMOTE mode.
    static final class AppConfig {
        final NotifyMode mode;
        final RemoteSettings remote;

        private AppConfig(NotifyMode mode, RemoteSettings remote) {
            this.mode = Objects.requireNonNull(mode, "mode");
            if ((mode == NotifyMode.REMOTE) != (remote != null)) {
                throw new IllegalArgumentException(
                        "mode and remote settings are inconsistent");
            }
            this.remote = remote;
        }

        static AppConfig console() {
            return new AppConfig(NotifyMode.CONSOLE, null);
        }

        static AppConfig remote(RemoteSettings settings) {
            return new AppConfig(
                    NotifyMode.REMOTE,
                    Objects.requireNonNull(settings, "settings"));
        }
    }

    // Boundary converting raw configuration into typed objects.
    static final class ConfigLoader {
        private static final Set<String> ALLOWED_KEYS = Set.of(
                "mode", "endpoint", "timeout-ms", "max-attempts");

        static AppConfig load(
                String[] args, Map<String, String> environment) {
            Objects.requireNonNull(args, "args");
            Objects.requireNonNull(environment, "environment");

            Map<String, String> options = new LinkedHashMap<>();
            for (String arg : args) {
                if (arg == null || !arg.startsWith("--")) {
                    throw new IllegalArgumentException(
                            "Expected --key=value argument");
                }
                int separator = arg.indexOf('=');
                if (separator <= 2 || separator == arg.length() - 1) {
                    throw new IllegalArgumentException(
                            "Expected non-empty --key=value argument");
                }
                String key = arg.substring(2, separator);
                String value = arg.substring(separator + 1);
                if (!ALLOWED_KEYS.contains(key)) {
                    throw new IllegalArgumentException(
                            "Unknown configuration key: " + key);
                }
                if (options.putIfAbsent(key, value) != null) {
                    throw new IllegalArgumentException(
                            "Duplicate configuration key: " + key);
                }
            }

            String mode = options.getOrDefault("mode", "console");
            if ("console".equals(mode)) {
                // Do not silently ignore remote options.
                if (options.containsKey("endpoint")
                        || options.containsKey("timeout-ms")
                        || options.containsKey("max-attempts")) {
                    throw new IllegalArgumentException(
                            "remote options are not allowed in console mode");
                }
                return AppConfig.console();
            }
            if (!"remote".equals(mode)) {
                throw new IllegalArgumentException(
                        "Unknown notify mode: " + mode);
            }

            String rawEndpoint = options.get("endpoint");
            if (rawEndpoint == null) {
                throw new IllegalArgumentException(
                        "endpoint is required in remote mode");
            }

            URI endpoint;
            try {
                endpoint = URI.create(rawEndpoint);
            } catch (IllegalArgumentException invalidUri) {
                // Do not include the verbatim URL in the message.
                throw new IllegalArgumentException(
                        "endpoint must be a valid HTTPS URL");
            }

            int timeoutMillis = parseInteger(
                    "timeout-ms", options.getOrDefault("timeout-ms", "2000"));
            int maxAttempts = parseInteger(
                    "max-attempts", options.getOrDefault("max-attempts", "1"));
            String token = environment.get("APP_NOTIFY_TOKEN");

            RemoteSettings remote = new RemoteSettings(
                    endpoint,
                    Duration.ofMillis(timeoutMillis),
                    maxAttempts,
                    token);
            return AppConfig.remote(remote);
        }

        private static int parseInteger(String key, String value) {
            try {
                return Integer.parseInt(value);
            } catch (NumberFormatException invalidNumber) {
                throw new IllegalArgumentException(
                        key + " must be an integer");
            }
        }
    }

    // Contract used by the business class.
    interface WelcomeNotifier {
        void sendWelcome(String email);
    }

    static final class ConsoleWelcomeNotifier implements WelcomeNotifier {
        @Override
        public void sendWelcome(String email) {
            System.out.println("Console welcome for " + email);
        }
    }

    // Simulated adapter; DOES NOT connect to network or send real notifications.
    static final class SimulatedRemoteWelcomeNotifier
            implements WelcomeNotifier {
        private final RemoteSettings settings;

        SimulatedRemoteWelcomeNotifier(RemoteSettings settings) {
            this.settings = Objects.requireNonNull(settings, "settings");
        }

        @Override
        public void sendWelcome(String email) {
            // Only simulates using config, without printing the token.
            System.out.println(
                    "Simulated remote welcome via "
                    + settings.endpoint.getHost());
        }
    }

    // Business service: does not read args/env, does not choose implementation.
    static final class RegistrationService {
        private final WelcomeNotifier notifier;

        RegistrationService(WelcomeNotifier notifier) {
            this.notifier = Objects.requireNonNull(notifier, "notifier");
        }

        void register(String email) {
            Objects.requireNonNull(email, "email");
            if (email.isBlank()) {
                throw new IllegalArgumentException("email is blank");
            }
            notifier.sendWelcome(email);
        }
    }

    static final class Application {
        final RegistrationService registrations;

        Application(RegistrationService registrations) {
            this.registrations =
                    Objects.requireNonNull(registrations, "registrations");
        }
    }

    // Composition root: selects and injects adapter from validated config.
    static Application compose(AppConfig config) {
        Objects.requireNonNull(config, "config");
        WelcomeNotifier notifier;

        switch (config.mode) {
            case CONSOLE:
                notifier = new ConsoleWelcomeNotifier();
                break;
            case REMOTE:
                notifier = new SimulatedRemoteWelcomeNotifier(config.remote);
                break;
            default:
                throw new IllegalArgumentException(
                        "notify mode has no registered adapter");
        }
        return new Application(new RegistrationService(notifier));
    }

    // Plain Java checks, no network required.
    static void runChecks() {
        AppConfig defaultConfig =
                ConfigLoader.load(new String[0], Map.of());
        if (defaultConfig.mode != NotifyMode.CONSOLE
                || defaultConfig.remote != null) {
            throw new AssertionError("wrong default configuration");
        }

        String[] validRemote = {
                "--mode=remote",
                "--endpoint=https://notify.example.test/api",
                "--timeout-ms=2500",
                "--max-attempts=2"
        };
        AppConfig remote = ConfigLoader.load(
                validRemote, Map.of("APP_NOTIFY_TOKEN", "test-only-token"));
        if (remote.mode != NotifyMode.REMOTE
                || remote.remote.timeout.toMillis() != 2500
                || remote.remote.maxAttempts != 2) {
            throw new AssertionError("incorrect typed remote config");
        }

        assertRejected(new String[]{"--mode=remtoe"}, Map.of());
        assertRejected(new String[]{"--mode=console",
                "--endpoint=https://example.test"}, Map.of());
        assertRejected(new String[]{"--mode=console",
                "--mode=remote"}, Map.of());
        assertRejected(new String[]{"--mode=remote",
                "--endpoint=http://notify.example.test"},
                Map.of("APP_NOTIFY_TOKEN", "test-only-token"));
        assertRejected(new String[]{"--mode=remote",
                "--endpoint=https://notify.example.test/api"}, Map.of());

        final int[] calls = {0};
        WelcomeNotifier fake = email -> calls[0]++;
        new RegistrationService(fake).register("test@example.test");
        if (calls[0] != 1) {
            throw new AssertionError("business service did not use notifier");
        }
    }

    static void assertRejected(
            String[] args, Map<String, String> environment) {
        boolean rejected = false;
        try {
            ConfigLoader.load(args, environment);
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }
        if (!rejected) {
            throw new AssertionError("invalid configuration was accepted");
        }
    }

    public static void main(String[] args) {
        AppConfig config = ConfigLoader.load(args, System.getenv());
        Application app = compose(config);
        System.out.println("Selected mode: " + config.mode);
        app.registrations.register("learner@example.test");

        runChecks();
        System.out.println("Plain Java checks: PASS");
    }
}
```

Run with **JDK 11 or higher**:

```bash
javac -encoding UTF-8 Main.java
java Main
```

Expected output when no options are passed:

```text
Selected mode: CONSOLE
Console welcome for learner@example.test
Plain Java checks: PASS
```

In remote mode, provide the `APP_NOTIFY_TOKEN` environment variable using secret management suitable for your OS/environment, then run:

```bash
java Main --mode=remote --endpoint=https://notify.example.test/api --timeout-ms=2500 --max-attempts=2
```

Output of the **simulated** adapter when the token is provided:

```text
Selected mode: REMOTE
Simulated remote welcome via notify.example.test
Plain Java checks: PASS
```

There is no need—and you **should not**—put a real token directly on the command line. If `APP_NOTIFY_TOKEN` is missing, the program reports a configuration error; it **does not** simulate success by silently switching to console. The remote example proves only **configuration and wiring**; it does not send HTTPS requests or authenticate a real token.

### 7.2. Observing the Separated Boundaries

1. **Raw sources:** `main` passes `args` and `System.getenv()` to `ConfigLoader`. The loader can accept `Map.of(...)` from tests, avoiding modifying the machine's environment variables.
2. **Type conversion:** mode is dispatched into an enum value, endpoint into `URI`, timeout into `Duration`, and retry count into `int`.
3. **Invariant validation:** `RemoteSettings` bounds timeout to 1–30,000 ms, max attempts to 1–5, requires a valid HTTPS endpoint, and requires a non-blank token.
4. **Cross-field validation:** `AppConfig` permits remote settings only in `REMOTE` mode; the loader rejects remote-only options in `CONSOLE` mode.
5. **Wiring:** `compose(...)` only selects `WelcomeNotifier`; `RegistrationService` receives the interface via constructor without knowing configuration details.
6. **Testing:** `runChecks()` tests a valid case, multiple configuration errors, and uses a fake notifier to prove the service does not depend on a container or adapter.

Dependency diagram:

```mermaid
flowchart TD
    Sources["CLI / Environment"]
    Loader["ConfigLoader"]
    Typed["AppConfig / RemoteSettings"]
    Root["Composition root: compose()"]
    Console["ConsoleWelcomeNotifier"]
    Remote["SimulatedRemoteWelcomeNotifier"]
    Contract["WelcomeNotifier"]
    Service["RegistrationService"]

    Sources --> Loader
    Loader -->|"parse & validate"| Typed
    Typed --> Root
    Root -->|"selects one"| Console
    Root -->|"selects one"| Remote
    Console -.->|"implements"| Contract
    Remote -.->|"implements"| Contract
    Root -->|"inject"| Service
    Service -->|"source-code dependency"| Contract
```

In this example, `AppConfig` and `RemoteSettings` are nested classes so the code is self-contained. In a real project, they can be separated into configuration and bootstrap packages. **Do not inject the entire `AppConfig` into `RegistrationService`** just to let it select its own adapter; that pulls environment information back into the business layer.

## 8. Validate at the Right Time, Avoiding Side Effects During Parsing

A good configuration boundary can be **parsed and validated without opening external resources**:

```text
1. Read configuration from sources
2. Parse and validate configuration objects
3. Select and create dependencies
4. Assemble the object graph
5. If needed, start connections/listeners and check readiness
6. Run business logic
7. Shutdown and close resources according to ownership
```

If a loader connects to a database, registers a message consumer, or makes a network call just to check if a URL is properly formatted, we have mixed **configuration validation** with **triggering operational side effects**. When a later step fails, prematurely opened resources must be cleaned up and failures become harder to classify.

**Distinguish three levels of "correct":**

- **Structurally valid configuration:** URL parses, mode exists, timeout and attempts are in range.
- **Composable graph:** the selected adapter has all required dependencies without missing config or bindings.
- **Real service ready:** connections, authentication, permissions, DNS/TLS, databases, and operational resources are working.

The third level may only be checked at startup or under a health/readiness policy. A valid HTTPS URI **does not guarantee** that the host is reachable. Neither does a DI container provide such a guarantee on its own.

## 9. Cross-Field Validation and Conflicting Configurations

Many dangerous bugs are not field-level parse errors, but **invalid combinations**:

| Combination | Why It Is Wrong | How to Catch It |
| --- | --- | --- |
| `mode=remote` without endpoint | Adapter does not know where to connect | Require endpoint in remote mode |
| `mode=remote` with HTTP URL | Violates HTTPS policy requirement | Check scheme/host in typed config |
| `mode=remote` with blank token | Missing required authentication | Reject creating `RemoteSettings` |
| `mode=console` with endpoint | Sign of stale config/typo or wrong mode | Reject options meaningless in that mode |
| Zero or negative timeout | Leads to unexpected timeout behavior | Bound `Duration` |
| Excessively high max attempts | Can cause load or uncontrolled retry loops | Enforce upper bound |
| Duplicate keys in config | Unclear which value wins | Reject duplicates instead of depending on order |
| Unknown key | Likely a typo in deployment pipelines | Fail instead of silently ignoring |

Some systems need **unset option** to be distinct from **intentionally set empty value**. Distinguish them in the parser; do not apply defaults blindly to both. If configuration has multiple sources such as file + env + command line, define an explicit **precedence order** and test it; in this example, the command line provides mode/endpoint/timeout while the token is read only from env, so the same key does not compete across three sources.

### 9.1. Checking Precedence When Multiple Sources Exist

An application might choose an order such as:

```text
CLI (highest) > environment > config file > default (lowest)
```

This is **only an example of a precedence policy**, not a mandatory Java or DI container rule. If multiple sources are supported, document clearly:

- Which keys are allowed to be overridden from which sources?
- Are secrets allowed via CLI or stored in repository files?
- When a higher-precedence source has an empty value, does it "clear" the previous value or cause an error?
- Should the **final merged configuration** be validated after merging?

Only after precedence is resolved should you parse and create typed config. If each class reads the environment in its own way, the same application can end up with conflicting override policies.

## 10. Typed Configuration Objects Do Not Replace Business Contracts

Distinguish:

```java
// Operational configuration used by the root to create the adapter.
RemoteSettings remoteSettings = ...;
WelcomeNotifier notifier =
        new SimulatedRemoteWelcomeNotifier(remoteSettings);

// Service receives only the capability it needs.
RegistrationService service = new RegistrationService(notifier);
```

If `RegistrationService` receives `RemoteSettings` and chooses console/remote itself, it starts depending on configuration and implementations. Having typed configuration **does not automatically guarantee the Dependency Inversion Principle (DIP)**. Both proper **dependency direction** and an appropriate **decision boundary** are needed.

A rule like "VIP customers receive priority email" is a **business policy based on customer data**, not just a startup adapter selection flag. The composition root can create a `NotificationPolicy` and inject it into the service; that policy object determines per-user behavior. Do not move every business `if` condition into the configuration parser just because you learned DI.

Similarly, `RemoteSettings` validation (HTTPS, timeout, max attempts) is **different** from user validation (valid email address, sending permission, registration status) or domain data validation. Each kind of validation belongs near the component that owns those rules.

## 11. Configuration, Scope, and Component Lifecycle

Typed config is usually immutable data shareable across the application. However, **adapters created from config** can have different lifecycles:

- `Duration`, `URI`, `enum`, and immutable value objects can generally be shared without needing `close()`.
- An HTTP client designed for reuse can be created at the composition root and shared if its API permits.
- A session, request context, or transaction should not become a singleton merely because it is configured from a shared object.
- An `AutoCloseable` resource needs a clear owner; the root or factory must specify who closes it and when.
- If an adapter opens sockets, binds ports, or registers listeners, consider separating **construction vs. activation/start** instead of implicitly activating inside the constructor.

When using a DI container, configuration annotations can assist with binding, conversion, validation, and lifecycle. Still, outcomes depend on **framework rules and actual configuration**: there is no guarantee that every bean gets the right scope, no secret leaks into logs, or every component is ready solely because it was injected successfully.

### 11.1. If Configuration Changes While the Application Is Running

An immutable configuration object does not mean the system **cannot** update configuration. It means each instance represents **one consistent snapshot**.

A safer update strategy than mutating individual fields:

1. Read new configuration from a trusted source.
2. Parse, validate, and build a new typed config snapshot.
3. If needed, create and verify the new adapter/graph before switching.
4. Switch to the new version under a controlled mechanism.
5. Wait for/cancel old work per policy, then close old resources.

Depending on the application, changes may require a restart rather than hot reload. Do not assume that just because a new `AppConfig` is valid, in-flight requests can swap dependencies safely on the fly. This is a **lifecycle and consistency** problem, not just a parsing problem.

## 12. Configuration Test Matrix

Testing typed config should cover both **valid and invalid paths**, not just verifying that the program starts with defaults:

| Check | Input | Expected Result |
| --- | --- | --- |
| Explicit default | No args | `AppConfig.console()` |
| Valid remote | Remote mode, HTTPS endpoint, token, timeout 2500 ms, attempts 2 | `AppConfig.remote(...)` |
| Mistyped mode | `--mode=remtoe` | Error reported, does not fall back to console default |
| Unknown key | `--timout-ms=1000` | Unknown key error |
| Duplicate key | `--mode=console --mode=remote` | Duplicate key error |
| Empty value | `--mode=` | Syntax error |
| Invalid number | `--timeout-ms=abc` in remote mode | Integer parse error |
| Out-of-range timeout | `--timeout-ms=0` or `31000` | Range limit error |
| Out-of-range attempts | `--max-attempts=6` | Range limit error |
| HTTP endpoint | `http://...` | HTTPS required error |
| Endpoint with user info/query | URL containing disallowed info | Rejected, raw URL omitted from error |
| Remote missing token | No `APP_NOTIFY_TOKEN` | Reports missing key name, does not log value |
| Console with remote option | `--mode=console --endpoint=...` | Conflicting configuration rejected |
| Service test | Fake notifier via constructor | No config parsing or container startup needed |

**Two test layers should remain separate:** parser/value object tests verify **validity and type conversion**; composition root tests verify **which adapter is selected and which dependencies are injected**. When using real adapters, add integration tests for endpoints, permissions, timeouts, retries, and resource cleanup. The demo example does not perform network calls and therefore cannot verify those conditions.

### 12.1. Testing Without Depending on Machine Environment State

In the example, `ConfigLoader.load(args, environment)` accepts a `Map<String, String>`, allowing you to write:

```java
// Uses the nested classes from Main.java in Section 7.
Main.AppConfig config = Main.ConfigLoader.load(
        new String[] {
                "--mode=remote",
                "--endpoint=https://notify.example.test/api"
        },
        java.util.Map.of("APP_NOTIFY_TOKEN", "test-only-token"));

if (config.mode != Main.NotifyMode.REMOTE) {
    throw new AssertionError("expected remote config");
}
```

This is **dependency injection at the configuration boundary** in a broad sense: the loader receives the data source it needs instead of reading the process environment everywhere. A unit test can control inputs, check error paths, and stay independent of environment variables set on a developer's machine.

Do not confuse this with passing a configuration map to every business class: only the **loader and bootstrap** need to understand environment variable names. After conversion, components use data within their respective scopes of responsibility.

## 13. Common Anti-Patterns

| Symptom | Why It Is Risky | Improvement |
| --- | --- | --- |
| Every service calls `System.getenv()` | Scattered config dependencies, hard to test | Read at bootstrap, convert into typed config |
| Passing `Map<String,String>` to every constructor | Every component must know key names, repeated parsing | Inject only the needed contract or value object |
| Using `int timeout` without clear units | Confusion between ms/seconds | Use `Duration` or parameter names with explicit units |
| Keeping `String mode` after parsing | Allows unknown values, scattered conditionals | Convert to `enum` and reject unknown modes |
| Catching all errors and taking defaults | Masks config errors, risks wrong operating mode | Default only when permitted option is omitted; fail fast on invalid input |
| Putting secrets in config `toString()` | Leaks tokens via logs/debug/errors | Never output sensitive values; restrict who receives secrets |
| Validating only individual fields | Misses remote mode lacking endpoint/token | Enforce cross-field constraints |
| Using config files to store per-user business rules | Domain responsibility misplaced | Extract policy/selector injected into service |
| Config constructor opens network immediately | Blurs parsing, wiring, and readiness | Parse first, activate/connect via explicit lifecycle |
| Hot reloading by mutating individual fields | Graph may observe half-old/half-new config | Use typed config snapshots and controlled transitions |
| Creating new adapters without closing old ones | Leaks connections/threads or listeners | Define graph ownership and shutdown |

## 14. Workflow for Implementing Typed Configuration

When moving a Java system from raw configuration to clear typed configuration:

1. **List variables actually needed at bootstrap.** Record name, desired type, unit, required/optional, and current usage sites.
2. **Group by adapter or module responsibility.** For example, `RemoteSettings` holds only remote notifier parameters; do not dump everything into one giant bag.
3. **Define allowed defaults.** Distinguish omitted options from invalid ones; prohibit defaults that cause data loss or bypass required policies.
4. **Design immutable value objects.** Use `Duration`, `URI`, `enum`, and range checks; avoid public setters that mutate state after validation.
5. **Design a loader at the boundary.** Support required sources, check unknown/duplicate keys, resolve precedence, and convert types with clear errors.
6. **Enforce cross-field conditions.** Mode, endpoint, token, timeout, security settings, and adapter selection capability must be compatible.
7. **Audit for secret leaks.** Errors/logs must not contain credentials; pass secrets only to components that genuinely need them.
8. **Assemble the graph via constructor injection.** Root selects implementations from typed config; business services receive only contracts.
9. **Distinguish validity from readiness.** Connectivity, authentication, DNS/TLS, and permissions are checked at the appropriate lifecycle/adapter stage.
10. **Test both error paths and lifecycle.** Parser, validation, wiring, scope, resource shutdown, and production configuration when using a container.

This checklist does not require building a custom configuration framework. For large applications, you can use libraries/frameworks with binding and validation support; the principles of typed config, security, and responsibility boundaries remain the same.

## 15. Self-Check

**Scenario A.** `EmailService` receives a `Map<String,String>` and on each send looks up `smtp.host` and `smtp.timeout`, parses them, and creates an SMTP client. Should the map be considered a good typed configuration object?

**Hint:** No. The map still holds raw strings, and the service has to know key names/units and instantiate its own adapter. Parse at bootstrap into typed SMTP configuration, build the SMTP adapter, and inject the email-sending contract into the service.

**Scenario B.** A config file specifies `timeout-ms=-5`. The loader parses `-5` and creates `Duration.ofMillis(-5)` without throwing an error. Is the configuration valid yet?

**Hint:** Not yet. Successful parsing does not mean value bounds are satisfied. You must verify that `Duration` is positive and within the allowed range.

**Scenario C.** The system allows defaulting `mode=console` when no option is provided. An operator types `--mode=remtoe`, and the loader falls back to console. Why is this dangerous?

**Hint:** This is a **specified but invalid** value, different from being omitted. Silent fallback can drop notification tasks or hide deployment mistakes. You should fail fast.

**Scenario D.** A `RemoteSettings` class has `private final String apiToken`, but `toString()` prints all fields on error. Is this safe?

**Hint:** No. `private` and `final` do not prevent code inside the class from printing the secret. Avoid outputting tokens in logs, exceptions, and diagnostics.

**Scenario E.** The root validated an HTTPS `URI`, yet when `start()` runs, the adapter cannot connect to the host. Did the validator do something wrong?

**Hint:** Not necessarily. The validator checks syntax and configuration policy; actual reachability is a runtime/readiness issue. Startup failure and cleanup should be handled separately.

**Scenario F.** `RegistrationService` receives only `WelcomeNotifier`; the root reads typed config and selects console/remote. Is this manual DI even without annotations?

**Hint:** Yes. Dependencies are provided from outside via constructor, and implementation selection resides in the composition root. Containers and annotations are not prerequisites for DI.

**Scenario G.** An application hot-reloads configuration by sequentially updating `timeout` and `endpoint` on the same mutable object while requests are using it. What is the risk?

**Hint:** Requests can observe a partially updated configuration, mixing old and new parameters. Use immutable typed config snapshots and switch graphs/adapters under a consistent policy.

## 16. Key Takeaways

- **Typed configuration** converts raw data into Java value objects with clear meaning and checked invariants.
- **Parseable does not guarantee valid**: check syntax, type conversion, value ranges, and cross-field conditions.
- **Defaults differ from error fallbacks**. Omitting an optional parameter allowed to default differs from specifying an invalid value; the latter should fail fast.
- **The composition root reads configuration and selects adapters; business classes receive only the contracts they use via constructors.**
- **Immutability alone does not protect secrets.** Keep secrets out of logs, exceptions, command lines, and components that do not need them.
- **Valid configuration does not guarantee a ready service.** Connectivity, startup, scope, ownership, and cleanup must be designed separately.
- **Plain Java is enough to practice this design**, before using a DI container to automate binding, conversion, validation, and lifecycle.

Whenever adding a new configuration parameter, ask: **"Which adapter owns it, what are its type and unit, which values are valid, which combinations are nonsensical, and who actually needs to know it?"** Answering these questions clearly makes the composition root more reliable without coupling business classes to environment details.

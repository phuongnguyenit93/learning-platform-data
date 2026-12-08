# Default Values, Configuration Source Precedence, and Traceability

A program can apply **Dependency Injection (DI)** cleanly in code—services accept interfaces via constructors, and the composition root creates and wires adapters—yet still misbehave if **composition configuration** lacks rules. For instance, the same application might have a timeout value in a configuration file, an environment variable, and a command-line argument: which value is used to construct the HTTP client? In production, how do you tell which adapter the payment gateway is using, who overrode the configuration, and why?

**Composition configuration** is the set of decisions and values used **at the startup boundary** to select implementations, construct dependencies, apply scopes/lifecycles, and build the object graph. This lesson focuses on three essential factors:

1. **Defaults:** the application can operate with safe, intentional choices when external configuration is absent.
2. **Configuration source precedence:** when multiple sources declare the same key, there must be a clear rule deciding the effective value.
3. **Provenance/traceability:** you must know which source produced the effective value and which sources it overrode, while **not leaking secrets**.

Within the **Dependency Injection and Inversion of Control (IoC)** module, these decisions belong to the **composition root** or a configuration component used by bootstrap. Business services should receive **configured dependencies** or a necessary **typed config** through constructors; they should not reach out for `System.getenv()`, config files, or CLI arguments in scattered places.

After this lesson, you will be able to:

- Establish an explicit, verifiable precedence order for configuration sources.
- Distinguish configuration that is **missing**, **blank**, **invalid**, or **validly overridden**.
- Design defaults that do not inadvertently run the application with an inappropriate adapter or secret.
- Convert string configuration into immutable Java types, validated before creating the object graph.
- Record the **winning source**, contributor source history, and safe diagnostic information.
- Practice resolution in plain Java 17, constructor injection, and precedence testing.
- Understand the limits of a DI container: it can assist with binding and property resolution, yet still requires an application-defined configuration policy.

## 1. Why Is Configuration Part of the Composition Root?

Look at two ways to build a payment service:

~~~java
// Approach 1: adapter selection logic leaks into business code.
final class CheckoutService {
    private final PaymentGateway gateway;

    CheckoutService() {
        String mode = System.getenv("PAYMENT_MODE");
        this.gateway = "sandbox".equals(mode)
                ? new SandboxPaymentGateway(/* config */)
                : new DemoPaymentGateway();
    }
}
~~~

In this approach, the service knows the environment variable name, knows two concrete implementations, and **selects/provides its own dependency**. Changing config in tests may require changing the process environment; adding another config source tends to scatter logic further.

~~~java
// Approach 2: business logic receives only the contract.
final class CheckoutService {
    private final PaymentGateway gateway;

    CheckoutService(PaymentGateway gateway) {
        this.gateway = java.util.Objects.requireNonNull(gateway);
    }
}
~~~

In the second approach, the composition root makes the decision:

~~~java
// Illustrative code: config was already resolved and validated beforehand.
PaymentGateway gateway = switch (config.mode()) {
    case DEMO -> new DemoPaymentGateway();
    case SANDBOX -> new SandboxPaymentGateway(config.timeoutMs());
};

CheckoutService checkout = new CheckoutService(gateway);
~~~

**Configuration does not disappear**; it moves to the right place responsible for creating and wiring dependencies. This marks the boundary between:

- **Business policy:** what should checkout do with a `PaymentGateway`?
- **Composition policy:** which `PaymentGateway` is used in the current environment, with what timeout and resources?
- **Operational policy:** where does configuration come from, which source takes precedence, and how is it validated and traced?

DI passes dependencies into the service; the **Dependency Inversion Principle (DIP)** makes the service depend on an abstraction rather than a concrete adapter. A DI container can automate supplying dependencies, but it does not decide source precedence or key semantics for your application.

## 2. Common Configuration Sources and an Explicit Precedence Policy

A Java system can receive configuration from multiple sources: in-code defaults, `.properties` or YAML files, environment variables, system properties, CLI arguments, secret stores, or centralized config services.

There is no **single precedence order that applies universally to every framework and application**. This lesson intentionally chooses the following illustrative policy, **from lowest to highest priority**:

| Priority Level | Source | Role | Example |
| --- | --- | --- | --- |
| 1 — lowest | **Defaults** defined in the application | Safe values when no override exists | `payment.timeout-ms=1500` |
| 2 | Environment **config file** | Deployment config manageable via version control | `payment.timeout-ms=2500` |
| 3 | **Environment variables** | Per-deployment/process tuning | `APP_PAYMENT_TIMEOUT_MS=3500` |
| 4 — highest | **CLI arguments** | Intentional override for a specific run | `--payment.timeout-ms=5000` |

Under a **later source overrides earlier source** policy, if all four provide a timeout, the effective value is `5000`.

~~~mermaid
flowchart LR
    D["Defaults: 1500"] --> F["File: 2500"]
    F --> E["Environment: 3500"]
    E --> C["CLI: 5000"]
    C --> R["Resolved timeout: 5000"]
~~~

This is **a convention chosen by the application**, not a claim that every DI container uses this exact order. For example, a framework may have multiple profile layers, system properties, or property sources with their own order. When using a framework, verify the actual configuration behavior and avoid adding a second resolver with conflicting rules.

### Per-Key Resolution Example

Suppose there are three configuration keys:

| Canonical Key | Default | File | Environment | CLI | Effective Value |
| --- | --- | --- | --- | --- | --- |
| `payment.mode` | `demo` | — | `sandbox` | — | **sandbox** (environment) |
| `payment.timeout-ms` | `1500` | `2500` | `3500` | `5000` | **5000** (CLI) |
| `receipt.prefix` | `DEFAULT` | `FILE` | — | — | **FILE** (file) |

A dash "—" means **the source did not supply the key**, not that it intentionally set the key to an empty string. Each key is resolved independently: CLI overrides only the timeout, leaving mode from environment and prefix from file intact.

### Unified Key Names Across Sources

An application should define internal **canonical keys** and convert external formats before merging:

~~~text
File:     payment.timeout-ms=2500
Env:      APP_PAYMENT_TIMEOUT_MS=3500
CLI:      --payment.timeout-ms=5000

             normalized to

Canonical key: payment.timeout-ms
~~~

Standard Java does not automatically convert `APP_PAYMENT_TIMEOUT_MS` into `payment.timeout-ms`. That normalization is handled by bootstrap code or a configuration library. If mapping rules are inconsistent, values may be treated as separate keys and **fail to override one another**.

In particular, when two different environment variables normalize to the same key, the application should **detect the conflict** rather than relying on an unclear iteration order.

## 3. Defaults: Convenient, Yet Requiring Safe Boundaries

Defaults fit values with clear meaning that cause no surprises: a sensible timeout, batch size, a prefix used for demos, or an approved default retry policy.

However, **not every value should have a default**:

| Value Kind | Design Guidance | Risk of an Improper Default |
| --- | --- | --- |
| Timeouts and size limits | Can have bounded defaults | Too large hangs requests; too small causes spurious failures |
| Experimental feature flags | Can default to a safe state | Unwanted features become enabled |
| Demo/sandbox adapters | Default only where context permits; production should choose explicitly | Production accidentally runs a fake adapter or skips real actions |
| External endpoints | Often mandatory in real deployments | Calls the wrong server or wrong environment |
| Tokens, passwords, private keys | **Never** store real secrets as defaults in code or repos | Secret leakage and difficult rotation |
| Tenant IDs, data-region keys | Usually require explicit input when tied to security/isolation | Misrouted data across tenants |

For example, this lesson's policy permits `payment.mode=demo` because it is an educational program; **you should not default to demo mode in a production payment system** if that could result in transactions not being executed. A real application may choose **no default for mode**, requiring deployments to declare a valid value and refusing to start when missing.

A pragmatic rule:

> **A default should exist only if that value is safe and defensible in the target deployment context.** Missing mandatory configuration should produce a clear error rather than silently picking a seemingly convenient fallback.

## 4. Distinguishing Missing, Blank, Invalid, and Overridden

Do not write a resolver solely with `getOrDefault(key, defaultValue)` and treat all different situations as "missing."

| Situation | Example | Handling to Define Clearly |
| --- | --- | --- |
| **Key absent** | Env lacks `APP_PAYMENT_TIMEOUT_MS` | Keep value from lower-priority source |
| **Empty string** | `APP_PAYMENT_TIMEOUT_MS=` | Configuration error or intentional unset mechanism if specified |
| **Whitespace only** | `APP_PAYMENT_TIMEOUT_MS="   "` | Normally rejected; do not treat as absent |
| **Wrong type** | `payment.timeout-ms=fast` | Report parse error, do not fall back to default |
| **Out of valid range** | `payment.timeout-ms=-1` | Report validation error, even though number parsed |
| **Valid override** | CLI `5000` overrides env `3500` | Use `5000`, record winning source and source chain |
| **Unknown key** | `payment.tiemout-ms` | Catch typos via strict policy instead of silently ignoring |

For **invalid values in a higher-priority source**, a generally safe policy is to **fail fast** with an error naming the key and source, rather than silently falling back to a lower-priority value. Otherwise, an operator may believe `payment.timeout-ms=5000` took effect while the application actually runs with default `1500`.

This lesson adopts a **strict** policy: any value present in any source must be non-blank, all keys must be recognized, and the **final effective value** must pass type parsing and validation. Under this choice, blank strings or invalid keys **even in overridden sources** fail so a broken configuration is not masked. Other applications may choose different strictness levels, but they must document the rules clearly; do not silently change behavior between test and production.

### The "Wanting to Clear an Old Setting" Case

If a system needs to support *unsetting* or *removing* a key from a higher-priority source, do not use an empty string as an undocumented implicit signal. Use an explicit representation such as a `REMOVE` operation or a result type distinguishing **absent / present / removed**, and define how the resolver applies it. This lesson's example **does not support key removal**: present and blank is an error.

## 5. Configuration Traceability: Knowing "Why the Object Graph Was Wired This Way"

Once a deployment starts, knowing only the final value is not enough. You need to answer:

1. **Which key** determined the selected adapter or timeout?
2. **Which source won** when multiple sources provided the same key?
3. **Which sources contributed** to that key in precedence order?
4. **Which configuration version / environment / startup run** produced the current object graph?
5. Does the trace leak passwords, tokens, private endpoints, or personal data?

A traceability record might look like:

~~~text
payment.mode       = sandbox | winner = env:APP_*         | sources = defaults -> env:APP_*
payment.timeout-ms = 5000    | winner = cli               | sources = defaults -> file -> env -> cli
receipt.prefix     = FILE    | winner = file:app.properties | sources = defaults -> file
~~~

The values in the example are all **non-sensitive**. For secrets, log only the key name and source or a masked value such as `<redacted>`; even **source names/paths** should be reviewed if they contain sensitive information.

### Provenance Differs from Dumping Full Configuration

**Provenance** is metadata describing the *origin and selection history* of a value, without necessarily containing all raw contents. For example, a record might hold:

~~~text
key: payment.api-token
selectedSource: secret-store
overriddenSources: [defaults, env]
value: <redacted>
~~~

To trace an exact deployment, you can also record a **configuration revision ID**, **startup timestamp**, and **deployment identifier** provided by the operations platform. Never place real secrets into error messages, metric labels, or exception stack traces just to "make debugging easier."

When building a generic logging mechanism, a safe approach is **not logging values by default**; enable value display only for an approved **allowlist** of non-sensitive keys. Avoid relying purely on whether a key name contains `password` or `secret`, because sensitive keys can have other names.

## 6. The Right Processing Order: From Raw Sources to Typed Config and Object Graph

Instead of letting each service read configuration at usage time, apply a consistent pipeline:

~~~mermaid
flowchart TD
    Sources["Defaults / File / Environment / CLI"] --> Normalize["Normalize key names"]
    Normalize --> Merge["Merge in precedence order"]
    Merge --> Origin["Record winning source and source history"]
    Origin --> Parse["Parse types, validate value bounds"]
    Parse --> Typed["Immutable Typed AppConfig"]
    Typed --> Root["Composition root selects adapter and scope"]
    Root --> Graph["Assembled object graph"]
    Root --> Safe["Safe trace without leaking secrets"]
~~~

With this model, **an effective configuration snapshot** is verified before critical dependencies are constructed. Choosing `DemoPaymentGateway` or `SandboxPaymentGateway` happens at the composition root, not inside `CheckoutService`.

When `AppConfig` is immutable and passed via constructor, running services use configuration consistent with the graph built at bootstrap. If **dynamic reload** without restarting is needed, design a dedicated way to update configuration and safely rebuild/switch adapters. Modifying a configuration source after the graph is built **does not automatically make already-executed constructors update their dependencies**.

### Separate Parsing and Validation Responsibilities

- **Normalization:** convert external sources into canonical keys, detecting duplicate keys after normalization.
- **Merging:** resolve values in precedence order, retaining the winning source and contributor history.
- **Parsing:** convert `"5000"` into `int`, `"sandbox"` into an enum.
- **Validation:** timeout must fall within allowed bounds; prefix must be non-blank; mode must belong to the defined set.
- **Composition:** select concrete implementations and construct adapters from the typed config.

Avoid bundling all of this into a business service's constructor: that makes code hard to test and obscures why a configuration error occurred.

## 7. Java 17 Practice: A Resolver with Precedence and Provenance

The example below runs in **plain Java 17**, requires no external libraries, and does not read real environment variables so **results are reproducible on any machine**. The `ConfigSource` entries simulate defaults, a config file, environment, and CLI; they are already normalized to the same key set. In a real application, bootstrap code reads the respective sources and constructs `ConfigSource` instances.

The application has three non-sensitive keys:

- `payment.mode`: `demo` or `sandbox`.
- `payment.timeout-ms`: integer from `100` to `30000`.
- `receipt.prefix`: non-blank receipt prefix.

The resolver explicitly applies **later source overrides earlier source**, rejects unknown keys or blank values, and produces an immutable `CheckoutConfig`. The trace prints **only the three keys known to be non-sensitive**.

Save all the code below into `Main.java`:

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

// Source with already-normalized key names. Contains no file/env reading logic.
record ConfigSource(String name, Map<String, String> values) {
    ConfigSource {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("Missing source name");
        }
        values = Map.copyOf(Objects.requireNonNull(values, "values"));
    }
}

// Selected value along with the source that supplied it.
record SelectedValue(String raw, String source) {}

// Typed configuration, validated before creating dependencies.
enum PaymentMode { DEMO, SANDBOX }

record CheckoutConfig(
        PaymentMode mode,
        int timeoutMs,
        String receiptPrefix) {
    CheckoutConfig {
        Objects.requireNonNull(mode, "mode");
        if (timeoutMs < 100 || timeoutMs > 30_000) {
            throw new IllegalArgumentException("Invalid timeout");
        }
        if (receiptPrefix == null || receiptPrefix.isBlank()) {
            throw new IllegalArgumentException("Invalid receipt prefix");
        }
        receiptPrefix = receiptPrefix.trim();
    }
}

record Resolution(
        CheckoutConfig config,
        Map<String, SelectedValue> selected,
        Map<String, List<String>> sourceHistory) {}

final class ConfigResolver {
    static final String MODE = "payment.mode";
    static final String TIMEOUT = "payment.timeout-ms";
    static final String PREFIX = "receipt.prefix";

    private static final Set<String> KNOWN =
            Set.of(MODE, TIMEOUT, PREFIX);

    static Resolution resolve(List<ConfigSource> lowToHigh) {
        Objects.requireNonNull(lowToHigh, "lowToHigh");

        Map<String, SelectedValue> selected = new HashMap<>();
        Map<String, List<String>> history = new HashMap<>();

        // Sources appearing later have higher priority.
        for (ConfigSource source : lowToHigh) {
            for (Map.Entry<String, String> e : source.values().entrySet()) {
                String key = e.getKey();
                String raw = e.getValue();

                if (!KNOWN.contains(key)) {
                    throw new IllegalArgumentException(
                            "Unknown key " + key + " from " + source.name());
                }
                if (raw.isBlank()) {
                    throw new IllegalArgumentException(
                            "Blank key " + key + " from " + source.name());
                }

                selected.put(key, new SelectedValue(raw, source.name()));
                history.computeIfAbsent(
                        key, ignored -> new ArrayList<>())
                        .add(source.name());
            }
        }

        String modeText = required(selected, MODE)
                .raw().trim().toLowerCase(Locale.ROOT);

        PaymentMode mode = switch (modeText) {
            case "demo" -> PaymentMode.DEMO;
            case "sandbox" -> PaymentMode.SANDBOX;
            default -> throw new IllegalArgumentException(
                    "Unknown mode from " + required(selected, MODE).source());
        };

        SelectedValue timeoutValue = required(selected, TIMEOUT);
        final int timeout;
        try {
            timeout = Integer.parseInt(timeoutValue.raw().trim());
        } catch (NumberFormatException error) {
            throw new IllegalArgumentException(
                    "Invalid integer for " + TIMEOUT
                            + " from " + timeoutValue.source(), error);
        }

        String prefix = required(selected, PREFIX).raw();
        CheckoutConfig config =
                new CheckoutConfig(mode, timeout, prefix);

        Map<String, List<String>> frozenHistory = new HashMap<>();
        history.forEach((key, contributors) ->
                frozenHistory.put(key, List.copyOf(contributors)));

        return new Resolution(
                config,
                Map.copyOf(selected),
                Map.copyOf(frozenHistory));
    }

    private static SelectedValue required(
            Map<String, SelectedValue> selected, String key) {
        SelectedValue result = selected.get(key);
        if (result == null) {
            throw new IllegalArgumentException("Missing key: " + key);
        }
        return result;
    }
}

record Order(String id, long amountCents) {
    Order {
        if (id == null || id.isBlank() || amountCents <= 0) {
            throw new IllegalArgumentException("Invalid order");
        }
    }
}

record Receipt(String reference) {}

interface PaymentGateway {
    Receipt charge(Order order);
}

final class DemoPaymentGateway implements PaymentGateway {
    @Override
    public Receipt charge(Order order) {
        return new Receipt("DEMO-" + order.id());
    }
}

final class SandboxPaymentGateway implements PaymentGateway {
    private final int timeoutMs;

    SandboxPaymentGateway(int timeoutMs) {
        this.timeoutMs = timeoutMs;
    }

    @Override
    public Receipt charge(Order order) {
        // Simulates sandbox adapter, no real HTTP/payment.
        return new Receipt(
                "SANDBOX-" + order.id() + "-t" + timeoutMs);
    }
}

// Business logic receives only the selected and configured gateway.
final class CheckoutService {
    private final PaymentGateway gateway;
    private final String receiptPrefix;

    CheckoutService(PaymentGateway gateway, String receiptPrefix) {
        this.gateway = Objects.requireNonNull(gateway, "gateway");
        this.receiptPrefix =
                Objects.requireNonNull(receiptPrefix, "receiptPrefix");
    }

    String checkout(Order order) {
        Receipt receipt = gateway.charge(
                Objects.requireNonNull(order, "order"));
        return receiptPrefix + ":" + receipt.reference();
    }
}

public class Main {
    // List intentionally ordered in ascending priority.
    static List<ConfigSource> sources() {
        return List.of(
                new ConfigSource("defaults", Map.of(
                        "payment.mode", "demo",
                        "payment.timeout-ms", "1500",
                        "receipt.prefix", "DEFAULT")),
                new ConfigSource("file:app.properties", Map.of(
                        "payment.timeout-ms", "2500",
                        "receipt.prefix", "FILE")),
                new ConfigSource("env:APP_*", Map.of(
                        "payment.mode", "sandbox",
                        "payment.timeout-ms", "3500")),
                new ConfigSource("cli", Map.of(
                        "payment.timeout-ms", "5000")));
    }

    static PaymentGateway createGateway(CheckoutConfig config) {
        return switch (config.mode()) {
            case DEMO -> new DemoPaymentGateway();
            case SANDBOX ->
                    new SandboxPaymentGateway(config.timeoutMs());
        };
    }

    // ONLY print keys known to be non-sensitive.
    static void printSafeTrace(Resolution resolution) {
        for (String key : List.of(
                ConfigResolver.MODE,
                ConfigResolver.TIMEOUT,
                ConfigResolver.PREFIX)) {
            SelectedValue winner = resolution.selected().get(key);
            String contributors = String.join(
                    " -> ", resolution.sourceHistory().get(key));
            System.out.println(
                    key + "=" + winner.raw()
                    + " [from=" + winner.source()
                    + "; sources=" + contributors + "]");
        }
    }

    // Composition root: resolve config first, then wire object graph.
    public static void main(String[] args) {
        Resolution resolution = ConfigResolver.resolve(sources());
        CheckoutConfig config = resolution.config();

        PaymentGateway gateway = createGateway(config);
        CheckoutService service =
                new CheckoutService(gateway, config.receiptPrefix());

        printSafeTrace(resolution);
        System.out.println(
                "Checkout=" + service.checkout(new Order("ORD-7", 125_000)));
    }
}
~~~

Compile and run:

~~~bash
javac Main.java
java Main
~~~

Expected output:

~~~text
payment.mode=sandbox [from=env:APP_*; sources=defaults -> env:APP_*]
payment.timeout-ms=5000 [from=cli; sources=defaults -> file:app.properties -> env:APP_* -> cli]
receipt.prefix=FILE [from=file:app.properties; sources=defaults -> file:app.properties]
Checkout=FILE:SANDBOX-ORD-7-t5000
~~~

In the demo program, `env:APP_*` and `cli` are just **simulated source names**; the program is not querying the real environment or parsing real `args`. This ensures test results do not depend on the machine running them.

### Understanding the Resolution Mechanism Clearly

1. `ConfigSource` stores one configuration source and holds a copy of its keys/values. Sources already use **canonical keys**.
2. `ConfigResolver.resolve` iterates sources from lowest to highest; when a key already exists, `selected.put` updates the value and winning source.
3. `history` records **contributing source names** in exact order, without keeping overridden values in the trace. This explains why CLI won for timeout.
4. After merging, the resolver checks that all three keys exist, parses mode into an enum and timeout into `int`, and creates a `CheckoutConfig` with range validation.
5. `Main.createGateway` selects the adapter based on typed config. `CheckoutService` knows only the `PaymentGateway` interface; adapter construction does not live in business logic.
6. `printSafeTrace` uses an **allowlist of three non-sensitive keys** and prints winning source/history, rather than blindly iterating over all configuration.

This is an **educational resolver**; it does not cover every case such as nested config, automatic environment normalization, file parsers, remote sources, secret encryption, dynamic reload, qualifiers, or transactional bootstrap. Those depend on your technology stack and deployment requirements.

## 8. Testing: Precedence, Source Trace, and Fail Fast

Testing merely that the application creates `CheckoutService` is not enough. To ensure configuration is correct, you need to verify **the effective value**, **the winning source**, **source history**, and **behavior when configuration is broken**.

Save the following into `ConfigurationTest.java` in the same directory as `Main.java`:

~~~java
import java.util.List;
import java.util.Map;

public class ConfigurationTest {
    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    static void expectInvalid(Runnable action, String scenario) {
        boolean rejected = false;
        try {
            action.run();
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }
        check(rejected, "Must reject: " + scenario);
    }

    public static void main(String[] args) {
        Resolution result = ConfigResolver.resolve(Main.sources());

        check(result.config().mode() == PaymentMode.SANDBOX,
                "Environment should override default mode");
        check(result.config().timeoutMs() == 5_000,
                "CLI should override file and environment timeout");
        check(result.config().receiptPrefix().equals("FILE"),
                "File should override default prefix");

        check(result.selected()
                        .get(ConfigResolver.TIMEOUT).source().equals("cli"),
                "Timeout origin must be CLI");

        check(result.sourceHistory()
                        .get(ConfigResolver.TIMEOUT).equals(List.of(
                            "defaults",
                            "file:app.properties",
                            "env:APP_*",
                            "cli")),
                "Source precedence chain must be preserved");

        // A new override at the highest priority must win.
        Resolution overridden = ConfigResolver.resolve(List.of(
                new ConfigSource("defaults", Map.of(
                        "payment.mode", "demo",
                        "payment.timeout-ms", "1500",
                        "receipt.prefix", "DEFAULT")),
                new ConfigSource("cli", Map.of(
                        "payment.timeout-ms", "7000"))));
        check(overridden.config().timeoutMs() == 7_000,
                "Last provided value must win");

        // Invalid value in a high-priority source MUST NOT silently
        // fall back to default.
        expectInvalid(() -> ConfigResolver.resolve(List.of(
                Main.sources().get(0),
                new ConfigSource("bad-cli", Map.of(
                        "payment.timeout-ms", "fast")))),
                "Non-numeric timeout");

        expectInvalid(() -> ConfigResolver.resolve(List.of(
                Main.sources().get(0),
                new ConfigSource("bad-env", Map.of(
                        "payment.timeout-ms", " ")))),
                "Blank override");

        expectInvalid(() -> ConfigResolver.resolve(List.of(
                Main.sources().get(0),
                new ConfigSource("bad-file", Map.of(
                        "payment.tiemout-ms", "5000")))),
                "Unknown key/typo");

        // Missing required key with no default: report error.
        expectInvalid(() -> ConfigResolver.resolve(List.of(
                new ConfigSource("partial", Map.of(
                        "payment.mode", "demo")))),
                "Missing required keys");

        // Object graph is wired according to resolved mode.
        CheckoutService service = new CheckoutService(
                Main.createGateway(result.config()),
                result.config().receiptPrefix());

        check(service.checkout(new Order("T-1", 100))
                        .equals("FILE:SANDBOX-T-1-t5000"),
                "Selected adapter must match effective config");

        System.out.println("PASS");
    }
}
~~~

Compile and run:

~~~bash
javac Main.java ConfigurationTest.java
java ConfigurationTest
~~~

Expected output: `PASS`.

The test needs no real files, real environment, or container. We test configuration policy as a **pure function transforming input data into typed config**, and then assemble the graph separately. This reduces nondeterminism and allows reproducing configuration errors without mutating the entire process environment.

**Note:** This verification is based on reading/reviewing the example logic, not a guarantee that the Java code was compiled during the writing of this document. When doing the practice exercise, run the `javac` and `java` commands in a Java 17+ environment.

## 9. Secure Configuration: Do Not Trade Secrets for Traceability

In production, a key may hold a token, database password, API key, or sensitive information. A traceability policy should be designed **before** enabling configuration logging:

- **Never print sensitive values**, including overridden ones. Logging the key and source name suffices in many cases.
- **Redact by default**, outputting values only for an allowlist of safe keys. In the example, all three keys are predefined as non-sensitive.
- **Never hardcode secrets into defaults, log templates, stack traces, or URL queries** just for debugging convenience.
- **Avoid logging all of `System.getenv()` or `Map<String,String>`**, as this can expose unexpected secrets.
- **Restrict read access and lifecycle of secrets**; if using a secret store, retrieval and rotation mechanisms must have clear owners/lifecycles.
- **Consider source metadata**: file names, tenants, or secret store paths sometimes also need redaction.
- **Do not confuse "not logging" with "not holding in memory"**: a real resolver still has to pass the secret value to the adapter that needs it, though scope and retention time should be minimized.

If you need a configuration fingerprint for incident investigation, you can log a revision ID or hash of **the normalized, secret-sanitized configuration**. Avoid using a simple hash of a low-entropy secret as a public marker, as it may allow guessing the secret via comparison. Trace fingerprinting should be designed according to concrete security requirements.

## 10. Environment and Profile Configuration: Avoid "Two Sources of Truth"

A common example is:

~~~text
defaults
   -> application.properties
   -> application-prod.properties
   -> environment
   -> CLI
~~~

If an application supports profiles, clearly document **when a profile is selected** and **where in the merge order the profile sits**. A profile should not be selected late inside an already-created service, because two services might accidentally observe two different configuration sets.

Also avoid:

- One module reading `application.properties` while another reads the environment with reversed precedence.
- One adapter reading dynamic configuration on every request while another retains a bootstrap snapshot with no synchronization policy.
- Renaming a key in one place without updating normalization rules elsewhere.
- Having multiple mutable global `AppConfig` objects so parts of the object graph created at different times observe different configuration versions.

The typical solution is **a single documented resolution pipeline**, supplying immutable typed config to the composition root and a controlled provenance reporting mechanism. If multiple sub-configurations are needed, create `PaymentConfig`, `StorageConfig`, and `NotificationConfig` instead of passing one giant object into every service.

### Is Dynamic Reload Needed?

Not every value should be reloaded without restarting. You can categorize them:

| Configuration Type | Simpler Management Approach |
| --- | --- |
| Adapter selection or scope | Resolve at bootstrap; changes require rebuilding the graph or a controlled restart |
| Timeout of a long-lived client | May require creating a new client or a safe config update API |
| Read-only feature flags | May have a dynamic update source, but must specify version consistency |
| Secrets needing rotation | Requires refresh/rotation mechanisms and concrete resource ownership |
| Per-request values | Pass as request data instead of turning into global mutable config |

A DI container does not by default make constructor-injected objects reconfigure themselves when external sources change. If using dynamic configuration, you must define **snapshot publication timing**, rollback capability, and whether running instances can safely use the older version.

## 11. Common Composition Configuration Mistakes

| Symptom | Common Cause | Prevention |
| --- | --- | --- |
| Runtime timeout differs from value in file | Env/CLI is overriding the file | Print safe-key provenance and document precedence |
| Edited env but service behavior did not change | Graph was already constructed and holds a snapshot | Restart or apply a designed reload mechanism |
| CLI specifies invalid value, app silently uses default | Resolver silently falls back on parse failure | Fail fast on invalid configuration |
| An environment unexpectedly runs the demo adapter | Default mode is unsafe for deployment | Require explicit mode/adapter selection in production |
| Startup logs leak tokens | Dumping raw configuration | Redact by default, use an allowlist of safe keys |
| Two sources naming the same setting differently fail to override | Canonical keys not normalized | Normalize and check conflicts before merging |
| "Blank" config treated as "absent" | Using `isEmpty` or `getOrDefault` without policy | Clearly define absent, blank, invalid, and removed |
| Error appears only when a rare request hits an adapter | Validation/initialization delayed | Validate typed config and wiring early; test entry services |
| Dependency scope changes unexpectedly | Scope decisions scattered across modules | Manage bindings/scope at the composition root |
| Configuration bugs are hard to reproduce | Source versions or winning sources not recorded | Keep safe provenance metadata per startup |

The mistakes in the table above do not vanish automatically when switching from manual DI to Spring, Guice, or another container. Tools can provide property-reading and validation mechanisms, yet **precedence policy, key contracts, and security requirements** still must be defined for the specific application.

## 12. Checklist for Adopting Traceable Configuration

1. **List canonical keys** and units: e.g., `timeout-ms` must be milliseconds, avoiding ambiguity between seconds and milliseconds.
2. **Classify required vs. optional:** which defaults are safe, and which secrets or environment choices must be declared explicitly?
3. **Define an ordered list of sources:** write a low-to-high diagram or table rather than relying on unclear map iteration order.
4. **Normalize key names** before merging; detect conflicting aliases or typos.
5. **Distinguish absent from blank**; reject invalid values according to an explicit policy.
6. **Merge per key**, storing the effective value, winning source, and contributor history.
7. **Parse into appropriate Java types**, checking value bounds, cross-key relationships, and environment constraints.
8. **Create immutable typed config** before selecting adapters, factories, scope, and lifecycle at the composition root.
9. **Record safe traces**: source metadata and revisions; redact secrets, logging values only on the allowlist.
10. **Test precedence and error cases**: overriding sources, missing required keys, blanks, typos, parse failures, out-of-range values.
11. **Separate unit tests and wiring/integration tests**: unit tests for the resolver need no real environment; integration tests verify real adapters receive proper config.
12. **Document configuration change policy**: restarts, reloads, rotation, and responsibility for closing/recreating resources.

### Self-Check

**Scenario A:** Defaults set timeout to `1500`, file sets `2500`, env sets `3500`, CLI sets `5000`. Which timeout does this lesson's policy use?

**`5000`**, because CLI is the highest source and configuration is merged from lowest to highest. The trace should show CLI as the winning source along with the lower-priority contributors.

**Scenario B:** Env has `APP_PAYMENT_TIMEOUT_MS=" "`, and file sets `2500`. Should it silently use `2500`?

**Not under this lesson's strict policy.** A key present with a blank value is invalid configuration; the resolver rejects it so the operator fixes the offending source rather than treating it as nonexistent.

**Scenario C:** The application runs `demo` via default even though it is actually the production environment. Since DI was applied properly, is this acceptable?

**No.** DI handles supplying dependencies. Whether a default is safe is a deployment policy concern; production may require explicit mode configuration and refuse to start when missing.

**Scenario D:** One service calls `System.getenv()` on every request, while another uses typed config injected at bootstrap. Is the system using a consistent configuration?

**Not guaranteed.** The two services have different read-timing models; you must unify around snapshots or design versioned refreshes with clear lifecycles.

**Scenario E:** You want to know why a secret received its value from the secret store instead of env. Should you log both values?

**No.** Record only the key name, winning source, source chain, and publishable revision; secret values must be masked per security policy.

## Key Takeaways

**Defaults** must be safe and intentionally chosen. **Configuration source precedence** must be explicit, stable, and testable. **Traceability** must answer "where did the effective value come from and why" without revealing secrets. When configuration is normalized, resolved, parsed, and validated before assembling the object graph, the **composition root** can choose the right adapters and scopes; services continue to receive dependencies via **constructor injection** without needing to know configuration sources. A DI container can automate many mechanics, yet the correctness and safety of the configuration policy remain the responsibility of application design.

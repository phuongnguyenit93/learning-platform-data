# Validating Configuration Before Using External Resources

In **Dependency Injection (DI)**, the composition root decides how to construct and wire the application's dependencies. An easy mistake to make is **opening connections, building HTTP clients, writing files, or starting workers before knowing whether configuration is valid**. When that happens, a single invalid config value can trigger a cascade of side effects: partial initialization, unclosed resources, requests running with wrong parameters, and hard-to-trace error messages.

This lesson belongs to the **Composition Configuration** section of the **Dependency Injection** module. The goal is to separate **reading and validating configuration** from **using external resources**, practice plain Java 17 with constructor injection and a composition root, test without networking or a DI container, and examine how to apply this when scaling to a container with its own lifecycle.

The guiding principle is:

> **Check everything checkable without I/O before creating resources; perform checks that require I/O in a controlled manner with timeouts and cleanup.**

## 1. The Problem: Connect First, Validate Later

Suppose an application syncs data to an HTTPS service. It receives three configuration values:

- `endpoint`: target service address.
- `timeoutMs`: timeout for an operation.
- `apiKey`: credentials supplied from a secure configuration source.

The snippet below illustrates a composition pattern prone to incidents:

~~~java
// Anti-pattern illustration; RemoteClient and Config are hypothetical types.
RemoteClient client = new RemoteClient(rawEndpoint, rawApiKey);
int timeoutMs = Integer.parseInt(rawTimeoutMs);

if (timeoutMs <= 0) {
    throw new IllegalArgumentException("Invalid timeout");
}
client.setTimeout(timeoutMs);
~~~

There are three problems:

1. The client's constructor **might** open resources or prepare connections before timeout validation completes.
2. If `Integer.parseInt(...)` fails, the code has no clear cleanup path for the client.
3. Composition logic mixes **configuration syntax**, **business rules**, and **infrastructure side effects**, making it difficult for tests to prove invalid config causes no I/O.

Even if the current implementation merely stores parameters without connecting yet, **the design fails to express the boundary of validating before using resources**. When the implementation changes, execution order can become dangerous.

The target flow is organized as follows:

~~~mermaid
flowchart TD
    Raw["Raw config inputs"] --> Parse["Parse, check structure"]
    Parse --> Validate["Check rules and cross-field constraints"]
    Validate --> Decision{"Config valid?"}
    Decision -->|"No"| Error["Report field errors, touch no I/O"]
    Decision -->|"Yes"| Config["Immutable ValidatedConfig"]
    Config --> Root["Composition root picks adapter"]
    Root --> Open["Create or open external resources"]
    Open --> Inject["Constructor injection into service"]
    Inject --> Use["Perform task"]
    Use --> Close["Close per ownership/lifecycle"]
~~~

In this flow, **invalid configuration is blocked before the side-effect boundary**. Only once configuration is valid is the application allowed to open resources, verify connectivity, and run business logic.

## 2. Classifying What Can and Cannot Be Verified Before I/O

"Validating configuration before using resources" does not mean every condition can be known without talking to the outside world. Distinguish at least three layers:

| Layer | What to Check | External Resource Needed? | Examples |
| --- | --- | --- | --- |
| **Syntax and data types** | Required fields, integers, URIs, enums, duration formats | No | Is `timeoutMs` a number? Is the URL syntactically valid? |
| **Constraints and consistency** | Values within allowed bounds, compatible choices, conflicting options | Usually no | Timeout between 100–30,000 ms; HTTPS required; mutually exclusive modes |
| **External availability** | DNS, real authentication, permissions, connectivity, DB schema, quotas | Yes | Does the server respond? Does the credential have access? Does the required table exist? |

The first two layers should run **before** creating or using infrastructure adapters. The third layer requires I/O and should be treated as a separate **connection preflight**, **readiness check**, or **startup verification**, with explicit timeouts and cleanup.

Crucially: a successful connection check at startup **does not guarantee** the server remains reachable when real requests run. Conversely, a transient network error does not mean syntactic configuration is wrong. Both failure types have different handling and monitoring strategies.

### Recommended Endpoint Constraints

For example, suppose the application wants to connect only over HTTPS and prohibit embedding usernames/passwords or tokens in URLs. A reasonable contract might require:

- URL is an absolute URI with scheme `https`.
- Valid hostname according to the URI parser.
- No `userinfo`, query, or fragment to reduce the risk of accidentally putting secrets into URLs and logs.
- No zero, negative, out-of-range, or unparseable timeout values.
- `apiKey` is present and non-blank; never write its real value into error messages.

These rules are **design rules of the example application**, not universal requirements for every HTTPS API. Another application might require valid query parameters while still keeping secrets out of URLs.

## 3. Separating Raw Configuration from Validated Configuration

A clear design pattern uses two data types:

1. **RawConfig** represents data received from environment, files, or command line. Values may be missing or malformed and must not be used to instantiate adapters yet.
2. **ValidatedConfig** represents data that has been parsed and satisfies required constraints. It is immutable and passed to the composition root.

~~~java
// Structural illustration; imports omitted here.
record RawConfig(String endpoint, String timeoutMs, String apiKey) {}

record ValidatedConfig(
        java.net.URI endpoint,
        java.time.Duration timeout,
        String apiKey) {
}
~~~

Note: **merely naming a type `ValidatedConfig` does not make data valid**. There must be a **controlled creation path** with guarded invariants. In the full example, the parser collects field-level errors while `ValidatedConfig`'s constructor re-enforces core invariants to prevent other code from accidentally constructing an invalid instance.

Responsibilities should be divided as:

| Component | Responsibility | Must Not Do |
| --- | --- | --- |
| `RawConfig` | Hold untrusted configuration data | Open sockets or connect to databases |
| `ConfigValidator` | Parse, validate, and build valid config | Call external APIs to "probe" during type checks |
| `ValidatedConfig` | Hold normalized/immutable values | Hide or self-construct HTTP clients |
| Composition root | Pick implementations, open resources, inject dependencies | Let business services read `System.getenv` |
| Adapter | Use config to talk to infrastructure | Guess a dangerous default for missing config |
| Lifecycle owner | Close resources per scope | Close resources still used by others |

The core of DI/IoC remains unchanged: business services **use provided dependencies** rather than selecting and initializing infrastructure from environment variables.

## 4. Fail Fast or Collect All Configuration Errors?

For an unrecoverable error, **fail fast** means stopping before the application starts performing work with side effects. During configuration validation, however, it can be helpful to **collect multiple errors at once**, rather than forcing operators to fix one field per restart cycle.

Example input configuration with three errors:

~~~text
endpoint=http://service.example.test
timeoutMs=-100
apiKey=<empty>
~~~

A reasonable output is:

~~~text
Invalid configuration:
- endpoint: expected HTTPS URL with host and no credentials/query/fragment
- timeoutMs: expected integer from 100 to 30000
- apiKey: required
~~~

Benefits:

- Operators see every field needing correction in one pass.
- No network, file, or database is touched when data is invalid.
- Messages show only **field names and rules**, never revealing secret contents.

**Exception:** if one check depends on the normalized output of an earlier check, avoid running blindly and causing a `NullPointerException`. For instance, if a URI is syntactically invalid, skip scheme/host checks on that URI while still checking timeout and API key.

## 5. Complete Java 17 Example: Invalid Configuration Opens No Connections

The following example uses only the Java standard library. We create a fake `ConnectorFactory` counting `open()` and `close()` calls. Tests verify:

- Invalid configuration produces **multiple field-level errors** and never calls the factory.
- Valid configuration calls the factory and injects the connector into `SyncService`.
- When sending fails with an exception, the connector is still closed.
- If the factory fails to open a resource, the exception propagates; the factory must clean up any partially allocated resources **before returning or throwing**.

Save all code into `Main.java`:

~~~java
import java.net.URI;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

record RawConfig(String endpoint, String timeoutMs, String apiKey) {}

record ValidatedConfig(URI endpoint, Duration timeout, String apiKey) {
    ValidatedConfig {
        Objects.requireNonNull(endpoint, "endpoint");
        Objects.requireNonNull(timeout, "timeout");
        Objects.requireNonNull(apiKey, "apiKey");

        if (!"https".equalsIgnoreCase(endpoint.getScheme())
                || endpoint.getHost() == null
                || endpoint.getRawUserInfo() != null
                || endpoint.getRawQuery() != null
                || endpoint.getRawFragment() != null) {
            throw new IllegalArgumentException("Invalid endpoint");
        }
        long millis = timeout.toMillis();
        if (millis < 100 || millis > 30_000) {
            throw new IllegalArgumentException("Invalid timeout");
        }
        if (apiKey.isBlank()) {
            throw new IllegalArgumentException("Missing apiKey");
        }
    }
}

final class ConfigurationException extends IllegalArgumentException {
    private final List<String> issues;

    ConfigurationException(List<String> issues) {
        super("Invalid configuration: " + String.join("; ", issues));
        this.issues = List.copyOf(issues);
    }

    List<String> issues() {
        return issues;
    }
}

final class ConfigValidator {
    private ConfigValidator() {
    }

    static ValidatedConfig validate(RawConfig raw) {
        Objects.requireNonNull(raw, "raw");
        List<String> issues = new ArrayList<>();

        URI endpoint = null;
        String rawEndpoint = raw.endpoint();
        if (rawEndpoint == null || rawEndpoint.isBlank()) {
            issues.add("endpoint: required");
        } else {
            try {
                URI candidate = URI.create(rawEndpoint.trim());
                if (!"https".equalsIgnoreCase(candidate.getScheme())
                        || candidate.getHost() == null
                        || candidate.getRawUserInfo() != null
                        || candidate.getRawQuery() != null
                        || candidate.getRawFragment() != null) {
                    issues.add("endpoint: expected HTTPS URL with host "
                            + "and no credentials/query/fragment");
                } else {
                    endpoint = candidate;
                }
            } catch (IllegalArgumentException ignored) {
                // Do not include raw URL content in errors as it may contain secrets.
                issues.add("endpoint: invalid URI syntax");
            }
        }

        Duration timeout = null;
        try {
            long millis = Long.parseLong(raw.timeoutMs());
            if (millis < 100 || millis > 30_000) {
                issues.add("timeoutMs: expected integer from 100 to 30000");
            } else {
                timeout = Duration.ofMillis(millis);
            }
        } catch (NumberFormatException ignored) {
            issues.add("timeoutMs: expected integer from 100 to 30000");
        }

        String apiKey = raw.apiKey();
        if (apiKey == null || apiKey.isBlank()) {
            issues.add("apiKey: required");
        }

        if (!issues.isEmpty()) {
            throw new ConfigurationException(issues);
        }
        return new ValidatedConfig(endpoint, timeout, apiKey);
    }
}

interface Connector extends AutoCloseable {
    void send(String message);

    @Override
    void close();
}

@FunctionalInterface
interface ConnectorFactory {
    Connector open(ValidatedConfig config);
}

final class SyncService {
    private final Connector connector;

    SyncService(Connector connector) {
        this.connector = Objects.requireNonNull(connector, "connector");
    }

    void sync(String payload) {
        connector.send(payload);
    }
}

final class Application {
    private Application() {
    }

    static void runOnce(RawConfig raw, ConnectorFactory factory) {
        Objects.requireNonNull(factory, "factory");

        // Step 1: complete pure data validation, NO I/O.
        ValidatedConfig config = ConfigValidator.validate(raw);

        // Step 2: only now is creating external resources permitted.
        try (Connector connector = Objects.requireNonNull(
                factory.open(config), "opened connector")) {

            // Step 3: composition root injects selected dependency.
            SyncService service = new SyncService(connector);
            service.sync("SYNC");
        }
        // Step 4: close() runs even if sync() throws an exception.
    }
}

// Test double: no network connection, only records events.
final class CountingConnectorFactory implements ConnectorFactory {
    int openCalls;
    int closeCalls;
    final List<String> sent = new ArrayList<>();
    boolean failOnOpen;
    boolean failOnSend;

    @Override
    public Connector open(ValidatedConfig config) {
        openCalls++;
        if (failOnOpen) {
            throw new IllegalStateException("Connector unavailable");
        }
        return new Connector() {
            private boolean closed;

            @Override
            public void send(String message) {
                if (closed) {
                    throw new IllegalStateException("Connector closed");
                }
                if (failOnSend) {
                    throw new IllegalStateException("Send failed");
                }
                sent.add(message);
            }

            @Override
            public void close() {
                if (!closed) {
                    closed = true;
                    closeCalls++;
                }
            }
        };
    }
}

public class Main {
    public static void main(String[] args) {
        // No real credentials; all adapters are fakes.
        RawConfig invalid = new RawConfig(
                "http://service.example.test", "-100", " ");
        CountingConnectorFactory factory = new CountingConnectorFactory();

        boolean rejected = false;
        try {
            Application.runOnce(invalid, factory);
        } catch (ConfigurationException expected) {
            rejected = true;
            check(expected.issues().size() == 3,
                    "Must report all 3 invalid fields");
            check(!expected.getMessage().contains("secret"),
                    "Error message must not leak secret");
        }
        check(rejected, "Invalid config must be blocked");
        check(factory.openCalls == 0 && factory.closeCalls == 0,
                "Invalid config must not open resources");

        RawConfig valid = new RawConfig(
                "https://service.example.test/v1",
                "1500", "example-key-not-real");
        Application.runOnce(valid, factory);
        check(factory.openCalls == 1 && factory.closeCalls == 1,
                "Valid config must open and close exactly once");
        check(factory.sent.equals(List.of("SYNC")),
                "Service must use injected connector");

        CountingConnectorFactory sendFailure =
                new CountingConnectorFactory();
        sendFailure.failOnSend = true;
        boolean sendFailed = false;
        try {
            Application.runOnce(valid, sendFailure);
        } catch (IllegalStateException expected) {
            sendFailed = true;
        }
        check(sendFailed, "Send failure must be observable");
        check(sendFailure.openCalls == 1
                        && sendFailure.closeCalls == 1,
                "Connector must close even when send fails");

        CountingConnectorFactory openFailure =
                new CountingConnectorFactory();
        openFailure.failOnOpen = true;
        boolean openFailed = false;
        try {
            Application.runOnce(valid, openFailure);
        } catch (IllegalStateException expected) {
            openFailed = true;
        }
        check(openFailed && openFailure.openCalls == 1,
                "Must detect connector open failure");

        System.out.println("PASS");
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
~~~

Compile and run with JDK 17 or higher:

~~~bash
javac -encoding UTF-8 Main.java
java Main
~~~

Expected output:

~~~text
PASS
~~~

In this model, **`Application.runOnce` serves as the composition root for a simple operation**. Configuration is validated before calling `ConnectorFactory.open`. `SyncService` knows only the `Connector` contract and does not read configuration from the environment. In production practice, an application's composition root typically retains shared clients/pools across many requests rather than opening and closing per call; **the example intentionally scopes the lifetime to one operation** to demonstrate ownership.

For the failure path where `factory.open(config)` throws an exception, `runOnce` has received no connector to close. The **factory** is responsible for cleaning up partially opened resources before throwing. The test above verifies the error propagates; it **does not** simulate cleaning up partially allocated resources inside the factory implementation.

## 6. Which Checks Belong in Constructors vs. the Composition Root?

Choose the right place for checks instead of pushing all logic into one huge class.

**In configuration data types:** intrinsic invariants, such as positive timeouts and well-formed endpoints. For instance, `ValidatedConfig` self-checks so it cannot easily be built incorrectly outside the validator path. Errors should clearly state the rule without revealing sensitive data.

**In normalization/validator steps:** converting raw strings into meaningful types (`Duration`, `URI`, `enum`); collecting multi-field errors; checking consistency among options. This is pure computation and can be unit-tested quickly.

**In the composition root:** picking implementations, deciding real vs. fake adapters, retry policies, scopes, ownership, and resource initialization order. The root creates resources only after receiving validated config.

**In adapters:** checking conditions directly tied to the protocol or infrastructure; reporting errors if unable to connect/authenticate; ensuring cleanup of partially created resources. Adapters should not "fix" bad config with arbitrary defaults.

**In business services:** enforcing business invariants on per-call data; accepting dependencies via constructors. Services should not call `System.getenv` and decide which gateway to instantiate.

A service constructor like `new SyncService(connector)` should still use `Objects.requireNonNull` for mandatory dependencies. However, **null-checking dependencies does not replace validating endpoints, timeouts, and credentials** defined in the configuration layer.

## 7. Real Connectivity Verification: Do Not Confuse with Static Configuration Validation

Once configuration has valid syntax and rules, the application may need to **check external availability**.

Examples:

- Connecting to a database to verify credentials and required permissions.
- Sending a health probe request to a target API.
- Verifying that a topic/queue, schema, or bucket exists.
- Checking opening a file at a path and actual read/write permissions.

These steps **are no longer pure data checks** and should have strict limits:

1. **Explicit timeouts:** never let startup hang indefinitely.
2. **No unnecessary side effects:** do not create real orders, send real emails, or write business events just to test connectivity.
3. **Cleanup:** opened connections, responses, or streams must be closed or returned to the pool per contract.
4. **Classifiable errors:** DNS, timeout, authentication, missing permissions, and schema mismatch errors require different handling.
5. **Clear startup policy:** must the service refuse to start if an external dependency is temporarily unavailable, or may it start up while reporting not-ready for requests?

~~~mermaid
flowchart TD
    Parsed["ValidatedConfig"] --> Acquire["Build adapter with timeout"]
    Acquire --> Check{"I/O check"}
    Check -->|"Pass"| Ready["Report ready per policy"]
    Check -->|"Fail"| Classify["Classify error"]
    Classify --> Decision{"Mandatory dependency?"}
    Decision -->|"Yes"| Stop["Close resources, refuse readiness"]
    Decision -->|"No"| Degraded["Explicitly designed degraded mode"]
~~~

**Timing note:** one successful ping does not guarantee the next real send will succeed. Validation does not replace timeouts, bounded retries, circuit breakers, error handling, or runtime monitoring. Conversely, if a design needs **readiness** without requiring **liveness** to terminate on transient dependency failures, do not tie every network failure to killing or continuously restarting the process.

## 8. Eager, Lazy, and Startup Failures in DI Containers

When using a DI container, factories can be registered to instantiate dependencies either **eagerly** or **lazily**. Validation boundaries must stay clear in both approaches.

| Case | What Must Be Guaranteed |
| --- | --- |
| Eager singleton | Configuration is parsed/validated before the container creates shared resources; startup errors mark the application unready |
| Lazy singleton | **Static configuration** is already validated at bootstrap even though the client opens on demand; handle connection errors on first call |
| Request-scoped adapter | Global config is already validated; per-request data/scope is checked before opening request resources |
| Provider/factory | Provider scope differs from product scope; do not assume the container manages every instance created by a provider |

One risk of lazy initialization is **deferring configuration errors until the first request**. If configuration can be checked without I/O, there is no good reason to delay that check. For external connections, lazy initialization can be useful, provided proper retry/readiness and runtime error policies are in place.

### When Partial Initialization Fails

Suppose the composition root opens a pool and then opens a message publisher; if the second step fails, the already-created pool must be closed. In plain Java, you can use `try-with-resources` or `try/finally` for resources during bootstrap, transferring ownership to the application manager **only once assembly succeeds**.

Do not assume a container will clean up every resource partially created **before registration completes**. Check the lifecycle contracts of your factories and framework. On shutdown, stop accepting new tasks, drain running consumers, and only then close background dependencies like pools.

## 9. Protecting Secrets and Sensitive Configuration Information

Configuration validation must not become a secret leak vector.

Key principles:

- **Do not print whole `RawConfig` or `ValidatedConfig` objects** if a record contains `apiKey`. A record's default `toString()` could send the secret value to logs.
- Never interpolate raw endpoints, tokens, passwords, or connection strings directly into error messages; they may contain credentials.
- Report field names and validity rules: "`apiKey` required", "`endpoint` must be HTTPS"; avoid "invalid token: ...".
- When recording configuration fingerprints for diagnostics, log only allowlisted/redacted information; never allow any URL portion that might carry credentials to reach logs.
- Treat values from environment variables, files, and secret managers as **inputs requiring validation**. Coming from a secret manager does not guarantee a value fits the application's rules.
- Use platform secret mechanisms, least privilege, and rotation practices suited to the deployment environment.

In the Java example, `String` holds the API key to keep the exercise simple; `String` is immutable and cannot be reliably wiped from memory. For systems with strict secret-protection requirements, loading, storing, and using credentials must be designed alongside security policy rather than relying solely on switching from `String` to `char[]`.

## 10. Do Not Mask Configuration Errors with Unintended Defaults

Defaults are valid when designed per contract. For example, a default timeout can be a product-approved `Duration`. One mistake to avoid, however, is **selecting a different adapter just to force the application to start at all costs**.

Conceptually wrong example:

~~~java
// Anti-pattern illustration:
if (databaseUrl == null) {
    repository = new InMemoryRepository();
} else {
    repository = new JdbcRepository(databaseUrl);
}
~~~

If a production application requires durable storage, this turns **missing database configuration** into **silent data loss**. For critical dependencies, **rejecting missing configuration** is better than faking success.

When an application has an official offline or in-memory test mode, express it as an **explicitly named configuration mode** and validate its constraints. For example, `STORAGE_MODE=IN_MEMORY` is allowed only in approved environments or profiles. Do not treat every config error as a signal to switch to a No-Op implementation.

Multi-field configurations also need **cross-field checks**: e.g., if TLS is enabled, a certificate/trust policy must be supplied; if a broker is chosen, a topic must be specified; if a feature is enabled, its required dependencies must exist. Checking each field individually for non-blank is often insufficient.

## 11. Testing the "Must Not Touch I/O" Boundary

Beyond parser tests, an essential requirement is **proving invalid configuration triggers no external resources**. You can achieve this via:

- A fake factory counting `open()` calls, as in `Main.java`.
- A test double that actively throws `AssertionError` if anyone calls the factory during validation.
- Unit tests checking the validator **has no dependency on connection interfaces** and reads no hidden files/environment variables.
- Integration tests exercising real adapters under valid configuration to verify wiring and cleanup.

Cover these test groups:

| Test Group | Example Input/Condition | Expectation |
| --- | --- | --- |
| Missing field | Blank `apiKey` | Field error reported, no resource opened |
| Invalid syntax | Unparseable URL/timeout | Safe error reported, no raw value leaked |
| Out of bounds | Zero or excessively large timeout | Blocked before I/O |
| Inconsistent cross-fields | Feature enabled without needed dependency | Invalid object graph is not assembled |
| Valid configuration | HTTPS endpoint, timeout in bounds | Factory is now called |
| Resource open failure | Factory throws | Error propagates; factory cleans up partial resources |
| Business error after open | Connector send fails | Acquired resource is closed per ownership |
| Shutdown during tasks | Pool still in use | Stop tasks/consumers before closing pool |

Unit tests with fakes verify **ordering and the side-effect boundary**; integration tests against real databases or APIs verify real infrastructure assumptions. The two test types complement rather than replace each other.

## 12. Common Mistakes

### 12.1. Connecting Just to Check Configuration Syntax

You do not need to open a socket to learn `timeoutMs=-1` is invalid or an endpoint lacks a scheme. Parse and validate those fields in plain Java first.

### 12.2. Scattering Configuration Checks Across Individual Services

When `OrderService`, `InvoiceService`, and `EmailService` each read `System.getenv` independently, it is hard to know whether everything was validated before side effects occurred. Centralize normalization/validation and adapter selection in the composition root.

### 12.3. A "Validator" Calling Databases, DNS, or HTTP Without Saying So

An API named `validate(config)` sounds like pure data checking yet may hide I/O. If connectivity must be checked, name it clearly—`checkConnectivity` or `verifyReadiness`—with dedicated timeouts, cleanup, and error policies.

### 12.4. Printing Raw Invalid Values to Logs

`throw new IllegalArgumentException("Invalid apiKey: " + apiKey)` risks leaking secrets. Messages should identify the field and rule without repeating the secret value.

### 12.5. Validating Too Late Due to Lazy DI

Lazy client creation does not mean syntax validation should be lazy too. Verify static configuration before the application accepts requests, and handle I/O errors during resource creation at the designed stage.

### 12.6. Assuming No Future Failures After Startup Connectivity Checks

Connections can drop, credentials can expire, or external services can go down. Startup preflight **does not replace** runtime error handling.

### 12.7. Cleaning Up Resources Improperly When Bootstrap Fails

If one resource opens and the next fails, owned resources must be closed. If a shared connection is opened for multiple services, individual services must not arbitrarily close that connection after each call.

## 13. Practice Exercises

**Exercise 1 — Design a validator.** An application receives `storageMode`, `dbUrl`, `retryCount`, and `timeoutMs`. Separate syntax, range, and cross-field validation rules. Allow `dbUrl` to be omitted only when mode is explicitly declared as in-memory and that mode is permitted.

**Exercise 2 — Catch side effects.** Refactor a composition root that currently builds an HTTP client before parsing the timeout. Use a fake factory counting `open()` calls to prove invalid configuration never builds the client.

**Exercise 3 — Protect secrets.** Fix validator error messages so they never print API keys, passwords, or full raw URLs. Also inspect where `toString()` on configuration records could leak data.

**Exercise 4 — Handle startup failures.** The composition root has opened a pool; opening the message publisher next fails. Design the cleanup sequence on bootstrap failure and the ownership sequence on bootstrap success.

**Exercise 5 — Readiness.** An external API occasionally times out at startup, yet the application can still serve unrelated features. Propose a bounded readiness/degraded-mode policy distinguishing transient network errors from invalid configuration.

## 14. Self-Check Questions

**Question 1.** Why validate timeout before creating an HTTP client? **Because** an invalid timeout can be caught purely from data, avoiding opening resources that would then need rollback/cleanup.

**Question 2.** Does a valid HTTPS URI prove the external service is reachable and the token is authorized? **No.** That is syntax/policy validation, not an I/O check result.

**Question 3.** Does a DI container automatically ensure all configuration fields are valid? **No.** A container assists with creating/wiring dependencies; the application must still define configuration invariants and a validation strategy.

**Question 4.** If `factory.open()` throws an error before returning a resource, who is responsible for cleaning up partially opened resources? **The factory**, because the consumer never received ownership of that resource.

**Question 5.** Should a real API key be placed in `ConfigurationException` for easier debugging? **No.** Report the field name and rule; avoid recording secrets.

**Question 6.** Why are both unit tests and integration tests needed? **Because** unit tests check validation boundaries and side-effect ordering, while integration tests verify real adapters, credentials, and connectivity.

## Key Takeaways

- **Validate configuration syntax, bounds, and consistency before opening external resources**; invalid configuration must be blocked at the side-effect boundary.
- **Separate `RawConfig` from `ValidatedConfig`**, enforce invariants, collect field-level errors, and keep secrets or sensitive URLs out of logs.
- **The composition root** selects and wires adapters after configuration passes validation; business services continue receiving dependencies via constructors instead of reading the environment.
- **Checking external availability** is a separate I/O step requiring timeouts, cleanup, and readiness policies; passing it does not eliminate runtime errors.
- **Scope, ownership, and lifecycle** still must be explicit when using a DI container: clean up partially created resources, close owned dependencies at the right time, and test that invalid config opens no connections.

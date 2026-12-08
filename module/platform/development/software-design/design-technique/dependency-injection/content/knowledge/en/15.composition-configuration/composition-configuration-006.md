# Protecting Secrets in Configuration Objects and Error Messages

## 1. Why Is Composition Configuration a Security Boundary?

In **Dependency Injection (DI)**, business classes receive collaborators through constructors, while the **composition root** selects, creates, and wires them together. This is one way of applying **Inversion of Control (IoC)**: business code does not read environment variables, load secrets, instantiate clients, or select infrastructure adapters on its own.

Moving configuration out to the composition root, however, **does not automatically make secrets safe**. While building the object graph, the application may handle API keys, access tokens, database passwords, client secrets, or signing keys. Those values easily slip into:

- The `toString()` output of a configuration object;
- Exception messages when URI parsing, connection, or authentication fails;
- Startup logs printing all environment variables, configuration properties, or HTTP headers;
- Tracing data, metric labels, audit events, and error messages returned to users;
- Heap dumps, crash reports, debug logs, or copies of objects that live too long.

**Lesson goal:** assemble dependencies in a way that keeps configuration inspectable enough to verify, without letting secrets accidentally appear in logs, exceptions, or object graphs that do not need to know them.

After this lesson, you will be able to:

1. Distinguish ordinary configuration from **secrets** and identify where contact with secrets is permitted.
2. Design configuration objects that do not expose secrets via `toString()`, string concatenation, or exceptions.
3. Handle configuration errors using **stable error codes and safe messages**, without echoing input values that may contain secrets.
4. Write a plain Java composition root to create secrets, inject adapters, and manage secret lifecycles.
5. Test common leak vectors and recognize the limitations of `char[]`, redaction, DI containers, and resource allocation mechanisms.

## 2. Threat Model: Where Do Secrets Flow?

Suppose a payment application needs a `PaymentGateway`. Its configuration includes an HTTPS endpoint, a timeout, and an API token.

```text
Configuration source                   Composition root
(configuration/secret manager)               |
          |                                  | validate, select adapter
          | regular values + secret          v
          +--------------------------> GatewaySettings
                                              |
                                              v
                                       PaymentGateway
                                              |
                                              v
                                        CheckoutService
                                              |
                                        business call
```

Not every component in the diagram needs to see all three values:

- `CheckoutService` needs only the `PaymentGateway` contract; it **does not need to know** the token or how the token is read.
- The `PaymentGateway` adapter needs credentials to call the external system; access to the token should be restricted to the adapter or a trusted credential provider.
- The composition root needs to know *how to supply* the credential to the adapter and *who owns* its lifecycle.
- Logging, controllers, and monitoring tools need only safe operational information: configuration status, error codes, correlation IDs, and processing results—**never the token value**.

A useful principle is to **minimize the number of copies and places that know a secret**. When a secret appears in fewer objects, fewer methods, and fewer outputs, the exposure surface is generally easier to control.

### 2.1. Data Categories to Distinguish

| Data | Is It a Secret? | How to Handle It |
| --- | --- | --- |
| Timeout, retry count, feature flag name | Usually no | Can be logged when useful, though still check for sensitive system metadata. |
| Environment variable name `PAYMENT_API_TOKEN` | Key name, not secret value | Can appear in a `CONFIG_MISSING` error; never print the key's value. |
| API token value, password, private key | Yes | Keep out of logs, `toString`, exceptions, URLs, and responses. |
| Internal endpoint, hostname, tenant ID, request payload | Possibly sensitive depending on system | Log only approved fields; do not assume all metadata is public. |
| Session cookie, `Authorization` header | Yes | Avoid logging raw headers or request dumps; restrict handling sites. |

**Do not define security solely by field name.** A string named `url` can contain `?token=...`, an error message can embed a password, and a `headers` value can hold credentials even though the field is not named `secret`.

## 3. Design Mistakes That Easily Leak Secrets

### 3.1. Auto-Generating `toString()` for All Fields

A common mistake:

```java
// Do not use this kind of record to store String secrets.
record UnsafeGatewayConfig(String endpoint, String apiToken) {}

// Auto-generated toString() will include the apiToken value.
System.out.println(config);
```

Similarly, a `toString` generator, reflection-based logger, serialization library, or annotation creating getters for every field can inadvertently expose credentials. For objects holding secrets, **explicitly design their API and log representation**. Making a field `private` does not stop methods on the class itself or privileged inspection tools from exposing the data.

### 3.2. Including Input Values in Error Messages

```java
// Wrong: if rawUrl contains a token, the error message also contains the token.
throw new IllegalArgumentException("Invalid endpoint: " + rawUrl);
```

The risk is not limited to messages you write yourself. A URI parser or HTTP client library can also place **the raw input** inside `getMessage()`, `toString()`, or a nested cause. Calling `logger.error("Startup failed", exception)` can send the entire cause chain and request URL into logs.

**Solution:** at the configuration boundary, map errors that might carry sensitive data to **safe error codes and descriptions**, such as `INVALID_PAYMENT_ENDPOINT`. Do not automatically append raw input or unvetted causes to outgoing error messages.

### 3.3. Putting Secrets in URLs or Command Lines

```text
https://payments.example.invalid/charge?api_key=SECRET_VALUE
```

URLs can show up in access logs, proxy logs, tracing systems, browser history, or exceptions. Where APIs support it, place credentials in a dedicated authentication mechanism—typically a service-standard header over TLS with a properly configured client. Do not put secrets in query strings or paths when safer options exist.

Likewise, passing secrets via command-line arguments can leave them in shell history or process listings. Use a secret manager, runtime identity allocation, or an access-controlled configuration channel whenever possible.

### 3.4. Using Secret Defaults Inside Constructors

```java
// Wrong: dependency is created covertly with hard-coded credentials.
PaymentGateway() {
    this.client = new RemoteClient("hard-coded-secret");
}
```

The snippet above illustrates the mistake; the classes are not real APIs. Hard-coded credentials, even "temporary" ones, easily get committed to repositories or packaged into artifacts. Nor should business constructors call `System.getenv` themselves to find credentials: dependencies become hidden, tests are hard to isolate, and business classes learn about deployment environments.

## 4. Designing Safer Configuration Objects

A payment configuration can be split into:

- **Non-secret configuration:** endpoint, timeout, operating mode. These fields still require validation, and not every field belongs in logs.
- **Secret-holding object:** exposes the value only to the adapter that genuinely needs it, without arbitrary value-printing methods.
- **Business service:** receives only `PaymentGateway`, not `GatewaySettings` or `SecretChars` unless needed.

This lesson uses a `SecretChars` wrapper around `char[]`. It supports defensive copying, a non-leaking `toString()` representation, and clearing its internal array on close. **This is risk reduction, not a guarantee that secrets are wiped from every region of Java memory.**

### 4.1. Why Is `char[]` Not an Absolute Solution?

`String` is immutable: once created, code has no reliable API to overwrite the memory holding its contents. `char[]` lets the application overwrite elements via `Arrays.fill`, yet:

- Configuration sources such as `System.getenv` typically return a `String` that already exists in memory.
- When converting `char[]` to `String`, encoding to bytes, passing to HTTP libraries, or making copies, the data can exist in other places.
- JVM/GC, runtimes, libraries, and heap dumps can retain copies or traces; one cannot promise "guaranteed removal of every trace."
- Mutable `char[]` adds requirements around ownership, thread safety, and closing timing.

Therefore, prioritize **minimizing lifetime and copy count**, avoiding unnecessary `String` creation, not logging, using secure protocols, and managing access permissions. Clearing `char[]` is a supplemental measure with limits.

## 5. Plain Java Example: Redacted Configuration and Explicit Injection

The example below runs without a DI container or network. It uses **a synthetic dummy token, not a real credential**, to demonstrate passing through an adapter, clearing temporary arrays, and keeping secrets out of outputs.

Save everything into `SafeConfigurationDemo.java`:

```java
import java.net.URI;
import java.net.URISyntaxException;
import java.util.Arrays;
import java.util.Objects;

// Minimal wrapper for a secret owned by the composition root.
// Not intended as an absolute memory-protection mechanism.
final class SecretChars implements AutoCloseable {
    private char[] value;

    SecretChars(char[] source) {
        Objects.requireNonNull(source, "source");
        if (source.length == 0) {
            throw new IllegalArgumentException(
                    "Credential must not be empty");
        }
        // Do not retain a reference to the caller's mutable array.
        this.value = source.clone();
    }

    synchronized char[] copy() {
        if (value == null) {
            throw new IllegalStateException(
                    "Credential is no longer valid");
        }
        return value.clone();
    }

    @Override
    public synchronized void close() {
        if (value != null) {
            Arrays.fill(value, '\0');
            value = null;
        }
    }

    @Override
    public String toString() {
        return "[REDACTED]";
    }
}

// Do not use a record whose auto-generated toString could leak data.
final class GatewaySettings {
    private final URI endpoint;
    private final int timeoutMillis;
    private final SecretChars credential;

    private GatewaySettings(URI endpoint, int timeoutMillis,
                            SecretChars credential) {
        this.endpoint = endpoint;
        this.timeoutMillis = timeoutMillis;
        this.credential = credential;
    }

    static GatewaySettings create(String rawEndpoint, int timeoutMillis,
                                  SecretChars credential) {
        Objects.requireNonNull(credential, "credential");

        if (rawEndpoint == null || rawEndpoint.trim().isEmpty()) {
            throw new IllegalArgumentException(
                    "INVALID_PAYMENT_ENDPOINT");
        }

        URI endpoint;
        try {
            endpoint = new URI(rawEndpoint);
        } catch (URISyntaxException invalid) {
            // Do not attach rawEndpoint or invalid as cause:
            // library exceptions may contain the original input.
            throw new IllegalArgumentException(
                    "INVALID_PAYMENT_ENDPOINT");
        }

        if (!"https".equalsIgnoreCase(endpoint.getScheme())
                || endpoint.getHost() == null
                || endpoint.getRawUserInfo() != null
                || endpoint.getRawQuery() != null
                || endpoint.getRawFragment() != null) {
            throw new IllegalArgumentException(
                    "INVALID_PAYMENT_ENDPOINT");
        }
        if (timeoutMillis < 100 || timeoutMillis > 10_000) {
            throw new IllegalArgumentException(
                    "INVALID_PAYMENT_TIMEOUT");
        }

        return new GatewaySettings(
                endpoint, timeoutMillis, credential);
    }

    // Expose required values only to the trusted adapter.
    URI endpoint() {
        return endpoint;
    }

    int timeoutMillis() {
        return timeoutMillis;
    }

    SecretChars credential() {
        return credential;
    }

    @Override
    public String toString() {
        // Do not print the full endpoint: paths can sometimes be sensitive too.
        return "GatewaySettings{endpoint=[CONFIGURED], timeoutMs="
                + timeoutMillis + ", credential=[REDACTED]}";
    }
}

// Business contract: does not allow the service to see the credential.
interface PaymentGateway {
    void authorize(String orderRef, long amountVnd);
}

// DEMO adapter: no network connections, no real payments.
// A real adapter must use TLS and an appropriate authentication mechanism.
final class DemoPaymentGateway implements PaymentGateway {
    private final GatewaySettings settings;

    DemoPaymentGateway(GatewaySettings settings) {
        this.settings = Objects.requireNonNull(settings, "settings");
    }

    @Override
    public void authorize(String orderRef, long amountVnd) {
        if (orderRef == null || orderRef.trim().isEmpty()
                || amountVnd <= 0) {
            throw new IllegalArgumentException(
                    "INVALID_PAYMENT_REQUEST");
        }

        char[] temporaryCopy = settings.credential().copy();
        try {
            // Simulates the adapter obtaining the credential to authenticate.
            // DO NOT log temporaryCopy, and DO NOT store it in a field.
            if (temporaryCopy.length == 0) {
                throw new IllegalStateException(
                        "PAYMENT_CREDENTIAL_UNAVAILABLE");
            }
            System.out.println("DEMO_AUTHORIZATION_OK");
        } finally {
            Arrays.fill(temporaryCopy, '\0');
        }
    }
}

final class CheckoutService {
    private final PaymentGateway gateway;

    CheckoutService(PaymentGateway gateway) {
        this.gateway = Objects.requireNonNull(gateway, "gateway");
    }

    void pay(String orderRef, long amountVnd) {
        gateway.authorize(orderRef, amountVnd);
    }
}

public class SafeConfigurationDemo {
    public static void main(String[] args) {
        // Array of X characters is dummy demo data only;
        // never put real credentials in source code.
        char[] dummyInput = new char[12];
        Arrays.fill(dummyInput, 'X');

        try (SecretChars credential = new SecretChars(dummyInput)) {
            GatewaySettings settings = GatewaySettings.create(
                    "https://payments.example.invalid/v1",
                    1_500,
                    credential);

            // Composition root: build adapter and inject via constructor.
            PaymentGateway gateway = new DemoPaymentGateway(settings);
            CheckoutService checkout = new CheckoutService(gateway);

            System.out.println(settings);
            checkout.pay("ORDER-DEMO", 120_000);
        } finally {
            // Caller also wipes the input copy it owns.
            Arrays.fill(dummyInput, '\0');
        }
    }
}
```

Compile and run:

```bash
javac SafeConfigurationDemo.java
java SafeConfigurationDemo
```

Expected output:

```text
GatewaySettings{endpoint=[CONFIGURED], timeoutMs=1500, credential=[REDACTED]}
DEMO_AUTHORIZATION_OK
```

### 5.1. How Does the Composition Root Protect the Secret?

`SafeConfigurationDemo.main` creates the dummy token, constructs `SecretChars`, and passes it into `GatewaySettings` and `DemoPaymentGateway`. `CheckoutService` receives only `PaymentGateway`: the business class cannot accidentally call `System.getenv("PAYMENT_API_TOKEN")` or log the token via one of its own fields.

`GatewaySettings.toString()` intentionally prints only a configured marker, the timeout, and the `[REDACTED]` placeholder. It **does not print the full URL** and does not call `credential.copy()`. `GatewaySettings.create` validates the endpoint and timeout, rejects URIs with userinfo/query/fragment, and returns a fixed error code on invalid URIs; the parser error is not preserved as a cause so raw input is not echoed.

`DemoPaymentGateway` takes a **temporary copy** of the token when needed and overwrites the copy in `finally`. The composition root closes `SecretChars` once the demo session finishes. A real adapter must send the token to an authorized service over an appropriate protocol; **do not copy the demo adapter's console print into a real payment implementation**.

**Ownership boundary:** in the example, `GatewaySettings` and `DemoPaymentGateway` *borrow* `SecretChars`; the composition root owns and closes it. They do not close the secret themselves because premature closing could disrupt other components sharing it. In an application with concurrent requests, the root must **stop accepting new work and finish in-flight requests before closing credentials**. The flags and methods in the example are not a concurrent graceful shutdown mechanism.

### 5.2. Limitations of the Security Example

- `char[]` does not prove the token is absent from the heap, because the runtime and libraries may create copies.
- A safe `SecretChars.toString()` does not guarantee every serializer, debugger, logger, or memory dump is safe.
- Rejecting query/fragment/userinfo reduces one risk class, but **cannot detect secrets embedded in URL paths or other metadata**. Endpoints must come from trusted configuration with proper destination controls.
- The demo adapter performs no real HTTP calls; production requires endpoint verification, TLS, timeouts, access restrictions, response handling, and contract-compliant retry/idempotency.
- Do not turn `SecretChars` into a "secret store" from which every component may call `copy()`. In production, narrow access down to the adapter class authorized to use the credential.

## 6. Loading Secrets from the Environment Without Logging Values

The example above uses a dummy token so it always runs. In a real application, the composition root can use a secret manager or the platform's credential provisioning mechanism. In simple cases, it can read an environment variable:

```java
// Illustrative bootstrap helper. SecretChars is defined in Section 5.
static SecretChars loadCredentialFromEnvironment() {
    String raw = System.getenv("PAYMENT_API_TOKEN");
    if (raw == null || raw.isEmpty()) {
        // Report only the missing key NAME, never print a value.
        throw new IllegalStateException(
                "CONFIG_MISSING: PAYMENT_API_TOKEN");
    }

    char[] temporary = raw.toCharArray();
    try {
        return new SecretChars(temporary);
    } finally {
        Arrays.fill(temporary, '\0');
    }
}
```

When using this helper, the root is responsible for closing `SecretChars` at the right time. **Do not** add `System.out.println(raw)`, `logger.debug("env={}", System.getenv())`, or append `raw` to exceptions.

**Note:** `System.getenv` returns a `String`; wiping `temporary` **does not erase** the `raw` string or the value in the process environment. Environment variables can also be exposed via operational tooling, crash dumps, or misconfigured permissions. For sensitive systems, prefer secret managers/identity-based access, least privilege, and rotation plans; environment variables remain a provisioning channel with trade-offs, not an absolute security control.

### 6.1. Do Not Create a Default Secret When Configuration Is Missing

Avoid this pattern:

```java
// Anti-pattern: masking missing configuration with a fixed value.
String token = System.getenv("PAYMENT_API_TOKEN");
if (token == null) {
    token = "demo-token";
}
```

If a token is a mandatory dependency in production, a missing token must be a **clear configuration error before accepting requests**. When a legitimate demo mode exists, the composition root should select the demo adapter **explicitly** based on validated environment configuration rather than silently switching from real payments to fake mode.

### 6.2. Watch Failure Timing with Factories/Providers

If the composition root passes a `CredentialProvider` and loads the token only on the first request, a missing or unauthorized secret failure surfaces **at usage time** instead of startup. Lazy initialization does not make configuration safer; it only shifts when the problem appears.

For core dependencies required for the application to function properly, verify credentials/access permissions before reporting READY if operational policy requires it. For rotatable credentials, a provider is a suitable abstraction if it manages expiration, refresh, and safe copy issuance; do not let every service call the secret manager directly.

## 7. Designing Error Messages Not to Echo Secrets

Distinguish **errors intended for users/API consumers** from **diagnostics intended for internal operations**. Both must still avoid containing secrets, including in cause chains or unvetted metadata.

### 7.1. From Untrusted Input to Safe Error Codes

One approach at the configuration boundary:

```java
// Do not print rawEndpoint; do not retain unvetted parser exceptions
// as causes because their messages may contain input holding secrets.
try {
    URI endpoint = new URI(rawEndpoint);
    // Continue checking scheme, host, userinfo, query...
} catch (URISyntaxException badInput) {
    throw new IllegalArgumentException(
            "INVALID_PAYMENT_ENDPOINT");
}
```

Retaining explicit error codes tells operators **which category of configuration failed** without seeing credentials or dangerous URLs. You can attach a correlation ID and remediation guidance containing no sensitive data.

In a large system, do not strip all causes from every exception by default. Instead, **classify at the boundary**: forward only exceptions and metadata known to be safe; for library errors that may embed secret input, map them to new safe errors and send only vetted information to telemetry. Diagnosability must be balanced with leak prevention.

### 7.2. Examples of Messages to Avoid and Prefer

| Context | Unsafe | Safer |
| --- | --- | --- |
| Missing token | `PAYMENT_API_TOKEN=<value>` or dumping full env | `CONFIG_MISSING: PAYMENT_API_TOKEN` |
| Invalid URI | `Bad URL: https://...?token=...` | `INVALID_PAYMENT_ENDPOINT` |
| HTTP auth failure | Logging the entire `Authorization` header | `PAYMENT_AUTH_FAILED`, allowed status code, request correlation ID |
| Startup failure | `logger.error("Config: " + config)` when `toString()` prints secret | `CONFIG_STARTUP_FAILED` with selectively logged safe fields |
| API response | Returning `exception.getMessage()` verbatim | Public error code, generic message, and internal lookup ID |
| Tracing | Storing full URL strings and all HTTP headers | Store only scheme/operation name or policy-scrubbed tags |

**Do not put secrets into metric labels, span attributes, MDC, tracing query parameters, or audit payloads.** Those are also places where data is stored and accessed, even if they are not called "logs."

### 7.3. Allowlist-Based Redaction Beats Patching Strings After Leakage

A regex filter at the end of a logging pipeline can miss tokens in a new format, tokens inside nested exceptions, URL encodings, or differently serialized metadata. Rather than relying solely on "replace any string containing the word password":

1. Log only predefined **allowed fields** such as `errorCode`, `operation`, `correlationId`, and `durationMs`.
2. Never pass objects containing secrets directly into loggers/serializers.
3. Separate public messages from vetted internal diagnostics.
4. Add log-infrastructure redaction as a **second line of defense**, not as the sole safeguard.
5. Test both success and failure paths, including nested exceptions, invalid URLs, and external client failures.

If you must log configuration state, log `credentialConfigured=true` or a safe configuration version ID—never the credential or a homemade hash of it. A hash of a token can still be sensitive or allow correlation, so do not log it merely because it is "not plaintext."

## 8. Plain Java Testing: No Secrets Leaked in Outputs and Exceptions

We test common leak paths even **without calling a real payment service**. Create `SafeConfigurationTest.java` alongside `SafeConfigurationDemo.java`:

```java
import java.util.Arrays;

public class SafeConfigurationTest {
    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        // Test marker only; never use a real token.
        char[] marker = new char[12];
        Arrays.fill(marker, 'Z');
        String markerText = new String(marker);
        SecretChars secret = new SecretChars(marker);

        // Wiping original input must not corrupt the injected copy.
        Arrays.fill(marker, '\0');
        char[] copied = secret.copy();
        check(markerText.equals(new String(copied)),
                "Did not defensively copy secret data");
        Arrays.fill(copied, '\0');

        GatewaySettings settings = GatewaySettings.create(
                "https://payments.example.invalid/v1",
                2_000,
                secret);

        check(!secret.toString().contains(markerText),
                "SecretChars.toString leaked credential");
        check(!settings.toString().contains(markerText),
                "GatewaySettings.toString leaked credential");
        check(!settings.toString().contains(
                "payments.example.invalid/v1"),
                "GatewaySettings.toString printed full endpoint");

        // URL with secret in query must be rejected;
        // message and cause must not echo input.
        boolean rejectedQuery = false;
        try {
            GatewaySettings.create(
                    "https://payments.example.invalid/"
                    + "?api_token=" + markerText,
                    2_000,
                    secret);
        } catch (IllegalArgumentException expected) {
            rejectedQuery = true;
            check(!expected.getMessage().contains(markerText),
                    "Validation error echoed token");
            check(expected.getCause() == null,
                    "Unvetted cause was retained");
        }
        check(rejectedQuery, "Did not reject secret in query");

        // Parser errors must also be mapped to safe messages.
        boolean rejectedMalformed = false;
        try {
            GatewaySettings.create(
                    "https://bad host.invalid/?api_token=" + markerText,
                    2_000,
                    secret);
        } catch (IllegalArgumentException expected) {
            rejectedMalformed = true;
            check("INVALID_PAYMENT_ENDPOINT".equals(
                    expected.getMessage()),
                    "Parser error was not normalized");
            check(expected.getCause() == null,
                    "Parser error still attached cause");
        }
        check(rejectedMalformed, "Did not reject malformed URI");

        PaymentGateway gateway = new DemoPaymentGateway(settings);
        CheckoutService checkout = new CheckoutService(gateway);
        checkout.pay("TEST-ORDER", 10_000);

        secret.close();
        secret.close(); // By example contract, repeated close does not fail.

        boolean rejectedAfterClose = false;
        try {
            secret.copy();
        } catch (IllegalStateException expected) {
            rejectedAfterClose = true;
            check(!expected.getMessage().contains(markerText),
                    "Use-after-close error contained token");
        }
        check(rejectedAfterClose, "Could still read credential after close");

        System.out.println("PASS");
    }
}
```

Run:

```bash
javac SafeConfigurationDemo.java SafeConfigurationTest.java
java SafeConfigurationTest
```

Expected output:

```text
DEMO_AUTHORIZATION_OK
PASS
```

The test verifies **defensive copying**, `toString()` representations not exposing the marker, URIs with query parameters being rejected, parse errors omitting unvetted input/causes, and secrets no longer yielding copies after `close()`.

**Limitations to understand:** the test does not prove the token is gone from every JVM memory area; `markerText` is created as a `String` solely for testing. Nor does the test capture all logs of real libraries, serialized JSON, distributed tracing, or heap dumps. Production applications require integration tests, log output inspection tests, and real logging configuration.

## 9. Scope, Rotation, and Secret Ownership in the Object Graph

Secrets also have a **lifecycle**, not just a `String` in a config file.

### 9.1. When a Token Lives for the Application's Lifetime

If an API credential is provisioned for the entire process, the composition root can create the credential and pass it to an application-scoped adapter. The root must:

- Ensure work is not accepted before mandatory credentials are present and policy-valid.
- Not close the credential before in-flight requests using it have finished.
- Prevent controllers, domain services, or serializers from directly accessing the credential.
- Maintain a single owner responsible for closing the resource when the same instance is shared.

Do not let each `CheckoutService` call `secret.close()` itself; doing so could invalidate the shared adapter for other requests.

### 9.2. When a Token Must Rotate

If credentials expire, injecting an immutable value once into an adapter and keeping it forever can leave the adapter using an expired token. One option is injecting a **`CredentialProvider`** into the adapter:

```java
// Illustrative contract without a concrete implementation.
interface CredentialProvider {
    // Caller must be defined as the owner of the returned copy.
    char[] acquireCredentialCopy();
}
```

The provider can fetch the current value from a secret manager or a TTL cache, provided you clearly define:

- Under what policy are expired tokens or refresh failures reported?
- Which token version do concurrent requests observe?
- Who wipes the temporary copy and when?
- During shutdown, are any requests still borrowing a token?
- Which token versions or metadata may be logged without exposing sensitive details?

**Never use a singleton to directly hold a user-specific or per-request secret.** Request- or session-scoped tokens must be issued for the proper identity and scope, never written into a shared global registry across users.

### 9.3. Closing a Resource Does Not Revoke the Credential Externally

Calling `SecretChars.close()` only attempts to overwrite the array owned by that object. It **does not revoke the API key on the server**, end issued sessions, delete secret manager entries, or guarantee erasing every copy in the process. Revocation/rotation is a separate action with the credential-issuing service.

## 10. When Using a DI Container, What Else Needs Checking?

A DI container can read configuration, inject secrets into constructors/fields, initialize clients, and invoke lifecycle hooks. Those conveniences do not eliminate data-leak risks:

- A container may print configuration properties, bean details, or binding errors in startup logs; verify and test masking mechanisms for your specific framework.
- `record` types, serializers, auto-generated `toString()`, and debugging tools can still leak secrets if the config type exposes all fields.
- Proxies/providers and lazy initialization can defer missing or expired secret errors until the first request instead of catching them at bootstrap.
- A singleton bean holding a request-scoped credential or user token can leak data between users.
- Application-allocated secrets may **not** be owned by the container for automatic closing; read the lifecycle contract carefully.
- Marking something "sensitive" via annotations or config UI masking does not guarantee every HTTP, logging, and tracing library honors that annotation.

Preserve the architectural invariants from plain Java: **business services receive interfaces**, adapters receive scoped credentials, the composition root owns configuration and lifecycle, and logging outputs only approved fields.

## 11. Pre-Deployment Review Checklist

| Question | How to Verify |
| --- | --- |
| Is the secret committed, hard-coded, or passed via CLI arguments? | Review provisioning and secret management; inspect build/deploy pipelines. |
| Could `toString()`, records, Lombok, or serializers leak sensitive fields? | Test string representations and serialization schemas with a dummy marker. |
| Could URL/config parse errors contain raw input or nested causes? | Pass dummy input containing a marker down error paths; inspect messages and causes passing through loggers. |
| Does the logger dump entire configs, env, or HTTP requests/headers? | Inspect log/trace configs and run integration tests. |
| Do API errors return unvetted `exception.getMessage()`? | Inspect exception mapping, HTTP responses, and correlation IDs. |
| Do business classes read secrets directly? | Check constructor dependencies: they should accept business interfaces, not tokens unless needed. |
| What is the secret's scope, who may copy it, and who closes it? | Document ownership, lifetime, concurrency policy, and cleanup. |
| How are expired/rotated secrets or missing startup credentials handled? | Test fail-fast/readiness, refresh, retry, use-after-close, and shutdown. |
| Could it leak in telemetry, dumps, caches, retry messages, or proxies? | Trace data end-to-end and audit access permissions to operational data. |
| Does the token have least privilege and a revocation mechanism? | Verify granted scopes, TTL, auditing, and rotation/revocation procedures. |

## 12. Practice Exercise

**Scenario:** a notification application uses `NotificationService`, `NotificationGateway`, and `GatewayConfig`. Configuration consists of `endpoint`, `timeout`, `apiKey`, and an optional feature flag. The application runs across multiple instances, handles concurrent requests, and rotates keys periodically.

Complete the following:

1. **Classify the data:** which fields are secrets, which are potentially sensitive metadata, and why should you not print all of `GatewayConfig` by default?
2. **Separate responsibilities:** write the `NotificationService(NotificationGateway gateway)` constructor. Identify where secrets are read and where concrete adapters may be known.
3. **Validate configuration:** design a check for HTTPS endpoint, valid timeout, and mandatory credential without ever returning raw input in exceptions.
4. **Design errors:** propose codes `CONFIG_MISSING`, `INVALID_ENDPOINT`, `GATEWAY_AUTH_FAILED` and safe API responses; describe which metadata may be logged.
5. **Write tests with a dummy marker:** verify `toString()`, nested causes, parser errors, serialization, and response mappers do not leak the marker.
6. **Manage lifecycle:** describe when the root creates, injects, and closes credentials; what must happen so in-flight requests do not have their token closed prematurely?
7. **Rotation:** if the gateway uses expiring tokens, propose a provider interface and synchronization for issuing copies; state the limits of `char[]` in the JVM.
8. **Check the DI container:** when moving wiring to a framework, how will you verify masking, bindings, scopes, and destroy hooks?

**Review hints:** `NotificationService` should receive only `NotificationGateway`. Config and credentials belong at bootstrap or in a trusted provider. Errors for operators/users should use stable codes and approved data, never echoing tokens or unvetted URLs. Dummy-marker tests verify formatting, exceptions, and outputs; real secret managers, HTTP clients, and logging still require integration tests and dedicated security governance.

**Takeaway:** DI clarifies **who creates and who uses dependencies**, yet does not protect secrets by itself. In composition configuration, restrict where credentials are known, keep `toString()`, loggers, URIs, and exceptions from exposing values, validate configuration fail-fast with safe messages, and manage lifecycle/rotation explicitly. Start in plain Java with dummy-marker tests, then verify framework-specific behavior when moving to a DI container.

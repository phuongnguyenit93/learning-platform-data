# Late Initialization Failures Appearing Only on the First Request

In the **DI Diagnostics** chapter of the **Dependency Injection** module, there is a surprising failure mode: **the application reports starting up successfully, yet the very first request to a feature fails**. Logs might contain a missing dependency error, invalid configuration, constructor exception, connection timeout, or a message that no scope is active. Why didn't the error appear at startup?

The answer usually lies in **when a component is created or when a resource is actually used**. With **Dependency Injection (DI)** and **Inversion of Control (IoC)**, wiring configuration may register how to build a dependency up front; the actual object may only be resolved during a `Provider.get()` call, inside a request scope, or along an infrequently hit execution branch. Even when an object is constructed at startup, a JDBC/HTTP client sometimes **does not connect to the external system** until the first command.

This lesson walks through pinpointing the failure boundary, distinguishing *late initialization errors* from *first-use I/O errors*, adding checks at the right time, and practicing in **plain Java**. The goal is not merely forcing every dependency to become an eager singleton. Sound diagnostics must preserve **constructor injection, composition root, scope, lifecycle, and resource ownership**, before considering framework DI container mechanisms.

After this lesson, you will be able to:

- Identify why a dependency is not created/checked when the application starts.
- Distinguish **binding registration**, **dependency resolution**, **constructor invocation**, **resource initialization**, and **actual I/O execution**.
- Trace the path from the first request through providers, factories, proxies, and adapters to the root error.
- Choose appropriate early-detection measures: configuration validation, graph validation, critical dependency initialization, readiness probes, and smoke tests.
- Avoid breaking request scopes or accidentally triggering external services with side effects just to "warm up."
- Write plain Java tests demonstrating late failures, shifting errors to startup when needed, and keeping consumers container-independent.

## 1. What Does "Startup Succeeded" Actually Confirm?

An application may perform various steps during startup:

1. Read configuration variables or config files.
2. Build the container's registry/bindings.
3. Instantiate some eager singletons.
4. Register handlers, routes, and schedulers.
5. Open the HTTP port and begin accepting requests.

Depending on the application, **none of these steps necessarily creates all adapters**, resolves all request-scoped objects, opens every connection, or exercises every business path.

Consider a vehicle booking system:

```text
GET /quotes/{vehicleId}?days=3
    -> QuoteHandler
        -> QuoteService
            -> FareGateway
                -> ExternalFareClient
```

If `QuoteService` only holds a `Supplier<FareGateway>` and calls `get()` only when a quote is requested, the container/root can instantiate `QuoteHandler` and `QuoteService` successfully **even if the `FareGateway` configuration is broken**. The error surfaces when the first request activates that branch.

Three states must be checked separately:

| State | What Is Known | What Is **Not** Yet Guaranteed |
| --- | --- | --- |
| **Container/registry has binding** | There is a rule for supplying a dependency | Constructor/factory ran successfully |
| **Object graph resolved** | Dependencies needed for that graph were provided | Client actually connected, credentials are still valid, external schema is ready |
| **One I/O call succeeded** | One integration path worked at that moment | Every endpoint, every request, every credential, and future calls will succeed |

**Note:** the "first" failure can be **the first request to one endpoint**, **the first request after deploy**, **the first hit of a feature-flag branch**, or **the first use after a request-scoped instance is created**. The entire HTTP server does not necessarily fail on request #1.

## 2. Two Distinct Causes Often Lumped Together

### 2.1. Deferred Construction

In a lazy model:

```java
final class QuoteService {
    private final java.util.function.Supplier<FareGateway> gateway;

    QuoteService(java.util.function.Supplier<FareGateway> gateway) {
        this.gateway = java.util.Objects.requireNonNull(gateway);
    }

    long quote(int days) {
        return gateway.get().totalFor(days);
    }
}
```

`QuoteService` already exists, while `FareGateway` may not exist yet. If the factory inside the supplier throws due to an empty endpoint or missing dependency, the exception occurs **when calling `gateway.get()`**, i.e., after startup.

Other forms of deferred creation include:

- Lazy singletons/beans created only upon first resolution.
- Prototypes/transients created on each request.
- Request/job-scoped beans supplied when the request/job starts.
- Factories opening resources only when a use case calls `open()`.
- Conditional branches accessing a dependency only when a feature flag is enabled.
- Proxies deferring target access or providers fetching targets for the current scope.

### 2.2. Object Created, Yet I/O Happens Only on First Call

An HTTP client may be constructed at startup without **sending any request**. A pool may open connections on demand. An adapter may merely parse a URI or store credentials, failing only on the first call:

```text
Startup:
  new RemoteClient(endpoint, credential)  -> OK
  new QuoteService(remoteClient)          -> OK

First quote:
  remoteClient.fetchPrice(...)            -> timeout / 401 / DNS / TLS error
```

This is a **first-use I/O error**, not necessarily an object construction error. A fix like "resolve every bean at startup" is **insufficient** if the client only connects during `fetchPrice`.

| Observed Signal | Likely Cause | Distinguishing Question |
| --- | --- | --- |
| Stack trace stops in constructor/factory | Deferred dependency initialization failed | Had the factory/constructor ever run at startup? |
| Stack trace stops at `Provider.get()` / proxy resolve | Binding, scope, qualifier, or constructor accessed late | Which key and which scope is the provider resolving? |
| Object constructed fine, error at `execute` / `send` | External connection or protocol used only at runtime | Was any I/O performed before accepting requests? |
| Error only on one route | That route's graph or conditional branch | Do other routes use the exact same dependency? |
| Error on first call, subsequent calls succeed | Warm-up/cache, race, transient resource, or retry | Is there initialization/concurrency state to observe? |
| Error only when two initial requests arrive concurrently | Unsynchronized lazy init or competing resource open/close | Does the factory create two singletons or publish a half-built object? |

## 3. Example Error Path Through the Composition Root

Imagine a root registering a factory without **calling the factory yet**:

```java
// Structural illustration code:
Supplier<FareGateway> fareGateway = () ->
        new RemoteFareGateway(settings); // Constructor has not run yet.

QuoteService service = new QuoteService(fareGateway);
QuoteHandler handler = new QuoteHandler(service);
// Startup can still report OK.
```

When a request arrives:

```mermaid
sequenceDiagram
    participant Host as Composition root
    participant Handler as QuoteHandler
    participant Service as QuoteService
    participant Provider as Supplier / Provider
    participant Client as RemoteFareGateway
    Host->>Provider: Register creation recipe
    Host->>Service: new QuoteService(provider)
    Host->>Handler: new QuoteHandler(service)
    Note over Host,Handler: Startup may succeed
    Handler->>Service: handle quote request
    Service->>Provider: get()
    Provider->>Client: new RemoteFareGateway(settings)
    Client--xProvider: Exception: invalid endpoint
    Provider--xService: Propagate failure
    Service--xHandler: Request fails
```

**Key diagnostic question:** Ask precisely **which component had never been constructed/resolved** before that request. If the service holds a supplier, the existence of handler/service does not prove the supplier's target can be constructed.

If the application uses a DI container, terms like *registration*, *singleton*, *lazy*, *request scope*, *provider*, and *proxy* have framework-specific semantics. Do not assume every container instantiates all singletons at startup or validates all prototypes before serving. The safe approach is inspecting **the actual configuration and concrete resolution path**.

## 4. Collecting Evidence Instead of Guessing from an HTTP 500

When an error happens on the first request, record a short, ordered sequence of events:

1. **When the app began taking traffic:** bootstrap/ready logs and request arrival time.
2. **Route and business branch:** which endpoint, feature flag, or tenant triggered the factory?
3. **Dependency resolution chain:** handler -> service -> provider/factory -> adapter/client.
4. **First failure point in the stack trace:** constructor, provider lookup, init callback, or I/O method?
5. **Root cause:** misconfiguration, missing registration, invalid scope, timeout, or external infrastructure failure?
6. **Post-failure state:** do subsequent requests keep failing, does the factory retry, and were partially created resources cleaned up?

Example **simulated** diagnostic log:

```text
INFO  app.start       graph=quote-api ready=true
INFO  http.request    path=/quotes/CAR-07 days=3
DEBUG di.resolve     key=FareGateway scope=lazy-singleton
ERROR di.create      component=RemoteFareGateway
  Caused by: IllegalArgumentException: Invalid gateway endpoint
ERROR http.response   path=/quotes/CAR-07 status=500
```

This log shows **gateway creation happened while handling the request**. Contrast that with:

```text
INFO  app.start       component=RemoteFareGateway constructed=true
ERROR external.call   operation=fetchFare error=ConnectionTimeout
ERROR http.response   path=/quotes/CAR-07 status=503
```

In the second case, object creation already finished; the error is **failing to reach the external system** while serving the request.

**Never write API keys, access tokens, passwords, Authorization headers, or sensitive payloads** into diagnostic logs. Log **configuration key names, validation states, checked revisions, dependency names, and correlation IDs** instead of secret values. Distinguish HTTP responses returned to clients from internal logs: detailed graph errors and secrets must not leak in responses.

## 5. Complete Java 17 Example: Late Errors and Early Checks

The following example is a **plain Java program**, with no framework or real network calls. `RemoteFareGateway` simulates an adapter needing endpoint/token config. Its constructor validates configuration; `Lazy<T>` creates and caches an object **only when `get()` first succeeds**.

We have:

- `GatewaySettings`: bootstrap configuration data, which can carry invalid values to reproduce bugs.
- `FareGateway`: port required by business code.
- `RemoteFareGateway`: simulated infrastructure implementation.
- `QuoteService`: receives `Supplier<? extends FareGateway>` via **constructor injection**, unaware of how the adapter is created.
- `ApplicationGraph`: composition root creating the supplier and service; provides `verifyCriticalDependencies()` to actively check an essential dependency.
- Plain Java tests: late failure, early failure, happy path, a branch not needing the gateway, and lazy behavior after factory failure.

### 5.1. Source Code

Save everything in `LateInitializationDiagnosticsDemo.java`, using JDK 17 or later:

```java
import java.util.Objects;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;

public class LateInitializationDiagnosticsDemo {
    record GatewaySettings(String endpoint, String token) { }

    @FunctionalInterface
    interface FareGateway {
        long totalFor(int days);
    }

    // Adapter giả lập: chỉ kiểm tra cấu hình; KHÔNG gọi mạng thật.
    static final class RemoteFareGateway implements FareGateway {
        private final GatewaySettings settings;

        RemoteFareGateway(GatewaySettings settings) {
            this.settings = Objects.requireNonNull(settings, "settings");
            if (settings.endpoint() == null
                    || !settings.endpoint().startsWith("https://")) {
                throw new IllegalArgumentException(
                        "Invalid gateway endpoint");
            }
            if (settings.token() == null
                    || settings.token().isBlank()) {
                throw new IllegalArgumentException(
                        "Missing gateway token");
            }
        }

        @Override
        public long totalFor(int days) {
            return Math.multiplyExact(250_000L, days);
        }
    }

    // Lazy đơn giản, cache instance tạo thành công.
    // volatile + synchronized ngăn hai thread cùng tạo instance thành công.
    static final class Lazy<T> implements Supplier<T> {
        private final Supplier<? extends T> factory;
        private volatile T cached;

        Lazy(Supplier<? extends T> factory) {
            this.factory = Objects.requireNonNull(factory, "factory");
        }

        @Override
        public T get() {
            T current = cached;
            if (current != null) {
                return current;
            }
            synchronized (this) {
                current = cached;
                if (current == null) {
                    current = Objects.requireNonNull(
                            factory.get(), "Factory returned null");
                    cached = current;
                }
            }
            return current;
        }
    }

    // Consumer chỉ biết port; provider được inject qua constructor.
    static final class QuoteService {
        private final Supplier<? extends FareGateway> gatewayProvider;

        QuoteService(Supplier<? extends FareGateway> gatewayProvider) {
            this.gatewayProvider = Objects.requireNonNull(
                    gatewayProvider, "gatewayProvider");
        }

        long quote(int days) {
            if (days < 1 || days > 30) {
                throw new IllegalArgumentException(
                        "Days must be between 1 and 30");
            }
            return gatewayProvider.get().totalFor(days);
        }
    }

    // Root có thể dựng graph khi chưa tạo gateway thật.
    static final class ApplicationGraph {
        final Lazy<FareGateway> gateway;
        final QuoteService quotes;

        private ApplicationGraph(
                Lazy<FareGateway> gateway, QuoteService quotes) {
            this.gateway = gateway;
            this.quotes = quotes;
        }

        static ApplicationGraph assemble(GatewaySettings settings) {
            Lazy<FareGateway> gateway = new Lazy<>(
                    () -> new RemoteFareGateway(settings));
            QuoteService quotes = new QuoteService(gateway);
            return new ApplicationGraph(gateway, quotes);
        }

        // Chỉ dùng khi policy muốn kiểm tra dependency này ở startup.
        void verifyCriticalDependencies() {
            gateway.get();
        }
    }

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    // 1. Startup tạo được service, request đầu mới lộ lỗi cấu hình.
    static void testFailureAppearsOnFirstValidRequest() {
        GatewaySettings bad = new GatewaySettings(
                "http://invalid.example", "test-token");
        ApplicationGraph graph = ApplicationGraph.assemble(bad);

        // Graph đã dựng; chưa có RemoteFareGateway.
        check(graph.quotes != null, "Service should be constructed");

        boolean failed = false;
        try {
            graph.quotes.quote(3);
        } catch (IllegalArgumentException error) {
            failed = "Invalid gateway endpoint".equals(
                    error.getMessage());
        }
        check(failed, "Expected deferred initialization failure");
    }

    // 2. Preflight có chủ đích khiến lỗi lộ ra trước khi nhận request.
    static void testPreflightFindsBadSettings() {
        ApplicationGraph graph = ApplicationGraph.assemble(
                new GatewaySettings("bad-url", "test-token"));
        boolean found = false;
        try {
            graph.verifyCriticalDependencies();
        } catch (IllegalArgumentException error) {
            found = "Invalid gateway endpoint".equals(
                    error.getMessage());
        }
        check(found, "Preflight must detect invalid endpoint");
    }

    // 3. Với config hợp lệ, preflight warm cùng một instance.
    static void testSuccessfulGraphReusesGateway() {
        ApplicationGraph graph = ApplicationGraph.assemble(
                new GatewaySettings(
                        "https://fare.example.invalid", "test-token"));
        graph.verifyCriticalDependencies();

        FareGateway first = graph.gateway.get();
        FareGateway second = graph.gateway.get();
        check(first == second, "Gateway should be cached");
        check(graph.quotes.quote(3) == 750_000L,
                "Wrong quote from injected gateway");
    }

    // 4. Request bị reject trước khi chạm gateway có thể không lộ lỗi.
    static void testInvalidRequestDoesNotResolveGateway() {
        AtomicInteger creations = new AtomicInteger();
        Lazy<FareGateway> lazy = new Lazy<>(() -> {
            creations.incrementAndGet();
            throw new IllegalStateException("Gateway initialization failed");
        });
        QuoteService service = new QuoteService(lazy);

        boolean rejected = false;
        try {
            service.quote(0);
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }
        check(rejected && creations.get() == 0,
                "Validation must run before lazy resolution");

        boolean initializedAndFailed = false;
        try {
            service.quote(1);
        } catch (IllegalStateException expected) {
            initializedAndFailed = true;
        }
        check(initializedAndFailed && creations.get() == 1,
                "First valid request should trigger the factory");
    }

    // 5. Chính sách cache của demo: không cache lần tạo thất bại.
    static void testFailedConstructionCanBeRetried() {
        AtomicInteger attempts = new AtomicInteger();
        Lazy<FareGateway> lazy = new Lazy<>(() -> {
            if (attempts.incrementAndGet() == 1) {
                throw new IllegalStateException("temporary failure");
            }
            return days -> 10_000L * days;
        });

        boolean failedOnce = false;
        try {
            lazy.get();
        } catch (IllegalStateException expected) {
            failedOnce = true;
        }
        check(failedOnce, "First factory call should fail");

        FareGateway recovered = lazy.get();
        check(recovered.totalFor(2) == 20_000L,
                "Second factory call should recover");
        check(lazy.get() == recovered && attempts.get() == 2,
                "A successful lazy creation should be cached");
    }

    // 6. Test consumer thuần, không cần container hoặc client thật.
    static void testQuoteServiceWithFakePort() {
        FareGateway fakeGateway = days -> days * 12_000L;
        QuoteService sut = new QuoteService(() -> fakeGateway);
        check(sut.quote(4) == 48_000L,
                "Pure Java constructor injection test failed");
    }

    public static void main(String[] args) {
        testFailureAppearsOnFirstValidRequest();
        testPreflightFindsBadSettings();
        testSuccessfulGraphReusesGateway();
        testInvalidRequestDoesNotResolveGateway();
        testFailedConstructionCanBeRetried();
        testQuoteServiceWithFakePort();
        System.out.println("PASS: 6 late-initialization checks");
    }
}
```

Compile and run:

```bash
javac LateInitializationDiagnosticsDemo.java
java LateInitializationDiagnosticsDemo
```

Expected output:

```text
PASS: 6 late-initialization checks
```

### 5.2. Meaning of Each Test

| Test | State Before Call | What Is Proven |
| --- | --- | --- |
| `testFailureAppearsOnFirstValidRequest` | `ApplicationGraph` and `QuoteService` created | Bad endpoint throws only when supplier first constructs gateway |
| `testPreflightFindsBadSettings` | Root assembled, not yet serving traffic | An **intentional** check can surface config errors at startup |
| `testSuccessfulGraphReusesGateway` | Valid config, root calls preflight | Lazy caches one successfully created instance; consumer uses right port |
| `testInvalidRequestDoesNotResolveGateway` | Factory always throws if invoked | Request validation branch may **not trigger** dependency; error only surfaces on the right branch |
| `testFailedConstructionCanBeRetried` | Factory simulates one failure | In the **specific demo implementation**, failed attempts are not cached, successful ones are |
| `testQuoteServiceWithFakePort` | No SDK or DI container | Consumer can be tested directly with a fake via constructor injection |

**Do not generalize `Lazy`'s behavior in the demo into a universal rule:** containers/frameworks may cache success, cache failures, retry, or swap targets by scope differently. Some tools defer factories without caching objects; `Supplier.get()` does not inherently have singleton semantics.

`RemoteFareGateway` only **validates config and computes a simulated price**, opening no connections. Hence, calling `verifyCriticalDependencies()` in the demo verifies **the ability to construct the adapter from config**, **not** that the actual endpoint is up. In production, a separate connectivity probe is required if readiness requires reaching external services.

## 6. Distinguishing "Config Validation", "Graph Validation", and "Readiness Check"

Calling `resolve` or enabling eager initialization does not solve every first-use failure. There are at least four validation layers with different scopes and costs:

| Layer | What Does It Do? | What It Catches | What It Does Not Guarantee |
| --- | --- | --- | --- |
| **Syntax and config rule checks** | Parse endpoints, ports, timeouts, bounds; check mandatory fields | Missing values, wrong types, malformed URIs | DNS, unexpired credentials, service availability |
| **Registration/object graph validation** | Check required bindings/qualifiers and detect cycles within container capabilities | Missing bindings, ambiguous keys, constructor cycles, some misconfigs | Lazy/request-scoped branches constructed, network I/O working |
| **Critical dependency initialization** | Actually run constructors/factories of needed objects | Constructor errors, internal validation, resources opened on construction | Sub-resources created lazily or network used later |
| **Readiness/integration probe** | Bounded check of an essential connection/service path | Current DNS/TLS/auth/schema/availability issues | Future requests or side-effecting transactions will all succeed |

In real applications, pick validation layers by **necessity**:

- Type errors or missing mandatory config fields can be caught **right at bootstrap**, without waiting for requests.
- Missing bindings or constructor cycles should be detected **before accepting traffic**, if the framework has suitable validation.
- Critical clients can be **initialized or health-checked with timeouts** before reporting ready.
- Non-critical integrations can **degrade** by design rather than marking the entire app unready.

**Do not equate liveness with readiness:** a process can be alive yet unable to serve critical features. Liveness typically answers "does the process need restarting?", while readiness answers "should traffic be routed to this instance?". Operational environments may define probes differently; follow deployment architecture.

## 7. Why Shouldn't Everything Be Forced to Initialize Eagerly?

A hasty reaction is switching every bean to an eager singleton or running a resolve loop for all types at startup. That can:

- **Prolong bootstrap time** by initializing rarely used integrations.
- **Touch unnecessary resources** when only an optional feature is deployed.
- **Violate scope:** request-scoped objects need a request context; creating them outside a request may fail or corrupt request data.
- **Cause side effects:** calling order-creation/email/payment APIs to "warm up" can trigger real business actions.
- **Cause contention** if multiple nodes simultaneously initialize/update resources or run uncoordinated migrations.
- **Mask other failures:** a succeeding constructor does not prove connections open when I/O runs.

The sensible approach is **listing critical dependencies**, knowing when they are created, and choosing **safe, bounded, meaningful** preflights. To test a request-scoped path, use a properly created and closed synthetic request/scope or a smoke test through the entry point; never fabricate a fake scope and store request instances in singletons.

### "Read" Tests Differ from Side-Effecting Tests

| Probe | Example | Caveats |
| --- | --- | --- |
| Local validation | Parse config and build value objects | Usually fast, touches no external systems |
| Connect/read-only | Ping DB, check a health/read-only endpoint | Needs timeouts, quotas, access permissions, error handling |
| Request-scope resolve | Run synthetic request in proper scope | Must clean up context, leak no state post-probe |
| Business write | Create real booking, charge money, emit events | **Never** use as default readiness without isolated test keys and guaranteed cleanup |

Even read-only probes must account for **access permissions, latency, quotas, and reliability of the probed endpoint**. Heavy probes can generate load that destabilizes services.

## 8. Diagnosing by Dependency Kind and Scope

| Dependency | Why Errors May Appear Late | Investigation Path |
| --- | --- | --- |
| **Lazy singleton** | Created only on first usage path | Inspect factory/constructor, log first-resolution timing, check caching order |
| **Prototype/transient** | New object created on every request | Does factory read bad config, cause side effects, or exhaust pools? |
| **Request-scoped bean** | Context exists only inside a request | Is provider called outside request or target cached into a singleton? |
| **Job-scoped dependency** | Created only when first job runs | Does job boundary open scope and close properly on error? |
| **Scoped proxy** | Proxy created early, target fetched on call | Distinguish proxy instance from actual target and active scope |
| **Custom factory/provider** | Code in `open()`/`get()` runs only when needed | Who owns returned instance, who cleans up on init failure? |
| **JDBC connection/pool** | Physical connection opens on demand or first transaction | Validate credentials/schema/connectivity and connection-return contract |
| **HTTP/SDK client** | Constructor only saves config; first request runs DNS/TLS/auth | Check timeouts, URLs, permissions, and exception translation |
| **Feature-flagged component** | Rare code path or toggled on later | Test every valid mode, define rollback/degrade rules |
| **Lazy circular dependency** | Cycle deferred via provider/proxy | Draw complete back-edges and refactor responsibilities, don't just add lazy |

**Note on singletons:** if a singleton must be created only once yet its factory is **not thread-safe**, two concurrent initial requests can create two instances or observe a partially initialized object. The `Lazy<T>` example uses `volatile` and `synchronized` to prevent multiple successful creations inside the wrapper; that is a technical choice of the demo, not a guarantee of every `Supplier` or factory.

## 9. When the Error Lies Inside a Constructor or Initialization Branch

The most useful artifact is usually the **dependency path from entry point to root error**:

```text
QuoteHandler
  -> QuoteService
      -> Supplier<FareGateway>.get()
          -> RemoteFareGateway.<init>()
              -> GatewaySettings.endpoint
                  -> Invalid gateway endpoint
```

Read the stack trace in two layers:

- **Wrapper layer:** the container may report "cannot create bean", "resolution failed", or "invocation exception". This is where the error is re-presented.
- **Root cause:** the underlying exception such as `IllegalArgumentException` on endpoint, `UnknownHostException`, connection error, inactive scope, or missing registration reveals what actually needs fixing.

Do not treat symptoms like "no QuoteHandler bean" when the real cause lies deep in a failing `FareGateway` factory. Also do not blame the network when the stack trace clearly shows an endpoint parsing error occurring **before any I/O**.

### An Ordered Sequence of Diagnostic Questions

1. **Is there a registration for the requested key?** If missing, the bug is in graph configuration.
2. **Which implementation does the registration select?** If the qualifier is wrong, the app may pick the wrong adapter/profile.
3. **Has the factory/constructor run yet?** If not, the app only validated bindings rather than constructing instances.
4. **Does the factory read runtime config different from startup?** If yes, capture revision and check source.
5. **Has the real resource been opened?** If not, an "already constructed" client can still fail on first connect.
6. **Which scope is active?** Are request/job/prototype dependencies resolved at valid boundaries?
7. **Are multiple first requests running concurrently?** Check init races, deadlocks, and failure caching.
8. **On failure, were any half-created resources left behind?** Cleanup belongs to the owner/factory.

These questions aim to **isolate the fault**. Avoid jumping into tweaking profiles, adding retries, or altering global configuration before identifying the failure point.

## 10. Fail Fast or Degrade: Decide by Criticality

Two applications may handle the same error differently:

**Dependency mandatory for core functionality.** If bookings cannot be accepted reliably without a DB connection, the app may need to **stay unready** until connections, migrations, and required schemas are verified.

**Optional dependency.** If a similar-vehicle recommendation service fails while the app can still complete core bookings, recommendations can be isolated and degraded cleanly per policy.

| Question | If "Yes" | Design Direction |
| --- | --- | --- |
| Without the dependency, can the core feature work correctly? | Yes (cannot) | Check early and avoid accepting traffic for that feature when unready |
| Does the dependency serve only an optional feature? | Yes | Can be lazy and degrade intentionally, keeping error monitoring |
| Does the operation have non-reversible side effects? | Yes | Do not use that command as a default warm-up |
| Is the dependency valid only inside request scope? | Yes | Validate via proper scope/safe synthetic request |
| Can configuration change at runtime? | Yes | Validate candidate before publishing, track revision, manage resource replacement |

**Do not turn every initialization failure into infinite retries.** Bad endpoints or missing registrations are configuration bugs that rarely self-heal. External service timeouts may be transient, yet retries require bounded attempts, timeouts, backoff, and idempotency. If caching errors permanently, define explicit recovery or restart policies.

## 11. Minimal Testing So Bugs Do Not Return to Production

To diagnose and guard fixes, maintain multiple test layers, each answering a distinct question:

| Test | Goal | Needs Container / External Source? |
| --- | --- | --- |
| **Config unit test** | Missing URL/token, bad format, out-of-range values rejected | No |
| **Consumer unit test** | `QuoteService` behaves properly with fake `FareGateway` | No |
| **Lazy/factory unit test** | When factory runs, how success/failure caches, any races | No; multithreaded if required |
| **Composition test** | Root/container picks right implementation and resolves critical dependencies | Can be plain Java or container |
| **Request-scope test** | Target created/cleaned in right scope, not retained improperly by singleton | Usually needs framework environment or suitable scope test |
| **Readiness/integration test** | Critical connections can perform safe checks | May need sandbox/test source |
| **First-request smoke test** | First request to each key path works after startup | Needs controlled entry point/test harness |

**Do not mistake "fake tests are green" for "external credentials are valid."** Conversely, a green integration test does not replace unit tests for error branches, validation, and consumer business rules.

### Scripted Bug Reproduction

1. Assemble root with invalid config.
2. Verify **bootstrap still constructs the wrapper** if testing delayed resolution.
3. Send a request traversing the branch that calls the provider; record the exception cause.
4. Enable preflight for critical dependencies; verify the error shifts to startup.
5. Assemble root with valid config; verify the request succeeds.
6. Test a route that does not use the dependency: it should not unintentionally instantiate the gateway.
7. Separate real-client tests: connection, TLS, auth, and responses belong to integration scope.

The example in section 5 implements the first six checks in **plain Java** and intentionally avoids pretending to verify networking.

## 12. Lifecycle and Ownership When Attempting Early Initialization

A preflight can create resources outliving the check itself. If `gateway.get()` opens a client holding sockets or thread pools, specify **who owns** the created instance:

```text
Application root (owner)
    -> Lazy/FareGateway  (application scope)
        -> HTTP client   (shared resource)
            -> per-call request I/O
```

When startup succeeds, the root/container must keep resources alive until shutdown. When startup fails **midway**, the factory/root must clean up already-opened resources. On stop, stop accepting requests, drain in-flight work, and then close clients/pools per contract.

Common bugs from hasty fixes:

- Calling `try (FareGateway gateway = factory.open())` during preflight and **closing it**, while injecting that exact closed instance into the consumer.
- Creating a separate test client to probe, then forgetting to close the test client or creating it with config different from production.
- Retaining a request-scoped session in the singleton root after a synthetic request.
- Closing a pooled connection in a way that breaks the pool or fails to return the lease on time.
- Letting two startup threads instantiate the same resource when the implementation does not support concurrent init.

**Rule:** Preflight must never silently transfer dependency ownership. For `AutoCloseable` resources, state clearly whether the resource is owned by the root/container, or whether each probe owns and closes **its own separate test resource**. Never infer ownership merely from an object being injected.

## 13. Common Wrong Fixes

| Hasty Measure | Why It Fails to Solve Properly | Proper Fix |
| --- | --- | --- |
| "Enable eager on every bean" | Can violate scope, waste resources, cause side effects | Validate/initialize only critical dependencies in suitable scopes |
| "Resolving bean already tested DB" | Connection may open only on the first SQL statement | Use bounded, safe readiness/integration probes |
| "No startup error means config is right" | Provider/lazy may not have invoked factory | Inspect creation timing and dependency resolution paths |
| "First-request error must be network" | Constructor can also fail due to config or binding | Read the stack trace root cause |
| "Retry all errors until it works" | Bad config never self-heals; spikes load or duplicates side effects | Classify errors; bounded retries with deadlines/idempotency where right |
| "Replace `Provider.get()` with singleton field" | Can create wrong scope or hold request instance too long | Redesign scope, factory, and usage timing |
| "Use lazy to hide constructor cycles" | Responsibility cycle remains, error just shifts to runtime | Draw graph and break back-edges via ports/data/orchestrators |
| "Smoke test creates real booking at startup" | Can trigger unintended business transactions | Use read-only/check-only probes or isolated test sandboxes |
| "Log full env for easy debugging" | Leaks credentials and sensitive info | Log key names, revisions, validation status; mask secrets |
| "Factory fails once so keep partial instance" | Incomplete or leaked resource | Publish instance only after creation succeeds; clean up on failure |

## 14. Checklist for Investigating a Production Incident

When receiving a report "just deployed, first request to endpoint X fails", check along this checklist:

- [ ] Identify **route, timestamp, deploy version, config revision, and blast radius**.
- [ ] Collect the full stack trace from the first request, including `cause`/suppressed exceptions, **without leaking secrets**.
- [ ] Trace entry point -> service -> provider/factory/proxy -> adapter/client.
- [ ] Determine whether the binding existed, was resolved, or was merely registered.
- [ ] Determine whether failure happened **in constructor/factory** or **during first I/O**.
- [ ] Check active scope and whether two initial requests instantiated the target concurrently.
- [ ] Compare config used at startup vs. resolution time; avoid unintended runtime config reads.
- [ ] Check cleanup when constructor/factory partially succeeds.
- [ ] Decide if dependency is **mandatory or optional**, and whether it should block readiness.
- [ ] Add tests reproducing the bug and verifying the fix at the right layer.
- [ ] Verify restart/rollout capability, resource ownership, and shutdown behavior.

Only after knowing which layer failed should you select an action: validate config, fix registration, break dependency cycles, adjust scope, add preflight, update retry policy, or remediate external services.

## 15. Practice Exercises

### Exercise 1 — Identifying the Failure Boundary

Given startup logs showing OK while the first `/quotes` request throws `IllegalArgumentException: Invalid gateway endpoint` in `RemoteFareGateway.<init>`. Draw the resolution chain, indicate objects constructed at bootstrap vs. objects created only when the request calls `Provider.get()`. Explain why this error is not yet evidence of a DNS failure.

### Exercise 2 — Selective Fail-Fast

In `LateInitializationDiagnosticsDemo.java`, call `verifyCriticalDependencies()` right after `ApplicationGraph.assemble(...)` inside a separate bootstrap method. With invalid config, verify bootstrap refuses to begin serving requests. With valid config, verify two `get()` calls return the same gateway per the demo's cache policy.

### Exercise 3 — Distinguishing Validation Branches from Lazy Branches

Run `testInvalidRequestDoesNotResolveGateway`. Explain why `quote(0)` does not call the factory while `quote(1)` does. If you ran only validation tests, would you detect the broken gateway?

### Exercise 4 — Not Confusing Resolution with Network Readiness

Suppose `RemoteFareGateway` is replaced with a real client whose constructor **does not connect**. Design a safe `checkConnectivity()` or readiness probe with a timeout that creates no real bookings. Note clearly that proving bean initialization and proving connectivity are two distinct outcomes.

### Exercise 5 — Testing First-Request Concurrency

Have multiple threads concurrently call `Lazy.get()` with a factory incrementing an `AtomicInteger` and returning a valid object type. Verify under `Lazy`'s design that the factory succeeds only once. Next, test a factory throwing on the first call: threads may observe different exceptions depending on call order; explain why an explicit retry policy and error observability are needed.

### Exercise 6 — Checking Request Scope

Suppose `QuoteService` is shared across requests while a provider supplies a `RequestContext`. Explain why calling the provider at startup outside an HTTP request can fail. Design a smoke test inside a **true request scope** and guarantee the context is not retained in a singleton.

### Exercise 7 — Partial Resource Creation Failure

A factory opens a connection pool and then initializes a client, yet the client constructor throws an exception. Propose a `try/catch` cleaning up opened resources, preserving the original exception, and adding close failures as suppressed exceptions. Who is the owner when the graph succeeds?

### Exercise 8 — Operational Policy

A vehicle recommendation feature uses an optional third-party API; payment processing depends on the DB and payment gateway. Classify which dependencies must block readiness and which can be lazy and degrade; explain the risk of using one single "startup success flag" for every feature.

## 16. Self-Check Questions

1. Why does registering a dependency in a container not prove its constructor has run?
2. What is the difference between a late bean-creation failure and a first-use network failure?
3. How can a provider or lazy proxy shift an error from startup to request time?
4. Why can the first request to route A succeed while the first request to route B fails?
5. When should you prefer fail-fast over graceful degradation?
6. Why shouldn't you resolve request-scoped beans outside requests just to check startup?
7. What side effects can a poorly designed health/readiness probe cause?
8. Why does `Supplier.get()` not automatically create new instances or cache singletons?
9. How do you read root causes without exposing sensitive data in logs or HTTP responses?
10. Which plain Java tests prove an error appears late and a fix detects it early?

**Conclusion:** "Application started successfully" does not mean **every dependency has been created, every scope is active, and every external resource is ready**. When an error appears only on the first request, trace exact **resolution timing, constructors, providers/proxies, and first I/O**, then apply configuration checks, graph validation, or readiness probes according to criticality. Keep consumers decoupled from assembly using constructor injection; manage scope, ownership, and shutdown at the composition root/container; use **plain Java** to write error-reproducing tests before bringing solutions into a framework.

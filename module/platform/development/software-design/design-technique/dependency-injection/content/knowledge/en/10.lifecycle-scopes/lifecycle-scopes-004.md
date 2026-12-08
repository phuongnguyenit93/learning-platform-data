# Eager vs. Lazy Creation and Consequences for Error Detection

## 1. When Is a Dependency Created?

When writing **Dependency Injection (DI)** in plain Java, we commonly see constructor injection:

```java
ReceiptGateway gateway = new RemoteReceiptGateway(config);
ReceiptService service = new ReceiptService(gateway);
```

What is easy to overlook is **when** `RemoteReceiptGateway` is created. If it is created right at startup, initialization errors can surface **before the application accepts any requests**. If it is created only the first time the receipt-issuing feature is called, those errors may surface **while serving a request**.

This is a topic in the **Lifecycle and Scopes** group of the **DEPENDENCY_INJECTION** module. The module teaches **Dependency Injection** and **Inversion of Control (IoC)** to separate *using dependencies* from *creating and wiring objects*, while practicing **constructor injection**, the **composition root**, **scope/lifecycle** management, and plain Java testing before moving to a DI container.

Two fundamental strategies:

- **Eager initialization:** create the dependency during wiring/startup, before any business flow needs to use it.
- **Lazy initialization:** defer creating the dependency until the first time an operation actually needs it.

The key point is that **initialization timing affects where errors surface, first-request latency, and which resources are held**. It **does not automatically determine** how many times the dependency is shared or recreated.

| Question | Eager creation | Lazy creation |
| --- | --- | --- |
| When is the dependency created? | Usually during bootstrap / in the composition root. | On the first request that needs it, or at a designated boundary. |
| When are exceptions thrown in the constructor detected? | During startup/wiring. | During the first usage that triggers initialization. |
| Where is the object creation cost paid? | Startup time. | Latency of the first use. |
| Is the object created if the feature is never used? | Yes, if included in the eager path. | Usually no. |
| Does it guarantee external resources are healthy? | **No**; simply creating the object is not enough to prove the external connection works. | **No**; the first use can fail, and resources can also fail later. |
| Does it automatically determine singleton/request/transient? | No. | No. Requires separate caching/creation and scope policies. |

**Running example:** a booking application has a `ReceiptService` responsible for issuing receipts. The service depends on `ReceiptGateway`, which could be an adapter calling an external API. Issuing receipts might be a rarely used feature, yet if it is mandatory in deployment, errors should not stay hidden merely because gateway creation was postponed.

## 2. Eager: Creating in the Composition Root and Detecting Errors Early

With eager creation, the **composition root** selects implementations and constructs objects before handing over execution:

```java
ReceiptConfig config = loadAndValidateConfig();
ReceiptGateway gateway = new RemoteReceiptGateway(config); // Created immediately.
ReceiptService service = new ReceiptService(gateway);
startApplication(service);
```

The functions/types `ReceiptConfig`, `loadAndValidateConfig`, and `startApplication` here only illustrate the idea; the complete example in Section 5 uses self-defined classes so it runs without a framework.

A typical timeline:

```mermaid
flowchart LR
    C["Load and validate config"] --> I["Initialize gateway"]
    I --> W["Inject into ReceiptService"]
    W --> R["Application starts serving"]
    R --> U["First request uses gateway"]
```

If the gateway's constructor throws an exception, the subsequent service creation call will not happen, and the startup code has a chance to report the error **before declaring the system ready**. This is a form of **fail-fast** for conditions that are **actually checked during initialization**.

### When Eager Creation Is Valuable

1. **Critical dependency for core functionality:** if missing it prevents the application from fulfilling its primary functions, catching failures during deployment is usually preferable to having clients hit them.
2. **Need immediate config/wiring verification:** the constructor can validate addresses, required config keys, internal versions, or missing dependency graph elements.
3. **Want to avoid object creation cost on the first request:** preparation work can be performed right at startup.
4. **Operational simplicity:** a clearly failing startup process can be easier to monitor than unexpected errors inside a rarely used code path.

### Limits to Keep in Mind

**Creating an instance early does not mean connecting successfully.** Many HTTP clients, JDBC wrappers, or connection pools are constructed **without actually sending a request or testing the database**. A network error may still appear only on the first method call, even though the object was created eagerly. To know whether an external service is reachable, you must design a connection step, *health check*, or *readiness probe* suited to the requirements. Conversely, a check that passes at startup does not guarantee the network will stay healthy forever.

Eager creation also increases startup time and may hold resources for features that go unused. If a non-critical dependency fails, you must define a clear policy: must the application **shut down**, or can it run in a designed **degraded mode**? Do not assume every adapter failure carries the same severity.

## 3. Lazy: Deferring Initialization and Shifting Error Detection Time

With lazy creation, you can supply a *representative* object (*lazy wrapper*) implementing the same contract as the real dependency. The service holds the wrapper via its constructor; the wrapper creates the real dependency when it receives its first call.

```mermaid
flowchart LR
    ROOT["Composition root"] --> L["LazyReceiptGateway #1"]
    ROOT --> S["ReceiptService #1"]
    S -->|"holds reference"| L
    L -. "Created on first call" .-> REAL["RemoteReceiptGateway #1"]
```

At startup, `ReceiptService` already has a valid `ReceiptGateway` in terms of type and reference, yet the real gateway may **not exist yet**. If creating the real gateway fails, the error surfaces when the wrapper is used.

Timeline:

```mermaid
flowchart LR
    C["Validate basic config"] --> L["Create lazy wrapper"]
    L --> W["Inject into service"]
    W --> R["Application starts serving"]
    R --> U["Call uses gateway"]
    U --> I["Initialize real gateway"]
    I --> CALL["Execute operation"]
```

This has two clear consequences:

- **Benefit:** the application avoids spending time initializing an expensive dependency that users might never need.
- **Trade-off:** the first request bears extra latency; initialization errors move onto the request-handling path, making them harder to spot before the feature is exercised.

**Lazy is not inherently better than eager.** Which to choose depends on the dependency's criticality, initialization cost, latency expectations, error observability, and the system's readiness policy.

### Do Not Equate “Lazy” with “Factory Creating Every Time”

```java
Supplier<ReceiptGateway> factory = () -> new RemoteReceiptGateway(config);
```

`Supplier.get()` here creates a **new object every time it is called**. It is merely a **creation recipe**, not “initialize once when needed and reuse.” If you want **lazy + shared**, you need a mechanism to store (*cache*) the instance after its first creation. If you want **lazy + transient**, you keep the create-every-time behavior. These are two different choices regarding **scope** and must be stated explicitly.

## 4. Three Categories of Errors and When They Can Actually Be Detected

Evaluating eager vs. lazy requires looking at where errors come from. Not every error can be caught at object construction time.

| Error group | Examples | How early can it be detected? | Design implication |
| --- | --- | --- | --- |
| **Invalid static configuration** | Malformed URL, missing required config variable, negative timeout. | Usually **right at bootstrap**, even when using lazy. | Separate loading and **validating config** from creating expensive resources. |
| **Error creating/preparing dependency** | Factory throws an exception, missing required resource at init time, client init fails. | Eager: at bootstrap; lazy: at first activation. | Choose error-handling placement and monitoring matching the feature's importance. |
| **Runtime operational error** | Connection lost after startup, API returns error, timeout, conflicting data. | When **actually invoking business logic**; an earlier probe helps detect issues but cannot guarantee the future. | Needs timeouts, bounded retries, idempotency, transactions, or proper error responses. |

An important rule: **using lazy is no excuse for deferring configuration checks that can run immediately**. You can validate configuration schemas, URL formats, and the presence of required parameters when the application starts while still deferring creation of expensive clients. This reduces startup cost while avoiding obvious configuration errors exploding only when a user clicks a rarely used feature.

## 5. Plain Java Example: Comparing Error Timing

The following example builds a simulated gateway to **directly observe initialization timing**. There is no real HTTP request. The gateway can **deliberately throw a simulated error in its constructor** to compare eager and lazy; thus, the error message in the example is a simulated initialization error, **not proof of a network connection failure**.

Save in a file `Main.java` and run with **JDK 11 or higher**:

```java
import java.net.URI;
import java.util.Objects;
import java.util.function.Supplier;

public class Main {
    interface ReceiptGateway {
        String issue(String bookingId);
    }

    // Cheap configuration validation right at the startup boundary.
    static final class ReceiptConfig {
        private final URI endpoint;
        private final boolean simulateInitFailure;

        ReceiptConfig(String url, boolean simulateInitFailure) {
            URI parsed = URI.create(
                    Objects.requireNonNull(url, "url"));
            if (!"https".equalsIgnoreCase(parsed.getScheme())
                    || parsed.getHost() == null) {
                throw new IllegalArgumentException(
                        "Receipt endpoint must be a valid HTTPS URL");
            }
            this.endpoint = parsed;
            this.simulateInitFailure = simulateInitFailure;
        }
    }

    // Adapter simulating a dependency with a noticeable initialization step.
    static final class RemoteReceiptGateway implements ReceiptGateway {
        private final URI endpoint;

        RemoteReceiptGateway(ReceiptConfig config) {
            Objects.requireNonNull(config, "config");
            System.out.println("Starting real gateway initialization (simulated)");

            if (config.simulateInitFailure) {
                throw new IllegalStateException(
                        "Simulated error during gateway initialization");
            }
            this.endpoint = config.endpoint;
        }

        @Override
        public String issue(String bookingId) {
            // Returns a string only; does not actually call an external API.
            return "Receipt " + bookingId + " via " + endpoint.getHost();
        }
    }

    // Lazy wrapper: creates the real gateway on first use, then reuses it.
    static final class LazyReceiptGateway implements ReceiptGateway {
        private final Supplier<? extends ReceiptGateway> factory;
        private volatile ReceiptGateway delegate;

        LazyReceiptGateway(Supplier<? extends ReceiptGateway> factory) {
            this.factory = Objects.requireNonNull(factory, "factory");
        }

        private ReceiptGateway underlying() {
            ReceiptGateway current = delegate;

            if (current == null) {
                synchronized (this) {
                    current = delegate;
                    if (current == null) {
                        current = Objects.requireNonNull(
                                factory.get(), "factory returned null");
                        delegate = current;
                    }
                }
            }
            return current;
        }

        @Override
        public String issue(String bookingId) {
            return underlying().issue(bookingId);
        }
    }

    // Consumer does not know whether it receives an eager or lazy implementation.
    static final class ReceiptService {
        private final ReceiptGateway gateway;

        ReceiptService(ReceiptGateway gateway) {
            this.gateway = Objects.requireNonNull(gateway, "gateway");
        }

        String issue(String bookingId) {
            if (bookingId == null || bookingId.isBlank()) {
                throw new IllegalArgumentException(
                        "bookingId must not be blank");
            }
            return gateway.issue(bookingId);
        }
    }

    // main() acts as the composition root.
    // args: <eager|lazy> <ok|fail> <use|skip>
    public static void main(String[] args) {
        if (args.length != 3) {
            System.out.println(
                    "Usage: java Main <eager|lazy> <ok|fail> <use|skip>");
            return;
        }

        String mode = args[0];
        String initResult = args[1];
        String action = args[2];

        if (!("eager".equals(mode) || "lazy".equals(mode))) {
            throw new IllegalArgumentException("Unsupported mode");
        }
        if (!("ok".equals(initResult) || "fail".equals(initResult))) {
            throw new IllegalArgumentException("Invalid simulated result");
        }
        if (!("use".equals(action) || "skip".equals(action))) {
            throw new IllegalArgumentException("Invalid action");
        }

        // URL validation always happens early in both modes.
        ReceiptConfig config = new ReceiptConfig(
                "https://receipts.example.test", "fail".equals(initResult));
        Supplier<ReceiptGateway> factory =
                () -> new RemoteReceiptGateway(config);

        ReceiptGateway gateway;
        if ("eager".equals(mode)) {
            gateway = factory.get();
        } else {
            gateway = new LazyReceiptGateway(factory);
        }

        ReceiptService service = new ReceiptService(gateway);
        System.out.println("Wiring completed: " + mode);

        if ("use".equals(action)) {
            System.out.println(service.issue("B-101"));
            System.out.println(service.issue("B-102"));
        } else {
            System.out.println("No receipt issuance requested yet");
        }
    }
}
```

### Running the Scenarios

Compile once:

```bash
javac -encoding UTF-8 Main.java
```

**Scenario A — eager, initialization succeeds, used**

```bash
java Main eager ok use
```

```text
Starting real gateway initialization (simulated)
Wiring completed: eager
Receipt B-101 via receipts.example.test
Receipt B-102 via receipts.example.test
```

Here the real gateway is created **before** `ReceiptService` finishes wiring.

**Scenario B — lazy, initialization succeeds, used**

```bash
java Main lazy ok use
```

```text
Wiring completed: lazy
Starting real gateway initialization (simulated)
Receipt B-101 via receipts.example.test
Receipt B-102 via receipts.example.test
```

The real gateway is created **after** the “Wiring completed” line appears, yet **only once** even though `issue` is called twice.

**Scenario C — eager, initialization error, feature not needed**

```bash
java Main eager fail skip
```

```text
Starting real gateway initialization (simulated)
Exception in thread "main" java.lang.IllegalStateException: Simulated error during gateway initialization
...
```

The application never reaches the “Wiring completed” line, even though the receipt-issuing task would not be used.

**Scenario D — lazy, initialization error, feature not needed**

```bash
java Main lazy fail skip
```

```text
Wiring completed: lazy
No receipt issuance requested yet
```

Because there is no call to the real gateway, the simulated error **has not occurred**. That does not mean the gateway is healthy.

**Scenario E — lazy, initialization error, first use**

```bash
java Main lazy fail use
```

```text
Wiring completed: lazy
Starting real gateway initialization (simulated)
Exception in thread "main" java.lang.IllegalStateException: Simulated error during gateway initialization
...
```

The application completed wiring, yet **the first use** fails. In a real server, the exception must be handled according to the request path's policy; this command-line demo intentionally lets the exception surface to illustrate error timing.

### Why Does the Example Use Both a Factory and a Wrapper?

`Supplier<ReceiptGateway>` only expresses “how to create the gateway.” `LazyReceiptGateway` adds the policy of **calling the factory only when needed and caching one instance**. `ReceiptService` still receives an object implementing the `ReceiptGateway` contract and has no idea it is using a lazy wrapper.

This is **constructor injection**: the service has all required dependencies right after being created. However, **whether the lazy dependency can actually operate successfully** remains untested until it is used. That is a trade-off that must be documented in the design.

## 6. Is Lazy Initialization Safe When Multiple Requests Arrive Simultaneously?

If two threads concurrently call `service.issue(...)` for the first time, both may attempt to initialize the gateway. A naive lazy wrapper:

```java
// Unsafe if multiple threads call concurrently.
if (delegate == null) {
    delegate = factory.get();
}
```

can create **multiple unintended instances**. If the factory opens connections, initializes resources, or registers listeners, the consequences can exceed just object creation cost.

In Section 5's example, `LazyReceiptGateway` uses:

- `volatile delegate` to guarantee visibility and safe reference publication under the Java Memory Model.
- `synchronized (this)` so that during initialization only one thread executes the check and creates the instance.
- A second `delegate == null` check inside `synchronized`, because while one thread waited for the lock, another thread may have already completed initialization.

This aims to **initialize at most one instance upon success** per **wrapper**. If the factory throws an exception, `delegate` remains `null`; a subsequent call can **attempt initialization again**. That is a policy choice in the example, **not a guarantee that retry will succeed**. A real system must clearly decide whether to retry with limits/backoff, cache the failure state, fail permanently, or require operator intervention.

**Initializing the wrapper safely does not mean the real gateway is thread-safe.** If multiple requests share the gateway instance, the implementation's `issue` method must still meet concurrency requirements. You may need a thread-safe client, a pool, or a different scope.

## 7. Separately Testing Creation Timing and Caching in Plain Java

To avoid confusing “supplier created” with “factory invoked,” you can write a test with a counter. Add the following class **outside class `Main`** in the same `Main.java` file from Section 5:

```java
class LazyInitializationTest {
    public static void main(String[] args) {
        java.util.concurrent.atomic.AtomicInteger creations =
                new java.util.concurrent.atomic.AtomicInteger();

        // Declaring the factory does not yet create the real gateway.
        Main.LazyReceiptGateway lazy = new Main.LazyReceiptGateway(() -> {
            creations.incrementAndGet();
            return bookingId -> "fake:" + bookingId;
        });

        Main.ReceiptService service = new Main.ReceiptService(lazy);

        if (creations.get() != 0) {
            throw new AssertionError("Lazy initialized too early");
        }

        if (!"fake:B-1".equals(service.issue("B-1"))) {
            throw new AssertionError("Wrong result on first call");
        }
        if (!"fake:B-2".equals(service.issue("B-2"))) {
            throw new AssertionError("Wrong result on subsequent call");
        }
        if (creations.get() != 1) {
            throw new AssertionError(
                    "Gateway must be created exactly once on success");
        }

        Main.ReceiptGateway failing = new Main.LazyReceiptGateway(() -> {
            throw new IllegalStateException("Simulated failure");
        });

        // Creating the wrapper does not execute the failing factory.
        Main.ReceiptService failingService =
                new Main.ReceiptService(failing);

        boolean failedOnUse = false;
        try {
            failingService.issue("B-3");
        } catch (IllegalStateException expected) {
            failedOnUse = true;
        }
        if (!failedOnUse) {
            throw new AssertionError("Error must appear on first use");
        }

        System.out.println("PASS: lazy creates on time, caches instance, and defers error");
    }
}
```

Run:

```bash
javac -encoding UTF-8 Main.java
java LazyInitializationTest
```

Expected output:

```text
PASS: lazy creates on time, caches instance, and defers error
```

This test verifies the **sequential** behavior of the lazy wrapper. It is not a load test, nor does it prove an external gateway implementation satisfies thread safety. If the code runs inside a multi-threaded server, meaningful concurrency testing must coordinate multiple threads making the first call and check how many times the factory was invoked; tests should also account for a factory that intentionally throws errors.

A separate test should verify that **invalid configuration is rejected early**:

```java
// Inside a test method, for example:
boolean rejected = false;
try {
    new Main.ReceiptConfig("http://insecure.example.test", false);
} catch (IllegalArgumentException expected) {
    rejected = true;
}
if (!rejected) {
    throw new AssertionError("Invalid configuration must be rejected");
}
```

These checks separate two contracts: valid configuration **at bootstrap** and dependency initialization **when needed**.

## 8. Eager/Lazy and Scope Are Two Independent Dimensions

**Creation timing** is not **reuse scope**. They can be combined in several ways:

| Timing | Scope / reuse | Example | Points to watch out for |
| --- | --- | --- | --- |
| Eager | Shared at application scope | Create one `ReceiptGateway` at startup and pass it to multiple services. | Startup pays creation cost; all consumers share one instance. |
| Lazy | Shared at application scope | One shared `LazyReceiptGateway`; real gateway is created on first use and cached. | Latency/errors accumulate on first use; needs thread-safe initialization. |
| Lazy | One instance per request | When a request begins or on first use within it, create a dedicated adapter. | Manage resources and state per request to avoid mixing data across requests. |
| Lazy | One instance per call (*transient*) | Factory is invoked every time a gateway is needed. | Repeated creation cost; no caching unless explicitly designed. |

In plain Java, actual scope depends on **where `new` is placed and which references are reused**. In a DI container, scopes such as singleton, request, and prototype may exist, yet the exact names and initialization timing **depend on the specific container/configuration**. Do not assume “singleton is definitely eager” or “prototype is definitely lazy” without checking the container's specification.

### Example: Same Type, Different Identities

```java
// Share one lazy wrapper across two services.
Main.ReceiptGateway shared = new Main.LazyReceiptGateway(factory);
Main.ReceiptService first = new Main.ReceiptService(shared);
Main.ReceiptService second = new Main.ReceiptService(shared);

// Each service receives its own wrapper and separate cache.
Main.ReceiptService third = new Main.ReceiptService(
        new Main.LazyReceiptGateway(factory));
Main.ReceiptService fourth = new Main.ReceiptService(
        new Main.LazyReceiptGateway(factory));
```

Here `factory` is a `Supplier<Main.ReceiptGateway>` variable assumed to already exist. `first` and `second` have the same wrapper and will share the inner gateway instance **after successful initialization**. `third` and `fourth` have separate wrappers, so each wrapper can create its own gateway unless the factory itself is designed to return a shared instance.

You do not need a DI container to observe this difference: the **object graph** and caching policy themselves determine instance identity.

## 9. Lifecycle and Resources: A Lazy Dependency Might Never Be Created

A dependency holding closeable resources—for example, a dedicated HTTP client, thread pool, or connection pool—needs cleanup. When using eager creation, the composition root knows it created the dependency and can manage closing it at the end of the application's lifecycle.

With lazy creation, there is the added scenario where **the wrapper exists, yet the real dependency was never created**. Closing policy must distinguish:

1. **Not yet initialized:** closing the wrapper must not accidentally trigger creating the client just to close it.
2. **Already initialized:** the real resource must be closed according to proper ownership and order.
3. **Currently in use by a request:** a shared resource should not be closed while other consumers remain active.
4. **Partial initialization failure:** clarify which resources were opened and who is responsible for cleaning them up.

An example might build `LazyCloseableGateway` holding an `AutoCloseable` reference with a semantically proper `close()`. Yet that design requires concurrency coordination among `issue`, `underlying`, and `close`; do not assume simply adding `close()` to a basic wrapper is safe enough. In a real application, the composition root / DI container should manage the overall lifecycle, and business services should not unilaterally close a shared adapter after each request.

In particular, **JVM GC does not replace `close()`** for resources requiring explicit release. And declaring a field `final` neither closes resources nor makes an instance thread-safe when shared.

## 10. Readiness, Fail-Fast, and Application Fault Tolerance Policy

When does a deployment platform mark an application as **ready**? The answer must rest on **its ability to serve committed features**, not merely on `main()` executing a few lines.

### Essential Dependencies

If every request must access `BookingRepository`, the application generally needs to verify **valid configuration, connectivity, or minimum readiness criteria** before receiving traffic. In that case, eager creation and a readiness check can be helpful. Yet a failing probe should not cause an infinite crash loop if the deployment policy cannot handle it; combine monitoring with proper recovery mechanisms.

### Rarely Used Dependencies, Deferrable Features

A `ReceiptGateway` meant only for receipt generation that is not required on every request may be created lazily. Even then, you still need to:

- Validate the gateway's **static configuration** early.
- Define a **maximum wait time** and how to inform the first request if initialization fails.
- Define a **degraded mode** if the gateway is unavailable.
- Have metrics/logs for **initialization errors**, creation duration, attempt counts, and first-request latency.
- Establish a bounded retry or re-initialization policy so concurrent requests do not trigger a connection storm.

A **readiness probe** might run a dedicated health-check operation, yet with lazy creation that can **actively initialize the dependency early**, losing the deferral benefit. That is not a contradiction: it is a deliberate operational choice. If the feature must always be ready before taking traffic, accepting the warm-up cost is reasonable.

### Three Distinct Milestones to Read Separately

```text
T0: Application configuration is loaded/validated.
T1: Minimum object graph is wired.
T2: Real dependency is initialized and/or health-checked.
T3: A real business operation has succeeded.
```

With eager creation, `T2` may happen before `T1` completes. With lazy creation, `T2` may happen after `T1`. Never assume `T1` equals `T2` or `T3`. Separating these milestones prevents mistaking startup completion for business readiness.

## 11. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| “Constructor injection means every dependency is already truly initialized.” | With a lazy wrapper, the consumer holds a reference while the real adapter does not yet exist. | Separate the injection contract from the internal initialization state of the dependency. |
| “Being eager guarantees catching lost connectivity.” | A client's constructor may not open connections yet. | Design appropriate readiness checks; do not infer health from `new`. |
| “Lazy guarantees the application is healthy if startup succeeds.” | First-use errors appear after traffic is already being accepted. | Clarify feature criticality and error-response policy. |
| “`Supplier.get()` automatically caches a singleton.” | An object-creating lambda runs anew on every call. | Use a caching wrapper or a factory with a specific lifecycle contract. |
| “A lazy singleton is automatically thread-safe across threads.” | Multiple threads may create instances concurrently and cause duplicate side effects. | Synchronize initialization, publish references safely, and test concurrency. |
| “If the lazy wrapper is thread-safe, the real adapter is safe too.” | Stateful adapters can still race when shared by multiple requests. | Check the adapter's own thread safety or choose an appropriate scope. |
| “Even URL and required-parameter validation can be deferred.” | Obvious config bugs explode only on rarely used features. | Validate cheap conditions right at bootstrap. |
| “First-time init failures will automatically retry properly.” | Without a defined policy, it may retry excessively or never retry. | Explicitly design failure caching, retry/backoff, timeouts, and monitoring. |
| “On shutdown, just call `get()` to fetch and close.” | May spin up new resources while the application is shutting down. | Track whether initialized and close only resources actually created. |
| “The DI container automatically selects the best strategy.” | The container merely enforces declared or default scopes/strategies. | Design contracts, readiness, and lifecycle before configuring the container. |

## 12. Practice Exercises and Self-Check

**Exercise 1 — Predict log order.** Using `Main.java` from Section 5, predict the log lines when running `eager ok skip`, `lazy ok skip`, `eager fail use`, and `lazy fail use`. Which case runs the real constructor even with no requests? Which case prints “Wiring completed” before the error?

**Exercise 2 — Separate validation from initialization.** Try changing the URL of `ReceiptConfig` to `http://receipts.example.test`. What happens in both eager and lazy modes? Why is this better than placing the scheme check inside `RemoteReceiptGateway` when the URL can be validated right away?

**Exercise 3 — Compare scopes.** Write two `ReceiptService` instances receiving the same `LazyReceiptGateway`; then write two services receiving two separate wrappers created from the same factory. Draw the nodes and edges before and after the first call. In which case is the real gateway guaranteed by the wrapper's policy to be created only once?

**Exercise 4 — Test deferred failure.** Write a test passing a factory that throws `IllegalStateException` into `LazyReceiptGateway`. Prove that creating the service does not throw, while the first `issue` call does. If a subsequent call attempts creation again, what policy is that? When can that policy cause problems?

**Exercise 5 — Operational choice.** A system has two dependencies: a primary database mandatory for every transaction and a PDF report generation service used only a few times a day. Propose eager/lazy for each dependency, specify what to check at bootstrap, and what to measure/monitor at runtime. Discuss the case where business requirements mandate PDF reports be ready as soon as the application accepts traffic.

### Self-Check Hints

- **Exercise 1:** `eager ok skip` initializes the real gateway, reports completion, and handles no requests; `lazy ok skip` only reports completion without initializing; `eager fail use` throws before wiring finishes; `lazy fail use` reports completion and throws when used.
- **Exercise 2:** both modes throw `IllegalArgumentException` when creating `ReceiptConfig` before choosing eager/lazy. Configuration that can be validated cheaply should be caught early.
- **Exercise 3:** two services sharing one wrapper share its internal cache; two wrappers have independent caches and each may create its own gateway. If the factory actively returns a singleton, the actual outcome can differ, though you should not rely on that hidden assumption.
- **Exercise 4:** the example wrapper does not cache failures, so subsequent calls can **retry**; if the factory is permanently broken, many requests can repeatedly fail and create unnecessary load. Retries, monitoring, and resource protection must be defined.
- **Exercise 5:** an essential database usually needs config validation and a readiness check; a rarely used PDF reporter can be lazy to save startup time, though when product criteria demand constant readiness it should be warmed up/checked beforehand. Both still require runtime error handling.

**Key takeaway:** eager and lazy are decisions about **when to create a dependency**, and do not alter the meaning of the business contract. Eager moves **checked initialization errors** toward bootstrap; lazy moves them to first use and can save startup resources. Combine this choice with **early config validation**, **explicit scope/lifecycle**, **correct concurrency**, **readiness**, and plain Java tests. Those principles remain unchanged when later using a DI container to automate wiring the object graph.

# Validating Configuration and Graph Before Accepting Work

An application may **compile cleanly**, yet still not be fit to handle requests: missing connection URLs, invalid configuration limits, an unsupplied collaborator, or an unavailable external resource. If those errors are discovered only when the first request arrives, users become the ones encountering startup failures.

In **Dependency Injection (DI)**, the *composition root* is where implementations are selected, objects are created, and they are connected into an **object graph**. It is also the right place to run checks **before declaring the application ready to accept work**.

The goal of this lesson in the **Composition Root** chapter is to clarify:

- Validating that **configuration** is valid before instantiating objects that depend on it.
- Checking that the **object graph** is wired with all required collaborators and proper lifecycles.
- Checking **operational readiness** at the right moment before allowing requests or jobs to enter.
- Releasing already-created resources if startup fails partway through.

We will implement this with **constructor injection and plain Java** to understand ordering, ownership, and testability before moving similar mechanisms to a DI container.

> **Important scope note:** A "valid graph" does not guarantee the system will always stay healthy. Startup checks reduce configuration and wiring errors; they do not replace runtime handling for timeouts, dropped connections, business errors, or infrastructure outages.

## 1. Distinguish Three Types of Checks

Though all are referred to as "startup checks," the three groups below answer different questions and have different consequences.

| Check type | Question to answer | Example | Appropriate timing |
|---|---|---|---|
| **Local configuration** | Do declared parameters satisfy syntax and invariants? | `MAX_QUANTITY` is a positive integer, endpoint is a valid URI, app name is non-empty | Right after reading config source, before creating the graph |
| **Dependency graph** | Are required objects provided and wired per contracts? | `OrderService` has `Inventory`, `WorkReceiver` has `OrderService`, no expired connection held past scope | While building the graph in the composition root |
| **External readiness** | Are capabilities genuinely needed to accept work available *right now*? | Verifying database connectivity, initializing pools, or confirming queue consumer registration succeeded | After graph assembly, before opening work-intake gates, per startup policy |

A syntactically valid URL **does not prove** the server at that URL is running. A constructor receiving all matching interfaces **does not prove** implementations point to the right environment. Even when pinging a database succeeds at startup, nothing guarantees subsequent requests will never face network failures.

We should check everything **knowable upfront** as early as possible, while still designing the application to tolerate runtime failures.

### Example of Check Boundaries

For a service needing `Inventory`:

```java
final class OrderService {
    private final Inventory inventory;

    OrderService(Inventory inventory) {
        this.inventory = Objects.requireNonNull(inventory, "inventory");
    }
}
```

`Objects.requireNonNull` validates `OrderService`'s **local invariant**. It makes no network calls and does not check whether the data store responds. If accepting work requires the data store to be ready, the composition root can invoke a separate readiness step. Avoid silently performing I/O inside constructors just to "make sure" a dependency works.

## 2. A Clear Startup Sequence

A basic startup sequence for an application that receives work is:

```text
        Read config source
                │
                ▼
     Parse + local validation
                │  error → do not build graph
                ▼
      Select implementations
                │
                ▼
   Create and wire object graph
                │  error → clean up created parts
                ▼
   Run required readiness checks
                │  error → clean up created parts
                ▼
    Open request / job intake
                │
                ▼
          Process work
                │
                ▼
       Stop accepting work
                │
                ▼
        Release resources
```

The key rule is **do not expose work-intake entry points externally** while the graph is incomplete. For a web server, that may mean not binding listeners yet or not reporting ready status. For a background worker, it may mean not subscribing to a queue or starting the job-polling loop yet.

If a library automatically starts accepting requests immediately upon construction, the composition root must understand that contract and adjust wiring order accordingly. Sometimes *create/configure* and *start* must be separated so requests cannot enter before readiness completes.

## 3. Configuration Validation: Turning Raw Strings into Valid Objects

Environment variables, command-line arguments, and config files usually provide **strings**. You should not pass a raw map of strings throughout business code and have each service parse values itself.

For example, an application accepts two settings:

- `APP_NAME`: display name, must not be blank.
- `MAX_QUANTITY`: maximum quantity allowed per order, must be a positive integer.

An immutable configuration type can enforce all required rules at construction time:

```java
record Settings(String appName, int maxQuantity) {
    Settings {
        if (appName == null || appName.isBlank()) {
            throw new IllegalArgumentException(
                "APP_NAME must not be blank");
        }
        if (maxQuantity <= 0) {
            throw new IllegalArgumentException(
                "MAX_QUANTITY must be positive");
        }
    }

    static Settings from(Map<String, String> raw) {
        Objects.requireNonNull(raw, "raw");

        String amountText = raw.get("MAX_QUANTITY");
        if (amountText == null || amountText.isBlank()) {
            throw new IllegalArgumentException(
                "MAX_QUANTITY is required");
        }

        final int limit;
        try {
            limit = Integer.parseInt(amountText);
        } catch (NumberFormatException error) {
            throw new IllegalArgumentException(
                "MAX_QUANTITY must be an integer", error);
        }
        return new Settings(raw.get("APP_NAME"), limit);
    }
}
```

*This is part of the complete example in Section 5; `Map` and `Objects` imports are required.*

Errors are caught before creating any client or service. Once a valid `Settings` exists, components do not need to know whether `MAX_QUANTITY` came from environment variables, a YAML file, or CLI flags.

If configuration contains passwords or tokens, **never print the entire raw config to logs when reporting validation errors**. Error messages should identify the invalid key and expected value format without exposing secrets. For distributed configurations, also define source precedence and target environments clearly; valid syntax cannot substitute for pointing at the right database or tenant.

## 4. What Does Graph Validation Mean?

In DI, the object graph consists of objects and references between them. For a simple application:

```text
Composition root
      │
      ├── Settings
      │      └── maxQuantity
      │
      ├── Inventory implementation
      │      └── inventory data / resources
      │
      └── OrderService(inventory, maxQuantity)
                      │
                      ▼
              WorkReceiver(orderService)
```

The graph is properly assembled when required components have suitable instances, constructors succeed, and lifecycle constraints are satisfied. You can verify this in several ways:

1. **Compile-time types:** if a constructor requires `Inventory`, callers must pass an argument of that type; missing arguments are Java compile errors.
2. **Runtime constructor invariants:** `Objects.requireNonNull`, config bounds, valid relationships between arguments, non-empty collections when contracts require them.
3. **Graph checks at the composition root:** implementations match configuration, shared/separate instances match intent, no single-transaction connection is trapped inside a singleton.
4. **Building the complete graph:** successfully constructing every entry point the application intends to expose; with a DI container, the equivalent step may be validating registrations or eager bean instantiation.

Constructor injection makes the graph **more explicit** because collaborator requirements appear on constructor signatures. However, Java does not automatically verify that a concrete `Inventory` is configured for the right environment or that a non-thread-safe collaborator is safe to share. The assembler must understand the contracts of each implementation.

### Composition Errors to Recognize

| Symptom | Problem | Needed response |
|---|---|---|
| `new OrderService(null, limit)` | Missing required dependency | Fail immediately at creation |
| Creating a service before its required collaborator exists | Cannot complete constructor call | Assemble from leaf objects up to entry points |
| Two services require each other via constructors | Dependency cycle that is hard or impossible to construct directly | Revisit boundaries and orchestration flow |
| Shared service holds a short-lived transaction connection | Scope/lifecycle mismatch | Inject a factory or fix scoping |
| Two modules use two cache instances when they must share state | Structurally valid graph that violates requirements | Share the exact instance in the composition root |
| Wrapping all dependencies in a `ServiceLocator` | Real dependencies are hidden | Declare required collaborators explicitly |
| Exposing a listener before configuration finishes | Requests may arrive on an unready graph | Keep entry points closed until prerequisites pass |

Not every graph error can be detected by a generic algorithm. A `null`-free graph can still be wrong regarding business rules, target environment, or permissions. Checks must reflect the **invariants the application genuinely requires**.

## 5. Plain Java Example: Accepting Work Only After Readiness

The following example uses Java 17 or later. The application manages a simple `Inventory` and an `OrderService`; `WorkReceiver` represents the work-intake entry point. The composition root validates configuration, builds the graph, performs the readiness check, and only then enables the receiver.

Save all code into `StartupCompositionDemo.java`:

```java
import java.util.Map;
import java.util.Objects;
import java.util.function.Supplier;

public final class StartupCompositionDemo {

    record Settings(String appName, int maxQuantity) {
        Settings {
            if (appName == null || appName.isBlank()) {
                throw new IllegalArgumentException(
                    "APP_NAME must not be blank");
            }
            if (maxQuantity <= 0) {
                throw new IllegalArgumentException(
                    "MAX_QUANTITY must be positive");
            }
        }

        static Settings from(Map<String, String> raw) {
            Objects.requireNonNull(raw, "raw");
            String value = raw.get("MAX_QUANTITY");

            if (value == null || value.isBlank()) {
                throw new IllegalArgumentException(
                    "MAX_QUANTITY is required");
            }

            final int limit;
            try {
                limit = Integer.parseInt(value);
            } catch (NumberFormatException cause) {
                throw new IllegalArgumentException(
                    "MAX_QUANTITY must be an integer", cause);
            }
            return new Settings(raw.get("APP_NAME"), limit);
        }
    }

    // Collaborator with an application-managed lifecycle.
    interface Inventory extends AutoCloseable {
        void verifyReady();
        boolean hasStock(String sku, int quantity);

        @Override
        void close(); // Sample contract: declares no checked exceptions.
    }

    static final class InMemoryInventory implements Inventory {
        private final Map<String, Integer> stocks;
        private boolean closed;

        InMemoryInventory(Map<String, Integer> stocks) {
            this.stocks = Map.copyOf(
                Objects.requireNonNull(stocks, "stocks"));
        }

        @Override
        public void verifyReady() {
            ensureOpen();
            System.out.println("READY inventory");
        }

        @Override
        public boolean hasStock(String sku, int quantity) {
            ensureOpen();
            return stocks.getOrDefault(sku, 0) >= quantity;
        }

        @Override
        public void close() {
            closed = true;
            System.out.println("CLOSE inventory");
        }

        private void ensureOpen() {
            if (closed) {
                throw new IllegalStateException("Inventory is closed");
            }
        }
    }

    // Orchestrates business logic only; does not create Inventory itself.
    static final class OrderService {
        private final Inventory inventory;
        private final int maxQuantity;

        OrderService(Inventory inventory, int maxQuantity) {
            this.inventory = Objects.requireNonNull(
                inventory, "inventory");
            if (maxQuantity <= 0) {
                throw new IllegalArgumentException(
                    "maxQuantity must be positive");
            }
            this.maxQuantity = maxQuantity;
        }

        boolean canAccept(String sku, int quantity) {
            if (sku == null || sku.isBlank()) {
                throw new IllegalArgumentException("sku is required");
            }
            if (quantity <= 0 || quantity > maxQuantity) {
                throw new IllegalArgumentException(
                    "quantity is outside configured limit");
            }
            return inventory.hasStock(sku, quantity);
        }
    }

    // Simulates a small application's HTTP listener / queue consumer.
    static final class WorkReceiver {
        private final OrderService orders;
        private boolean accepting;

        WorkReceiver(OrderService orders) {
            this.orders = Objects.requireNonNull(orders, "orders");
        }

        void beginAccepting() {
            accepting = true;
        }

        String handle(String sku, int quantity) {
            if (!accepting) {
                throw new IllegalStateException(
                    "Application is not ready");
            }
            return orders.canAccept(sku, quantity)
                ? "ACCEPT " + sku
                : "REJECT " + sku;
        }

        void stopAccepting() {
            accepting = false;
        }
    }

    static final class Application implements AutoCloseable {
        private final WorkReceiver receiver;
        private final Inventory inventory;
        private boolean closed;

        Application(WorkReceiver receiver, Inventory inventory) {
            this.receiver = Objects.requireNonNull(receiver);
            this.inventory = Objects.requireNonNull(inventory);
        }

        String handle(String sku, int quantity) {
            if (closed) {
                throw new IllegalStateException(
                    "Application is closed");
            }
            return receiver.handle(sku, quantity);
        }

        @Override
        public void close() {
            if (!closed) {
                closed = true;
                receiver.stopAccepting();
                inventory.close();
            }
        }
    }

    // Composition root: create, wire, verify, and only then expose entry point.
    static Application bootstrap(
            Map<String, String> rawSettings,
            Supplier<Inventory> inventoryFactory) {

        // 1. Fail fast on local configuration errors.
        Settings settings = Settings.from(rawSettings);
        Objects.requireNonNull(
            inventoryFactory, "inventoryFactory");

        // 2. Begin creating resources with clear ownership.
        Inventory inventory = Objects.requireNonNull(
            inventoryFactory.get(), "inventoryFactory result");

        try {
            // 3. Wire object graph using constructor injection.
            OrderService orders = new OrderService(
                inventory, settings.maxQuantity());
            WorkReceiver receiver = new WorkReceiver(orders);

            // 4. Verify required conditions before accepting work.
            inventory.verifyReady();

            // 5. Only after all required steps succeed.
            receiver.beginAccepting();
            System.out.println("STARTED " + settings.appName());
            return new Application(receiver, inventory);

        } catch (RuntimeException | Error failure) {
            // Do not leak created resources if startup fails.
            try {
                inventory.close();
            } catch (RuntimeException | Error closeFailure) {
                failure.addSuppressed(closeFailure);
            }
            throw failure;
        }
    }

    public static void main(String[] args) {
        Map<String, String> config = Map.of(
            "APP_NAME", "order-demo",
            "MAX_QUANTITY", "5"
        );

        Supplier<Inventory> inventoryFactory =
            () -> new InMemoryInventory(Map.of("PEN", 10));

        try (Application app = bootstrap(config, inventoryFactory)) {
            System.out.println(app.handle("PEN", 2));
            System.out.println(app.handle("BOOK", 1));
        }
    }
}
```

Run from the file's directory:

```bash
javac StartupCompositionDemo.java
java StartupCompositionDemo
```

Expected output:

```text
READY inventory
STARTED order-demo
ACCEPT PEN
REJECT BOOK
CLOSE inventory
```

### Reading the Startup Sequence

`Settings.from(...)` runs **before** `inventoryFactory.get()`. Therefore, an invalid `MAX_QUANTITY` is rejected without allocating the `Inventory` resource.

Once `Inventory` exists, the composition root constructs `OrderService` and `WorkReceiver`. Here is the application's graph:

```text
Settings ────────────── maxQuantity ─────┐
                                        ▼
Inventory instance ───────────────► OrderService
    │                                   │
    │ verifyReady()                     ▼
    └────────────────────────────► WorkReceiver
                                         │
                                   beginAccepting()
                                         │
                                         ▼
                                 Application.handle(...)
```

`verifyReady()` is called **after the graph is wired** yet **before the receiver is enabled and before `Application` is returned to the caller**. Thus, on the success path, callers receive only an application that passed the startup checks required by the example.

`Application` owns `Inventory` on the success path, so `try-with-resources` in `main` closes it upon completion. If startup fails after `Inventory` has been created, the `catch` branch in `bootstrap` closes the resource before rethrowing the error. The sample preserves the primary failure and attaches any close failure as a suppressed exception if needed.

**Limitations of the example:** `WorkReceiver.accepting` and `Application.closed` use plain `boolean` fields because the program runs sequentially. A real work-accepting server requires synchronization, thread-safe state design, draining in-flight requests, and proper shutdown ordering. `InMemoryInventory` is just a simple infrastructure fake; `verifyReady()` here does not actually connect over a network.

## 6. Testing Both the Success Path and Startup Failures

One benefit of manual DI is testing the **composition root** itself using a fake factory. You can measure exactly when resources are created, when readiness runs, and when resources close, without a container or server.

Save `StartupCompositionCheck.java` in the same directory as `StartupCompositionDemo.java`:

```java
import java.util.Map;
import java.util.concurrent.atomic.AtomicInteger;

public final class StartupCompositionCheck {
    public static void main(String[] args) {
        AtomicInteger creations = new AtomicInteger();
        AtomicInteger checks = new AtomicInteger();
        AtomicInteger workCalls = new AtomicInteger();
        AtomicInteger closes = new AtomicInteger();

        // Test 1: invalid config must block resource creation.
        try {
            StartupCompositionDemo.bootstrap(
                Map.of("APP_NAME", "demo", "MAX_QUANTITY", "0"),
                () -> {
                    creations.incrementAndGet();
                    throw new AssertionError(
                        "Factory must not be called");
                }
            );
            throw new AssertionError("Expected config error");
        } catch (IllegalArgumentException expected) {
            if (creations.get() != 0) {
                throw new AssertionError(
                    "Resource created before config validation");
            }
        }

        // Test 2: graph becomes ready before accepting work.
        var app = StartupCompositionDemo.bootstrap(
            Map.of("APP_NAME", "demo", "MAX_QUANTITY", "3"),
            () -> {
                creations.incrementAndGet();
                return new StartupCompositionDemo.Inventory() {
                    @Override
                    public void verifyReady() {
                        checks.incrementAndGet();
                    }

                    @Override
                    public boolean hasStock(
                            String sku, int quantity) {
                        if (checks.get() != 1) {
                            throw new AssertionError(
                                "Work arrived before readiness");
                        }
                        workCalls.incrementAndGet();
                        return "PEN".equals(sku) && quantity <= 3;
                    }

                    @Override
                    public void close() {
                        closes.incrementAndGet();
                    }
                };
            }
        );

        if (checks.get() != 1 || workCalls.get() != 0) {
            throw new AssertionError(
                "Unexpected work during startup");
        }

        try (app) {
            if (!"ACCEPT PEN".equals(app.handle("PEN", 2))) {
                throw new AssertionError("Incorrect business result");
            }
        }
        if (workCalls.get() != 1 || closes.get() != 1) {
            throw new AssertionError(
                "Work or shutdown lifecycle incorrect");
        }

        // Test 3: failed readiness must clean up resources.
        try {
            StartupCompositionDemo.bootstrap(
                Map.of("APP_NAME", "demo", "MAX_QUANTITY", "3"),
                () -> {
                    creations.incrementAndGet();
                    return new StartupCompositionDemo.Inventory() {
                        @Override
                        public void verifyReady() {
                            checks.incrementAndGet();
                            throw new IllegalStateException(
                                "inventory unavailable");
                        }

                        @Override
                        public boolean hasStock(
                                String sku, int quantity) {
                            throw new AssertionError(
                                "Must not process work");
                        }

                        @Override
                        public void close() {
                            closes.incrementAndGet();
                        }
                    };
                }
            );
            throw new AssertionError(
                "Expected readiness failure");
        } catch (IllegalStateException expected) {
            if (!"inventory unavailable".equals(
                    expected.getMessage())) {
                throw expected;
            }
        }

        if (creations.get() != 2
                || checks.get() != 2
                || closes.get() != 2
                || workCalls.get() != 1) {
            throw new AssertionError(
                "Startup failure leaked resource or accepted work");
        }

        System.out.println("PASS");
    }
}
```

Run:

```bash
javac StartupCompositionDemo.java StartupCompositionCheck.java
java StartupCompositionCheck
```

Expected output prints `STARTED demo` for the successful startup branch and ends with `PASS`.

The check confirms:

- **Invalid configuration** never triggers the resource-allocating factory.
- **Readiness runs before work**; wiring the graph does not process requests by itself.
- **The success path** closes resources when the application ends.
- **Failed readiness** does not return an `Application` to the caller and still releases created resources.

This is a startup behavior check, not a substitute for integration tests against a real database or broker. In production, health/readiness checks need deadline control and timeout handling to prevent startup from hanging indefinitely.

## 7. What Can the Java Compiler Check vs. What Requires Runtime Checks?

When constructors accept explicit dependencies, the Java compiler eliminates several errors very early:

```java
// Assuming OrderService is already defined:
new OrderService(inventory, 5); // Correct argument types and count.
new OrderService();             // Does not compile if constructor is missing.
```

However, the compiler cannot know:

- Whether `inventory` is `null` at runtime.
- Whether an infrastructure endpoint is configured for the right cluster.
- Whether `MAX_QUANTITY` falls within business-required limits.
- Whether two components share a client according to proper ownership rules.
- Whether a collaborator holds a transaction resource shorter-lived than the service's lifecycle.
- Whether the database will still be reachable when the first request arrives.

Responsibilities divide cleanly:

| Mechanism | What it catches | What it cannot conclude |
|---|---|---|
| Java compiler | Constructor parameter types and counts, syntax, member visibility | Runtime values, network availability |
| Constructor validation | Nulls, bounds, individual object invariants | Infrastructure health over time |
| Composition root | Implementation selection and graph wiring; startup order control | All latent business bugs |
| Readiness check | A set of operational conditions measured at check time | Permanent availability |
| Integration/end-to-end tests | Specific paths through real infrastructure and work interfaces | Every fluctuation in production |

A DI container can help detect missing registrations, scope mismatches, or dependency cycles, **depending on the framework and configuration**. Some beans are lazily initialized, so failures appear only when requested; do not assume "the container started" means every branch's graph has been built and verified.

## 8. Choosing the Right Readiness Policy for Your System

Not every dependent service must be 100% healthy for an application to start running. Distinguish between a **hard dependency** and an **optional/degraded dependency** based on business requirements.

For instance, an ordering system may have:

- Order database: if unreachable, saving orders accurately cannot be guaranteed; likely mandatory before accepting orders.
- Analytics service: if down, the application might still accept orders and log metrics to send later, depending on product policy.
- Speedup cache: if the cache fails yet a safe fallback to the primary data source exists, the app may run in degraded performance mode.

Sample decision table:

| Dependency | Can keep accepting work on failure? | Startup handling |
|---|---|---|
| Mandatory transactional store | Usually no | Do not open intake until ready, or fail startup |
| Telemetry sender | Product-dependent, often yes | Record degraded mode, avoid blocking the entire app if unnecessary |
| Optional cache | Yes, if fallback is designed and tested | Configure fallback and alerting |
| Mandatory key to decrypt data | No, if features require it | Reject or hold related work until key is ready |

These choices must rest on **system commitments**, not on whether a component has an interface or lives in a certain package. A component that is "optional" for one feature may be mandatory for another.

### Startup, Readiness, and Liveness Differ

- **Startup check:** verifies one or more conditions for successful startup. It may reject constructing the application when required config is missing.
- **Readiness:** ability to **accept new work at the current moment**. When a critical dependency drops during runtime, readiness may need to flip so orchestrators stop sending new work.
- **Liveness:** whether the process is still running and able to continue on its own. Do not equate a brief external-dependency blip with a reason to kill and restart the process.

In the plain Java example, `verifyReady()` models only a **one-time startup gate**. It has no periodic health probe and does not reflect runtime state after startup. When scaling up to a web server or container orchestrator, implement readiness/liveness states according to the platform's contract.

### Avoid Turning Readiness into a Business Operation with Side Effects

A connectivity probe should minimize side effects and risk; placing a real order, sending real emails, or charging money just to test readiness is inappropriate. For a database, a simple timed read probe or pool validation is usually better than inserting and deleting business records.

Health checks should also avoid overloading downstream systems when many instances poll frequently. Consider polling frequency, deadlines, access permissions, and sensitive data appearing in logs.

## 9. Partial Startup Failure: Who Cleans Up Resources?

Assembling a graph can allocate multiple resources. Suppose startup proceeds in this order:

```text
1. Create database pool       → succeeded
2. Create HTTP client         → succeeded
3. Register queue consumer    → failed
4. Start HTTP listener        → not run yet
```

If step 3 fails, **the already-opened pool and HTTP client must have a closing path**. The composition root is the right place to centralize ownership and rollback paths on startup failure.

A useful rule is closing owned resources in **reverse order of creation**:

```text
Create: DB pool → HTTP client → queue consumer → listener
Close:  listener → consumer → HTTP client → DB pool
```

If a step fails partway through constructing a single resource, **that resource's factory or constructor** must clean up its own partial internal allocations before reporting failure; callers can only close resources that were returned successfully.

With multiple `AutoCloseable` resources, use `try-with-resources` or a dedicated lifecycle manager. What matters is never double-closing a resource whose ownership moved elsewhere, avoiding shutdown race conditions, and never losing the original exception if cleanup also fails.

A helpful ownership split:

| Component | Who creates? | Who closes? |
|---|---|---|
| Immutable `Settings` | Composition root | No closing needed |
| Pure orchestration `OrderService` | Composition root | No closing needed if it owns no resources |
| Long-lived DB pool/client | Composition root or lifecycle manager | Owner at shutdown |
| Per-request connection/transaction | Factory/transaction boundary | Request scope or unit of work |
| Consumer/listener | Startup coordinator | Shutdown coordinator, after stopping intake |

**Never inject a connection borrowed from transaction A into a singleton service handling multiple requests**, because the connection's scope ends sooner than the service's. Instead, inject a factory/provider or transaction coordinator with a clear contract.

## 10. Business Code Should Not Decide Readiness Itself

A counter-example:

```java
final class OrderService {
    private final Inventory inventory;

    OrderService(Inventory inventory) {
        this.inventory = inventory;
        inventory.verifyReady(); // I/O hidden inside constructor.
    }

    boolean canAccept(String sku, int quantity) {
        return inventory.hasStock(sku, quantity);
    }
}
```

Putting `verifyReady()` inside the constructor ties every `OrderService` instantiation to current infrastructure state, including inside unit tests. If multiple services use `Inventory`, every constructor repeats the probe. Business logic also loses the ability to be wired independently of startup checks.

Another counter-example is calling `inventory.verifyReady()` **on every request** before processing an order, even when the app only needs startup readiness. This adds extra round trips and does not prevent races: the dependency can still fail right after the probe.

A clearer design is:

```java
// In the composition root:
Inventory inventory = createInventory();
OrderService orders = new OrderService(inventory, limit);
WorkReceiver receiver = new WorkReceiver(orders);
inventory.verifyReady();       // Named check governed by policy.
receiver.beginAccepting();     // Open only after check succeeds.
```

This sketch assumes helper methods and variables exist and **does not show cleanup**; the full `bootstrap(...)` in Section 5 includes resource cleanup on failure.

In real systems, `hasStock(...)` operations must still handle runtime infrastructure unavailability. Good readiness coordinates traffic intake; it does not eliminate input validation, transactions, bounded retries, idempotency, or error handling inside use cases.

## 11. When Using a DI Container, Do the Principles Change?

A DI container replaces manual wiring code with configuration, annotations, or conventions, yet **responsibility boundaries stay the same**:

```text
Plain Java:
  parse config → new dependencies → new services → readiness → start

DI container:
  parse/bind config → container builds graph → lifecycle/readiness → start
```

The same questions must still be answered:

1. Which configurations are required? Are they validated before startup?
2. Are required components instantiated eagerly or lazily?
3. Are there dependency cycles or duplicate registrations? How does the container handle them?
4. Is any singleton holding a direct reference to a request-scoped component?
5. Do initialization hooks perform I/O or allocate resources? If a hook fails, how are already-allocated resources cleaned up?
6. When does the server start accepting requests or the consumer start receiving messages?
7. On shutdown, who stops intake and who closes shared resources?

Never pass `ApplicationContext`/`Container` into every business class so they can call `getBean` or `resolve` themselves. When business classes look up collaborators at runtime, they are using the **Service Locator** pattern and hiding real dependencies. Constructor injection keeps contracts inspectable and testable; the container should perform composition within its designated boundary.

## 12. Common Mistakes When Validating Before Accepting Work

| Mistake | Consequence | Better approach |
|---|---|---|
| Validating config only after clients are created | Wastes resource allocation on bad config | Parse and validate locally upfront |
| Reading env vars inside each service | Scattered config, hard to test and keep consistent | Centralize parsing into typed settings |
| Checking `null` and assuming the graph is right | Wrong scope or wrong implementation | Verify contracts, ownership, and sharing needs |
| Binding HTTP ports or subscribing queues too early | Accepting work without a ready graph | Separate graph creation from enabling entry points |
| Probing infrastructure in every constructor | Unpredictable I/O, tests depend on network | Put intentional readiness steps at startup |
| Creating objects without rollback on init failure | Leaked connections, threads, listeners | Track resources and close on failure |
| Swallowing all exceptions and still reporting ready | Turns startup errors into request errors | Classify hard/optional dependencies with clear policies |
| Readiness relies on real sends/charges | Unintended business side effects | Keep checks free of business state mutations |
| Assuming passing startup means zero errors later | Network outages and external state still change | Handle runtime errors and monitor health |
| Logging the entire raw configuration | May expose credentials/tokens | Log only key names and non-sensitive details |

## 13. Practice Exercises

Based on `StartupCompositionDemo`, complete the following in order:

**Exercise 1 — Invalid configuration.** Change `MAX_QUANTITY` to `"abc"`, and then to `"-1"`. Predict at which step the error is thrown and whether `InMemoryInventory` is created. Expected answer: the error occurs inside `Settings.from(...)`, before the factory is invoked.

**Exercise 2 — Readiness failure.** Create an `Inventory` implementation whose `verifyReady()` throws `IllegalStateException` and whose `close()` prints a message. Verify the program does not print `STARTED ...` and does call `close()`. When writing tests, prefer counters to verify call counts rather than relying solely on console output.

**Exercise 3 — Add a required dependency.** `OrderService` needs an `AuditSink` to record accepted orders. Add the interface, an in-memory implementation, update the constructor, and update the composition root. Verify wiring code fails to compile if you forget to supply the new collaborator. Consider whether `AuditSink` must be checked at startup or is optional.

**Exercise 4 — Scope and ownership.** Suppose `Inventory` uses a connection pool, while each `hasStock` call opens a short transaction. Describe where the pool is created/closed and where the transaction is opened/closed. Never reuse a single startup-created transaction for every request.

**Exercise 5 — Degraded mode.** Add an optional `MetricsSink`. If this sink is unready, the application still accepts orders while logging a warning state. Explicitly define what counts as ready, who is responsible for retrying metric delivery, and when telemetry errors should escalate into business-impacting incidents.

### Self-Check Questions

1. Why should parsing `MAX_QUANTITY` happen before creating a connection pool?
2. Why does a constructor having enough type-matched parameters not prove the entire object graph is suitable?
3. What is the difference between a passing startup check and readiness at the moment a request arrives?
4. When the final initialization step fails, how must previously created resources be handled?
5. Can `container.resolve(...)` be called in the composition root and the result injected into services?
6. If a service stores per-request data in a field, what happens when it is shared across multiple requests?

**Hints:** (1) to fail fast without allocating resources; (2) runtime contracts, scopes, and environment config also matter; (3) readiness can change after startup; (4) close according to ownership, typically in reverse order; (5) yes, when lookup serves assembly only and services receive explicit collaborators; (6) unintended shared state and concurrency bugs can occur.

## Key Takeaways

- The **composition root** chooses, creates, and wires the graph and coordinates bringing the application into a work-accepting state; business classes merely use supplied collaborators.
- **Local config validation, object graph verification, and infrastructure readiness are three distinct responsibilities.** A clear sequence surfaces errors at the right moment.
- **Expose entry points only after mandatory prerequisites complete.** On startup failure, clean up created resources and never return a half-initialized application.
- **Constructor injection aids graph checking**, yet does not automatically resolve bad scopes, wrong implementations, or infrastructure outages.
- **Readiness is a point-in-time evaluation.** Applications still need runtime error handling, health monitoring, and ownership-aligned shutdown procedures, whether using manual DI or a DI container.

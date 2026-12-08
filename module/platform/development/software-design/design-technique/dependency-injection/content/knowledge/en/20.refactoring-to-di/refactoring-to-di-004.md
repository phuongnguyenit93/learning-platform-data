# Moving Implementation Selection to the Composition Root

In an existing Java application, many business classes do not merely **use** dependencies—they also **decide which implementation to use**. A service might read environment variables, check mode flags, call `new JdbcRepository(...)`, or fetch an `EmailSender` from a global registry. Whenever you want to unit-test business logic, swap databases, or change notification providers, you have to edit the very class executing the use case.

A key refactoring step toward **Dependency Injection (DI)** is **moving implementation selection from the consumer to the composition root**. Consumers declare the capabilities they need through constructors; application startup reads configuration, picks adapters, builds the object graph, and supplies the right dependencies.

This lesson belongs to the **Refactoring to DI** chapter of the **DEPENDENCY_INJECTION** module. The focus goes beyond "adding interfaces and constructors"—it is about **shifting selection authority incrementally, preserving business behavior, defining selection criteria, and testing wiring**. We practice in plain Java, examining scope, lifecycle, and transition paths before introducing a DI container.

## 1. Learning outcomes

After this lesson, you will be able to:

- Spot places where a class chooses implementations itself: adapter `new` calls, config-based `if` branches, `System.getenv()`, global factories, service locators, or static singletons.
- Distinguish **implementation selection** from **business decisions**; know which conditions should leave the service and which must stay.
- Refactor a use case from **self-creating/self-selecting dependencies** to **constructor injection** without altering intended business outcomes.
- Build a composition root that reads typed configuration, rejects invalid settings, and wires the object graph from explicit choices.
- Use characterization tests, unit tests with test doubles, and wiring tests to verify each migration step.
- Evaluate impacts on scope, resource ownership, side-effect activation timing, and gradual rollout in legacy codebases.

## 2. Understanding exactly what is being moved

Distinguish two questions:

1. **What must the business class do?** For instance, save a valid order, request a receipt, and return a result to the caller.
2. **Which concrete objects will the application use to do it?** For instance, a JDBC vs. in-memory repository, console vs. external-API sender, and which client is created, shared, and closed.

The first belongs to **business policy and use-case flow**. The second usually belongs to **configuration/wiring**. DI works best when those two responsibilities are clearly separated.

| Decision type | Example | Usually appropriate place |
| --- | --- | --- |
| Is the order valid? | Non-negative amount, non-blank order ID | Domain/application service |
| When to save the order and when to request the receipt? | Save first, notify second | Use case / application service |
| Use `JdbcOrderStore` or `InMemoryOrderStore`? | Based on validated deployment environment | Composition root |
| Use `ConsoleReceiptSender` or external system adapter? | Based on valid startup configuration | Composition root |
| Does the customer qualify for a per-order discount? | Based on order data and policy | Business policy/strategy selector |
| One client per app or one session per request? | Based on lifetime contract and thread safety | Root, request factory, lifecycle manager |
| Retry when an external service fails? | Based on adapter/use-case contract and idempotency | Appropriate adapter/error policy, **not automatically** at the root |

**Do not move every `if` to the composition root.** If each order follows rules choosing a carrier or tax tier, that choice may be a **runtime business rule**. The root can inject a `ShippingPolicySelector`, rather than inspecting individual orders itself using request data.

### 2.1. Dependency direction before and after

Before refactoring, the consumer self-selects:

```mermaid
flowchart TD
    Old["OrderService (business logic)"]
    Env["System.getenv / raw config"]
    A["ConsoleReceiptSender"]
    B["RemoteReceiptSender"]
    Old -->|"reads"| Env
    Old -->|"new conditionally"| A
    Old -->|"new conditionally"| B
```

After refactoring, selection lives at the root:

```mermaid
flowchart TD
    Config["Typed Settings"]
    Root["Composition root"]
    Sender["ReceiptSender (contract)"]
    Consumer["OrderService (business logic)"]
    Console["ConsoleReceiptSender"]
    Capture["CollectingReceiptSender"]
    Config --> Root
    Root -->|"selects and creates"| Console
    Root -->|"selects and creates"| Capture
    Console -.->|"implements"| Sender
    Capture -.->|"implements"| Sender
    Root -->|"constructor injection"| Consumer
    Consumer -->|"depends only on contract"| Sender
```

The diagram illustrates design intent; it does not mean the root must instantiate **both** senders at once. In the code in section 7, the root creates only **one** implementation based on configuration.

## 3. Identifying hidden selection points in legacy code

Not every `new` call is a design smell. A use case is completely justified in instantiating entities or value objects. What needs inspection are statements deciding **infrastructure collaborators or deployment policies**.

| Code signal | Question to ask | Common risk |
| --- | --- | --- |
| `new JdbcOrderStore(url)` in `OrderService` | Why does the service know about JDBC and URLs? | Technology coupling; tests must run a database |
| `System.getenv("NOTIFY_MODE")` inside a business method | Is configuration re-read on every call? | Unpredictable behavior, hard to test |
| `if ("remote".equals(mode)) new ApiSender(...)` | Is the condition startup config or a per-request rule? | Mixes configuration with business logic |
| `GlobalContainer.get(ReceiptSender.class)` | Does the constructor still show all dependencies? | Service locator, hidden dependencies |
| `SenderFactory.getDefault()` called from consumer | Is the factory injected or a global registry? | Only renamed the dependency without inverting wiring |
| `static final Sender INSTANCE = ...` | Who decides mode, scope, and resource closing? | Global state, tests interfere with one another |
| `catch (...) { sender = new NoOpSender(); }` | Is this fallback permitted by the business? | Silently drops critical notifications |

**Primary criterion:** if swapping an adapter for another implementation **forces edits to the business class**, selection almost certainly sits in the wrong place.

However, a service can intentionally implement **selection driven by business data**. In that case, it should depend on an injected set of strategies/contracts rather than instantiating adapters and reading environment variables directly.

## 4. Counterexample: selection and instantiation inside the use case

Consider the legacy style below. This is an **illustrative sketch for analysis**, not a standalone Java file; `OrderStore`, `Order`, and the adapter classes are hypothetical APIs:

```java
final class LegacyOrderService {
    private final OrderStore store = new JdbcOrderStore(
            System.getenv("ORDER_DB_URL"));

    Order place(String id, long amountCents, String email) {
        Order order = new Order(id, amountCents, email);
        store.saveNew(order);

        String mode = System.getenv("RECEIPT_MODE");
        ReceiptSender sender;
        if ("remote".equals(mode)) {
            sender = new RemoteReceiptSender(
                    System.getenv("RECEIPT_ENDPOINT"));
        } else {
            sender = new ConsoleReceiptSender();
        }
        sender.request(order);
        return order;
    }
}
```

There are **two selection points** sitting inside the service:

- Choosing `JdbcOrderStore`, reading the URL, and creating the repository when constructing the service.
- Choosing the sender from an environment variable, reading the endpoint, and creating a sender **on every order placement**.

Consequences:

1. **Cannot unit-test order placement in isolation** without touching a database or altering environment variables.
2. **Misconfigurations are masked:** `RECEIPT_MODE=remtoe` (a typo) falls back to console; operators think remote mode is active while the app behaves differently.
3. **Unclear lifecycle:** `RemoteReceiptSender` may own an HTTP client/threads yet gets created on every request with nobody closing it.
4. **Deployment changes leak into business code:** adding a new provider requires editing `LegacyOrderService`, even though order rules never changed.
5. **Code can trigger side effects too early:** if `JdbcOrderStore`'s constructor opens a real connection, constructing the service allocates resources before the rest of the graph is ready.

The solution is **not** simply moving `new RemoteReceiptSender(...)` into a static helper that the service calls. If the consumer still invokes a global selection mechanism, it still knows **it must go find or create dependencies** instead of receiving them from outside.

## 5. Goal of refactoring: change structure, preserve behavioral contract

Before editing, describe the **observable behavior**:

- By what rules must invalid inputs be rejected?
- When valid, how is an order saved **once**?
- At what point is the receipt requested?
- If saving fails, is a receipt requested?
- If requesting the receipt fails after saving, what are the result and state?
- Which conditions currently select each mode, including implicit defaults?

Next, identify **what is allowed to change during refactoring**:

| Aspect | Refactoring goal |
| --- | --- |
| Business outcomes | Preserved per the confirmed contract |
| Meaningful side-effect order | Preserved or changed intentionally with tests |
| Implementation selection mechanism | Moved to root/configuration |
| Where configuration is read | Centralized at bootstrap, parsed/validated before building graph |
| Consumer constructor signature | Exposes required dependencies |
| Where clients, repositories, senders are created/closed | Consolidated under clear lifecycle ownership |
| How unit tests run | Can instantiate the service with fakes/spies without booting real infrastructure |

**Characterization tests** describe the behavior the legacy system **actually exhibits**. They are especially valuable when legacy code lacks documentation. Yet distinguish **current behavior** from **behavior worth keeping**: a buggy fallback, security flaw, or cross-request data leak is not something to preserve forever. If refactoring also fixes a bug, separate the behavioral change clearly for review and rollback.

### 5.1. When legacy code lacks tests and is hard to boot

Start with narrow cases that trigger no real side effects:

1. Record inputs/outputs of a representative execution path.
2. Add a seam (a point where a dependency can be swapped) via an **externally passed** constructor or factory in a small scope.
3. Pass a fake repository and recording sender in unit tests.
4. Verify the happy path and key failure paths.
5. Once the "safety net" is in place, move selection to the root.

Do not wait until the entire system is testable before refactoring a single use case. Still, if an operation handles money, personal data, or major side effects, prioritize safe scope, test fixtures, and careful review of failure conditions.

## 6. Refactoring in small changes

Suppose we need to extract sender selection from `LegacyOrderService`. A low-risk path:

### Step 1 — Define the contract the service actually needs

Instead of letting the service know HTTP client or SMTP APIs, define a simple port:

```java
interface ReceiptSender {
    void request(Order order);
}
```

This captures the exact need: **requesting a receipt for a created order**. It does not force the service to know TCP connections, endpoints, headers, or configuration fields.

**Do not copy the adapter's full API into the interface**. If `ReceiptSender` returns an SDK-specific type, the service remains coupled to infrastructure despite having an interface.

### Step 2 — Move implementation creation out of the consumer

Instead of:

```java
// Old way: selecting from config inside the business method.
ReceiptSender sender = "remote".equals(System.getenv("RECEIPT_MODE"))
        ? new RemoteReceiptSender(endpoint)
        : new ConsoleReceiptSender();
sender.request(order);
```

Pass the sender through the constructor:

```java
final class OrderService {
    private final OrderStore store;
    private final ReceiptSender receipts;

    OrderService(OrderStore store, ReceiptSender receipts) {
        this.store = java.util.Objects.requireNonNull(store);
        this.receipts = java.util.Objects.requireNonNull(receipts);
    }

    Order place(String id, long amountCents, String email) {
        Order order = new Order(id, amountCents, email);
        store.saveNew(order);
        receipts.request(order);
        return order;
    }
}
```

This is a **service-only sketch**, lacking full declarations to run standalone. The crux: `OrderService` **no longer knows** `RECEIPT_MODE`, `RemoteReceiptSender`, or `ConsoleReceiptSender`. It knows only the contract.

### Step 3 — Move configuration and branching to the root

At application startup:

```java
// Wiring sketch: Settings were already parsed/validated earlier.
ReceiptSender receipts;
switch (settings.receiptMode()) {
    case CONSOLE:
        receipts = new ConsoleReceiptSender();
        break;
    case REMOTE:
        receipts = new RemoteReceiptSender(settings.remoteEndpoint());
        break;
    default:
        throw new IllegalArgumentException("unsupported receipt mode");
}
OrderService orders = new OrderService(store, receipts);
```

**The composition root is allowed to know concrete classes and call `new`.** It is where the application deliberately picks runtime implementations. Section 7 provides a complete program without the hypothetical classes above.

### Step 4 — Bring remaining dependencies to the wiring boundary

If the service still instantiates `JdbcOrderStore` itself, the refactoring is only **partially** complete. Continue moving the repository to the constructor and let the root or an appropriate factory create it.

You do not have to move **every** object created with `new` to the root. Business entities and value objects can still be instantiated inside use cases; per-request resources can be created **on demand** by an injected factory.

### Step 5 — Guard selection with typed config and tests

The root should only accept understood and validated configuration, such as `ReceiptMode.CONSOLE` or `ReceiptMode.COLLECT`, rather than raw unvalidated strings. **When no safe default mode exists**, configuration must be required; if a default exists, apply it only when omitted and permitted.

Then split tests into two parts:

- **Consumer unit tests:** pass fake stores and spy senders to verify rules.
- **Root wiring tests:** each valid configuration selects the right implementation; invalid values are rejected before using the service.

### Step 6 — Confirm ownership and remove legacy mechanisms

Once all callers go through an identified root/factory, delete leftover `System.getenv()`, default constructors, or service locators **inside business logic**. If API compatibility must be preserved during transition, place a forwarding adapter at the **bootstrap boundary**; avoid keeping two competing selection sources alive long-term.

## 7. Complete plain Java example

To focus squarely on **moving selection**, the example uses two alternative senders:

- `ConsoleReceiptSender`: prints the receipt request to the console.
- `CollectingReceiptSender`: records receipt requests into an in-memory list for inspection.

Both are **illustrative adapters**, neither sending real emails nor charging payments. The program creates one shared `InMemoryOrderStore` per graph, validates configuration once, and injects dependencies via constructors.

Save the complete code in **`Main.java`** and use **JDK 11 or later**.

```java
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;

public class Main {
    enum ReceiptMode {
        CONSOLE, COLLECT
    }

    // Validated configuration: only two legal modes exist.
    static final class Settings {
        final ReceiptMode receiptMode;

        Settings(ReceiptMode receiptMode) {
            this.receiptMode = Objects.requireNonNull(
                    receiptMode, "receiptMode");
        }

        static Settings parse(String[] args) {
            Objects.requireNonNull(args, "args");
            if (args.length == 0) {
                // Default serves this console exercise only.
                return new Settings(ReceiptMode.CONSOLE);
            }
            if (args.length != 1 || args[0] == null
                    || !args[0].startsWith("--receipt=")) {
                throw new IllegalArgumentException(
                        "Usage: java Main [--receipt=console|collect]");
            }

            String value = args[0].substring("--receipt=".length());
            switch (value) {
                case "console":
                    return new Settings(ReceiptMode.CONSOLE);
                case "collect":
                    return new Settings(ReceiptMode.COLLECT);
                default:
                    // Argument supplied but invalid: DO NOT fall back to default.
                    throw new IllegalArgumentException(
                            "Unknown receipt mode: " + value);
            }
        }
    }

    // Business value object.
    static final class Order {
        final String id;
        final long amountCents;
        final String email;

        Order(String id, long amountCents, String email) {
            this.id = Objects.requireNonNull(id, "id");
            this.email = Objects.requireNonNull(email, "email");
            if (id.isBlank() || email.isBlank() || amountCents < 0) {
                throw new IllegalArgumentException("invalid order");
            }
            this.amountCents = amountCents;
        }
    }

    // Contracts required by the service.
    interface OrderStore {
        void saveNew(Order order);
    }

    interface ReceiptSender {
        void request(Order order);
    }

    // Consumer: NO implementation selection or environment reads.
    static final class OrderService {
        private final OrderStore store;
        private final ReceiptSender receipts;

        OrderService(OrderStore store, ReceiptSender receipts) {
            this.store = Objects.requireNonNull(store, "store");
            this.receipts = Objects.requireNonNull(receipts, "receipts");
        }

        Order place(String id, long amountCents, String email) {
            Order order = new Order(id, amountCents, email);
            store.saveNew(order);
            receipts.request(order);
            return order;
        }
    }

    // In-memory store adapter: does not simulate a real database.
    static final class InMemoryOrderStore implements OrderStore {
        private final Map<String, Order> orders = new LinkedHashMap<>();

        @Override
        public void saveNew(Order order) {
            Objects.requireNonNull(order, "order");
            if (orders.putIfAbsent(order.id, order) != null) {
                throw new IllegalArgumentException("duplicate order ID");
            }
        }

        Optional<Order> find(String id) {
            return Optional.ofNullable(orders.get(id));
        }

        int count() {
            return orders.size();
        }
    }

    static final class ConsoleReceiptSender implements ReceiptSender {
        @Override
        public void request(Order order) {
            System.out.println("Receipt requested for " + order.id);
        }
    }

    // Deliberate alternative adapter for the demo.
    static final class CollectingReceiptSender implements ReceiptSender {
        final List<String> requestedIds = new ArrayList<>();

        @Override
        public void request(Order order) {
            requestedIds.add(order.id);
            System.out.println("Receipt collected for " + order.id);
        }
    }

    // Test double that records without printing to console.
    static final class RecordingReceiptSender implements ReceiptSender {
        final List<String> requestedIds = new ArrayList<>();

        @Override
        public void request(Order order) {
            requestedIds.add(order.id);
        }
    }

    // Entry points and handles the root needs at runtime.
    static final class Application {
        final OrderService orders;
        final InMemoryOrderStore store;
        final ReceiptSender receipts;

        Application(
                OrderService orders,
                InMemoryOrderStore store,
                ReceiptSender receipts) {
            this.orders = Objects.requireNonNull(orders, "orders");
            this.store = Objects.requireNonNull(store, "store");
            this.receipts = Objects.requireNonNull(receipts, "receipts");
        }
    }

    // COMPOSITION ROOT: the ONLY place selecting the concrete sender.
    static Application compose(Settings settings) {
        Objects.requireNonNull(settings, "settings");
        InMemoryOrderStore store = new InMemoryOrderStore();

        ReceiptSender sender;
        switch (settings.receiptMode) {
            case CONSOLE:
                sender = new ConsoleReceiptSender();
                break;
            case COLLECT:
                sender = new CollectingReceiptSender();
                break;
            default:
                throw new IllegalArgumentException(
                        "No wiring for requested receipt mode");
        }

        OrderService orders = new OrderService(store, sender);
        return new Application(orders, store, sender);
    }

    static void expectInvalidSettings(String[] args) {
        boolean rejected = false;
        try {
            Settings.parse(args);
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }
        if (!rejected) {
            throw new AssertionError("invalid settings were accepted");
        }
    }

    static void verifyServiceWithoutBootstrap() {
        // Unit test: SUT does not need Settings or compose().
        InMemoryOrderStore fake = new InMemoryOrderStore();
        RecordingReceiptSender spy = new RecordingReceiptSender();
        OrderService sut = new OrderService(fake, spy);

        Order created = sut.place("TEST-1", 5_000, "test@example.test");
        if (created.amountCents != 5_000
                || fake.find("TEST-1").isEmpty()
                || !spy.requestedIds.equals(List.of("TEST-1"))) {
            throw new AssertionError("business behavior changed");
        }

        // Validation error: must not trigger new side effects.
        boolean invalidRejected = false;
        try {
            sut.place("TEST-BAD", -1, "test@example.test");
        } catch (IllegalArgumentException expected) {
            invalidRejected = true;
        }
        if (!invalidRejected || fake.count() != 1
                || spy.requestedIds.size() != 1) {
            throw new AssertionError("invalid order reached adapters");
        }

        // Storage error: do not request receipt.
        OrderStore failingStore = order -> {
            throw new IllegalStateException("storage unavailable");
        };
        RecordingReceiptSender afterFailure =
                new RecordingReceiptSender();
        OrderService failingSut = new OrderService(
                failingStore, afterFailure);
        boolean saveFailed = false;
        try {
            failingSut.place("TEST-2", 100, "test@example.test");
        } catch (IllegalStateException expected) {
            saveFailed = true;
        }
        if (!saveFailed || !afterFailure.requestedIds.isEmpty()) {
            throw new AssertionError("receipt requested after save failed");
        }
    }

    static void verifySelection() {
        // Wiring test: right implementation per mode.
        Application standard =
                compose(Settings.parse(new String[] {"--receipt=console"}));
        Application collected =
                compose(Settings.parse(new String[] {"--receipt=collect"}));

        if (!(standard.receipts instanceof ConsoleReceiptSender)
                || !(collected.receipts instanceof CollectingReceiptSender)) {
            throw new AssertionError("wrong implementation selected");
        }
        if (Settings.parse(new String[0]).receiptMode
                != ReceiptMode.CONSOLE) {
            throw new AssertionError("wrong documented default");
        }
        expectInvalidSettings(new String[] {"--receipt=unknown"});
        expectInvalidSettings(new String[] {"--receipt="});
        expectInvalidSettings(new String[] {
                "--receipt=console", "--receipt=collect"});
    }

    public static void main(String[] args) {
        Settings settings = Settings.parse(args);
        Application app = compose(settings);

        Order issued = app.orders.place(
                "ORD-1", 12_000, "learner@example.test");
        if (!app.store.find(issued.id).isPresent()) {
            throw new AssertionError("order was not saved");
        }

        verifyServiceWithoutBootstrap();
        verifySelection();
        System.out.println("Plain Java verification: PASS");
    }
}
```

### 7.1. Running the program

Compile and run with the documented default:

```bash
javac -encoding UTF-8 Main.java
java Main
```

Expected output:

```text
Receipt requested for ORD-1
Plain Java verification: PASS
```

Switch implementations from the command line, **without editing `OrderService`**:

```bash
java Main --receipt=collect
```

Output:

```text
Receipt collected for ORD-1
Plain Java verification: PASS
```

With an unsupported configuration:

```bash
java Main --receipt=unknown
```

`Settings.parse(...)` throws `IllegalArgumentException` with `Unknown receipt mode: unknown`. The application **does not silently pick console** when the user explicitly requested a different mode with a typo.

### 7.2. What changed compared to the legacy code?

| Aspect | Before refactoring | After refactoring |
| --- | --- | --- |
| Where mode is read | Inside the use case | `Settings.parse(...)` at bootstrap |
| Where concrete classes are known | `LegacyOrderService` | `compose(Settings)` |
| How sender is supplied | `new` inside the service | Constructor injection via `ReceiptSender` |
| How store is supplied | Service creates JDBC adapter | Root creates `OrderStore` and injects it |
| Bad config handling | Could silently fall back to default | Fails fast during parsing |
| How business unit tests run | Must control infrastructure/config | Instantiate `OrderService(fake, spy)` directly |
| How selection is tested | Easily tangled with use-case tests | Independent `verifySelection()` |
| Where scope is decided | Implicitly at `new` call sites | Intentionally at root or factory |

In the example, the store and sender are created **once per Application graph**. That **does not mean** every repository or sender should be a singleton in production. If a real implementation holds request state or is not thread-safe, organize lifetimes differently or use an appropriate factory.

### 7.3. Hard question: are the two adapters truly equivalent?

`ConsoleReceiptSender` prints to the console and `CollectingReceiptSender` stores IDs in memory. Both merely **accept receipt requests** under the exercise's simple contract; they are **not** two production email systems with equivalent reliability guarantees.

In real systems, the contract must specify what the sender guarantees: sent an email, accepted a request, persisted to a durable queue, or merely logged? You cannot pick a dummy adapter as a fallback for a required adapter and still claim "the receipt was sent." The root must ensure **only permitted implementations are selected per environment**.

## 8. Layered testing to protect the refactoring

To shift responsibility without dropping behaviors, separate at least three kinds of tests:

| Test type | What question does it answer? | Example |
| --- | --- | --- |
| **Characterization / regression** | Which observable legacy behaviors must be preserved? | Valid input saves the order before requesting receipt |
| **Consumer unit tests** | Given collaborators, does the service uphold business rules? | `OrderService(fakeStore, recordingSender)` |
| **Composition / wiring tests** | Does the root supply the right implementation for each valid config? | `console → ConsoleReceiptSender`; `collect → CollectingReceiptSender` |
| **Adapter contract tests** | Do implementations uphold the same behavioral contract? | Duplicate ID saves behave as specified |
| **Integration tests** | Do real adapters and real configuration work? | JDBC schema, SMTP/API auth, timeouts |
| **Lifecycle tests** | Are resources started, used, and closed at the right times? | No leaked connections during wiring or startup failure |

**Unit tests do not replace wiring tests.** If all unit tests constructing `OrderService(fake, spy)` pass yet the root picks the wrong adapter for production, the system still fails. Conversely, the root picking the right adapter does not prove order rules and error handling are right.

### 8.1. Minimal test matrix for the example

| Scenario | Expectation |
| --- | --- |
| No option | `CONSOLE`, root creates `ConsoleReceiptSender` |
| `--receipt=console` | Selects console explicitly |
| `--receipt=collect` | Selects collecting adapter |
| `--receipt=unknown` | Reports config error, no fallback |
| Two options at once | Reports syntax error, no arbitrary choice |
| Valid order | Fake store holds record, sender called with exact order |
| Negative amount | Not saved, no receipt requested |
| Store throws error | No receipt requested |
| Sender throws after save | Follow error/state policy; do not assume rollback |
| New adapter replaces old adapter | Preserves data, error, and side-effect contracts |

In `Main.java`, `verifyServiceWithoutBootstrap()` checks the three key scenarios: business output, invalid input, and storage errors. `verifySelection()` checks selection conditions. A real project should add the missing cases and test real adapters proportionally to risk.

### 8.2. Avoid brittle tests coupled to implementation details

Unit tests should focus on **meaningful behavior**: order saved, receipt requested, invalid input triggers no side effects. Do not assert how many times every internal helper ran or the exact `switch` structure at the root.

Wiring tests may check **concrete instance types** because the subject under test is **the implementation selection rule**. That differs from business service unit tests, where knowing only the contract is an advantage.

## 9. Distinguishing startup selection from per-request selection

Another refactoring mistake is moving every selection branch to the composition root, including branches meaningful only when request data arrives.

**Startup selection example:**

```text
if deployment_mode == "production":
    use RemoteReceiptSender
else if deployment_mode == "local-demo":
    use ConsoleReceiptSender
else:
    fail startup
```

Here the decision source is **the deployment configuration of the running instance**. The root is the right place.

**Per-order business selection example:**

```java
// Model sketch, not a standalone program.
final class ReceiptRoutingPolicy {
    private final ReceiptSender regular;
    private final ReceiptSender premium;

    ReceiptRoutingPolicy(
            ReceiptSender regular, ReceiptSender premium) {
        this.regular = regular;
        this.premium = premium;
    }

    void requestFor(Order order) {
        ReceiptSender chosen = order.isPremium()
                ? premium : regular;
        chosen.request(order);
    }
}
```

Here the root creates and injects **both collaborators**, while choosing based on `isPremium()` is a **business policy**. The refactoring goal is moving **creation/wiring details** to the root, not moving every domain policy out to bootstrap.

If a feature flag changes **dynamically**, a fixed startup choice at the root may not suffice. Determine whether the flag is decided at startup, read per request, or requires switching object graphs at runtime. Do not let business services call a service locator to "refresh dependencies" for convenience.

## 10. Gradual migration in a large codebase

You do not need to rewrite the whole application in one pull request. A practical strategy is refactoring **one use case and one dependency at a time**:

1. **Sketch a minimal object graph** of the target flow. Identify which services instantiate which adapters and where config is read.
2. **Keep existing entry points** (HTTP routes, CLI, jobs) intact to limit external interface churn.
3. **Create consumer-side abstractions** for the dependency being extracted. Put only what the use case truly needs into the contract.
4. **Accept collaborators via constructor**, then move adapter instantiation to existing bootstrap code.
5. **Add test seams** so fakes/spies can be injected directly into the service to verify outcomes.
6. **Migrate remaining callers** to a shared wiring point or entry-point-specific roots.
7. **Remove old selection paths** inside business logic once protected by tests and real configuration.
8. **Continue to the next dependency**, monitoring scope and resource ownership along the way.

During transition, two creation paths may coexist. Avoid letting **two places select implementations** from two different config sources. You can put a compatibility layer in **bootstrap** adapting legacy initialization to the new compose function, then remove it once callers migrate.

### 10.1. With multiple entry points

An application may start as a web server, a batch job, and a CLI. Each entry point can have **its own composition root** or share a graph-builder function. What needs to stay consistent are **adapter selection rules and configuration sources**, without forcing everything into a single `Main.java`.

For example, a batch job and web server may share `OrderService` and `OrderStore` while using different input adapters. Differences belong at host boundaries; business services should not know whether they run from CLI or HTTP.

### 10.2. A refactoring step can have a small target

You do not always need an interface for every collaborator. If a dependency is a stateless immutable class with no infrastructure details and no need for substitution, injecting the concrete class can be sensible. The primary goal is separating **infrastructure/policy selection and wiring** from business logic, not multiplying class count.

Likewise, if a service ends up with a long constructor after extraction, that is a **signal to re-evaluate responsibilities**, not an excuse to bundle collaborators into a `DependenciesBag` to hide the issue.

## 11. Safe configuration: defaults, fallbacks, and failing fast

Moving selection to the root exposes previously hidden configuration cases. Decide them upfront:

| Case | Appropriate policy |
| --- | --- |
| User omits option and a default is permitted | Use the documented default |
| Option is provided but invalid | Fail with error; do not silently fall back to default |
| Production lacks required endpoint/database URL | Do not create a dummy adapter or run in-memory unless explicitly allowed |
| Two implementations both qualify | Establish explicit precedence/qualifiers or report ambiguous config |
| Selected adapter fails to start | Handle startup failure and cleanup; do not silently fall back |
| Replacement alters behavioral contract | Reject the replacement or fix the adapter to meet the contract |
| Configuration contains secrets | Never log values; pass only to the adapter that needs them |

The lesson example allows default `console` mode **only because it is a practice exercise**. In production, a required notification cannot be treated as "sent" merely because an adapter wrote to the console. Choosing fallbacks must be a **product and reliability decision**, not a side effect of an `else` branch.

Typed configuration objects like `Settings` keep raw strings out of business services. For real connections, define typed configuration for `URI`, `Duration`, retry policy, and secret references, validated thoroughly before wiring the graph.

## 12. Scope and ownership after moving selection

Refactoring gives the root control over **when instances are created**. That opens opportunities to fix hidden lifetime bugs:

| Resource / dependency | Example scope | Owner to verify |
| --- | --- | --- |
| Thread-safe HTTP client | Shareable application-wide | Root/host creates and closes at shutdown |
| Connection pool | Typically long-lived | Root/container manages pool, not each request |
| Connection/transaction borrowed from pool | Single request or unit of work | Request handler/factory returns lease when done |
| Request context | Single request | Do not retain in singletons or callbacks outliving the request |
| Sender with timer/background worker | Depends on adapter lifecycle | Explicit start/stop, cleanup on partial startup failure |
| `Order` value object | Single business operation | Needs no artificial lifecycle if it owns no resources |

**Do not apply a rule to "move every `new` to the root."** The root typically constructs long-lived graph parts; per-request parts can be instantiated **at the right time** by injected factories/providers.

### 12.1. Refactoring does not automatically fix captive dependencies

If the root creates `OrderService` as a singleton yet injects a concrete `RequestSession` from the first request into its constructor, the service holds the session past its lifetime. Constructor injection makes the relationship visible, not automatically right.

Solutions usually involve **passing data per call**, using a factory for short-lived resources, or giving the service request scope. When using a DI container, understand how providers/scoped proxies resolve targets and who closes them.

### 12.2. Creating objects differs from activating side effects

An adapter might open sockets, register listeners, or spawn threads inside its constructor. Moving `new` from the service to the root **is not enough** if wiring the graph triggers system activity prematurely.

Where appropriate, separate:

```text
1. Read/validate configuration
2. Create adapters and wire the graph
3. Connect/subscribe/start in a verified order
4. Mark ready to accept work
5. Stop intake, drain/cancel in-flight tasks
6. Close resources according to ownership
```

If step 3 fails halfway, the host/root must release what was already created/activated; each component is responsible for cleaning up its own partial initialization. DI containers offer lifecycle hooks, yet clear policy is still required.

## 13. Solutions that look like moved selection but aren't

### 13.1. Renaming `new` to a global static factory

```java
// Anti-pattern: service still locates its own implementation.
final class OrderService {
    void place(Order order) {
        ReceiptSender sender = SenderFactory.getConfiguredSender();
        sender.request(order);
    }
}
```

If `SenderFactory` reads the environment, a registry, or global state, **selection is still triggered by the consumer** inside business flow. That hides dependencies rather than clarifying them. A factory fits better when **injected** and tasked with creating short-lived instances under a specific contract.

### 13.2. Default constructor inside the service still selecting

```java
// Old wiring behavior still leaks into the business class.
OrderService() {
    this(new JdbcOrderStore(...), new RemoteReceiptSender(...));
}
```

A "convenience" constructor like this preserves coupling and keeps production code using the old creation path. If temporary compatibility is needed, it is better to put a **factory at the bootstrap boundary** constructing the service with proper dependencies and gradually move callers to the explicit dependency-accepting constructor.

### 13.3. Injecting config plus every adapter so the service picks

```java
// Sketch: selection still resides in the service.
OrderService(
        AppSettings settings,
        ConsoleReceiptSender console,
        RemoteReceiptSender remote) {
    this.sender = settings.isRemote() ? remote : console;
}
```

If this is **static startup configuration**, the root should select one implementation and inject it as `ReceiptSender`. If there is a **per-order selection rule**, place it in a named business selector with a clear contract and inject that selector into the use case.

### 13.4. Bundling dependencies into a "bag"

```java
OrderService(AppDependencies dependencies) {
    this.store = dependencies.store();
    this.receipts = dependencies.sender();
}
```

This may be convenient in a builder/configuration module, but if business services accept a bag containing dozens of unrelated dependencies, constructor signatures stop showing what a class actually needs. Inject **the collaborators needed**; overly long constructors signal a need to evaluate cohesion, not merely parameter count.

## 14. Checking behavioral compatibility across implementations

A good contract is more than matching Java types:

```java
interface ReceiptSender {
    void request(Order order);
}
```

When swapping implementations, answer:

- Does `request` mean **actually sent**, **enqueued**, or **request recorded**?
- When sending fails, does it **throw an error**, return a status, or retry?
- Can retries cause duplicate sends? Is there an idempotency key?
- Must it preserve ordering relative to saving the order?
- Across multiple threads, is the implementation safe to share?
- Who closes the client and background resources if the new adapter has a lifecycle?

If the old adapter threw an exception on failure while the new adapter silently ignores errors, swapping under the same interface **changes business behavior**. Unit tests with spies/fakes do not prove production adapters obey the same contract; contract and integration tests are required.

### 14.1. Save succeeded but receipt sending failed

In section 7's program, `store.saveNew(order)` runs before `receipts.request(order)`. If the sender throws an exception, the saved order **does not automatically vanish**. That is a consistency problem across multiple side effects.

DI refactoring **does not create distributed transactions**. Real systems may need a transactional outbox, idempotent retries, a "pending notification" state, or compensating workflows as required. Avoid silently changing how the use case handles errors just because adapter selection moved to the root.

## 15. Practice exercises: extending the example

**Exercise A — Adding a test implementation:** create `SilentReceiptSender`, allowing it only in an explicit demo mode, never as a production fallback. Which places need updating?

**Hint:** Add the `ReceiptSender` implementation, extend `ReceiptMode` and `compose(Settings)`, and add a wiring test. Do not edit `OrderService`. Document what "silent" means: no real receipts sent.

**Exercise B — Replacing in-memory store with JDBC:** design `JdbcOrderStore implements OrderStore` and move repository selection to the root. Which JDBC types must the use case import?

**Hint:** None—no JDBC imports needed; the adapter handles mapping, connections, and transactions. The root instantiates and provides the repository via contract. Test the real adapter against a real database.

**Exercise C — Invalid config:** pass `--receipt=collec`. Should the app fall back to console so it stays running?

**Hint:** No. This is **explicitly provided yet invalid configuration**, unlike "omitted." Failing fast prevents silently running in the wrong mode.

**Exercise D — Order-data-driven selection:** loyalty-program customers require a different sender. Should this check live in `compose(Settings)` or in a policy given order information?

**Hint:** If the choice varies per order, use an injected business selector/policy. The root only wires implementations and the policy; it does not choose per request at bootstrap.

**Exercise E — Sender owning a closeable HTTP client:** the root creates a shared client and a sender wrapping it. Who manages `close()`, and when?

**Hint:** The root/host owns the shared client and closes it after intake stops and related tasks finish or per shutdown policy. Never close the client after every service call.

## 16. Self-check

**Scenario 1.** `InvoiceService` reads `System.getenv("STORAGE")` on every invoice to pick `JdbcInvoiceRepository` or `FileInvoiceRepository`. What is the smallest refactoring that separates selection?

**Hint:** Define `InvoiceRepository` around service needs, inject it via constructor; move reading/validating `STORAGE` and instantiating concrete implementations to the composition root. Test the service and wiring independently.

**Scenario 2.** After moving selection to the root, the service still calls `GlobalContainer.get(NotificationSender.class)` to send notices. Is the refactoring finished?

**Hint:** No. The notification dependency is still hidden behind a lookup in business logic. Explicitly inject `NotificationSender` or a contracted factory if per-operation instances are truly needed.

**Scenario 3.** The root receives an invalid `mode` and falls back to default "so the app doesn't crash." When is this risky?

**Hint:** When an invalid mode causes the app to choose an unrequested behavior—especially around sending emails, payments, or persisting data. Defaults should apply only when omitted and permitted; invalid values should fail fast.

**Scenario 4.** `OrderService` still rejects negative amounts, while no longer knowing repository/sender classes. Should the negative-amount check move to the root?

**Hint:** No. That is a business invariant that must be enforced when processing orders. The root should only select and supply dependencies.

**Scenario 5.** A developer injects a provider into a singleton and calls `provider.get()` once in the constructor, saving the first request's session in a field. Does a problem remain?

**Hint:** It can still be a **captive dependency**. A provider only helps when resolution occurs in the right context and targets are not retained past their lifetime; review scope and ownership.

**Scenario 6.** Unit tests with a fake repository pass, yet the root selects the wrong repository in production. What test type is missing?

**Hint:** **Composition/wiring tests** for each startup configuration. If the real adapter uses a DB/HTTP, add corresponding integration tests.

**Scenario 7.** Before refactoring, a sender was created once per request. Afterward, the root creates one sender for the whole app. Is this purely a syntactic change?

**Hint:** No. It is a **lifecycle/scope** change that can affect state, concurrency, connections, and cleanup. Verify the adapter's contract before sharing instances or switching to a per-request factory.

**Scenario 8.** Two implementations share an interface, yet one writes real notifications to a durable queue while the other prints to the console. Can they be swapped freely in production?

**Hint:** Not if the use case requires durable delivery. The two implementations lack equivalent behavioral guarantees; restrict environments or define more accurate abstractions/contracts.

## 17. Key takeaways

- **Refactoring goal:** consumers **use contracts**, while the composition root **selects and creates implementations**, instead of a service both using and deciding infrastructure details.
- **Move selection, not every rule:** branches driven by startup config belong at the root; conditions driven by business data belong in appropriate policies/use cases.
- **Constructor injection** makes required dependencies visible; global service locators or static factories do not provide the same explicitness.
- **Safe refactoring requires protecting behavior:** characterization tests first, business unit tests and wiring tests after, and integration tests for real adapters.
- **Invalid configuration must be handled intentionally.** Never silently drop back to a default when an operator explicitly asked for another mode with a typo.
- **Scope and ownership can shift when moving instantiation.** Audit sharing, thread safety, closeable resources, and activation timing.
- **DI containers automate wiring; they do not fix coupling or guarantee valid business logic.** Mastering selection migration in plain Java enables disciplined container use.

Whenever you prepare to swap an adapter in legacy code, ask: **"What capability does this class need, why is it choosing the implementation itself, and can that decision move to the root without breaking the business contract?"** Answering those three questions clearly is the first step of a verifiable refactoring to DI.

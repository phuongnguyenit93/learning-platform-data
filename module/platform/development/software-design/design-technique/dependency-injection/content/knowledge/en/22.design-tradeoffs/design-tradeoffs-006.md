# Balancing Extensibility with Avoiding Premature Generalization

## 1. Two common extremes when designing DI

A new application currently sends notifications in only one way. The author might pick one of two extremes:

- **Hard-code everything:** The service calls `new SmtpClient()`, reads configuration, and opens connections itself. When switching to another provider later, the service must change, dragging many tests along with it.
- **Generalize everything from day one:** Create `NotificationProviderFactoryRegistry`, `AbstractNotificationStrategy`, a plugin loader, multiple adapter layers, and intricate scope configurations, even before any concrete need to swap exists.

Both increase the cost of change. One makes future extension hard; the other forces the team to pay today for a future that may never arrive.

In the **Design Tradeoffs** chapter of the **Dependency Injection (DI)** module, the goal is to pick **just enough abstraction for today** while keeping variation points that have significant probability or impact. We use **constructor injection**, a **composition root**, and **plain Java** testing before considering a DI container. These choices serve **Inversion of Control (IoC)**: separating *using dependencies* from *selecting, creating, and assembling dependencies*, rather than maximizing the number of interfaces at any cost.

After this lesson, you will be able to:

1. Distinguish **real extensibility** from **speculative generalization**.
2. Choose the right places for abstractions, constructor injection, factories, decorators, or containers.
3. Keep the composition root simple enough to read and test without mixing infrastructure into business logic.
4. Design evolutionarily: start simple, and add extension points when evidence warrants them.
5. Account for scope, ownership, concurrency, and operational cost when adding implementation variants.

## 2. "Extensible" does not mean "having many layers"

**Extensibility** is the ability to accommodate anticipated changes without forcing widespread edits across unrelated code. A well-extensible system usually has:

- Stable, **meaningful contracts** for business logic.
- **Volatile decisions** concentrated at appropriate boundaries.
- Tests able to swap external collaborators without booting real infrastructure.
- Clarity around **scope, ownership, and lifecycle** when swapping implementations.

**Premature generalization** occurs when you build a generic mechanism before understanding actual variations. Warning signs include many single-implementation interfaces, factories returning only one class, unused optional configs, or an "internal framework" more complex than the original problem.

Do not misread **YAGNI — You Aren't Gonna Need It** as "never create an interface until you have two implementations." Some boundaries are worth separating upfront, such as **databases, payment gateways, email senders, or clocks**: those collaborators have external side effects, are independent of business rules, need fakes in tests, or have their own lifecycles.

Conversely, not every pure computation class needs an interface merely because you are using DI.

### 2.1. Distinguishing four kinds of cost

| Cost | If design is too rigid | If prematurely generalized |
| --- | --- | --- |
| **Business changes** | Must edit many classes coupled to concrete adapters | Must trace multiple delegation layers to change one rule |
| **Reading and debugging** | Hard to separate concerns; dependencies are hidden | Hard to follow call paths through unnecessary registries/factories/strategies |
| **Testing** | Tests touch DB, network, or real wall clock | Tests must assemble a large graph just to check one calculation |
| **Operations and lifecycle** | Resources created/closed in scattered places | Multiple scopes, wrappers, and bindings obscure ownership |

Thus, **fewest lines of code** is not the sole metric either. Balance today's cost, reasonably foreseeable change costs, and the risk of getting the boundary wrong.

## 3. Questions to ask before adding an abstraction

A worthwhile abstraction usually answers an observed need:

| Question | Evidence to inspect | Design direction |
| --- | --- | --- |
| Is this an **infrastructure boundary** or pure logic? | Calls DB, HTTP, files, clock, external systems | Consider a port/interface or existing JDK API such as `Clock` |
| Are there **at least two real variants** to swap? | Requirement to choose email/SMS or local/prod adapters | Keep a shared contract; pick implementation at composition root |
| Does this variation have an **independent reason to change**? | Changing pricing should not touch shipping | Extract cohesive classes/collaborators with distinct responsibilities |
| Do tests need to isolate **external side effects**? | Avoid calling real payment gateway or sending real emails | Inject fakes via constructor; avoid creating infra in services |
| Does initialization have **repeated complex rules**? | Multiple linked resources, configs, validation | Meaningful factory or composition module |
| Is **per-request** selection required? | Tenant or channel depends on runtime data | Contract-based router/provider; do not confuse with startup choice |
| Are there lifecycle risks? | File streams, transactions, pools, background workers | Design ownership and scope **before** adding wrappers |

**Pragmatic rule:** An abstraction should name a **capability or responsibility**, not merely mirror the class expected to be replaced. For example, `ReceiptSender` expresses "sending a receipt"; `IConsoleReceiptSenderFactoryV2` describes implementation details and is likely useless when only one object is needed.

### 3.1. Avoid using "might change someday" as the sole justification

Any class *might* be replaced someday. Using that possibility as justification to wrap every class produces pairs like:

```text
IPriceCalculator -> PriceCalculator
IOrderValidator -> OrderValidator
IOrderMapper -> OrderMapper
IOrderFormatter -> OrderFormatter
... and dozens of single-implementation interfaces with no distinct role
```

These interfaces are not syntactically wrong. The problem is **rising cognitive overhead** without real substitution points, stable contracts, or corresponding test needs. A pure, immutable class with a clear responsibility can be injected via its **concrete type** and still be DI.

### 3.2. DIP does not force every class to have a matching interface

The **Dependency Inversion Principle (DIP)** is about keeping high-level policy independent of low-level details so both depend on appropriate abstractions. A port for a payment system is a classic example. DIP **does not** demand that every object carry a same-named interface just to wear a "SOLID-compliant" badge.

This example still uses DI:

```java
final class PriceCalculator {
    long totalCents(long subtotalCents) {
        if (subtotalCents < 0) {
            throw new IllegalArgumentException("subtotal must be non-negative");
        }
        long tax = Math.multiplyExact(subtotalCents, 5) / 100;
        return Math.addExact(subtotalCents, tax);
    }
}

final class OrderService {
    private final PriceCalculator prices;

    OrderService(PriceCalculator prices) {
        this.prices = java.util.Objects.requireNonNull(prices);
    }
}
```

`PriceCalculator` is a concrete class, yet it is supplied from outside. If this is the sole, pure, stable pricing rule, `PriceCalculatorInterface` is unnecessary for now. Once **multiple valid pricing algorithms** exist under one contract, you have concrete grounds to extract `PricingPolicy` or a business Strategy.

## 4. Spotting premature abstraction through anti-patterns

### 4.1. "An interface for every class"

```java
interface IOrderIdFormatter {
    String format(String raw);
}

final class OrderIdFormatter implements IOrderIdFormatter {
    public String format(String raw) {
        return raw.trim();
    }
}
```

That interface is **probably unhelpful** if there are no variants, no system boundary, no fake needed, and no contract independent of the implementation. A pure stateless class or well-named function is simpler.

Yet if the same formatting behavior must follow multiple market-specific rules, an interface becomes a real extension point. **Context decides, not interface count.**

### 4.2. A factory just to wrap one `new`

```java
final class FormatterFactory {
    OrderIdFormatter create() {
        return new OrderIdFormatter();
    }
}
```

This is valid Java, yet the factory adds no clear benefit when a pure formatter can simply be instantiated at the root. A factory is better justified when **selecting implementations from data or config**, creating short-lived resources per operation, or coordinating multi-step creation with shared invariants.

### 4.3. Registries and service locators hiding dependencies

```java
// Pseudocode illustrating an access style to avoid in business logic.
final class BadOrderService {
    void place(String orderId) {
        ReceiptSender sender = GlobalServices.get(ReceiptSender.class);
        // ...
    }
}
```

`GlobalServices` is undefined, so this snippet does not compile standalone. Its flaw is that `BadOrderService`'s dependencies do not appear in its constructor. Tests must set up global state; missing registrations may fail only when a specific branch runs. **Bringing a DI container into business code via `getBean()` does not turn the design into constructor injection.**

### 4.4. "God Dependencies" and builders masking parameter counts

A class accepting `Dependencies deps` containing DB, HTTP client, logger, cache, and scheduler looks concise while still knowing everything in the system. A long builder does not reduce a service's responsibilities either. Only use a **parameter object** when parameters form **a meaningful concept** with its own invariants, such as `RetryOptions(maxAttempts, timeoutMillis)`.

Do not optimize purely for fewer constructor parameters. Re-examine **behavioral cohesion and reasons to change**. An orchestrator taking four well-defined collaborators can be far healthier than a "manager" taking a registry with access to every collaborator.

## 5. Just-enough design: two real boundaries, one pure calculation class

Let us build a minimal ordering application. Current requirements:

- Compute total with a fixed sample tax rule; **not** multiple pricing policies yet.
- Save orders via a store (potentially a database later).
- Send receipts via a channel (console today, file-writing requirement added afterward).
- Testable without touching files, console, or real wall-clock time.

We choose:

1. `PriceCalculator` as a pure-computation **concrete class**. Do not create `PricingStrategyFactory` yet.
2. `OrderStore` as a **port** because persistence is an external side effect, ideal for swapping fakes or real adapters.
3. `ReceiptSender` as a **port** because sending has external side effects and channel swapping is plausible.
4. `Clock` using the **built-in JDK** abstraction rather than inventing `TimeProvider`.
5. `PlaceOrderService` receives dependencies solely through its constructor. `orderId` and `subtotalCents` belong to each operation and are passed to `place(...)`.

```mermaid
flowchart TB
    Root["Composition root: App"]
    Prices["PriceCalculator<br/>concrete, pure calculation"]
    Store["OrderStore<br/>persistence port"]
    Sender["ReceiptSender<br/>delivery port"]
    Clock["Clock<br/>JDK"]
    Service["PlaceOrderService"]
    ImplStore["InMemoryOrderStore"]
    Console["ConsoleReceiptSender"]
    File["FileReceiptSender<br/>added once requested"]

    Root -->|"creates and configures"| Prices
    Root -->|"creates"| ImplStore
    Root -->|"picks one channel"| Console
    Root -->|"or another option"| File
    Root -->|"supplies"| Clock
    Root -->|"new + inject"| Service
    Service -.->|"PriceCalculator"| Prices
    Service -.->|"OrderStore"| Store
    Service -.->|"ReceiptSender"| Sender
    Service -.->|"Clock"| Clock
    ImplStore -.->|"implements"| Store
    Console -.->|"implements"| Sender
    File -.->|"implements"| Sender
```

This graph contains **exactly the relationships needed today**. When only console exists, the root creates console. When the file requirement arrives, we add the file adapter and a selection branch at the root; `PlaceOrderService` does not change.

## 6. Complete evolutionary Java example

The code below shows **the state after the second requirement arrives** (console or file), making the extension point clear. Starting with console only, you can omit `FileReceiptSender` and the `file` branch in the root without touching the business service.

Create **`App.java`** with **JDK 11 or later**:

```java
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.time.Clock;
import java.time.Instant;
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

// Data model; immutable at the field level.
final class Order {
    private final String id;
    private final long subtotalCents;
    private final long totalCents;
    private final Instant createdAt;

    Order(String id, long subtotalCents, long totalCents, Instant createdAt) {
        this.id = Objects.requireNonNull(id, "id");
        this.subtotalCents = subtotalCents;
        this.totalCents = totalCents;
        this.createdAt = Objects.requireNonNull(createdAt, "createdAt");
    }

    String id() { return id; }
    long subtotalCents() { return subtotalCents; }
    long totalCents() { return totalCents; }
    Instant createdAt() { return createdAt; }
}

// No interface created for a pure rule that currently has no variants.
final class PriceCalculator {
    long totalCents(long subtotalCents) {
        if (subtotalCents < 0) {
            throw new IllegalArgumentException("subtotal must be non-negative");
        }
        // Simulated 5% tax, rounded down to whole cents.
        long tax = Math.multiplyExact(subtotalCents, 5) / 100;
        return Math.addExact(subtotalCents, tax);
    }
}

// Two ports with external side effects: saving and sending receipts.
interface OrderStore {
    void save(Order order);
}

interface ReceiptSender {
    void send(Order order) throws IOException;
}

// Simple adapter for demonstration.
final class InMemoryOrderStore implements OrderStore {
    private final Map<String, Order> saved = new HashMap<>();

    @Override
    public void save(Order order) {
        saved.put(order.id(), order);
    }

    Order find(String id) {
        return saved.get(id);
    }
}

final class ConsoleReceiptSender implements ReceiptSender {
    @Override
    public void send(Order order) {
        System.out.println(
            "RECEIPT " + order.id() + ": " + order.totalCents() + " cents");
    }
}

// Added only when the file-channel requirement genuinely arrives.
final class FileReceiptSender implements ReceiptSender, AutoCloseable {
    private final BufferedWriter writer;

    FileReceiptSender(Path path) throws IOException {
        writer = Files.newBufferedWriter(
            path,
            StandardCharsets.UTF_8,
            StandardOpenOption.CREATE,
            StandardOpenOption.APPEND
        );
    }

    @Override
    public void send(Order order) throws IOException {
        writer.write(
            "RECEIPT " + order.id() + ": " + order.totalCents() + " cents");
        writer.newLine();
    }

    @Override
    public void close() throws IOException {
        writer.close();
    }
}

// Business service knows no concrete adapters and reads no config itself.
final class PlaceOrderService {
    private final PriceCalculator prices;
    private final OrderStore orders;
    private final ReceiptSender receipts;
    private final Clock clock;

    PlaceOrderService(
            PriceCalculator prices,
            OrderStore orders,
            ReceiptSender receipts,
            Clock clock) {
        this.prices = Objects.requireNonNull(prices, "prices");
        this.orders = Objects.requireNonNull(orders, "orders");
        this.receipts = Objects.requireNonNull(receipts, "receipts");
        this.clock = Objects.requireNonNull(clock, "clock");
    }

    Order place(String id, long subtotalCents) throws IOException {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("order id must not be blank");
        }
        long total = prices.totalCents(subtotalCents);
        Order order = new Order(id, subtotalCents, total, Instant.now(clock));

        orders.save(order);
        receipts.send(order);
        return order;
    }
}

public final class App {
    public static void main(String[] args) throws IOException {
        // Composition root: build graph, select adapter from startup arg.
        PriceCalculator prices = new PriceCalculator();
        OrderStore store = new InMemoryOrderStore();
        Clock clock = Clock.systemUTC();
        String mode = args.length == 0 ? "console" : args[0];

        if ("console".equals(mode)) {
            run(prices, store, new ConsoleReceiptSender(), clock);
        } else if ("file".equals(mode)) {
            // Root owns FileReceiptSender; service only borrows ReceiptSender.
            try (FileReceiptSender sender =
                     new FileReceiptSender(Path.of("receipts.log"))) {
                run(prices, store, sender, clock);
            }
        } else {
            throw new IllegalArgumentException("Unknown mode: " + mode);
        }
    }

    private static void run(
            PriceCalculator prices,
            OrderStore store,
            ReceiptSender sender,
            Clock clock) throws IOException {
        PlaceOrderService service =
            new PlaceOrderService(prices, store, sender, clock);
        Order order = service.place("O-100", 10_000);
        System.out.println("Created at " + order.createdAt());
    }
}
```

Run with Java 11+:

```bash
javac App.java
java App
java App file
```

In console mode, the program prints a receipt of **10,500 cents** (10,000 + 5% sample tax) and the creation timestamp. In file mode, it appends the receipt to `receipts.log` and prints the timestamp to console. The timestamp changes per run; the file uses **append** mode, so subsequent runs keep prior entries.

**Limitations to note:**

- `InMemoryOrderStore` uses a `HashMap` purely for sequential demonstration; do not share it across multiple threads without synchronization.
- Rounding tax down in the example is an illustrative technical rule, not real tax law.
- The `save` followed by `send` steps are **not atomic**. If sending the receipt fails, the order is already saved. Real apps must explicitly design retries, outbox, delivery state, or idempotency, rather than relying on DI to handle it.
- `FileReceiptSender` is not designed for concurrent `send` and `close`; the root must ensure no consumer remains active before closing.

### 6.1. The level of abstraction in the example is intentional

| Component | Designed this way because… | What was intentionally omitted? |
| --- | --- | --- |
| Concrete `PriceCalculator` | Pure calculation with no current variants | `PriceCalculatorFactory` or `TaxStrategyRegistry` |
| `OrderStore` interface | Decouples use case from persistence with external effects | Generic query DSL, complex repository base class |
| `ReceiptSender` interface | Decouples delivery channel, easy fakes, real variant exists | Plugin loader or dynamic per-tenant routing |
| JDK `Clock` | Enables deterministic time in tests | Redundant `CustomTimeProvider` interface |
| `App` composition root | Clear wiring in a few lines and manages file lifecycle | DI container just to construct four objects |

Notice that adding `FileReceiptSender` **did not change `PlaceOrderService`'s signature**. Only the composition root gained a new selection branch. That is practical extensibility without needing a generic plugin framework.

## 7. Testing: verifying extension points through behavior

An "extensible" design should be proven by **swapping adapters without editing the use case**. With constructor injection, fakes stand in for real files.

Create **`AppTest.java`** in the same directory as `App.java`:

```java
import java.io.IOException;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;

public final class AppTest {
    public static void main(String[] args) throws IOException {
        testBusinessWithFakePorts();
        testInvalidInputDoesNotTouchPorts();
        testSendFailureIsNotSilentlyHidden();
        System.out.println("PASS");
    }

    static void testBusinessWithFakePorts() throws IOException {
        List<String> calls = new ArrayList<>();
        List<Order> saved = new ArrayList<>();
        List<Order> sent = new ArrayList<>();

        OrderStore store = order -> {
            calls.add("save:" + order.id());
            saved.add(order);
        };
        ReceiptSender sender = order -> {
            calls.add("send:" + order.id());
            sent.add(order);
        };

        Instant fixed = Instant.parse("2025-03-01T00:00:00Z");
        Clock clock = Clock.fixed(fixed, ZoneOffset.UTC);
        PlaceOrderService service = new PlaceOrderService(
            new PriceCalculator(), store, sender, clock);

        Order result = service.place("O-test", 10_000);
        check(result.totalCents() == 10_500, "wrong total");
        check(result.createdAt().equals(fixed), "wrong timestamp");
        check(saved.size() == 1 && saved.get(0) == result,
              "order not saved");
        check(sent.size() == 1 && sent.get(0) == result,
              "receipt not sent");
        check(calls.equals(List.of("save:O-test", "send:O-test")),
              "wrong call order: " + calls);
    }

    static void testInvalidInputDoesNotTouchPorts() throws IOException {
        List<String> calls = new ArrayList<>();
        OrderStore store = order -> calls.add("save");
        ReceiptSender sender = order -> calls.add("send");
        PlaceOrderService service = new PlaceOrderService(
            new PriceCalculator(), store, sender, Clock.systemUTC());

        try {
            service.place(" ", 1_000);
            throw new AssertionError("expected invalid id");
        } catch (IllegalArgumentException expected) {
            // Blank ID is rejected before any external side effects.
        }
        try {
            service.place("O-2", -1);
            throw new AssertionError("expected invalid amount");
        } catch (IllegalArgumentException expected) {
            // Negative value is rejected by PriceCalculator.
        }
        check(calls.isEmpty(), "side effects happened for invalid input");
    }

    static void testSendFailureIsNotSilentlyHidden() {
        List<String> calls = new ArrayList<>();
        OrderStore store = order -> calls.add("save");
        ReceiptSender failing = order -> {
            calls.add("send");
            throw new IOException("simulated transport failure");
        };
        PlaceOrderService service = new PlaceOrderService(
            new PriceCalculator(), store, failing, Clock.systemUTC());

        try {
            service.place("O-fail", 100);
            throw new AssertionError("expected IOException");
        } catch (IOException expected) {
            check("simulated transport failure".equals(expected.getMessage()),
                  "wrong failure cause");
        }
        check(calls.equals(List.of("save", "send")),
              "unexpected failure path: " + calls);
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
```

Compile and run:

```bash
javac App.java AppTest.java
java AppTest
```

Expected output:

```text
PASS
```

These tests use no mocking framework, real files, DI container, or real wall clock for time assertions. **The exact same constructor** of `PlaceOrderService` is used at runtime and in unit tests. We verify business coordination, while real file-adapter tests can be written separately using temporary files and controlled cleanup.

**Read the failure test carefully:** when `send` throws `IOException`, `save` has already occurred. The test neither treats that as "success" nor claims any rollback occurred. This reminds us that swappable implementations do not replace use-case consistency design.

## 8. Evolving the design across three requirement milestones

One way to guard against premature generalization is to **document the triggers that justify extending**, rather than prebuilding every possibility.

### Milestone A — Console only

While the application is in a learning phase or small prototype:

```java
PriceCalculator prices = new PriceCalculator();
OrderStore store = new InMemoryOrderStore();
ReceiptSender sender = new ConsoleReceiptSender();
PlaceOrderService service =
    new PlaceOrderService(prices, store, sender, Clock.systemUTC());
```

This is manual DI. Ports mark external side-effect boundaries, with no factories, profiles, or containers yet.

### Milestone B — File output needed in one environment

Simply add `FileReceiptSender` and move channel selection into the root as in Section 6. You must consider **creating/closing the file writer**, since the new implementation carries a resource that console did not. Behaviorally, `PlaceOrderService` stays untouched.

**Watch out:** Do not read `mode` inside every `place` call and `new FileReceiptSender` per order when the real requirement is choosing a channel once at startup. Doing so both hides selection and needlessly opens/closes files.

### Milestone C — Product needs per-tenant channel selection

At this point, a startup `if/else` is **no longer sufficient** because selection varies per operation. That is concrete evidence to create a **router or factory with a clear contract**, such as:

```java
// API sketch when multi-tenant selection genuinely arrives.
interface TenantReceiptRouter {
    ReceiptSender senderFor(String tenantId);
}
```

You must decide who owns returned senders, whether they are cached, whether they must be closed, and when tenant config updates take effect. If a tenant switches providers mid-flight while a request is sending, safe transition semantics are needed. **Do not build any of that at Milestone A just from imagining multi-tenancy.**

Once many complex implementations exist and wiring turns repetitive, you can expand **factories** or adopt a **DI container**. Even then, consumers should declare dependencies via constructors rather than querying a registry or bean context inside business code.

### 8.1. Decision table when new requirements arrive

| New requirement | Minimal first intervention | Expand further only when… |
| --- | --- | --- |
| Change file path on deploy | Configure at composition root | Live reload without restart is required |
| Add a second sender at startup | New adapter + root selection branch | Many adapters exist with repetitive setup |
| Need two market-specific tax algorithms | Define business `TaxPolicy` contract | Policy selection logic grows complex/dynamic |
| Record metrics around sender | Decorator injecting same `ReceiptSender` | Many wrappers need automated config |
| Open a stream per request | Inject stream-opening factory; caller owns resource | Many resource types or complex pooling needed |
| Support multiple tenants concurrently | Per-tenant router/factory | Hot reload, caching, per-tenant lifecycles required |
| Large object graph hard to wire | Split composition root by module | A DI framework genuinely cuts maintenance cost |

## 9. Comparing design options by cost of change

Instead of asking "Should we use a pattern?", ask: **When a known change arrives, which places must be edited and re-tested?**

```text
Design A (hard-coded):
  OrderService calls new ConsoleReceiptSender itself
  -> to add file: edit OrderService + business tests

Design B (just enough):
  OrderService accepts ReceiptSender
  -> to add file: add FileReceiptSender + edit composition root

Design C (premature):
  Registry -> ProviderResolver -> Factory -> AbstractPlugin -> Sender
  -> even for console: must configure and understand unneeded layers
```

**Design B** may add one interface and a few lines of wiring compared to A, yet creates a crucial change boundary. C rarely pays off when only two startup-selected channels exist.

A qualitative comparison:

```text
Expected total cost ≈
  current implementation cost
  + cost of maintaining and learning the architecture
  + cost of likely changes
  + lifecycle/behavioral bug risk
```

This is **not a quantitative formula**. It reminds the team to weigh both "what we pay today" and "what we may pay later." Forecasting is uncertain; rely on concrete requirements, change history, and test-backed refactoring capability.

### 9.1. Do not optimize for every conceivable future

When requirements are unclear, design to make **later refactoring cheap**: separate I/O from business rules, keep constructors explicit, test key behavior, and avoid mutable static state or scattered config reads. That is very different from **pre-building a plugin framework** for unconfirmed scenarios.

A small pure class can have an interface extracted once a second requirement appears; Java lets you adjust dependency types at the root and consumer with fairly narrow impact when responsibilities are already well separated.

## 10. Real constraints: scope, ownership, and concurrency

Adapter swappability is only sustainable when **dependency lifecycles are respected**.

### 10.1. A new implementation can bring new resources

`ConsoleReceiptSender` owns no closable file. `FileReceiptSender` owns a `BufferedWriter` and implements `AutoCloseable`. When file mode is chosen, the **composition root** opens and closes the resource in `try-with-resources` after the service finishes.

`PlaceOrderService` receives `ReceiptSender` solely for usage; that interface has no `close()`, so the service cannot accidentally close a shared dependency. Yet if the root later supplies an HTTP client backed by a connection pool, you must follow that client's true closing contract rather than guessing from a generic type.

**Do not create a generic `ClosableEverything` interface** just to make all adapters look uniform when consumers should not have closing authority. Closing belongs to the owner, not business operations.

### 10.2. Dependency scope must encompass the consumer

If a service is an application-wide singleton, do not inject a single-request stream directly into it. To open a fresh stream per operation, inject a factory with a clear contract:

```java
interface InputFactory {
    // Each open() returns a fresh stream; caller owns and must close it.
    java.io.InputStream open() throws java.io.IOException;
}

final class ImportService {
    private final InputFactory inputs;

    ImportService(InputFactory inputs) {
        this.inputs = java.util.Objects.requireNonNull(inputs);
    }

    long countBytes() throws java.io.IOException {
        try (java.io.InputStream stream = inputs.open()) {
            long count = 0;
            while (stream.read() != -1) {
                count++;
            }
            return count;
        }
    }
}
```

Here, the **injected factory** is a stable dependency; the **returned stream** is a short-lived resource owned by each call. That is a factory with a **clear reason to exist**, unlike one merely wrapping `new` on a pure object.

### 10.3. Sharing instances requires checking thread safety

The root may inject the same sender into multiple services or threads. `final` on a constructor field only prevents reassigning the reference; it does not make a stateful adapter thread-safe. `BufferedWriter` in the example is not designed for concurrent multi-threaded writes or closing mid-write. When shared on a server, you need serialization, queuing, or an implementation with proper concurrency contracts.

**Real concurrent throughput requirements** are the evidence that justifies investing in such mechanisms. You do not need to build a generic concurrent message bus on day one, nor should you treat a sequential demo as production-ready.

## 11. When is a DI container a reasonable tradeoff?

A DI container helps register, locate, instantiate, and manage an object graph, especially when you have:

- Many modules and hundreds of components needing consistent configuration.
- Profiles, qualifiers, conditional bindings, or variants that genuinely exist.
- Bean scopes/lifecycles that the team understands and needs automated.
- Framework integrations (HTTP endpoints, transactions, security, messaging) used by the project.

However, containers also add costs: conventions/annotations, initialization order, missing/ambiguous binding errors, lifecycle hooks, and context test overhead. **Do not adopt a container merely to avoid writing a few `new` lines** when plain Java is already clear.

| Option | Benefits | Costs/limitations |
| --- | --- | --- |
| **Manual DI** | Explicit, easy to debug, fast unit tests, minimal library dependencies | Long root in large graphs; repetitive wiring if unorganized |
| **Dedicated factories** | Encapsulates meaningful creation, manages short-lived resources | Extra APIs and ownership contracts to maintain |
| **Module composition** | Organizes wiring by feature area while keeping root clear | Must avoid devolving into a global service locator |
| **DI container** | Automates graph resolution, scopes, and rich configuration modes | Adds lifecycle/annotation/config tests and framework rules |

**Do not let adopting a container invert DIP.** Even with Spring or another framework, a business service can still accept only `OrderStore`, `ReceiptSender`, and `Clock` via its constructor. The container lives at the configuration boundary; there is no need to pass `ApplicationContext` into every service.

## 12. Pragmatic workflow when deciding on abstractions

A review process that fits in a short design discussion:

1. **State today's requirement in plain words.** "In environment B, write receipts to a file instead of console," not "we need a future provider architecture."
2. **Isolate what actually varies.** The delivery channel is an adapter; the tax rule has not changed.
3. **Pick the smallest contract that remains meaningful.** `ReceiptSender.send(Order)` instead of an all-purpose plugin API.
4. **Wire at the composition root.** Bean/adapter choices must be explicit and verified at startup.
5. **Write behavior-preserving tests.** Swap in a fake sender; verify save/send/time without real infrastructure.
6. **Check scope and resources.** Does the new adapter have `close()`? Does the root close it at the right moment?
7. **Record triggers for future expansion.** Add a router only when per-tenant selection arrives; add a container only when wiring pain is real.
8. **Refactor when evidence appears.** Clean up unused APIs; do not keep speculative abstractions "just in case."

### 12.1. What can a brief architecture decision note look like?

```text
Decision: ReceiptSender is a port injected into OrderService via constructor.
Current state: root uses ConsoleReceiptSender.
Reason: sending receipts is swappable I/O and tests must isolate it.
Not doing now: plugin registry, hot reload, per-tenant routing.
Revisit trigger: requirement for multiple channels within a single process.
Risk: if an adapter holds resources, the owner must manage close/shutdown.
```

This is an example decision note, not a file required in the lesson project. A brief note like this helps teammates understand **why generic mechanisms were intentionally omitted**, rather than thinking the team overlooked extensibility.

## 13. Common mistakes

| Symptom | Consequence | Balanced direction |
| --- | --- | --- |
| "Every class needs an interface" | Extra navigation and meaningless naming | Place interfaces at real change boundaries |
| "No second implementation means no interface" | Couples business logic to real DB/network | Weigh external boundaries and test needs |
| Factory merely returns a single pure object | Unnecessary layer | Call `new` directly at root when clear enough |
| Global registry called from inside services | Hidden dependencies, hard tests, late runtime failures | Constructor injection and explicit root |
| Builder holding all services just to shrink params | Hides a class doing too much | Split cohesive responsibilities instead of changing syntax |
| Adding plugin loader because "there will be many providers" | Must maintain config/versioning/lifecycle without demand | Start with a small interface and manual wiring |
| Hard-coding adapters directly in use cases | Every channel swap edits business logic | Inject ports and select adapters at root |
| Using a DI container as a service locator | Business logic depends directly on framework | Let the container wire the graph at the boundary |
| Swapping implementations while ignoring `close()` | Double-close, use-after-close, or resource leaks | Clear ownership and matching scopes |
| Predicting all variants without testing behavior | Multi-layered APIs where core logic still breaks | Test a real use case before adding extension points |
| Adding abstractions when the real bug is consistency | Leaves partial side effects unsolved | Design explicit transactions/idempotency |
| Moving startup choices into every request | Hard to reproduce behavior; constant resource allocation | Distinguish startup selection from runtime selection |

## 14. Practice exercises

**Exercise 1 — Which interfaces are worth keeping?** A `UserService` has `EmailClient` calling a real API, `NameNormalizer` doing only trim/lowercase, and `Clock`. Choose which dependencies warrant their own abstraction right now.

*Hint:* The email API is an external boundary worth decoupling; the pure normalizer can stay a concrete class. `Clock` is already a JDK abstraction, so no custom interface is needed.

**Exercise 2 — Incremental refactoring.** Starting from `PlaceOrderService` in Section 6, the product adds `SmsReceiptSender` selected at startup. Which files/classes must change? Which parts should remain untouched?

*Hint:* Add the `ReceiptSender` implementation and root configuration; `PlaceOrderService`'s contract and pricing stay untouched.

**Exercise 3 — When is a factory needed?** An app currently always uses one immutable `PriceCalculator`. A teammate proposes a three-level `PriceCalculatorFactory` hierarchy. Identify two concrete conditions that would make a factory worthwhile.

*Hint:* Creating multiple calculator variants from runtime data under a clear contract, or genuinely complex/repetitive initialization with invariants. "Prices might change someday" alone is not enough.

**Exercise 4 — Builder or split the class?** An `AccountManager` needs a repository, email sender, fraud gateway, invoice client, audit log, scheduler, and file writer. Propose how to check whether the class holds too many responsibilities before introducing a builder.

*Hint:* Draw a dependency matrix per method/use case, checking independent reasons to change and resource scopes. A builder can shorten the constructor without reducing coupling.

**Exercise 5 — Two lifetimes.** `ImportService` lives for the entire application, yet each import needs a fresh `InputStream`. Should you use a singleton stream, a factory, or pass the stream directly? Who closes it?

*Hint:* The stream belongs to the operation; either inject a factory whose contract states each `open()` returns a caller-owned stream, or accept the stream from the caller under an explicit ownership contract.

**Exercise 6 — Test analysis.** Based on `AppTest`, a fake `ReceiptSender` throws `IOException` after `OrderStore.save` succeeds. What does this test prove, and what does it not prove?

*Hint:* It proves ordering and error propagation; it does not prove rollback. Clarify retry/outbox/idempotency requirements before re-running the whole workflow.

**Exercise 7 — Cost of change.** Compare three approaches: service calling `new` itself, constructor injection + root, and a generic plugin registry. With one console channel and one fixed file requirement, which is easiest to explain, test, and operate?

*Hint:* Balance today's cost with confirmed changes; avoid judging solely by class count or line count.

## 15. Code review checklist

1. **Is there evidence for the variation point?** Product requirement, two real adapters, external boundary, or just speculation?
2. **Does the abstraction express a stable capability?** Or merely copy an implementation's name?
3. **Does the constructor expose required dependencies?** Any service locator or inline infrastructure `new` in business logic?
4. **Is any pure class forced into an unnecessary interface?** Can the concrete class be injected instead of building hierarchies?
5. **Is selection logic in the right place?** Composition root picks at startup; router/factory only when needed at runtime?
6. **Are lifecycles sound?** Does a new adapter introduce files, sockets, pools, or request scopes needing different management?
7. **Do tests focus on behavior?** Using fakes via constructor and testing failure paths instead of relying on a framework?
8. **Can the maintenance cost of the new abstraction be articulated?** Who configures, debugs, versions, and cleans it up?
9. **How many places does a known change touch?** Are business services decoupled from adapters without bloating the graph needlessly?
10. **Are revisit conditions explicit?** Does the team know when to introduce a factory, Strategy, decorator, or DI container?

## 16. Summary

**Good DI design does not try to predict every future variant.** It makes required dependencies visible, keeps instantiation and wiring at the **composition root**, and builds **just enough** abstraction around meaningful change boundaries. An interface for an I/O port can be highly valuable; an interface for every pure calculation is usually premature.

Start with **constructor injection and plain Java**, write tests to protect behavior, and add adapters, factories, Strategies, decorators, or a DI container **when real requirements justify them**. Whenever extending, re-check **scope, ownership, thread safety, and failure semantics**: swappable implementations must never come at the cost of prematurely closed resources, duplicated side effects, or opaque configuration.

The goal is not having the most abstraction layers, but **changing the right places at reasonable cost and risk**—keeping the system simple enough to understand today and flexible enough to evolve once needs are confirmed.

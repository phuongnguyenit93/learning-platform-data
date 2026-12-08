# Explicitness, Navigability, and Composition Cost

**Dependency Injection (DI)** enables a business class to receive its collaborators from outside instead of locating or creating them itself. However, after refactoring code to constructor injection, a development team still needs to decide whether to **wire the object graph in plain Java, split it into factories, or delegate that job to a DI container**.

This decision is not merely about the number of `new` statements. It has at least three dimensions:

1. **Explicitness:** By looking at a class, can you tell which dependencies it needs, and by looking at the startup boundary, can you tell which implementation is selected?
2. **Navigability:** When reading, reviewing, or debugging, how quickly can you trace from an entry point to a service, its bindings, and its actual implementation?
3. **Composition cost:** How much code or configuration must be written, changed, verified, initialized, and managed to build a valid object graph?

This lesson belongs to the **Design Tradeoffs** chapter of the Dependency Injection module. We will compare these options using a Java 17 use case, practice constructor injection and a composition root in plain Java, and examine when a DI container provides greater benefit than its cognitive overhead.

> **No option wins in every case.** Explicit composition code can be easy to read yet verbose when the graph grows large; a container can reduce boilerplate yet scatter implementation selection details. The goal is to make dependencies clear, control behavior, and keep the cost of change appropriate to the application's scale.

## 1. Explicitness about *dependencies* does not equal explicitness about *composition*

Suppose a class handles order checkout:

```java
final class CheckoutService {
    private final Catalog catalog;
    private final PricePolicy pricing;
    private final ReceiptSink receipts;

    CheckoutService(
            Catalog catalog,
            PricePolicy pricing,
            ReceiptSink receipts) {
        this.catalog = Objects.requireNonNull(catalog);
        this.pricing = Objects.requireNonNull(pricing);
        this.receipts = Objects.requireNonNull(receipts);
    }
}
```

*This is a structural excerpt; the full types appear in the example in Section 4.*

The constructor signature states the **direct dependencies** of `CheckoutService`. This is **explicitness at the consumer class level**. From the constructor alone, however, we do not yet know:

- Whether `Catalog` is implemented using a map, a database, or an HTTP client.
- Whether `PricePolicy` applies standard or promotional pricing.
- Whether `ReceiptSink` is shared with other services.
- Whether the three collaborators are created at startup, per request, or per resolution.
- Who is responsible for closing resources if an implementation holds off-heap resources.

Those decisions belong to **composition**, which can be expressed through Java statements, factory modules, or container configuration.

```text
Explicitness in the class:
  CheckoutService(Catalog, PricePolicy, ReceiptSink)
                  │          │              │
                  ▼          ▼              ▼
          Need for collaborators

Explicitness in composition:
  InMemoryCatalog ───────────┐
  StandardPricePolicy ───────┼──► new CheckoutService(...)
  InMemoryReceiptSink ───────┘
```

Do not conflate these two levels. Constructor injection keeps the **usage requirements** easy to observe, even when a container manages **selection and instantiation**. Conversely, a composition root with hundreds of `new` statements can still coexist with services using a Service Locator and hidden dependencies; having many `new` statements does not by itself prove proper DI.

## 2. "Navigability" is a property of the entire graph

A developer regularly has to answer practical questions:

- Which class receives an HTTP request or CLI command?
- Where is the running class instantiated?
- Which implementation is bound to this interface in the current environment?
- If a constructor parameter is added, which wiring points must be updated?
- When an error occurs, which dependency path leads to that implementation?
- If a client is closed prematurely, who is the owner and where is `close()` called?

These questions require several kinds of navigation:

| Navigation type | Starting from | Goal |
|---|---|---|
| **Along the call path** | Entry point | Use cases and collaborators invoked during handling |
| **Back to creation site** | A service | Composition root, factory, or registration that creates it |
| **From abstraction to implementation** | Interface | Binding/qualifier and concrete class per configuration |
| **By lifecycle** | Resource or scope | Where it is created, shared, stopped, and closed |
| **By change impact** | Constructor or contract | Places that need updating when the contract changes |

An IDE can find `new CheckoutService(...)` very easily if the project uses direct Java wiring. With a container, you may need to search across annotations, registration modules, configuration classes, bean factories, or generated sources. This **does not mean containers are always harder to debug**: frameworks with dependency graph reports, diagnostics, validation, and strong IDE plugins can make binding paths easier to inspect than a scattered collection of hand-written factories.

**Navigability is not simply inversely proportional to the number of files.** A 2,000-line composition root not organized into modules is also hard to read; a graph split into a few clearly named factory modules called from a single root can be easier to trace.

## 3. Three ways to assemble the same object graph

Consider an ordering application with the following relationships:

```text
Main / Composition Root
    │
    ├── Catalog ─────────────────┐
    │                            │
    ├── PricePolicy ─────────────┤
    │                            ▼
    ├── ReceiptSink ────────► CheckoutService
    │                            │
    │                            ▼
    └──────────────────────► CheckoutHandler
                                 │
                                 ▼
                        handle(orderId, sku, qty)
```

Three approaches can produce the same graph in terms of behavior.

### Option A — Direct wiring in Java

```java
Catalog catalog = new InMemoryCatalog(products);
PricePolicy pricing = new StandardPricePolicy();
ReceiptSink sink = new InMemoryReceiptSink();

CheckoutService service =
    new CheckoutService(catalog, pricing, sink);
CheckoutHandler handler = new CheckoutHandler(service);
```

**Benefits:** Creation order, implementations, and shared references are immediately visible at the root. The Java compiler checks types and constructor signatures.

**Costs:** When the application has multiple entry points or hundreds of registrations, the root can become long, duplicate instantiation logic, and make it hard to maintain proper scopes if poorly organized.

### Option B — Clearly named wiring factories/modules

```java
Catalog catalog = CatalogModule.create(settings);
PricePolicy pricing = PricingModule.create(settings);
CheckoutService service =
    CheckoutModule.create(catalog, pricing, sink);
```

*These factories are illustrative pseudocode and are not part of the runnable example in Section 4.*

**Benefits:** Splits configuration work along module boundaries and keeps the root from turning into a massive file, while the flow from root to modules remains navigable via Java calls.

**Costs:** If factories call a global registry or silently instantiate other clients, dependencies and ownership can become obscured. Do not turn factory modules into pass-through layers with no distinct responsibility.

### Option C — Container registration and resolution

```text
register(Catalog, InMemoryCatalog)
register(PricePolicy, StandardPricePolicy)
register(ReceiptSink, InMemoryReceiptSink)
register(CheckoutService)
register(CheckoutHandler)

handler = container.resolve(CheckoutHandler)
```

*This is intentionally pseudocode: syntax, default scopes, and validation differ across containers.*

**Benefits:** Reduces repetitive wiring and can support scopes, qualifiers, lifecycle management, validation, and framework integration.

**Costs:** Determining which `PricePolicy` implementation `CheckoutService` receives may require tracing registrations and profiles/configs. Missing-binding errors may be caught at build time, startup, or resolution time depending on the mechanism and eager/lazy initialization.

All three options can still be DI as long as business classes **receive collaborators through their constructors**. A container does not automatically produce good design, and manual wiring is not a primitive design to be replaced at all costs.

## 4. Complete Java 17 example: an explicit, traceable graph

The example allows selecting either a **standard** or **10% promotional** pricing policy at the composition root. `CheckoutService` does not read configuration or instantiate the policy itself; the handler only converts per-call inputs into a request. An in-memory sink records checkout receipts so tests can observe side effects.

Save the entire code to `ExplicitWiringDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;

public final class ExplicitWiringDemo {

    enum PricingMode {
        STANDARD, PROMO
    }

    record Product(String sku, long unitPriceVnd) {
        Product {
            if (sku == null || sku.isBlank()) {
                throw new IllegalArgumentException(
                    "sku must not be blank");
            }
            if (unitPriceVnd < 0) {
                throw new IllegalArgumentException(
                    "unitPriceVnd must not be negative");
            }
        }
    }

    record CheckoutRequest(
            String orderId, String sku, int quantity) {
        CheckoutRequest {
            if (orderId == null || orderId.isBlank()) {
                throw new IllegalArgumentException(
                    "orderId must not be blank");
            }
            if (sku == null || sku.isBlank()) {
                throw new IllegalArgumentException(
                    "sku must not be blank");
            }
            if (quantity <= 0) {
                throw new IllegalArgumentException(
                    "quantity must be positive");
            }
        }
    }

    record Receipt(
            String orderId, String sku, int quantity,
            long totalVnd) {}

    @FunctionalInterface
    interface Catalog {
        Optional<Product> find(String sku);
    }

    @FunctionalInterface
    interface PricePolicy {
        long total(Product product, int quantity);
    }

    @FunctionalInterface
    interface ReceiptSink {
        void save(Receipt receipt);
    }

    static final class InMemoryCatalog implements Catalog {
        private final Map<String, Product> products;

        InMemoryCatalog(Map<String, Product> products) {
            this.products = Map.copyOf(
                Objects.requireNonNull(products, "products"));
        }

        @Override
        public Optional<Product> find(String sku) {
            return Optional.ofNullable(products.get(sku));
        }
    }

    static final class StandardPricePolicy
            implements PricePolicy {

        @Override
        public long total(Product product, int quantity) {
            return Math.multiplyExact(
                product.unitPriceVnd(), quantity);
        }
    }

    static final class PromoPricePolicy
            implements PricePolicy {

        @Override
        public long total(Product product, int quantity) {
            long subtotal = Math.multiplyExact(
                product.unitPriceVnd(), quantity);
            return subtotal - subtotal / 10;
        }
    }

    static final class InMemoryReceiptSink
            implements ReceiptSink {

        private final List<Receipt> saved = new ArrayList<>();

        @Override
        public void save(Receipt receipt) {
            saved.add(Objects.requireNonNull(receipt));
        }

        List<Receipt> snapshot() {
            return List.copyOf(saved);
        }
    }

    // Business service knows the contracts, not concrete classes.
    static final class CheckoutService {
        private final Catalog catalog;
        private final PricePolicy pricing;
        private final ReceiptSink receipts;

        CheckoutService(
                Catalog catalog,
                PricePolicy pricing,
                ReceiptSink receipts) {
            this.catalog = Objects.requireNonNull(
                catalog, "catalog");
            this.pricing = Objects.requireNonNull(
                pricing, "pricing");
            this.receipts = Objects.requireNonNull(
                receipts, "receipts");
        }

        Receipt checkout(CheckoutRequest request) {
            Objects.requireNonNull(request, "request");

            Product product = catalog.find(request.sku())
                .orElseThrow(() -> new IllegalArgumentException(
                    "Unknown SKU: " + request.sku()));

            long amount = pricing.total(
                product, request.quantity());

            Receipt receipt = new Receipt(
                request.orderId(),
                product.sku(),
                request.quantity(),
                amount);

            receipts.save(receipt);
            return receipt;
        }
    }

    // Entry point of the example; does not know how dependencies are created.
    static final class CheckoutHandler {
        private final CheckoutService service;

        CheckoutHandler(CheckoutService service) {
            this.service = Objects.requireNonNull(
                service, "service");
        }

        String handle(String orderId, String sku, int quantity) {
            Receipt receipt = service.checkout(
                new CheckoutRequest(orderId, sku, quantity));

            return "ACCEPTED " + receipt.orderId()
                + " total=" + receipt.totalVnd() + " VND";
        }
    }

    // Graph object solely for observing results at the composition root in the demo.
    record Graph(
            CheckoutHandler handler,
            InMemoryReceiptSink receiptSink) {}

    // Composition root: selects, creates, and wires instances.
    static Graph assemble(PricingMode mode) {
        Objects.requireNonNull(mode, "mode");

        Catalog catalog = new InMemoryCatalog(
            Map.of("BOOK", new Product("BOOK", 50_000L)));

        PricePolicy pricing = switch (mode) {
            case STANDARD -> new StandardPricePolicy();
            case PROMO -> new PromoPricePolicy();
        };

        InMemoryReceiptSink receipts =
            new InMemoryReceiptSink();

        CheckoutService checkout = new CheckoutService(
            catalog, pricing, receipts);

        CheckoutHandler handler =
            new CheckoutHandler(checkout);

        return new Graph(handler, receipts);
    }

    public static void main(String[] args) {
        Graph standard = assemble(PricingMode.STANDARD);
        System.out.println(
            standard.handler().handle(
                "ORDER-1", "BOOK", 2));
        System.out.println(
            "saved=" + standard.receiptSink().snapshot().size());

        Graph promo = assemble(PricingMode.PROMO);
        System.out.println(
            promo.handler().handle(
                "ORDER-2", "BOOK", 2));
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac ExplicitWiringDemo.java
java ExplicitWiringDemo
```

Expected output:

```text
ACCEPTED ORDER-1 total=100000 VND
saved=1
ACCEPTED ORDER-2 total=90000 VND
```

### Reading the code forward from root to use case

Starting in `main()`, it calls `assemble(PricingMode.STANDARD)`. Inside `assemble(...)`, you immediately know:

- An `InMemoryCatalog` is created containing the `BOOK` product.
- `PricingMode` determines whether `StandardPricePolicy` or `PromoPricePolicy` is used.
- An `InMemoryReceiptSink` is provided to `CheckoutService`.
- `CheckoutHandler` receives the constructed service.
- `Graph` holds the handler and sink so the demo can inspect side effects.

No global lookup or framework is needed to understand the graph. If you want to change receipt persistence to a database, most changes stay in the root and the `ReceiptSink` implementation; `CheckoutService.checkout(...)` still calls the `save(...)` contract.

### Reading the code backward from consumer to composition

Debugging `CheckoutService.checkout(...)`? Look at the constructor to see the three collaborators. Then find where `new CheckoutService(...)` is called (IDE Find Usages). In this example, the result leads straight to `assemble(...)` and the three concrete implementations.

This is the advantage of an **explicit composition path**. It is not free, however: when a graph spans many modules, you need clear conventions for root/factory locations so readers do not have to hunt through multiple duplicated graph-building sites.

### Limitations of the example

`InMemoryReceiptSink` uses an `ArrayList` and runs sequentially. **Do not share it across concurrent multi-threaded requests by default** without proper concurrency design.

`Graph` intentionally exposes the concrete sink so tests can observe data; production code can hide the sink behind a monitoring API or place assertions at an adapter. Hiding internals from callers in a container or composition root does **not** make DI non-explicit, as long as management boundaries remain traceable.

Prices are computed as `long` in whole VND units. The 10% discount uses integer division and therefore truncates remainders; real monetary systems must specify rounding rules, taxes, and price representation.

## 5. Testing: the advantage of explicit constructors without a container

To demonstrate that the design remains testable in plain Java, create `ExplicitWiringCheck.java` alongside the demo file:

```java
import java.util.Optional;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;

public final class ExplicitWiringCheck {
    public static void main(String[] args) {
        // 1. Two different compositions select the right policy.
        var standard = ExplicitWiringDemo.assemble(
            ExplicitWiringDemo.PricingMode.STANDARD);

        var promo = ExplicitWiringDemo.assemble(
            ExplicitWiringDemo.PricingMode.PROMO);

        String a = standard.handler().handle(
            "ORDER-A", "BOOK", 2);
        String b = promo.handler().handle(
            "ORDER-B", "BOOK", 2);

        if (!"ACCEPTED ORDER-A total=100000 VND".equals(a)
                || !"ACCEPTED ORDER-B total=90000 VND".equals(b)
                || standard.receiptSink().snapshot().size() != 1
                || promo.receiptSink().snapshot().size() != 1) {
            throw new AssertionError(
                "Composition selected an incorrect policy");
        }

        // 2. Unit test the use case directly with fakes, without a real graph.
        AtomicInteger catalogCalls = new AtomicInteger();
        AtomicInteger pricingCalls = new AtomicInteger();
        AtomicReference<ExplicitWiringDemo.Receipt> saved =
            new AtomicReference<>();

        ExplicitWiringDemo.Catalog catalog = sku -> {
            catalogCalls.incrementAndGet();
            return "TEST".equals(sku)
                ? Optional.of(new ExplicitWiringDemo.Product(
                    "TEST", 100L))
                : Optional.empty();
        };

        ExplicitWiringDemo.PricePolicy pricing =
            (product, quantity) -> {
                pricingCalls.incrementAndGet();
                return 777L;
            };

        ExplicitWiringDemo.ReceiptSink sink = saved::set;

        var service = new ExplicitWiringDemo.CheckoutService(
            catalog, pricing, sink);

        var receipt = service.checkout(
            new ExplicitWiringDemo.CheckoutRequest(
                "ORDER-C", "TEST", 3));

        if (receipt.totalVnd() != 777L
                || catalogCalls.get() != 1
                || pricingCalls.get() != 1
                || saved.get() != receipt) {
            throw new AssertionError(
                "Consumer did not use injected dependencies");
        }

        // 3. Unknown SKU must not invoke pricing or save a receipt.
        boolean missingRejected = false;
        try {
            service.checkout(
                new ExplicitWiringDemo.CheckoutRequest(
                    "ORDER-D", "MISSING", 1));
        } catch (IllegalArgumentException expected) {
            missingRejected = true;
        }

        if (!missingRejected
                || catalogCalls.get() != 2
                || pricingCalls.get() != 1
                || saved.get() != receipt) {
            throw new AssertionError(
                "Unexpected behavior for unknown SKU");
        }

        // 4. Constructor rejects missing required collaborators.
        boolean nullRejected = false;
        try {
            new ExplicitWiringDemo.CheckoutService(
                null, pricing, sink);
        } catch (NullPointerException expected) {
            nullRejected = true;
        }

        if (!nullRejected) {
            throw new AssertionError(
                "Missing constructor dependency was accepted");
        }

        System.out.println("PASS");
    }
}
```

Run:

```bash
javac ExplicitWiringDemo.java ExplicitWiringCheck.java
java ExplicitWiringCheck
```

Expected output: `PASS`.

The four groups of assertions serve distinct purposes:

- **Composition test:** The graph selects the right policy for each mode.
- **Consumer unit test:** The service actually uses its three injected collaborators.
- **Business error branch:** Pricing is not called and no receipt is saved when the product does not exist.
- **Constructor invariant:** Required collaborators cannot be missing.

You do not need to spin up a container just to test a service with an explicit constructor. With real infrastructure, these tests still need to be complemented by integration tests, but the unit test boundary is already small and network-free.

## 6. Composition cost must be measured across multiple axes

When weighing manual wiring against a container, the phrase "composition cost" is often narrowed down to **lines of initialization code**. That is only one axis.

| Cost axis | Questions to measure/observe |
|---|---|
| **Code and config to write** | How many factories, registrations, qualifiers, and profiles must be maintained? |
| **Cost of change** | How many places must be edited when adding a dependency to a constructor? |
| **Traceability** | How long does it take to locate the exact implementation for a given environment? |
| **Error detection** | Are missing bindings, wrong scopes, and cycles reported at compile time, build time, startup, or request time? |
| **Build/tooling** | Is there annotation processing, code generation, or IDE plugin tooling to manage? |
| **Startup** | How much time is spent reading config, scanning metadata, building the graph, and opening resources? |
| **Runtime resolution** | Are many objects/scopes recreated on the hot path? |
| **Lifecycle management** | Who closes pools and request resources, and who handles startup failures? |
| **Testing** | Does testing a service require starting a container or server? |
| **Learning/debugging cost** | How well do new team members understand the graph and error messages? |

A qualitative mental model:

```text
Total engineering cost
  = graph creation/configuration cost
  + binding maintenance cost
  + observability and debugging cost
  + validation and lifecycle cost
  + operational/build/runtime cost
```

Do not interpret this formula as adding quantities with identical units. It is a checklist of cost categories to evaluate, **not a performance benchmark**.

### Machine cost and human cost are two different things

A reflection-based container may spend extra work inspecting constructors at runtime, yet automatically assemble the graph and reduce maintenance code. A code-generation tool may shift part of the work to build time, catching some errors early while increasing toolchain complexity. Manual wiring may start up more simply, yet an oversized root makes reviewing changes tedious.

There is no reason to claim **reflection is always slow**, **code generation is always fast**, or **fewer lines of wiring are always cheaper**. If most processing time is spent in the database and network, assembling a few dozen services may be negligible. If an application restarts frequently and constructs a massive graph, startup cost can become a critical requirement.

Measure on real workloads and configurations, separating config parsing, graph resolution, and resource initialization from business execution time.

## 7. Cost of change when adding a dependency

Suppose `CheckoutService` later needs to record an audit entry when saving a receipt succeeds. Its constructor might change to:

```java
CheckoutService(
    Catalog catalog,
    PricePolicy pricing,
    ReceiptSink receipts,
    AuditTrail audit)
```

*This is pseudocode showing the new signature; `AuditTrail` is not declared in the example file.*

The impact depends on the wiring approach:

**Manual wiring:** Every old `new CheckoutService(...)` call no longer matches the signature and can be flagged by the Java compiler. You go to the composition root, create/inject `AuditTrail`, and update the tests. **Benefit:** The edit path is clearly visible. **Cost:** Multiple roots or duplicated factories require updating multiple sites.

**Factory module:** You may only need to update a single `CheckoutModule.create(...)` if all roots call that module. However, if the factory secretly reads `GlobalServices.get(...)`, the added dependency may not appear in the module's API, weakening explicitness.

**Container:** If `AuditTrail` is already registered appropriately, the container can inject it into the constructor without modifying every `new` call. If no binding exists, an error may be reported at build time, startup, or when the bean is resolved, depending on the framework. **Benefit:** Reduces mechanical edits across call sites. **Cost:** You must verify bindings, scope, and actual implementation selection.

Having the Java compiler report a missing constructor argument is a valuable form of **early feedback**. However, it does not verify that `AuditTrail` is configured for the right environment, has write permissions, or has sufficient resources. That remains the responsibility of composition/readiness checks and integration tests.

## 8. Why can a Service Locator reduce wiring while increasing navigation cost?

Suppose a service receives a registry object and looks up its dependencies itself:

```java
// Counter-example pseudocode: actual dependencies are hidden.
final class CheckoutService {
    private final ServiceRegistry registry;

    CheckoutService(ServiceRegistry registry) {
        this.registry = registry;
    }

    Receipt checkout(CheckoutRequest request) {
        Catalog catalog = registry.get(Catalog.class);
        PricePolicy pricing = registry.get(PricePolicy.class);
        ReceiptSink sink = registry.get(ReceiptSink.class);
        // ...
        return null;
    }
}
```

Looking at the constructor, you only see `ServiceRegistry`, not the three real collaborators. Searching for `new CheckoutService(registry)` also does not reveal the implementations of catalog, pricing, or sink. Tests must configure a registry or supply a fake registry instead of directly passing three collaborators.

A `Registry` can let you add a dependency without editing the constructor, but that is **not necessarily a net cost reduction**. It shifts costs away from the compiler and wiring toward:

- Reading method bodies to find lookup calls.
- Discovering missing-binding errors at runtime.
- Tracking global or ambient context state.
- Configuring tests with implicit state.
- Determining the scope of each `get(...)` result.

A container still exposes a `resolve/getBean` API; calling it **at the composition root** and injecting the resulting instances into consumers is very different from handing the container/registry broadly to business classes. Likewise, a *narrowly scoped factory* like `UnitOfWorkFactory.open()` is not the same as a general-purpose Service Locator: it represents a specific dependency and a meaningful resource-acquisition boundary.

**Tradeoff:** Shortening constructor signatures by hiding dependencies usually degrades navigability and early detection of miswiring.

## 9. A composition root should be centralized, not necessarily long

A single root is easy to find, though it can grow large with system scale. You can preserve navigability by **centralizing orchestration** and **splitting details into modules**:

```text
main()
  │
  ▼
ApplicationComposition
  ├── CatalogModule.create(settings)
  ├── PricingModule.choose(settings)
  ├── PersistenceModule.create(settings)
  └── CheckoutModule.create(catalog, pricing, receipts)
        │
        ▼
      CheckoutService
        │
        ▼
      CheckoutHandler
```

A well-structured layout lets you:

- Locate **a single startup boundary** first.
- See from the root **which module owns creation/binding decisions**.
- Pass required settings and collaborators explicitly to factories, without arbitrary global lookups.
- Keep clear owner contracts and cleanup paths where resources are created.
- Let HTTP/CLI/worker entry points reuse module assemblers where appropriate without duplicating every `new`.

Once assembler modules start creating many dependencies without explicit inputs, reading global config at every layer, or opening listeners inside constructors, splitting files no longer guarantees clarity. **Ownership boundaries and entry points** matter more than naming classes with `Module` or `Factory` suffixes.

## 10. Explicitness about scope and ownership is part of graph quality

An object graph is not just arrows between types; each instance has a **lifecycle**.

```text
ApplicationRoot
  ├── SharedClientPool         [owner: application]
  ├── CheckoutService          [shared if stateless/thread-safe]
  │
  ├── RequestScope #1
  │     ├── CheckoutRequest    [per-call data]
  │     └── UnitOfWork #1      [owner: scope/request]
  │
  └── RequestScope #2
        ├── CheckoutRequest
        └── UnitOfWork #2
```

Manual wiring has the advantage that `new` and `try-with-resources` are directly visible when written explicitly. A container can provide named scopes, destruction callbacks, and validation, though scope configuration may live far from the consumer.

Several tradeoffs worth noting:

| Decision | Benefit | Risk to manage |
|---|---|---|
| Share an application-level client/pool | Reduces initialization cost; shares connections | Thread safety, shutdown ordering, ownership |
| Per-request objects | Isolates state with a clear closing boundary | Async propagation, cleanup when requests fail |
| Transient/new per resolution | Prevents accidental instance sharing across resolutions | Excess allocation, cost, and disposal responsibility |
| Inject a factory for unit of work | Opens resources at the right moment | Who closes what the factory creates? Closed on exception? |
| Container-managed disposables | Reduces manual cleanup | Destruction semantics vary by container/registration |

**Scope does not equal actual lifetime.** A transient injected into a singleton and stored in a field can live as long as the singleton. A request-scoped object escaped outside its scope can be used after it is closed. Explicitness helps surface these cases, yet lifecycle tests and framework contracts remain necessary.

During shutdown, consumers using a dependency must stop before the dependency itself is closed. In simple graphs, closing order is usually the reverse of construction order:

```text
Create: ClientPool → Repository → Worker
Close:  Worker → Repository → ClientPool
```

If asynchronous threads or callbacks are involved, you must stop accepting new work and wait for in-flight operations according to policy before closing the pool. Looking at constructors alone cannot reveal all those shutdown constraints.

## 11. Early error detection and debuggability

The three composition approaches can produce different **error-reporting times**:

| Failure | Direct Java wiring | Reflection container | Codegen/AOT container |
|---|---|---|---|
| Missing constructor arg at `new` call | Compiler reports immediately | Container inspects metadata/registrations; depends on eager/lazy validation | Generator/compiler can report at build time if the graph is known |
| Unable to select implementation for interface | Requires explicit selection code; can fail fast at root | Can report at build/startup/resolution | Can report at build/startup if registrations are analyzable |
| Invalid mode configuration | Parsed at runtime/startup | Still must parse/validate | Still must parse/validate |
| Singleton holding a request resource | Not generally detected by compiler | May offer scope validation, not guaranteed in all cases | Depends on generator and scope checks |
| Network infrastructure unavailable | Detected at readiness check or usage | Same | Same |
| Callback still using pool during shutdown | Requires lifecycle tests/coordinator | Requires lifecycle tests/coordinator | Requires lifecycle tests/coordinator |

Do not conclude that "reflection containers only catch errors when a request arrives" or that "code generation catches all errors during the build." Containers can eagerly initialize and validate graphs, while dynamic configuration or branches still only appear at runtime. The Java compiler knows signatures and types, yet **does not prove an implementation matches the environment, is thread-safe, or is always available**.

When investigating errors, **messages showing the dependency path** are very helpful:

```text
CheckoutHandler
  → CheckoutService
    → ReceiptSink
      → Missing binding for database-backed ReceiptSink
```

A container with clear graph reporting can sometimes speed up debugging compared to scattered manual wiring. Conversely, a small, clear root can sometimes be faster to read than dozens of annotations. Evaluate both **tooling quality and project conventions**, rather than comparing mechanism names in isolation.

## 12. Comparing the three options by scenario

The following table reflects **common tendencies**, not absolute performance scores:

| Criterion | Explicit manual wiring | Factory/module assembler | DI container |
|---|---|---|---|
| Inspecting service constructor | Clear with constructor injection | Clear if constructor injection is kept | Still clear if constructor injection is kept |
| Finding concrete implementation | Follow `new` at the root | Follow calls into factory modules | Follow registrations/configs/diagnostics |
| Wiring code cost in small graphs | Usually low | Can increase due to extra layers | Often incurs framework setup |
| Wiring cost in large graphs | Can become long and repetitive | Reduces repetition with sound modules | Can automate many registrations |
| Detecting missing parameters | Compile time at `new` calls | Compile time at constructor/factory calls | Depends on graph validation/build/startup |
| Scope and lifecycle | Self-organized | Organized per module | Can be supported; still needs configuration |
| Framework dependency | None | Not necessarily | Yes |
| Refactoring to add a collaborator | Update instantiation sites | May only update one assembler | May need no mechanical wiring edits if already bound |
| Debugging wrong bindings | Read selection logic at root | Read factories and config | Read registry/qualifiers/profiles/graph reports |

Do not turn this table into a scorecard ranking. A library intended to run independently of any framework may prefer manual wiring; a Spring application already deeply tied to the framework's lifecycle may prefer using the existing container; a multi-module system may combine a container at the application boundary with narrow factories for per-transaction resources.

## 13. An evidence-based decision process

Before changing how you assemble the graph, answer:

### Step 1 — How large is the graph really, and how does it change?

How many collaborators have significant lifecycles? How many implementations can be selected by configuration? How many entry points require a similar graph? How many lines of wiring are **genuinely repetitive**, not merely numerous?

If the graph has only a few classes, plain Java may be a complete solution. If adding a dependency forces updates across dozens of duplicated roots, the issue may be **composition organization**, not necessarily a missing container.

### Step 2 — Are dependencies still explicit in constructors?

Regardless of the tool, consumers should declare their required collaborators explicitly. If a solution shortens constructors by injecting `ApplicationContext` and looking everything up, weigh the cost of losing navigability and unit testability.

### Step 3 — Where are implementations and scopes chosen?

Can you pinpoint:

- Which setting chooses `StandardPricePolicy` vs. `PromoPricePolicy`?
- When changing a policy, which root or registration changes?
- Should two consumers share `ReceiptSink`?
- Is a resource allowed to outlive a request?
- Who closes clients on startup failure or application shutdown?

If you cannot answer these, switching wiring technology will not solve the design problem.

### Step 4 — What is the quality of failure feedback?

Measure when missing bindings are caught, whether error messages include dependency paths, and whether scope checks are reliable. Write composition tests for the main modes rather than running only one happy path.

### Step 5 — Measure both human and machine costs

A good benchmark exercise: add `AuditTrail` to `CheckoutService` and find every place that must change. At the same time, measure startup time or graph size if those are product requirements.

**Choose a more complex technique only when the benefit is observable** in reduced duplication, change cost, lifecycle control, navigability, or operations—not simply because a project reaches an arbitrary class count.

## 14. Common mistakes

| Symptom | Real problem | Improvement |
|---|---|---|
| "Using a container eliminates all `new` calls" | Confusing DI with banning data object creation | Keep `new` for DTOs/value objects; supply meaningful collaborators from outside |
| A root thousands of lines long with no modules | Hard to navigate despite explicit wiring | Split assemblers by feature while keeping a coordinating root |
| Factories reading global config internally | Graph has hidden dependencies | Pass settings and collaborators as explicit parameters |
| Business service injects a general container | Service Locator; hard to test and trace bindings | Constructor injection, with narrow selectors/factories when needed |
| Adding interfaces, factories, and qualifiers for every class | Boilerplate exceeds need | Create abstractions only at justified boundaries/variation points |
| Assuming fewer wiring LOC means lower total cost | Shifts cost to debugging or runtime validation | Measure feedback, ownership, and change cost too |
| Assuming manual wiring always runs faster | Ignores resource initialization and real workload | Measure startup, resolution, and I/O on the application |
| Assuming the container knows the right lifetimes | Can still introduce captive dependencies | Check scope and owner for every resource |
| Testing only use cases and skipping composition | Wrong implementation selection or missing registrations | Test the graph under key configurations |
| Inferring runtime classes solely from DI annotations | Qualifiers, profiles, overrides, or proxies may apply | Trace to actual registrations and configurations |

Explicitness is not about "putting every decision into one file," but about **reducing the number of facts you have to guess** when editing or operating the system. A documented dependency diagram, composition tests, and clear error messages are often worth more than purely debating lines of Java versus annotations.

## 15. Practice exercises

**Exercise 1 — Navigating the graph from both ends.** Open `ExplicitWiringDemo`, start at `main()`, and trace down to `CheckoutService.checkout(...)`. Then start from the `CheckoutService` constructor and trace back to `assemble(...)`. List at least three composition decisions not visible on the constructor signature.

**Exercise 2 — Adding a dependency.** Suppose the service needs `AuditTrail.record(orderId)` after saving a receipt. Sketch the new constructor, the minimal change in `assemble(...)`, and the fake needed in `ExplicitWiringCheck`. Distinguish errors caught by the compiler from audit logic bugs only tests can catch.

**Exercise 3 — Splitting module assemblers.** Extract creation of `Catalog`, `PricePolicy`, and `ReceiptSink` into clearly named factories while keeping `assemble(...)` as the coordinator. Verify `main` produces the same output. List which decisions remain immediately visible at the root and which require navigating into a factory.

**Exercise 4 — Spotting a Service Locator.** Rewrite the `CheckoutService(ServiceRegistry)` counter-example into a constructor accepting three explicit contracts. Use a fake `PricePolicy` to verify the service needs no registry in unit tests.

**Exercise 5 — Comparing real costs.** For a 6-class graph and a 60-class graph (modeled via diagrams), build a table of criteria: boilerplate, error timing, binding discovery, scopes, build/startup, and onboarding. Recommend manual wiring, module assemblers, or a container for each scenario **with conditions**, avoiding absolute rankings.

**Exercise 6 — Lifecycle.** Change `ReceiptSink` into an adapter owning an `AutoCloseable` client. Identify who creates/closes the client, who stops requests before closing, and test a startup failure after the client has been opened. Do not let `CheckoutService` close an injected client merely because it uses that client.

**Exercise 7 — Multi-implementation configuration.** Add a `BulkPricePolicy` for high-quantity orders. Decide whether it should be selected at startup or per request, and explain why. If selected per request, evaluate whether you need a `PricePolicySelector` or can pass a strategy per call.

### Self-check questions

1. Does a constructor that is explicit about dependencies tell you which concrete implementation is selected?
2. Why can a plain Java root be easy to debug yet still hard to maintain as the graph grows?
3. When do module factories help navigability, and when do they hide dependencies?
4. Why is `container.resolve(...)` at the composition root different from container lookups inside a use case?
5. Do fewer lines of wiring guarantee lower maintenance cost?
6. What can compile-time/build-time graph generation check early, and what still remains a runtime error?
7. Is a transient guaranteed to be recreated on every method call of a singleton?
8. How can you verify that a container selects the right `PricePolicy` for production?
9. When adding a collaborator, how does the compiler help manual wiring?
10. What metrics or evidence should you gather before migrating from plain Java to a DI container?

**Hints:** (1) No, you must check composition; (2) initialization and configuration code can repeat or sprawl; (3) good when boundaries and parameters are explicit, bad when querying globals or creating implicitly; (4) the root assembles and injects, whereas use-case lookups hide dependencies; (5) no; (6) relationships known at build time, not network or dynamic config; (7) no, only on a new resolution; (8) composition tests plus binding/profile inspection; (9) flags constructor calls with missing or mismatched types; (10) cost of change, binding errors, lifecycle needs, performance, and actual repetition.

## Takeaways

- **Explicitness has two layers:** services advertise collaborators via constructors; composition reveals implementation choices, scopes, and ownership.
- **Navigability is the ability to trace from entry points to implementations and back**, not just finding interface names in an IDE.
- **Composition cost is multidimensional:** wiring code, cost of change, validation, startup, runtime, debugging, onboarding, and lifecycle all count.
- **Plain Java wiring, module assemblers, and DI containers each have their place.** Do not choose based solely on fewer `new` lines or more annotations.
- **Keep constructor injection and fake-based testing**, regardless of graph assembly technology. Test composition separately to verify the right implementations are chosen.
- **Scopes, ownership, and shutdown order must still be right.** A container helps automate them, but cannot replace lifecycle design decisions.
- **Choose automation levels based on measured or observed problems**, not on a belief that manual wiring is always better than a container or vice versa.

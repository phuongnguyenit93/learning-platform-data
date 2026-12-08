# Assembling a Java Application with Constructors and Plain Objects

**Manual Dependency Injection (DI)** is the practice of creating plain Java objects and passing the objects they need into their constructors or methods, **without a DI container**. With this approach, the application startup point actively creates and wires the components, while business classes simply use the collaborators provided to them.

This is the foundational step for understanding **Inversion of Control (IoC)** in object assembly: a business class does not choose or create the infrastructure it uses on its own. Once you understand how to do this in plain Java, you have a solid basis to evaluate when a container such as Spring or Guice actually helps reduce configuration work.

This lesson belongs to the **Manual DI** section of the Dependency Injection module, focusing on a runnable program, how to read a dependency diagram, how to write a composition root, and how to test without setting up a framework.

## 1. How does an object graph emerge?

Suppose you need to write a price-quoting feature for a product code and the quantity a customer wants to buy.

- `QuoteHandler` receives input from the caller and forwards it to the quoting logic.
- `QuoteService` coordinates the quoting operation.
- `ProductCatalog` provides product information.
- `PricingPolicy` calculates the total amount based on the product and quantity.

`QuoteService` **uses** `ProductCatalog` and `PricingPolicy`, but **does not need to know how to create them**. The objects and the reference relationships between them form an **object graph**.

```text
  main() — composition root
    │
    ├── create InMemoryProductCatalog ────┐
    │                                     │
    ├── create RegularPricingPolicy ──────┤
    │                                     ▼
    ├── new QuoteService(catalog, pricing)
    │                 │
    │                 ▼
    └── new QuoteHandler(quoteService)
                      │
                      ▼
              handle("JAVA-BOOK", 2)
                      │
                      ▼
                QuoteService.quote(request)
                      ├── ProductCatalog.findBySku(...)
                      └── PricingPolicy.total(...)
```

In the diagram, `main()` is the **composition root**: the central place that decides which implementations to use and which objects to wire into which. It creates the nodes deep in the graph first, then creates the nodes that depend on them. Once assembly is complete, the business call path traverses the existing graph.

There are two moments to distinguish:

| Moment | Who decides? | What happens |
|---|---|---|
| **Composition** | `main()` or configuration module at startup | Choose implementations, create objects, pass dependencies via constructors |
| **Execution** | Caller of the use case | Call `handle` or `quote` with data specific to the current request |

Manual DI may require only a few `new` statements. The word “injection” here does not require annotations, reflection, XML, or a framework.

## 2. Identifying the problem before assembly

An initial design often lets a service create what it needs itself:

```java
final class QuoteService {
    private final ProductCatalog catalog =
            new InMemoryProductCatalog(/* data */);
    private final PricingPolicy pricing = new RegularPricingPolicy();

    // Business methods...
}
```

*This is sketch code to show design relationships, not a standalone compilable example.*

This approach hardcodes infrastructure choices inside `QuoteService`. When you need to switch to a database-backed catalog, apply a different pricing table, or test with a fake, you have to edit the service or add workarounds. The business class is doing two jobs at once: **choosing/creating collaborators** and **using collaborators**.

With constructor injection, the service directly declares its required components:

```java
final class QuoteService {
    private final ProductCatalog catalog;
    private final PricingPolicy pricing;

    QuoteService(ProductCatalog catalog, PricingPolicy pricing) {
        this.catalog = Objects.requireNonNull(catalog, "catalog");
        this.pricing = Objects.requireNonNull(pricing, "pricing");
    }

    // Business methods...
}
```

Now the caller of the constructor is responsible for supplying both collaborators. `QuoteService` only knows the contracts `ProductCatalog` and `PricingPolicy`; it does not need to know whether the implementation is in-memory, JDBC, or an external API.

**Note:** using interfaces makes swapping implementations easier, but it is not a mandatory requirement of DI. A constructor that accepts a concrete class directly is still constructor injection. Create an abstraction when it represents a meaningful boundary or multiple implementations, rather than generating an interface for every class.

## 3. Complete plain Java example

The example uses Java 17 or later. Save the **entire** code snippet below into `ManualDiDemo.java` in an empty directory.

```java
import java.util.Map;
import java.util.Objects;
import java.util.Optional;

public final class ManualDiDemo {

    // Business data.
    record Product(String sku, long unitPriceVnd) {
        Product {
            requireText(sku, "sku");
            if (unitPriceVnd < 0) {
                throw new IllegalArgumentException(
                        "unitPriceVnd must be nonnegative");
            }
        }
    }

    record QuoteRequest(String sku, int quantity) {
        QuoteRequest {
            requireText(sku, "sku");
            if (quantity <= 0) {
                throw new IllegalArgumentException(
                        "quantity must be positive");
            }
        }
    }

    record Quote(String sku, int quantity, long totalVnd) {}

    // Contracts for collaborators.
    @FunctionalInterface
    interface ProductCatalog {
        Optional<Product> findBySku(String sku);
    }

    @FunctionalInterface
    interface PricingPolicy {
        long total(Product product, int quantity);
    }

    // Simple infrastructure implementation for the example.
    static final class InMemoryProductCatalog implements ProductCatalog {
        private final Map<String, Product> products;

        InMemoryProductCatalog(Map<String, Product> products) {
            this.products = Map.copyOf(
                    Objects.requireNonNull(products, "products"));
        }

        @Override
        public Optional<Product> findBySku(String sku) {
            return Optional.ofNullable(products.get(sku));
        }
    }

    // Separate pricing policy; does not need to know how catalog is created.
    static final class RegularPricingPolicy implements PricingPolicy {
        @Override
        public long total(Product product, int quantity) {
            return Math.multiplyExact(product.unitPriceVnd(), quantity);
        }
    }

    // Use case receives collaborators via constructor.
    static final class QuoteService {
        private final ProductCatalog catalog;
        private final PricingPolicy pricing;

        QuoteService(ProductCatalog catalog, PricingPolicy pricing) {
            this.catalog = Objects.requireNonNull(catalog, "catalog");
            this.pricing = Objects.requireNonNull(pricing, "pricing");
        }

        Quote quote(QuoteRequest request) {
            Objects.requireNonNull(request, "request");

            Product product = catalog.findBySku(request.sku())
                    .orElseThrow(() -> new IllegalArgumentException(
                            "Unknown SKU: " + request.sku()));

            long amount = pricing.total(product, request.quantity());
            return new Quote(product.sku(), request.quantity(), amount);
        }
    }

    // Inbound boundary class: converts input into a use case call.
    static final class QuoteHandler {
        private final QuoteService quotes;

        QuoteHandler(QuoteService quotes) {
            this.quotes = Objects.requireNonNull(quotes, "quotes");
        }

        String handle(String sku, int quantity) {
            Quote result = quotes.quote(new QuoteRequest(sku, quantity));
            return "QUOTE sku=" + result.sku()
                    + " qty=" + result.quantity()
                    + " total=" + result.totalVnd() + " VND";
        }
    }

    private static String requireText(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                    field + " must not be blank");
        }
        return value;
    }

    public static void main(String[] args) {
        // 1. Create leaf components: not yet dependent on QuoteService.
        ProductCatalog catalog = new InMemoryProductCatalog(
                Map.of("JAVA-BOOK",
                        new Product("JAVA-BOOK", 120_000L)));
        PricingPolicy pricing = new RegularPricingPolicy();

        // 2. Assemble the business component from the created collaborators.
        QuoteService quotes = new QuoteService(catalog, pricing);

        // 3. Assemble the user-facing component.
        QuoteHandler handler = new QuoteHandler(quotes);

        // 4. Execute business logic with data for a single call.
        System.out.println(handler.handle("JAVA-BOOK", 2));
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac ManualDiDemo.java
java ManualDiDemo
```

Expected output:

```text
QUOTE sku=JAVA-BOOK qty=2 total=240000 VND
```

In this example, money is represented as `long` in whole VND units, suitable for an integer arithmetic exercise. `Math.multiplyExact` throws an error if multiplication overflows the `long` range; real-world monetary systems require policies on minor units, rounding, taxes, and numeric types appropriate for the business domain.

### Reading the composition root

All assembly code lives inside `main()`:

```java
ProductCatalog catalog = new InMemoryProductCatalog(
        Map.of("JAVA-BOOK", new Product("JAVA-BOOK", 120_000L)));
PricingPolicy pricing = new RegularPricingPolicy();
QuoteService quotes = new QuoteService(catalog, pricing);
QuoteHandler handler = new QuoteHandler(quotes);
```

What matters is not whether there are few or many `new` statements, but **where implementation selection takes place**. `QuoteService` only handles quote requests; `QuoteHandler` only receives and forwards input; `main` knows the concrete implementations and wires them together.

The objects `Product`, `QuoteRequest`, and `Quote` are **data**, so using `new` to create them inside processing logic does not contradict DI. The goal is to separate **choosing and instantiating collaborators with distinct responsibilities**, not to eliminate every `new` statement from the entire application.

### Reading the constructor

`QuoteService` declares its two required dependencies and checks for `null` right at instantiation:

```java
QuoteService(ProductCatalog catalog, PricingPolicy pricing) {
    this.catalog = Objects.requireNonNull(catalog, "catalog");
    this.pricing = Objects.requireNonNull(pricing, "pricing");
}
```

If a caller forgets to supply a dependency, the error is detected at the point of service creation. The constructor does not query the catalog, calculate a quote, or open connections on its own. This makes object graph creation easier to reason about, while infrastructure usage occurs when the caller invokes business operations.

### Reading per-call data

`QuoteRequest` describes what the user wants quoted **this time**. It is created inside `handle(...)` and passed into `quote(...)`. There is no `currentSku` or `currentQuantity` field in `QuoteService`.

The same `QuoteService` can serve multiple requests without changing the dependencies in its constructor:

```java
System.out.println(handler.handle("JAVA-BOOK", 1));
System.out.println(handler.handle("JAVA-BOOK", 3));
```

If you add the two lines above in `main` of the example, the quantity and result change on each call, while the catalog and pricing policy remain the initially wired objects.

## 4. Building the graph in the right dependency order

When assembling manually, start from the **leaf objects** and work your way up toward the request-receiving side.

| Component | What it needs at creation | When it can be created |
|---|---|---|
| `InMemoryProductCatalog` | Product data | First |
| `RegularPricingPolicy` | No required collaborators | First |
| `QuoteService` | `ProductCatalog` and `PricingPolicy` | After both collaborators exist |
| `QuoteHandler` | `QuoteService` | After the service exists |
| Call to `handle(...)` | `QuoteHandler` and per-request input | After the graph is assembled |

Declaration order in the file matters less than **instance creation order at runtime**. Java will require the caller to pass the right number and types of arguments when calling a constructor; if the graph is larger, you must ensure all required dependencies have already been created and assigned the proper scope.

A dependency cycle such as `A` requiring `B` in its constructor and `B` requiring `A` makes direct assembly impossible with those two constructors, because neither object can be constructed first. This is usually a sign to revisit responsibility boundaries or split contracts, rather than adding a global registry to hide the cycle.

When an application has multiple entry points (HTTP server, command-line tool, background worker), each entry point can have its own composition root or call a shared controlled configuration function. They do not need to share a single global object.

## 5. Swapping implementations by changing the wiring statement

Suppose customers receive a flat 10% discount and we want to swap the policy **without modifying `QuoteService`**. We can write another implementation:

```java
static final class TenPercentDiscount implements PricingPolicy {
    @Override
    public long total(Product product, int quantity) {
        long subtotal = Math.multiplyExact(
                product.unitPriceVnd(), quantity);
        return subtotal - subtotal / 10;
    }
}
```

This is an example of a class **placed inside `ManualDiDemo`** so it can use the lesson's nested types. To enable it, at the composition root replace:

```java
PricingPolicy pricing = new RegularPricingPolicy();
```

with:

```java
PricingPolicy pricing = new TenPercentDiscount();
```

For a product priced at 120,000 VND with quantity 2, the result under the 10% discount policy is 216,000 VND. `QuoteService` still depends on the `PricingPolicy` contract and does not need to know the concrete calculation logic.

Making changes at the **wiring point** is a key part of IoC in this design: the application selects the policy, while the use case uses the policy provided. Later, a DI container may take over selecting the implementation, but the boundary between selection and usage remains the same.

## 6. Testing with plain Java: using fakes instead of real infrastructure

In unit testing, we want to verify that `QuoteService` coordinates the catalog and pricing policy properly. Because dependencies pass through the constructor, tests can supply custom fakes without spinning up a database or container.

Save the following into `ManualDiDemoCheck.java`, in the same directory as `ManualDiDemo.java`:

```java
import java.util.Optional;
import java.util.concurrent.atomic.AtomicInteger;

public final class ManualDiDemoCheck {
    public static void main(String[] args) {
        AtomicInteger catalogCalls = new AtomicInteger();
        AtomicInteger pricingCalls = new AtomicInteger();

        // Fake catalog: only contains one known SKU.
        ManualDiDemo.ProductCatalog fakeCatalog = sku -> {
            catalogCalls.incrementAndGet();
            if (!"TEST-SKU".equals(sku)) {
                return Optional.empty();
            }
            return Optional.of(
                    new ManualDiDemo.Product("TEST-SKU", 10_000L));
        };

        // Fake pricing: returns an adjusted price to verify the service called it.
        ManualDiDemo.PricingPolicy fakePricing = (product, quantity) -> {
            pricingCalls.incrementAndGet();
            return product.unitPriceVnd() * quantity - 1_000L;
        };

        var service = new ManualDiDemo.QuoteService(
                fakeCatalog, fakePricing);

        // Per-call data supplied by the test.
        var quote = service.quote(
                new ManualDiDemo.QuoteRequest("TEST-SKU", 2));

        if (!"TEST-SKU".equals(quote.sku())
                || quote.quantity() != 2
                || quote.totalVnd() != 19_000L) {
            throw new AssertionError("Wrong quote");
        }
        if (catalogCalls.get() != 1 || pricingCalls.get() != 1) {
            throw new AssertionError("Dependencies not called once");
        }

        // Case where catalog does not have the product.
        boolean rejected = false;
        try {
            service.quote(
                    new ManualDiDemo.QuoteRequest("MISSING", 1));
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }
        if (!rejected) {
            throw new AssertionError("Missing SKU should be rejected");
        }
        if (pricingCalls.get() != 1) {
            throw new AssertionError(
                    "Pricing must not run for missing SKU");
        }

        System.out.println("PASS");
    }
}
```

Run:

```bash
javac ManualDiDemo.java ManualDiDemoCheck.java
java ManualDiDemoCheck
```

Expected output: `PASS`.

The test proved three things of design value:

1. `QuoteService` uses the exact `ProductCatalog` and `PricingPolicy` that the caller injected.
2. Per-call `sku` and `quantity` data flows through the object graph to the appropriate collaborator.
3. When the catalog does not find the product, the pricing policy is not called. The use case controls business sequencing, while the fakes make this path observable.

Using lambdas as fakes is convenient here because each interface has only one abstract method. For more complex collaborators, you can use in-memory fake classes or a mock framework, but **no framework is needed to learn DI**.

One caveat on coverage: this is a unit test for the orchestration path; it does not test integration with a database or all real-world product pricing rules. When replacing collaborators with fakes, differences between fakes and real infrastructure must be tested at a separate integration layer.

## 7. Manual assembly and the Dependency Inversion Principle

Manual DI encourages depending on meaningful abstractions, though it does not automatically guarantee good architecture.

In the example:

- `QuoteService` is the class executing the use case; it only knows `ProductCatalog` and `PricingPolicy`.
- `InMemoryProductCatalog` is a storage detail; `RegularPricingPolicy` is a concrete policy.
- `main` knows both the abstractions and implementations in order to build the object graph.

We can depict source-code dependency direction and object-supply direction:

```text
Runtime usage direction:
  QuoteService ── calls ──► ProductCatalog implementation

Source-code type dependency direction:
  QuoteService ── declares ──► ProductCatalog (abstraction)
  InMemoryProductCatalog ── implements ──► ProductCatalog

Assembly direction:
  main ── new InMemoryProductCatalog(...)
       └─ new QuoteService(catalog, pricing)
```

This aligns closely with the **Dependency Inversion Principle (DIP)**: high-level policy does not need to depend directly on low-level storage details, and both sides can meet at contracts shaped for business needs. However, **DIP** is a principle guiding module relationships; **DI** is the technique of passing objects into where they are used; **IoC** is the broader idea of control flow. The three concepts support one another, though they are not synonymous.

You can still practice DI if `QuoteService` accepts `InMemoryProductCatalog` directly via its constructor; only the ability to swap implementations and the separation between business logic and details will differ.

## 8. Managing scope and lifecycle without a container

Having no container does not mean re-creating every collaborator on every request. The author of the composition root needs to decide which objects are **safe to share** and which objects must be **created, used, and closed** within a shorter scope.

In the main example, `InMemoryProductCatalog` holds an immutable map and `RegularPricingPolicy` has no mutable state. For these specific implementations, sharing them across multiple `quote(...)` calls is reasonable. But this is an observation about those two implementations, not a rule that “every repository/policy is a singleton.”

| Case | Typically reasonable wiring | Note |
|---|---|---|
| Immutable, thread-safe service holding no current-request state | Create once and reuse | Check whether its collaborators are also safe for concurrent use |
| Per-request data, such as `QuoteRequest` | Create/pass on method call | Do not store as a field of a shared service |
| Short-lived connection or transaction | Acquire during processing, close in the matching scope | Avoid injecting a short-lived connection into a long-lived singleton |
| Application-owned pool or client | Initialize at startup, share via contract, close at shutdown | Creation and closing ownership must be clear |
| Behavior selected by runtime situation | Inject factory/selector or pass strategy per call | Avoid handing a service a general registry unnecessarily |

Example of a collaborator acting as a factory for a resource living within a single operation:

```java
interface UnitOfWork extends AutoCloseable {
    void save(String orderId);

    @Override
    void close();
}

interface UnitOfWorkFactory {
    UnitOfWork open();
}

final class OrderWriter {
    private final UnitOfWorkFactory units;

    OrderWriter(UnitOfWorkFactory units) {
        this.units = Objects.requireNonNull(units);
    }

    void write(String orderId) {
        try (UnitOfWork unit = units.open()) {
            unit.save(orderId);
        }
    }
}
```

This snippet **illustrates a separate design**, assuming `java.util.Objects` is imported and infrastructure implementations exist. `OrderWriter` receives `UnitOfWorkFactory` in its constructor; each call to `write` creates a new `UnitOfWork` and closes it with `try-with-resources`. How commit/rollback works in real transactions requires its own contract and should not be inferred from `close()` alone.

If a factory opens resources and then fails before returning the object, the factory must clean up any partially allocated resources. If a container or pool manages a shared resource, the service must not unilaterally close the resource after each call. **Lifecycle and ownership** are design decisions that must be explicit even when assembling by hand.

## 9. Boundaries of the composition root

A composition root does not have to be a single `main` method thousands of lines long. When the graph grows large, it can be split into a few centralized assembly functions or classes:

```java
final class ApplicationFactory {
    static QuoteHandler createQuoteHandler() {
        ProductCatalog catalog = createCatalog();
        PricingPolicy pricing = new RegularPricingPolicy();
        QuoteService service = new QuoteService(catalog, pricing);
        return new QuoteHandler(service);
    }

    private static ProductCatalog createCatalog() {
        // Choose infrastructure based on startup configuration.
        return new InMemoryProductCatalog(/* products */);
    }
}
```

*This is an architectural sketch assuming types are properly declared, not a standalone runnable file.* The goal is to keep implementation-selection and wiring code at an easy-to-find boundary. In a multi-module program, the composition root can call infrastructure configuration functions, as long as business classes do not have to look up what they need themselves.

**Distinction from Service Locator:** if `QuoteService` calls `GlobalRegistry.get(ProductCatalog.class)` inside `quote(...)`, it is actively looking up its dependency. Passing a `ServiceLocator` object into the constructor only to use that locator to pull every collaborator inside the service likewise fails to make the dependency contract explicit. Conversely, the composition root may use a registry or container API to obtain collaborators **and then pass them directly** into business class constructors.

When deciding where an implementation may be created, ask: “Is this an internal data/helper object for a single operation, or a collaborator with a policy, infrastructure, or lifecycle that needs to be chosen externally?” Only the latter is the focus of separating the composition step.

## 10. Common pitfalls with manual DI

| Symptom | Why it is problematic | How to improve |
|---|---|---|
| Service uses `new JdbcRepository()` in constructor or every method | Business code is directly tied to infrastructure selection | Create repository at composition root and inject it |
| Service calls static `GlobalServices.get(...)` | Hides real collaborators and makes tests depend on global state | Declare needed collaborators in the constructor |
| Constructor has dozens of unrelated dependencies | May signal a class holding too many responsibilities | Review use cases and responsibility groups; do not hide the issue with a locator |
| Storing `currentRequest` in a shared service | Per-call data becomes shared state | Pass request via method parameter |
| Injecting a single-request connection into a singleton | Usage scope can outlive the connection's lifecycle | Choose the right scope or inject a factory |
| Opening sockets, sending emails, or running business logic in constructors | Object instantiation unexpectedly causes I/O and side effects | Separate into intentional startup/lifecycle steps or methods |
| Creating every object fresh per request without checking cost | May needlessly recreate clients, pools, or caches | Share thread-safe components according to proper ownership |
| Creating an interface for every class because “DI requires it” | Adds abstractions without clear boundaries | Inject concrete types when appropriate; favor meaningful contracts |
| Trying to fix a circular dependency with a global singleton | Hides a responsibility cycle between classes | Split use cases, contracts, or coordination flow |

Manual DI does not automatically make a system thread-safe. If a collaborator holds mutable state, proper concurrency design is required; constructor injection alone does not replace locks, immutable design, or scope isolation.

## 11. When to move to a DI container?

A DI container typically helps when the object graph is large, implementation selection depends on configuration, the number of scopes/lifecycles grows, or the application already uses a framework that provides those capabilities. A container can automatically resolve constructor dependencies, configure scopes, and invoke lifecycle hooks. **It does not decide appropriate business boundaries for you**, nor does it eliminate design bugs caused by hidden dependencies or wrong ownership.

| Question | Manual DI | Using a DI container |
|---|---|---|
| Who builds the graph? | Java code at the composition root | Container based on configuration and registration rules |
| How are dependencies passed into services? | Constructor/method invoked by caller | Usually still constructor/method injection |
| Are annotations or reflection needed? | No | Depends on the container and configuration style |
| Code readability | Clear `new` paths; easy to debug small graphs | Wiring paths may be spread across metadata/config |
| Scope/lifecycle | Organized manually in Java code | Can be framework-assisted, but still requires understanding and proper configuration |
| Best suited for | Small apps, libraries, lessons, uncomplicated graphs | Large apps or frameworks already built around a DI ecosystem |

**There is no fixed class-count threshold** that forces using a container. If manual wiring remains readable, tests are simple, and scopes are clear, keeping it is a sensible choice. If wiring code becomes repetitive, dependency relationships grow hard to manage, and lifecycles get complex, a container can reduce manual boilerplate.

## 12. Exercises: extend the object graph yourself

Starting from `ManualDiDemo`, try making the following three changes in order.

**Exercise 1 — Add a pricing policy.** Write `BulkPricingPolicy`: if `quantity >= 5`, apply a 5% discount to the total; otherwise keep the regular price. Change only the line creating `PricingPolicy` in `main()`. Confirm `QuoteService` needs no changes.

**Exercise 2 — Add another catalog.** Create `StaticProductCatalog` returning a fixed product with SKU `"TRAINING"`, without using a map. Put `ProductCatalog catalog = new StaticProductCatalog();` in the composition root, call the handler with `"TRAINING"`, and check the result. The point is **swapping the entire data source through the same interface**.

**Exercise 3 — Test input validation.** Write a `main` program verifying that `new QuoteRequest("", 1)` or `new QuoteRequest("JAVA-BOOK", 0)` throws `IllegalArgumentException`. Explain why validating request data does not require querying the catalog inside `QuoteService`'s constructor.

### Hint for Exercise 1

You can write the following class **inside `ManualDiDemo`**:

```java
static final class BulkPricingPolicy implements PricingPolicy {
    @Override
    public long total(Product product, int quantity) {
        long subtotal = Math.multiplyExact(
                product.unitPriceVnd(), quantity);
        return quantity >= 5
                ? subtotal - subtotal / 20
                : subtotal;
    }
}
```

The expression `subtotal / 20` uses integer division to compute a 5% discount, so it follows `long` truncation rules. This exercise illustrates an integer policy, not a general monetary rounding model. Observe whether changing `RegularPricingPolicy` to `BulkPricingPolicy` requires editing `QuoteService`; if not, the DI boundary worked as intended.

### Self-check questions

1. If `QuoteService` creates `new RegularPricingPolicy()` inside the `quote(...)` method, which part of IoC is broken?
2. If `main()` uses `new InMemoryProductCatalog(...)`, is the program still DI? Why?
3. Why should `QuoteRequest` be passed into `quote(...)` rather than stored in a shared service?
4. Should `Clock`, `String`, and `List` always be injected through a container? What factors decide?
5. When a `UnitOfWork` must close after each request, should a single `UnitOfWork` instance be injected directly into a singleton service?

Answer hints: (1) the service goes back to choosing the policy implementation itself; (2) yes, it is still DI because collaborator creation happens at the composition root; (3) the request varies per call and should not become shared state; (4) consider role, lifecycle, configuration, and testing needs, not the data type alone; (5) usually no—use a scope or factory so the resource lives for exactly one unit of work.

## Key Takeaways

- **Manual DI** uses constructors and plain Java objects to supply collaborators from the outside; no library or container is required.
- **The composition root** selects implementations, creates leaf objects first, and progressively wires the object graph up to request-handling components.
- **Services receive collaborators; methods receive per-call data.** Creating DTOs or value results with `new` does not violate DI.
- **Testing is easier** because tests can pass fakes into constructors and observe how the use case coordinates its dependencies.
- **Scope, lifecycle, and ownership must be explicitly designed** even without a container. When the graph and operational requirements become complex enough, a DI container can assist with wiring, but cannot replace understanding these boundaries.

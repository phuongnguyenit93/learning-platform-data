# Distinguishing DI from Service Locator and Active Dependency Lookup

In a Java application, many classes need other components to do their work: `CheckoutService` needs a payment gateway, `OrderService` needs an order store, `ReportService` needs a data source. When implementing them, an important design question is not only **which interface to depend on**, but also **who is responsible for finding, creating, and wiring that dependency**.

Dependency Injection (DI) is the approach where **an object receives collaborators from the outside**, typically via its constructor. By contrast, with **Service Locator**, the object **actively asks a lookup registry** to return the collaborator it needs. Calling `new` directly or accessing a global singleton are also active ways of obtaining dependencies, though not every case is called a Service Locator.

Understanding this difference helps practice Inversion of Control (IoC): separating code that uses dependencies from code that selects implementations and wires the object graph. We will start with plain Java, observe impacts on testability and object lifecycles, and then connect to DI containers.

## 1. Are dependencies pushed in, or does the object go looking for them?

Consider an order payment service with the contract:

```java
interface PaymentGateway {
    ChargeReceipt charge(String orderId, long amountVnd);
}
```

Both styles below can use `PaymentGateway` and return the same result, yet the relationships between components differ.

**Dependency Injection — the outside pushes collaborators in:**

```java
final class CheckoutService {
    private final PaymentGateway gateway;

    CheckoutService(PaymentGateway gateway) {
        this.gateway = Objects.requireNonNull(gateway);
    }

    ChargeReceipt checkout(String orderId, long amountVnd) {
        return gateway.charge(orderId, amountVnd);
    }
}
```

Looking at the constructor, the caller immediately knows a `PaymentGateway` must be supplied. `CheckoutService` does not decide how the payment gateway is created or where it comes from.

**Service Locator — the object itself fetches collaborators:**

```java
final class CheckoutServiceWithLocator {
    ChargeReceipt checkout(String orderId, long amountVnd) {
        PaymentGateway gateway = ServiceRegistry.require(PaymentGateway.class);
        return gateway.charge(orderId, amountVnd);
    }
}
```

The constructor signature does not reveal that `CheckoutServiceWithLocator` needs `PaymentGateway`. The need only becomes apparent when reading the method body or when the `require` call fails at runtime.

Comparison diagram:

```text
DI: dependencies are passed in
  Composition root ── creates/selects ──► PaymentGateway
          │                                     │
          └── new CheckoutService(gateway) ─────┘
                         │
                         └── checkout(orderId, amount)

Service Locator: fetches dependencies itself
  Composition root ── registers ──► ServiceRegistry
                                          ▲
                                          │ require(PaymentGateway.class)
                               CheckoutServiceWithLocator
                                          ▲
                                          │ checkout(orderId, amount)
                                        Caller
```

The difference lies in the **direction of control over dependency provision**: DI pushes what is needed into the object; Service Locator requires the object to know how to query a dependency provider.

## 2. Complete example in plain Java

The example below runs on Java 17 or later, requiring no Spring, Guice, or external libraries. Save it intact as `DiVsLocatorDemo.java`:

```java
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.ConcurrentHashMap;

public final class DiVsLocatorDemo {
    record ChargeReceipt(String transactionId, long amountVnd) {}

    @FunctionalInterface
    interface PaymentGateway {
        ChargeReceipt charge(String orderId, long amountVnd);
    }

    static final class ConsolePaymentGateway implements PaymentGateway {
        @Override
        public ChargeReceipt charge(String orderId, long amountVnd) {
            return new ChargeReceipt("TX-" + orderId, amountVnd);
        }
    }

    // Sample lookup registry illustrating Service Locator, not a DI container.
    static final class ServiceRegistry {
        private static final Map<Class<?>, Object> services =
                new ConcurrentHashMap<>();

        private ServiceRegistry() {}

        static <T> void register(Class<T> type, T instance) {
            services.put(
                    Objects.requireNonNull(type),
                    Objects.requireNonNull(instance)
            );
        }

        static <T> T require(Class<T> type) {
            Object value = services.get(type);
            if (value == null) {
                throw new IllegalStateException(
                        "Missing service: " + type.getName()
                );
            }
            return type.cast(value);
        }
    }

    static final class CheckoutWithLocator {
        ChargeReceipt checkout(String orderId, long amountVnd) {
            validate(orderId, amountVnd);

            // The real dependency only appears inside the method.
            PaymentGateway gateway =
                    ServiceRegistry.require(PaymentGateway.class);
            return gateway.charge(orderId, amountVnd);
        }
    }

    static final class CheckoutWithDI {
        private final PaymentGateway gateway;

        CheckoutWithDI(PaymentGateway gateway) {
            this.gateway = Objects.requireNonNull(gateway);
        }

        ChargeReceipt checkout(String orderId, long amountVnd) {
            validate(orderId, amountVnd);
            return gateway.charge(orderId, amountVnd);
        }
    }

    private static void validate(String orderId, long amountVnd) {
        if (orderId == null || orderId.isBlank() || amountVnd <= 0) {
            throw new IllegalArgumentException("Invalid checkout input");
        }
    }

    public static void main(String[] args) {
        PaymentGateway gateway = new ConsolePaymentGateway();

        // Approach 1: register in registry so the service looks it up itself.
        ServiceRegistry.register(PaymentGateway.class, gateway);
        var locatorBased = new CheckoutWithLocator();
        System.out.println(locatorBased.checkout("ORD-1", 120_000));

        // Approach 2: composition root supplies directly into the constructor.
        var injected = new CheckoutWithDI(gateway);
        System.out.println(injected.checkout("ORD-2", 250_000));
    }
}
```

Run from the directory containing the file:

```bash
javac DiVsLocatorDemo.java
java DiVsLocatorDemo
```

Expected output:

```text
ChargeReceipt[transactionId=TX-ORD-1, amountVnd=120000]
ChargeReceipt[transactionId=TX-ORD-2, amountVnd=250000]
```

Both paths can produce valid business results. Important differences emerge on **missing configuration**, **swapping implementations**, **isolated testing**, or **scope management**.

- With `CheckoutWithDI`, the caller must supply `PaymentGateway` when creating the object. The constructor directly expresses the collaborator requirement. Passing `null` is also rejected immediately upon creation.
- With `CheckoutWithLocator`, `new CheckoutWithLocator()` succeeds even if no `PaymentGateway` is registered yet. The problem only surfaces when running `checkout(...)` reaches the lookup statement.
- `ServiceRegistry` here uses a global map. `ConcurrentHashMap` prevents certain concurrent map access bugs, yet **does not** solve swapping values between tests, ownership, transaction scopes, or resource lifecycles.

## 3. Signs of Service Locator and active dependency lookup

Service Locator is a **mechanism for looking up services that have been registered or can be created on demand**. Code using a locator typically knows a key or type (`PaymentGateway.class`, service name, identifier) and calls `get`, `resolve`, `require`, or a similar API.

However, not every way of fetching dependencies oneself is a Service Locator:

| Pattern in business class | What is happening | Design impact |
|---|---|---|
| `new SqlOrderRepository(...)` | Class selects and creates concrete implementation itself | Couples business code to dependency instantiation and configuration |
| `Services.get(OrderRepository.class)` | Lookup via Service Locator/registry | Actual dependency is hidden behind the registry |
| `ApplicationContext.getBean(OrderRepository.class)` | Lookup from DI container in Service Locator style | Business code knows the container API and actively resolves |
| `GlobalConfig.repository()` or `Repository.getInstance()` | Access to a global source | Can hide dependencies and create shared state; not necessarily a general Service Locator |
| `new OrderService(repository)` | Constructor injection | Caller explicitly bears responsibility for supplying collaborator |
| `process(order, pricingStrategy)` | Method injection if `pricingStrategy` is a per-call collaborator | Caller selects behavior for that specific operation |

An example where a constructor **accepts a locator** still does not push actual collaborators directly into the object:

```java
final class OrderService {
    private final ServiceLocator locator;

    OrderService(ServiceLocator locator) {
        this.locator = locator;
    }

    void place(Order order) {
        var repository = locator.get(OrderRepository.class);
        repository.save(order);
    }
}
```

Here the constructor only exposes `ServiceLocator`, while the `OrderRepository` dependency remains hidden inside `place`. That is still the **Service Locator lookup pattern**, even though the locator itself is passed via constructor. What matters is *who decides to look up the collaborator* and *whether the service's contract explicitly declares that collaborator*.

## 4. Seeing the trade-offs accurately

| Criterion | Constructor Injection | Service Locator inside service |
|---|---|---|
| Visibility of required collaborators | Clear via constructor | Must read code or docs for lookup calls |
| Setup at object creation | Caller/composition root provides dependencies | Service can be instantiated first, failing later if registration is missing |
| Swapping implementations | Pass a different implementation at instantiation | Change locator config, potentially affecting shared consumers |
| Unit testing | Easy to pass per-test stubs/fakes | Often requires setting up, swapping, or cleaning locator state |
| Coupling to infrastructure mechanism | Service can know only business interfaces | Service knows locator or container API |
| Lifecycle and scope | More visible at graph wiring site; still must be managed properly | Can resolve flexibly at call time, yet tracking scope and ownership is harder if lookups are ad hoc |
| Dependency call paths | Relatively explicit | New dependencies can arise inside runtime branches |

**Do not assume "constructor injection guarantees the application never fails at runtime."** The Java compiler checks that callers pass arguments of the right type to constructors, yet cannot validate full production configuration, environment info, or that a DI container can wire every branch of an object graph. Containers often detect certain errors at startup depending on configuration style and instantiation timing.

Service Locator is also not automatically wrong in every layer. It can be useful at **integration boundaries, startup points, plugin hosts, or infrastructure code** that must look up components by dynamic keys. The common problem is bringing a general-purpose lookup mechanism into many business classes, making dependencies non-explicit.

## 5. Testing: swapping collaborators without touching global state

With the DI version, each test can use its own dedicated fake. Save `DiVsLocatorDemoCheck.java` next to the example above:

```java
import java.util.concurrent.atomic.AtomicInteger;

public final class DiVsLocatorDemoCheck {
    public static void main(String[] args) {
        AtomicInteger calls = new AtomicInteger();

        DiVsLocatorDemo.PaymentGateway fake = (orderId, amountVnd) -> {
            if (!"ORD-TEST".equals(orderId) || amountVnd != 90_000) {
                throw new AssertionError("Wrong input");
            }
            calls.incrementAndGet();
            return new DiVsLocatorDemo.ChargeReceipt("FAKE-TX", amountVnd);
        };

        var service = new DiVsLocatorDemo.CheckoutWithDI(fake);
        var result = service.checkout("ORD-TEST", 90_000);

        if (!"FAKE-TX".equals(result.transactionId())
                || result.amountVnd() != 90_000
                || calls.get() != 1) {
            throw new AssertionError("Unexpected result");
        }

        System.out.println("PASS");
    }
}
```

```bash
javac DiVsLocatorDemo.java DiVsLocatorDemoCheck.java
java DiVsLocatorDemoCheck
```

This test proves the service uses the exact collaborator provided by the test and forwards `orderId` and `amountVnd` for a single call. There is no global service registration or post-test registry cleanup.

If using `CheckoutWithLocator`, tests must ensure `ServiceRegistry` currently holds the right `PaymentGateway` and that other tests do not alter that registration. Sequential tests can accidentally depend on execution order; concurrent tests can contend over configuration. A well-scoped locator with proper cleanup can mitigate this, yet tests then have to understand the locator mechanism instead of just inspecting the constructor of the object under test.

**Separating two axes of change:** the `PaymentGateway` implementation/fake is selected at the wiring site; `orderId` and `amountVnd` are data varying per `checkout` invocation. Do not register every order ID in a DI container merely because they appear in the same use case.

## 6. Relationship among DI, IoC, DIP, and DI container

These terms are related yet not synonymous:

- **Inversion of Control (IoC)** is the broad idea: transferring part of orchestration authority away from the component being used. For object wiring, business classes do not decide how collaborators are created.
- **Dependency Injection (DI)** is a specific technique: supplying collaborators from outside via constructor, method, or another injection mechanism. Constructor injection is usually best suited for collaborators required throughout a service's lifetime.
- **Dependency Inversion Principle (DIP)** addresses dependency direction between high-level policies and implementation details: components should rely on appropriate abstractions. DIP and DI complement each other yet are distinct concepts. One can inject a concrete class directly, or use an interface while still looking it up through a locator.
- **DI container** is a tool helping configure, create, wire, and sometimes scope an object graph. A container may expose a `getBean`/`resolve` API, yet **calling that API from business code** is Service Locator style. Having **the container automatically supply dependencies into constructors** is DI.

For example, at the **composition root**, lookup may still be used to obtain an input object for wiring:

```java
// Pseudocode at the application startup site.
PaymentGateway gateway = container.resolve(PaymentGateway.class);
CheckoutService checkoutService = new CheckoutService(gateway);
```

Here the lookup sits in code **responsible for composition**; `CheckoutService` simply receives `PaymentGateway`. Even if a container with service-lookup capabilities sits underneath, the business class retains an explicit constructor contract.

Conversely, if inside `CheckoutService.checkout(...)` it repeatedly calls `container.resolve(...)`, the business component knows about the container and controls dependency lookup itself. The two cases carry different architectural consequences.

## 7. Scope and lifecycle: does lookup-at-use-time solve the issue?

In web applications, a collaborator may live for the whole application, a single request, or a single transaction. These are **scope and ownership decisions**, independent of DI versus Service Locator.

Suppose a single `OrderService` is shared across requests, while a database connection may only be used during an open transaction. Trying to hold a request-scoped connection in the constructor for the service's entire lifetime gets the scope wrong. **Do not respond by switching all business logic to call the container directly.** Clearer options exist:

1. Scope `OrderService` appropriately if the architecture supports it.
2. Inject an abstraction such as `TransactionRunner`, `UnitOfWorkFactory`, or `ConnectionFactory`; the service requests creating/coordinating resources per operation, while opening/closing mechanics sit behind the abstraction.
3. At the request/transaction boundary, instantiate and pass corresponding dependencies into a handler object that lives only within that scope.

Plain Java example illustrating the factory idea:

```java
interface UnitOfWork extends AutoCloseable {
    void saveOrder(String orderId);

    @Override
    void close();
}

interface UnitOfWorkFactory {
    UnitOfWork open();
}

final class OrderWriter {
    private final UnitOfWorkFactory unitOfWorkFactory;

    OrderWriter(UnitOfWorkFactory unitOfWorkFactory) {
        this.unitOfWorkFactory = unitOfWorkFactory;
    }

    void save(String orderId) {
        try (UnitOfWork work = unitOfWorkFactory.open()) {
            work.saveOrder(orderId);
        }
    }
}
```

`UnitOfWorkFactory` is the injected collaborator; `orderId` is per-call data. Each `save` call opens a `UnitOfWork` and closes it inside `try-with-resources`. This illustrates **lifecycle-controlled provisioning**, without handing `OrderWriter` a general-purpose locator for every service type. The example assumes `close()` releases resources; transaction commit/rollback requires an additional contract suited to the real system.

If selecting an implementation by each request's payment method, you can inject `PaymentGatewaySelector` or `PaymentGatewayFactory` with a specialized API like `forMethod(PaymentMethod method)`. Runtime selection still occurs, yet the contract exposes only the capability actually needed instead of granting access to the entire application registry.

## 8. When is service lookup still reasonable?

Sometimes a program *genuinely* needs to locate services based on a plugin list or modules known only at runtime. For example, a host loads handlers by identifiers in configuration, inspects installed plugins, or prepares an object graph at startup. A specialized registry can fit well at that **dynamic boundary**.

Distinguish two design intents:

**Lookup to wire the application**:

```text
Startup/plugin host
      │
      ├── discover implementation by plugin key
      ├── create or fetch collaborator with proper scope
      └── new BusinessService(collaborator)
                         │
                         └── execute business logic
```

**Ad hoc lookup inside business logic**:

```text
BusinessService
      └── Registry.get(...), Context.getBean(...),
          GlobalServices.require(...), ...
            ├── requires configuration outside constructor
            └── obscures actual collaborators
```

To decide whether a locator is needed, ask: is looking up components by dynamic key a **legitimate responsibility of this class**, or is the class simply trying to use a known collaborator? If the collaborator is known in advance and required, constructor injection generally provides a clearer contract. If lookup itself is a needed capability, consider a narrow, purpose-built interface with clear error policies and transparent ownership.

## 9. How to refactor from active lookup to DI

Suppose current code looks like:

```java
final class InvoiceService {
    Invoice load(String invoiceId) {
        InvoiceRepository repository =
                GlobalServices.require(InvoiceRepository.class);
        return repository.findById(invoiceId);
    }
}
```

It can be migrated in steps:

1. **Identify actual collaborators.** Here it is `InvoiceRepository`; `invoiceId` is per-call input.
2. **Declare dependencies directly via constructor.** Replace `GlobalServices.require` with a `final` field, checking for `null` if the dependency is required.
3. **Move wiring out to the composition root.** Startup creates/supplies `InvoiceRepository` and builds `InvoiceService`.
4. **Use fakes in tests.** Pass a dedicated test implementation without touching global configuration.
5. **Review scope.** If the repository holds short-lived sessions, consider an appropriate scope or inject a factory; do not extend resource lifetimes beyond design intent.

Result in the service:

```java
final class InvoiceService {
    private final InvoiceRepository repository;

    InvoiceService(InvoiceRepository repository) {
        this.repository = Objects.requireNonNull(repository);
    }

    Invoice load(String invoiceId) {
        return repository.findById(invoiceId);
    }
}
```

The illustrative code assumes `InvoiceRepository` and `Invoice` already exist in the system. The key point is that the collaborator becomes an explicit part of the contract, while per-lookup data continues flowing through `load`.

In multi-layered applications, trace **callers** to place composition in the right spot. Changing only the constructor without updating wiring paths merely shifts the failure from lookup time to instantiation time. Do not replace a global Service Locator with a `ServiceLocator` instance injected into every class; that merely relocates where the locator is stored.

## 10. Self-check understanding

**Scenario A:** A `PdfExporter` class always needs `FontRenderer` and `FileStore`; each export receives `documentId` and `outputPath`. If the renderer and store are supplied at instantiation while ID and path go through `export(...)`, that is DI for the two collaborators and per-call inputs for the two values.

**Scenario B:** `ReportService` receives `ApplicationContext` in its constructor and then calls `context.getBean(ReportRepository.class)` on every report run. Even though the context is injected, fetching `ReportRepository` still follows Service Locator style.

**Scenario C:** At startup, `main` uses a registry to look up `MetricsClient` and then calls `new AnalyticsService(metricsClient)`. `AnalyticsService` receives its dependency via constructor injection; lookup occurs only at the composition root.

**Scenario D:** The same service handles multiple payment methods, each request choosing a different `paymentMethod`. If a `PaymentGatewayFactory` object is injected and selects a gateway based on `paymentMethod`, we still have DI for the factory and per-call data for the choice. Rules for creating/closing the gateway are needed if it owns resources.

### Practice question

Given this snippet:

```java
final class StockChecker {
    boolean available(String sku, int quantity) {
        var store = AppServices.get(InventoryStore.class);
        return store.inStock(sku, quantity);
    }
}
```

Answer before checking the hint: which part is the collaborator, which part is call data, and what needs to change to eliminate active dependency lookup?

<details>
<summary>Answer hint</summary>

`InventoryStore` is the collaborator; `sku` and `quantity` are per-check data. Move `InventoryStore` into the constructor, keep `available(sku, quantity)`, and let the composition root supply the implementation:

```java
final class StockChecker {
    private final InventoryStore store;

    StockChecker(InventoryStore store) {
        this.store = Objects.requireNonNull(store);
    }

    boolean available(String sku, int quantity) {
        return store.inStock(sku, quantity);
    }
}
```

The example illustrates structure only, assuming `InventoryStore` is already defined and input validation policy is handled in the appropriate place.

</details>

## Takeaways

- **DI pushes collaborators in from outside; Service Locator has the object look up collaborators from a provider.** Both can use the same interface, yet contract explicitness differs.
- **Active dependency lookup is broader than Service Locator:** calling `new` directly, using global singletons, or querying a container inside a service can all couple business classes to how dependencies are obtained.
- **Having a lookup API in a DI container does not turn every container usage into DI.** What matters is which layer performs the lookup; lookup at the composition root can still feed constructor injection into services.
- **Scope, ownership, and runtime implementation selection require dedicated design.** When creating short-lived resources or choosing plugins dynamically, specialized factories/selectors express needs more clearly than a general locator in business logic.
- **Plain Java is enough to practice DI:** pass collaborators via constructor, swap them with fakes in tests, keep per-request data in method parameters, and only then consider a DI container as the object graph grows more complex.

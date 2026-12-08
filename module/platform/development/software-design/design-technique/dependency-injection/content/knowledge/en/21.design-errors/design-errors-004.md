# Service Locator, global containers, and hidden dependencies

**Dependency Injection (DI)** separates **using a dependency** from **selecting, creating, and wiring that dependency**. With constructor injection, a business class declares its required collaborators right in the constructor signature; the composition root instantiates and passes concrete objects from the outside.

**Service Locator** causes confusion because it can also return objects behind interfaces. Rather than receiving dependencies, the business class actively queries a registry or container to **look up** dependencies when needed. If that registry sits in a global `static` variable, the problems also spill into application lifecycle, testability, and handling concurrent requests.

This lesson belongs to the **Design Errors** chapter of the **DEPENDENCY_INJECTION** module. We will analyze why *a program using interfaces and having a container* is not necessarily applying DI at the right boundary, how to recognize **hidden dependencies**, and how to migrate incrementally from a service locator to **constructor injection + composition root**. All hands-on examples use **plain Java** before considering framework DI containers.

After this lesson, you will be able to:

- Distinguish **Service Locator** from **Dependency Injection**, even when both use a container API.
- Identify global containers, mutable static registries, and patterns that hide dependencies from constructor signatures.
- Explain impacts on initialization correctness, adapter substitutability, lifecycle/scope, concurrency, and testing.
- Determine **where calling the container is legitimate** versus where dependency lookup is leaking into business logic.
- Refactor step by step to declare needed contracts and centralize wiring at the composition root.
- Test services directly using fakes without setting up or resetting global state.

## 1. What is a Service Locator?

**Service Locator** is a pattern where an object **actively queries a service source** to obtain its dependencies, typically by type key, name, or string:

~~~java
// Illustrative lookup API; class names are for explanation only.
OrderRepository orders =
        ServiceRegistry.get(OrderRepository.class);
~~~

A registry can supply an exact concrete `OrderRepository`. However, **from the perspective of someone using the business class**, the dependency may not appear anywhere where the class is instantiated.

~~~java
final class CheckoutService {
    // No constructor parameters.
    void checkout(Order order) {
        OrderRepository orders =
                GlobalServices.get(OrderRepository.class);
        orders.save(order);
    }
}

// Looking here does not tell you CheckoutService needs OrderRepository.
CheckoutService checkout = new CheckoutService();
~~~

If the registry has not registered `OrderRepository`, constructing `CheckoutService` can still succeed; failure happens only when `checkout()` runs. That is a classic symptom of a **hidden dependency**.

Compare with constructor injection:

~~~java
final class CheckoutService {
    private final OrderRepository orders;

    CheckoutService(OrderRepository orders) {
        this.orders = java.util.Objects.requireNonNull(orders);
    }

    void checkout(Order order) {
        orders.save(order);
    }
}
~~~

In the latter version, getting a valid `CheckoutService` requires supplying an `OrderRepository`. The difference is not whether an interface is used; it lies in **who decides and who actively fetches the dependency**.

### Dependency flow diagram

~~~mermaid
flowchart LR
    subgraph Locator["Service Locator"]
        CallerA["Caller"] --> ServiceA["CheckoutService"]
        ServiceA -->|"get(OrderRepository)"| Registry["Global registry"]
        Registry --> AdapterA["Repository adapter"]
    end
    subgraph DI["Constructor injection"]
        Root["Composition root"] -->|"creates"| AdapterB["Repository adapter"]
        Root -->|"new CheckoutService(adapter)"| ServiceB["CheckoutService"]
        ServiceB -->|"calls via interface"| AdapterB
    end
~~~

In the Service Locator model, business code has a **dependency edge to the lookup mechanism**. In the constructor DI model, wiring code sits at the outer boundary; business code uses the dependencies supplied to it.

## 2. Comparing what developers actually need

| Criterion | Service Locator in business code | Constructor injection |
| --- | --- | --- |
| Where do required dependencies show? | Inside method bodies or locator calls | In constructor parameters |
| Creating an object missing a dependency | Can succeed; failure appears at lookup time | Can reject immediately in the constructor if missing |
| Swapping adapters in unit tests | Requires configuring/mocking a registry or container | Pass fakes directly |
| Coupling to the DI mechanism | Class must know the lookup API or global holder | Class only needs to know business interfaces |
| Reading the object graph from the composition root | Edges looked up at runtime are not all visible | Constructors and wiring are clearly visible |
| Scope and lifecycle | Easy to look up out of scope or cache wrong instances | Still needs scope design, but dependencies are supplied at clear boundaries |
| Refactoring when adding a dependency | Can just add a lookup inside code | Constructor changes; instantiation sites are forced to be reviewed |
| Risk of hidden dependencies | High if lookups live inside business logic | Lower for required collaborators |

Constructor injection **does not automatically guarantee the entire architecture is sound**. You can still pass an overly broad abstraction, misuse a mutable singleton, or create a circular dependency. However, it surfaces **the class's needs at the initialization boundary**, helping catch problems earlier.

### Key sign: dependency not declared in the API

Try showing a service's constructor to a colleague who has not read the class body. Can they tell which systems must exist to use the service?

With:

~~~java
new PaymentService();
~~~

it is impossible to tell whether the service internally fetches `PaymentGateway`, `AuditTrail`, and `Clock`.

With:

~~~java
new PaymentService(gateway, audit, clock);
~~~

the valid construction requirements are clear. The composition root or DI container also gets a **typed dependency list** to wire rather than having to know what each business method will look up.

## 3. Global containers are a particularly risky variant

A `static` field can make a registry accessible from anywhere:

~~~java
// Illustrates a risk-prone design style.
public final class GlobalContainer {
    public static Object get(String name) {
        // Returns a previously registered object.
        throw new UnsupportedOperationException();
    }
}
~~~

The issue is not simply the `static` keyword. Notable consequences when a registry is **mutable, global, and called across multiple services** include:

- **Implicit initialization ordering:** whether a class works depends on whether someone registered the right service beforehand.
- **Cross-test state leakage:** test A alters a binding; test B forgets to reset and gets the wrong fake.
- **Multiple apps/contexts in one JVM:** a single registry can mix wiring graphs that ought to remain independent.
- **Concurrency bugs:** registering or swapping bindings while threads perform lookups can race; adding `ConcurrentHashMap` does not fix semantic scope bugs.
- **Unclear ownership:** does the returned object belong to the container, request, or caller? Who is allowed to close it?
- **Hard to find usages:** `get(String)` or `get(Class<?>)` calls can appear everywhere, making the object graph hard to trace.

Not all `static` data is a Service Locator. **Immutable constants** or pure utility functions that do not look up collaborators do not have this issue. The pattern to watch out for is a **global access point holding or resolving services that vary with configuration and lifecycle**.

### Two test configurations can interfere with each other

~~~text
Test A:
  GlobalContainer.register(PaymentGateway, FakeGatewayA)
  new PaymentService().pay(...)  -> FakeGatewayA

Test B:
  GlobalContainer.register(PaymentGateway, FakeGatewayB)
  new PaymentService().pay(...)  -> FakeGatewayB

If both tests run in parallel or reset improperly:
  A may use FakeGatewayB, or B may use A's binding.
~~~

This is an example of *test contamination*. When services receive injections directly, each test can build **its own graph**:

~~~java
PaymentService serviceA = new PaymentService(fakeGatewayA);
PaymentService serviceB = new PaymentService(fakeGatewayB);
~~~

The two services do not contend over a global registry. Still, fakes sharing a static data source or infrastructure resource can interfere with tests; DI clarifies boundaries, rather than automatically isolating all state.

## 4. Service Locator is not synonymous with a DI container

A **DI container** may offer a `getBean(...)`, `resolve(...)`, or similar API. **Where that API is called** determines whether it serves the composition root or is being misused as a service locator inside business logic.

~~~java
// APPROPRIATE: entry point / composition root retrieves a wired service.
CheckoutService checkout = container.resolve(CheckoutService.class);
checkout.checkout(order);
~~~

Here, fetching an **entry service** at bootstrap or an integration boundary delegates wiring to the container. `CheckoutService` has no knowledge of the container and receives its dependencies via constructor.

~~~java
// DISCOURAGED: business service actively looks up dependencies.
final class CheckoutService {
    private final Container container;

    CheckoutService(Container container) {
        this.container = container;
    }

    void checkout(Order order) {
        OrderRepository orders =
                container.resolve(OrderRepository.class);
        orders.save(order);
    }
}
~~~

Even though `Container` was **injected via constructor**, the business code still exhibits **Service Locator behavior**: it depends on a **dynamic lookup mechanism**, and the `OrderRepository` it needs remains absent from the signature. "Injecting the container" is not equivalent to "injecting the actually required dependencies."

### Appropriate boundaries for using a container

| Call site | Assessment | Reason |
| --- | --- | --- |
| `main`, bootstrap, or composition root | Usually appropriate | This is where the object graph is built/fetched to run the application |
| Framework adapter at request/job boundary | Can be appropriate | Adapter obtains the entry service from the container and forwards data into business logic |
| Configuration/registration module | Appropriate when deliberate | Place to declare bindings, scopes, and lifecycles |
| Business services, domain objects | Should be avoided | Hidden dependencies, coupling to lookup mechanism |
| Typed factory, explicitly injected | Can be appropriate | The contract to create needed objects appears in the constructor |
| Static global holder called with `get(...)` everywhere | Should be avoided | Mixes scopes and hides edges in the object graph |

**Service Locator is an issue with the *usage pattern*, not necessarily with a class named Registry or Container itself.** A registry may be an internal detail of the composition root; it becomes a source of hidden dependencies when consumers use it themselves to find collaborators.

## 5. Forms of hidden dependencies beyond `GlobalContainer.get()`

Not every hidden dependency is written as an obvious `get` call:

| Form | Manifestation | Impact |
| --- | --- | --- |
| **Static holder** | `Services.repository()` | Business code relies on globally configured objects |
| **Thread-local locator** | `CurrentContext.repository()` | Depends on implicit thread/scope; async hops may lose or leak context |
| **Interface-wrapped service locator** | Inject `ServiceResolver` and call `resolver.get(OrderRepository.class)` | Constructor shows the resolver, not the real repository |
| **Container injection** | Inject `ApplicationContext` or `BeanFactory` to call `getBean` everywhere | Domain logic becomes bound to the framework |
| **String keys / dynamic keys** | `registry.get("payment")` then cast | Misnamed keys or wrong types usually surface only at runtime |
| **Constructor reading environment itself** | `new PaymentService()` calls `System.getenv()` and builds adapters itself | Hides configuration and wiring policy |
| **Universal factory** | `factory.create(Class<T>)` called from every service | May simply be a renamed locator |
| **Implicit field injection** | A field populated by the framework after construction | Required dependencies are hard to see at plain Java creation sites |

Not all ways of reading values from ambient context are wrong in the same manner. For instance, logging/tracing libraries may have dedicated ambient contexts with strict rules; however, when **business rules need an important collaborator**, prefer **explicit contracts and parameters**. In particular, request/tenant data must not be read implicitly from a mutable singleton across thread switches.

## 6. Risks to design, failure timing, and substitutability

A service looking up dependencies inside a method can compile cleanly even with no bindings present:

~~~java
final class InvoiceService {
    void issue(Invoice invoice) {
        InvoiceRepository repository =
                GlobalServices.get(InvoiceRepository.class);
        repository.save(invoice);
    }
}
~~~

Here, calling `new InvoiceService()` has no chance to confirm that `InvoiceRepository` exists. Failure may emerge in a rare branch only when `issue()` runs.

Constructor injection states the precondition right at wiring time:

~~~java
final class InvoiceService {
    private final InvoiceRepository repository;

    InvoiceService(InvoiceRepository repository) {
        this.repository = java.util.Objects.requireNonNull(
                repository, "repository");
    }

    void issue(Invoice invoice) {
        repository.save(invoice);
    }
}
~~~

If code calls `new InvoiceService()` without arguments, **the compiler catches that no matching constructor exists**. If `null` is passed, the constructor can reject early. Still, Java does not automatically verify that an adapter satisfies the business contract properly; that still requires documentation and contract/integration tests.

### Inverted dependency direction done wrong

Under the Dependency Inversion Principle (DIP), business logic should depend on **stable abstractions driven by business needs**. When a service imports the container API, it depends on **wiring infrastructure** just to retrieve another abstraction.

~~~mermaid
flowchart LR
    subgraph Hidden["Locator inside business logic"]
        BusinessA["Business service"] --> Resolver["Global container / resolver"]
        Resolver --> ConcreteA["Concrete adapter"]
    end
    subgraph Explicit["Constructor DI"]
        App["Composition root"] --> Port["Business port"]
        App --> Adapter["Concrete adapter"]
        BusinessB["Business service"] --> Port
        Adapter -.->|"implements"| Port
    end
~~~

The key point is not "forbidding services from ever knowing a library type," but keeping **decisions about creating, choosing, and locating collaborators** at the appropriate boundary. An `OrderRepository` port needed by a use case is far more meaningful than a `GlobalServiceRegistry` providing the ability to fetch anything.

## 7. Java 17 example: comparing service locator with constructor injection

The program below uses **Java 17+**, with no external libraries. It contains a global registry that is **intentionally flawed by design** to observe hidden dependencies, alongside a cleaner service version receiving its repository and sender via constructor.

This registry is purely an educational tool; it has no scope, shutdown, or synchronization mechanisms and **must not be used as a production DI container**.

Save to `Main.java`:

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

record Order(String id, long amountCents) {
    Order {
        if (id == null || id.isBlank() || amountCents <= 0) {
            throw new IllegalArgumentException("Invalid order");
        }
    }
}

interface OrderRepository {
    void save(Order order);
}

interface ReceiptSender {
    void send(Order order);
}

// Concrete adapter; implementation details do not belong in the service.
final class InMemoryOrderRepository implements OrderRepository {
    private final Map<String, Order> orders = new HashMap<>();

    @Override
    public void save(Order order) {
        Objects.requireNonNull(order, "order");
        if (orders.putIfAbsent(order.id(), order) != null) {
            throw new IllegalArgumentException(
                    "Duplicate order: " + order.id());
        }
        System.out.println("STORE: " + order.id());
    }
}

final class ConsoleReceiptSender implements ReceiptSender {
    @Override
    public void send(Order order) {
        System.out.println("RECEIPT: " + order.id());
    }
}

// FOR ANTI-PATTERN DEMONSTRATION ONLY.
// Mutable global registry, not designed for multiple threads.
final class GlobalServices {
    private static final Map<Class<?>, Object> VALUES = new HashMap<>();

    private GlobalServices() {}

    static <T> void install(Class<T> type, T service) {
        VALUES.put(
                Objects.requireNonNull(type, "type"),
                type.cast(Objects.requireNonNull(service, "service")));
    }

    static <T> T get(Class<T> type) {
        Object value = VALUES.get(Objects.requireNonNull(type, "type"));
        if (value == null) {
            throw new IllegalStateException(
                    "Missing binding: " + type.getSimpleName());
        }
        return type.cast(value);
    }

    static void clear() {
        VALUES.clear();
    }
}

// Has hidden dependencies: does not accept repository/sender in constructor.
final class HiddenCheckout {
    void checkout(Order order) {
        Objects.requireNonNull(order, "order");

        OrderRepository orders = GlobalServices.get(OrderRepository.class);
        ReceiptSender sender = GlobalServices.get(ReceiptSender.class);

        orders.save(order);
        sender.send(order);
    }
}

// Constructor DI: required contracts are visible at instantiation site.
final class CheckoutService {
    private final OrderRepository orders;
    private final ReceiptSender sender;

    CheckoutService(OrderRepository orders, ReceiptSender sender) {
        this.orders = Objects.requireNonNull(orders, "orders");
        this.sender = Objects.requireNonNull(sender, "sender");
    }

    void checkout(Order order) {
        Objects.requireNonNull(order, "order");
        orders.save(order);
        sender.send(order);
    }
}

// Composition root: selects implementations and wires the object graph.
public class Main {
    public static void main(String[] args) {
        GlobalServices.clear();
        HiddenCheckout hidden = new HiddenCheckout();

        // Failure appears only when the method using the dependency is called.
        try {
            hidden.checkout(new Order("MISSING", 1_000));
        } catch (IllegalStateException expected) {
            System.out.println("Hidden failure: " + expected.getMessage());
        }

        // Global state must be set up before the hidden service works.
        GlobalServices.install(
                OrderRepository.class, new InMemoryOrderRepository());
        GlobalServices.install(
                ReceiptSender.class, new ConsoleReceiptSender());

        hidden.checkout(new Order("BAD-01", 10_000));

        // Clearer approach: create collaborators at the composition root.
        OrderRepository repository = new InMemoryOrderRepository();
        ReceiptSender sender = new ConsoleReceiptSender();

        CheckoutService explicit =
                new CheckoutService(repository, sender);
        explicit.checkout(new Order("GOOD-01", 20_000));

        GlobalServices.clear(); // clean up demo data only
    }
}
~~~

Compile and run:

~~~bash
javac Main.java
java Main
~~~

Expected output:

~~~text
Hidden failure: Missing binding: OrderRepository
STORE: BAD-01
RECEIPT: BAD-01
STORE: GOOD-01
RECEIPT: GOOD-01
~~~

### What is observed?

1. **`HiddenCheckout` can be constructed even when dependencies are missing.** The "Missing binding" error surfaces only when `checkout()` performs the lookup.
2. **The global registry is an implicit prerequisite.** Looking solely at `HiddenCheckout`'s constructor does not tell you that `OrderRepository` and `ReceiptSender` must be installed.
3. **`CheckoutService` receives dependencies via its constructor.** There is no need to access `GlobalServices` to construct or run the service.
4. **The exact same business contracts are still used.** The difference is how dependencies are supplied, not whether `OrderRepository` remains an interface.
5. **The composition root is the point of adapter selection.** It can switch from an in-memory repository to JDBC without changing `CheckoutService` logic as long as the adapter preserves the contract.

**Example limitations:** `HashMap` in both the registry and repository is only for a single-threaded console program. Multi-threaded servers require separate concurrency design. Also, `save()` succeeding followed by `send()` failing can leave persisted state without a sent receipt; DI does not automatically add transactions or guarantee exactly-once delivery.

## 8. Testing the service without initializing a registry

With constructor DI, tests can swap adapters with fakes using plain Java alone. Each test constructs its own service and call list; there is no need for `GlobalServices.clear()` or special execution ordering.

Save `CheckoutServiceTest.java` in the same directory as `Main.java`:

~~~java
import java.util.ArrayList;
import java.util.List;

public class CheckoutServiceTest {
    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        List<String> calls = new ArrayList<>();

        // Both interfaces have only a single method.
        OrderRepository repository =
                order -> calls.add("save:" + order.id());
        ReceiptSender sender =
                order -> calls.add("send:" + order.id());

        CheckoutService service =
                new CheckoutService(repository, sender);

        service.checkout(new Order("TEST-01", 15_000));

        check(calls.equals(List.of(
                "save:TEST-01",
                "send:TEST-01")),
                "Checkout must save before sending receipt");

        // If saving fails, the receipt must not be sent.
        OrderRepository failingRepository = order -> {
            throw new IllegalStateException("Store unavailable");
        };
        ReceiptSender mustNotSend = order -> {
            throw new AssertionError("Should not send after save failure");
        };

        CheckoutService failed =
                new CheckoutService(failingRepository, mustNotSend);

        boolean expectedFailure = false;
        try {
            failed.checkout(new Order("TEST-FAIL", 20_000));
        } catch (IllegalStateException expected) {
            expectedFailure = true;
        }
        check(expectedFailure, "Storage failure must be visible");

        // Required dependencies are checked at creation time.
        boolean missingRepositoryRejected = false;
        try {
            new CheckoutService(null, sender);
        } catch (NullPointerException expected) {
            missingRepositoryRejected = true;
        }
        check(missingRepositoryRejected,
                "Null repository must be rejected at construction");

        boolean missingSenderRejected = false;
        try {
            new CheckoutService(repository, null);
        } catch (NullPointerException expected) {
            missingSenderRejected = true;
        }
        check(missingSenderRejected,
                "Null sender must be rejected at construction");

        System.out.println("PASS");
    }
}
~~~

Run:

~~~bash
javac Main.java CheckoutServiceTest.java
java CheckoutServiceTest
~~~

Expected output: `PASS`.

The test only proves **how `CheckoutService` coordinates with fakes**; it does not prove a real JDBC repository is durable or a real sender delivers successfully. Adapter and integration tests must be written separately against their respective contracts.

### What if you have to test `HiddenCheckout`?

Tests are forced to perform extra steps absent from the constructor:

~~~java
// Illustrates the impact of hidden dependencies.
GlobalServices.clear();
GlobalServices.install(OrderRepository.class, fakeRepository);
GlobalServices.install(ReceiptSender.class, fakeSender);

new HiddenCheckout().checkout(order);

GlobalServices.clear(); // easy to miss if the test fails mid-way
~~~

While temporarily maintaining legacy code, you should use `try/finally` to reset test state or run tests in isolated environments. Still, cleanup is only a **transitional mitigation**, not something that makes dependencies explicit. Tests running in parallel against the same mutable global registry still risk interfering with one another.

## 9. Containers and scope consistency: "when lookup happens" is no small matter

A dynamic locator may return:

- **Singleton:** multiple lookups receive the same instance within the container's scope.
- **Transient/prototype:** multiple lookups may create distinct instances.
- **Request-scoped:** the result depends on the current request context.
- **Unit-of-work context:** the result is reused across the current unit of work.

If a service calls `locator.get(Session.class)` multiple times itself, it implicitly decides **resolution timing** and can inadvertently switch sessions between steps within the same unit of work.

~~~java
// Illustrates a semantic bug when the provider creates a new instance each time.
void processOrder(String id) {
    WorkUnit first = globalLocator.get(WorkUnit.class);
    first.modify(id);

    WorkUnit second = globalLocator.get(WorkUnit.class);
    second.commit(); // may not cover changes made on first
}
~~~

In the snippet above, if the locator returns the same unit, behavior differs; if it returns a new unit, it is broken. **The contract must specify whether steps need a shared instance.** Looking up repeatedly hides that decision from the use-case boundary and makes bugs hard to spot.

A clearer approach: **the composition root or application coordinator** creates one unit and passes that exact instance to all processing steps:

~~~java
// Conceptual code; WorkUnit and services are assumed declared.
try (WorkUnit unit = factory.open()) {
    DiscountService discount = new DiscountService(unit);
    ApprovalService approval = new ApprovalService(unit);

    discount.apply(orderId);
    approval.approve(orderId);
    unit.commit();
}
~~~

This snippet is not a standalone Java program. It illustrates **unit-of-work ownership** and object identity consistency within a single operation.

### Global containers do not solve request scope

A singleton global registry does not automatically become request-scoped when multiple HTTP requests arrive. It might supply a framework-generated scoped proxy, but then the application **depends on specific scoping and proxy mechanics**. If a service stores **request A's target** in a shared field and reuses it during request B, data can leak even though the initial locator resolution succeeded.

You must separate **resolution timing**, **object lifetime**, and **resource ownership**. A container does not automatically make a mutable dependency thread-safe or valid after its scope expires.

## 10. Factories and Providers: cases where indirect lookup still has a valid reason

Do not take this lesson to mean "every provider is a flawed Service Locator." An **explicitly injected typed factory/provider** can be the right abstraction when each call needs a fresh collaborator or a scoped object.

For example, each file export must open a new session owned by that export call:

~~~java
interface ExportSession extends AutoCloseable {
    void write(byte[] bytes);

    @Override
    void close();
}

interface ExportSessionFactory {
    // Each call returns a new session owned by the caller.
    ExportSession open();
}

final class ExportService {
    private final ExportSessionFactory sessions;

    ExportService(ExportSessionFactory sessions) {
        this.sessions = java.util.Objects.requireNonNull(sessions);
    }

    void export(byte[] bytes) {
        try (ExportSession session = sessions.open()) {
            session.write(bytes);
        }
    }
}
~~~

What makes this different from a Service Locator?

- `ExportService`'s constructor **declares the exact capability needed**: creating an `ExportSession`.
- `ExportSessionFactory` has a **specialized contract**, not an API for fetching any service by name or type.
- The composition root chooses how sessions, timeouts, clients, and scopes are created.
- Unit tests can supply a fake factory and verify how many sessions are created and closed.
- The ownership obligation ("caller closes the session") is stated explicitly instead of guessing container scopes.

If you replace `ExportSessionFactory` with a `ServiceResolver` having `<T> T get(Class<T> type)` and use it from every service, that can still be an **injected Service Locator**, merely relocating where the registry lives.

### When does `Supplier<T>` make sense?

A `Supplier<ExportSession>` can substitute for a specialized factory if no arguments are needed and **the creation/ownership contract is clear**. However, `Supplier<T>` itself **does not guarantee** `get()` always creates a fresh object: it could return a singleton, a lazy-memoized instance, or a scoped object.

Therefore, factories/providers should appear only when the consumer truly needs to **control when a collaborator is acquired or created**. If the same repository is always used throughout the service's lifetime, passing `OrderRepository` directly is simpler and clearer.

## 11. Identifying and refactoring in a real codebase

Switching every service locator to constructor injection all at once can be risky when many entry points and scopes depend on the existing registry. You can refactor **one vertical business slice at a time**, without tearing everything apart simultaneously.

### Step 1: map lookups and owners

Search for APIs such as:

~~~text
GlobalServices.get(...)
ServiceLocator.resolve(...)
ApplicationContext.getBean(...)
StaticRegistry.instance(...)
CurrentContext.service(...)
System.getenv(...) + new Adapter(...)
~~~

For each site, note:

| Question | Purpose |
| --- | --- |
| Which **capability** does the consumer actually need? | Find the real business interface/contract |
| Is the dependency required? | Decide between constructor, optional policy, or factory |
| Is it created fresh or shared? | Determine scope and identity |
| Who closes the resource? | Identify the lifecycle owner |
| Does the lookup happen inside a request/job/async callback? | Check thread context and valid lifetime |
| How many entry points construct the consumer? | Estimate where wiring and tests need updating |

### Step 2: declare specific dependencies in the constructor

Before:

~~~java
final class ReportService {
    void publish(Report report) {
        NotificationSender sender =
                GlobalServices.get(NotificationSender.class);
        sender.send(report.toOrder());
    }
}
~~~

After (illustrating appropriate types and contracts):

~~~java
final class ReportService {
    private final NotificationSender sender;

    ReportService(NotificationSender sender) {
        this.sender = java.util.Objects.requireNonNull(sender);
    }

    void publish(Report report) {
        sender.send(report.toOrder());
    }
}
~~~

These snippets illustrate before/after and are **not standalone runnable files**, since `Report` and `toOrder()` are assumed to exist. What is being fixed is **the direction collaborators are supplied**, without altering notification-sending semantics.

### Step 3: move selection and creation to the composition root

~~~java
NotificationSender sender = new SmtpNotificationSender(config);
ReportService reports = new ReportService(sender);
~~~

Wiring belongs in bootstrap; it can be split into assembly functions if the graph is large. If the application uses a container, register `NotificationSender` and let the container invoke `ReportService`'s constructor.

**Avoid adding a no-arg constructor that still performs an implicit lookup**:

~~~java
// Tends to prolong the anti-pattern during migration.
ReportService() {
    this(GlobalServices.get(NotificationSender.class));
}
~~~

That leaves an initialization path with a hidden dependency in place. If backward compatibility is needed, use an adapter/facade only at a **controlled legacy boundary**, with a removal plan and dedicated tests; never replicate shortcuts into new services.

### Step 4: test with fakes before changing all wiring

Instantiate the service with fake repositories/senders to lock down expected behavior. Then update each entry point's composition root to supply the proper dependencies.

If a service currently has a **fallback behavior** to the global registry on `null`, remove the fallback and express optional dependencies explicitly with a fitting contract. "Not found in the container" should not automatically be treated as "collaborator not needed."

### Step 5: remove global paths and verify scope/lifecycle

Once no business consumers call the global locator, remove or restrict the registry to the permitted bootstrap zone. Verify:

- Tests no longer need `GlobalServices.clear()`.
- No code path silently fetches a different dependency than the injected instance.
- Each request/job uses the right scope without retaining expired objects.
- Resources are closed by the right owner, not prematurely closed by consumers.
- Startup/wiring tests exist for critical entry points.
- If a container is used, registered beans are unambiguous and no circular dependencies are hidden via dynamic lookup.

### Note on "injecting the container so we don't have to edit constructors"

Injecting the container into every service appears to reduce wiring lines, yet turns **one huge, unbounded dependency** into an escape hatch. Whenever a new collaborator is needed, developers simply add `container.get(...)` inside a method body, bypassing the constructor contract. This is a warning sign prioritizing refactoring, not an end goal.

## 12. Exceptions: discovery and extensibility require dedicated design

Some systems genuinely need to discover plugins, adapters, or handlers by name at runtime. There, a registry **can be a legitimate detail**, provided boundaries and contracts are clear:

- At bootstrap, a plugin registry can be used to **select and wire a set of handlers** per validated configuration.
- A **typed factory** can provide handlers by business key, such as `Handler create(HandlerType type)`, rather than giving consumers the entire container.
- Choices depending on runtime data can belong to **Strategy** or a dispatcher with a clear contract injected via constructor.
- If plugins have lifecycles, the registry/factory must document **who creates, caches, closes, and handles failing plugins**.
- Do not let domain objects resolve arbitrary services just because the architecture supports plugins.

For example:

~~~java
interface PaymentProcessor {
    Receipt process(PaymentRequest request);
}

interface PaymentProcessorFactory {
    PaymentProcessor forChannel(PaymentChannel channel);
}
~~~

This is **design code**, not a standalone program, as `Receipt`, `PaymentRequest`, and `PaymentChannel` are assumed. The `forChannel` contract has a clear scope; it does not provide every object type in the application.

**What matters is the level of access the abstraction grants to the consumer.** A specialized factory states its need explicitly; a generic service locator capable of returning any service can render responsibility boundaries meaningless.

## 13. Common troubleshooting diagnostic table

| Symptom | Likely cause | Fix direction |
| --- | --- | --- |
| `new Service()` succeeds, yet a rare method fails with "No bean" | Dependency looked up lazily/late | Move required collaborator to the constructor |
| Unit test passes only if another test registered a fake first | Mutable global container and test ordering | Build isolated graphs/fakes in each test |
| Two parallel tests receive the wrong adapter | Overwriting global bindings | Avoid shared mutable registries across tests; inject separate instances |
| Service directly imports container API | Service Locator leaked into business logic | Pass typed interfaces/factories via constructor |
| Container returns objects in the wrong scope | Lifetime decision hidden in lookup | Establish clear scopes at request/job boundaries |
| Registry uses `String` keys and casts `Object` | Not type-checked at compile time | Use typed registration/factories or constructor injection |
| Each method resolves a different session | Unit of work not shared properly | Acquire/create context once per unit of work |
| Service closes a client fetched from container itself | Ownership is unclear | Let the client's owner manage its lifecycle |
| Circular dependency "fixed" by deferred lookup | Cycle delayed, not eliminated | Split responsibilities or pass data via methods |
| Configuration changes yet service keeps using old object | Snapshot and lifecycle unclear | Define reload/graph-rebuild mechanics |
| Constructor accepts `ObjectProvider<Object>` and casts arbitrarily | Generic locator wrapped in a provider | Switch to specialized providers/factories |
| Too many constructor parameters | Class may be carrying multiple responsibilities | Evaluate cohesion; do not switch to a locator automatically |

### "Too many constructor parameters" is not enough reason to hide them

If a service needs 12 collaborators, moving them all into `GlobalContainer.get(...)` shortens the constructor without **reducing the true number of dependencies**. That can signal the service handles multiple use cases or lacks a meaningful abstraction. Review responsibilities and dependency direction first, then choose an appropriate wiring structure.

## 14. DI design review checklist

Before merging a new service or migrating to a framework, ask:

1. **Does the constructor declare all required collaborators?** Are there lookups inside the service body?
2. **Does the service directly call `container.resolve`, `getBean`, or a static registry anywhere?**
3. **Does business code import a registry/framework type solely to obtain adapters?**
4. **Is implementation selection centralized at the composition root/assembly or scattered across use cases?**
5. **Are there implicit dependencies on bootstrapping order, unit test order, or environment variables?**
6. **Can the service be instantiated with fakes in plain Java without starting a container?**
7. **Do injected providers/factories have specialized contracts, or are they universal locators?**
8. **Does each dependency's scope match the consumer's lifetime?** Is request state held inside a singleton?
9. **Who owns and closes resources?** If resolved lazily, is closing responsibility explicitly defined?
10. **Do container startup/wiring tests catch missing bindings and misconfigurations?**
11. **Do concurrent scenarios share a mutable registry?** Can two independent object graphs be created?
12. **If plugins/runtime selection exist, are discovery boundaries constrained and tested?**

### Self-check

**Scenario A:** `OrderService` accepts `ApplicationContext` via its constructor, then calls `context.getBean(OrderRepository.class)` inside each method. Is this proper constructor injection for `OrderRepository`?

**No.** The container is injected, yet `OrderRepository` is still looked up invisibly inside method bodies. This is Service Locator behavior. Inject `OrderRepository` directly if it is a required dependency.

**Scenario B:** `Main` calls `container.resolve(CheckoutService.class)` and passes the service to an HTTP server. Is every call to `resolve` an anti-pattern?

**No.** The composition root and integration boundary need to retrieve the entry service to start the application. Judge by **where the call sits and its responsibility**, not merely the API name.

**Scenario C:** A global registry uses `ConcurrentHashMap`. Does that address all Service Locator problems?

**Not yet.** The map may support concurrent access under its rules, yet dependencies remain hidden; scopes/ownership can still be wrong; tests and application graphs still risk relying on global state.

**Scenario D:** `ExportService` accepts `ExportSessionFactory`, calling `open()` on each export to create a new session and closing it with `try-with-resources`. Is this a Service Locator?

**Not necessarily.** This is a **typed factory** with a specific responsibility declared in the constructor; provided creation and ownership contracts are accurate, it is a sound DI choice.

**Scenario E:** A service has many constructor parameters. The team switches to `GlobalServices.get(...)` so the constructor is empty. Has the design become simpler?

**Not in terms of real dependencies.** Collaborator needs remain; they are merely hidden. Evaluate cohesion, split responsibilities, and structure the composition root first.

**Scenario F:** Two tests swap bindings in a static container while running in parallel and occasionally get the wrong fake. Is this because Java generics cannot check `Class<T>`?

**That is not the primary cause.** This is **shared global wiring state**. A better approach is having each test construct its own service with its own fakes or isolated graphs/containers; adding type checks alone creates no isolation.

## Takeaways

**Service Locator makes an object actively search for dependencies; Dependency Injection provides dependencies from the outside.** A container or registry can be valid at the **composition root**, yet when business services call a global container to find collaborators, it creates **hidden dependencies**, obscuring the object graph, scopes, and ownership. To fix this, state required contracts explicitly in constructors, pick adapters at bootstrap, keep specialized factories/providers when per-task creation is needed, and test services with fakes in plain Java. A DI container automates wiring; it does not turn a Service Locator embedded in business logic into an explicit design.

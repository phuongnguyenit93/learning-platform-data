# What a Container Is and What Work Is Automated

When practicing **Dependency Injection (DI)** in plain Java, we can create `OrderRepository` and `PaymentGateway` ourselves and pass them into the constructor of `CheckoutService`. This approach separates **code that uses dependencies** from **code that selects, creates, and wires dependencies**, in line with Inversion of Control (IoC). However, when an application has hundreds of objects, multiple configuration environments, and different lifetimes, the composition root may have to perform many repetitive steps.

A **DI container** (Dependency Injection container) is a software component that **manages how objects are created, provided, wired, and often their lifecycle** according to configuration or registration rules. A container can handle most of these repetitive wiring operations for us; business classes can still receive dependencies via constructors just as in plain Java.

The core goal of this lesson in the **DI Containers** chapter is to recognize **what a container automates**, **what configuration/contracts it needs to do so**, and **which design decisions remain the developer's responsibility**. We will start from a manual composition root, simulate a container's mechanism in Java 17, and only then look at corresponding concepts in a framework.

After this lesson, you will be able to:

- Distinguish between **DI**, **IoC**, the **Dependency Inversion Principle (DIP)**, and a **DI container**.
- Explain **registration/binding**, **resolution**, and **object graph** assembly mechanisms.
- Understand how a container can manage singletons, newly created objects, request-scoped objects, and lifecycles.
- Point out what a container does **not** decide on its own: business boundaries, interfaces, thread safety, scope correctness, and transactions.
- Run a plain Java example simulating a minimal container to clearly see how the container invokes constructors and reuses objects.
- Identify missing bindings, ambiguous bindings, circular dependencies, and misuse of a container as a service locator.

## 1. From Manual DI to a DI Container

Suppose a checkout feature needs a repository and a notification sender:

~~~java
interface OrderRepository {
    void save(Order order);
}

interface NotificationSender {
    void notifyOrder(Order order);
}

final class CheckoutService {
    private final OrderRepository orders;
    private final NotificationSender notifications;

    CheckoutService(
            OrderRepository orders,
            NotificationSender notifications) {
        this.orders = java.util.Objects.requireNonNull(orders);
        this.notifications = java.util.Objects.requireNonNull(notifications);
    }

    void checkout(Order order) {
        orders.save(order);
        notifications.notifyOrder(order);
    }
}
~~~

`CheckoutService` itself only describes the **contracts it needs**; it does not care whether the repository uses JDBC or in-memory data, or whether notifications are sent by email or printed to the console.

With manual DI, the startup code performs:

~~~java
OrderRepository orders = new InMemoryOrderRepository();
NotificationSender sender = new ConsoleNotificationSender();
CheckoutService checkout = new CheckoutService(orders, sender);
~~~

In a DI container, instead of writing the entire object-creation chain at every entry point, we **declare or register** equivalent rules:

~~~text
OrderRepository       -> InMemoryOrderRepository
NotificationSender    -> ConsoleNotificationSender
CheckoutService       -> constructor(OrderRepository, NotificationSender)
~~~

When the application's startup component requests `CheckoutService`, the container can:

1. Determine which class/factory creates `CheckoutService`.
2. Read or already know the dependencies that the constructor needs.
3. Look up the bindings corresponding to `OrderRepository` and `NotificationSender`.
4. Create or retrieve the dependencies according to the configured scope.
5. Pass them into the constructor and return the complete `CheckoutService` instance.
6. Manage necessary lifecycle operations according to the container's capabilities.

**The container does not change the business meaning of `checkout()`.** It is responsible for *how to obtain a valid checkout object*, while the service is responsible for *what the checkout operation does*.

### Visualizing the Handoff Point

~~~mermaid
flowchart TD
    Boot["Bootstrap / composition root"] --> Config["Register bindings, scopes, configuration"]
    Config --> Container["DI container"]
    Boot -->|"Request CheckoutService"| Container
    Container -->|"Create/get by binding"| Repo["OrderRepository adapter"]
    Container -->|"Create/get by binding"| Sender["NotificationSender adapter"]
    Repo -->|"constructor argument"| Service["CheckoutService"]
    Sender -->|"constructor argument"| Service
    Container -->|"Return wired instance"| Service
    Service -->|"Process request"| Behavior["Checkout logic"]
~~~

In the diagram, the arrows constructing dependencies show the container's role; the business call happens after the service is provided. The exact initialization order may vary depending on the container, factories, and eager/lazy mechanisms.

## 2. Common Terminology

| Term | Meaning | Example |
| --- | --- | --- |
| **Registration / binding** | A rule linking a contract or registration key to how an object is provided | `OrderRepository -> JdbcOrderRepository` |
| **Resolution** | The process where the container finds and provides an object according to a binding | Resolve `CheckoutService` |
| **Object graph** | The instances and the dependency relationships between them | Checkout → repository → data source |
| **Factory / provider** | A function or object that creates/retrieves a dependency when requested | `() -> new Repository(client)` |
| **Scope** | The reuse boundary of an instance | One instance application-wide or one instance per request |
| **Lifecycle** | The process of creation, preparation, use, and disposal | Initialize client, use, close when application stops |
| **Composition root** | The boundary where the application decides how to wire and begin using the graph | Main, bootstrap, application configuration |
| **Container-managed object** | An instance created/provided by the container and usually managed according to its rules | A bean/service registered in the container |

Specific names and APIs may differ: one framework uses `bean`, another uses `component` or `service`. The general idea remains that the container has **dependency-provisioning rules** and uses them to assemble the graph.

## 3. What Tasks Does a Container Typically Automate?

Not every container has every feature below, but these are the important functional groups to understand.

| Task | Manual DI | How a Container Typically Helps |
| --- | --- | --- |
| **Choosing an implementation** | Manually `new JdbcOrderRepository(...)` in bootstrap | Binding interface → implementation or factory |
| **Creating objects and passing dependencies** | Calling each constructor in order | Resolving dependency relationships, invoking constructors/factories |
| **Reusing instances** | Holding references and passing them around manually | Caching by singleton, request scope, or other scopes |
| **Creating new instances on demand** | Writing a factory/Supplier and passing it in | Transient bindings, container-provided providers/factories |
| **Reading configuration for adapters** | Bootstrap converts config values into parameters manually | Some containers/frameworks support injected configuration |
| **Initializing/releasing resources** | Managing `AutoCloseable` and closing order manually | Can manage lifecycle callbacks/disposal within scope |
| **Detecting wiring errors** | Usually caught at compile time, constructor calls, or startup | Can report missing bindings, dependency cycles, ambiguous bindings |
| **Integrating entry points** | Each main/handler manually obtains services from bootstrap | Framework can supply wired services to handlers/controllers |

Saying "the container automates it" **does not mean everything runs without decisions**. The developer still has to specify **contracts**, **implementations**, **scopes**, **configuration**, **startup entry points**, and **resource ownership rules**. A framework may infer part of this information via annotations, reflection, conventions, or build-time generated code, but it cannot infer the entire business intent.

### Tasks the Container Does Not Do for You

- Choosing proper boundaries between `CheckoutService`, `PaymentGateway`, and `OrderRepository`.
- Writing proper contracts for errors, retries, idempotency, and consistency.
- Making an adapter thread-safe just because it is configured as a singleton.
- Ensuring atomic transactions across payment API calls, DB saves, and sending emails.
- Fixing a circular dependency that stems from poorly designed bidirectional responsibilities.
- Making business unit tests accurate when a fake does not uphold the contract.
- Deciding whether a request corresponds to a single unit of work.

Those responsibilities belong to **architectural design, contracts, and operational requirements**. A container mainly turns already-made decisions into a consistent process for creating and providing objects.

## 4. Workflow Cycle: Register, Resolve, Use, Close

An application can be envisioned across these stages:

~~~mermaid
flowchart TD
    A["1. Bootstrap"] --> B["2. Register bindings and scopes"]
    B --> C["3. Validate configuration / graph when supported"]
    C --> D["4. Resolve entry service"]
    D --> E["5. Retrieve or create dependencies"]
    E --> F["6. Constructor injection"]
    F --> G["7. Execute business logic"]
    G --> H["8. End scope / application"]
    H --> I["9. Release managed resources"]
~~~

A few points to distinguish:

**Registration does not necessarily mean immediate object creation.** One container may store the factory first and invoke it only on the first resolution; another creates certain singletons eagerly at startup. That depends on eager/lazy modes and configuration.

**Resolution does not necessarily create a new instance.** The same request may return an already-created singleton, an object belonging to the current request, or a brand-new instance, depending on the scope.

**Validation does not mean running all business logic.** A container can catch missing bindings or dependency cycles during initialization, but usually does not know whether SQL statements, external API health, or checkout rules are valid. Some errors still surface only when the corresponding execution path is invoked.

**Closing the container does not mean closing every object ever returned.** Disposal policies vary by framework, scope, and ownership. Objects created outside the container, caller-owned objects, or objects in separate scopes may require different closing procedures. You must read the lifecycle contract of the specific container.

## 5. Starting in Plain Java: An Explicit Composition Root

Here is a simple version without a container; classes receive dependencies through constructors. It serves as a baseline to see the operations a container will perform for us.

~~~java
// Interfaces and adapters reside in the application.
OrderRepository orders = new InMemoryOrderRepository();
NotificationSender notifications = new ConsoleNotificationSender();

CheckoutService checkout =
        new CheckoutService(orders, notifications);

checkout.checkout(new Order("ORD-01", 125_000));
~~~

Even when switching to a container, **the constructor signature of `CheckoutService` can remain unchanged**. What changes is where wiring is described and executed, not the checkout algorithm.

Using interfaces here aligns with the **Dependency Inversion Principle (DIP)**: business logic depends on abstractions; concrete adapters implement those abstractions. **DI** is the technique of supplying dependencies from outside; **IoC** describes moving control of creation and wiring out of the service. A **DI container** is simply a tool that automates this provisioning.

## 6. Java 17 Practice: Simulating a Minimal Container

To see exactly what a container must do, we will write an educational **MiniContainer** with only three features:

1. Registering a factory keyed by a Java type (`Class<T>`).
2. Resolving dependencies through registered factories.
3. Reusing singletons or creating a new instance on each resolution, while detecting direct cycles during resolution.

It is **not** a production container: it lacks request scopes, shutdown management, concurrency safety, annotation scanning, qualifiers, configuration, comprehensive graph validation, or complex initialization failure handling. Writing this small class is meant to **illustrate the mechanism**, not to propose building a custom DI framework for production.

Save the entire snippet below into `Main.java`. The example runs on Java 17+ with no external libraries.

~~~java
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.function.Supplier;

record Order(String id, long amountCents) {
    Order {
        if (id == null || id.isBlank() || amountCents <= 0) {
            throw new IllegalArgumentException("Invalid order");
        }
    }
}

interface OrderRepository {
    void save(Order order);
    int count();
}

interface NotificationSender {
    void notifyOrder(Order order);
}

final class InMemoryOrderRepository implements OrderRepository {
    private final Map<String, Order> orders = new HashMap<>();

    @Override
    public void save(Order order) {
        if (orders.putIfAbsent(order.id(), order) != null) {
            throw new IllegalArgumentException("Duplicate order");
        }
    }

    @Override
    public int count() {
        return orders.size();
    }
}

final class ConsoleNotificationSender implements NotificationSender {
    @Override
    public void notifyOrder(Order order) {
        System.out.println("Confirmed: " + order.id());
    }
}

final class CheckoutService {
    private final OrderRepository orders;
    private final NotificationSender notifications;

    CheckoutService(
            OrderRepository orders,
            NotificationSender notifications) {
        this.orders = Objects.requireNonNull(orders, "orders");
        this.notifications =
                Objects.requireNonNull(notifications, "notifications");
    }

    void checkout(Order order) {
        Objects.requireNonNull(order, "order");
        orders.save(order);
        notifications.notifyOrder(order);
    }
}

// Minimal container to observe registration and resolution.
final class MiniContainer {
    private final Map<Class<?>, Supplier<?>> registrations =
            new HashMap<>();
    private final Set<Class<?>> singletonKeys = new HashSet<>();
    private final Map<Class<?>, Object> singletons = new HashMap<>();
    private final Set<Class<?>> resolving = new HashSet<>();

    <T> void singleton(Class<T> type, Supplier<? extends T> factory) {
        register(type, factory);
        singletonKeys.add(type);
    }

    <T> void transientType(Class<T> type, Supplier<? extends T> factory) {
        register(type, factory);
    }

    private <T> void register(
            Class<T> type, Supplier<? extends T> factory) {
        Objects.requireNonNull(type, "type");
        Objects.requireNonNull(factory, "factory");
        if (registrations.putIfAbsent(type, factory) != null) {
            throw new IllegalStateException(
                    "Already registered: " + type.getName());
        }
    }

    <T> T resolve(Class<T> type) {
        Objects.requireNonNull(type, "type");

        Object existing = singletons.get(type);
        if (existing != null) {
            return type.cast(existing);
        }

        Supplier<?> factory = registrations.get(type);
        if (factory == null) {
            throw new IllegalStateException(
                    "Missing binding: " + type.getName());
        }

        if (!resolving.add(type)) {
            throw new IllegalStateException(
                    "Circular resolution: " + type.getName());
        }
        try {
            Object created = Objects.requireNonNull(
                    factory.get(), "Factory returned null");
            T result = type.cast(created);

            if (singletonKeys.contains(type)) {
                singletons.put(type, result);
            }
            return result;
        } finally {
            resolving.remove(type);
        }
    }
}

public class Main {
    public static void main(String[] args) {
        MiniContainer container = new MiniContainer();

        // Only the bootstrap area knows the concrete implementations.
        container.singleton(
                OrderRepository.class,
                InMemoryOrderRepository::new);
        container.singleton(
                NotificationSender.class,
                ConsoleNotificationSender::new);

        // Factory expresses constructor injection.
        container.transientType(
                CheckoutService.class,
                () -> new CheckoutService(
                        container.resolve(OrderRepository.class),
                        container.resolve(NotificationSender.class)));

        CheckoutService first =
                container.resolve(CheckoutService.class);
        CheckoutService second =
                container.resolve(CheckoutService.class);

        System.out.println("Different services: " + (first != second));
        System.out.println(
                "Shared repository: "
                + (container.resolve(OrderRepository.class)
                   == container.resolve(OrderRepository.class)));

        first.checkout(new Order("ORD-01", 125_000));
        System.out.println(
                "Saved orders: "
                + container.resolve(OrderRepository.class).count());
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
Different services: true
Shared repository: true
Confirmed: ORD-01
Saved orders: 1
~~~

### Why Does the Code Produce That Output?

- `container.singleton(OrderRepository.class, ...)` **registers** how to create the repository and how to reuse it. The first resolution creates the object; subsequent resolutions return the exact retained instance.
- `container.transientType(CheckoutService.class, ...)` instructs the container to **invoke the factory on every resolution**; therefore the two `CheckoutService` objects are distinct instances.
- The factory for `CheckoutService` asks the container to resolve its dependencies. This is a **factory-assembled graph** mechanism, declared at bootstrap.
- When `first.checkout(...)` runs, it invokes collaborators through interfaces. It **does not know `MiniContainer` exists**, so it can still be tested independently via its constructor.
- The `HashMap`/`HashSet` pair and `resolve` operation in the example are **not safe for concurrent access**. If multiple threads resolve simultaneously, it may create the wrong number of instances or fail; a real container must enforce an appropriate concurrency policy.

### Why Can't MiniContainer Be Considered a Production Container?

The goal of `MiniContainer` is solely to show the basic logic of a registry, simple scopes, and resolution. A real container may have to handle qualifiers for multiple implementations of the same interface, complex dependency cycles, constructor/factory discovery, mid-creation failures, nested scopes, lifecycle callbacks, resource disposal, and validation.

This example also does not scan annotations automatically. Even though `CheckoutService` has a clear constructor, the factory is still **registered manually**. Frameworks that provide component scanning or constructor inspection can reduce boilerplate, but each framework has its own rules and still requires configuration when multiple choices exist.

## 7. What Happens When There Are Multiple Implementations?

Suppose both `EmailNotificationSender` and `SmsNotificationSender` implement `NotificationSender`:

~~~java
interface NotificationSender {
    void notifyOrder(Order order);
}
~~~

A container cannot deduce whether the user wants email, SMS, or both without an explicit selection rule. One of the following approaches can be chosen, depending on the framework:

- Declare a default implementation.
- Use a **qualifier / named binding** to distinguish registrations.
- Register a collection and let the consumer receive multiple implementations if that is the required contract.
- Use a factory or policy that selects an adapter based on configuration at bootstrap.

**Missing or ambiguous bindings are graph configuration issues, not errors that a business service should fix itself.** `CheckoutService` should not ask the container what implementations exist and then decide between email/SMS on its own. That decision belongs to the wiring policy, or to a specific business contract if it genuinely varies per request.

A container may allow multiple bindings; how one is selected when resolving a specific interface varies by product. Do not assume that "the last registered class wins" is a universal rule.

## 8. Scope: Within What Boundary Does the Container Provide the Same Instance?

When learning containers, a common misconception is "injecting via a container makes the service a singleton." In reality, **scope is a decision separate from using DI**.

| Scope | Meaning | Suitable Examples | What to Check |
| --- | --- | --- | --- |
| **Singleton / application** | One instance reused within the application container | Immutable configuration, safe shared clients | Mutable state and thread safety |
| **Transient / prototype** | Creates a new instance per container rules each time requested | Objects with no required shared state | Creation cost and ownership when returned |
| **Request-scoped** | Same instance within one request; different across requests | Request context, per-request data | Not injecting it improperly into longer-lived objects |
| **Job / unit-of-work scope** | Same instance within a single job | Transaction context or processing session | Start/end boundaries and commit/rollback |
| **Custom scope** | Reuse domain defined by application/framework | Per-tenant session or workflow | Closing policy, concurrency, and isolation |

Some frameworks use different names or provide additional specialized scopes. In particular, **different frameworks may define singleton per container/context**, which does not mean there is only one object across the entire JVM.

### Be Careful When a Singleton Receives a Short-Lived Dependency

Suppose `ReportScheduler` is a singleton, but its constructor accepts a per-job `WorkContext`. If the container provides one job object and the singleton holds onto it forever, later jobs may read stale state.

There are several design options:

1. Pass job data as method parameters if it is merely per-run information.
2. Inject a **factory/provider** with an explicit contract to create/get a `WorkContext` when a job starts.
3. At the composition root or orchestrator, create a work scope and pass the same context to steps belonging to the **same job**.

A provider does not create new instances by default: `Provider.get()` may return the same instance in the current scope or a new instance depending on the binding. Therefore, when using a container, verify the **binding's scope**, **the provider's path**, and **resource ownership**.

## 9. Lifecycle and Resource Ownership

In addition to creating objects, some containers manage preparation and destruction callbacks. For example, a gateway might own an HTTP client, connection pool, or thread pool. If the object is created and managed by the container, the framework can help release it when the scope ends.

However, do not infer that "every object implementing `AutoCloseable` will always be closed by the container at the right time." Rules depend on the container and how factories are registered; in particular, caller-created objects or objects in custom scopes may need their own owner.

In manual DI, ownership is usually explicit:

~~~java
// Illustration: a dependency that is a resource owned by bootstrap.
try (ExternalClient client = new ExternalClient(/* config */)) {
    OrderRepository repo = new RemoteOrderRepository(client);
    CheckoutService service = new CheckoutService(repo, sender);
    service.checkout(order);
}
~~~

The snippet above is illustrative code; the technical classes are not declared here. When using a container, you need an **equivalent guarantee**: the client is created/provided under the right scope and closed by the right owner when no longer in use.

In particular, a service that is only **injected with a shared client to use** should not call `client.close()` after every request. Closing it that way can cause other services using the same client to fail.

### What If Bootstrap Fails Mid-Way?

Suppose the container creates pool A successfully, then fails to create gateway B due to missing configuration. A framework may help release already-initialized resources according to its defined lifecycle; do not assume every case rolls back cleanly on its own. For special resources or custom factories, read the exception-handling and shutdown rules and write appropriate integration tests.

## 10. Early Detection of Configuration and Graph Errors

One potential advantage of a container is centralizing wiring rules in one place to detect errors earlier, depending on the framework's capabilities and startup mode.

| Error | Symptom | Check to Perform |
| --- | --- | --- |
| **Missing binding** | Cannot create `CheckoutService` because `OrderRepository` is missing | Instantiate/resolve entry services in a startup test |
| **Ambiguous binding** | Multiple implementations exist, unclear which to pick | Choose a qualifier or explicit configuration |
| **Constructor cycle** | A needs B, B needs A | Re-examine responsibility boundaries and dependency direction |
| **Incompatible scope** | Singleton holds request context, data leaks between requests | Check lifetimes of dependencies and consumers |
| **Factory returns null / wrong type** | Resolution fails at runtime | Define factory contracts and validate where appropriate |
| **Invalid configuration** | Gateway cannot be created due to missing endpoint/secret | Validate configuration at bootstrap instead of waiting for a rare request |
| **Improper resource management** | Client/pool leaks or closes too early | Define owner, scope, and shutdown behavior |

**Not every container detects all errors at startup.** For instance, lazy bindings may only be resolved when used; providers may defer fetching dependencies to runtime; connection errors to external systems may appear after the container has started successfully.

If you need to guarantee that a critical feature can actually be wired, add a **startup smoke test** or integration test that resolves the required entry services under the appropriate test environment.

## 11. Why Shouldn't You Call the Container Directly Inside a Business Service?

An application might give a business class a reference to the container and have it call `resolve` itself:

~~~java
// Illustration of a design pattern to avoid inside a service.
final class CheckoutService {
    private final Container container;

    CheckoutService(Container container) {
        this.container = container;
    }

    void checkout(Order order) {
        OrderRepository repository =
                container.resolve(OrderRepository.class);
        repository.save(order);
    }
}
~~~

That turns the container into a **service locator** where business logic actively looks up dependencies. The problems are:

- The constructor does not reveal that `CheckoutService` actually needs `OrderRepository`.
- Tests have to prepare a container or mock the resolution mechanism instead of passing a fake repository straight into the constructor.
- Business logic becomes coupled to the container API.
- Missing-binding errors may be deferred until the exact moment the method is called.

A clearer approach:

~~~java
final class CheckoutService {
    private final OrderRepository repository;

    CheckoutService(OrderRepository repository) {
        this.repository = java.util.Objects.requireNonNull(repository);
    }

    void checkout(Order order) {
        repository.save(order);
    }
}
~~~

The container only appears at the startup or configuration boundary to invoke this constructor. **Using a DI container does not require services to know the container exists.** This design keeps unit tests in plain Java, even when production uses a large framework.

## 12. Connecting to Frameworks: What Is Declared Instead of `new`?

Containers have different registration mechanisms. Some frameworks use configuration code, some use annotation/scanning, and some generate code at build time. The example below illustrates the *idea* of configuration in Spring; it **requires Spring dependencies and appropriate imports**, and is not a standalone compilable plain Java program:

~~~java
@Configuration
class ApplicationWiring {
    @Bean
    OrderRepository orderRepository() {
        return new InMemoryOrderRepository();
    }

    @Bean
    NotificationSender notificationSender() {
        return new ConsoleNotificationSender();
    }

    @Bean
    CheckoutService checkoutService(
            OrderRepository repository,
            NotificationSender sender) {
        return new CheckoutService(repository, sender);
    }
}
~~~

Configuration methods provide ways to create objects, while the framework orchestrates and manages them according to container rules. For example, Spring with `@Bean` typically uses singleton scope by default within an application context, though another scope can be configured when needed. Other containers have different defaults.

From `CheckoutService`'s perspective, no changes are forced: the class still accepts interfaces through its constructor. We only change the **wiring mechanism** at bootstrap.

This also explains why a DI container is not synonymous with annotations. **Annotations are one way to provide metadata**, not the essence of DI. Whether using Java configuration, XML, module registration, or code generation, the focus remains **registering and providing the right dependencies with the right scope and lifecycle**.

## 13. Testing: Unit Tests Need No Container, Wiring Tests Might

There are two levels of testing answering two separate kinds of questions:

**Unit testing `CheckoutService`:** When the repository and notifier behave according to their contracts, does the service call them properly? We pass fakes into the constructor rather than booting a container.

**Wiring/boot testing:** Is the container configured with enough bindings and scopes to construct production services? This level may require booting the container with an appropriate test configuration.

A plain Java example reusing `Main.java` from section 6—place the following in `CheckoutServiceTest.java` in the same directory:

~~~java
import java.util.ArrayList;
import java.util.List;

public class CheckoutServiceTest {
    public static void main(String[] args) {
        List<String> calls = new ArrayList<>();

        OrderRepository orders = new OrderRepository() {
            private int count;

            @Override
            public void save(Order order) {
                calls.add("save:" + order.id());
                count++;
            }

            @Override
            public int count() {
                return count;
            }
        };

        NotificationSender sender =
                order -> calls.add("notify:" + order.id());

        CheckoutService service =
                new CheckoutService(orders, sender);
        service.checkout(new Order("TEST-1", 10_000));

        if (!calls.equals(
                List.of("save:TEST-1", "notify:TEST-1"))) {
            throw new AssertionError("Unexpected calls: " + calls);
        }
        if (orders.count() != 1) {
            throw new AssertionError("Order must be saved once");
        }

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

This test **does not test the container**, because it is testing the service's own responsibilities. Add a separate test for the registry/configuration if you need to verify bootstrap:

~~~java
// Illustrative code checking wiring via the container from section 6.
MiniContainer container = new MiniContainer();
container.singleton(OrderRepository.class, InMemoryOrderRepository::new);
container.singleton(NotificationSender.class, ConsoleNotificationSender::new);
container.transientType(CheckoutService.class, () ->
        new CheckoutService(
                container.resolve(OrderRepository.class),
                container.resolve(NotificationSender.class)));

if (container.resolve(CheckoutService.class) == null) {
    throw new AssertionError("Wiring failed");
}
~~~

Verifying that bootstrap succeeds only checks part of the configuration. It does not replace unit tests for business rules, contract tests for adapters, or network/database integration tests.

## 14. When Should You Consider a DI Container?

**Manual DI is sufficient** when an application has a small graph, a readable composition root, scopes and ownership can be expressed clearly, and implementation changes do not require editing many wiring sites.

**A DI container can provide benefits** when:

- The application has many subgraphs, entry points, and configuration environments.
- The same adapter selection and creation rules are being repeated.
- Request/job/session scopes or lifecycle callbacks need uniform management.
- Resolving and validating bindings has become repetitive work.
- An existing framework already provides a container and the team has experience using it within its proper boundaries.

Trade-offs to consider include the **cost of learning framework rules**, hidden configuration, errors that may occur at runtime, startup time, and graph comprehensibility as the number of bindings grows. Reflection, code generation, and scanning choices also carry their own implementation characteristics.

There is no fixed threshold like "after N classes you must use a container." Measure the **actual difficulty of wiring, swapping, and testing**, rather than choosing a tool by class count alone.

## 15. Process for Transitioning from Manual DI to a Container

1. **Keep required dependencies in constructors.** Ensure services do not instantiate adapters themselves or pull from a global registry.
2. **Define interfaces and contract behaviors.** Do not let a container become a workaround hiding a poorly designed abstraction.
3. **Draw the graph and mark scopes.** Identify shared, per-request, and per-job objects as well as resources needing disposal.
4. **Centralize configuration at the composition root.** Choose implementations and environment policies at bootstrap.
5. **Migrate wiring group by group into registrations/bindings.** Start with lower-risk areas and preserve service APIs where possible.
6. **Check for missing/ambiguous bindings and cycles.** Resolve critical entry services in a test environment.
7. **Verify lifecycles.** Confirm who creates/closes clients, sessions, and schedulers, and how scopes end.
8. **Keep unit tests in plain Java.** Test services with fakes; use the container only in tests that genuinely need to verify wiring or integration.
9. **Read the specific framework's rules.** Scope defaults, proxies, eager/lazy behavior, injection order, and disposal are not identical across containers.

### Self-Check

**Scenario A:** `CheckoutService` takes `OrderRepository` via its constructor. Does switching from `new CheckoutService(repo)` to registering a binding and letting a container construct the service change the checkout algorithm?

**No.** That is mainly a change in the creation/wiring mechanism. The service still uses the same contract and preserves business rules.

**Scenario B:** Two beans both implement `PaymentGateway`, with no qualifier or selection policy. Will the container automatically know which one is the production gateway?

**You cannot rely on that.** You must explicitly configure the selection or disambiguation mechanism according to the specific container's API.

**Scenario C:** A singleton object holds the mutable `RequestContext` of the first request. Can we assume the container guarantees safety because it manages scopes?

**No.** This can be a scope mismatch and cause data leakage across requests. You need to redesign how the context is provided and verify concurrency safety.

**Scenario D:** A service calls `container.resolve(OrderRepository.class)` right inside `checkout()`. Is DI being applied in the most explicit way?

**Not yet.** That is the service locator pattern, which hides dependencies. Direct constructor injection into the service makes the contract clear and easier to test.

**Scenario E:** The container starts up successfully, yet a real checkout still encounters a database timeout error. Is that a contradiction?

**No.** A container can only guarantee what falls within its validation and lifecycle scope. External system availability, retry rules, and transactional consistency require separate design and testing.

## Takeaways

**A DI container automates registering, finding, creating, wiring, and often managing the scope/lifecycle of dependencies in an object graph.** A container keeps the composition root concise and consistent as an application grows in complexity; it does not replace decisions about business boundaries, contracts, object identity, transactions, or concurrency. Once **constructor injection** and **DIP** are clear in plain Java, moving to a DI container is mainly a change in how wiring is organized, while business code can remain independent and directly testable.

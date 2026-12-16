# Using a Service Locator to Hide Mandatory Dependencies

## Objectives

A class can fulfill its responsibilities only when it receives the collaborators it needs. For example, an order placement use case needs a repository to save the order and a payment gateway to confirm the transaction. When these dependencies are declared in the constructor, readers immediately see what the class requires to operate.

A Service Locator obscures that information. Instead of receiving dependencies explicitly, the class accesses a shared registry or container and looks up services on demand. Its constructor may appear parameterless, yet methods inside still require a database, clock, payment gateway, or another service to complete their work.

This approach hides mandatory dependencies, making object instantiation, testing, swapping implementations, and understanding lifecycles harder. It also couples code to a global lookup mechanism or framework container. A class looks self-contained from its signature while actually depending on an environment being configured beforehand.

In loosely coupled design, dependencies should be expressed through explicit contracts and supplied at object construction boundaries. This lesson helps you recognize service locators, distinguish them from dependency injection, choose appropriate ways to pass dependencies, and safely migrate existing code.

After this lesson, you will be able to:

- Explain what a service locator is and how it hides mandatory dependencies.
- Identify container access, static registries, or global context lookups inside application logic.
- Distinguish dependency injection from a service locator.
- Understand impacts on testability, lifecycle, concurrency, and implementation substitution.
- Use constructor injection for mandatory dependencies and typed factories/providers for intentional on-demand creation.
- Keep bean lookups confined to the composition root or appropriate adapters.
- Incrementally migrate code using service locators toward explicit dependencies.
- Evaluate exceptions where a dynamic registry may be a reasonable choice.

## 1. What Is a Service Locator?

A Service Locator is a central object or mechanism providing the ability to look up implementations by name, type, or key. Consumers ask the locator to return dependencies at runtime.

Simple example:

~~~java
public final class ServiceLocator {
    private static final Map<Class<?>, Object> services = new HashMap<>();

    public static <T> T get(Class<T> type) {
        return type.cast(services.get(type));
    }
}
~~~

A class using the locator:

~~~java
public final class PlaceOrderService {
    public OrderResult execute(PlaceOrderCommand command) {
        OrderRepository orders =
            ServiceLocator.get(OrderRepository.class);

        PaymentPort payments =
            ServiceLocator.get(PaymentPort.class);

        // Execute the use case
        return null;
    }
}
~~~

Looking at the constructor, you cannot tell that `PlaceOrderService` requires `OrderRepository` and `PaymentPort`. Those dependencies only become visible when reading deep into the implementation or executing that specific branch.

A common variation is injecting Spring's `ApplicationContext` and calling `getBean`:

~~~java
@Component
final class PlaceOrderService {
    private final ApplicationContext context;

    PlaceOrderService(ApplicationContext context) {
        this.context = context;
    }

    OrderResult execute(PlaceOrderCommand command) {
        OrderRepository orders =
            context.getBean(OrderRepository.class);
        // ...
        return null;
    }
}
~~~

This class has one dependency injected by Spring, yet that dependency is the container itself. It still resolves its real collaborators internally. Therefore, this remains a Service Locator at the application layer.

## 2. Why Does a Service Locator Hide Mandatory Dependencies?

A dependency is mandatory if the class cannot complete its primary responsibility without it. For instance, an order placement use case cannot save orders without a repository and cannot authorize payment if the process requires payment.

With constructor injection, that requirement appears right in the signature:

~~~java
public final class PlaceOrderService {
    private final OrderRepository orders;
    private final PaymentPort payments;

    public PlaceOrderService(
        OrderRepository orders,
        PaymentPort payments
    ) {
        this.orders = Objects.requireNonNull(orders);
        this.payments = Objects.requireNonNull(payments);
    }
}
~~~

Whoever constructs the object must provide both dependencies. If one is missing, failure happens immediately at the composition root or during instantiation.

With a service locator, the constructor conceals requirements:

~~~java
public final class PlaceOrderService {
    public PlaceOrderService() {}

    public OrderResult execute(PlaceOrderCommand command) {
        PaymentPort payments =
            GlobalServices.get(PaymentPort.class);
        // ...
        return null;
    }
}
~~~

The object can be instantiated even when the environment has not registered `PaymentPort`. Failure occurs only when `execute` reaches the lookup line, widening the gap between root cause and failure detection.

Three kinds of dependencies should be distinguished:

- **Mandatory:** always required for the class to do its job. Typically received via constructor.
- **Truly optional:** the feature still works properly when absent. Express explicitly via `Optional`, strategy, or configuration.
- **Created on demand:** an object needed only when a specific business branch runs. Use a typed factory or provider.

Do not use a locator to disguise mandatory dependencies as optional. If missing a service prevents the use case from functioning, express that requirement at construction time.

## 3. How Does a Service Locator Differ from Dependency Injection?

Both approaches can use a container or registry, but responsibility for finding dependencies sits in different places.

| Criterion | Dependency Injection | Service Locator |
|---|---|---|
| Who locates implementations? | Composition root / container | Consumer |
| Where do dependencies appear? | Constructor, field, or method parameters | Inside method bodies via lookup calls |
| Are requirements visible from the class API? | Usually yes with constructor injection | Usually no |
| When are missing dependencies detected? | At object creation or wiring | When code executes the lookup or use |
| Unit testing | Pass fakes directly | Must configure registry/global state or mock the locator |
| Swapping implementations | Composition root updates bindings | May require updating keys, registry, or consumer |
| Framework coupling | Can be confined to composition root | Easily leaks into application/domain |

Dependency injection does not require a framework. Plain Java factories can construct objects and pass dependencies into constructors. Spring, Guice, and other containers merely automate wiring.

Manual wiring example:

~~~java
OrderRepository orders = new JpaOrderRepository(entityManager);
PaymentPort payments = new HttpPaymentAdapter(httpClient);

PlaceOrderService placeOrder =
    new PlaceOrderService(orders, payments);
~~~

`PlaceOrderService` does not know who constructs the implementations; it knows only the contracts it needs.

With a service locator, the consumer also knows how to look up dependencies:

~~~java
PlaceOrderService placeOrder = new PlaceOrderService();
ServiceRegistry.register(OrderRepository.class, orders);
ServiceRegistry.register(PaymentPort.class, payments);
~~~

The consumer relies on the registry and registration timing—an additional form of coupling.

## 4. Hidden Dependencies Increase Temporal Coupling

Temporal coupling occurs when an operation succeeds only if another operation happened beforehand.

A service locator often requires:

1. Initializing the registry.
2. Registering implementations.
3. Configuring keys.
4. Constructing consumers.
5. Invoking consumers only after all registrations complete.

If the order is wrong, objects can be created successfully yet fail at runtime.

~~~mermaid
flowchart TD
    A[Initialize registry] --> B[Register repositories and gateways]
    B --> C[Create application service]
    C --> D[Invoke use case]
    B -. missing or late registration .-> E[Lookup failure at runtime]
    C -. consumer can exist before registry is ready .-> E
~~~

Constructor injection reduces this ordering dependency. To build a valid instance, the caller must supply all required dependencies upfront. You cannot construct the object missing mandatory collaborators and hope the registry gets populated later.

Temporal coupling can still occur in DI systems if lifecycle scopes are misconfigured, but it stays concentrated in the composition root and typically surfaces at context startup.

## 5. Impact on Testing

A service locator forces tests to depend on shared global state. Tests must register dependencies before running code and clean up the registry afterward.

~~~java
@Test
void placesOrder() {
    GlobalServices.clear();
    GlobalServices.register(
        OrderRepository.class,
        new InMemoryOrderRepository()
    );
    GlobalServices.register(
        PaymentPort.class,
        StubPaymentPort.authorized()
    );

    PlaceOrderService service = new PlaceOrderService();

    service.execute(sampleCommand());
}
~~~

Risks include:

- Tests may forget to register a service and fail only when hitting a specific branch.
- Static registries make tests order-dependent.
- Parallel tests can overwrite each other's bindings.
- One test can leave dirty state affecting subsequent tests.
- Replacing a dependency requires knowing keys and registration mechanics.
- Unit tests end up booting containers or large environment setups accidentally.

With constructor injection, tests simply pass fakes:

~~~java
@Test
void placesOrderWhenPaymentIsAuthorized() {
    InMemoryOrderRepository orders = new InMemoryOrderRepository();
    StubPaymentPort payments = StubPaymentPort.authorized();

    PlaceOrderService service =
        new PlaceOrderService(orders, payments);

    OrderResult result = service.execute(sampleCommand());

    assertTrue(result.accepted());
    assertEquals(1, orders.savedCount());
}
~~~

The test makes clear which collaborators are used. Each test owns isolated state and can run in parallel if fakes are independent.

## 6. Impact on Lifecycle and Resource Management

Containers typically manage bean lifecycles: instantiation, injection, initialization, closing, and resource cleanup. When an application service queries the container directly, it may accidentally retain references to objects with incompatible scopes or lifecycles.

Examples:

- Storing a request-scoped object inside a singleton service.
- Holding connections or sessions longer than permitted.
- Looking up prototype beans without managing resource closure.
- Sharing a single mutable instance across concurrent requests.
- Resolving beans inside background tasks after the application context has begun shutting down.

Dependency injection makes scopes and lifecycles visible during wiring. When a per-request or per-task dependency is needed, use an explicit abstraction such as a scoped provider/factory or pass the operation context as a method parameter.

Do not retain a dependency simply because a locator can return it. Clarify who owns the lifecycle and who is responsible for closing resources.

## 7. Impact on Dependency Inversion and Module Boundaries

Service locators often force the application layer to depend on an infrastructure API to retrieve dependencies. If domain or use-case code calls Spring's `ApplicationContext`, the business module knows about the framework container.

The dependency direction can become:

~~~mermaid
flowchart TD
    D[Domain or application logic] --> C[Framework container API]
    C --> I[Infrastructure implementations]
~~~

Whereas the intended direction has the application define contracts and adapters supply implementations:

~~~mermaid
flowchart TD
    A[Application use case] --> P[Application-owned port]
    I[Infrastructure adapter] --> P
    R[Composition root] -. creates and wires .-> A
    R -. creates and wires .-> I
~~~

Dependency Inversion is not just swapping concrete classes for interfaces; it also requires high-level policies not to depend on infrastructure mechanisms. If a use case must call `ApplicationContext` to fetch an interface, it still depends on an infrastructure mechanism.

Keep the container in the composition root. Let the application receive ports via constructor without knowing which container created the implementations.

## 8. Alternative: Constructor Injection for Mandatory Dependencies

Constructor injection is the default choice whenever a class always needs collaborators to do its work.

~~~java
public final class RefundService {
    private final PaymentPort payments;
    private final RefundRepository refunds;
    private final Clock clock;

    public RefundService(
        PaymentPort payments,
        RefundRepository refunds,
        Clock clock
    ) {
        this.payments = Objects.requireNonNull(payments);
        this.refunds = Objects.requireNonNull(refunds);
        this.clock = Objects.requireNonNull(clock);
    }
}
~~~

Benefits:

- Dependencies are published right on the instantiation API.
- The object cannot be created missing mandatory dependencies.
- Fields can be `final` and immutable after construction.
- Unit tests can substitute implementations with fakes.
- The caller selects implementations at the composition root.
- Code reviews immediately reveal when a new dependency is added.

If a constructor accumulates too many parameters, do not turn to a service locator to hide the list. Examine whether the class has too many responsibilities, whether the use case should split, or whether related configuration values form a meaningful parameter object.

## 9. Alternative: Factories When Creating Objects from Runtime Data

Some dependencies can be selected only once request data, document types, or input formats are known. In such cases, an explicit factory fits better than a general-purpose locator.

For example, a report export system by format:

~~~java
public interface ReportExporter {
    ExportedReport export(ReportData data);
}

public interface ReportExporterFactory {
    ReportExporter forFormat(ReportFormat format);
}
~~~

The use case receives the factory via constructor:

~~~java
public final class ExportReportService {
    private final ReportExporterFactory exporters;

    public ExportReportService(ReportExporterFactory exporters) {
        this.exporters = exporters;
    }

    public ExportedReport execute(
        ReportFormat format,
        ReportData data
    ) {
        return exporters.forFormat(format).export(data);
    }
}
~~~

The factory clarifies that the use case needs the capability to select an exporter by `ReportFormat`. The factory implementation may use an internal map, keeping registry mechanics confined to the adapter or composition root.

The factory should define clear behavior for unsupported formats: return a typed error, a rejection outcome, or an agreed semantic fallback. Never return `null` or silently pick an arbitrary default.

## 10. Alternative: Provider or Lazy When Deferral Is Needed

Sometimes a valid dependency should only be created or acquired when a specific branch runs. Use a typed `Provider`, `Supplier`, or `Lazy` abstraction.

~~~java
public final class ArchiveService {
    private final Supplier<ArchiveWriter> writers;

    public ArchiveService(Supplier<ArchiveWriter> writers) {
        this.writers = writers;
    }

    public void archive(ArchiveCommand command) {
        ArchiveWriter writer = writers.get();
        writer.write(command);
    }
}
~~~

This remains an explicit dependency: the constructor declares that the class needs a source of `ArchiveWriter`. Unlike a generic locator, the caller cannot arbitrarily request any service by name or class.

Use providers only when deferral has a concrete reason, such as:

- Instantiation is expensive and the branch is rarely taken.
- A fresh instance is required per task.
- The dependency has request or transaction scope.
- Lifecycle is framework-managed yet requires controlled access.

Do not wrap every dependency in a `Supplier` just to avoid constructor parameters. If the object always needs the service, direct injection is simpler and clearer.

## 11. Alternative: Meaningful Parameter Objects

When a constructor accepts several cohesive configuration values, group them into a value object:

~~~java
public record RetryPolicy(
    int maxAttempts,
    Duration initialDelay,
    Duration maxDelay
) {
    public RetryPolicy {
        if (maxAttempts < 1) {
            throw new IllegalArgumentException("maxAttempts must be positive");
        }
    }
}
~~~

Then:

~~~java
public final class PaymentRetryService {
    private final PaymentPort payments;
    private final RetryPolicy policy;

    public PaymentRetryService(
        PaymentPort payments,
        RetryPolicy policy
    ) {
        this.payments = payments;
        this.policy = policy;
    }
}
~~~

A parameter object should group data sharing common meaning and rules. Do not build a giant `ServiceContext` or `ApplicationDependencies` containing dozens of services just to shorten constructors. That is merely a renamed service locator if consumers can pull any dependency out of a shared bag.

## 12. When Is a Service Locator Reasonable?

Not every lookup is wrong. Certain boundaries naturally involve dynamic selection:

- The composition root resolving beans to wire the application.
- A plugin host discovering plugins by metadata.
- Framework callbacks dispatching handlers by message type.
- A legacy integration adapter translating external keys into internal implementations.
- Systems supporting user-installed extensions through a controlled registry.

The deciding factors are scope and contract. If dynamic lookup is a core responsibility, place it behind a dedicated interface like `HandlerRegistry` or `PluginCatalog`. Never leak a general-purpose container into domain or application logic.

A valid registry should have:

- A well-defined set of keys or handler types.
- Explicit behavior for missing keys.
- Startup validation where possible.
- Clear ownership and lifecycle.
- Deterministic behavior when multiple implementations exist.
- Tests for registration, discovery, and dispatch.
- Boundaries preventing consumers from accessing arbitrary application beans.

In the composition root, querying the container to assemble objects is normal. The problem is letting business objects look up mandatory dependencies on every execution.

## 13. Do Not Confuse Optional Dependencies with Hidden Dependencies

If a dependency is genuinely optional, express optionality in the contract:

~~~java
public final class OrderNotificationService {
    private final Optional<NotificationPort> notifications;

    public OrderNotificationService(
        Optional<NotificationPort> notifications
    ) {
        this.notifications = notifications;
    }

    public void notifyPlaced(Order order) {
        notifications.ifPresent(port -> port.orderPlaced(order));
    }
}
~~~

This is valid only if the business allows placing an order without sending a notification. If notification is mandatory for the use case, using `Optional` hides misconfiguration and can silently drop notifications.

Another option is injecting a Null Object with deterministic behavior, but only when a no-op is acceptable semantics. Never use a Null Object to make the system appear functional while an essential dependency is missing.

Classify by business need:

- If missing the dependency prevents the operation from completing properly, it is mandatory.
- If missing it degrades an auxiliary feature while the primary outcome stays valid, it may be optional.
- If the dependency is chosen from runtime data, a factory or strategy may fit.
- If the dependency is not ready yet, treat that as an error or readiness condition—do not silently downgrade it to optional.

## 14. Migrating Existing Code Away from Service Locators

You do not need to rewrite the whole system at once. Refactor class by class:

1. **Find lookup sites:** search for `ApplicationContext.getBean`, static registries, global service maps, and locator helpers.
2. **List real dependencies:** identify which services each class looks up and in which branches.
3. **Classify dependencies:** mandatory, optional, or runtime factory.
4. **Define small contracts:** use application-owned ports without exposing container APIs.
5. **Add constructor parameters:** turn mandatory dependencies into `final` fields.
6. **Update the composition root:** register implementations and pass them to constructors.
7. **Add direct tests:** instantiate the class with fakes and verify behavior without global registries.
8. **Handle dynamic dependencies:** introduce specialized factories or providers where needed.
9. **Remove old lookups:** delete static registries and obsolete test setup.
10. **Verify scopes/lifecycles:** confirm singletons, request-scoped beans, and resources are managed properly.
11. **Add architecture rules:** prevent domain/application layers from importing container APIs if that matches project boundaries.

Before and after example:

~~~java
// Before: hidden dependencies
final class CancelOrderService {
    void cancel(OrderId id) {
        OrderRepository orders =
            GlobalLocator.get(OrderRepository.class);
        RefundPort refunds =
            GlobalLocator.get(RefundPort.class);

        Order order = orders.getRequired(id);
        refunds.refund(order.paymentId());
        order.cancel();
        orders.save(order);
    }
}
~~~

~~~java
// After: explicit dependencies
final class CancelOrderService {
    private final OrderRepository orders;
    private final RefundPort refunds;

    CancelOrderService(
        OrderRepository orders,
        RefundPort refunds
    ) {
        this.orders = orders;
        this.refunds = refunds;
    }

    void cancel(OrderId id) {
        Order order = orders.getRequired(id);
        refunds.refund(order.paymentId());
        order.cancel();
        orders.save(order);
    }
}
~~~

This example illustrates wiring only. In a real system, define transaction boundaries and handle cases where the refund succeeds while saving the order status fails. Moving away from a locator does not automatically solve business atomicity.

## 15. Testing and Protecting Boundaries After Refactoring

After replacing locators with injection, verify these properties:

**Unit tests**

- Can instantiate the service via constructor with fake dependencies.
- Need no static registry or Spring context.
- Missing mandatory dependencies prevent constructing a valid object.
- Each test configures its own behavior without affecting other tests.

**Composition tests**

- The container can build all mandatory beans.
- No duplicate or missing bindings exist.
- Scopes and lifecycles match expectations.
- Configuration selects valid implementations.

**Architecture tests**

- Domain and application layers do not depend on container APIs.
- Only the composition root or designated adapters can access registries.
- No global static helpers are imported into use cases.

**Integration tests**

- Real adapters are injected.
- Transactions, connections, and resource lifecycles behave correctly.
- Dynamic registries or plugin catalogs dispatch to the right handlers.

A practical rule of thumb: you should be able to read an application service's constructor and understand most of its required collaborators without opening method bodies. Not every indirect dependency needs to appear, but mandatory direct ones should be explicit.

## 16. Common Mistakes

**Passing `ApplicationContext` into every service.** Consumers still resolve dependencies themselves and become tied to the framework. Keep the container in the composition root.

**Using static registries to avoid long constructors.** Hidden dependencies and global state make tests hard to isolate. Separate responsibilities and inject what is actually needed.

**Registering dependencies after creating consumers.** Causes temporal coupling and runtime failures. Complete wiring before the application handles requests.

**Using `Optional` for mandatory dependencies.** The system may skip core behavior when configuration is incomplete. Express optionality only when business rules permit it.

**Using one context object holding every service.** That becomes a disguised locator. Use constructor parameters or cohesive, narrowly scoped parameter objects.

**Using factories for every dependency.** If a service always needs a collaborator, a factory adds unnecessary indirection. Defer or select dynamically only with concrete justification.

**Letting domain objects look up repositories or clocks.** The domain becomes tied to infrastructure mechanisms. Pass data or dependencies explicitly through constructors or methods.

**Removing locators without checking lifecycles.** Dependencies may now be injected with the wrong scope or retained too long. Test lifecycles and ownership.

**Keeping dynamic registries without contracts.** Invalid keys, duplicate handlers, or unclear fallbacks cause runtime errors. Define key sets, validation, and failure semantics.

## Conclusion

A service locator hides mandatory dependencies by making consumers fetch services from a registry or container. As a result, constructors no longer reflect what a class needs to operate, increasing temporal coupling, global state, and testing overhead. Use constructor injection for mandatory dependencies and let the composition root choose implementations. For runtime selection or deferred creation, use typed factories and narrow provider contracts. Reserve registries for boundaries that genuinely need dynamic discovery, paired with validation and explicit lifecycles. When dependencies appear directly in class contracts, construction, testing, and implementation changes remain far easier to control.

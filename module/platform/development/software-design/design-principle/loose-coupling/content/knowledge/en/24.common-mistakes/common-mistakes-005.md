# Passing Containers, Contexts, or Aggregate Bags to Every Component

Dependency Injection allows a component to receive the exact collaborators it needs through constructors, methods, or factories. However, if every component receives the entire DI container, application context, request context, or an aggregate object holding dozens of dependencies, dependency boundaries become blurred. A class can quietly grab additional services, repositories, clients, or configuration at any time. Readers struggle to see what the class actually requires, tests must assemble an entire subsystem, and container changes can ripple across many components.

This is a frequent mistake when applying Dependency Injection: instead of declaring concrete dependencies, code passes a generic bag of objects and lets each component fetch what it wants. That turns Dependency Injection into a Service Locator, exposes initialization structure, and grants overly broad access.

Not every context object or parameter object is bad. An object representing a unified business concept, or a narrow context that must travel through an operation, can clarify APIs. The problem lies in using an unbounded aggregate object to replace concrete dependency contracts.

## 1. Recognizing Generic Dependency Bags

Suppose an application has a container holding all services:

~~~java
public final class ApplicationContainer {
    public OrderRepository orderRepository() { ... }
    public PaymentPort paymentPort() { ... }
    public EmailSender emailSender() { ... }
    public PricingService pricingService() { ... }
    public InventoryPort inventoryPort() { ... }
    public AuditLogger auditLogger() { ... }
    public FeatureFlags featureFlags() { ... }
}
~~~

A class receiving the container:

~~~java
public final class CheckoutService {
    private final ApplicationContainer container;

    public CheckoutService(ApplicationContainer container) {
        this.container = container;
    }

    public CheckoutResult checkout(CheckoutCommand command) {
        var orders = container.orderRepository();
        var payment = container.paymentPort();
        var pricing = container.pricingService();
        var inventory = container.inventoryPort();
        // Execute the use case
        ...
    }
}
~~~

The constructor signature says only that `CheckoutService` needs `ApplicationContainer`. It does not tell you that the service needs repositories, payment, pricing, or inventory. Readers must open the implementation to find the real dependencies. If tomorrow the class also calls `emailSender` or `featureFlags`, the constructor remains unchanged and the dependency contract never reflects the expansion.

A similar pattern is passing an object named `AppContext`, `ServiceContext`, `GlobalContext`, `RuntimeContext`, or `Dependencies` to nearly every constructor. When that object bundles many unrelated capabilities and each class pulls out a different subset, it is acting as a dependency bag.

Common warning signs:

- Many classes share constructors taking the same large container or context.
- Classes call getters or name-based lookups to fetch services at runtime.
- Adding a new dependency does not change the consumer's constructor signature.
- Tests must build a fake context populated with unrelated dependencies.
- A class can reach the database, network, clock, filesystem, or feature flags even when its responsibility needs none of them.
- The aggregate object changes frequently as multiple teams add fields or services to it.
- It is unclear which dependencies are mandatory, which are optional, and which apply only in a single branch.

## 2. Why Passing Containers Increases Coupling

### Hiding Actual Dependencies

Standard constructor injection makes collaborators explicit:

~~~java
public CheckoutService(
        OrderRepository orders,
        PaymentPort payments,
        PricingPolicy pricing
) {
    ...
}
~~~

Readers immediately see the class depends on three contracts. Adding or removing a dependency changes the constructor signature and instantiation sites. That visibility is valuable: it signals that the class's responsibilities are changing.

Passing only a container hides real dependencies behind getters. A class can expand its reach without any API change revealing that growth.

### Coupling to Initialization Mechanics

A container typically belongs to the composition root or framework runtime. When domain or application classes accept the container, business logic becomes aware of application wiring. Replacing Spring with another container, altering startup initialization, or running a use case in a lightweight test may require touching many classes.

### Expanding Access Scope

A class that only needs to read product prices yet receives a container holding payment, email, user administration, and database access gains far more capability than necessary. This makes code harder to audit and increases the risk of unintended side effects.

### Obscuring Ownership and Lifecycle

Containers may hold singletons, request-scoped objects, prototypes, or resources with dedicated lifecycles. When every class fetches its own dependencies, it becomes unclear who closes resources, manages transactions, enforces scopes, or ensures one request never leaks state into another.

### Complicating Tests

A unit test for `PricingService` should never need to stand up the entire application context. When a class accepts a container, tests must construct a mock container, stub numerous getters, or boot a Spring context just to supply a single collaborator.

## 3. How Dependency Injection Differs from Service Locator

Both approaches supply external dependencies when creating objects, yet authority to find dependencies sits in different places.

**Dependency Injection:** consumers declare the contracts they need; the composition root or framework provides implementations.

**Service Locator:** consumers receive a locator and ask it for services when needed.

Service Locator example:

~~~java
public final class ReceiptService {
    private final ServiceLocator locator;

    public ReceiptService(ServiceLocator locator) {
        this.locator = locator;
    }

    public void issue(Order order) {
        EmailSender email = locator.get(EmailSender.class);
        TemplateRenderer renderer = locator.get(TemplateRenderer.class);
        ...
    }
}
~~~

Dependency Injection example:

~~~java
public final class ReceiptService {
    private final EmailSender email;
    private final TemplateRenderer renderer;

    public ReceiptService(
            EmailSender email,
            TemplateRenderer renderer
    ) {
        this.email = email;
        this.renderer = renderer;
    }

    public void issue(Order order) {
        String body = renderer.render(order);
        email.send(order.customerEmail(), body);
    }
}
~~~

In the second example, dependencies are visible directly in the API. The service does not know who constructs them or which container manages them.

| Criterion | Dependency Injection | Passed-In Service Locator / Container |
| --- | --- | --- |
| Where dependencies are declared | Constructor or method signatures | Inside the implementation via lookups |
| Contract readability | High; concrete collaborators are visible | Low; requires searching getters or keys |
| Unit testing | Supply fakes/stubs directly | Requires a fake locator or container |
| Access scope | Receives only needed capabilities | Can reach many unrelated capabilities |
| Dependency changes | Reflected in consumer API | Can stay hidden behind the container |
| Framework coupling | Consumer can remain framework-independent | Consumer typically knows the locator/context |

Service Locator is not always useless. Some plugin runtimes or extensibility hosts genuinely require dynamic capability lookup. Even then, it must be an explicit requirement at an appropriate boundary, not the default way every class obtains dependencies.

## 4. Keep Containers at the Composition Root

A container belongs where the object graph is assembled. This is typically the composition root: a centralized place that boots the application, registers implementations, and wires ports.

~~~mermaid
flowchart TB
    C[Composition Root / DI Container]
    C --> A[CheckoutService]
    C --> B[OrderRepository Adapter]
    C --> D[Payment Adapter]
    C --> E[Pricing Policy]
    A --> B
    A --> D
    A --> E
~~~

The container knows concrete implementations and how to construct them. `CheckoutService` knows only `OrderRepository`, `PaymentPort`, and `PricingPolicy`. When switching from a JPA repository to another adapter, the composition root updates the binding; the use case knows nothing about the container or the new technology.

With Spring, bean configuration and component wiring can live in a configuration class:

~~~java
@Configuration
class CheckoutConfiguration {
    @Bean
    CheckoutService checkoutService(
            OrderRepository orders,
            PaymentPort payments,
            PricingPolicy pricing
    ) {
        return new CheckoutService(orders, payments, pricing);
    }
}
~~~

The application service does not need to inject `ApplicationContext`:

~~~java
@Service
public final class CheckoutService {
    private final OrderRepository orders;
    private final PaymentPort payments;
    private final PricingPolicy pricing;

    public CheckoutService(
            OrderRepository orders,
            PaymentPort payments,
            PricingPolicy pricing
    ) {
        this.orders = orders;
        this.payments = payments;
        this.pricing = pricing;
    }
}
~~~

Spring can wire beans automatically via constructor injection. The explicit configuration example simply highlights the assembly point. There is no need to write a manual container class when the framework already provides the composition root; what matters is never passing the container into business components.

## 5. Pass Only the Dependencies Each Component Actually Needs

A class should receive the minimal capabilities required for its responsibility. If a service needs to save orders and charge payments, pass those two ports—not the entire application context just because it happens to be available.

Example:

~~~java
public final class CheckoutService {
    private final OrderRepository orders;
    private final PaymentPort payments;

    public CheckoutService(
            OrderRepository orders,
            PaymentPort payments
    ) {
        this.orders = orders;
        this.payments = payments;
    }
}
~~~

Another component that only reads prices can accept a narrow interface:

~~~java
public interface ProductPriceQuery {
    Money currentPrice(ProductId productId);
}

public final class CartTotalCalculator {
    private final ProductPriceQuery prices;

    public CartTotalCalculator(ProductPriceQuery prices) {
        this.prices = prices;
    }
}
~~~

`CartTotalCalculator` does not need `OrderRepository`, `PaymentPort`, or `EmailSender`. Even if a single backing implementation supplies all of those interfaces, the consumer depends strictly on `ProductPriceQuery`.

This combines Dependency Inversion with Interface Segregation: consumers depend on narrow contracts tailored to their responsibilities.

## 6. When Multiple Dependencies Genuinely Form a Cohesive Group

Sometimes a class needs several related values, and passing individual arguments makes signatures noisy. A parameter object can make sense if it represents one unified concept.

For instance, a notification request might hold recipient, locale, and content:

~~~java
public record NotificationRequest(
        Recipient recipient,
        Locale locale,
        NotificationContent content
) {}

public interface NotificationSender {
    DeliveryResult send(NotificationRequest request);
}
~~~

`NotificationRequest` models the data of a single send operation. It has clear semantics, is immutable, and travels as one unit. It is not a service bag because it never lets consumers look up arbitrary capabilities.

A sound parameter object typically has these traits:

- Fields collectively describe a single concept or operation.
- The type name expresses its purpose rather than generic labels like `Everything` or `GlobalContext`.
- Data is consistent and validatable upon creation.
- Scope and lifecycle are clear.
- It contains no service locator, application context, or arbitrary map of objects.

If an object merely groups unrelated dependencies to shorten constructor signatures, it is a dependency bundle, not a cohesive parameter object.

## 7. When Is a Context Object Appropriate?

A context object can be helpful when specific cross-cutting data accompanies an operation across multiple boundaries. Examples:

- Request ID or correlation ID linking logs and traces.
- Resolved locale or time zone for a request.
- Tenant ID in a multi-tenant operation.
- Deadline or cancellation signal for a task.
- Authenticated principal or authorization claims.

Even then, distinguish a narrow data context from a service container.

Example of an immutable context:

~~~java
public record RequestMetadata(
        RequestId requestId,
        TenantId tenantId,
        Locale locale,
        Instant deadline
) {}
~~~

A service accepts metadata only when those fields genuinely affect behavior:

~~~java
public final class InvoiceQuery {
    private final InvoiceRepository invoices;

    public InvoiceQuery(InvoiceRepository invoices) {
        this.invoices = invoices;
    }

    public InvoiceView find(
            InvoiceId id,
            RequestMetadata metadata
    ) {
        // Use tenantId to scope data access;
        // requestId and deadline can support tracing and timeouts.
        ...
    }
}
~~~

Do not thread a context through every method purely for logging convenience. If a class does not use locale, tenant, deadline, or request ID for its behavior or observable outcomes, keep them out of its signature. Tracing can be handled via instrumentation or a narrow boundary abstraction.

### Context Objects Need Clear Rules

- **Immutable:** avoid mutating tenant, principal, or deadline mid-flight.
- **Explicit scope:** clarify whether the context belongs to a request, message, or job.
- **Minimal:** carry only data that genuinely flows across the operation.
- **No service lookup:** include no getters returning repositories, clients, or application services.
- **Safe propagation:** avoid stuffing credentials or sensitive secrets into contexts just for convenience.
- **No accidental global state:** never store request contexts inside shared mutable singletons across requests.

## 8. Avoid Overly Broad Aggregate Objects

A class called `ExecutionContext` might start with a request ID, then gain tenant, user, database session, transaction manager, feature flags, repositories, HTTP clients, caches, and event publishers. At that point, the context has turned into a disguised service locator.

~~~java
public final class ExecutionContext {
    public RequestId requestId() { ... }
    public TenantId tenantId() { ... }
    public OrderRepository orders() { ... }
    public PaymentPort payments() { ... }
    public EmailSender email() { ... }
    public DataSource dataSource() { ... }
    public FeatureFlags flags() { ... }
    public Clock clock() { ... }
}
~~~

Any component accepting `ExecutionContext` can reach everything on that list. Changes to any capability can impact users of the context. Naming it "context" makes it sound like shared data, while functionally it acts as a container.

Separate by kind of responsibility:

- Dependencies are injected individually via interfaces.
- Request metadata is an immutable value object.
- Transaction boundaries are managed by application/infrastructure layers.
- Configuration binds into small settings objects passed only to components that need them.
- Feature flags are accessed through a narrow port when a use case genuinely needs them.

Do not split one huge context into several smaller contexts that are still bloated. Each object should have one clear purpose and an appropriate set of consumers.

## 9. Passing Configuration: Group by Responsibility, Not the Whole App

A configuration object works well for grouping cohesive settings:

~~~java
public record PaymentClientSettings(
        URI endpoint,
        Duration connectTimeout,
        Duration readTimeout,
        int maxAttempts
) {}
~~~

The payment adapter receives `PaymentClientSettings` alongside the HTTP client it needs:

~~~java
public final class HttpPaymentAdapter implements PaymentPort {
    private final HttpClient http;
    private final PaymentClientSettings settings;

    public HttpPaymentAdapter(
            HttpClient http,
            PaymentClientSettings settings
    ) {
        this.http = http;
        this.settings = settings;
    }
}
~~~

Do not pass the entire `ApplicationProperties` into every class. Application configuration often contains database passwords, SMTP secrets, feature flags, and endpoints for unrelated systems; each component should receive only the slice of settings it requires.

Validate settings at binding or construction time—for example, ensuring timeouts are positive and `maxAttempts` is at least one. This prevents components from receiving invalid configuration and handling defaults inconsistently across callers.

## 10. Dependencies by Lifecycle and Scope

Containers typically manage scopes such as singleton, request, session, or prototype. Passing the container into a class so it can pull objects itself blurs lifecycles and invites concurrency bugs.

Dangerous example:

~~~java
public final class OrderProcessor {
    private final ApplicationContext context;

    public void process(OrderId id) {
        RequestContext request =
                context.getBean(RequestContext.class);
        ...
    }
}
~~~

If `OrderProcessor` is a singleton and `RequestContext` is request-scoped, lookup requires specific proxy or scope handling. If the context is stored in a field or reused improperly, request data can leak across threads.

A clearer pattern is passing metadata per call:

~~~java
public final class OrderProcessor {
    private final OrderRepository orders;

    public void process(OrderId id, RequestMetadata metadata) {
        ...
    }
}
~~~

Alternatively, if a request-scoped dependency is genuinely a capability, inject a proxied interface with a clear contract used only at the appropriate adapter. Never let domain or application classes query scopes from the container themselves.

For closable resources like streams, connections, or transactions, lifecycle ownership should sit with a resource-managing abstraction or framework boundary. Do not hand out a general container allowing every class to open and close resources arbitrarily.

## 11. When Dynamic Dependency Lookup Is Needed

Some applications must select an implementation at runtime—for instance, plugins by file type, strategies by payment provider, or handlers by event type. This still does not require passing the whole container.

Use a narrow registry:

~~~java
public interface PaymentProviderRegistry {
    PaymentPort providerFor(PaymentMethod method);
}
~~~

The consumer depends on a single capability: finding a `PaymentPort` for a `PaymentMethod`. The registry can be implemented in infrastructure and populated from provider beans at the composition root.

~~~java
public final class MapPaymentProviderRegistry
        implements PaymentProviderRegistry {
    private final Map<PaymentMethod, PaymentPort> providers;

    public MapPaymentProviderRegistry(
            Map<PaymentMethod, PaymentPort> providers
    ) {
        this.providers = Map.copyOf(providers);
    }

    @Override
    public PaymentPort providerFor(PaymentMethod method) {
        PaymentPort provider = providers.get(method);
        if (provider == null) {
            throw new UnsupportedPaymentMethodException(method);
        }
        return provider;
    }
}
~~~

This is a concrete abstraction with a purposeful lookup, not an unrestricted locator returning arbitrary services. It can be tested with a small map and keeps consumers unaware of Spring's `ApplicationContext`.

If plugins load from external modules at runtime, confine lookup to the plugin host or adapter. Never spread dynamic lookup mechanics across the domain.

## 12. Separating the Dependency Graph from Business Logic

The composition root should be the place that knows how to assemble implementations:

~~~java
public final class ApplicationBootstrap {
    public CheckoutUseCase checkoutUseCase(DataSource dataSource) {
        OrderRepository orders =
                new JdbcOrderRepository(dataSource);
        PaymentPort payments =
                new HttpPaymentAdapter(HttpClient.newHttpClient());
        PricingPolicy pricing = new StandardPricingPolicy();

        return new CheckoutService(orders, payments, pricing);
    }
}
~~~

The application service knows only interfaces:

~~~java
public final class CheckoutService implements CheckoutUseCase {
    private final OrderRepository orders;
    private final PaymentPort payments;
    private final PricingPolicy pricing;

    public CheckoutService(
            OrderRepository orders,
            PaymentPort payments,
            PricingPolicy pricing
    ) {
        this.orders = orders;
        this.payments = payments;
        this.pricing = pricing;
    }
}
~~~

When switching from JDBC to JPA, only the composition root or configuration module selects the new adapter. When switching payment providers, another adapter plugs into the same port. The dependency graph is built at the edge; business logic never traverses a graph to fetch nodes.

## 13. Impact on Testing

A class accepting a generic container is hard to test because the test must supply a mock with many stubbed getters:

~~~java
ApplicationContainer container = mock(ApplicationContainer.class);
when(container.orderRepository()).thenReturn(orderRepository);
when(container.paymentPort()).thenReturn(paymentPort);
when(container.pricingService()).thenReturn(pricing);
when(container.inventoryPort()).thenReturn(inventory);
~~~

When the consumer switches to constructor injection with its three actual dependencies, the test becomes simple:

~~~java
CheckoutService service = new CheckoutService(
        fakeOrderRepository,
        fakePaymentPort,
        fixedPricingPolicy
);
~~~

Benefits:

- Tests explicitly document what the class needs.
- No framework context startup is needed to verify logic.
- Fakes implement only the required contracts.
- Failure paths can be tested cleanly by swapping a single collaborator.
- When a new dependency is added, the compiler enforces updating construction sites.

Do not let tests become an excuse to pass a mock context into production classes. If tests need private field access or container mocks, revisit the class API and dependency boundaries.

## 14. Impact on Security and Capabilities

A dependency represents authority to perform an action. A repository can read or write data; `PaymentPort` can charge money; `EmailSender` can send external communications. Handing a global container to a component grants it far more authority than its responsibility warrants.

Capability-based design:

- A class receives ports only for actions it is permitted to perform.
- Query-only components receive read-only interfaces rather than repositories exposing write methods.
- A use case that does not send emails never receives `EmailSender`.
- Never place secrets, tokens, or credentials inside shared contexts.
- Enforce authorization at appropriate boundaries; never rely on the assumption that a class simply won't call a getter.

Narrow interfaces do not replace authorization, but they constrain privileges structurally and make intent explicit.

## 15. Common Mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Passing the DI container into every service | Actual dependencies are hidden | Constructor injection with specific ports |
| Using `ApplicationContext` to look up beans in business logic | Couples logic to framework and Service Locator | Keep lookups in composition root or narrow registries |
| Creating a `GlobalContext` holding all services | Every component gains excessive capabilities | Split dependencies, metadata, and settings by responsibility |
| Using a parameter object to bundle unrelated services | Shorter signature, still broad coupling | Group only semantically related data |
| Passing request context into every method | Noisy APIs and bloated request coupling | Pass context only where genuinely needed |
| Storing request-scoped data in singletons | Risk of cross-request state leakage | Pass immutable metadata per call or configure proper scope |
| Injecting full application configuration properties | Components see unrelated secrets and settings | Create small settings objects per adapter |
| Using a generic locator for plugins | Arbitrary lookups, hard testing, unclear lifecycle | Capability-specific registry |
| Mocking the entire container in unit tests | Heavy, unreadable tests | Supply fakes for actual dependencies |

## 16. Process for Reviewing a Context or Dependency Bundle

When encountering a constructor or method accepting a container, context, or `Dependencies` object, evaluate step by step:

1. **List used capabilities.** Find every getter, lookup key, and method invoked on the aggregate object.
2. **Identify real consumers.** Which parts does each class actually use, and why?
3. **Classify members.** Separate services, ports, request data, configuration, resources, and metadata.
4. **Assess cohesion.** Do the fields describe a single concept or operation?
5. **Choose narrow contracts.** Create or adopt interfaces containing only the behavior the consumer needs.
6. **Move wiring to the composition root.** Let the container build the object graph and pass implementations via constructors.
7. **Pass context selectively.** Thread essential metadata only across boundaries that actually use it.
8. **Verify scopes and lifecycles.** Confirm request data, transactions, and resources are not retained beyond their intended scope.
9. **Write container-free tests.** Use fakes/stubs for ports and verify observable behavior.
10. **Measure change scope.** When adding a dependency, check how many classes or packages must learn about it.

Review checklist:

- Does the constructor explicitly declare required collaborators?
- Does the consumer accept a container merely to call getters on it?
- Does any context object contain services or a locator?
- Do parameter objects group semantically cohesive values?
- Are there any unused dependencies inside the class?
- Can a class access capabilities beyond its responsibility?
- Is request metadata immutable with an explicit scope?
- Is configuration scoped per adapter?
- Are dynamic lookups placed behind a narrow registry?
- Can unit tests instantiate the consumer without booting an application context?

## 17. Conclusion

Passing a container, application context, or aggregate dependency bag to every component hides real dependencies, expands access privileges, and couples business logic to initialization mechanics. It commonly turns Dependency Injection into a Service Locator, making testing, refactoring, and lifecycle management harder.

Keep containers in the composition root, declare collaborators via constructor or method injection, and use narrow interfaces aligned with responsibilities. Use parameter objects only for semantically cohesive data, and use context objects only when metadata genuinely needs to travel across an operation with an explicit scope. A dependency graph assembled at the boundary lets each component know exactly what it needs, reducing coupling and limiting the spread of internal changes.

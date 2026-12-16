# Avoiding ApplicationContext Lookups from Business Logic

Spring `ApplicationContext` is the container that manages beans, dependency injection, and the lifecycles of components in an application. It is suited for assembling the object graph at startup and configuration boundaries. However, if a business service receives `ApplicationContext` and calls `getBean()` whenever it needs a collaborator, the container is being used as a **Service Locator**. The service's dependencies become hidden inside method bodies, callers struggle to see what the service needs, and unit tests must either spin up a container or simulate the lookup mechanism.

Loosely coupled design clarifies collaboration contracts: a component declares required dependencies via its constructor or a business abstraction; the initialization site is responsible for supplying the implementation. In Spring applications, constructor injection is typically the default choice. `ApplicationContext` belongs at the composition root and integration components that genuinely require container management capabilities, rather than becoming an arbitrary lookup API inside use cases.

After this lesson, you can:

- Recognize uses of `ApplicationContext`, `BeanFactory`, or static context holders as a Service Locator.
- Explain why looking up beans in business logic creates hidden dependencies and coupling to Spring.
- Refactor from runtime lookups to constructor injection and a composition root.
- Design a clearly contracted registry/factory when implementation selection must depend on business data.
- Distinguish genuine lazy/optional needs from using `ObjectProvider` to bypass dependency design.
- Test services independently and control framework dependencies in the business layer.

## 1. The Role of ApplicationContext

In Spring, `ApplicationContext` is the IoC (Inversion of Control) container. It manages bean instantiation, dependency resolution, configuration application, lifecycle callbacks, and container services such as event publication or resource lookup.

A Spring application typically has these parts:

- **Business/application logic:** use cases, domain services, and business policies.
- **Adapters/infrastructure:** repositories, HTTP clients, message broker adapters, and external system integrations.
- **Composition root:** configuration or bootstrap code where implementations are wired together.
- **Spring container:** creates and manages beans according to configuration, scope, and lifecycle.

```mermaid
flowchart TD
    Boot[Application bootstrap] --> Context[Spring ApplicationContext]
    Context --> Wiring[Bean creation and dependency wiring]
    Wiring --> UseCase[Application service]
    Wiring --> Adapter[Infrastructure adapters]
    UseCase --> Port[Business port/interface]
    Adapter -. implements .-> Port
```

The container is the assembly mechanism. Business logic needs to describe what it requires to execute a use case; it does not need to know how Spring locates beans by name, type, or qualifier.

## 2. ApplicationContext Lookups Turn Services into Service Locators

A common anti-pattern is letting a service pull collaborators from the context itself:

```java
@Service
final class OrderService implements ApplicationContextAware {
    private ApplicationContext context;

    @Override
    public void setApplicationContext(ApplicationContext context) {
        this.context = context;
    }

    OrderReceipt place(Order order) {
        PaymentGateway gateway = context.getBean(
            order.paymentMethod().beanName(),
            PaymentGateway.class
        );
        return gateway.charge(order);
    }
}
```

Looking at `OrderService`'s constructor, we cannot see that it needs a `PaymentGateway` or any registry. The dependency only appears when reading the method body and tracing where bean names are defined. If a bean is not registered or a name changes, errors may only surface when a request executes that specific branch.

Such lookups have several consequences:

- **Hidden dependencies:** the service's signature does not show the collaborators it uses.
- **Container coupling:** the service knows `ApplicationContext` and Spring's bean lookup API.
- **Late runtime failures:** missing beans or wrong names are not necessarily detected when the service is instantiated.
- **Harder testing:** unit tests must start a Spring context, mock the container, or build a fake locator mechanism.
- **Harder dependency analysis:** readers cannot understand the full object graph from constructors alone.
- **Reduced reusability:** the service cannot easily run in a lightweight test or a non-Spring application.

`ApplicationContextAware` is a valid lifecycle callback in certain infrastructure components. The problem is not that the interface exists, but using it to bring arbitrary lookups into business logic.

## 3. Constructor Injection Makes Dependencies Explicit

For a fixed dependency, accept it via the constructor:

```java
@Service
final class OrderService {
    private final PaymentGateway paymentGateway;
    private final OrderRepository orders;

    OrderService(
        PaymentGateway paymentGateway,
        OrderRepository orders
    ) {
        this.paymentGateway = Objects.requireNonNull(paymentGateway);
        this.orders = Objects.requireNonNull(orders);
    }

    OrderReceipt place(Order order) {
        PaymentResult payment = paymentGateway.charge(
            PaymentRequest.from(order)
        );
        Order confirmed = order.confirm(payment.reference());
        orders.save(confirmed);
        return OrderReceipt.from(confirmed, payment);
    }
}
```

Now dependencies appear directly in the constructor. Spring automatically locates the matching beans and injects them when creating `OrderService`; the service works solely with the `PaymentGateway` contract.

Constructor injection offers several benefits:

- Required dependencies are explicitly visible in the object creation API.
- Objects cannot be constructed successfully when required dependencies are missing.
- Fields can be `final`, protecting references after initialization.
- Unit tests can pass fakes or stubs directly.
- IDEs and compilers assist with refactoring when dependency signatures change.
- Readers can inspect the constructor to quickly understand the service's collaboration responsibilities.

In modern Spring, if a bean has only one constructor, `@Autowired` is generally not needed on that constructor. When there are multiple constructors or multiple candidates to choose from, use explicit injection configuration and meaningful qualifiers.

## 4. The Composition Root Is Responsible for Selecting Implementations

Business services do not need to look up beans themselves because Spring already has a place for that: the container and application configuration. For example, if there is one default payment gateway, the adapter can be registered:

```java
@Configuration
class PaymentConfiguration {
    @Bean
    PaymentGateway paymentGateway(PaymentHttpClient client) {
        return new PartnerPaymentAdapter(client);
    }
}
```

Spring creates `PartnerPaymentAdapter`, manages the bean's lifecycle, and injects it into `OrderService`. The business service only knows `PaymentGateway`.

```mermaid
flowchart LR
    Config[PaymentConfiguration] --> Adapter[PartnerPaymentAdapter]
    Adapter -. implements .-> Port[PaymentGateway]
    Container[ApplicationContext] --> Service[OrderService]
    Container --> Adapter
    Service --> Port
```

If switching providers, configuration can supply another adapter as long as it satisfies the same contract. `OrderService` does not need edits to learn bean names or concrete classes.

The composition root may depend on the framework because its job is to assemble the application. Placing Spring configuration in a bootstrap/configuration or infrastructure package makes the framework boundary easy to spot.

## 5. When Choosing One Among Multiple Implementations

Not every dependency is fixed. For example, an order may select a payment gateway based on `PaymentMethod`. That does not mean `OrderService` needs `ApplicationContext`. Model the selection capability as a meaningful contract.

Define a registry in business language:

```java
interface PaymentGatewayRegistry {
    PaymentGateway forMethod(PaymentMethod method);
}
```

The service accepts the registry:

```java
final class OrderService {
    private final PaymentGatewayRegistry gateways;
    private final OrderRepository orders;

    OrderService(
        PaymentGatewayRegistry gateways,
        OrderRepository orders
    ) {
        this.gateways = gateways;
        this.orders = orders;
    }

    OrderReceipt place(Order order) {
        PaymentGateway gateway = gateways.forMethod(order.paymentMethod());
        PaymentResult payment = gateway.charge(PaymentRequest.from(order));
        Order confirmed = order.confirm(payment.reference());
        orders.save(confirmed);
        return OrderReceipt.from(confirmed, payment);
    }
}
```

An implementation on the integration side can be wired by Spring with the adapters:

```java
@Component
final class ConfiguredPaymentGatewayRegistry implements PaymentGatewayRegistry {
    private final Map<PaymentMethod, PaymentGateway> gateways;

    ConfiguredPaymentGatewayRegistry(
        CardPaymentGateway cardGateway,
        WalletPaymentGateway walletGateway
    ) {
        this.gateways = Map.of(
            PaymentMethod.CARD, cardGateway,
            PaymentMethod.WALLET, walletGateway
        );
    }

    @Override
    public PaymentGateway forMethod(PaymentMethod method) {
        PaymentGateway gateway = gateways.get(method);
        if (gateway == null) {
            throw new UnsupportedPaymentMethodException(method);
        }
        return gateway;
    }
}
```

The registry knows the concrete implementations because it is responsible for mapping selections to adapters. `OrderService` knows only the `PaymentGatewayRegistry` abstraction. This is a named boundary with a clear contract, far easier to test than letting the service call `getBean()` by string.

If the number of implementations is large or dynamic plugins are needed, the registry can be configured with a collection of strategies. Specify how duplicate keys, missing implementations, unsupported choices, and authorization per method are handled.

## 6. Distinguishing a Business Registry from a Generic Service Locator

A registry is not automatically good merely because it is not named `ApplicationContext`. If it exposes a generic API like `Object resolve(String name)` for any service to look up any arbitrary class, it is still a Service Locator in a different wrapper.

A registry is meaningful when:

- It represents a specific capability, such as `PaymentGatewayRegistry`.
- Its input is an explicit business type like `PaymentMethod`, not an arbitrary bean name or class name.
- Its result is the contract needed by the use case.
- Unsupported cases are explicitly defined.
- Implementation mapping is owned in one place.

A generic Service Locator usually looks like:

```java
interface ServiceLocator {
    <T> T resolve(Class<T> type);
    Object resolve(String key);
}
```

This API lets callers grab any object at runtime, so dependencies remain hidden and the compiler cannot indicate which collaborators a service needs. Renaming it to `BeanRegistry` or `ComponentResolver` does not make the problem disappear.

## 7. `ObjectProvider` and Lazy Lookup: When to Use Them?

Spring provides `ObjectProvider<T>` to obtain beans on demand, supporting optional dependencies, lazy resolution, and multiple candidates. It is useful in infrastructure or when there is a real lifecycle reason, yet if used widely across business services, it can create the same hidden dependency problem.

Example needing careful review:

```java
@Service
final class ReportService {
    private final ObjectProvider<ExportWriter> writers;

    ReportService(ObjectProvider<ExportWriter> writers) {
        this.writers = writers;
    }

    void export(Report report, String format) {
        ExportWriter writer = writers.getObject(format);
        writer.write(report);
    }
}
```

In this example, the service still knows Spring's lookup mechanism and selects beans based on a runtime string. If format selection is a business rule, use an application-owned `ExportWriterRegistry` or `ExportFormatPolicy`. The registry implementation can use a collection of beans injected by Spring.

`ObjectProvider` can be reasonable in an adapter/factory if:

- A dependency genuinely only needs creation on demand and instantiation cost is high.
- Prototype beans need to be instantiated per use.
- An integration component needs to support optional beans based on configuration.
- Deferred initialization is a lifecycle requirement, not a workaround for constructor dependencies.

If used, confine it to the component owning instantiation/assembly. Do not let `ObjectProvider`, `BeanFactory`, or `ApplicationContext` spread into domain models and use cases.

## 8. Optional Dependencies Should Be Expressed Explicitly

A service may have a genuinely optional collaborator, such as a metrics reporter. This can be expressed via `Optional<T>` or an intentional no-op implementation:

```java
final class OrderService {
    private final OrderRepository orders;
    private final MetricsReporter metrics;

    OrderService(OrderRepository orders, MetricsReporter metrics) {
        this.orders = Objects.requireNonNull(orders);
        this.metrics = Objects.requireNonNull(metrics);
    }

    void save(Order order) {
        orders.save(order);
        metrics.recordOrderSaved();
    }
}
```

In configuration, `MetricsReporter` can be supplied by `NoOpMetricsReporter` when metrics are disabled. That way, the service still holds a valid collaborator and avoids null checks or container queries on every call.

If absence truly needs to be represented, the constructor can accept `Optional<MetricsReporter>` and handle `ifPresent`. Do not use `ApplicationContext.getBeanProvider()` merely to avoid deciding whether a dependency is required or optional.

## 9. Avoid Static ApplicationContext Holders

Another variant stores the context in a static field so any class can look up beans:

```java
@Component
final class SpringContextHolder implements ApplicationContextAware {
    private static ApplicationContext context;

    @Override
    public void setApplicationContext(ApplicationContext applicationContext) {
        context = applicationContext;
    }

    static <T> T getBean(Class<T> type) {
        return context.getBean(type);
    }
}
```

Code can then call `SpringContextHolder.getBean(PaymentGateway.class)` from anywhere. This hides dependencies even further:

- Classes do not declare dependencies in constructors or methods.
- Tests depend on static state initialization order and can leak state between tests.
- Multiple application contexts or classloaders can invalidate the static state.
- Managing scopes, lifecycles, and shutdown becomes confusing.
- Business code becomes bound to Spring even though its signatures do not show it.

Do not create a static context holder as a convenient way to fetch beans. If a component needs a collaborator, pass the collaborator through its constructor or a meaningful abstraction.

## 10. Relationship to Bean Lifecycles and Spring Proxies

Spring can create bean proxies to apply features like transactions, security, caching, or method interception. Letting Spring manage the object graph ensures beans are instantiated and wrapped according to the configured lifecycle.

Do not manually `new` a service that is expected to carry Spring-managed behaviors:

```java
OrderService service = new OrderService(repository, gateway);
```

This works in unit tests, yet if used in production to replace a Spring bean, the manually created instance does not automatically receive container proxies or lifecycle callbacks. For instance, proxy-based `@Transactional` will not apply to that instance.

This is not a reason for business services to call `ApplicationContext.getBean()` in every method. The right approach is to let the composition root/Spring container manage beans and inject them where used. Unit tests can still instantiate the service directly with fakes because tests explicitly control collaborators and do not need transaction proxies.

In addition, self-invocation within the same bean can bypass proxies under default proxy-based AOP. If a method needs its own transaction boundary, design an appropriate bean/use case boundary instead of using ApplicationContext to look up the bean itself.

## 11. Do Not Use Bean Lookups to Hide Circular Dependencies

If `OrderService` needs `NotificationService` and `NotificationService` also needs `OrderService`, looking up one bean lazily via `ApplicationContext` can make the cycle harder to see. It does not fix the underlying responsibility issue.

```mermaid
flowchart LR
    Order[OrderService] --> Notification[NotificationService]
    Notification --> Order
```

Determine why the two components need to know each other. Perhaps a use case or event handler should coordinate the workflow:

```mermaid
flowchart TD
    UseCase[ConfirmOrderUseCase] --> Order[OrderService]
    UseCase --> Event[OrderConfirmed event]
    Event --> Handler[NotificationHandler]
    Handler --> Gateway[NotificationGateway]
```

`OrderService` performs order confirmation and emits an event or returns a result. `NotificationHandler` handles notifications based on the event. The two services do not need to call each other.

If a dependency genuinely requires lazy resolution due to lifecycle or expensive initialization, `@Lazy`/`ObjectProvider` can be considered at an appropriate boundary, provided runtime error and test impacts are understood. Do not use lazy lookup merely to mask a dependency cycle caused by poor responsibility boundaries.

## 12. Testing Services Without a Spring Context

When a service uses constructor injection, unit tests can instantiate it directly with fakes:

```java
@Test
void placesOrderThroughInjectedPaymentGateway() {
    FakePaymentGateway gateway = new FakePaymentGateway(
        PaymentResult.accepted("pay-901")
    );
    InMemoryOrderRepository repository = new InMemoryOrderRepository();
    OrderService service = new OrderService(gateway, repository);

    OrderReceipt receipt = service.place(sampleOrder());

    assertEquals("pay-901", receipt.paymentReference());
    assertTrue(repository.contains(receipt.orderId()));
    assertEquals(1, gateway.chargeCount());
}
```

This test focuses on business behavior. It does not start Spring, rely on bean names, or mock `ApplicationContext`.

With a Service Locator design, tests often must create a context or mock `getBean()` and configure the exact keys. When an implementation changes bean names, tests break even though business behavior did not change. That is a sign tests depend on the wiring mechanism instead of the collaboration contract.

Not every test should omit the Spring context. Integration tests that verify component scanning, bean wiring, qualifiers, scopes, proxies, and transactions still need a real context. Use the right testing level:

| Test level | Goal | Needs ApplicationContext? |
|---|---|---|
| Service unit test | Business rules with fakes/stubs | No |
| Registry unit test | Mapping domain keys to collaborators | Usually no |
| Spring wiring test | Beans are registered and injected properly | Yes |
| Integration test | Repositories, transactions, adapters, and proxies working together | May be needed |
| Architecture test | Business layer does not depend on Spring container APIs | No runtime context needed |

## 13. Testing Architectural Boundaries

An architecture rule can prevent `ApplicationContext` from spreading into domain/application layers. For example, business packages should not import:

- `org.springframework.context.ApplicationContext`
- `org.springframework.beans.factory.BeanFactory`
- `org.springframework.beans.factory.ObjectProvider`
- `ApplicationContextAware` or an internal static context holder.

Depending on project organization, the application layer may use Spring annotations such as `@Service`. However, if the goal is to keep the core framework-independent, bean configuration and annotations can stay in the adapter/configuration layer. Rules should reflect the project's real architecture rather than banning every annotation mechanically.

Architecture tests can enforce package/module dependencies in CI. What matters is preserving dependency direction: business logic depends on its ports; adapters/configuration depend on business contracts to implement and wire them.

## 14. Cases Where Using ApplicationContext Is Reasonable

There is no need to purge `ApplicationContext` from the entire application. It has legitimate roles where interacting with the container is necessary:

- Composition root or application configuration.
- Infrastructure components that publish events via `ApplicationEventPublisher` or integrate with Spring lifecycles.
- Plugin/bootstrap infrastructure discovering modules registered via a controlled mechanism.
- Framework extensions or integration libraries needing to interact with the container per Spring contracts.
- Administrative/diagnostic tools whose explicit job is inspecting beans or the context.

Even in these cases, prefer narrower APIs when suitable. For instance, a publisher needs only `ApplicationEventPublisher`, not the entire `ApplicationContext`. A component needing resources should receive `ResourceLoader` if that is the capability actually required.

The principle is to restrict container access to components that own integration. Do not pass the context into business services simply because it happens to be available.

## 15. Refactoring Process from Service Locator to Injection

When encountering `ApplicationContext.getBean()` in business code, refactor in order:

1. **List looked-up beans.** Identify bean types, keys, names, and the business branches using them.
2. **Identify caller needs.** Does the service need a fixed collaborator, a set of strategies, or a data-driven capability?
3. **Choose the abstraction.** Use a direct interface for fixed dependencies; use a semantically named registry/factory for dynamic selection.
4. **Move dependencies into the constructor.** Declare required dependencies and validate references at object creation.
5. **Move mapping to the composition root/adapter.** Let Spring configure concrete beans or implement the registry at the boundary.
6. **Handle missing/unsupported cases.** Express domain errors clearly instead of letting `NoSuchBeanDefinitionException` surface late.
7. **Write context-free unit tests.** Pass fakes and verify service behavior.
8. **Keep wiring integration tests.** Confirm Spring still creates the right beans, qualifiers, proxies, and scopes.
9. **Add architecture rules if needed.** Prevent new business code from using container APIs directly.
10. **Remove old lookups.** Only after all callers have migrated to the new contract.

Do not merely replace `ApplicationContext` with a custom generic locator. Let the service's signature express the exact dependencies it needs.

## 16. Comprehensive Example: Selecting an Exporter by Format

A report-exporting use case supports PDF and CSV. The initial approach looks up beans by name:

```java
final class ExportReport {
    private final ApplicationContext context;

    ExportReport(ApplicationContext context) {
        this.context = context;
    }

    void export(Report report, String format) {
        ReportExporter exporter = context.getBean(
            format + "Exporter",
            ReportExporter.class
        );
        exporter.export(report);
    }
}
```

The issue is that the input format is concatenated straight into a bean name. Business selection becomes coupled to Spring bean naming conventions; an invalid format produces a runtime lookup error.

We can define abstractions:

```java
enum ExportFormat { PDF, CSV }

interface ReportExporter {
    ExportFormat format();
    void export(Report report);
}

interface ReportExporterRegistry {
    ReportExporter forFormat(ExportFormat format);
}
```

`ExportReport` receives the registry:

```java
final class ExportReport {
    private final ReportExporterRegistry exporters;

    ExportReport(ReportExporterRegistry exporters) {
        this.exporters = exporters;
    }

    void export(Report report, ExportFormat format) {
        exporters.forFormat(format).export(report);
    }
}
```

A Spring adapter can accept the exporters via its constructor and build the map:

```java
@Component
final class SpringReportExporterRegistry implements ReportExporterRegistry {
    private final Map<ExportFormat, ReportExporter> exporters;

    SpringReportExporterRegistry(List<ReportExporter> candidates) {
        EnumMap<ExportFormat, ReportExporter> map =
            new EnumMap<>(ExportFormat.class);
        for (ReportExporter exporter : candidates) {
            ReportExporter previous = map.put(exporter.format(), exporter);
            if (previous != null) {
                throw new IllegalStateException(
                    "Duplicate exporter for " + exporter.format()
                );
            }
        }
        this.exporters = Map.copyOf(map);
    }

    @Override
    public ReportExporter forFormat(ExportFormat format) {
        ReportExporter exporter = exporters.get(format);
        if (exporter == null) {
            throw new UnsupportedExportFormatException(format);
        }
        return exporter;
    }
}
```

Spring injects the list of beans into the registry, while business logic depends only on `ReportExporterRegistry`. The registry can be unit tested with a list of fake implementations, and `ExportReport` can be tested without starting Spring.

## 17. Warning Signs to Review

Re-examine the design if you encounter:

- Business services implementing `ApplicationContextAware` just to grab beans.
- Methods calling `context.getBean()` per request or per processing branch.
- `ApplicationContext` passed through multiple layers even though most classes do not need container APIs.
- Static holders allowing any class to look up beans globally.
- Bean names or class names constructed from business data.
- Unit tests mocking `ApplicationContext` just to supply collaborators.
- `ObjectProvider` used as a generic registry without clear lazy/optional requirements.
- Dependency cycles masked with runtime lookups instead of revisiting responsibilities.
- A service able to start despite missing required dependencies, failing only when a rare branch runs.

These signs do not mean every lookup is wrong. An infrastructure component responsible for plugin or lifecycle management may need container APIs. Clarify which boundary that component belongs to and whether a narrower abstraction can satisfy the need.

## 18. Verification and Refactoring Completion Criteria

After refactoring, verify:

| Check | Expected outcome |
|---|---|
| Service constructor | Expresses all required dependencies |
| Unit tests | Instantiate service directly with fakes, no Spring context needed |
| Missing dependency | Fails during wiring/startup rather than waiting for a request |
| Dynamic selection | Based on business types/registries, not bean names in use cases |
| Spring context tests | Beans are injected properly with no ambiguous or missing candidates |
| Proxy/lifecycle tests | Required transactions/security/caching and scopes still work |
| Architecture tests | Business core does not depend on `ApplicationContext` or generic locators |
| Error behavior | Unsupported choices produce clear domain errors |

A successful refactor makes the object graph easy to read, speeds up business tests, and allows swapping adapters without modifying services. Integration tests still protect Spring configuration at the framework boundary.

## Remember

`ApplicationContext` is the container for assembling and managing beans, not a place for business logic to look up collaborators arbitrarily. Calling `getBean()` from services hides dependencies, ties use cases to Spring, and delays missing-bean errors until runtime. Use constructor injection for fixed dependencies; when dynamic selection is needed, define a registry or factory in business language and let adapters/the composition root implement it with Spring-injected beans. Confine `ObjectProvider`, `BeanFactory`, and `ApplicationContext` to boundaries with genuine lifecycle or integration needs. Unit tests should instantiate services directly with fakes; integration tests check wiring, proxies, and scopes. This organization keeps collaboration contracts clear, reduces framework coupling, and makes business logic easier to substitute, test, and maintain.

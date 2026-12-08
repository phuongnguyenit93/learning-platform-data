# Pure Java Domain Objects and Wiring Them with Spring

In Domain-Driven Design (DDD), the domain model expresses business language, behavior, and rules. With Java, Entities, Value Objects, and Domain Services can be written in pure Java without depending on Spring or an ORM. Spring still plays an important role: it instantiates and wires components in the application layer, provides repository adapters, manages transactions, and integrates infrastructure.

The key distinction is that **domain objects represent the business**, whereas **the Spring container manages application components and dependency lifecycles**. An Aggregate such as `Order` is typically created per business transaction, while an application service like `ConfirmOrderHandler` can be a shared Spring bean. Placing the boundary correctly allows the domain model to retain business behavior while still leveraging Spring's dependency injection and transaction management.

## 1. Roles of Pure Java and Spring in a DDD Architecture

A DDD application typically has the following component groups:

| Component | Responsibility | Example |
| --- | --- | --- |
| Domain Model | Business concepts, behavior, and invariants | Order, OrderLine, Money |
| Domain Service | Business rules that do not naturally belong to one Entity/Value Object | OrderPricingService |
| Repository Port | Contract for loading/saving Aggregates | OrderRepository |
| Application Service | Orchestrates a use case and transaction | ConfirmOrderHandler |
| Infrastructure Adapter | Connects to databases, message brokers, or APIs | JpaOrderRepository |
| Composition Root | Instantiates and wires implementations | Spring Configuration |

The domain model does not need to know whether Spring creates beans via component scanning or Java configuration. Nor does it need to know whether data is stored via JPA, JDBC, or an event store. The application layer coordinates components; infrastructure handles technical details.

An overview:

~~~mermaid
flowchart TB
    Client["HTTP / Message / UI"] --> App["Application Service<br/>Spring Bean"]
    App --> Domain["Domain Model<br/>Pure Java"]
    App --> Port["Repository Port<br/>Domain Interface"]
    Port -. implemented by .-> Adapter["Persistence Adapter<br/>Spring / JPA"]
    Adapter --> DB[("Database")]
    Config["Spring Composition Root"] -. wires .-> App
    Config -. wires .-> Adapter
~~~

The important dependency arrow is that the application layer uses the domain model and ports. Infrastructure implements ports; the domain does not depend on infrastructure implementations.

## 2. What Is a Pure Java Domain Object?

A pure Java domain object is a class or record focused on representing domain concepts and behavior. It can use Java features such as:

- Constructors to establish valid state.
- Encapsulation to control mutation.
- `final` to restrict inheritance or protect references.
- `record` for immutable Value Objects when appropriate.
- Interfaces to describe domain contracts.
- Exceptions or result types to represent business cases.

A domain object does not need to extend `JpaRepository`, `JpaEntity`, `ApplicationContext`, or a Spring base class. It does not need `@Component` just to be usable.

For example, a `Money` Value Object:

~~~java
public record Money(BigDecimal amount, Currency currency) {
    public Money {
        Objects.requireNonNull(amount, "amount is required");
        Objects.requireNonNull(currency, "currency is required");
        int fractionDigits = currency.getDefaultFractionDigits();
        if (fractionDigits >= 0 && amount.scale() > fractionDigits) {
            throw new IllegalArgumentException("Unsupported monetary precision");
        }
    }

    public Money add(Money other) {
        requireSameCurrency(other);
        return new Money(amount.add(other.amount), currency);
    }

    public Money multiply(int quantity) {
        if (quantity < 0) {
            throw new IllegalArgumentException("quantity cannot be negative");
        }
        return new Money(amount.multiply(BigDecimal.valueOf(quantity)), currency);
    }

    private void requireSameCurrency(Money other) {
        if (!currency.equals(other.currency)) {
            throw new IllegalArgumentException("Currency mismatch");
        }
    }
}
~~~

`Money` protects its own rules: an amount and currency are required, and different currencies cannot be added together. It does not need a Spring bean because it is a value created and used as part of the domain model.

The example above uses a simple precision rule for illustration. Real systems need to explicitly define rounding modes, currency precision, and permitted business operations.

## 3. Entities and Aggregates Created Along Business Lifecycles

Entities have identity and lifecycle. An Aggregate Root controls changes to protect invariants inside the Aggregate.

~~~java
public record OrderId(UUID value) {
    public OrderId {
        Objects.requireNonNull(value);
    }
}

public record CustomerId(UUID value) {
    public CustomerId {
        Objects.requireNonNull(value);
    }
}

public enum OrderStatus {
    DRAFT,
    CONFIRMED,
    CANCELLED
}
~~~

`Order` can be created via a private constructor and factory:

~~~java
public final class Order {
    private final OrderId id;
    private final CustomerId customerId;
    private final List<OrderLine> lines = new ArrayList<>();
    private Money discount;
    private OrderStatus status;

    private Order(OrderId id, CustomerId customerId) {
        this.id = Objects.requireNonNull(id);
        this.customerId = Objects.requireNonNull(customerId);
        this.status = OrderStatus.DRAFT;
    }

    public static Order create(OrderId id, CustomerId customerId) {
        return new Order(id, customerId);
    }

    public void addLine(OrderLine line) {
        requireDraft();
        lines.add(Objects.requireNonNull(line));
    }

    public void confirm(Money discount) {
        requireDraft();
        if (lines.isEmpty()) {
            throw new OrderMustContainAtLeastOneLine();
        }
        this.discount = Objects.requireNonNull(discount);
        status = OrderStatus.CONFIRMED;
    }

    public void cancel() {
        if (status == OrderStatus.CANCELLED) {
            return;
        }
        if (status == OrderStatus.CONFIRMED) {
            throw new ConfirmedOrderRequiresCancellationPolicy();
        }
        status = OrderStatus.CANCELLED;
    }

    public OrderId id() {
        return id;
    }

    public CustomerId customerId() {
        return customerId;
    }

    public List<OrderLine> lines() {
        return List.copyOf(lines);
    }

    public OrderStatus status() {
        return status;
    }

    public Money discount() {
        return discount;
    }

    private void requireDraft() {
        if (status != OrderStatus.DRAFT) {
            throw new OrderCannotBeChanged(status);
        }
    }
}
~~~

`Order` exposes no public setters for `status` or its collection. The application service asks the Aggregate to perform behavior; the Aggregate checks conditions itself. This object is typically created while handling a command and discarded from memory once the use case completes. There is no need to register each `Order` as a Spring singleton bean.

Classes such as `OrderLine`, `OrderMustContainAtLeastOneLine`, `ConfirmedOrderRequiresCancellationPolicy`, and `OrderCannotBeChanged` are separately defined domain types. The code is kept concise to focus on the boundary between domain objects and Spring.

## 4. Creating Domain Objects via Constructors or Factories

Domain objects are typically created by:

- Constructors when creation is simple and parameters are sufficient to ensure valid state.
- Static factories when a business name clarifies intent, such as `Order.create()` or `Money.of()`.
- Factory objects when creation requires multiple rules, external data, or implementation selection.
- Reconstitution when reconstructing an Aggregate from persistence or an event stream.

Example:

~~~java
public final class OrderFactory {
    private final OrderIdGenerator idGenerator;

    public OrderFactory(OrderIdGenerator idGenerator) {
        this.idGenerator = Objects.requireNonNull(idGenerator);
    }

    public Order createFor(CustomerId customerId) {
        return Order.create(idGenerator.nextId(), customerId);
    }
}
~~~

The factory above is pure Java. If an implementation generating IDs from UUIDs or another service is needed, Spring can wire that implementation into the factory. The domain object does not need to call `ApplicationContext.getBean()` to look up dependencies itself.

When reconstructing a stored Aggregate, there should be a dedicated factory or reconstitution method. Do not expose public setters just so an ORM or application service can arbitrarily assign every field.

## 5. Domain Services Can Also Be Pure Java

A rule that has domain meaning but does not naturally belong to a single Entity or Value Object can be expressed by a Domain Service.

For example, order pricing calculation may use a discount policy:

~~~java
public interface DiscountPolicy {
    Money discountFor(Order order);
}

public final class OrderPricingService {
    private final DiscountPolicy discountPolicy;

    public OrderPricingService(DiscountPolicy discountPolicy) {
        this.discountPolicy = Objects.requireNonNull(discountPolicy);
    }

    public Money calculateDiscount(Order order) {
        return discountPolicy.discountFor(order);
    }
}
~~~

`OrderPricingService` needs no Spring annotations. It is a Java object receiving dependencies via constructor and executing rules. It can be instantiated directly in unit tests or registered as a bean if the application needs to share an implementation.

Do not turn every calculation into a Domain Service. If a rule naturally belongs to `Money`, `OrderLine`, or `Order`, place the behavior on that object. A Domain Service fits when behavior involves multiple objects or expresses an independent domain rule.

## 6. Repository Ports Belong to the Domain Model

A Repository describes how application/domain loads and saves Aggregates without depending on a specific database.

~~~java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}
~~~

This is a pure Java interface. It does not extend `JpaRepository` and does not use Spring Data annotations. The domain/application layer knows only the contract for working with `Order`.

The implementation may use JPA, JDBC, or another data store. Translating between domain objects and persistence records belongs to the adapter.

Whether the repository interface resides in `domain` or `application` depends on the project's module organization and dependency rules. What matters is that the contract needed by the use case is not forced to depend on persistence details.

## 7. Application Services Are Typically Managed by Spring

An Application Service orchestrates a use case:

1. Receives a command.
2. Loads the Aggregate via repository.
3. Invokes domain behavior.
4. Saves changes.
5. Coordinates other ports if necessary.

This is an appropriate candidate for Spring management with `@Service`:

~~~java
@Service
public class ConfirmOrderHandler {
    private final OrderRepository orders;
    private final OrderPricingService pricing;

    public ConfirmOrderHandler(
        OrderRepository orders,
        OrderPricingService pricing
    ) {
        this.orders = Objects.requireNonNull(orders);
        this.pricing = Objects.requireNonNull(pricing);
    }

    @Transactional
    public void handle(ConfirmOrder command) {
        Order order = orders.findById(command.orderId())
            .orElseThrow(() -> new OrderNotFound(command.orderId()));

        Money discount = pricing.calculateDiscount(order);
        order.confirm(discount);
        orders.save(order);
    }
}
~~~

`@Service` indicates this is a Spring-managed application component. `@Transactional` defines the transaction boundary for the use case. `Order` remains pure Java; Spring does not need to create beans for individual `Order` instances.

The example omits applying the discount to the total amount in order to focus on structure. A real application should incorporate pricing results into the `Order` model according to proper rules rather than ignoring the result or computing it twice.

Application services should keep request state in local variables. Spring beans are singletons by default; do not store `currentOrder`, `currentUser`, or single-request data in mutable handler fields.

## 8. Dependency Injection via Constructor

Spring Dependency Injection (DI) supplies the dependencies a bean needs. Constructor injection makes required dependencies explicit and prevents objects from being created in an incomplete state missing dependencies.

~~~java
@Service
public class SubmitOrderHandler {
    private final OrderRepository orders;
    private final CustomerEligibilityQuery customerEligibility;
    private final Clock clock;

    public SubmitOrderHandler(
        OrderRepository orders,
        CustomerEligibilityQuery customerEligibility,
        Clock clock
    ) {
        this.orders = Objects.requireNonNull(orders);
        this.customerEligibility = Objects.requireNonNull(customerEligibility);
        this.clock = Objects.requireNonNull(clock);
    }
}
~~~

Benefits of constructor injection:

- Required dependencies are visible right on the constructor.
- Fields can be `final`.
- Unit tests can easily pass fakes or stubs.
- No reflection or setters are needed to finish constructing the object after instantiation.
- The dependency graph is easy to read and cycles are easy to spot.

Field injection tends to hide dependencies and makes classes harder to instantiate standalone. Setter injection is better suited for genuinely optional dependencies or post-construction configuration changes, not as the default for core dependencies.

## 9. Spring Composition Root Wires Implementations

The Composition Root is where the application decides which implementation to use for each interface. In Spring, this can be done with component scanning or Java configuration.

Example of explicit configuration:

~~~java
@Configuration
public class DomainConfiguration {
    @Bean
    Clock applicationClock() {
        return Clock.systemUTC();
    }

    @Bean
    DiscountPolicy discountPolicy() {
        return new StandardDiscountPolicy();
    }

    @Bean
    OrderPricingService orderPricingService(DiscountPolicy policy) {
        return new OrderPricingService(policy);
    }
}
~~~

Spring creates `DiscountPolicy` and `OrderPricingService` and supplies them to beans that need them. `OrderPricingService` still does not depend on Spring; annotations appear only in the wiring configuration.

Implementations can be swapped using profiles or environment-specific configuration, though the selection must remain explicit. Do not let domain objects check environment variables themselves or look up beans.

## 10. Component Scanning and Java Configuration

Spring supports two common approaches:

| Approach | Example | When Appropriate |
| --- | --- | --- |
| Component scanning | @Service, @Repository, @Component | Application components or adapters with a clear bean lifecycle |
| Java configuration | @Configuration, @Bean | Creating beans from unannotated classes, selecting implementations, or configuring dependencies explicitly |

You can use `@Service` for application handlers, `@Repository` for persistence adapters, and `@Configuration` to wire domain services. There is no need to annotate every class in the `domain` package with Spring annotations.

A practical rule of thumb:

- Domain Entity/Value Object: created with constructors/factories.
- Application Service: usually a Spring bean.
- Infrastructure Adapter: usually a Spring bean.
- Domain Service: pure Java; register as a bean when dependencies or sharing are needed.
- Value Object: created by value, not managed by the container.

## 11. Domain Objects Are Not Spring Singleton Beans

A Spring singleton means a single bean instance is shared across the `ApplicationContext`. Entities/Value Objects typically carry identity or values belonging to a specific transaction, Aggregate, or request.

If an `Order` were registered as a singleton bean, multiple requests could accidentally share the same order state. That violates the business lifecycle and causes race conditions.

Do not do this:

~~~java
@Component
public class CurrentOrder {
    private Order order;
}
~~~

The class above holds mutable business data in a shared bean. One request can overwrite another request's order. If session state or user data needs to be stored, use mechanisms suited to the proper scope and persistence, not by turning Aggregates into singletons.

Conversely, stateless application services can be singletons:

~~~java
@Service
public class OrderQueryHandler {
    private final OrderRepository orders;

    public OrderQueryHandler(OrderRepository orders) {
        this.orders = orders;
    }
}
~~~

The handler holds only immutable dependencies, and processing data lives in method-local variables.

## 12. Persistence Adapters Translate Between Domain Model and ORM Model

If domain objects carry no JPA annotations, infrastructure adapters handle mapping.

Repository implementation:

~~~java
@Repository
public class JpaOrderRepository implements OrderRepository {
    private final SpringDataOrderRepository dataRepository;
    private final OrderMapper mapper;

    public JpaOrderRepository(
        SpringDataOrderRepository dataRepository,
        OrderMapper mapper
    ) {
        this.dataRepository = dataRepository;
        this.mapper = mapper;
    }

    @Override
    public Optional<Order> findById(OrderId id) {
        return dataRepository.findById(id.value())
            .map(mapper::toDomain);
    }

    @Override
    public void save(Order order) {
        OrderRecord record = mapper.toRecord(order);
        dataRepository.save(record);
    }
}
~~~

Spring Data repository and persistence record belong to infrastructure:

~~~java
interface SpringDataOrderRepository
        extends JpaRepository<OrderRecord, UUID> {
}

@Entity
@Table(name = "orders")
class OrderRecord {
    @Id
    UUID id;

    @Column(nullable = false)
    String status;

    protected OrderRecord() {}
}
~~~

`OrderRecord` is the storage model. It can contain JPA annotations and a database-friendly structure. `Order` retains domain language and business behavior. The mapper handles converting between the two representations.

The example only illustrates the boundary; a real mapper must handle `OrderLine`, `Money`, IDs, versions, legacy data, and invariants when reconstituting the Aggregate.

## 13. Transaction Boundaries Should Live in the Application Layer

A use case is typically the unit of transaction coordination. Spring can manage transactions using `@Transactional` on an application service or a dedicated orchestration method.

~~~java
@Service
public class CancelOrderHandler {
    private final OrderRepository orders;

    public CancelOrderHandler(OrderRepository orders) {
        this.orders = orders;
    }

    @Transactional
    public void handle(CancelOrder command) {
        Order order = orders.findById(command.orderId())
            .orElseThrow(() -> new OrderNotFound(command.orderId()));

        order.cancel();
        orders.save(order);
    }
}
~~~

The domain method `cancel()` checks business rules; the application service defines the transaction and coordinates the repository. The domain model does not need to call `TransactionManager` or open transactions.

Note that Spring typically applies `@Transactional` via proxies. Self-invocation within the same bean may bypass the proxy, so the annotation will not be applied as expected. Design transaction boundaries on methods called from outside the bean or use an appropriate transaction management mechanism.

Do not place transactions on every getter or every domain method. Transactions wrap use cases and persistence operations, while domain methods focus on rules.

## 14. Do Not Inject Spring Repositories into Entities

An Entity should not call a repository itself to load other objects:

~~~java
// Avoid: Entity depends on Spring Data or Application Service.
public void confirm(CustomerRepository customers) {
    Customer customer = customers.findById(customerId).orElseThrow();
    // ...
}
~~~

The Entity now knows how to access infrastructure, becomes hard to test in isolation, and can trigger hidden queries inside domain behavior.

Instead, the application service loads required facts and invokes domain behavior:

The example below assumes the handler has been constructor-injected with `orders`, `pricing`, and `customerEligibilityQuery`.

~~~java
public void handle(ConfirmOrder command) {
    CustomerEligibility eligibility =
        customerEligibilityQuery.check(command.customerId());

    if (!eligibility.canPlaceOrder()) {
        throw new CustomerNotEligible();
    }

    Order order = orders.findById(command.orderId())
        .orElseThrow(() -> new OrderNotFound(command.orderId()));

    Money discount = pricing.calculateDiscount(order);
    order.confirm(discount);
    orders.save(order);
}
~~~

If a rule needs data from another context, the application service can use a query port and pass the result as a domain fact. For rules requiring atomic protection within the same Aggregate, do not rely on stale external data while ignoring consistency design.

## 15. Do Not Use ApplicationContext as a Service Locator

An anti-pattern is dynamically pulling dependencies from the container inside domain objects:

~~~java
public class Order {
    public void confirm() {
        DiscountPolicy policy =
            ApplicationContextProvider.getBean(DiscountPolicy.class);
        // ...
    }
}
~~~

This hides dependencies and prevents `Order` from being instantiated and tested independently. It also inverts responsibility: the domain object searches for services instead of application composition providing what is needed.

Pass dependencies via constructor to services or let the application service coordinate:

~~~java
OrderPricingService pricing = new OrderPricingService(discountPolicy);
Money discount = pricing.calculateDiscount(order);
~~~

Service Locator occasionally appears in frameworks or legacy code, but it should not be the default mechanism for domain models to obtain dependencies.

## 16. Testing the Domain Model Without Booting Spring

A major advantage of pure Java is that domain unit tests run fast and focus on behavior:

~~~java
class OrderTest {
    @Test
    void cannotConfirmAnEmptyOrder() {
        Order order = Order.create(
            new OrderId(UUID.randomUUID()),
            new CustomerId(UUID.randomUUID())
        );

        assertThrows(
            OrderMustContainAtLeastOneLine.class,
            () -> order.confirm(new Money(
                BigDecimal.ZERO,
                Currency.getInstance("VND")
            ))
        );
    }
}
~~~

The test does not need `@SpringBootTest`, a database, or an application context. It verifies the rule: an order without line items cannot be confirmed.

Domain Services can also be tested using constructor injection:

~~~java
class OrderPricingServiceTest {
    @Test
    void delegatesDiscountCalculationToPolicy() {
        DiscountPolicy policy = order -> Money.zero(Currency.getInstance("VND"));
        OrderPricingService pricing = new OrderPricingService(policy);

        Money result = pricing.calculateDiscount(sampleOrder());

        assertEquals(Money.zero(Currency.getInstance("VND")), result);
    }
}
~~~

`Money.zero()` and `sampleOrder()` are hypothetical test helpers. In real code, fake policies or mocks can be used if they clarify the behavior under test.

## 17. Testing Application Services and Spring Wiring

Application services can be tested at multiple levels:

- Unit test: instantiate the handler directly and pass a fake repository, fake clock, or stub ports.
- Spring context test: verify component scanning and bean wiring.
- Integration test: verify transactions, JPA mapping, and repository adapters against a test database.
- API test: verify request/response handling and error mapping.

There is no need to use `@SpringBootTest` for every test. Start Spring only when what needs verification genuinely depends on the container, proxies, transactions, or configuration.

Example handler unit test:

~~~java
class ConfirmOrderHandlerTest {
    @Test
    void confirmsAnExistingOrder() {
        InMemoryOrderRepository repository = new InMemoryOrderRepository();
        Order order = sampleDraftOrder();
        repository.save(order);

        OrderPricingService pricing =
            new OrderPricingService(order -> Money.zero(Currency.getInstance("VND")));
        ConfirmOrderHandler handler =
            new ConfirmOrderHandler(repository, pricing);

        handler.handle(new ConfirmOrder(order.id()));

        assertEquals(
            OrderStatus.CONFIRMED,
            repository.findById(order.id()).orElseThrow().status()
        );
    }
}
~~~

This test assumes the handler does not depend on proxies to verify basic orchestration logic; transaction behavior must be verified via integration tests with Spring and a database.

## 18. Organizing Packages by Architectural Boundaries

A reference structure:

~~~text
order/
├── domain/
│   ├── model/
│   │   ├── Order.java
│   │   ├── OrderLine.java
│   │   ├── OrderId.java
│   │   └── Money.java
│   ├── service/
│   │   └── OrderPricingService.java
│   └── port/
│       └── OrderRepository.java
├── application/
│   ├── ConfirmOrderHandler.java
│   └── command/
│       └── ConfirmOrder.java
└── infrastructure/
    ├── configuration/
    │   └── DomainConfiguration.java
    └── persistence/
        ├── JpaOrderRepository.java
        ├── SpringDataOrderRepository.java
        ├── OrderRecord.java
        └── OrderMapper.java
~~~

Packages are not a rigid formula. Small projects can organize more simply; modular monolith projects can place each bounded context in its own module. What matters is that `domain` does not import Spring/JPA and `application` does not depend directly on infrastructure implementations.

## 19. Module Boundaries and Dependency Direction

A generally appropriate dependency direction:

~~~mermaid
flowchart LR
    API["Inbound Adapter<br/>Controller / Consumer"] --> APP["Application"]
    APP --> DOMAIN["Domain"]
    INFRA["Infrastructure<br/>Persistence / External API"] --> DOMAIN
    CONFIG["Composition Root"] --> APP
    CONFIG --> INFRA
~~~

Infrastructure implements interfaces defined by inner layers. The composition root is where both interfaces and implementations are known so they can be wired together.

If the domain module imports `org.springframework.*`, `jakarta.persistence.*`, or Spring Data merely to execute business behavior, the boundary has leaked. Some projects accept ORM annotations in the domain to reduce mapping; that is a separate trade-off. When targeting a pure Java domain model, keep frameworks in the adapter and composition layers.

## 20. Does a Domain Service Need to Be Registered as a Spring Bean?

Not always. Three common cases exist:

1. A Domain Service with no dependencies and no state: can be created directly or used safely as a shared object.
2. A Domain Service depending on a policy or port: can be wired via constructor and registered with `@Bean`.
3. A rule that is actually Entity/Value Object behavior: move the behavior onto the object owning the data instead of creating a service just to call getters and compute.

If a domain service is registered as a singleton, it must be stateless or hold only thread-safe shared dependencies. Do not store data belonging to a specific `Order` in mutable fields.

Example:

~~~java
@Configuration
class PricingConfiguration {
    @Bean
    OrderPricingService orderPricingService(DiscountPolicy policy) {
        return new OrderPricingService(policy);
    }
}
~~~

`OrderPricingService` does not need to know it is managed by Spring. It simply receives dependencies through its constructor.

## 21. Handling Domain Events Without Coupling Domain to Spring

The domain model can create Domain Events in pure Java:

~~~java
public record OrderConfirmed(
    OrderId orderId,
    Instant occurredAt
) {}
~~~

An Aggregate can collect raised events in an internal collection and provide a way for the application/persistence adapter to retrieve them. The application layer or infrastructure is then responsible for saving events within the transaction, writing to an outbox, or publishing after commit.

Do not call `ApplicationEventPublisher`, `KafkaTemplate`, or a message broker directly from an Entity. Those components belong to infrastructure. The domain merely expresses business events; adapters decide how to deliver them.

With Spring, application events or transactional event listeners can be used for some in-process cases. When database changes and messages must be persisted consistently, consider a transactional outbox rather than assuming post-commit publishing always succeeds.

## 22. Common Mistakes When Combining DDD and Spring

**Annotating every domain class with `@Component`.** Entities/Value Objects are not shared services. Create them along business lifecycles using constructors/factories.

**Letting Entities call repositories or `ApplicationContext`.** Infrastructure dependencies are hidden inside the domain. Let application services load facts and invoke behavior.

**Using field injection by default.** Dependencies are unclear and testing is harder. Prefer constructor injection.

**Putting request state into singleton services.** This can cause data leaks across requests. Keep handlers stateless and use local variables.

**Putting transactions in Entities.** Domain objects do not manage transaction managers. Application services define transaction boundaries.

**Making the domain depend on Spring Data/JPA.** The model becomes hard to run standalone and gets shaped by the ORM. Use repository ports and adapters when you need to keep the domain pure.

**Passing persistence records through application/API layers.** Application contracts become coupled to the schema. Convert to appropriate domain objects or DTOs.

**Using Service Locator.** Dependencies are hidden and hard to test. Wire them in the composition root.

**Booting all of Spring for domain unit tests.** Tests become slow and mix responsibilities. Test the domain directly; use Spring integration tests for wiring/transactions.

**Creating too many abstractions.** Do not add factories, services, and interfaces if they do not express real boundaries or variation. Keep the design proportional.

## 23. Workflow for Wiring a Use Case

1. **Identify domain behavior:** describe the rules and invariants the use case must protect.
2. **Create pure Java domain objects:** use Entities, Value Objects, and appropriate factories.
3. **Define required ports:** such as repositories, clocks, or query contracts.
4. **Write the application service:** orchestrate commands, load Aggregates, invoke behavior, and save results.
5. **Choose transaction boundaries:** place `@Transactional` on the application use case or appropriate orchestration adapter.
6. **Implement infrastructure adapters:** connect JPA/database/APIs and map back to the domain.
7. **Wire in the Spring composition root:** via component scanning or `@Configuration`/`@Bean`.
8. **Test the domain independently:** verify behavior and invariants without Spring.
9. **Test wiring and persistence:** verify beans, proxies, transactions, and mappings work.
10. **Review dependency direction:** ensure domain does not depend on frameworks or adapters.

## 24. Review Checklist

- Can Entities and Value Objects be created in pure Java?
- Do constructors/factories guarantee valid state?
- Does the Aggregate Root control mutations of child Entities?
- Do Domain Services genuinely express independent domain rules?
- Does the domain model avoid importing Spring, Spring Data, and ORM packages?
- Do repository ports describe Aggregate needs rather than per-table CRUD?
- Do application services orchestrate use cases and keep request state in local variables?
- Are required dependencies passed via constructors?
- Do infrastructure adapters translate persistence models to domain models?
- Does the Spring composition root select implementations explicitly?
- Do transaction boundaries wrap use cases appropriately?
- Do domain unit tests run without starting Spring?
- Are there integration tests for wiring, transactions, and persistence?
- Are domain objects unnecessarily registered as singleton beans?

## 25. Key Principle to Remember

Pure Java domain objects let you express Entities, Value Objects, Aggregates, and Domain Services in the business language, with constructors, factories, and behaviors that protect invariants themselves. Spring takes care of wiring application components, providing dependencies, managing transactions, and connecting infrastructure adapters.

Let Spring manage application services and adapters that have appropriate bean lifecycles; create Aggregates per use case using constructors or factories. Use constructor injection, repository ports, and a composition root to keep dependencies explicit. When the domain model can run and be tested independently of Spring, the team can leverage the framework while keeping the business model understandable, adaptable, and cleanly bounded.

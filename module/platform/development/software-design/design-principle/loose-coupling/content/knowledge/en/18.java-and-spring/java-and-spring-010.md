# Limiting Dependencies on Framework Annotations and APIs

## Objectives

Java and Spring provide many utilities for building applications: dependency injection, transaction management, web endpoints, persistence, validation, serialization, and configuration. Annotations such as @Service, @Transactional, @Entity, and @RestController reduce boilerplate, yet they are also a form of dependency. When framework annotations and APIs appear throughout domain models, application contracts, and business logic, the design can become locked into a specific technology.

The goal is not to ban all annotations. The goal is to place framework dependencies where they serve explicit integration and wiring—typically the composition root, adapters, and transport layers. The domain and application contracts should express the rules, data, and capabilities the system needs without forcing consumers to understand how Spring instantiates or manages them.

After this lesson, you can identify framework annotations and APIs leaking across module boundaries; distinguish domain, application, adapter, and composition root responsibilities; keep domain models independent of Spring; place web, persistence, validation, and transaction annotations in the right spots; use constructor injection and ports/adapters; test business logic without a Spring context; and evaluate pragmatic exceptions without creating unnecessary abstractions.

## 1. Annotations Are Also Dependencies

Annotations look like metadata, yet frameworks read them to decide how to instantiate, proxy, serialize, validate, or persist objects. When a class uses Spring annotations, it depends on Spring at compile time or runtime.

~~~java
@Service
@Transactional
public class OrderService {
    // Business rules and persistence calls
}
~~~

This class depends on Spring to be discovered as a bean and wrapped in a transaction proxy. If it is an application service in a Spring application, that choice can be pragmatic. However, if logic inside also directly accesses ApplicationContext, Environment, JdbcTemplate, or Spring Data types, coupling has spread deeper than annotations.

Distinguish three cases:

- **Intentional dependency:** a class at the integration edge needs the framework to accept HTTP requests, map entities, or configure beans.
- **Cross-layer dependency:** domain objects or business rules import Spring types, extend framework classes, or rely on framework lifecycles.
- **Hidden dependency:** a class pulls beans from the container, reads global context, or calls static APIs so dependencies do not appear in constructors.

A single annotation does not automatically make a design bad. Evaluate its location, the class's role, and the cost of change.

## 2. Separating Layers in a Java/Spring Application

A common organization divides the application into areas of responsibility:

~~~mermaid
flowchart TD
    W[Web adapter: Controller, DTO, validation] --> A[Application: use cases and ports]
    A --> D[Domain: entities, value objects, policies]
    A --> P[Outbound ports]
    P --> R[Adapters: JPA, HTTP clients, messaging]
    C[Composition root: Spring configuration] -. wires .-> W
    C -. wires .-> A
    C -. wires .-> R
~~~

- **Domain:** business models and rules; should use plain Java whenever possible.
- **Application:** orchestrates use cases and defines the ports use cases need.
- **Adapter:** converts between application contracts and external technologies such as HTTP, JPA, brokers, or filesystems.
- **Composition root:** creates and wires implementations, typically using Spring configuration and dependency injection.
- **Web boundary:** receives requests, validates formats, maps DTOs, and returns responses.

The diagram does not force every project to have multiple separate modules or packages. It helps determine dependency direction: the framework can govern how adapters are created, yet domain rules do not need to know Spring exists.

## 3. Keeping the Domain Model Independent of Spring

The domain model represents business concepts and invariants. It should not require a Spring container to instantiate or execute.

~~~java
public final class Order {
    private final OrderId id;
    private final List<OrderLine> lines;
    private OrderStatus status;

    public Order(OrderId id, List<OrderLine> lines) {
        if (lines.isEmpty()) {
            throw new IllegalArgumentException("Order must contain a line");
        }
        this.id = id;
        this.lines = List.copyOf(lines);
        this.status = OrderStatus.DRAFT;
    }

    public void place() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException("Only draft orders can be placed");
        }
        status = OrderStatus.PLACED;
    }

    public OrderId id() {
        return id;
    }
}
~~~

This class needs no @Component, @Autowired, @Entity, or ApplicationContext. It can be instantiated directly in unit tests and enforce business invariants even if the application changes frameworks.

Signs the domain is dictated by a framework:

- Entities extend a framework base class just to get IDs or lifecycles.
- Constructors are constrained because the ORM requires a specific instantiation form.
- Business rules run inside callbacks such as PrePersist or PostLoad.
- Domain objects invoke repositories by fetching beans from the container.
- Value objects require serialization or validation annotations to preserve invariants.
- Unit tests must start a Spring context just to verify a simple rule.

Not every project needs a rich domain model. For simple CRUD, using JPA entities as application models can be reasonable. When business logic requires independence, consider separating the domain model from persistence mapping instead of letting the ORM dictate domain structure.

## 4. Separating JPA Entities from Domain Entities When Practically Beneficial

JPA provides annotations such as Entity, Id, Column, OneToMany and requires mapping under persistence rules. If a domain object uses these annotations directly, it must obey ORM constraints.

A separate persistence model can be used:

~~~java
@Entity
@Table(name = "orders")
class OrderJpaEntity {
    @Id
    private UUID id;

    @Enumerated(EnumType.STRING)
    private OrderStatus status;

    protected OrderJpaEntity() {}

    static OrderJpaEntity fromDomain(Order order) {
        OrderJpaEntity entity = new OrderJpaEntity();
        entity.id = order.id().value();
        entity.status = order.status();
        return entity;
    }

    Order toDomain() {
        return Order.restore(new OrderId(id), status);
    }
}
~~~

The storage adapter maps between the two models:

~~~java
@Repository
final class JpaOrderRepository implements OrderRepository {
    private final SpringDataOrderRepository data;

    JpaOrderRepository(SpringDataOrderRepository data) {
        this.data = data;
    }

    @Override
    public Optional<Order> findById(OrderId id) {
        return data.findById(id.value()).map(OrderJpaEntity::toDomain);
    }

    @Override
    public void save(Order order) {
        data.save(OrderJpaEntity.fromDomain(order));
    }
}
~~~

The contract belongs to the application:

~~~java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}
~~~

The application service knows only OrderRepository, not JpaRepository, EntityManager, or persistence entities.

Separation carries costs in mapping, extra classes, and potentially complex relationship handling. It fits when the domain has important rules, persistence schemas change frequently, multiple adapters share the same model, or the domain needs independent testing. For small CRUD applications, the benefits may not outweigh the cost.

## 5. Placing Spring Annotations in Adapters and the Composition Root

Annotations usually have natural homes at the edge of the application:

| Annotation/API | Usually appropriate location | Reason |
|---|---|---|
| @RestController, @RequestMapping | Web adapter | Binds HTTP endpoints to controllers |
| @RequestBody, @PathVariable | Web adapter | Maps protocol details to requests |
| @Entity, @Table, @Column | Persistence adapter | Maps stored data |
| @Repository | Persistence adapter | Registers adapter with the container |
| @Component, @Configuration, @Bean | Composition root or adapter | Creates and wires implementations |
| @KafkaListener | Messaging adapter | Receives messages from a broker |
| @Scheduled | Adapter/job boundary | Triggers scheduled tasks |
| @Validated | Data-receiving boundary | Checks inputs per contract |
| @Transactional | Use case boundary or suitable adapter | Defines transaction scope |

A controller can use Spring without making the domain depend on Spring:

~~~java
@RestController
@RequestMapping("/orders")
final class OrderController {
    private final PlaceOrderUseCase placeOrder;

    OrderController(PlaceOrderUseCase placeOrder) {
        this.placeOrder = placeOrder;
    }

    @PostMapping
    OrderResponse place(@Valid @RequestBody PlaceOrderRequest request) {
        OrderResult result = placeOrder.execute(
            new PlaceOrderCommand(request.customerId(), request.lines())
        );
        return OrderResponse.from(result);
    }
}
~~~

The controller converts HTTP requests into application commands. It contains no pricing calculations or order state transition rules.

The key point is dependency direction: the application does not need to import org.springframework merely because the web adapter is implemented with Spring.

## 6. Using Constructor Injection and Ports Instead of Service Locator

Constructor injection makes dependencies explicit:

~~~java
@Service
final class PlaceOrderService implements PlaceOrderUseCase {
    private final OrderRepository orders;
    private final PaymentPort payments;

    PlaceOrderService(OrderRepository orders, PaymentPort payments) {
        this.orders = orders;
        this.payments = payments;
    }

    @Override
    public OrderResult execute(PlaceOrderCommand command) {
        // Coordinate domain behavior and outbound ports
        return null;
    }
}
~~~

Spring can instantiate implementations and pass them to the constructor. The application service does not need to look up beans itself:

~~~java
// Avoid hiding dependencies inside the use case
final class PlaceOrderService {
    OrderResult execute(PlaceOrderCommand command) {
        PaymentPort payments =
            ApplicationContextProvider.getBean(PaymentPort.class);
        return null;
    }
}
~~~

Service Locators hide dependencies, force tests to configure containers or global state, and make reading constructors insufficient to know what a class needs.

A port should express the capability the application needs, not copy an entire framework API. PaymentPort should not return ResponseEntity, WebClientResponseException, or payment SDK request types when those are not business language.

## 7. Being Careful with Framework APIs in Business Signatures

When framework types appear in public signatures of the application or domain, consumers get pulled into the framework.

Example of an unnecessary dependency:

~~~java
public interface OrderUseCase {
    ResponseEntity<OrderDto> place(HttpServletRequest request);
}
~~~

The use case should not know HTTP statuses, headers, or servlet requests. Instead:

~~~java
public interface PlaceOrderUseCase {
    OrderResult execute(PlaceOrderCommand command);
}
~~~

The web adapter is responsible for converting OrderResult into an HTTP response:

~~~java
ResponseEntity<OrderResponse> toHttp(OrderResult result) {
    return switch (result) {
        case OrderAccepted accepted ->
            ResponseEntity.status(201).body(
                OrderResponse.from(accepted.order())
            );
        case OrderRejected rejected ->
            ResponseEntity.unprocessableEntity().body(
                OrderResponse.rejected(rejected.reason())
            );
    };
}
~~~

Similarly, application services should not return Page<Entity>, JpaSpecificationExecutor, MultipartFile, or WebClient if the use case only needs a neutral contract. Small application types like PageRequest, PageResult, UploadContent, or OrderResult can be defined, and adapters convert to framework types.

There is no need to wrap every standard Java type. List, Optional, UUID, Instant, and common data types do not generally create framework coupling.

## 8. Placing Validation at the Right Boundary

Spring Validation and Jakarta Bean Validation provide annotations like NotNull, NotBlank, Size, or Valid. They are helpful for checking input structure at the HTTP boundary.

~~~java
public record PlaceOrderRequest(
    @NotBlank String customerId,
    @NotEmpty List<@Valid OrderLineRequest> lines
) {}
~~~

The controller receives a format-validated DTO. Afterward, the application must still enforce business rules:

~~~java
public record OrderLine(ProductId productId, int quantity) {
    public OrderLine {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
    }
}
~~~

Validation serves two distinct purposes:

- **Input structure checks:** whether fields exist, strings are blank, or formats are valid. Can live at the web boundary.
- **Business invariant protection:** quantity must be positive, paid orders cannot be cancelled under current rules. Must be guaranteed in the domain/application, even when requests bypass HTTP.

If the domain uses Bean Validation annotations, it becomes dependent on the validation API. That may be acceptable if the project deliberately adopts Jakarta Validation as a shared standard, yet core rules must never be enforced only when an adapter invokes a validator. Invariants must be protected where state is owned.

## 9. Evaluating @Transactional and Transaction Boundaries

@Transactional is a common Spring annotation and often useful on application services. It establishes a transaction boundary via Spring's proxy mechanism. However, understand its tradeoffs rather than placing the annotation arbitrarily on every method.

~~~java
@Service
final class PlaceOrderService implements PlaceOrderUseCase {
    private final OrderRepository orders;

    PlaceOrderService(OrderRepository orders) {
        this.orders = orders;
    }

    @Override
    @Transactional
    public OrderResult execute(PlaceOrderCommand command) {
        // Load, apply domain rules, and persist
        return null;
    }
}
~~~

Points to consider:

- The application service coordinates the use case, making a transaction boundary there easy to understand.
- Domain entities should not open or commit transactions.
- Repository adapters can participate in an existing transaction.
- Proxy annotations may not apply when one method calls another method internally on the same instance.
- Proxy type, visibility, and framework configuration affect how annotations are executed.
- A database transaction does not automatically span an external HTTP call or message broker.

If the goal is to make the application independent of Spring, an application-owned transaction or Unit of Work abstraction can be defined and backed by a Spring adapter. However, that abstraction also carries cost and should not be built if the application has only one implementation, needs no separate testing or substitution, and the team accepts Spring as its primary platform.

Pick a consistent boundary, document transaction assumptions, and write integration tests in adapters. Do not place @Transactional on domain objects merely for convenience when calling repositories.

## 10. Avoiding Direct Spring API Calls from Domain and Application

Certain APIs can cause coupling to spread widely:

- ApplicationContext or BeanFactory to look up beans manually.
- Environment to read configuration directly inside business rules.
- JdbcTemplate, EntityManager, or JpaRepository in the domain.
- RestTemplate or WebClient directly inside use cases.
- HttpServletRequest or ResponseEntity in application contracts.
- ApplicationEventPublisher inside domain entities.
- SecurityContextHolder so the domain resolves the current user itself.

Replace them with explicit dependencies or data passed through contracts:

| Need | How to reduce coupling |
|---|---|
| Reading business configuration | Bind configuration to a value object and pass into application |
| Getting current user | Pass ActorId or UserContext through the use case |
| Sending HTTP requests | Define a port, implement with a WebClient adapter |
| Querying database | Define a repository port, implement with a JPA/JDBC adapter |
| Publishing events | Application/domain events and a publisher adapter |
| Getting current time | Injected Clock or TimeProvider |
| Uploading files | Application content type; adapter handles MultipartFile or storage SDK |

For example, the domain does not call SecurityContextHolder. The web adapter extracts the authenticated principal and passes it as an actor:

~~~java
placeOrder.execute(
    new PlaceOrderCommand(actorId, request.lines())
);
~~~

Thus, the domain can be invoked from HTTP, message consumers, batch jobs, or tests without needing a Spring Security context.

## 11. Do Not Replace Every Annotation with an Abstraction

Reducing coupling does not mean creating interfaces for every class or wrapping every framework API in a custom layer.

An abstraction is worthwhile when:

- It protects a contract owned by the application.
- Multiple implementations or real substitutability exist.
- It isolates an SDK, framework, or infrastructure that may change independently.
- It allows testing a policy without standing up infrastructure.
- It expresses the collaboration role more clearly than the framework API.

An abstraction adds little value when:

- It merely renames a Spring class without hiding any details.
- There is only one consumer and one stable implementation in the same module.
- It copies every framework method verbatim.
- It adds configuration and mapping without reducing the scope of change.

There is no need to create StringProvider just to wrap String, or ListWrapper to avoid Java collections. Create ports when external capabilities genuinely need isolation, such as PaymentPort, OrderRepository, or NotificationPort.

## 12. Testing Without a Spring Context When Testing Pure Logic

When domain and application layers do not depend on Spring, unit tests can instantiate objects directly:

~~~java
@Test
void placingAnOrderChangesItsStatus() {
    Order order = new Order(
        new OrderId(UUID.randomUUID()),
        List.of(sampleLine())
    );

    order.place();

    assertEquals(OrderStatus.PLACED, order.status());
}
~~~

Application services can be tested with fake ports:

~~~java
@Test
void savesOrderWhenPaymentIsAuthorized() {
    InMemoryOrderRepository orders = new InMemoryOrderRepository();
    StubPaymentPort payments = StubPaymentPort.authorized();

    PlaceOrderService service = new PlaceOrderService(orders, payments);
    OrderResult result = service.execute(sampleCommand());

    assertTrue(result.accepted());
    assertEquals(1, orders.savedCount());
}
~~~

SpringBootTest is not needed to check calculations, state rules, or simple orchestration. A Spring context fits integration tests verifying wiring, transactions, serialization, validation, or bean configuration.

Testing can be split into:

- **Domain unit tests:** verify invariants and plain Java rules.
- **Application unit tests:** use fake ports to test use cases.
- **Adapter integration tests:** verify JPA, HTTP client, broker, or framework mappings.
- **Spring context tests:** confirm intentional bean wiring and configuration.
- **Architecture tests:** prevent domain/application packages from importing org.springframework if that is a project boundary.

A test forced to start the entire Spring context just to check a simple rule may indicate that the framework has leaked too deeply or that the test lives at the wrong layer.

## 13. Managing Configuration and Lifecycles at the Composition Root

The application should not read Environment or Value annotations directly in many places. Bind configuration at the edge into a typed, validated object:

~~~java
@ConfigurationProperties(prefix = "payment")
public record PaymentProperties(
    URI endpoint,
    Duration timeout,
    int maxAttempts
) {}
~~~

Spring configuration creates the adapter:

~~~java
@Configuration
@EnableConfigurationProperties(PaymentProperties.class)
class PaymentConfiguration {
    @Bean
    PaymentPort paymentPort(
        PaymentProperties properties,
        WebClient.Builder builder
    ) {
        WebClient client = builder
            .baseUrl(properties.endpoint().toString())
            .build();

        return new HttpPaymentAdapter(
            client,
            properties.timeout(),
            properties.maxAttempts()
        );
    }
}
~~~

The application receives only PaymentPort. It does not need to know the endpoint, WebClient, or how Spring binds YAML.

Lifecycles should also be managed at the edge. Connection pools, HTTP clients, schedulers, and listeners may need startup/shutdown hooks aligned with the framework lifecycle. Domain objects should not open sockets, spawn threads, or register global listeners themselves.

## 14. Step-by-Step Reduction of Framework Coupling in Existing Code

You do not need to decouple the entire application at once. Progress boundary by boundary:

1. **Find framework types in signatures:** scan for Spring, servlet, JPA, Hibernate, WebClient packages and annotations in domain/application.
2. **Identify class roles:** controller, use case, domain policy, persistence adapter, or configuration.
3. **Extract pure logic:** move business rules out of controllers, entity callbacks, or repository implementations.
4. **Define consumer-side contracts:** create small ports for capabilities the application needs.
5. **Create adapters:** translate framework APIs to neutral contracts.
6. **Move wiring to the composition root:** use constructor injection and Spring configuration.
7. **Separate persistence models if beneficial:** map between JPA entities and domain objects.
8. **Test at the right layer:** domain/application unit tests and adapter integration tests.
9. **Reduce leaking APIs:** replace framework types in DTOs/application contracts with appropriate types.
10. **Remove redundant abstractions:** keep only boundaries that genuinely shield against change.

For example, when moving from a controller calling a Spring Data repository directly to a use case:

~~~mermaid
flowchart TD
    A[Before: Controller] --> B[Spring Data Repository]
    C[After: Controller] --> D[PlaceOrderUseCase]
    D --> E[OrderRepository port]
    E --> F[JpaOrderRepository adapter]
    G[Spring configuration] -. wires .-> D
    G -. wires .-> F
~~~

Proceeding step by step keeps the system runnable throughout the migration and limits review scope.

## 15. Common Mistakes

**Banning every annotation in every class.** Annotations in controllers, adapters, or the composition root are normal framework integration. Evaluate boundaries and purpose.

**Putting Entity annotations on every domain object out of habit.** This can force the business model to comply with ORM constraints. Separate the persistence model when the domain needs independence.

**Using ApplicationContext as a Service Locator.** Dependencies become hidden and unit tests struggle to instantiate objects directly. Use constructor injection.

**Putting ResponseEntity or HttpServletRequest into use cases.** The application becomes coupled to the HTTP protocol. Use commands, results, and translating adapters.

**Using Transactional annotations on every method.** Transaction boundaries become unclear and may fail to trigger on self-invocation. Place boundaries by use case and understand proxy mechanics.

**Turning every annotation into a custom interface.** Unnecessary abstractions multiply classes and mappings. Only create ports when they protect meaningful capabilities or changes.

**Testing solely via SpringBootTest.** Tests are slow and faults are hard to localize if pure logic needs a container. Separate unit tests and integration tests by responsibility.

**Letting the domain fetch configuration, time, or user context from the framework.** Pass required values via constructors or commands, and use small abstractions when needed.

**Separating domain and JPA entities without clear benefit.** Double mapping increases overhead. Choose separation depth based on business complexity and persistence volatility.

## Conclusion

Framework annotations and APIs are useful implementation details, yet they should be confined to boundaries where they genuinely serve integration and wiring. Domain models should protect business rules in plain Java; the application should depend on ports and meaningful data types; adapters translate to Spring, JPA, HTTP, or messaging; and the composition root wires implementations. Evaluate each annotation by its impact on testing, change, and substitutability, while avoiding abstractions created solely to disguise framework names. This separation ensures framework upgrades or infrastructure changes propagate less into business logic.

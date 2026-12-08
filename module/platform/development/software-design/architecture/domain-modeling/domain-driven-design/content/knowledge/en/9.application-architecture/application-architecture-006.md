# Preventing the Domain Model from Directly Depending on HTTP, Databases, and Frameworks

In Domain-Driven Design (DDD), the domain model expresses the knowledge, rules, and core behavior of the business. This model needs to be protected from frequently changing technical details such as HTTP, database table structures, ORMs, and frameworks. When the domain depends directly on those details, changes in the UI, database, or technology can bleed into business rules, making testing and evolving the model difficult.

A common way to organize this is to place the domain model on the inside and have interface and infrastructure layers depend on it. HTTP controllers translate requests into use-case calls; application services orchestrate the work; the domain model executes rules; persistence adapters convert between the domain model and persistence structures. Outer layers can change without forcing the domain to know they exist.

## 1. The Problem When the Domain Model Depends on Technology

Consider an ordering application using Java, Spring, and JPA. Initially, the team creates an entity that holds both business rules and framework annotations:

```java
@Entity
@Table(name = "orders")
public class Order {
    @Id
    @GeneratedValue
    private Long id;

    @Enumerated(EnumType.STRING)
    private OrderStatus status;

    public void cancel() {
        if (status == OrderStatus.SHIPPED) {
            throw new IllegalStateException("Shipped order cannot be cancelled");
        }
        status = OrderStatus.CANCELLED;
    }
}
```

This snippet still contains a useful business rule: a shipped order cannot be cancelled. However, the `Order` class simultaneously carries the responsibility of being a JPA entity. It must obey certain persistence framework requirements, such as how identifiers, constructors, relationships, and ORM loading are declared. When the domain model depends on framework annotations and types, the team will find it hard to use that model independently in a simple test, another application, or a different storage mechanism.

Problems become clearer when concerns are mixed:

- Controllers read `HttpServletRequest`, extract headers, check sessions, and pass HTTP objects directly into the domain.
- Domain entities contain `@Entity`, `@Column`, `@ManyToOne`, table names, and database mapping rules.
- Business rules live in controllers, ORM callbacks, or a service class heavily coupled to Spring.
- The domain returns `ResponseEntity`, HTTP status codes, or DTOs designed specifically for an API.
- Entities are serialized directly to JSON, making the API contract depend on the persistence structure.
- The domain calls concrete repositories, `EntityManager`, JDBC, Redis clients, or HTTP clients directly.

These practices create unnecessary dependencies. API protocol changes can affect domain rules; schema changes can force domain edits; changing frameworks can require rewriting business logic.

### 1.1. Technical Details Change Faster Than Business Rules

HTTP, JSON, SQL, ORMs, and frameworks are ways to organize communication or deployment. They can change due to operational, performance, security, or technology-strategy needs. Rules such as "a shipped order cannot be cancelled" or "an order total cannot be negative" are usually more stable and have meaning independent of technology.

If a rule can only execute when Spring has started, a database is running, or an HTTP request exists, the domain is tied to the deployment environment. This reduces the understandability and testability of business logic.

## 2. The Principle of Dependencies Pointing Toward the Domain Model

Layered architecture, Hexagonal Architecture (Ports and Adapters), and Clean Architecture express things differently, yet emphasize the same idea: **important business policies should not depend directly on infrastructure details**.

Domain contains the business model and rules. The application layer orchestrates use cases and defines the collaborations a use case needs. Outer adapters implement communication with HTTP, databases, message brokers, file systems, or third-party services.

Overview dependency diagram:

```mermaid
flowchart TB
    HTTP[HTTP Controller / Inbound Adapter] --> APP[Application Use Case]
    CLI[CLI / Message Consumer] --> APP
    APP --> DOMAIN[Domain Model]
    APP --> PORT[Port: Repository / Gateway]
    DB[Database Adapter] -. implements .-> PORT
    EXT[External Service Adapter] -. implements .-> PORT
    CONFIG[Composition Root / Framework Wiring] --> HTTP
    CONFIG --> APP
    CONFIG --> DB
    CONFIG --> EXT
```

Solid arrows indicate usage or source-code dependency. Dashed lines indicate adapters implementing a port defined inside. The composition root is where concrete components are assembled; it knows both implementations and abstractions to configure the application.

### 2.1. Dependency Rule

The Dependency Rule requires source-code dependencies to go from outer layers to inner layers. Domain does not import HTTP frameworks, ORMs, database drivers, or external service clients. Application can depend on domain and required abstractions. Adapters depend on application or domain to translate data and perform communication.

Example of desired dependency direction:

```text
HTTP adapter ───────> Application ───────> Domain
                           │
                           └──────────────> Port
                                              ▲
Database adapter ─────────────────────────────┘
```

What matters is source-code dependency direction, not the runtime data flow. When a use case invokes `OrderRepository`, the actual repository object may be a JPA adapter injected by Spring. Calls flow outward to the adapter, but the interface called by application still belongs inside.

### 2.2. Separating Policy from Mechanism

- **Policy:** business decisions such as cancellation conditions, discount limits, valid statuses, or pricing calculations.
- **Mechanism:** how HTTP requests are received, SQL data is read, messages are sent, REST APIs are called, or transactions are started.

Policies should be expressed by the domain model or application use cases depending on the rule's scope. Mechanisms belong in adapters and infrastructure. Not every line of code has to live in domain; the goal is to keep rules with business meaning where they can be understood and verified without knowing frameworks.

## 3. Layers and Responsibilities in the Architecture

### 3.1. Domain Layer – Business Model and Rules

The domain layer holds concepts expressing the business. Depending on the model, it may include:

- **Entity:** an object with its own identity and lifecycle.
- **Value Object:** an object defined by its value, typically immutable.
- **Aggregate and Aggregate Root:** a consistency boundary for a group of domain objects.
- **Domain Service:** business behavior that does not naturally belong to a specific entity or value object.
- **Domain Event:** an event expressing something meaningful that happened in the domain.
- **Domain Policy/Specification:** a business rule or condition that can be modeled independently.
- **Repository abstraction:** a business contract for retrieving and persisting aggregates when the domain owns this concept.

Domain should not contain `HttpServletRequest`, `ResponseEntity`, `JpaRepository`, `EntityManager`, `JdbcTemplate`, `RestTemplate`, `WebClient`, or proprietary framework types. Domain should also not return HTTP status codes or JSON formats.

A plain Java entity can express rules without needing Spring or a database:

```java
public final class Order {
    private final OrderId id;
    private OrderStatus status;

    public Order(OrderId id, OrderStatus status) {
        this.id = Objects.requireNonNull(id);
        this.status = Objects.requireNonNull(status);
    }

    public void cancel() {
        if (status == OrderStatus.SHIPPED) {
            throw new OrderCannotBeCancelledException(id);
        }
        if (status == OrderStatus.CANCELLED) {
            return;
        }
        status = OrderStatus.CANCELLED;
    }

    public OrderId id() {
        return id;
    }

    public OrderStatus status() {
        return status;
    }
}
```

The class above does not know whether it was created from HTTP, read from SQL, or instantiated in a unit test. The order cancellation rule can be tested directly in Java.

### 3.2. Application Layer – Orchestrating Use Cases

The application layer describes which actions the application provides to actors or other systems. A use case typically performs these steps:

1. Receives input data already converted by an adapter.
2. Checks use-case-level conditions such as authorization or overall workflow state.
3. Loads the aggregate or needed data via a port.
4. Invokes behavior on the domain model.
5. Saves changes via a port and coordinates required collaborations.
6. Returns an application result for the adapter to convert into an appropriate response.

Application services should not become the place holding all domain rules. They orchestrate domain objects and external ports; invariants and behaviors belonging to an aggregate should reside in the domain model.

Example of a cancel-order use case:

```java
public interface CancelOrderUseCase {
    void execute(CancelOrderCommand command);
}

public record CancelOrderCommand(String orderId, String requestedBy) {}

public final class CancelOrderService implements CancelOrderUseCase {
    private final OrderRepository orderRepository;

    public CancelOrderService(OrderRepository orderRepository) {
        this.orderRepository = orderRepository;
    }

    @Override
    public void execute(CancelOrderCommand command) {
        OrderId id = OrderId.from(command.orderId());
        Order order = orderRepository.findById(id)
            .orElseThrow(() -> new OrderNotFoundException(id));

        order.cancel();
        orderRepository.save(order);
    }
}
```

`CancelOrderCommand` is use-case input data, not an HTTP request. It does not contain `HttpServletRequest`, cookies, or Spring MVC objects. If the use case needs the actor, application receives a protocol-independent identifier or actor context, then applies appropriate authorization policies.

### 3.3. Ports – Contracts for External Collaboration

Ports describe what inner layers need from the outside world. For example, if application needs to save orders, it declares a repository interface:

```java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}
```

Ports use domain data types or application data types. They should not return `JpaRepository`, `Page<Entity>`, `ResultSet`, or a specific ORM class. Thus, the use case knows only the needed capability, not how storage works.

Interface placement depends on its meaning. If a repository is a domain concept working directly with aggregates, the interface can be placed in the domain layer. If a port serves only one use case or is an application communication contract, it can be placed in the application layer. What matters is that outer adapters depend on inner contracts, rather than letting domain/application depend on implementations.

### 3.4. Adapters and Infrastructure – Communication Details

Adapters convert between inner contracts and concrete technologies. Common adapters:

- **Inbound adapter:** HTTP controller, GraphQL resolver, command-line interface, message consumer, or scheduled job. They receive input and invoke use cases.
- **Persistence adapter:** JPA, JDBC, MongoDB, Redis, or file storage. They implement repositories/ports and transform data.
- **External service adapter:** REST client, SOAP client, vendor SDK, or message producer.
- **Presentation adapter:** converts use-case results into JSON, HTML, or another communication format.

Infrastructure contains implementations and technical configuration such as connection pools, serializers, ORM mappings, HTTP clients, message brokers, and logging. These components can use frameworks because they are specifically the framework-bound parts.

## 4. Preventing HTTP from Penetrating the Domain

HTTP is a protocol at the edge of the system. The domain does not need to know whether a request arrived via `POST`, `PATCH`, which headers were present, or which response status code is returned. Controllers are responsible for translating the protocol into application calls.

### 4.1. Controllers Only Handle Translation and Dispatching

Example Spring MVC controller:

```java
@RestController
@RequestMapping("/orders")
public class OrderController {
    private final CancelOrderUseCase cancelOrder;

    public OrderController(CancelOrderUseCase cancelOrder) {
        this.cancelOrder = cancelOrder;
    }

    @PostMapping("/{orderId}/cancellation")
    public ResponseEntity<Void> cancel(@PathVariable String orderId) {
        cancelOrder.execute(new CancelOrderCommand(orderId, "api-user"));
        return ResponseEntity.noContent().build();
    }
}
```

This condensed example illustrates where translation happens; a real application must obtain the actor from configured authentication rather than hardcoding a user as shown. A controller can perform the following:

- Read path, query, header, and body values.
- Validate input format at the protocol level.
- Convert request DTOs into application commands/queries.
- Invoke the use case.
- Convert results or errors into HTTP responses.

Controllers should not enforce rules such as "a shipped order cannot be cancelled" or "only the order owner may cancel". Business rules belong to the domain; access checks may belong to application/security policies depending on organization, but should not be hardcoded to HTTP request objects.

### 4.2. Distinguishing Request DTOs, Commands, and Domain Objects

These three data types serve different purposes:

| Type | Purpose | Examples |
|---|---|---|
| HTTP request DTO | Represents the API payload | `CancelOrderRequest` with JSON fields |
| Application command | Expresses intent to execute a use case | `CancelOrderCommand` |
| Domain object | Represents business concepts and state | `Order`, `OrderId`, `OrderStatus` |

It is not necessary to create three separate classes for every endpoint. For small applications, a request DTO can be converted straight into a command if structures and lifecycles align. However, avoid letting domain depend on Spring request types or letting JSON changes alter domain rules.

### 4.3. Translating Domain Errors into HTTP Responses

The domain can throw a business exception such as `OrderCannotBeCancelledException`. Controller advice or an inbound adapter translates that exception into an HTTP status code and API error structure.

```java
@RestControllerAdvice
public class ApiExceptionHandler {
    @ExceptionHandler(OrderCannotBeCancelledException.class)
    ResponseEntity<ApiError> handleCannotCancel(
            OrderCannotBeCancelledException exception) {
        return ResponseEntity.status(HttpStatus.CONFLICT)
            .body(new ApiError("ORDER_CANNOT_BE_CANCELLED", exception.getMessage()));
    }
}

public record ApiError(String code, String message) {}
```

The domain does not need to know whether the exception is mapped to HTTP 409, HTTP 422, or an error code of another protocol. A CLI can display a message; a message consumer can log the error or send the message to a dead-letter queue according to its own policy.

## 5. Preventing Databases and ORMs from Penetrating the Domain

Databases represent data in ways suited for storage, querying, and operations. The domain model represents business rules and language. The two models may relate but do not have to be identical.

### 5.1. Repository Abstractions Inside, Implementations Outside

Application or domain declares the contract it needs:

```java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}
```

Infrastructure implements the contract using JPA:

```java
@Repository
public class JpaOrderRepositoryAdapter implements OrderRepository {
    private final SpringDataOrderRepository jpaRepository;
    private final OrderMapper mapper;

    public JpaOrderRepositoryAdapter(
            SpringDataOrderRepository jpaRepository,
            OrderMapper mapper) {
        this.jpaRepository = jpaRepository;
        this.mapper = mapper;
    }

    @Override
    public Optional<Order> findById(OrderId id) {
        return jpaRepository.findById(id.value())
            .map(mapper::toDomain);
    }

    @Override
    public void save(Order order) {
        jpaRepository.save(mapper.toPersistence(order));
    }
}
```

`SpringDataOrderRepository` is a technical Spring Data interface and appears only in the adapter. Domain/application do not know it exists.

### 5.2. Persistence Model and Domain Model

When using an ORM, a separate persistence model can be created to reflect the schema and mapping requirements:

```java
@Entity
@Table(name = "orders")
public class OrderJpaEntity {
    @Id
    private String id;

    @Column(nullable = false)
    private String status;

    protected OrderJpaEntity() {}

    public OrderJpaEntity(String id, String status) {
        this.id = id;
        this.status = status;
    }

    // getters needed for mapper
}
```

A mapper converts between the two models:

```java
public final class OrderMapper {
    public Order toDomain(OrderJpaEntity entity) {
        return new Order(
            OrderId.from(entity.getId()),
            OrderStatus.valueOf(entity.getStatus())
        );
    }

    public OrderJpaEntity toPersistence(Order order) {
        return new OrderJpaEntity(
            order.id().value(),
            order.status().name()
        );
    }
}
```

The example has only two fields to clarify conversion direction. In a real system, the mapper must handle value objects, aggregate relationships, collections, versions, and data compatibility rules completely.

Separating the persistence model from the domain model helps when the domain is complex, the schema differs significantly, the ORM imposes many constraints, or multiple data stores are needed. In return, the team must maintain mapping and ensure consistency between the two models.

Not every application needs to duplicate every entity. For a simple application, the domain model can simultaneously serve as the persistence model if ORM usage does not couple the domain to frameworks or distort the model. However, if annotations or structures must be added purely to make the ORM work, evaluate the trade-offs. Decisions should be based on complexity and change cost, not a formalistic rule.

### 5.3. Do Not Let the Domain Return Database Structures

Domain should not return `ResultSet`, `Page<OrderJpaEntity>`, `Tuple`, `Document`, or a database-specific query structure. If pagination or complex read queries are needed, application can define suitable query results or use a read adapter returning a projection tailored for the use case.

In CQRS, the read model can be optimized for queries and differ from the write model. That does not make the domain depend on the database: the read model and query adapter remain part of the solution/infrastructure, while critical write rules remain protected in the domain model.

## 6. Preventing Frameworks from Penetrating the Domain

Frameworks provide dependency injection, transactions, validation, ORM, web routing, and many utilities. They speed up implementation but should not become the language of the domain.

### 6.1. Plain Java Domain

A domain model can be written in plain Java:

- No need for `@Component`, `@Service`, `@Entity`, or framework annotations.
- Do not extend base classes merely to satisfy a container or ORM if they carry no domain meaning.
- Do not use framework exceptions, request contexts, or lifecycle callbacks as business mechanisms.
- Do not call static service locators to retrieve dependencies.
- Do not rely on framework reflection or proxies to execute core rules.

This allows the domain to be instantiated with `new`, tested rapidly, and reused across multiple adapters.

### 6.2. Dependency Injection and Composition Root

The domain does not need to look up repository implementations itself. Application receives abstractions via constructors; framework wiring outside supplies concrete implementations.

```java
@Configuration
public class OrderConfiguration {
    @Bean
    CancelOrderUseCase cancelOrderUseCase(OrderRepository repository) {
        return new CancelOrderService(repository);
    }
}
```

In a Spring application, component scanning and constructor injection can be used instead of manual configuration. Either way, the initialization site knows the implementations; domain should not call `ApplicationContext.getBean()` or look up dependencies from a container.

### 6.3. Transactions and Cross-Cutting Concerns

Transactions are an infrastructure mechanism yet often need to wrap a use case. There are a few ways to organize this:

- Use `@Transactional` on the application service if controlled coupling of the application layer to Spring is acceptable.
- Use a transaction decorator or interceptor in an outer layer to keep application services framework-independent.
- Configure transactions in the composition/infrastructure layer around use-case invocations.

What must be protected is that domain entities do not open transactions themselves, do not call `EntityManager`, and do not depend on ORM annotations to enforce invariants. Transaction boundaries should reflect consistency requirements of the use case and aggregates, not merely an HTTP request.

Concerns such as logging, tracing, metrics, and security can be handled with middleware, filters, interceptors, or decorators. If they contain real business policies, extract those policies into appropriate abstractions or services so they can be verified independently.

## 7. The Domain Model Must Own Invariants

Separating frameworks does not mean moving all logic into application services. The goal of DDD is for the domain model to express behavior and protect critical rules.

For example, if an order cannot have a negative total, that rule should be protected by a value object or aggregate when creating and mutating data. If only the controller checks it, a message consumer or batch job can bypass the rule.

```java
public record Money(BigDecimal amount, Currency currency) {
    public Money {
        Objects.requireNonNull(amount);
        Objects.requireNonNull(currency);
        if (amount.signum() < 0) {
            throw new IllegalArgumentException("Money cannot be negative");
        }
    }
}
```

In this example, `Money` protects an invariant of a value object. API-level input errors such as missing fields or malformed strings can be handled in adapters; valid monetary amount rules remain protected in the domain so every invocation path obeys them.

A way to verify logic placement:

| Question | Typical Appropriate Location |
|---|---|
| Is this value valid according to business rules? | Value Object or Entity/Aggregate |
| Can the order be cancelled in its current state? | `Order` Aggregate |
| How should the use case load the order, invoke behavior, and save the result? | Application service |
| Does the JSON have required fields in the proper format? | HTTP adapter / request validation |
| Which HTTP status maps to a domain error code? | Inbound adapter / exception handler |
| Which tables and columns store domain data? | Persistence adapter / mapper |
| How are database connections and transactions configured? | Infrastructure / transaction boundary |

Boundaries may vary by specific model, yet preserve the principle: business rules should not exist only in one interface or one storage technology.

## 8. Package and Module Organization

A layered organization can look like this:

```text
com.example.order
├── domain
│   ├── model
│   │   ├── Order.java
│   │   ├── OrderId.java
│   │   └── OrderStatus.java
│   ├── exception
│   │   └── OrderCannotBeCancelledException.java
│   └── repository
│       └── OrderRepository.java
├── application
│   ├── port
│   │   └── in
│   │       └── CancelOrderUseCase.java
│   ├── command
│   │   └── CancelOrderCommand.java
│   └── service
│       └── CancelOrderService.java
└── infrastructure
    ├── inbound
    │   └── http
    │       ├── OrderController.java
    │       └── ApiExceptionHandler.java
    ├── outbound
    │   └── persistence
    │       ├── OrderJpaEntity.java
    │       ├── SpringDataOrderRepository.java
    │       ├── JpaOrderRepositoryAdapter.java
    │       └── OrderMapper.java
    └── configuration
        └── OrderConfiguration.java
```

This is an example of organizing packages around a bounded context or business module. Some teams place ports in `application.port.out`, while others place repository abstractions in `domain.repository`; choose placement according to contract semantics and keep dependency direction consistent.

For large codebases, separate build modules can enforce dependencies at compile time:

```text
order-domain
      ▲
      │
order-application
      ▲
      │
order-infrastructure
```

If all packages sit in the same module, package conventions remain helpful though they do not prevent wrong imports. Automated architecture checks can be added to detect domain importing Spring, JPA, or HTTP packages.

## 9. Testing When the Domain Is Independent of Infrastructure

A major benefit of isolating the domain is being able to test business behavior without starting a framework or database.

### 9.1. Unit Tests for the Domain

```java
class OrderTest {
    @Test
    void shippedOrderCannotBeCancelled() {
        Order order = new Order(
            OrderId.from("ORD-100"),
            OrderStatus.SHIPPED
        );

        assertThrows(OrderCannotBeCancelledException.class, order::cancel);
        assertEquals(OrderStatus.SHIPPED, order.status());
    }
}
```

This test checks domain invariants and behavior. It needs no Spring context, mocked HTTP request, or database.

### 9.2. Unit Tests for Application Using Fake Adapters

Application services can be tested with an in-memory fake repository:

```java
final class InMemoryOrderRepository implements OrderRepository {
    private final Map<OrderId, Order> orders = new HashMap<>();

    @Override
    public Optional<Order> findById(OrderId id) {
        return Optional.ofNullable(orders.get(id));
    }

    @Override
    public void save(Order order) {
        orders.put(order.id(), order);
    }
}
```

Because it depends on an interface, the use case does not need to know whether the repository is JPA or a fake. Tests can verify that the use case orchestrates properly and invokes domain behavior.

### 9.3. Integration Tests for Adapters

Persistence adapters must be tested with an appropriate database to verify mapping, queries, transactions, and schema constraints. HTTP adapters need tests for routing, serialization, authentication, and error mapping. These tests check technological integration; they complement domain unit tests rather than replacing them.

## 10. Trade-offs to Understand

Isolating the domain from infrastructure brings independence, yet also adds boundaries and translation overhead. Do not turn the principle into creating interfaces and mappers for every class without reason.

### 10.1. When Should the Persistence Model Be Separated?

Consider separating when:

- The domain model is rich in behavior, with complex aggregates and invariants.
- Database schemas are optimized for queries or storage in structures different from the domain.
- The ORM forces constructors, setters, or relationships unsuitable for the domain.
- A domain model must be stored across multiple data sources or persistence changes frequently.
- You want the domain module to have zero persistence library dependencies.

Models can be shared when the domain is simple, the ORM does not distort the model, mapping costs outweigh benefits, and the team explicitly accepts the coupling level. Even when shared, avoid letting business logic depend on lifecycle callbacks or lazy loading in hard-to-control ways.

### 10.2. Avoid Unnecessary Abstractions

Do not create `GenericRepository<T>`, `BaseService<T>`, or an interface for every class just for the sake of "clean architecture". Ports should appear when there is a boundary to protect or an external collaboration to swap or control. An abstraction with no business meaning that does not reduce coupling only makes the system harder to read.

### 10.3. Do Not Turn the Domain into an Anemic Data Model

A domain free of framework dependencies where every field is public, every rule sits in services, and entities have only getters/setters can still be an anemic domain model. Keep behavior and invariants close to the data they protect, especially in aggregate roots and value objects.

On the other hand, not every application needs a complex domain model. A simple CRUD application with few, stable rules can use a simpler model. DDD encourages models reflecting actual business complexity rather than demanding extra layers in every case.

## 11. Refactoring Roadmap When the Domain Is Already Framework-Driven

You do not need to rewrite the entire application at once. Dependencies can be reduced one use case at a time:

1. **Pick a critical business rule.** For example, order cancellation conditions or total calculation.
2. **Write tests describing current behavior.** Capture valid cases and exceptions before moving logic.
3. **Extract behavior from controllers and ORM callbacks.** Move rules into the appropriate entity, value object, or domain service.
4. **Remove framework types from domain signatures.** Replace `HttpServletRequest`, `Page<Entity>`, or `EntityManager` with domain types or appropriate contracts.
5. **Create ports for needed collaborations.** Declare only the methods the use case genuinely needs.
6. **Move implementations into adapters.** Relocate queries, mappings, and external service calls into infrastructure.
7. **Wire dependencies at the composition root.** Use constructor injection or explicit configuration.
8. **Recheck dependency direction.** Domain imports no frameworks; application depends on no concrete adapters; adapters implement inner ports.
9. **Add tests at each boundary.** Unit tests for domain/application and integration tests for adapters.

Proceeding incrementally preserves existing behavior while improving boundaries. Each migration step should have protective tests to avoid inadvertently altering business rules.

## 12. Architectural Signs Worth Reviewing

Review the design when encountering any of the following signs:

- Domain packages import `org.springframework`, `jakarta.persistence`, `javax.servlet`, or external client libraries.
- Domain methods accept `HttpServletRequest`, `MultipartFile`, `ResponseEntity`, or API DTOs.
- Business entities directly invoke `EntityManager`, `JdbcTemplate`, Redis, or REST clients.
- Controllers contain many conditional branches deciding business state.
- Changing database schemas forces edits across numerous domain rules even when business requirements have not changed.
- A domain object cannot be instantiated in a unit test without starting the application context.
- The same rule is duplicated across HTTP controllers, message consumers, and batch jobs.
- API responses serialize JPA entities directly, causing persistence changes to break the API contract.

A single framework import in the application layer does not necessarily make the entire architecture wrong. Evaluate the location and impact of the dependency. However, the domain layer should maintain the clearest boundary because it holds the core model and rules.

## 13. Design Checklist

Before completing a use case, check:

- Does the domain model express business terminology, behaviors, and invariants?
- Can the domain compile and be tested without an HTTP framework, ORM, or database?
- Do controllers only translate protocols and invoke use cases, or are they holding domain rules?
- Do application services orchestrate use cases and call domain behavior, or have they become the place holding all logic?
- Do ports accurately describe the needs of inner layers?
- Are database and external service adapters placed outside and implementing ports?
- Do domain/application avoid returning HTTP, ORM, or database data types?
- Do transaction boundaries wrap use cases appropriately?
- Are business errors translated by adapters into corresponding protocol responses?
- Can domain/application tests run independently of infrastructure?
- Have any abstractions or mappers been created without clear benefit?

## 14. Self-Check Questions

1. Why should the domain model not depend on `HttpServletRequest` or `ResponseEntity`?
2. Which direction does the Dependency Rule require source-code dependencies to go?
3. Distinguish the responsibilities of the domain layer, application layer, and infrastructure layer.
4. How do ports and adapters solve dependency issues between application and databases?
5. When should the persistence model be separated from the domain model? When can they be shared?
6. Why should a controller not decide the rule "a shipped order cannot be cancelled"?
7. Where should transaction boundaries be placed, and why should the domain not open transactions itself?
8. How can domain behavior be tested without starting Spring or a database?
9. Why should generic repositories or interfaces for every class not be created mechanically?
10. Does a domain model without framework annotations that contains only getters/setters guarantee a rich domain model? Explain.

## Conclusion

The domain model should focus on business language, behavior, and rules. HTTP adapters translate protocols into use-case calls; the application layer orchestrates; the domain enforces invariants; persistence and external adapters handle technical details via ports defined on the inside. This dependency direction allows the domain to be understood, tested, and changed more independently when UIs, databases, or frameworks evolve. The degree of model separation and abstraction should match real-world complexity so the architecture both protects the business and keeps the codebase readable and evolvable.

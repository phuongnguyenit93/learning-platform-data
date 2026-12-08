# Dependency Inversion to Protect the Domain Model

Domain-Driven Design (DDD) places the business model at the center. Entities, Value Objects, Aggregates, and Domain Services need to express the rules of the business rather than being dictated by how data is stored, web frameworks, or external service providers. However, a real-world application still has to read and write databases, receive HTTP requests, send messages, and call other systems.

The **Dependency Inversion Principle (DIP)** helps organize this relationship. The principle requires high-level policies and low-level details to both depend on appropriate abstractions, rather than letting the business model depend directly on infrastructure technology. As a result, the domain can preserve its own language and rules, while technical details can be replaced without forcing the business model to change along with them.

In DDD, DIP is commonly realized through a layered architecture with clear dependency direction, Hexagonal Architecture (Ports and Adapters), or Clean Architecture. These approaches share a common point: source code points inward, where business policies reside; the parts communicating with the outside world sit at the edges and implement contracts needed by the application core.

## 1. Why Does the Domain Model Need Protection?

Let us look at an order placement feature. When a customer places an order, the system must check order status, order lines, quantities, pricing policies, and business conditions. Once valid, the system persists the order to the database and may publish information to other parts.

If a business class uses a persistence framework directly, for example:

```java
@Entity
public class Order {
    @Id
    private UUID id;

    @Enumerated(EnumType.STRING)
    private OrderStatus status;

    public void place() {
        // Check business rules
    }
}
```

then the domain model carries annotations and data types of the persistence framework. For a small application, this approach may be convenient. However, as the model accumulates more rules, storage details can affect how the domain is designed and tested.

A more serious issue arises when the use-case orchestration layer depends directly on concrete repositories or external services:

```java
public class OrderService {
    private final JpaOrderRepository repository;
    private final PaymentGatewayClient paymentGateway;

    public OrderService(
            JpaOrderRepository repository,
            PaymentGatewayClient paymentGateway) {
        this.repository = repository;
        this.paymentGateway = paymentGateway;
    }

    public void place(Order order) {
        paymentGateway.authorize(order.total());
        repository.save(order);
    }
}
```

Here, the high-level policy for placing an order depends directly on two technical details: JPA and a specific payment client. If the storage mechanism or payment provider changes, the business orchestration layer must change. During testing, we also have to set up or mock infrastructure components even when only wanting to verify a business rule.

DIP inverts the source-code dependency direction: the policy-holding layer uses an abstract contract; an outer adapter implements that contract with concrete technology.

## 2. What Is the Dependency Inversion Principle?

DIP is one of the five SOLID principles. It can be stated in two parts:

1. High-level modules, which contain important policies and rules, should not depend directly on low-level modules containing implementation details. Both should depend on abstractions.
2. Abstractions should not depend on details. Details should depend on abstractions.

In DDD, high-level modules are typically the Domain Layer or Application Layer. Low-level modules are typically the Infrastructure Layer, containing adapters for databases, message brokers, HTTP clients, file systems, and external services.

The important point is **the source-code dependency direction**. At runtime, the application can still invoke an adapter to write data. At compile time, however, the application only knows the interface it needs; the outer adapter depends on that interface and supplies the implementation.

```mermaid
flowchart TB
    subgraph CORE["Core: application and business policies"]
        A["Application Service"]
        D["Domain Model"]
        P["Port / Interface"]
        A --> D
        A --> P
    end

    subgraph OUTER["Outer: infrastructure details"]
        I["Persistence Adapter"]
        E["External Service Adapter"]
        DB[("Database")]
        EXT["Payment Gateway"]
        I --> P
        E --> P
        I --> DB
        E --> EXT
    end
```

Arrows indicate source-code dependencies. Application knows the abstraction; adapters know the abstraction and specific technology. Domain does not need to know JPA, JDBC, Kafka, or HTTP clients.

### 2.1. How Are Dependencies Inverted?

Before applying DIP, a business module might depend on a concrete repository class:

```mermaid
flowchart LR
    A["OrderService<br/>business"] --> B["JpaOrderRepository<br/>infrastructure"]
    B --> C[("Database")]
```

After applying DIP, the business module defines the contract it needs. The persistence adapter implements that contract:

```mermaid
flowchart TB
    A["OrderApplicationService"] --> P["OrderRepository<br/>interface"]
    I["JpaOrderRepositoryAdapter"] --> P
    I --> DB[("Database")]
```

At runtime, dependency injection provides the appropriate implementation to the application service. Runtime call direction and source-code dependency direction are two different perspectives; understanding this distinction helps avoid confusing DIP with inverting execution flow.

### 2.2. Abstractions Must Serve the Caller's Needs

Merely creating an interface does not mean DIP has been applied well. An interface should express what the high-level module needs, in the language of the domain or use case.

For example, the domain needs to save and load the Order Aggregate:

```java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}
```

This contract expresses operations on the Order Aggregate. It does not expose SQL, table names, JPA entities, or query types of a specific library.

Conversely, an interface such as `GenericDatabaseService` with methods `executeSql`, `openConnection`, and `commitTransaction` may just be an abstraction wrapping technology. If the domain has to use those concepts, infrastructure details are still dictating the model.

## 3. Where DIP Fits in DDD Architecture

A common DDD organization divides an application into layers with different responsibilities:

| Layer | Responsibility | Examples |
|---|---|---|
| Presentation / Interface | Receives requests and returns results via an external interface | REST Controller, GraphQL resolver, CLI |
| Application | Orchestrates use cases, manages transactions, and coordinates domain objects | PlaceOrderService, CancelOrderUseCase |
| Domain | Core business model and rules | Order, Money, OrderPolicy, OrderRepository |
| Infrastructure | Implements connections and technical details | JPA adapter, Kafka publisher, HTTP client |

Source-code dependencies typically point inward toward the domain:

```mermaid
flowchart TB
    UI["Presentation Layer"] --> APP["Application Layer"]
    APP --> DOMAIN["Domain Layer"]
    INFRA["Infrastructure Layer"] --> APP
    INFRA --> DOMAIN
```

This diagram shows a common organization. Presentation calls application; application orchestrates domain; infrastructure implements abstractions declared by application or domain. Domain does not depend on outer layers.

### 3.1. Domain Layer: Keeping Business Rules Independent

The Domain Layer contains concepts and behaviors reflecting the domain:

- Entities and Value Objects.
- Aggregates and Aggregate Roots.
- Domain Services when behavior does not naturally belong to an Entity or Value Object.
- Domain Events.
- Abstractions that truly belong to the domain model, such as a repository for an Aggregate Root or a domain policy needing a data source.

Domain should not depend on HTTP requests, ORM entities, message brokers, dependency injection frameworks, or payment provider APIs. It should express rules using the domain's own types and behaviors.

### 3.2. Application Layer: Orchestrating Use Cases

The Application Layer receives external requests and coordinates steps to complete a use case. It typically:

- Looks up Aggregates via a repository abstraction.
- Invokes behavior on Aggregates or Domain Services.
- Coordinates required ports.
- Defines transaction boundaries.
- Records or forwards use-case outcomes.
- Returns an appropriate result to the calling layer.

Application Services should not become the place holding all business rules. If a condition must always hold for an Order, place it inside Order. Application only orchestrates sequencing and coordinates components.

### 3.3. Infrastructure Layer: Implementing Details

The Infrastructure Layer provides implementations for the contracts needed by the application core. For example:

- Repository adapters using JPA or JDBC.
- Adapters calling a Payment Gateway.
- Message publishers sending Integration Events.
- Adapters reading files or calling an ERP system.
- Connection configuration and dependency wiring.

Adapters can depend on domain and application. This dependency direction is intentional: details know the core's contracts, while the core does not know the details.

### 3.4. Presentation Layer: Communicating with Users or Other Systems

Controllers receive HTTP requests, validate input data at the protocol level, convert them into application commands or input models, and convert results into HTTP responses.

Controllers should not enforce Aggregate invariants themselves or write direct SQL queries to change business state. If a controller contains many conditions like "an order can only be cancelled before delivery", the rule risks being duplicated across multiple entry points.

## 4. Java Example: Dependency Inversion for OrderRepository

Let us build a simple example with the place-order use case. The goal is for the application service to work with a repository contract while the JPA adapter is responsible for converting between the domain model and storage structures.

### 4.1. Domain Defines the Model and Contract

First, the domain expresses the identity and behavior of Order:

```java
public record OrderId(UUID value) {
    public OrderId {
        Objects.requireNonNull(value);
    }
}

public enum OrderStatus {
    DRAFT,
    PLACED
}

public class Order {
    private final OrderId id;
    private final List<OrderLine> lines;
    private OrderStatus status;

    public Order(OrderId id, List<OrderLine> lines) {
        this.id = Objects.requireNonNull(id);
        this.lines = new ArrayList<>(lines);
        this.status = OrderStatus.DRAFT;
    }

    public void place() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException(
                "Only a draft order can be placed"
            );
        }

        if (lines.isEmpty()) {
            throw new IllegalStateException(
                "An order must contain at least one line"
            );
        }

        status = OrderStatus.PLACED;
    }

    public OrderId id() {
        return id;
    }

    public OrderStatus status() {
        return status;
    }

    public List<OrderLine> lines() {
        return List.copyOf(lines);
    }
}
```

The `OrderLine` type and quantity check rules are simplified to focus on dependency direction. In a real domain, the Aggregate needs to control how order lines are created and modified to fully protect invariants.

Domain defines the repository abstraction:

```java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}
```

The interface belongs to the model it serves. It uses Order and OrderId, not JpaRepository or database data types.

### 4.2. Application Service Knows Only the Abstraction

The place-order use case can be written as follows:

```java
public class PlaceOrderService {
    private final OrderRepository orders;

    public PlaceOrderService(OrderRepository orders) {
        this.orders = Objects.requireNonNull(orders);
    }

    public void handle(OrderId orderId) {
        Order order = orders.findById(orderId)
            .orElseThrow(() ->
                new IllegalArgumentException("Order not found")
            );

        order.place();
        orders.save(order);
    }
}
```

The Application Service does not know whether orders are stored via JPA, JDBC, MongoDB, or a fake adapter in tests. It only knows the contract required to fulfill the use case.

In real applications, transaction boundaries are typically managed at the application/infrastructure integration level. A framework's transaction manager can be used in the implementation layer without bringing framework annotations or transaction types into the domain model.

### 4.3. Infrastructure Implements the Repository

The persistence adapter converts between the domain model and storage data types. A condensed example:

```java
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
        OrderJpaEntity entity = mapper.toEntity(order);
        jpaRepository.save(entity);
    }
}
```

`SpringDataOrderRepository`, `OrderJpaEntity`, and `OrderMapper` belong to infrastructure. The adapter implements the domain's `OrderRepository`. The mapper separates the ORM's representation from the business model's representation.

Mapping must preserve invariants and valid states. Avoid letting an adapter construct an Aggregate in a state disallowed by the domain. When loading legacy data that no longer conforms to current rules, have a clear data handling and migration strategy.

### 4.4. Dependency Injection Connects Implementations to Abstractions

A composition root or dependency injection configuration can wire components together:

```java
@Configuration
public class OrderConfiguration {
    @Bean
    OrderRepository orderRepository(
            SpringDataOrderRepository jpaRepository,
            OrderMapper mapper) {
        return new JpaOrderRepositoryAdapter(jpaRepository, mapper);
    }

    @Bean
    PlaceOrderService placeOrderService(OrderRepository orders) {
        return new PlaceOrderService(orders);
    }
}
```

Configuration knows both abstractions and implementations because this is where the application is assembled. Domain and application do not need to look up implementations themselves via a service locator or instantiate infrastructure classes.

This example uses Spring to illustrate wiring. With another framework, dependencies can be wired via the corresponding configuration or instantiated manually at application startup.

## 5. Ports and Adapters: A Clear Way to Organize DIP

Hexagonal Architecture, also called Ports and Adapters, portrays an application as a core with ports communicating with the outside.

- A **Port** is a contract that the core provides or requires from the environment.
- An **Adapter** is a component that converts an external protocol or technology into interactions conforming to a port.

There are two common groups of ports:

| Port Type | Interaction Direction | Examples |
|---|---|---|
| Inbound Port | Outside calling into the application | PlaceOrderUseCase, CancelOrderUseCase |
| Outbound Port | Application needing to call outside | OrderRepository, PaymentAuthorizationPort, NotificationPort |

Inbound adapters can be REST Controllers, message consumers, or command-line interfaces. Outbound adapters can be JPA repositories, HTTP clients, message publishers, or email-sending adapters.

```mermaid
flowchart TB
    subgraph ADAPTERS_IN["Inbound Adapters"]
        REST["REST Controller"]
        MSG["Message Consumer"]
        CLI["CLI"]
    end

    subgraph APP["Application Core"]
        PORT_IN["Inbound Ports / Use Cases"]
        USECASE["Application Service"]
        PORT_OUT["Outbound Ports"]
        DOMAIN["Domain Model"]
        PORT_IN --> USECASE
        USECASE --> DOMAIN
        USECASE --> PORT_OUT
    end

    subgraph ADAPTERS_OUT["Outbound Adapters"]
        JPA["JPA Repository Adapter"]
        HTTP["Payment HTTP Adapter"]
        BUS["Message Publisher"]
    end

    REST --> PORT_IN
    MSG --> PORT_IN
    CLI --> PORT_IN
    JPA --> PORT_OUT
    HTTP --> PORT_OUT
    BUS --> PORT_OUT
```

The hexagon is simply a mental model of the application core and surrounding ports; the number of sides has no technical significance. What matters is that the core does not depend on adapter protocols or frameworks.

### 5.1. When Does a Port Belong to Domain, and When to Application?

Not every interface has to live in the Domain Layer. Place the abstraction where the appropriate need and meaning reside:

- If the contract expresses the ability to load and save an Aggregate in domain language, the repository interface is usually placed in the Domain Layer or a package close to the domain.
- If the contract serves a specific use case, such as sending a request to a Payment Gateway, it is usually appropriate in the Application Layer.
- If the contract is a genuine business concept, such as a fee policy or exchange rate source used by the domain, placement should be based on the model's meaning and responsibilities.
- Adapters implementing contracts belong in the Infrastructure Layer.

A pragmatic rule: whichever module needs a capability, that module or the core layer owns the contract describing that capability. Do not create interfaces just so every class has its own interface.

### 5.2. Example Port for a Payment Service

Domain should not call a payment provider's SDK directly. Application can define the needed port:

```java
public interface PaymentAuthorizationPort {
    AuthorizationResult authorize(
        PaymentReference payment,
        Money amount
    );
}
```

An adapter implements the port using a concrete HTTP client or SDK:

```java
public class AcmePaymentAdapter
        implements PaymentAuthorizationPort {

    private final AcmePaymentClient client;

    public AcmePaymentAdapter(AcmePaymentClient client) {
        this.client = client;
    }

    @Override
    public AuthorizationResult authorize(
            PaymentReference payment,
            Money amount) {
        AcmeAuthorizationResponse response =
            client.authorize(payment.value(), amount.amount());

        return mapResult(response);
    }
}
```

`AcmePaymentClient` and `AcmeAuthorizationResponse` are vendor details. They should not leak into domain or application. The adapter converts external responses into a result type understood by the use case.

Note: payment authorization is usually an interaction with side effects and can fail independently of saving an order. Application must determine sequencing, intermediate states, timeouts, retries, and how to handle uncertain outcomes. Do not call a payment gateway inside a method of the Order Aggregate.

## 6. Distinguishing DIP, Dependency Injection, and Inversion of Control

These three concepts are related but not synonymous:

| Concept | Question It Answers | Example |
|---|---|---|
| Dependency Inversion Principle | In which direction should source code depend? | Application depends on OrderRepository abstraction |
| Dependency Injection (DI) | How are dependencies supplied to an object? | Constructor receives OrderRepository |
| Inversion of Control (IoC) | Who controls object creation and orchestration? | Container or composition root creates and wires the object graph |

DIP is a design principle. DI is a technique for supplying dependencies. IoC is a broader concept of transferring control over creation or coordination from one component to another.

DIP can be applied without using a DI framework:

```java
OrderRepository repository =
    new InMemoryOrderRepository();

PlaceOrderService service =
    new PlaceOrderService(repository);
```

In this example, application still depends on an interface. The composition root selects the implementation and passes it into the constructor. Spring or a container is not needed to practice DIP.

Conversely, using `@Autowired` or constructor injection does not automatically mean the architecture follows DIP. If application still depends on a concrete infrastructure class, dependencies have not yet been inverted.

## 7. Testing the Domain Model Thanks to Inverted Dependencies

When the domain does not depend on a database or framework, rules can be verified with simple unit tests. Application services can also be tested with fake repositories.

### 7.1. Unit Tests for the Domain Model

```java
@Test
void cannotPlaceAnEmptyOrder() {
    Order order = new Order(
        new OrderId(UUID.randomUUID()),
        List.of()
    );

    assertThrows(
        IllegalStateException.class,
        order::place
    );
}
```

This test does not need to start Spring, a database, or a message broker. It focuses on Order's invariant.

### 7.2. Testing an Application Service with a Fake Repository

```java
class InMemoryOrderRepository implements OrderRepository {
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

A fake repository enables testing the use case and how it orchestrates the domain. However, a fake does not prove the JPA adapter maps correctly or that database transactions work properly. Those behaviors require separate integration tests with real technology.

### 7.3. Testing Each Boundary Appropriately

A testing strategy can be divided into:

- **Domain unit tests:** verify invariants, Entity behavior, Value Objects, and Domain Services.
- **Application tests:** verify use cases, port invocation order, and result handling.
- **Adapter integration tests:** verify mappers, queries, transactions, HTTP clients, or message brokers.
- **End-to-end tests:** verify selected critical flows across integration boundaries.

DIP does not eliminate the need to test infrastructure. It helps each test type focus on its proper responsibility and reduces environment setup cost when verifying domain rules.

## 8. Common Mistakes When Applying DIP in DDD

**Creating an interface for every class.** An interface that merely duplicates every method of an implementation without creating a meaningful boundary increases file count and indirection. Create abstractions where an independent need or genuine change boundary exists.

**Placing abstractions in Infrastructure and making Domain depend on them.** If a repository interface sits in an infrastructure package and domain imports it, dependency direction still points outward. Place the contract on the inner core side that uses it.

**Letting abstractions reflect technology.** An interface named `JpaOrderRepository` or a method named `saveEntityManager` still carries persistence framework concepts. Contracts should use the language of the domain or use case.

**Putting all logic into Application Services.** DIP does not require application services to hold every rule. Aggregates still need to protect invariants and behaviors belonging to their lifecycle.

**Putting external operations into Entities.** A method `order.chargeCreditCard()` makes the Aggregate aware of payment services and external side effects. Let application coordinate the payment port; domain expresses business decisions and state transitions.

**Confusing DI with DIP.** Constructor injection is a way to provide dependencies. If the dependency type is still an infrastructure implementation, dependency direction has not been resolved.

**Creating overly generic abstractions.** A `GenericRepository<T, ID>` may be useful in some cases, but if it obscures queries and behaviors specifically meaningful to an Aggregate, do not force every repository into the same contract.

**Letting DTOs and ORM Entities leak into Domain.** Request models, response models, and persistence entities have different lifecycles and purposes than the business model. Translate at the adapter or application boundary.

**Ignoring transaction boundaries.** Repository abstractions do not automatically ensure multiple operations commit atomically. Application and infrastructure must coordinate transaction boundaries aligned with invariants and use cases.

**Thinking dependency inversion removes all dependencies.** Modules still need to communicate through contracts. The goal is to make dependencies meaningful, stable, and directed toward business policies.

## 9. Process for Applying Dependency Inversion to a DDD Module

You can follow these steps when building or refactoring a module:

1. **Identify critical business policies.** Find Aggregates, Domain Services, and use cases that need protection from technology changes.
2. **List outward dependencies.** Record databases, message brokers, partner APIs, file systems, system clocks, and external services.
3. **Identify the core's true needs.** For each dependency, ask what capability application or domain needs, when it uses it, and what result shape it expects.
4. **Define ports on the consuming side.** Use names and types in domain or use-case language. Include only operations that are necessary in the contract.
5. **Create adapters in Infrastructure.** Convert between ports and concrete technologies; keep framework types and exceptions at the boundary.
6. **Wire via composition root or DI.** Choose implementations in application startup configuration and pass them via constructors.
7. **Test by layer.** Test domain independently, application with fakes, and adapters with integration tests.
8. **Recheck dependency direction.** Verify that domain packages do not import infrastructure frameworks and application does not depend on concrete implementations.
9. **Evaluate abstraction cost.** If an interface neither protects a boundary nor enables independent change, consider simplifying it.

There is no need to create many layers or interfaces upfront for every component. Start where technical details are making the business model hard to understand, hard to test, or hard to change.

## 10. Checklist for Evaluating Dependency Direction

**For the Domain Layer**

- Do Entities, Value Objects, and Aggregates depend on ORMs or web frameworks?
- Can business rules be tested with plain Java?
- Does Domain directly call databases, HTTP clients, or message brokers?
- Do abstractions in the domain use business language?

**For the Application Layer**

- Do use cases depend on appropriate ports or contracts?
- Do Application Services orchestrate rather than hold Aggregate invariants?
- Are transaction boundaries and error handling clearly defined?
- Are dependencies passed through constructors or another explicit mechanism?

**For the Infrastructure Layer**

- Do adapters implement ports defined by the core?
- Are framework data types kept at the boundary?
- Do mappers convert cleanly between the domain model and persistence model?
- Are errors from external systems translated into outcomes understood by application?

**For the Architecture as a Whole**

- Does source-code dependency direction point toward business policies?
- Does any core module import infrastructure packages?
- Does changing the database or vendor force edits to the domain?
- Can domain and application tests run without starting the entire infrastructure?
- Does each abstraction have a clear reason to exist and a clear owner?

## 11. Conclusion

Dependency Inversion helps DDD keep the business model independent of deployment technology. Domain and Application define the contracts they need; Infrastructure implements those contracts using databases, frameworks, and external services. Dependency Injection or a composition root connects implementations when the application starts.

When dependency direction is organized properly, business rules can be read and tested without standing up the entire infrastructure. Adapters can change with technological needs while the domain model preserves its language and responsibilities. Start from the dependencies currently tying the domain tightly to frameworks, define the right ports on the core side, and verify dependency direction through package structure and tests.

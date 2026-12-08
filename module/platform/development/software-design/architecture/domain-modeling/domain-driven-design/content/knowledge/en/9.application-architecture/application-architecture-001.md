# Distinguishing the Domain Layer, Application Layer, Interface Layer, and Infrastructure Layer

A system using Domain-Driven Design (DDD) needs to model the business domain accurately, yet a good domain model can still be weakened if the codebase mixes business rules with HTTP, databases, frameworks, or messaging mechanisms. When a UI change forces edits to business rules, or a database change alters how prices are calculated, the parts of the system are coupled too tightly.

Layered architecture helps organize source code by responsibility. In a common way of organizing DDD applications, we can distinguish the **Domain Layer**, **Application Layer**, **Interface/Presentation Layer**, and **Infrastructure Layer**. Each layer handles a specific part of the work while following clear rules on which layers it may depend on.

The goal of this separation is to keep business rules easy to understand and test, to orchestrate use cases clearly, and to allow technical details to change without causing unnecessary changes in the domain model. These four layers are a way to organize responsibilities; they do not have to correspond to four separate applications, four processes, or four distinct servers.

## 1. Why Do We Need to Distinguish the Layers?

A business request usually passes through multiple parts of the system. For example, when a customer places an order, the application receives an HTTP request, validates input data, loads product information, creates an order, persists the data, and returns a result. If all of these steps are written inside one controller or one large service, business rules easily become mixed with communication and persistence details.

Layering helps answer four questions:

- **Domain Layer:** Which business rules and concepts govern what the system is allowed to do?
- **Application Layer:** Which use case is being executed, and which objects need to be coordinated?
- **Interface Layer:** Through what form do users or external systems send requests and receive results?
- **Infrastructure Layer:** Which specific technologies does the system use for storage, data transmission, or calling external services?

For example, the rule "an order can only be confirmed when it has at least one valid order line" belongs to the domain. Loading the order, invoking the confirm behavior, and saving the result belong to the application flow. Receiving JSON over REST belongs to the interface layer. Writing data with PostgreSQL or sending a message via a broker belongs to infrastructure.

When responsibilities are separated, the team can change how requests are received, the storage technology, or integration mechanisms while keeping the business meaning intact.

## 2. Domain Layer

The Domain Layer contains the model and rules that reflect the business domain. This is the part that expresses the shared understanding built by domain experts and the development team through the ubiquitous language.

### Components Typically Belonging to the Domain Layer

| Component | Responsibility | Example in an ordering system |
|---|---|---|
| Entity | An object with its own identity and lifecycle | `Order`, `Customer` |
| Value Object | A value defined by its attributes, typically immutable | `Money`, `Address`, `Quantity` |
| Aggregate | A cluster of objects managed through a consistency boundary | `Order` together with its `OrderLine`s |
| Domain Service | A business rule that does not naturally belong to a specific entity or value object | A policy for allocating promotions across multiple units |
| Domain Event | A business occurrence that has happened and is meaningful to the domain | `OrderConfirmed`, `OrderCancelled` |
| Specification / Policy | Represents a reusable business condition or policy | Criteria for an order to qualify for a promotion |

Not every project needs all of these components. Use them when they make the model clearer and protect real business rules.

### The Domain Layer Is Responsible for Rules

An entity or aggregate should protect the invariants within its own scope. For example, `Order` can check that an order has lines before confirming, or disallow adding lines after it has been closed. This rule should not exist only in a controller or SQL statement, because other call paths could bypass it.

```java
public final class Order {
    private final OrderId id;
    private final List<OrderLine> lines = new ArrayList<>();
    private OrderStatus status = OrderStatus.DRAFT;

    public Order(OrderId id) {
        this.id = Objects.requireNonNull(id);
    }

    public void addLine(ProductId productId, Quantity quantity, Money unitPrice) {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException("Only draft orders can be changed");
        }
        lines.add(new OrderLine(productId, quantity, unitPrice));
    }

    public void confirm() {
        if (lines.isEmpty()) {
            throw new IllegalStateException("An order needs at least one line");
        }
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException("Only draft orders can be confirmed");
        }
        status = OrderStatus.CONFIRMED;
    }
}
```

This snippet only illustrates where the rule lives; a production project should use appropriate business exceptions, status types, and domain event mechanisms. The key point is that the domain object controls its own state transitions.

### The Domain Layer Should Be Independent of Technical Details

The domain layer should not depend directly on servlets, controllers, ORMs, SQL, message brokers, or vendor SDKs. If an entity needs to know about `HttpServletRequest` or call a REST API to check a condition, the model has become coupled to external technology.

The Domain Layer can define domain-meaningful abstractions, such as `OrderRepository`, if the repository represents how an aggregate is accessed. Implementing that interface with JPA, SQL, or another data store belongs to the Infrastructure Layer. For queries that serve only a single use case, the application layer can also define a separate output port or query interface.

## 3. Application Layer

The Application Layer represents and orchestrates the system's use cases. This layer receives application-level requests, invokes domain objects to enforce rules, coordinates data access ports or services, and defines appropriate transaction boundaries.

### Primary Responsibilities

- Provide an entry point for each use case, such as `PlaceOrder`, `ConfirmOrder`, or `CancelOrder`.
- Validate data to the extent needed to execute the use case and convert data into appropriate types.
- Load the aggregate or required data via a repository/port.
- Invoke behavior on an entity, aggregate, or domain service to execute business rules.
- Coordinate transactions, persist changes, and forward domain events according to the system's mechanism.
- Check authorization at the use-case level or call an authorization abstraction if needed.
- Return an appropriate application result to the interface layer.

The Application Layer should not become the place holding all business rules. If a use case contains many conditions deciding the state of an aggregate, consider moving those conditions into the domain model or a domain service.

### Application Services Orchestrate, Rather Than Replace, the Domain Model

For example, the confirm-order use case can load the order, call `order.confirm()`, and save it. The Application Service knows the sequence of steps, but does not rewrite the rule "an order must have lines" if that is an invariant of `Order`.

```java
public final class ConfirmOrderHandler {
    private final OrderRepository orders;
    private final UnitOfWork unitOfWork;

    public ConfirmOrderHandler(
            OrderRepository orders,
            UnitOfWork unitOfWork) {
        this.orders = orders;
        this.unitOfWork = unitOfWork;
    }

    public void handle(ConfirmOrderCommand command) {
        Order order = orders.findById(new OrderId(command.orderId()))
                .orElseThrow(OrderNotFoundException::new);

        order.confirm();
        unitOfWork.commit();
    }
}
```

This is a simplified example. Transactions can be managed by a framework or decorator; domain events can be stored in the same transaction via an outbox. What matters is that the application handler orchestrates the use case and invokes domain behavior, while the aggregate protects its invariants.

### Command, Query, and DTO

The Application Layer typically uses commands to express intent to change state and queries to read data. A command might be `ConfirmOrderCommand`; a result might be `OrderConfirmationResult`. DTOs at the application boundary help avoid exposing entities or aggregates directly to the outside.

For complex screens or reports, read queries can use projections or a dedicated query service instead of loading entire aggregates. This reading approach does not alter the domain model's responsibility for write rules.

### Transaction Boundaries

The Application Layer usually determines the scope within which a use case commits changes. For a single aggregate, saving is typically performed as one consistent unit. If a use case needs to update multiple aggregates or multiple bounded contexts, one should not assume a single ACID transaction can span all of them. Domain events, eventual consistency, a process manager, or a saga may be needed depending on the business requirements.

## 4. Interface Layer

The Interface Layer (also called the Presentation Layer or adapter layer in some organizational styles) is responsible for communicating with users and external systems. It converts data from external formats into application use-case calls, then converts application results into response formats.

### Common Components

- REST controllers and HTTP endpoints.
- GraphQL resolvers.
- Web, mobile, or desktop UIs.
- CLIs or admin interfaces.
- Message consumers receiving commands or events from other systems.
- Serializers, request/response DTOs, and mappers at the communication boundary.

### Responsibilities of the Interface Layer

This layer handles protocols, formatting, and basic input checks such as required fields, data types, size limits, or JSON structure. It authenticates communication details, invokes the right use case, and maps the result to an HTTP status, response DTO, or message acknowledgement.

The interface layer should not decide domain rules on its own. For example, a controller can check that `quantity` is a positive integer as input formatting, whereas the rule "order quantity must not exceed the limit under the customer's contract" should be enforced in the domain or appropriate business policy.

```java
@RestController
@RequestMapping("/orders")
public final class ConfirmOrderController {
    private final ConfirmOrderHandler handler;

    public ConfirmOrderController(ConfirmOrderHandler handler) {
        this.handler = handler;
    }

    @PostMapping("/{orderId}/confirm")
    public ResponseEntity<Void> confirm(@PathVariable String orderId) {
        handler.handle(new ConfirmOrderCommand(orderId));
        return ResponseEntity.noContent().build();
    }
}
```

The controller simply converts the HTTP request into a command and invokes the application handler. If the use case is later triggered from a message consumer or CLI, the team can reuse the same application handler without duplicating business rules.

## 5. Infrastructure Layer

The Infrastructure Layer contains the technical details enabling the system to interact with the outside world. This is where abstractions used by inner layers are implemented and connected to specific technologies.

### Common Components

| Component | Examples |
|---|---|
| Persistence adapter | Repositories using JPA/Hibernate, JDBC, jOOQ, or MongoDB |
| Database configuration | Data sources, connection pools, migrations, and ORM mappings |
| Message adapter | Kafka producers/consumers, RabbitMQ, cloud messaging |
| External service client | HTTP clients calling payment, shipping, or identity services |
| File/object storage | S3-compatible storage, filesystem, or document services |
| Email and notification | SMTP clients, SMS providers, or push notification SDKs |
| Technical concerns | Caching, tracing, metrics, logging, and technical security configuration |

### Infrastructure Implements Inner-Layer Abstractions

For example, the domain model may declare `OrderRepository` with operations meaningful to the aggregate. Infrastructure provides `JpaOrderRepository` to translate between domain objects and database records.

```java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}

public final class JpaOrderRepository implements OrderRepository {
    private final SpringDataOrderJpaRepository jpaRepository;
    private final OrderMapper mapper;

    public JpaOrderRepository(
            SpringDataOrderJpaRepository jpaRepository,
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
        jpaRepository.save(mapper.toEntity(order));
    }
}
```

In this example, the interface describes the need to access the aggregate; the implementation depends on Spring Data and the ORM. The domain model does not need to know about database tables or how the framework maps objects.

### Dependency Injection and Composition Root

Concrete implementations must be wired to interfaces in an application configuration place, commonly called the composition root. A Dependency Injection container can instantiate `JpaOrderRepository`, pass that implementation into `ConfirmOrderHandler`, and pass the handler into the controller.

The composition root typically resides in application startup or infrastructure configuration. This is the right place to know which specific framework, database, and message broker are in use. Domain entities should not instantiate repositories themselves or look up services via a global service locator.

## 6. Dependency Direction Between Layers

Layering is only meaningful when layers have clear dependency boundaries. The common principle is that **technical details depend on business policies; business policies do not depend on technical details**.

In a typical DDD organization:

- The Interface Layer calls the Application Layer.
- The Application Layer orchestrates and calls the Domain Layer.
- The Infrastructure Layer implements interfaces/ports needed by inner layers, and is configured to serve the application.
- The Domain Layer does not depend on HTTP, ORMs, databases, message brokers, or frameworks.

```mermaid
flowchart TD
    UI[Interface Layer: HTTP, UI, Message Adapter]
    APP[Application Layer: Use Cases, Orchestration]
    DOM[Domain Layer: Entities, Value Objects, Aggregates]
    INF[Infrastructure Layer: Database, Broker, External APIs]
    UI --> APP
    APP --> DOM
    INF -. implements ports used inward .-> APP
    INF -. persists domain model .-> DOM
```

The diagram emphasizes logical dependency direction. In source code, Infrastructure may reference interfaces defined in Application or Domain in order to implement them. At startup, the composition root connects implementations to abstractions. That does not mean the domain calls back into infrastructure.

### Where Should Repository Interfaces Be Placed?

There is no single rule that applies to every project. If a repository represents collection-like access to an aggregate and is a domain model concept, the interface can live in the Domain Layer. If it is a port serving only a single use case, such as dashboard queries or fetching aggregated data, the interface can live in the Application Layer.

In both cases, the database- or ORM-based implementation belongs in the Infrastructure Layer. Place the abstraction where its need and meaning are owned; avoid letting domain interfaces carry types such as `EntityManager`, `JpaRepository`, or `HttpResponse`.

### Compile-Time Dependencies vs. Runtime Call Flow

Source code dependency direction and runtime control flow do not have to be identical. An Application Handler can call `OrderRepository`, while the actual injected object is `JpaOrderRepository`. At runtime, the handler invokes the infrastructure implementation through the interface; at compile time, the inner layer only knows the abstraction.

This is how the Dependency Inversion Principle is applied. It prevents the domain and application from being locked into a specific storage or communication technology.

## 7. Processing Flow Example: Confirming an Order

Suppose a customer sends an order confirmation request via a REST API. The processing flow can be divided as follows:

1. The Interface Layer receives `POST /orders/{id}/confirm`, validates path format, and authenticates the request.
2. The controller creates `ConfirmOrderCommand` and calls the application handler.
3. The Application Layer loads the `Order` aggregate via `OrderRepository`.
4. The Domain Layer executes `order.confirm()` and checks invariants.
5. The Application Layer saves the changes and completes the transaction.
6. The Infrastructure Layer writes data via the repository implementation; if domain events need to be published to a broker, an outbox or publisher adapter handles forwarding.
7. The Interface Layer maps the result into an HTTP response.

```mermaid
sequenceDiagram
    participant C as HTTP Controller
    participant A as Application Handler
    participant R as Order Repository Port
    participant D as Domain Aggregate
    participant I as Infrastructure Adapter
    C->>A: ConfirmOrderCommand
    A->>R: findById(orderId)
    R->>I: Load persisted order
    I-->>R: Order data
    R-->>A: Order aggregate
    A->>D: confirm()
    D-->>A: State changed / domain event
    A->>R: save(order)
    R->>I: Persist changes
    I-->>R: Saved
    A-->>C: Use case result
    C-->>C: HTTP response
```

The diagram simplifies transaction and event publication details. For systems requiring reliable event publishing, consider a transactional outbox to write domain changes and event records in the same transaction, after which a publisher forwards the events to the broker. Avoid committing data and then publishing messages in a way that could lose events if the process stops between the two operations.

## 8. Distinguishing Input Validation from Business Rules

A common mistake is placing all validation in a single layer. In practice, checks should be placed where there is sufficient context and ownership.

| Type of Check | Examples | Typical Appropriate Location |
|---|---|---|
| Communication format | Valid JSON, properly formatted UUID, required fields present | Interface Layer |
| Use-case constraints | Command has enough data to execute the use case | Application Layer |
| Business rules | A closed order cannot have order lines added | Domain Layer |
| Technical checks | Database connection is active, file is readable | Infrastructure Layer |
| Access permissions | Caller is authorized to run the use case or act on the resource | Usually coordinated in Application/Interface via abstractions; domain-specific policies may belong in Domain |

For example, `quantity` may need to be a positive number in the interface layer to return clear request errors. However, whether the maximum quantity depends on customer tier, contract, or product limits is a business rule. That rule needs to be protected in the domain model so every calling channel complies with it.

## 9. Directory and Module Organization

Source code organization can reflect the layers as follows:

```text
orders/
  domain/
    model/
      Order.java
      OrderLine.java
      OrderId.java
      Money.java
    event/
      OrderConfirmed.java
    repository/
      OrderRepository.java
    service/
      OrderPricingPolicy.java

  application/
    command/
      ConfirmOrderCommand.java
    handler/
      ConfirmOrderHandler.java
    port/
      PaymentGateway.java
    query/
      GetOrderDetailsQuery.java

  interface/
    rest/
      ConfirmOrderController.java
      OrderRequest.java
      OrderResponse.java
    messaging/
      OrderMessageConsumer.java

  infrastructure/
    persistence/
      JpaOrderRepository.java
      OrderMapper.java
    payment/
      HttpPaymentGateway.java
    messaging/
      OutboxPublisher.java
```

This is only an example. A project may organize by packages per bounded context, by feature, or by Gradle/Maven modules. What matters is that responsibility boundaries and dependency directions remain clear. There is no need to create separate packages or classes for each layer if doing so only adds structure without making the model easier to understand.

In systems with multiple bounded contexts, keep each context's classes within its own scope. For example, `orders.domain.Order` and `fulfillment.domain.FulfillmentRequest` are two different models even though both relate to order processing. Do not lump all entities into a `common-domain` package merely because they are related in the business.

## 10. Common Mistakes

- **Putting business rules into controllers:** other call channels can bypass the rules, and the logic becomes hard to test independently. Move rules to the appropriate entity, aggregate, value object, or domain service.
- **Letting Application Services become the domain model:** handlers filled with `if/else` statements deciding state and policies reduce domain objects to mere data structures. Let the domain model enforce behavior and invariants.
- **Coupling the domain to frameworks:** entities carrying annotations or types from ORMs, HTTP, or brokers make the model hard to change. If persistence annotations are used, weigh their intrusiveness and keep domain rules independent of frameworks.
- **Calling infrastructure directly from the domain:** entities opening connections themselves or calling external SDKs make testing and swapping technologies difficult. Use abstractions and let the application coordinate.
- **Letting DTOs penetrate deep into the domain:** API requests or responses used as business data types cause the model to change with communication contracts. Map them to meaningful domain types.
- **Repositories returning database structures:** the domain receives database rows, ORM entities, or persistence-coupled query results instead of appropriate aggregates. Define abstractions according to the model's needs.
- **Overusing Domain Services:** moving all logic into services strips entities of behavior. Prefer placing behavior where the data and rules naturally belong; use a domain service only when a rule truly does not belong to a specific object.
- **Sharing transactions across multiple contexts:** contexts become tightly coupled and difficult to deploy independently. Consider eventual consistency, domain events, or sagas when the business permits.
- **Creating too many pass-through layers:** each layer merely renames methods without establishing clear boundaries or responsibilities. Layering should serve independence and understandability, not exist as an end in itself.

## 11. Testing by Layer Responsibility

Clear layer boundaries help select the right kind of testing:

| Layer | Appropriate Test Type | Purpose |
|---|---|---|
| Domain | Unit tests | Verify entities, value objects, aggregates, domain services, and invariants without infrastructure |
| Application | Unit tests with fake/mock ports; integration tests for transactions when needed | Verify orchestration order, use cases, permissions, and results |
| Interface | Controller/API tests, serialization tests, message adapter tests | Verify communication contracts, status codes, mapping, and input validation |
| Infrastructure | Integration tests with databases, brokers, or service test doubles | Verify mapping, queries, transactions, retries, and technology-specific behavior |
| Cross-layer | Selective end-to-end or acceptance tests | Verify critical business flows across boundaries |

Domain tests should usually run fast and require no database. If a rule can only be tested by starting the entire application, the domain model may depend too heavily on infrastructure or responsibilities may be misplaced.

There is no need to test every internal detail of every layer. Prioritize critical rules, contracts with many consumers, and flows with high operational risk.

## 12. Relationship to Layered Architecture, Hexagonal, and Clean Architecture

Architectural terminology may vary across literature and projects. DDD is often implemented with a layered architecture, though it does not mandate a single diagram.

- **Layered Architecture:** divides a system into responsibility layers such as presentation, application, domain, and infrastructure.
- **Hexagonal Architecture (Ports and Adapters):** describes the application/domain core communicating with the outside through ports and adapters; adapters can be swapped per technology.
- **Clean Architecture:** emphasizes dependency rings pointing inward toward business policies, with domain/use cases independent of external details.

These approaches can be combined. A DDD application can be organized into four layers while using ports/adapters to keep Infrastructure on the outside. What matters is clearly identifying who owns each abstraction, who owns the rules, and whether dependency direction is maintained.

Do not debate architecture names if the actual structure already protects the domain model and enables teams to make changes safely. Choose an organization suited to the complexity, scale, and capabilities of the team.

## 13. Layered Design Checklist for a Bounded Context

Before finalizing the application architecture, check:

- Does the Domain Layer contain key business concepts, rules, and invariants?
- Are Entities, Value Objects, and Aggregates used for their proper purposes?
- Does the Application Layer orchestrate use cases without duplicating domain rules?
- Does the Interface Layer focus on protocols, mapping, and input validation?
- Does the Infrastructure Layer contain concrete implementations for persistence, messaging, and external services?
- Are abstractions placed where the need for using them is owned?
- Does the domain model avoid depending on frameworks and communication technologies?
- Do transactions and domain events have clear boundaries, especially when multiple aggregates or contexts are involved?
- Is the composition root responsible for wiring implementations to interfaces?
- Does testing match each layer's responsibilities and critical business flows?

Distinguishing Domain, Application, Interface, and Infrastructure helps a DDD application maintain clear boundaries between business rules, use-case orchestration, communication, and technical details. When dependency direction is controlled, the domain model can evolve alongside business understanding, the application layer orchestrates use cases coherently, and adapters and infrastructure technologies can change with bounded impact.

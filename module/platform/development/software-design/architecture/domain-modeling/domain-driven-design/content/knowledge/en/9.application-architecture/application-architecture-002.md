# Layered Architecture and the Dependency Rule

In Domain-Driven Design (DDD), application architecture must enable the business model to be expressed clearly without being dominated by UI, database, or framework details. **Layered Architecture** supports that goal by dividing an application into layers with distinct responsibilities. The **Dependency Rule** specifies which layers are allowed to know about and depend on which other layers.

A common organization in DDD consists of Presentation, Application, Domain, and Infrastructure. Presentation receives interactions; Application orchestrates use cases; Domain contains the business model and rules; Infrastructure provides technical details such as persistence, messaging, and external system connections. When organized properly, changes in the UI or database rarely impact the domain model.

## 1. What Is Layered Architecture?

**Layered Architecture** divides a system into logical layers, each responsible for a group of tasks. Layers collaborate through predefined interfaces and dependency rules.

In a DDD application, the commonly encountered layers are:

| Layer | Primary Responsibility | Examples |
| --- | --- | --- |
| **Presentation** | Receives requests from users or other systems and converts input/output data. | REST Controller, GraphQL Resolver, web UI. |
| **Application** | Orchestrates a use case, manages workflow, and defines transaction boundaries. | `PlaceOrderService`, `CancelOrderHandler`. |
| **Domain** | Represents business concepts, behaviors, rules, and invariants. | `Order`, `Money`, `OrderRepository`, Domain Service. |
| **Infrastructure** | Provides technical mechanisms for other layers to interact with the outside world. | JPA Repository, JDBC, message broker, email gateway. |

This is a logical separation of responsibilities; it does not require each layer to be a separate application or a separate process. A monolithic application can contain all four layers within a single process and a single deployment.

## 2. Why Does DDD Need Layering?

If all logic resides in controllers or large services, business rules often become mixed with reading HTTP requests, SQL queries, JSON mapping, and external service calls. A policy change may force the team to edit multiple places; a technology change may bleed into layers that should only care about business logic.

For example, the rule "a confirmed order cannot be cancelled directly" might be placed inside a REST Controller. When the system adds an admin UI or handles cancellations via a message queue, the new flow may bypass that rule. If the rule belongs to the `Order` model, every path invoking cancellation passes through the same safeguard.

Layering helps:

- **Separate responsibilities:** each layer focuses on one category of decisions.
- **Protect the domain model:** business rules do not depend on protocols or storage mechanisms.
- **Make testing easier:** domain rules can be tested without starting a web server or database.
- **Replace technical details:** JDBC can be swapped for JPA or a message broker vendor changed with minimal impact on business logic.
- **Clarify boundaries:** the team knows which logic belongs to the use case, which belongs to the domain model, and which belongs to infrastructure.

Layering does not automatically produce a good design. If layers merely forward calls or split code mechanically, the system can still be complex. Value comes from placing responsibilities accurately and maintaining dependency discipline.

## 3. Responsibilities of Each Layer

### 3.1. Presentation Layer

Presentation is the entry and exit point of the application. This layer can accept HTTP, a command-line interface, messages from another system, or user actions.

Typical responsibilities include:

- Reading and validating input structure at the protocol level, such as whether JSON contains required fields.
- Authenticating identity and passing user information or permissions into the use case.
- Converting the request into an Application command or input model.
- Invoking the appropriate use case and converting the result into a response.
- Translating errors into appropriate HTTP status codes or communication messages.

Presentation should not decide domain rules such as whether an order can be cancelled, how total amounts are calculated, or conditions for confirming payment. Those rules must be protected in the domain model or an appropriate domain service.

For example, `OrderController` can receive `CancelOrderRequest`, convert it into `CancelOrderCommand`, and invoke `CancelOrderService`. The controller does not modify order state directly or access database tables.

### 3.2. Application Layer

Application represents the **use cases** provided by the system. This layer orchestrates the steps needed to fulfill a request using the domain model and the ports it requires.

Typical responsibilities include:

- Receiving a command or query from Presentation or another adapter.
- Loading the required Aggregate through a Repository.
- Invoking behavior on an Aggregate or Domain Service.
- Coordinating necessary components and services according to the use case sequence.
- Managing transaction boundaries, execution authorization, or use-case-level idempotency where appropriate.
- Returning the result in a suitable form for the caller.

Application typically does not contain core business rules. For instance, `CancelOrderService` can load `Order`, call `order.cancel(reason)`, and save it. Whether an order can be cancelled belongs to `Order` or a modeled domain policy, and should not reside solely in the Application Service.

An Application Service should also not become a dumping ground for all logic merely because its name contains `Service`. If a method repeatedly checks states, computes policies, and mutates many internal attributes, revisit the responsibilities of Entity, Value Object, Aggregate, or Domain Service.

### 3.3. Domain Layer

Domain is the heart of DDD design. It contains the model expressing how the business understands and solves the problem.

Common components:

- **Entity:** an object with an identity and lifecycle, such as `Order` or `Customer`.
- **Value Object:** an object defined by its value, such as `Money`, `Address`, or `Quantity`.
- **Aggregate:** a consistency boundary with an Aggregate Root protecting invariants.
- **Domain Service:** a business rule that does not naturally belong to a specific Entity or Value Object.
- **Domain Event:** a business event that has occurred and is meaningful to the domain.
- **Repository interface:** a contract for loading and saving an Aggregate without depending on a specific storage mechanism.

Domain should express rules using the ubiquitous language of the Bounded Context. For example, `order.confirm()` expresses business intent more clearly than setting a raw status number directly.

Domain should not depend on HTTP, JSON, JPA, SQL, dependency injection frameworks, or message brokers. Those details belong to layers outside the domain model.

### 3.4. Infrastructure Layer

Infrastructure provides ways to fulfill the technical needs requested by Application or Domain.

Examples:

- Implementing a Repository with JPA, JDBC, or another database.
- Sending emails, SMS, or notifications through external providers.
- Sending and receiving messages via Kafka, RabbitMQ, or similar systems.
- Connecting to partner APIs, payment gateways, or shipping providers.
- Providing file storage, caching, logging, and tracing mechanisms.

Infrastructure may depend on libraries, frameworks, and the domain model to implement contracts. This dependency direction allows the technical layer to know how to fulfill an interface defined by an inner layer, while the domain model does not need to know implementation details.

## 4. The Dependency Rule: Pointing Inward

The key rule is that **source code in outer layers may depend on inner layers; inner layers must not depend on details of outer layers**.

In the four-layer model, a simple view is:

```mermaid
flowchart TD
    P[Presentation] --> A[Application]
    A --> D[Domain]
    I[Infrastructure] --> D
    B[Composition Root / Bootstrap] --> P
    B --> A
    B --> D
    B --> I
```

Arrows represent source-code-level dependencies. Presentation calls Application use cases. Application uses the Domain model. Infrastructure implements contracts defined by inner layers, such as Repository interfaces. The Composition Root is where concrete implementations are instantiated and wired to interfaces.

What matters is not that every runtime call moves in one direction. When Application calls `orderRepository.save(order)`, the executing object may be `JpaOrderRepository` in Infrastructure. At compile time, Application only knows the `OrderRepository` interface; JPA details do not leak back into Application or Domain.

### 4.1. Source Code Dependencies and Runtime Execution Flow Differ

These two concepts are often confused:

- **Dependency direction:** which layer or module must know the types, interfaces, or source code of which module in order to compile.
- **Runtime call flow:** when the program runs, which objects calls pass through and which adapters perform the work.

An inner layer can invoke an interface it defines itself while the object implementing that interface sits in an outer layer. This is how Dependency Inversion works.

### 4.2. Dependencies to Avoid

The following examples bind the domain model to external details:

- Entities carrying `@Entity`, `@Column`, or depending directly on an ORM when the team wants to keep Domain pure.
- A Domain Service calling `RestTemplate`, `WebClient`, or an HTTP client directly to invoke a partner.
- Entities directly reading `HttpServletRequest` or retrieving user info from a web session.
- Domain directly calling `KafkaTemplate` to publish a message.
- An Application Service querying SQL or depending on concrete database classes.

Some projects accept annotations or frameworks in the model as a practical trade-off. That is an architectural choice to weigh carefully, as it increases coupling and makes replacing technology or testing independently harder.

## 5. Dependency Inversion Principle and Ports

The **Dependency Inversion Principle (DIP)** is a SOLID principle: high-level modules should not depend on low-level modules; both should depend on abstractions. Abstractions should not depend on details; details should depend on abstractions.

In DDD architecture, this is usually achieved by having the inner layer define the contract it needs, while Infrastructure provides the implementation.

### 5.1. Repository Interfaces Owned by Inner Layers

For example, Domain needs the ability to save and load `Order`. Domain defines the contract:

```java
package com.example.order.domain;

import java.util.Optional;

public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}
```

Infrastructure implements that contract using JPA:

```java
package com.example.order.infrastructure.persistence;

import com.example.order.domain.Order;
import com.example.order.domain.OrderId;
import com.example.order.domain.OrderRepository;
import java.util.Optional;

public final class JpaOrderRepository implements OrderRepository {
    private final SpringDataOrderRepository database;
    private final OrderMapper mapper;

    public JpaOrderRepository(
            SpringDataOrderRepository database,
            OrderMapper mapper) {
        this.database = database;
        this.mapper = mapper;
    }

    @Override
    public Optional<Order> findById(OrderId id) {
        return database.findById(id.value()).map(mapper::toDomain);
    }

    @Override
    public void save(Order order) {
        database.save(mapper.toEntity(order));
    }
}
```

The types `SpringDataOrderRepository`, `OrderMapper`, `Order`, `OrderId`, and the mapping methods are assumed to be defined in the project. The snippet illustrates dependency direction: `JpaOrderRepository` knows `OrderRepository` and the Domain model; Domain does not know JPA.

### 5.2. Ports for External Services

Application may need to call an external system to send notifications or request payment. Instead of depending on a vendor SDK, Application defines an interface describing the needed capability:

```java
package com.example.order.application.port;

public interface PaymentGateway {
    PaymentResult requestPayment(PaymentRequest request);
}
```

Infrastructure implements `PaymentGateway` using a concrete HTTP client or SDK. Application only knows the contract, so the vendor can be swapped or a fake implementation used during testing.

### 5.3. Where Should Interfaces Be Placed?

There is no single location for every interface. Contracts should be placed near the module that has the need and owns their meaning:

- `OrderRepository` typically lives in Domain if it represents loading/saving an Aggregate and is part of the domain model.
- `PaymentGateway` can live in Application if it is an external capability that a use case needs to complete a workflow.
- An integration port can belong to Domain if a domain rule genuinely needs to express it, while avoiding putting protocols or vendor details into the domain contract.

The key point is that the inner module defines the abstraction in its own language and needs; Infrastructure depends on that abstraction to provide the implementation.

## 6. Use-Case Processing Flow Across Layers

Consider the place-order use case. A customer submits a request to order several products. The application needs to validate input, create the order model, protect rules, and save it.

```mermaid
sequenceDiagram
    actor User as Customer
    participant P as Presentation
    participant A as Application
    participant D as Domain
    participant R as Repository Port
    participant I as Infrastructure Adapter
    participant DB as Database
    User->>P: POST /orders
    P->>A: PlaceOrderCommand
    A->>D: Order.place(...)
    D-->>A: Order
    A->>R: save(order)
    R->>I: invoke implementation via interface
    I->>DB: INSERT / UPDATE
    DB-->>I: Save result
    I-->>A: Complete
    A-->>P: OrderId / use-case result
    P-->>User: HTTP response
```

The diagram focuses on a happy path. In a real system, the team also needs to determine how to handle errors, transactions, authorization, request idempotency, and emitted domain events.

### 6.1. Domain Protects the Rules

A concise example of the `Order` Aggregate:

```java
package com.example.order.domain;

import java.util.List;
import java.util.Objects;

public final class Order {
    private final OrderId id;
    private final List<OrderLine> lines;
    private OrderStatus status;

    private Order(OrderId id, List<OrderLine> lines) {
        this.id = Objects.requireNonNull(id);
        if (lines == null || lines.isEmpty()) {
            throw new IllegalArgumentException("An order must contain at least one line");
        }
        this.lines = List.copyOf(lines);
        this.status = OrderStatus.PLACED;
    }

    public static Order place(OrderId id, List<OrderLine> lines) {
        return new Order(id, lines);
    }

    public void cancel() {
        if (status != OrderStatus.PLACED) {
            throw new IllegalStateException("Only placed orders can be cancelled");
        }
        status = OrderStatus.CANCELLED;
    }

    public OrderId id() {
        return id;
    }
}
```

The snippet assumes `OrderId`, `OrderLine`, and `OrderStatus` are already defined. It illustrates that the conditions requiring an order to have at least one line and allowing only orders in `PLACED` state to be cancelled are protected in Domain. Real rules can be more complex, such as depending on payment or shipping.

### 6.2. Application Orchestrates the Use Case

```java
package com.example.order.application;

import com.example.order.domain.Order;
import com.example.order.domain.OrderId;
import com.example.order.domain.OrderRepository;

public final class PlaceOrderService {
    private final OrderRepository orders;

    public PlaceOrderService(OrderRepository orders) {
        this.orders = orders;
    }

    public OrderId place(PlaceOrderCommand command) {
        Order order = Order.place(command.orderId(), command.lines());
        orders.save(order);
        return order.id();
    }
}
```

This is a simplified example; command and ID types must be defined or imported accordingly. Application does not re-check every invariant of Order. It orchestrates creating the Aggregate and saving it via the Repository.

### 6.3. Presentation Translates the Protocol

A REST Controller can receive an HTTP DTO, convert it to `PlaceOrderCommand`, call the Application Service, and return the order ID. If a command-line interface or message consumer is added later, the new adapter can also call the same use case without duplicating domain rules.

### 6.4. Infrastructure Handles Persistence

The JPA adapter maps the Aggregate to a persistence entity, executes queries, and converts results back to the domain model. If the table structure changes, the mapping and implementation can be adjusted without introducing annotations or SQL into the Entity.

## 7. Transaction Boundaries and Domain Events

Application typically determines the scope of a use case and the required transaction boundary. Domain protects invariants within the Aggregate; Infrastructure executes transactions against the database or external systems.

A database transaction should normally ensure that changes to a single Aggregate are saved consistently. If a use case must coordinate multiple Bounded Contexts or external systems, do not assume everything can be wrapped in a single ACID transaction. In such cases, multi-step workflows, Domain Events, eventual consistency, and appropriate compensating mechanisms may be required.

For example, placing an order and reserving inventory may involve two contexts. Application coordinates the request; Inventory owns the reservation decision; Order owns the order lifecycle. A practical process may use events or a saga/process manager to handle cases where reservation fails or responses arrive late.

Domain Events are modeled in Domain when an event has business meaning. Publishing the event to a message broker is the responsibility of an integration mechanism or Infrastructure. When it is necessary to guarantee an event is sent after data commits, a Transactional Outbox can be used; Aggregates should not depend directly on Kafka or RabbitMQ.

## 8. Package and Module Organization

Directory organization should clarify responsibility boundaries. An illustrative structure for the Order Bounded Context:

```text
com.example.order
├── presentation
│   └── OrderController.java
├── application
│   ├── PlaceOrderService.java
│   ├── CancelOrderService.java
│   ├── command
│   │   └── PlaceOrderCommand.java
│   └── port
│       └── PaymentGateway.java
├── domain
│   ├── Order.java
│   ├── OrderId.java
│   ├── OrderLine.java
│   ├── Money.java
│   ├── OrderStatus.java
│   └── OrderRepository.java
├── infrastructure
│   ├── persistence
│   │   ├── JpaOrderRepository.java
│   │   ├── OrderEntity.java
│   │   └── OrderMapper.java
│   └── payment
│       └── HttpPaymentGateway.java
└── bootstrap
    └── OrderConfiguration.java
```

This is just one way to organize. A project can organize by feature first and divide layers inside, or separate each layer into its own build module. What matters is keeping dependency rules clear, even when packages live in the same directory.

### 8.1. Packages Alone Do Not Create Architectural Boundaries

Putting a class in a `domain` package does not guarantee it does not depend on Spring or JPA. Conversely, an `infrastructure` package can end up containing business code if the team misplaces responsibilities. Inspect imports, data types, call flows, and contract ownership.

### 8.2. Build Modules Can Enforce the Rules

For sufficiently large projects, layers can be separated into modules such as `order-domain`, `order-application`, `order-infrastructure`, and `order-bootstrap`. Build configuration can then prevent the Domain module from depending on frameworks or Infrastructure. For small projects, packages and code review rules may suffice; do not split modules solely to have more modules.

## 9. Distinguishing Layered Architecture from Tiered Architecture

These two terms are often used interchangeably, yet they describe two different perspectives:

| Concept | Description | Examples |
| --- | --- | --- |
| **Layer (logical layer)** | Separation of responsibilities and dependencies in source code. | Presentation, Application, Domain, Infrastructure. |
| **Tier (deployment tier)** | Separation into distinct processes or deployment environments. | Web server, application server, database server. |

An application with four layers can still be deployed as a single process. Conversely, a single tier can contain multiple layers. Separating tiers usually relates to scaling, security, operations, and network communication; separating layers relates to source code organization and responsibilities.

## 10. Relationship to Hexagonal Architecture and Clean Architecture

Layered Architecture is a way of dividing a system by responsibility. **Hexagonal Architecture (Ports and Adapters)** emphasizes that the model and use cases interact with the outside world through ports, while adapters translate specific protocols or technologies. **Clean Architecture** emphasizes dependency rings pointing inward toward inner policies.

The three approaches can be combined:

- Domain and Application sit on the inside, holding business policies and use cases.
- Interfaces or ports describe capabilities needed from the outside.
- Adapters in Presentation or Infrastructure implement concrete communication.
- The Dependency Rule keeps outer details depending on inner abstractions.

There is no need to debate architectural names if the team has clearly defined responsibilities, contracts, and dependency directions. A system can use logical layers while still organizing adapters according to Ports and Adapters.

## 11. Common Mistakes

### 11.1. Putting All Logic in the Application Service

An Application Service bloats when it decides every rule, checks states, and mutates Entity attributes directly. Move invariants and object behavior into Domain; keep Application in an orchestration role.

### 11.2. Coupling Domain to Frameworks and Databases

When Entities carry ORM annotations, invoke concrete repositories, or depend on web frameworks, the domain model becomes hard to test and technology hard to swap. Keep required contracts in inner layers and place implementations in Infrastructure when trade-offs permit.

### 11.3. Presentation Accessing Repositories Directly

Controllers calling Repositories and making business decisions bypass the Application Layer, fragmenting processing flows and making transactions hard to control. Invoke use cases through Application instead.

### 11.4. Infrastructure Containing Business Rules

If `JpaOrderRepository` decides whether an order can be cancelled or calculates policy-based fees, domain logic becomes tied to persistence technology. Repositories should focus on loading and saving Aggregates.

### 11.5. Creating an Interface for Every Class

Not every class needs its own interface. An abstraction is useful when it expresses a stable contract, boundary, or genuine replacement point. Creating interfaces just to mock every class can complicate the codebase without improving architecture.

### 11.6. Confusing Call Direction with Dependency Direction

Application can invoke a Repository interface whose implementation lives in Infrastructure. This does not violate the inward rule because Application only depends on the abstraction. Look at imported types and referenced modules at compile time.

### 11.7. Over-Layering

A small CRUD application may not need four complex package layers or multiple layers that merely forward data. The degree of layering should match the business complexity and need for change.

### 11.8. Sharing One Model Across All Bounded Contexts

Layering inside a context does not erase boundaries between contexts. Do not share internal Entities or Aggregates directly across multiple Bounded Contexts; use integration contracts and separate models on each side.

## 12. How to Verify a Layered Architecture

The team can verify the architecture through code reviews, module rules, or dependency analysis tools.

Helpful questions:

- Does Domain import web frameworks, ORMs, database drivers, or message brokers?
- Is Application orchestrating use cases, or is it holding business rules that belong in Domain?
- Does Presentation access Repositories directly or mutate Aggregate state itself?
- Does Infrastructure implement interfaces defined by inner layers?
- Do contracts use the language of the party that owns the need?
- Are there circular dependencies between packages or modules?
- Can Domain rules be tested without starting infrastructure?
- Can a persistence or communication adapter be replaced without modifying the domain model?

In Java, teams can use Gradle/Maven module structure, ArchUnit, or dependency check rules to detect certain violations automatically. Tools can only check rules that have been expressed; the team still needs code review to determine whether a layer is taking on the wrong responsibility.

## 13. Design Checklist

- [ ] Presentation handles only protocols, input/output, and invoking use cases.
- [ ] Application orchestrates use cases and defines units of work boundaries.
- [ ] Domain contains Entities, Value Objects, Aggregates, and appropriate business rules.
- [ ] Infrastructure implements persistence and external integrations.
- [ ] Dependency direction points toward inner models and policies.
- [ ] Interfaces are placed near the module that owns the contract's need and meaning.
- [ ] Domain does not depend directly on frameworks or infrastructure technologies when the goal is an independent model.
- [ ] No circular dependencies exist between layers or modules.
- [ ] Domain behavior is tested independently of infrastructure.
- [ ] Approaches for transaction management and Domain Event publishing are clearly defined.
- [ ] Layer boundaries are not confused with Bounded Context boundaries or deployment tiers.

## 14. Conclusion

Layered Architecture helps organize a DDD application by responsibility: Presentation receives interactions, Application orchestrates use cases, Domain protects the business model and rules, and Infrastructure provides technical mechanisms. The Dependency Rule keeps outer layers knowing about and implementing inner-layer contracts so the domain model is not constrained by UI, storage, or integration details.

When layering is combined with Dependency Inversion, interfaces are placed near where needs are owned, while concrete adapters live in infrastructure. As a result, the team can change technologies, test rules independently, and keep the codebase reflecting business language. The structure should fit the complexity of the problem; what matters is clear responsibilities and consistently maintained dependency directions.

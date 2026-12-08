# Placing Business Rules and Use-Case Orchestration in the Right Location

In an application following Domain-Driven Design (DDD), placing business rules and processing flows in the right components is just as important as naming classes or organizing packages. If controllers check every rule themselves, application services hold all business logic, or entities only have getters and setters, the system becomes hard to change and consistency becomes hard to control.

Application architecture helps divide responsibilities among the interface, use-case orchestration, domain model, and technical infrastructure. The application layer orchestrates a use case; the domain layer owns business rules and invariants; the infrastructure layer provides storage, messaging, and external system connections. Interface layers receive requests and translate them into appropriate calls.

This boundary lets the team change databases, frameworks, or protocols without rewriting domain rules. At the same time, the domain model can be tested independently and express the business using the ubiquitous language.

## After This Lesson

You can:

- Distinguish the responsibilities of the presentation, application, domain, and infrastructure layers.
- Explain why application services orchestrate use cases while the domain model protects business rules.
- Distinguish between application services, domain services, and infrastructure services.
- Design the processing flow of a use case across repositories, aggregates, transactions, and domain events.
- Place interfaces/ports at appropriate boundaries and have infrastructure provide implementing adapters.
- Handle queries, errors, authorization, and long-running workflows without misplacing layer responsibilities.
- Recognize warning signs such as fat controllers, anemic domain models, and framework-coupled domains.

## 1. Why Must Responsibilities Be Placed Properly?

Consider the confirm-order use case. When a customer clicks the confirm button, the system needs to load the order, check whether it can be confirmed, change its state, persist the data, and notify relevant parts.

If the controller does everything, it may have to know how to query the database, status rules, how totals are calculated, how events are sent, and how errors are handled. The controller becomes hard to test and coupled to multiple technologies.

If the application service contains every condition such as "an order must have lines", "a cancelled order cannot be confirmed", or "quantity must be positive", rules are separated from the object owning the state. Another use case might modify the order in a way that bypasses those conditions.

If entities only have getters/setters, rules lie scattered across services, controllers, and background jobs. This is a sign of an *anemic domain model*. The team struggles to tell where data validity is actually protected.

Conversely, if domain objects open database connections, send HTTP requests, or call message brokers themselves, the domain model becomes tied to infrastructure and hard to test independently.

Application architecture solves these problems by distinguishing:

- **What needs to happen in a use case?** The application layer orchestrates.
- **What is permitted to happen according to the business?** The domain layer decides and protects.
- **How are technical operations executed?** The infrastructure layer implements.
- **How do requests enter and results leave?** The presentation/interface layer handles communication.

## 2. Four Common Areas of Responsibility

A common organization includes presentation, application, domain, and infrastructure. These are logical boundaries; they can live in the same application and process.

| Area | Responsibility | Example in the confirm-order use case |
| --- | --- | --- |
| Presentation / Interface | Receives requests, validates input at the protocol level, and returns results | REST controller receives `POST /orders/{id}/confirm`. |
| Application | Orchestrates the use case, loads needed objects, manages transactions, and calls required ports | `ConfirmOrderHandler` loads the order, calls `order.confirm()`, and saves changes. |
| Domain | Expresses business concepts, behaviors, rules, and invariants | `Order` rejects confirmation if the order is not in a valid state or has no lines. |
| Infrastructure | Implements persistence, message brokers, email, HTTP clients, and technical details | JPA repository adapter saves the order; outbox adapter records events to be published. |

Dependency flow typically points inward toward the core:

```mermaid
flowchart TD
    P[Presentation / Interface]
    A[Application: use case handlers]
    D[Domain: entities, value objects, aggregates]
    Ports[Ports: repository, transaction, outbox]
    I[Infrastructure: database, broker, external APIs]
    P --> A
    A --> D
    A --> Ports
    I --> Ports
```

Arrows indicate source-code-level dependency direction. Application can call the interfaces/ports it needs; infrastructure implements those interfaces. Domain holds business rules and does not need to know which framework or storage technology an adapter uses.

### Layers Are Not Separate Servers

A project can deploy all four areas within a single Spring Boot application. Presentation, application, domain, and infrastructure can be packages or modules inside the same process. Splitting layers does not automatically mean splitting microservices.

Similarly, using multiple Java modules does not guarantee good architecture if every module has circular dependencies or directly accesses another's data. What must be protected are responsibility boundaries and dependency direction.

## 3. Presentation Layer: Translating Communication into Application Requests

The presentation layer includes REST controllers, GraphQL resolvers, web UIs, command-line interfaces, message listeners, or adapters receiving requests from another protocol.

Main responsibilities:

- Receive requests per protocol and identify the caller from authentication mechanisms.
- Validate basic input structure such as required fields, ID formats, or data types.
- Convert the request into a command/query or use-case invocation.
- Convert application results and errors into protocol-appropriate responses.

Controllers should not perform rules such as calculating totals per sales policy, determining whether an order may be cancelled, or deciding credit limits. Those rules belong to the domain model or corresponding application policy.

A condensed example:

```java
@RestController
@RequestMapping("/orders")
public class OrderController {
    private final ConfirmOrderHandler confirmOrder;

    public OrderController(ConfirmOrderHandler confirmOrder) {
        this.confirmOrder = confirmOrder;
    }

    @PostMapping("/{orderId}/confirm")
    public ResponseEntity<Void> confirm(@PathVariable UUID orderId) {
        confirmOrder.handle(new ConfirmOrder(new OrderId(orderId)));
        return ResponseEntity.noContent().build();
    }
}
```

The controller only converts the request into a command and returns a response. Spring annotations are details of the interface adapter; the use case does not need to know whether it is called via REST, messaging, or another interface.

### Input Validation Differs from Domain Rule Checking

Some checks belong to presentation because they concern request structure: is the JSON valid, is the ID formatted properly, is a required field missing?

Some checks belong to domain because they determine business validity: can a shipped order be cancelled, is reducing quantity permitted, does a refund exceed the amount captured?

Some checks belong to application because they depend on the use case or user permissions: is the caller authorized to perform the action on this order, is the current account allowed to access that customer's order? Although permission checks may be supported by a framework, use-case-level access policies should be enforced at the application boundary or a component invoked by application.

## 4. Application Layer: Orchestrating a Use Case

The application layer represents the use cases the system offers. Each use case describes a goal meaningful to an actor or calling system, such as:

- Create order.
- Confirm order.
- Cancel order.
- Record payment.
- Request refund.
- Look up order status.

An application service or command handler orchestrates the steps needed to complete a use case. It typically:

1. Receives the command or use-case parameters.
2. Checks permissions and required application-level preconditions.
3. Loads the aggregate or necessary data through a repository/query port.
4. Invokes behavior on an aggregate, entity, value object, or domain service.
5. Saves changes and manages transaction boundaries.
6. Records or forwards domain events according to the designed mechanism.
7. Returns an appropriate result to the caller.

The application layer knows the *sequence* to execute, but should not own core domain rules. For example, it can call `order.confirm()`, while deciding whether an order qualifies for confirmation belongs to `Order` or an appropriate domain service.

### Application Services Should Be Thin, Not Empty

"Thin" means the service does not contain duplicates of domain rules. It still bears responsibility for orchestration, transaction management, calling ports, coordinating multiple aggregates, or handling use-case results.

For instance, `PlaceOrderHandler` can call a pricing service, create the `Order` aggregate, save the order, and record an event publication request. These operations are use-case orchestration. Calculating prices per policy, checking quantities, or deciding whether an order can be confirmed belong to the business domain.

An application service so thin that it simply forwards everything to a giant domain service is also not a good design. Behavior should be placed in the object or service that owns the relevant rule.

### Command Handlers and Query Handlers

An application can separate state-changing operations from read operations:

- **Command handler** executes a request that may change state or produce business effects.
- **Query handler** returns data for display or decision support without altering business state.

Separating commands and queries gives each use case a clear goal. This does not require implementing full CQRS or using two databases. A query handler can read from a repository or a read model optimized for a screen.

## 5. Domain Layer: Where Business Rules Are Protected

The domain layer contains the core model and logic of the bounded context. Common building blocks include entities, value objects, aggregates, domain services, and domain events.

### Entities and Value Objects with Appropriate Behavior

An entity has an identity and lifecycle. It should expose behaviors expressing valid transitions rather than letting callers directly mutate every field.

A value object describes a value by its attributes and is usually immutable. It is suited to encapsulating calculations and rules tied to a value, such as `Money`, `Quantity`, `Address`, or `DateRange`.

For example, `Money` can prevent adding two amounts in different currencies without a conversion rule. `OrderLine` can enforce that quantity is greater than 0. `Order` can check status before confirming.

### Aggregate and Aggregate Root

An aggregate is a consistency boundary for a group of entities/value objects. The aggregate root is the entry point for external callers to request changes to that group. The root is responsible for protecting aggregate invariants.

For example, `Order` is the aggregate root managing order lines. Outside callers invoke `order.addLine(...)` or `order.confirm()` rather than mutating the line list and status directly. This keeps rules where sufficient information exists to protect them.

### Domain Service

A domain service holds business rules that are meaningful in the domain yet do not naturally belong to a specific entity or value object. For example, a policy determining a discount rate may depend on the customer, the order, and the time of application.

Domain services should express the ubiquitous language and avoid depending on protocols, databases, or frameworks. Do not push every business rule into domain services simply because you are unsure where to put them.

### Domain Event

A domain event records a business fact that has occurred, such as `OrderConfirmed`. It can let other parts of the same context react without forcing the aggregate to know every consumer.

Domain events belong to the domain model. Saving events, converting them into integration events, and sending them over a message broker are application/infrastructure responsibilities depending on the architecture. The domain does not need to call the broker itself.

## 6. Infrastructure Layer: Implementing Technical Mechanisms

The infrastructure layer supplies the details the core needs to interact with the outside world:

- Repository adapters using JPA, JDBC, or document databases.
- Adapters sending/receiving messages via Kafka, RabbitMQ, or similar services.
- HTTP clients calling payment gateways, shipping services, or partner APIs.
- Adapters sending emails, storing files, reading configuration, or calling search services.
- Transaction management, outbox, and observability mechanisms.

Infrastructure typically depends on interfaces/ports required by application or domain. For instance, application needs `OrderRepository`; infrastructure implements that interface using JPA.

```java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}

@Repository
public class JpaOrderRepository implements OrderRepository {
    private final SpringDataOrderRepository dataRepository;
    private final OrderMapper mapper;

    // Constructor and implementation methods omitted for brevity.
}
```

The interface is the contract needed by application. `JpaOrderRepository` is the technical adapter. When switching from PostgreSQL to another technology, the adapter can be replaced without changing how the use case requests saving an aggregate.

### Repositories Typically Work with Aggregate Roots

A repository in DDD typically provides ways to load and save an aggregate root, such as `OrderRepository` or `PaymentRepository`. Do not automatically create a repository for every table or child entity. If `OrderLine` belongs to the `Order` aggregate, accessing and modifying it should normally go through `Order`.

Reporting or screen queries can use a separate query service/read model without necessarily loading the entire aggregate just to display a few fields.

### Separating the Persistence Model When Needed

An ORM object does not have to be the domain entity. For simple models, the same class can be shared if it does not overly couple the domain to persistence. For complex domains, mapping between the domain model and persistence model prevents annotations, lazy loading, or ORM conventions from dictating business behavior.

Do not split classes purely out of dogma. Weigh mapping cost, domain complexity, testability, and actual coupling.

## 7. Distinguishing Three Types of Services

Names ending in `service` can easily cause confusion because they can hold very different responsibilities.

| Type | Question It Answers | Example | Typical Placement |
| --- | --- | --- | --- |
| Application service | Which steps must this use case orchestrate? | Load order, call `confirm()`, save order, and write outbox. | Application |
| Domain service | Which business rule does not naturally belong to an entity/value object? | Calculate discount policy based on multiple domain concepts. | Domain |
| Infrastructure service/adapter | Which technical mechanism fulfills a capability? | Call payment REST API, save via JPA, send email. | Infrastructure |

For example: `ConfirmOrderHandler` orchestrates the use case; `PricingPolicy` computes prices per domain rules; `JpaOrderRepository` saves the aggregate. Putting all three into a single `OrderService` class mixes responsibilities and reasons to change.

### A Quick Way to Tell Them Apart

- If the rule remains true even if REST is replaced by a command-line interface, it may be a domain rule.
- If the logic describes the sequence of steps to achieve a system goal, it is usually application.
- If the logic depends on HTTP, SQL, SDKs, file systems, or message brokers, it is usually infrastructure.

## 8. End-to-End Example: Confirming an Order

Suppose the `ConfirmOrder` use case has the rule: only orders in `ACCEPTED` state with at least one order line can be confirmed. On success, the order transitions to `CONFIRMED` and records the domain event `OrderConfirmed`.

### Domain Model Protects Invariants

```java
public final class Order {
    private final OrderId id;
    private final List<OrderLine> lines;
    private OrderStatus status;
    private final List<DomainEvent> events = new ArrayList<>();

    public void confirm() {
        if (status != OrderStatus.ACCEPTED) {
            throw new OrderCannotBeConfirmedException(id, status);
        }
        if (lines.isEmpty()) {
            throw new EmptyOrderCannotBeConfirmedException(id);
        }

        status = OrderStatus.CONFIRMED;
        events.add(new OrderConfirmed(id));
    }

    public List<DomainEvent> pullDomainEvents() {
        List<DomainEvent> pending = List.copyOf(events);
        events.clear();
        return pending;
    }
}
```

The example omits constructors, getters, `OrderId`, `OrderLine` types, and event definitions for brevity. The key point is that `Order` enforces confirmation conditions itself. Callers cannot simply set `status = CONFIRMED` and bypass invariants.

### Application Handler Orchestrates the Use Case

```java
public record ConfirmOrder(OrderId orderId) {}

public final class ConfirmOrderHandler {
    private final OrderRepository orders;
    private final TransactionRunner transactions;
    private final DomainEventOutbox outbox;

    public ConfirmOrderHandler(
        OrderRepository orders,
        TransactionRunner transactions,
        DomainEventOutbox outbox
    ) {
        this.orders = orders;
        this.transactions = transactions;
        this.outbox = outbox;
    }

    public void handle(ConfirmOrder command) {
        transactions.run(() -> {
            Order order = orders.findById(command.orderId())
                .orElseThrow(() -> new OrderNotFoundException(command.orderId()));

            order.confirm();
            orders.save(order);
            outbox.append(order.pullDomainEvents());
        });
    }
}
```

The interfaces `OrderRepository`, `TransactionRunner`, and `DomainEventOutbox` are ports needed by application. Infrastructure adapters supply concrete implementations. In this example, saving the aggregate and writing to the outbox must occur in the same transaction to avoid a case where the order is confirmed but the message to be published is never recorded.

A separate process can read the outbox and send integration events to the broker after the transaction commits. Consumers must handle redelivery or duplicate receipt safely. Application handlers should not hold database transactions open while waiting for a long network call.

### Interface Adapter and Persistence Adapter

The controller receives the HTTP request and calls the handler. `JpaOrderRepository` loads and saves the aggregate. An outbox adapter writes events to the outbox table. Adapters may use Spring, JPA, and a specific broker, yet the use case does not need to know those details.

Responsibility flow:

```mermaid
sequenceDiagram
    actor User as User
    participant API as OrderController
    participant App as ConfirmOrderHandler
    participant Repo as OrderRepository
    participant Domain as Order aggregate
    participant Outbox as DomainEventOutbox
    User->>API: POST /orders/{id}/confirm
    API->>App: ConfirmOrder(orderId)
    App->>Repo: findById(orderId)
    Repo-->>App: Order
    App->>Domain: confirm()
    Domain-->>App: OrderConfirmed (pending)
    App->>Repo: save(order)
    App->>Outbox: append(events)
    App-->>API: success
    API-->>User: 204 No Content
```

The diagram illustrates responsibilities in a use case. Technical details such as commit, rollback, and message publishing are handled by transaction/outbox adapters.

## 9. Transactions and Use-Case Boundaries

The application layer usually defines the transaction boundary for a write use case. It knows which operations must be saved as a consistent application-level outcome.

In the confirm-order use case, loading the order, invoking domain behavior, saving the aggregate, and writing to the outbox can live inside one database transaction. If an aggregate invariant is violated, the operation is not committed.

However, an application transaction does not mean every business step must sit inside a single large database transaction. A workflow spanning multiple bounded contexts or external systems is often long-running and cannot hold distributed transactions open throughout.

For example, confirming an order may require reserving stock in Inventory and capturing payment in Payment. Contexts can process independently, emit integration events, and coordinate via a process manager/saga. When a step fails, the workflow may need compensating actions such as releasing stock or voiding payment authorization. This is a workflow orchestration rule, not a reason to merge all data into one aggregate.

### Avoid Holding Transactions During External Calls

An HTTP call can take several seconds or time out. If a database transaction remains open while waiting, the system can hold locks for a long time, increasing contention and reducing throughput. Usually it is better to write necessary state and an outbox entry in a short transaction, then perform external communication after commit via a separate process.

### Controlling Concurrent Updates

Two requests might load the same aggregate simultaneously and both try to confirm or cancel it. Repositories and persistence mechanisms must protect concurrent updates using optimistic locking, version columns, or another appropriate mechanism. The domain model still checks invariants; persistence helps detect conflicts between concurrently updated versions.

## 10. Error Handling and Use-Case Outcomes

Different layers can raise different types of errors:

| Error Type | Example | Where Handled or Translated |
| --- | --- | --- |
| Input/protocol error | Malformed JSON, invalid ID | Presentation adapter |
| Resource not found | No order exists with the requested ID | Application handles repository outcome and returns a use-case error |
| Domain rule violation | Cancelled order cannot be confirmed | Domain throws or returns a domain result; application translates into an appropriate use-case result |
| Insufficient permission | Caller is not allowed to act on the order | Application/security policy boundary |
| Concurrency conflict | Order version has changed | Infrastructure detects; application decides response or safe retry |
| Infrastructure failure | Database or broker unavailable | Infrastructure reports failure; application/interface handles per operational policy |

Domain should not depend on HTTP status codes or Spring exception types. A presentation adapter can map `OrderCannotBeConfirmedException` to a `409 Conflict` response, while domain only needs to express the business reason.

For predictable business outcomes, some teams prefer result types such as `Result` or `Either` instead of exceptions. Whichever approach is chosen, distinguish business errors, input errors, and technical errors so callers handle them properly.

## 11. Queries and Read Models in Application Architecture

Not every request needs to load an aggregate. An order list screen may need order ID, buyer name, total amount, and status. Loading the entire aggregate for every row can be expensive and offers no invariant-protection benefit because queries do not mutate state.

A query handler can read via a query port or read repository:

```java
public record OrderSummary(
    OrderId id,
    String buyerName,
    Money total,
    OrderStatus status
) {}

public interface OrderQueries {
    Optional<OrderSummary> findSummary(OrderId id);
}
```

The application query handler calls `OrderQueries` and returns a DTO to presentation. The infrastructure adapter can run a SQL query projecting directly into the DTO or read from an asynchronously updated read model.

This is separating reads and writes at the use-case level. It does not require full CQRS, event sourcing, or two databases. Choose a level of separation suited to query complexity and scaling needs.

## 12. Package and Module Organization

A layered organization can look like this:

```text
orders/
  presentation/
    OrderController.java
    OrderRequest.java
    OrderResponse.java
  application/
    ConfirmOrderHandler.java
    ConfirmOrder.java
    OrderQueries.java
    OrderRepository.java
    TransactionRunner.java
    DomainEventOutbox.java
  domain/
    Order.java
    OrderLine.java
    OrderId.java
    Money.java
    OrderStatus.java
    OrderConfirmed.java
  infrastructure/
    persistence/
      JpaOrderRepository.java
      OrderMapper.java
    messaging/
      JpaDomainEventOutbox.java
      OutboxPublisher.java
```

This is just one layout. For larger projects, you can organize by feature/use case or bounded context first, then divide components inside. The key is avoiding presentation calling repositories directly and mutating domain state, or domain importing controllers, JPA repositories, and vendor SDKs.

### Where Should Ports Be Placed?

Ports should be placed on the side needing that capability. If application needs to load and save aggregates to complete use cases, `OrderRepository` can be a port belonging to application. If domain genuinely needs a capability to enforce a rule, an abstraction can be declared in domain, while avoiding letting domain depend on technical details.

Adapters implementing ports live in infrastructure. Which package an interface lives in should follow dependency direction and contract language, not a rigid rule that "every interface must live in a `ports` directory".

## 13. Testing by Responsibility Boundaries

Clear architecture helps tests focus on the behaviors needing verification:

- **Domain unit tests:** test invariants, entity/value object behavior, and domain services without a database or Spring context.
- **Application tests:** test that use cases orchestrate in the right order, handle missing aggregates, call repository/outbox, and apply transaction boundaries. Fakes or mocks can be used for ports.
- **Infrastructure integration tests:** test repository adapters, ORM mapping, transactions, outboxes, and connections to real brokers/databases or test containers.
- **Presentation/contract tests:** test requests/responses, status codes, authentication, and API or message contracts.

There is no need to test every getter or mock an entire framework in unit tests. Focus on rules and outcomes that matter to users and the business.

## 14. Common Mistakes

- **Fat controller:** controller validates protocols, queries data, computes business logic, saves data, and sends notifications all at once.
- **Application service containing all rules:** domain conditions are duplicated across multiple use cases and invariants are hard to protect.
- **Anemic domain model:** entities only have getters/setters; all behavior sits in procedural services.
- **Framework-coupled domain:** entities require Spring, HTTP requests, or a JPA session to perform core behavior.
- **Repository per table:** undermines aggregate roots and allows modifying child entities outside consistency boundaries.
- **Calling external systems in long transactions:** holds locks while waiting on the network and creates operational coupling.
- **Using domain events directly as integration events:** internal events are exposed as external contracts without versioning and semantics design.
- **Over-separating queries and writes:** creating many layers and infrastructure even when read/write needs are simple.
- **Calling infrastructure directly from domain:** the domain model knows how to run SQL or send messages, causing technical changes to bleed into rules.
- **Treating layers as microservices:** splitting packages or modules does not automatically create independent deployment boundaries.

## 15. Process for Placing a Responsibility in the Right Layer

When adding a new rule or processing step, ask in order:

1. Is this a protocol detail or request/response formatting? If yes, place it in the presentation adapter.
2. Is this the sequence to complete a use case, manage a transaction, or coordinate components? If yes, place it in application.
3. Is this a rule determining valid business state or domain meaning? If yes, place it in the appropriate entity, value object, aggregate, or domain service.
4. Is this how to access a database, broker, HTTP, files, or framework? If yes, place it in an infrastructure adapter.
5. Which component needs this capability? Declare the port on the consuming side and have an external adapter implement it.
6. Can the rule be tested without starting infrastructure? If not, re-examine dependency levels.
7. Does the use case span multiple bounded contexts or take a long time? If yes, design an asynchronous workflow, waiting states, and compensating actions instead of extending a local transaction.

## Conclusion

Application architecture in DDD maintains clear boundaries among communication, use-case orchestration, domain rules, and technical mechanisms. Presentation converts requests into application calls; application orchestrates and manages transactions; domain protects behavior and invariants; infrastructure implements ports with concrete technologies. When responsibilities are placed properly, the domain model preserves ubiquitous language, use cases become easy to test, and the system can change infrastructure with minimal impact on the core.

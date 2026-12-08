# Application Services Coordinate a Specific User Goal

In Domain-Driven Design (DDD), an application provides capabilities for users or other systems to accomplish business goals. For example: placing an order, confirming an order, registering a subscription, recording a payment, or requesting a refund. Each such goal is described as a **use case**.

An **Application Service** coordinates a use case. It receives a request, loads the necessary aggregates, invokes domain behavior, coordinates ports, and manages the transaction boundary. It knows the sequence required to accomplish the goal, but should not replace the domain model with a scattered collection of business conditions.

For example, the confirm-order use case might load `Order`, verify that the caller has permission to act, call `order.confirm()`, save the aggregate, and record the event to be published. `Order` protects conditions such as which statuses are allowed to confirm and whether the order has valid line items. The Application Service coordinates the steps; the Domain Model decides which behavior is valid according to business rules.

## After This Lesson

You will be able to:

- Explain a use case and the role of an Application Service in DDD architecture.
- Distinguish an Application Service from a controller, a Domain Service, and an Infrastructure Service.
- Design the input, output, and processing flow for a specific goal.
- Coordinate aggregates, repositories, domain services, and ports.
- Place input validation, authorization, and domain rules at the right boundaries.
- Define transaction boundaries and handle events after commit.
- Distinguish command use cases from query use cases.
- Handle errors, idempotency, asynchronous workflows, and testing of Application Services.

## 1. A Use Case Is a Goal the System Must Support

A use case describes a meaningful goal for an actor (a user or calling system). It is not merely an endpoint, a UI button, or an SQL statement.

For example, in a sales system:

| Actor | Goal | Possible use case |
| --- | --- | --- |
| Customer | Submit a purchase request | `PlaceOrder` |
| Sales representative | Confirm an eligible order | `ConfirmOrder` |
| Operations staff | Cancel an order according to policy | `CancelOrder` |
| Payment system | Record captured funds | `RecordPaymentCapture` |
| Support staff | Look up order status | `GetOrderDetails` |

A use case needs to clarify:

- Who or which system initiates it?
- What goal needs to be achieved?
- What input data is required?
- What conditions must be satisfied?
- Which aggregates or capabilities need to be coordinated?
- What are the success outcome and possible failure outcomes?
- Are there any side effects or events that need to be emitted?

When the goal and responsibilities are clear, an Application Service can provide an orchestration point that is easy to invoke and easy to test.

### A Use Case Is Not Synonymous with an Endpoint

A use case can be invoked via a REST API, a command-line interface, a message consumer, a background job, or an admin interface. For example, `ConfirmOrder` might be initiated from an employee's confirm button or from an automated workflow. Both adapters can invoke the same application handler.

Conversely, a single endpoint sometimes serves multiple use cases depending on the requested action. Therefore, you should not infer use case boundaries solely from URLs or controller names.

## 2. What Is an Application Service?

An Application Service is the component that exposes and coordinates an application capability. It resides in the application layer, between the communication adapters and the domain model.

An Application Service typically performs the following responsibilities:

1. Receives a command or use case parameters.
2. Identifies the caller context and checks application-level permissions when needed.
3. Loads the required aggregate or data via a repository/query port.
4. Invokes behavior on an aggregate, entity, value object, or Domain Service.
5. Coordinates multiple components in the proper business sequence.
6. Manages the transaction boundary and persists changes.
7. Records events/outbox entries or initiates the next step.
8. Returns the use case result to the caller.

An Application Service describes *how the application accomplishes a goal*. It should not own all rules about state, pricing, quantities, limits, or business conditions if those rules belong in the domain model.

### An Application Service Is Not a Controller

A controller is a communication adapter. It understands HTTP, JSON, routes, status codes, and how to translate protocol data. An Application Service understands commands and use case goals.

```java
@RestController
@RequestMapping("/orders")
public class OrderController {
    private final ConfirmOrderHandler confirmOrder;

    public OrderController(ConfirmOrderHandler confirmOrder) {
        this.confirmOrder = confirmOrder;
    }

    @PostMapping("/{orderId}/confirm")
    public ResponseEntity<ConfirmOrderResponse> confirm(
        @PathVariable UUID orderId,
        Authentication authentication
    ) {
        UserId actorId = UserId.from(authentication.getName());
        ConfirmOrderResult result = confirmOrder.handle(
            new ConfirmOrder(new OrderId(orderId), actorId)
        );
        return ResponseEntity.ok(
            new ConfirmOrderResponse(result.orderId().value(), result.status().name())
        );
    }
}
```

The controller translates the request into a command and the use case result into a response. It does not load `Order` itself, mutate state, or send messages. If a message consumer or CLI is added later, those adapters can invoke `ConfirmOrderHandler` without duplicating the workflow.

### An Application Service Is Not a Domain Service

A Domain Service contains a meaningful business rule that does not naturally belong to a specific entity or value object. An Application Service coordinates the use case and calls the Domain Service when needed.

For example, `PricingPolicy` may calculate a discount rate based on domain rules; `PlaceOrderHandler` loads the required information, calls `PricingPolicy`, creates `Order`, and saves the result. `PricingPolicy` does not need to know whether the use case was invoked from REST or a message.

### An Application Service Is Not an Infrastructure Service

An Infrastructure Service/Adapter implements technical details such as making HTTP calls, running SQL queries, sending emails, storing files, or publishing messages. An Application Service can invoke the ports it needs; infrastructure provides adapters that implement those ports.

## 3. Dividing Responsibilities Across Layers

A use case typically traverses the following areas of responsibility:

| Layer | Responsibility | Order confirmation example |
| --- | --- | --- |
| Presentation | Receives requests, validates protocol, parses data, and returns responses | REST controller reads `orderId`. |
| Application | Coordinates goal, use case authorization, loads aggregate, transaction, and result | `ConfirmOrderHandler` loads order and calls `confirm()`. |
| Domain | Protects invariants, behavior, and business rules | `Order.confirm()` checks status and order lines. |
| Infrastructure | Implements persistence, messaging, HTTP, and framework details | JPA repository, outbox publisher, HTTP adapter. |

```mermaid
flowchart TD
    A[Actor / External System]
    P[Presentation Adapter<br/>REST, UI, Message Listener]
    U[Application Service<br/>Use Case Orchestration]
    D[Domain Model<br/>Aggregate, Entity, Value Object]
    R[Ports<br/>Repository, Clock, Outbox, External Provider]
    I[Infrastructure Adapters<br/>Database, Broker, HTTP, Framework]
    A --> P --> U
    U --> D
    U --> R
    I -.implements.-> R
```

The diagram illustrates the logical direction of dependencies. Application invokes the abstractions it needs; infrastructure implements those abstractions. The domain model does not need to know whether the adapters use Spring, JPA, Kafka, or a specific provider.

## 4. Designing a Use Case Contract

An easy-to-understand use case usually has clear inputs and outputs. A command represents a request to change state or perform an action; a result describes what the caller needs to know after processing.

For example:

```java
public record ConfirmOrder(
    OrderId orderId,
    UserId actorId
) {}

public record ConfirmOrderResult(
    OrderId orderId,
    OrderStatus status,
    Instant confirmedAt
) {}
```

`ConfirmOrder` expresses intent. `ConfirmOrderResult` represents the outcome of the use case. You should not pass raw HTTP requests, `HttpServletRequest`, JPA entities, or SDK objects into an Application Service.

### Inputs Should Use Meaningful Types

If a parameter has clear domain meaning, use value objects such as `OrderId`, `CustomerId`, `Money`, `Quantity`, or `DateRange`. This helps prevent passing the wrong type by mistake and places validation in the right spot.

For example, `OrderId` should verify that its value is non-null; `Quantity` can enforce valid quantity constraints. The Application Service still validates command structure and use case preconditions, while domain objects protect their own invariants.

### Outputs Do Not Have to Be Aggregates

An Application Service typically returns a result or DTO tailored to the caller rather than returning a domain aggregate directly. This prevents communication adapters from depending on the internal structure of the aggregate and avoids accidental modifications to the object after the use case finishes.

For example, return `ConfirmOrderResult` or `OrderSummary` instead of returning the full `Order`. If the caller needs to read details, a separate query use case can return an appropriate read model.

### Commands and Queries Are Two Different Goals

- **Command use case** requests a state change or creates a business effect: `ConfirmOrder`, `CancelOrder`, `CapturePayment`.
- **Query use case** retrieves information for display or decision support: `GetOrderDetails`, `SearchOrders`.

A query typically does not need to load an aggregate for mutation. It can use a query service/read model that returns a DTO or projection. A command needs to load the aggregate root and invoke domain behavior to protect invariants.

## 5. Orchestrating a Use Case Without Duplicating Domain Rules

Suppose an order can only be confirmed when it is in the `ACCEPTED` status and has at least one order line. The Application Service should invoke domain behavior, while `Order` is responsible for checking those conditions.

```java
public final class Order {
    private final OrderId id;
    private final List<OrderLine> lines;
    private OrderStatus status;
    private Instant confirmedAt;
    private final List<DomainEvent> pendingEvents = new ArrayList<>();

    public void confirm(Instant now) {
        if (status != OrderStatus.ACCEPTED) {
            throw new OrderCannotBeConfirmedException(id, status);
        }
        if (lines.isEmpty()) {
            throw new EmptyOrderCannotBeConfirmedException(id);
        }

        status = OrderStatus.CONFIRMED;
        confirmedAt = now;
        pendingEvents.add(new OrderConfirmed(id, now));
    }

    public List<DomainEvent> pullDomainEvents() {
        List<DomainEvent> events = List.copyOf(pendingEvents);
        pendingEvents.clear();
        return events;
    }
}
```

`Order` does not know who is calling or whether the request arrived via HTTP or a message. It only protects the order confirmation rules and records the event after the behavior succeeds.

The Application Service loads the aggregate and invokes the method:

```java
public final class ConfirmOrderHandler {
    private final OrderRepository orders;
    private final OrderAccessPolicy accessPolicy;
    private final TransactionRunner transactions;
    private final IntegrationEventTranslator eventTranslator;
    private final IntegrationEventOutbox outbox;
    private final Clock clock;

    public ConfirmOrderResult handle(ConfirmOrder command) {
        return transactions.required(() -> {
            Order order = orders.findById(command.orderId())
                .orElseThrow(() -> new OrderNotFoundException(command.orderId()));

            accessPolicy.ensureCanConfirm(command.actorId(), order);
            order.confirm(clock.instant());
            orders.save(order);
            List<DomainEvent> domainEvents = order.pullDomainEvents();
            outbox.append(eventTranslator.translate(domainEvents));

            return new ConfirmOrderResult(
                order.id(), order.status(), order.confirmedAt()
            );
        });
    }
}
```

This example omits constructors, supporting types, and transaction/outbox implementations for brevity. `OrderAccessPolicy` represents a use-case-level authorization policy; if there is an authorization rule with specific business semantics, it can be modeled as a domain policy. `Order.confirm()` remains the place that protects the aggregate's invariants.

### Why Not Write All Conditions in the Handler?

If the handler itself checks the status, order lines, and confirmation conditions, another use case such as automatic confirmation might forget one of those conditions. The rules become duplicated, and it becomes unclear where the authoritative logic lives.

The handler should decide *when* to call `order.confirm()`. The aggregate decides *whether confirmation is allowed* based on its state and invariants.

## 6. Authorization and Validation in a Use Case

An Application Service is an appropriate boundary to ensure that a use case is executed only by an authorized actor. However, you must distinguish authentication, authorization, and domain invariants.

- **Authentication:** determines who the caller is; usually handled by the security adapter/framework.
- **Authorization:** determines whether the caller is allowed to execute the use case or operate on a specific resource; the application layer can call an access policy/authorization port.
- **Domain invariant:** determines whether the state is valid according to business rules; the aggregate/domain service is responsible.
- **Input validation:** determines whether the input structure and data types are valid; the adapter or command/value object checks this at the appropriate level.

For example, an employee may have the `CONFIRM_ORDER` permission, yet an order still cannot be confirmed if it has already been cancelled. The caller's permission does not override `Order`'s invariants.

### Avoid Trusting a Self-Declared Client Actor ID

You should not allow clients to send an arbitrary `actorId` and trust it as an authenticated identity. The adapter should extract the identity from the authenticated security context and pass it into the command or execution context. The Application Service can then use that identity to check permissions.

### Data Access Permissions Must Also Be Clear

Knowing an `OrderId` does not mean the caller is allowed to view or modify the order. The use case must check permissions against the loaded aggregate and avoid leaking data through response differences if security policy requires hiding the existence of a resource.

## 7. Repositories, Ports, and External Dependencies

An Application Service should not write SQL or call SDKs directly. It uses ports to request the capabilities it needs:

```java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}

public interface IntegrationEventTranslator {
    List<IntegrationEvent> translate(List<DomainEvent> events);
}

public interface IntegrationEventOutbox {
    void append(List<IntegrationEvent> events);
}

public interface TransactionRunner {
    <T> T required(Supplier<T> work);
}
```

Infrastructure implements the repository using JPA/JDBC, the outbox using a database, and the transaction runner using the framework's transaction mechanism. The Application Service depends on the contracts, not the adapter details.

### Ports Should Belong to the Side That Needs the Capability

If a use case needs to load/save an aggregate, `OrderRepository` can be declared in the application or domain layer depending on code organization and contract ownership. If a domain policy requires a capability with domain semantics, the abstraction can belong to the domain. What matters is that the interface does not expose SQL, HTTP, or ORM types.

### Do Not Let an Application Service Call External Systems Directly Inside a Long Transaction

An HTTP call can be slow or time out. If a database transaction remains open while waiting, the system can hold locks for too long. Typically, external data should be fetched before a write transaction if business rules allow, or the workflow should be split into asynchronous steps.

If external data can change between the time of reading and the time of commit, you need to determine snapshot semantics, validity windows, versioning, or re-verification mechanisms. Never assume that a value fetched before the transaction will always remain valid.

## 8. The Transaction Boundary Belongs to the Use Case

An Application Service typically defines which operations need to execute within the same local transaction. For example, confirming an order might include loading the order, calling `order.confirm()`, saving the aggregate, and writing to the outbox in a single transaction.

```mermaid
sequenceDiagram
    actor User as Staff
    participant API as Controller
    participant App as ConfirmOrderHandler
    participant DB as Database
    participant Order as Order Aggregate
    participant Outbox as Outbox
    User->>API: Confirm order
    API->>App: ConfirmOrder
    App->>DB: Load Order
    DB-->>App: Order
    App->>Order: confirm(now)
    Order-->>App: OrderConfirmed
    App->>DB: Save Order
    App->>Outbox: Append Integration Event
    App->>DB: Commit transaction
    App-->>API: ConfirmOrderResult
    API-->>User: Success
```

Saving the aggregate and writing to the outbox within the same transactional resource prevents the scenario where the order is committed but the message to be published is lost. A publisher dispatches the message after commit.

### A Transaction Should Not Span an Entire Distributed Process

If a use case needs to reserve inventory, call a payment gateway, and create a shipment across different systems, you should not keep a database transaction open while waiting for all systems to respond.

Instead, the Application Service can initiate a long-running process. Each step updates its aggregate in a local transaction, emits events, and awaits the next outcome. A Process Manager/Saga tracks progress, timeouts, and compensating actions.

### Optimistic Locking and Concurrent Updates

Two requests might load the same aggregate simultaneously and both try to confirm or cancel it. The repository/persistence layer needs a conflict-detection mechanism such as a version column or optimistic locking. The aggregate still protects its invariants; the application handles conflicts according to policy, potentially reloading and retrying if the operation remains valid.

## 9. Domain Events and Post-Use-Case Side Effects

When a domain behavior succeeds, the aggregate can record Domain Events. The Application Service retrieves these events and decides how to handle them:

- Invoke internal handlers within the same bounded context.
- Translate certain events into Integration Events.
- Write Integration Events to the outbox in the same transaction.
- Trigger a process manager or an asynchronous step.

Not every Domain Event needs to be published externally. The Application Service selects the events that match the integration contract.

### Do Not Send Messages Before Commit

If a message is sent before the database commits, consumers may act on a fact whose transaction later rolls back. If the database commits first and the message is sent directly afterward, a broker failure can cause the notification to be lost. The Transactional Outbox pattern solves this dual-write problem by writing the outgoing message in the same transaction as the business data.

An outbox typically delivers messages with at-least-once semantics, so consumers must be idempotent. The Application Service can generate an event ID/correlation ID or require the outbox mechanism to supply appropriate metadata.

## 10. Idempotency and Handling Duplicate Requests

A client may resend the same request upon timeout or a lost response. A message consumer may also receive a redelivered command. For use cases that produce side effects that must not be repeated—such as placing an order, capturing payment, or creating a subscription—idempotency should be considered.

A command can include a `requestId` or idempotency key. The Application Service stores the processed result by key within an appropriate scope. If it receives the same key with the same payload again, it returns the existing result instead of executing the side effect again.

```java
public record PlaceOrder(
    UUID requestId,
    CustomerId customerId,
    List<RequestedOrderLine> lines
) {}
```

An idempotency key needs a clear scope and expiration window. If the same key arrives with a different payload, the system should reject it or report a conflict rather than arbitrarily returning the old result.

Idempotency does not replace aggregate invariants or persistence unique constraints. It protects against repeated receipt of a request; the aggregate must still protect valid state under concurrent updates.

## 11. Handling Use Case Outcomes and Errors

An Application Service should distinguish business errors, input errors, authorization errors, and infrastructure failures. Presentation adapters can then map them into appropriate HTTP status codes or error formats.

| Situation | Example | Handling at the use case level |
| --- | --- | --- |
| Not found | No `Order` for ID | Return an `OrderNotFound` error or absent result depending on goal. |
| Business rule violation | Order is already cancelled and cannot be confirmed | Preserve the domain reason and map to an appropriate use case error. |
| Insufficient permissions | Staff member is not allowed to confirm this order | Reject before making any state changes. |
| Concurrency conflict | Order version has changed | Controlled retry or return conflict so caller can refresh. |
| Infrastructure failure | Database timeout | Report transient error and retry per policy if safe. |
| External source has not responded | Waiting for credit assessment | Return pending status or start an asynchronous workflow. |

Do not let the domain model depend on HTTP status codes, Spring exceptions, or SDK error types. The Application Service can translate domain outcomes into use case errors; the controller maps them further into HTTP responses.

### Exceptions or Result Types?

For unrecoverable errors such as a missing aggregate or an invariant violation, strongly typed exceptions can be appropriate. For expected business outcomes such as "not eligible" or "pending approval," a `Result`/`Decision` type can express the outcome more clearly than an exception.

What matters is that the caller knows whether the outcome is a normal business result or a technical failure requiring a retry or investigation.

## 12. Read Use Cases and Write Use Cases

The application layer can organize command handlers and query handlers separately:

```java
public interface OrderQueries {
    Optional<OrderDetailsView> findDetails(OrderId orderId);
    Page<OrderSummary> search(OrderSearch criteria);
}

public record OrderDetailsView(
    OrderId orderId,
    String customerName,
    List<OrderLineView> lines,
    Money total,
    OrderStatus status
) {}
```

A query handler does not need to load an aggregate if it only needs a projection for display. It can read from an SQL projection or read model. A command handler needs to load the aggregate root to invoke domain behavior.

This is read/write separation at the use case level. It does not require full CQRS, two separate databases, or Event Sourcing. Choose the level of separation appropriate to the actual complexity and needs.

## 13. Use Cases Involving Multiple Aggregates

A single goal may involve multiple aggregates. The Application Service coordinates each root through its repository, while each aggregate protects its own invariants.

For example, the place-order use case might involve `Order`, `InventoryItem`, and `Payment`. If they reside in the same bounded context, share the same database, and require atomic updates in a short operation, the application can use a local transaction across the involved aggregates.

If the process spans multiple contexts or external services, consider eventual consistency and a process manager/saga. The steps might be:

1. Create the order in `PENDING_ALLOCATION` status.
2. Publish `OrderPlaced` after commit.
3. Request Inventory to reserve stock.
4. Upon receiving `StockReserved`, request Payment authorization.
5. Upon receiving `PaymentAuthorized`, confirm the order.
6. If a step fails, execute compensating actions such as releasing stock or voiding authorization.

The Application Service coordinates the initial goal; the process manager manages the long-running progress. Do not turn a synchronous handler into a giant transaction just to avoid waiting states.

## 14. Organizing Application Services in the Codebase

There are several suitable ways to organize code:

```text
orders/
  presentation/
    OrderController.java
  application/
    ConfirmOrder.java
    ConfirmOrderHandler.java
    ConfirmOrderResult.java
    GetOrderDetailsHandler.java
    OrderQueries.java
    OrderAccessPolicy.java
  domain/
    Order.java
    OrderLine.java
    OrderRepository.java
    OrderConfirmed.java
  infrastructure/
    JpaOrderRepository.java
    JpaOutbox.java
```

Having one handler per use case can make processing flows clear, though it is not a mandatory rule. An application service class can group several related operations if they share the same responsibility and remain easy to understand. Avoid creating a giant `OrderService` that holds every use case, query, rule, and external integration.

### Naming After Goals

Names like `ConfirmOrderHandler`, `CancelOrderHandler`, or `RegisterCustomerHandler` express intent and goals. Generic names such as `process()`, `executeAction()`, or `handleRequest()` do not reveal the application capability.

### Avoid Mixing Use Cases Across Bounded Contexts

An Application Service should coordinate within its own bounded context. When coordination across multiple contexts is needed, use integration contracts or a process manager owned by whoever owns the cross-context workflow. Do not let one application service directly access the internal databases of every context.

## 15. Testing Application Services

Application Services are typically tested by replacing ports with fakes or mocks, and then verifying that the use case coordinates steps properly.

Cases worth testing:

- Loading the correct aggregate by ID.
- Checking permissions before mutating state.
- Calling the right domain behavior with the appropriate data and timestamp.
- Saving the aggregate after the behavior succeeds.
- Not saving or publishing events when the domain rejects the behavior.
- Writing to the outbox in the same transaction when events must be published.
- Returning the expected use case result.
- Handling not found, insufficient permissions, infrastructure failures, and concurrency conflicts.
- Handling duplicate requests according to the idempotency policy.

For example, a test can verify that when `order.confirm()` throws `OrderCannotBeConfirmedException`, the repository is not saved and the outbox is not appended to. This is orchestration testing; the specific invariants of `Order` should have their own unit tests in the domain layer.

### Different Testing Layers

- **Domain unit tests:** verify rules and invariants independently.
- **Application tests:** verify orchestration order, permissions, transaction contracts, and outcomes.
- **Infrastructure integration tests:** verify repositories, transactions, outbox, brokers, and adapters.
- **Presentation/contract tests:** verify request/response handling, validation, and API/message contracts.

There is no need to boot the entire Spring context for every application unit test if the handler can be tested with simulated ports. Use integration tests where real adapter and transaction behavior must be verified.

## 16. Common Mistakes

- **Fat Controller:** the controller executes queries, business rules, data persistence, and message publishing.
- **God Application Service:** a single service contains all use cases, domain logic, and integrations of an entire bounded context.
- **Application Service containing invariants:** domain conditions are duplicated and can be bypassed by another use case.
- **Domain Model reduced to getters/setters:** behavior is completely moved into the application service.
- **Application Service returning aggregates directly to the UI:** adapters depend on the domain structure and may expose the object graph.
- **Calling external systems inside long transactions:** increases locks, timeouts, and operational coupling.
- **Assuming one endpoint equals one use case by default:** ignores other adapters that may invoke the same capability.
- **Using commands for read operations:** mixes queries with state mutation.
- **Not checking resource-level permissions:** a caller with an ID can manipulate data they do not own.
- **Publishing messages before commit:** consumers may process a fact that was never persisted.
- **Not handling duplicate requests:** placing an order or charging a payment twice when a client retries.
- **Using distributed transactions for long-running processes:** holds resources too long and makes recovery difficult when an external system fails.
- **Testing handlers instead of testing the domain:** verifies orchestration while missing actual invariants.

## 17. Workflow for Designing an Application Service

When building a new use case, follow this sequence:

1. **Describe the goal:** write a single sentence stating the outcome the actor wants to achieve.
2. **Identify the actor and permissions:** who calls it, where does identity come from, and what permissions are needed?
3. **Design the command/query:** choose input data, domain types, and the returned result.
4. **Identify aggregates and ports:** which roots must be loaded, which providers called, and which projections read?
5. **Place rules in the domain:** which entity, value object, or domain service protects each condition?
6. **Write the orchestration sequence:** describe the steps to load, check, invoke behavior, save, and return the result.
7. **Define the transaction boundary:** which operations must commit atomically within a transactional resource?
8. **Design events and side effects:** which domain events are emitted, and which need to be translated into integration events?
9. **Design errors and idempotency:** how are not found, business rejection, timeout, duplicate requests, and conflicts handled?
10. **Identify long-running processes:** if there are asynchronous steps, what tracks state and compensating actions?
11. **Write tests by layer:** domain, application, infrastructure, and presentation.
12. **Review the language:** are the use case, command, and result names understandable by domain experts?

## Review Checklist

- [ ] The use case describes a specific actor goal.
- [ ] The Application Service has a clear name and input/output contract.
- [ ] The controller only handles protocol concerns and delegates to the use case.
- [ ] The application layer orchestrates without duplicating domain invariants.
- [ ] Aggregate roots are loaded via repositories and mutated through domain behavior.
- [ ] Domain Services only contain rules that do not naturally belong to a single entity/value object.
- [ ] Access permissions are verified at the appropriate boundary.
- [ ] Queries and commands are separated by effect.
- [ ] The transaction boundary has a reasonable scope.
- [ ] Events are recorded after domain behavior and published after commit via a safe mechanism.
- [ ] Idempotency is considered for requests with significant side effects.
- [ ] Cross-context processes have state, timeouts, and compensation when needed.
- [ ] Business errors, authorization errors, and infrastructure failures are distinguished.
- [ ] Returned results do not unnecessarily expose aggregates or persistence models.
- [ ] Tests cover domain rules and orchestration at the appropriate layers.

## Conclusion

An Application Service coordinates a specific goal of a user or system. It receives commands/queries, checks application-level permissions, loads data via ports, invokes domain behavior, manages transactions, and returns results. The domain model remains responsible for protecting invariants; infrastructure implements persistence and communication details; presentation handles protocol translation. When these boundaries are clear, use cases are easy to understand, easy to test, and can be invoked from multiple adapters without duplicating workflows or coupling the domain model to technology.

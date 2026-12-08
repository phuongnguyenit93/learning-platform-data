# Keeping the Application Layer Lean While Clearly Expressing Orchestration Flow

In Domain-Driven Design (DDD), the **Application Layer** exposes the use cases a system provides and coordinates the steps needed to complete them. This layer connects inputs from users or other systems to the domain model, Repositories, and integration ports. It decides which components to invoke and in what sequence, without becoming a dumping ground for core business rules.

A well-written Application Service reads like a script: load the required Aggregate, invoke domain behavior, save changes, and return the result. Being lean does not mean deleting steps or cramming everything into a one-liner; being clear does not mean creating a separate class for every tiny operation. The goal is to make the use case sequence directly visible while keeping each business decision with its rightful owner.

## 1. The Role of the Application Layer

The Application Layer describes what the system does to fulfill a request. It sits between inbound adapters—such as REST Controllers, CLIs, or message consumers—and the domain model plus outbound ports such as Repositories, Payment Gateways, or Notification Ports.

Responsibilities that typically belong to the Application Layer:

- Receiving a request already translated into a Command or Query.
- Loading Aggregates or needed data through Repositories/query ports.
- Invoking behavior on Entities, Aggregate Roots, Value Objects, or Domain Services.
- Coordinating the order of steps within the use case.
- Managing appropriate transaction boundaries.
- Calling integration ports when the use case must coordinate with external systems.
- Collecting outcomes, Domain Events, or feedback information.
- Returning results in a suitable form for the calling adapter.

The Application Layer should not compute pricing policies itself, decide whether an order can be cancelled, or directly mutate internal Aggregate fields. Those decisions belong to the domain model or domain policies.

### 1.1. The Use Case Is the Unit of Organization

A use case describes a goal an actor wants to accomplish through the system. For example:

- Placing an order.
- Confirming an order.
- Cancelling a subscription.
- Approving a credit request.
- Transferring funds between two accounts.
- Recording a payment.

Each use case can be represented by an Application Service, a command handler, or a clearly named method. Not every project must turn every use case into its own class; what matters is that its boundary and responsibilities are easy to recognize.

### 1.2. The Application Layer Is Not Where All Logic Lives

An Application Service can coordinate many steps and remain lean if each step delegates to the component responsible for it. It becomes bloated when it performs tasks itself such as:

- Checking and mutating internal Aggregate state directly.
- Calculating business policies instead of calling a Domain Service.
- Duplicating the same rules across multiple use cases.
- Writing SQL or depending directly on ORM APIs.
- Calling concrete HTTP clients or message brokers itself.
- Holding complex business branches that the domain model ought to protect.

## 2. "Lean" Means Keeping Responsibilities Accurate

An Application Service does not need the fewest lines of code at all costs. It needs minimal responsibilities and a clear sequence. If a use case has five business steps, expressing those five steps directly in the method can be good design.

| Task | Appropriate place |
| --- | --- |
| Translate HTTP request into a command | Presentation |
| Load Order by OrderId | Application via OrderRepository |
| Check whether order can be confirmed | Order Aggregate |
| Calculate discount policy spanning multiple concepts | Domain Service or Policy |
| Persist Order | Application calling Repository |
| Map Aggregate to SQL/JPA records | Infrastructure |
| Send messages via broker | Infrastructure via dispatcher/adapter |
| Decide which steps the use case invokes | Application |

### 2.1. Do Not Duplicate Domain Rules in Application

Avoid writing:

~~~java
public void confirm(OrderId id) {
    Order order = orders.findById(id).orElseThrow();

    if (order.status() != OrderStatus.DRAFT) {
        throw new IllegalStateException("Invalid status");
    }
    if (order.lines().isEmpty()) {
        throw new IllegalStateException("Order is empty");
    }

    order.setStatus(OrderStatus.CONFIRMED);
    orders.save(order);
}
~~~

This forces Application to both coordinate and protect invariants. Another use case might forget one of the two checks or update status differently.

Let the Aggregate own the rule:

~~~java
public void confirm() {
    requireStatus(OrderStatus.DRAFT);
    if (lines.isEmpty()) {
        throw new IllegalStateException("An empty order cannot be confirmed");
    }
    status = OrderStatus.CONFIRMED;
}
~~~

Application simply calls **order.confirm()**. When the rule changes, the team edits one authoritative location.

### 2.2. Do Not Push Every Line of Code Out of Application

Application can still:

- Validate inputs at the use case level.
- Identify the actor and check permissions via an appropriate port.
- Choose a workflow branch based on the result of a previous step.
- Translate domain outcomes into use case results.
- Define transaction boundaries.

That is orchestration, not misplaced domain logic. Having a few `if` statements in an Application method to choose the next workflow step is normal; trouble starts when it defines policies or invariants itself.

## 3. The Use Case Sequence Should Be Directly Readable

A use case typically follows an easily recognizable sequence:

1. Receive a Command or Query.
2. Load required data.
3. Check permissions or application-level preconditions if any.
4. Invoke domain behavior or a Domain Service.
5. Persist changes and record events under the consistency strategy.
6. Return the outcome.

~~~mermaid
sequenceDiagram
    actor User as Actor
    participant P as Presentation
    participant A as Application Service
    participant R as Repository
    participant D as Domain Model
    participant I as Infrastructure
    User->>P: Send request
    P->>A: Command
    A->>R: Load Aggregate
    R-->>A: Aggregate
    A->>D: Invoke business behavior
    D-->>A: Outcome / Domain Event
    A->>R: Save Aggregate
    R->>I: Execute persistence
    I-->>R: Save result
    A-->>P: Use case result
    P-->>User: Response
~~~

This is the general flow. Not every use case needs all steps; a query may simply read data, while a long-running workflow may require multiple interactions with Aggregates and external systems.

## 4. Example: Confirming an Order

Suppose the confirm-order use case has these requirements:

- Load order by ID.
- Only confirm draft orders.
- Order must have at least one line item.
- Save the new status.
- Return the order ID and post-processing status.

The first two conditions regarding status and line items belong to the `Order` Aggregate. Application coordinates loading, invoking behavior, and saving.

### 4.1. Command and Outcome

~~~java
public record ConfirmOrderCommand(OrderId orderId) {}

public record ConfirmOrderResult(
        OrderId orderId,
        OrderStatus status
) {}
~~~

The Command expresses the use case request. It should not contain HTTP-specific fields such as headers, cookies, or framework request objects.

### 4.2. Aggregate Root Protects Rules

~~~java
import java.util.List;

public final class Order {
    private final OrderId id;
    private final List<OrderLine> lines;
    private OrderStatus status;

    public void confirm() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException("Only draft orders can be confirmed");
        }
        if (lines.isEmpty()) {
            throw new IllegalStateException("An empty order cannot be confirmed");
        }
        status = OrderStatus.CONFIRMED;
    }

    public OrderId id() {
        return id;
    }

    public OrderStatus status() {
        return status;
    }
}
~~~

This is an abbreviated snippet; constructors and `OrderId`, `OrderLine`, and `OrderStatus` types are assumed defined. Real-world rules may require checking payment, stock reservations, or confirmation permissions depending on agreed policy.

### 4.3. Application Service Coordinates

~~~java
import java.util.Objects;

public final class ConfirmOrderService {
    private final OrderRepository orders;

    public ConfirmOrderService(OrderRepository orders) {
        this.orders = Objects.requireNonNull(orders);
    }

    public ConfirmOrderResult handle(ConfirmOrderCommand command) {
        Order order = orders.findById(command.orderId())
                .orElseThrow(() -> new OrderNotFound(command.orderId()));

        order.confirm();
        orders.save(order);

        return new ConfirmOrderResult(order.id(), order.status());
    }
}
~~~

The method above is concise yet expresses the full sequence: load order, invoke behavior, save, and return result. It does not need separate classes per line like `LoadOrderStep`, `ConfirmOrderStep`, and `SaveOrderStep` because those steps do not yet have independent logic or lifecycles.

### 4.4. Repository Is the Access Port

~~~java
import java.util.Optional;

public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}
~~~

Infrastructure implements the interface with JPA, JDBC, or another storage mechanism. Application depends only on the contract and knows nothing of table schemas.

### 4.5. Presentation Only Translates Protocols

A REST Controller receives the request, turns it into `ConfirmOrderCommand`, calls `ConfirmOrderService`, and maps the outcome into a response. The Controller never checks order status itself or mutates the Aggregate.

This separation allows the same use case to be invoked from a REST API, message consumer, or another interface without duplicating business rules.

## 5. Keeping Sequence Clear When a Use Case Has Multiple Steps

Not every use case simply loads one Aggregate and invokes one method. Application can coordinate many steps as long as each step has a clear purpose and responsibilities sit in the right places.

For example, applying a discount to an order:

1. Load `Order`.
2. Fetch related `Customer`.
3. Call `DiscountCalculator` to compute the discount amount.
4. Call `order.applyDiscount(discount)` so the Aggregate validates and applies it.
5. Save `Order`.
6. Return outcome.

~~~java
public final class ApplyDiscountService {
    private final OrderRepository orders;
    private final CustomerRepository customers;
    private final DiscountCalculator discounts;

    public ApplyDiscountService(
            OrderRepository orders,
            CustomerRepository customers,
            DiscountCalculator discounts
    ) {
        this.orders = orders;
        this.customers = customers;
        this.discounts = discounts;
    }

    public ApplyDiscountResult handle(ApplyDiscountCommand command) {
        Order order = orders.findById(command.orderId())
                .orElseThrow(() -> new OrderNotFound(command.orderId()));
        Customer customer = customers.findById(order.customerId())
                .orElseThrow(() -> new CustomerNotFound(order.customerId()));

        Money discount = discounts.calculate(customer.tier(), order.subtotal());
        order.applyDiscount(discount);
        orders.save(order);

        return new ApplyDiscountResult(order.id(), discount);
    }
}
~~~

This example assumes `Order` stores `CustomerId` and domain types are defined. The Application Service coordinates two Aggregates and invokes a Domain Service; `DiscountCalculator` holds the discount calculation policy; `Order` protects invariants when applying the result.

### 5.1. Use Private Methods When Naming a Meaningful Step

If a use case grows long, segments can be extracted into private methods:

~~~java
public ConfirmOrderResult handle(ConfirmOrderCommand command) {
    Order order = loadOrder(command.orderId());
    confirm(order);
    save(order);
    return resultOf(order);
}
~~~

Private methods are helpful when:

- Their names clarify a concept in the workflow.
- A step spans many lines and grouping helps readers see the high-level structure.
- A segment is reused within the same use case.
- Error handling or outcome conversion with distinct meaning needs isolation.

Avoid extracting every single-line call into a method just to make the main method look short. If readers have to jump across files to follow a linear flow, clarity drops.

### 5.2. Keep Orchestration Branches in Application

Some branches belong to the use case sequence rather than an Entity's invariant:

~~~java
if (reservation.accepted()) {
    paymentGateway.requestPayment(order.paymentRequest());
} else {
    order.reject(reservation.reason());
}
~~~

Application can decide the next step based on a port's or prior step's outcome. Still, conditions such as "a shipped order cannot be cancelled" must remain protected by the Aggregate even if Application checked beforehand.

## 6. Distinguishing Orchestration from Business Decisions

A practical way to keep Application Services lean is separating two questions:

- **What sequence must happen?** Usually belongs to Application.
- **Is the action valid under business rules and what is the domain outcome?** Belongs to Domain.

| Scenario | Application | Domain |
| --- | --- | --- |
| Confirming an order | Load `Order`, call `confirm()`, save. | Check status and `Order` invariants. |
| Transferring funds | Load two `Account`s, invoke appropriate behavior, manage use case. | Protect balance and per-account rules; Domain Service evaluates cross-account rules if needed. |
| Calculating shipping fee | Load required data, invoke policy, save result. | `ShippingCostPolicy` computes fee per domain rules. |
| Cancelling a subscription | Load `Subscription`, call `cancel()`, coordinate notifications. | `Subscription` decides cancellation rules within its lifecycle. |
| Approving credit | Load profile, invoke `CreditAssessment`, save result. | Credit policy evaluates eligibility and explains decision. |

### 6.1. Application Does Not Need to Know Every Domain Detail

Application needs to know which behavior to invoke and which outcome drives the next step. It does not need to know which fields the Aggregate updates, how totals are calculated, or which expressions check each invariant.

### 6.2. Domain Should Not Know Interface Flows

`Order` does not need to know which button the user clicked, which endpoint called it, or which HTTP response will be returned. The Domain only needs to express `Order`'s behavior and rules.

## 7. Commands and Queries in the Application Layer

The Application Layer typically has two kinds of use cases:

- **Command:** requests a state change or produces a business outcome.
- **Query:** requests reading data for display or decision support.

Commands usually load an Aggregate, invoke behavior, and persist. Queries can use a query service or read model to return data without loading full Aggregates.

| Kind | Examples | Common handling |
| --- | --- | --- |
| Command | ConfirmOrder, CancelOrder, ReserveInventory | Load Aggregate, invoke behavior, save changes. |
| Query | GetOrderDetails, SearchOrders, GetMonthlyRevenue | Query data or projection, return DTO/read model. |

Avoid creating one massive Application Service that handles every command and serves every screen. Splitting use cases by goal keeps responsibilities and data access clearer.

### 7.1. Queries Do Not Always Need Aggregate Repositories

If a screen only needs order ID, customer name, status, and total, a query service can return a projection directly. There is no need to reconstitute hundreds of Aggregates just to display a list.

This does not diminish the Repository's role. Repositories serve Aggregate loading/saving for domain behavior; query services serve read paths optimized for query use cases.

## 8. Transaction Boundaries Belong to the Use Case

The Application Layer typically defines the transaction scope for a use case. Transactions ensure required storage operations in a unit of work commit or roll back per persistence mechanics.

For example, confirming an order:

1. Begin transaction.
2. Load `Order`.
3. Call `order.confirm()`.
4. Save `Order`.
5. Commit.

In Spring, annotations can be placed on the Application Service:

~~~java
@Transactional
public ConfirmOrderResult handle(ConfirmOrderCommand command) {
    // load, invoke domain behavior, save, return
}
~~~

Annotations are a framework detail; another Transaction Manager or Unit of Work can be used. Never place transaction annotations or APIs inside Entities solely to control persistence.

### 8.1. Do Not Keep Transactions Open During Long External Calls

If a use case calls a payment gateway or partner over the network while a database transaction is open, the transaction can be prolonged by external latency or timeouts. This increases locking and data contention.

For simple flows, you can split steps into saving a pending state, calling the external system, and updating the outcome. For long or distributed workflows, use events, an Outbox, or an appropriate Saga/Process Manager.

### 8.2. Domain Events Are Published After Commit

Application can collect Domain Events from Aggregates and coordinate publishing after data commits. To avoid losing events between commit and publish, use a Transactional Outbox. The Aggregate merely records events; Application/Infrastructure manages persistence and delivery.

## 9. Coordinating Multiple Aggregates and Long Workflows

A use case may involve multiple Aggregates. Application is responsible for coordination, yet that does not mean all of them belong in one Aggregate or one massive transaction.

For example, an order placement workflow with inventory reservation and payment:

1. Create `Order` in pending-allocation status.
2. Record `OrderPlaced`.
3. Inventory receives reservation request and decides to accept or reject.
4. If reservation succeeds, workflow requests payment.
5. If payment succeeds, `Order` transitions to the appropriate status.
6. If a step fails, workflow executes compensating actions like releasing reservations or refunding per policy.

~~~mermaid
sequenceDiagram
    participant A as PlaceOrder Use Case
    participant O as Order
    participant I as Inventory
    participant P as Payment
    A->>O: create pending order
    O-->>A: OrderPlaced
    A->>I: request reservation
    alt Inventory reserved
        I-->>A: InventoryReserved
        A->>P: request payment
        alt Payment accepted
            P-->>A: PaymentReceived
            A->>O: confirm()
        else Payment rejected
            P-->>A: PaymentRejected
            A->>I: release reservation
            A->>O: reject(reason)
        end
    else Inventory rejected
        I-->>A: ReservationRejected
        A->>O: reject(reason)
    end
~~~

The diagram is a conceptual example. When steps execute asynchronously and span long durations, a Process Manager or Saga can own workflow progress state and react to events. Do not let a synchronous Application method span a workflow across multiple systems when execution time and network errors cannot be controlled within a single request.

### 9.1. When Should a Use Case Become a Process Manager?

Consider a Process Manager when:

- The workflow spans multiple messages or points in time.
- Multiple steps await responses from other systems.
- Progress state must be persisted to resume after process restarts.
- Timeouts, retries, and compensating actions exist.
- Different events may arrive in varying orders.

A short use case with a few sequential calls does not need a Process Manager. Use the simplest structure that fits the actual lifecycle of the workflow.

## 10. Error Handling and Use Case Outcomes

An Application Service must translate domain outcomes and technical errors into use case outcomes understandable by adapters.

Common outcome groups:

- Aggregate not found.
- Action invalid under domain state.
- Actor lacks permission to perform action.
- Invalid input data.
- External system rejected or timed out.
- Concurrent update conflict.

Do not catch all exceptions and return a generic success result. Also avoid forcing controllers to understand persistence exceptions or domain invariant details. Application can use meaningful exceptions or `Result` types to distinguish business errors from technical failures.

For example:

~~~java
public sealed interface ConfirmOrderOutcome {
    record Confirmed(OrderId orderId) implements ConfirmOrderOutcome {}
    record NotFound(OrderId orderId) implements ConfirmOrderOutcome {}
    record Rejected(String reasonCode) implements ConfirmOrderOutcome {}
}
~~~

Choosing exceptions versus `Result` depends on codebase conventions and how adapters handle outcomes. What matters is a clear use case contract that preserves outcome meaning.

## 11. Idempotency and Retries at the Use Case Level

Some commands can be sent repeatedly due to client retries, message broker redelivery, or timeouts leaving the caller unsure whether the previous attempt succeeded.

The Application Layer typically coordinates idempotency mechanisms:

- Accept an idempotency key or command ID.
- Check whether the request has already been processed.
- If already processed, return the recorded outcome.
- If not, execute the use case and persist the outcome with its identifier in an appropriate transaction.

Do not place this mechanism inside an Entity if it is a call-protocol or message-handling detail. Still, the Domain must protect invariants so duplicate commands never produce invalid state.

For message consumers, handlers must also handle duplicate events safely. Outbox and at-least-once delivery alone do not guarantee a consumer runs only once.

## 12. Ways to Keep Application Services Readable

Practical guidelines:

### 12.1. One Public Entry Point per Use Case Goal

Method names should express actions like `confirm()`, `cancel()`, or `place()`. Avoid a catch-all `execute(String action, Map data)` handling unrelated goals.

### 12.2. Name Steps After Business Concepts

Names like `loadOrder()`, `calculateDiscount()`, or `requestReservation()` reveal a step's meaning. Avoid overly technical names like `doStep1()`, `processData()`, or `handleEverything()`.

### 12.3. Keep the Main Flow Near the Top of the Method

Readers should see the key steps first. Minor details like error-code translation can live in clearly named helpers or adapters.

### 12.4. Avoid Meaningless One-Off Abstractions

Do not create an interface for every collaborator or a dedicated class for every line of code. An abstraction is useful when it represents a genuine boundary, contract, policy, or substitution seam.

### 12.5. Do Not Create a Generic BaseService Too Early

A `BaseService` packed with hooks, callbacks, and generics can obscure use case sequence. Use cases can share small helpers, yet should not be forced into a single pipeline when business flows differ.

### 12.6. Use Command and Result Objects When Contracts Are Complex

If a use case has multiple parameters or outcomes, Command/Result objects keep contracts clear and extensible. For a very simple operation, a single typed parameter may suffice; do not create wrapper objects merely to follow a rigid rule.

### 12.7. Use Dependency Injection at Boundaries

Repositories, Domain Services, and ports are passed via constructors. Never let an Application Service instantiate concrete JPA repositories, HTTP clients, or message producers itself.

## 13. Testing Application Services

Application Services should be tested to verify that the use case coordinates steps properly and returns expected outcomes. The Domain is tested separately for its invariants and rules.

Fake Repositories and fake ports can be used in unit tests:

~~~java
class ConfirmOrderServiceTest {
    @Test
    void confirmsAndSavesTheRequestedOrder() {
        InMemoryOrderRepository repository = new InMemoryOrderRepository();
        Order order = Order.draft(new OrderId("ORD-1"));
        order.addLine(new OrderLine(new ProductId("SKU-1"), 1));
        repository.save(order);

        ConfirmOrderService service = new ConfirmOrderService(repository);
        ConfirmOrderResult result =
                service.handle(new ConfirmOrderCommand(order.id()));

        assertEquals(OrderStatus.CONFIRMED, result.status());
        assertEquals(OrderStatus.CONFIRMED,
                repository.findById(order.id()).orElseThrow().status());
    }

    @Test
    void reportsNotFoundWhenOrderDoesNotExist() {
        InMemoryOrderRepository repository = new InMemoryOrderRepository();
        ConfirmOrderService service = new ConfirmOrderService(repository);

        assertThrows(
                OrderNotFound.class,
                () -> service.handle(
                        new ConfirmOrderCommand(new OrderId("MISSING"))
                )
        );
    }
}
~~~

`Order`, `OrderId`, `OrderLine`, `OrderStatus`, `InMemoryOrderRepository`, and `OrderNotFound` are assumed available. This example shows verifying the use case result and state persistence. Separate domain tests should verify an empty order cannot be confirmed and state remains unchanged when behavior is rejected.

### 13.1. Test Observable Behavior

Prioritize verifying:

- Use case outcome on success.
- Outcome when Aggregate does not exist.
- Domain behavior invoked with proper data via observable results.
- Changes saved or not saved depending on outcome.
- External ports called when required by the use case and skipped when prior conditions fail.
- Transaction and event flows in integration tests when needed.

Avoid overly brittle assertions on exact call counts of private helpers or ordering of calls with no business significance. Tests should protect behavior, not freeze internal structure.

## 14. Common Mistakes

### 14.1. Application Service Becomes a Transaction Script Holding All Rules

A long service that checks every status, computes prices, mutates attributes, and calls the database directly leaves the domain model passive. Move rules back to Aggregates, Value Objects, or Domain Services.

### 14.2. Application Service Just Forwards a Pointless Call

A class that merely calls a repository and invokes a setter with no use case boundary or orchestration responsibility may not need to exist. Consider whether it provides a useful entry point or just adds an extra indirection layer.

### 14.3. Extracting Every Line into Its Own Class

Creating `LoadOrderStep`, `ValidateOrderStep`, `ConfirmOrderStep`, `SaveOrderStep`, and `ResultBuilder` just to handle a small linear flow forces readers to jump across many files. Keep simple steps inside one use case.

### 14.4. Merging Many Use Cases into One Giant Service

An `OrderService` holding `place`, `confirm`, `cancel`, `refund`, `ship`, `return`, and `report` bundles unrelated reasons to change. Organize by use case goal or cohesive groups of behaviors.

### 14.5. Duplicating Domain Rules Across Multiple Use Cases

If `confirm` and `adminConfirm` both check status themselves, rules can drift apart. Let the Aggregate protect shared invariants; Application only coordinates what differs between use cases.

### 14.6. Putting HTTP Details Inside Commands

Commands must not contain `HttpServletRequest`, headers, or response objects. Adapters convert protocol data into meaningful use case inputs.

### 14.7. Letting Application Depend Directly on Concrete Infrastructure

If a use case instantiates `RestTemplate`, `KafkaTemplate`, or `EntityManager`, it becomes hard to test and replace. Use ports/interfaces with implementations in Infrastructure.

### 14.8. Keeping Transactions Open Across Long Network Workflows

Calling multiple external services inside a prolonged database transaction causes locks and timeouts. Split workflows into steps, waiting states, and events where appropriate.

### 14.9. Using One Framework Pipeline for Every Use Case

A shared pipeline can be useful for cross-cutting concerns like logging or authorization, yet should not obscure distinct business workflows. Keep specific workflows readable.

## 15. Workflow for Designing an Application Service

When building a use case, follow these steps:

1. **State the use case goal:** what outcome does the actor want to achieve?
2. **Define inputs and outcomes:** what data does the command/query need, and what result does it return?
3. **Sketch the business sequence:** what to load, which behavior to invoke, which ports are needed, and where to save?
4. **Assign rule ownership:** which invariants belong to which Aggregate, and which policies belong to which Domain Service?
5. **Define transaction boundary:** which changes must commit together?
6. **Write the main flow linearly:** let readers see the orchestration order in one method.
7. **Extract meaningful helpers:** extract only when a name clarifies a step or groups substantial detail.
8. **Handle errors and alternate branches:** clarify not found, rejected, timeout, retry, and compensation.
9. **Test the use case:** verify outcomes and significant interactions, while testing Domain separately.
10. **Re-evaluate for long workflows:** consider a Process Manager/Saga if state must persist across messages or time.

~~~mermaid
flowchart TD
    A[Identify use case goal] --> B[Design Command/Query and Result]
    B --> C[Sketch step sequence]
    C --> D[Place rules in Domain]
    D --> E[Identify Repositories and ports]
    E --> F[Choose transaction boundary]
    F --> G[Write Application Service around main flow]
    G --> H[Test use case and Domain]
    H --> I{Long or async workflow?}
    I -->|No| J[Keep direct use case]
    I -->|Yes| K[Evaluate Process Manager/Saga]
~~~

## 16. Checklist for Keeping the Application Layer Lean and Clear

- [ ] Every entry point has an easily named use case goal.
- [ ] The sequence of loading data, invoking behavior, and saving is clear.
- [ ] Application orchestrates without protecting Aggregate invariants itself.
- [ ] Domain rules reside in the right Entity, Value Object, Aggregate, or Domain Service.
- [ ] Repositories and external systems are accessed via abstractions.
- [ ] Presentation only translates protocols and invokes use cases.
- [ ] Command/Query and Result contracts are explicit.
- [ ] Transaction boundaries match the scope of changes.
- [ ] Transactions are not unnecessarily held open while calling external services.
- [ ] Domain Events are published under an appropriate post-commit/Outbox strategy.
- [ ] Long multi-step workflows have appropriate state persistence and recovery mechanisms.
- [ ] Helpers and abstractions are created only when they clarify responsibilities.
- [ ] Tests focus on use case outcomes and meaningful interactions.

## 17. Conclusion

The Application Layer in DDD should clearly reveal the sequence in which the system executes a use case. A lean Application Service typically loads an Aggregate, invokes domain behavior, coordinates required ports, persists changes, and returns an outcome. It neither re-implements rules already owned by Aggregates or Domain Services, nor introduces extra classes for every trivial step.

When a use case spans multiple steps, keep the main flow readable and use meaningful step names. For long or distributed workflows, move to a Process Manager or Saga when state persistence, retries, and compensation are required. Good design is measured not by line counts or class counts, but by how easily readers can understand the orchestration flow, locate business rules, and modify a step without tangling other responsibilities.

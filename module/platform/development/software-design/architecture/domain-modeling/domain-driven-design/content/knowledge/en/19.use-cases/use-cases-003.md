# The Load-Aggregate, Invoke-Behavior, Save-Changes Flow

In Domain-Driven Design (DDD), a use case often needs to locate an existing Aggregate, ask the Aggregate to perform business behavior, and persist the new state. This flow is the standard way the Application Layer collaborates with the Domain Model and Repositories:

1. Receive a request and identify the Aggregate to process.
2. Load the Aggregate Root via a Repository.
3. Invoke behavior on the Aggregate so it checks invariants and transitions state.
4. Persist changes within a transaction boundary.
5. Complete the transaction and handle follow-up work using an appropriate mechanism.

Each step has its own responsibility. The Application Service coordinates the use case; the Repository provides the Aggregate; the Aggregate protects business rules; Infrastructure performs storage and transaction management. If the Application Service mutates Aggregate fields directly, the Repository holds business rules, or the Domain Model calls the database itself, responsibility boundaries become blurred.

This article uses an order placement flow as an example to explain how to organize a complete use case, handle errors and transactions, and address scenarios involving multiple Aggregates or concurrent requests.

## 1. A Use Case Is the Coordination Point for a Business Goal

A use case describes a goal that a user or external system wants to complete, such as:

- Placing an order.
- Cancelling an order.
- Confirming a payment.
- Changing a shipping address.
- Approving a credit request.

A use case is not simply a CRUD method. It expresses a meaningful action for the business, complete with inputs, rules, outcomes, and failure scenarios.

For example, "placing an order" may require the order to be in Draft status, have at least one line item, and have valid quantities on every line. The use case finds the right order, asks the Aggregate to place it, and saves the result. The rule "whether an order can be placed" belongs to the domain model; the sequence of locating the order and saving it belongs to the Application Layer.

### 1.1. Distinguishing Command, Use Case, and Domain Behavior

These three concepts often appear together, yet they are not synonymous:

| Concept | Meaning | Example |
|---|---|---|
| Command | Data expressing the intent to perform an action | `PlaceOrderCommand` |
| Use Case / Application Service | Coordinates the steps to fulfill the intent | `PlaceOrderUseCase` |
| Domain Behavior | Business behavior and invariants on the model | `order.place()` |

A Command typically carries the data needed to identify the target and parameters of the action. It should not contain logic that mutates domain state.

The Use Case coordinates the components: loading the Aggregate, invoking behavior, saving changes, and orchestrating any required ports.

Domain Behavior lives inside an Entity, Value Object, Aggregate Root, or appropriate Domain Service. It is what decides whether a state change is valid under business rules.

### 1.2. Overall Flow

```mermaid
flowchart TD
    A["User / external system"] --> B["Controller or Inbound Adapter"]
    B --> C["Command"]
    C --> D["Application Use Case"]
    D --> E["Repository: load Aggregate"]
    E --> F["Aggregate Root"]
    F --> G["Invoke domain behavior"]
    G --> H["Repository: save changes"]
    H --> I["Commit transaction"]
    I --> J["Return use case result"]
    I --> K["Handle post-commit events / tasks"]
```

The diagram depicts the conceptual flow. Concrete execution may use a transaction interceptor, a Unit of Work, an ORM persistence context, or another storage mechanism. What matters is that all changes commit within the defined consistency boundary.

## 2. Step 1: Receive the Request and Build the Command

An Inbound Adapter, such as a REST Controller, receives data from an external protocol and translates it into an input model or Command for the Application Layer.

For example, a user requests to place an existing order:

```java
public record PlaceOrderCommand(OrderId orderId) {
    public PlaceOrderCommand {
        Objects.requireNonNull(orderId);
    }
}
```

The Command holds the identifier of the order to process. If the use case requires additional data, such as a confirmation code or delivery option, appropriate Value Objects or types can be added.

Do not pass the entire HTTP request, servlet objects, or ORM entities into the Command. Commands belong to the application boundary and must remain protocol-independent.

### 2.1. Where Should Input Checks Happen?

There are multiple levels of checks:

- **Structural checks:** required fields, ID formats, positive numeric values. These can be done in the adapter or when constructing the Command/Value Objects.
- **Access permission checks:** whether the caller is permitted to execute the use case on this order. Usually handled at the application/security boundary.
- **Domain invariant checks:** whether the order is in a state that allows placing, and whether it has order lines. Must be protected by the Aggregate.
- **Coordination checks:** whether additional data must be fetched or another port invoked to complete the use case. The application coordinates, while the corresponding business decision belongs in the domain model or an appropriate policy.

Do not move all checks into the Controller. The same use case might be invoked from REST, a message consumer, a batch job, or a CLI; business rules must apply regardless of the entry point.

## 3. Step 2: Load the Aggregate Root via Repository

After receiving the Command, the Application Service uses a Repository to load the target Aggregate.

```java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);

    void save(Order order);
}
```

The Repository abstracts how Aggregates are found and persisted. The application only needs to know this contract, not whether the data resides in PostgreSQL, MongoDB, or an in-memory implementation.

### 3.1. Why Load Through the Aggregate Root?

The Aggregate Root is the external entry point into the Aggregate. When a use case wants to modify an `Order`, it loads the `Order` Root and invokes behavior on the Root. If `Order` contains `OrderLine`, the application should not load an individual `OrderLine` separately and modify it directly, bypassing `Order`'s invariants.

For example:

```java
Order order = orders.findById(command.orderId())
    .orElseThrow(() -> new OrderNotFoundException(command.orderId()));
```

If the Aggregate is not found, the use case stops and returns an appropriate error outcome. Do not fabricate an empty `Order` just to continue an action that requires acting on an existing order.

### 3.2. Load Enough Data to Protect Invariants

The Repository must reconstitute the Aggregate in a valid state and provide the components that its behavior needs to enforce invariants.

If `order.place()` needs to inspect the order lines, the Aggregate must contain the required order lines. However, that does not mean the repository should load all related data from every other Aggregate.

For example, `Order` can hold `CustomerId` and `ProductId` instead of loading the full `Customer` and `Product`. If the use case needs to verify a condition from Inventory, the Application can call an appropriate port or coordinate a separate workflow.

Load only the data needed for the Aggregate and use case. A massive object graph increases query costs and easily crosses Aggregate boundaries.

### 3.3. Repositories Do Not Decide Behavior

A Repository is responsible for retrieving and storing Aggregates. It should not decide whether an order can be placed, whether it can be cancelled, or what discount applies.

Avoid APIs such as:

```java
public interface OrderRepository {
    void placeOrder(OrderId id);
    void cancelOrder(OrderId id);
    void applyDiscount(OrderId id, Money discount);
}
```

These methods turn the Repository into a container for business rules or procedures. Instead, load the Aggregate and invoke the corresponding behavior:

```java
Order order = orders.findById(id).orElseThrow(...);
order.place();
orders.save(order);
```

### 3.4. Not Every Use Case Needs to Load an Aggregate

A query that only displays a list of orders can use a Query Service or Read Model. There is no need to reconstitute full Aggregates if the goal is solely to read presentation data.

This article focuses on use cases that mutate business state. For read queries, a dedicated read model is typically more suitable and efficient.

## 4. Step 3: Invoke Behavior on the Aggregate

After loading the Aggregate, the Application Service invokes a method with business meaning. The Aggregate Root is responsible for checking conditions and protecting invariants before changing state.

For example, an `Order` might only be placed when it is in Draft status and has at least one order line:

```java
public enum OrderStatus {
    DRAFT,
    PLACED,
    CANCELLED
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
            throw new InvalidOrderTransitionException(
                "Only a draft order can be placed"
            );
        }

        if (lines.isEmpty()) {
            throw new EmptyOrderException();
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

This example is simplified to focus on the use case flow. In a real domain, the Aggregate might need to check credit limits, pricing policies, stock availability, or payment conditions. Determine which rules are internal invariants of `Order` and which belong to another Aggregate or Domain Service.

### 4.1. Why Invoke Behavior Instead of Setting Fields?

Do not write the following in an Application Service:

```java
order.setStatus(OrderStatus.PLACED);
```

This bypasses state transition rules. Another caller could set `PLACED` even if the order has no lines or has already been cancelled.

The `order.place()` method expresses business intent and centralizes validity checks in one place. When domain policy changes, the team updates the Aggregate's behavior rather than hunting down every place setting fields.

### 4.2. The Aggregate Protects Its Own Invariants

An invariant is a condition that must always hold true within the Aggregate's consistency boundary. For example:

- An Order cannot be placed without order lines.
- An OrderLine's quantity must be greater than zero.
- A cancelled order cannot be re-placed unless policy permits.
- Totals must be calculated from valid components according to agreed rules.

The Application may validate inputs or coordinate external conditions, but it should never be the sole guardian of invariants. If multiple use cases can modify an Order, all of them must go through the Order Root's behavior.

### 4.3. When Rules Involve Multiple Objects

If a behavior does not naturally belong to a single Entity or Value Object, a Domain Service can represent that decision. For example, a Pricing Service calculates prices based on product, quantity, and customer tier.

The Application Service can load the necessary data, call the Pricing Service, and pass the result into the Aggregate's behavior. A Domain Service should not take over repository and transaction orchestration from the Application.

If a rule needs to coordinate multiple Aggregates, examine the consistency boundary. Do not load multiple Aggregates and directly mutate their fields inside a single service just to finish one method.

## 5. Step 4: Save Changes via the Repository

After domain behavior completes, the Application Service asks the Repository to save the Aggregate:

```java
order.place();
orders.save(order);
```

Calling `save` expresses the intent to persist the new state through the repository contract. How the implementation carries that out depends on the persistence technology.

### 5.1. With JDBC or Self-Managed Persistence Adapters

The adapter can map the Aggregate into a persistence model, execute INSERT/UPDATE statements, and map results back. The Repository is responsible for persisting state in accordance with the contract.

Conceptual example:

```java
public final class JdbcOrderRepository implements OrderRepository {
    private final JdbcTemplate jdbc;
    private final OrderMapper mapper;

    public JdbcOrderRepository(
            JdbcTemplate jdbc,
            OrderMapper mapper) {
        this.jdbc = jdbc;
        this.mapper = mapper;
    }

    @Override
    public Optional<Order> findById(OrderId id) {
        return jdbc.query(
            "select id, status from orders where id = ?",
            mapper.rowMapper(),
            id.value()
        ).stream().findFirst()
         .map(row -> loadAggregate(row));
    }

    @Override
    public void save(Order order) {
        // INSERT or UPDATE the Aggregate per contract.
        // Execution runs within the active transaction.
    }
}
```

This is merely an illustrative skeleton; a real adapter must handle order lines, mapping, errors, optimistic locking, and SQL tailored to the schema. The application does not need to know those details.

### 5.2. With JPA and a Persistence Context

When a repository loads an Aggregate under a JPA transaction, the objects may become managed entities in the persistence context. When domain behavior mutates their state, the ORM can detect changes via dirty checking and issue SQL upon flush or commit.

Therefore, in a specific JPA implementation, calling `save(order)` after loading a managed Aggregate may not be technically required. However:

- The Repository contract may still define `save` to make the persistence intent explicit and maintain consistent usage across adapters.
- For detached Aggregates or new objects, the adapter may need `persist`, `merge`, or another mechanism.
- `save()` usually does not mean SQL has already been committed immediately.
- Constraint errors may only surface during flush or commit.

Do not let the application depend on the specific quirks of a single ORM. Define clear repository and transaction semantics in the architecture.

### 5.3. Save the Aggregate as a Business Unit

If `Order` contains `OrderLine` within the same Aggregate, saving `Order` must preserve the consistent state of the entire Aggregate. The adapter may write to multiple tables, but the application interacts through the Root.

Do not create a separate `OrderLineRepository` just because `OrderLine` has its own table. Table structure does not dictate Aggregate boundaries.

### 5.4. Do Not Publish Events Externally Before Commit

If domain behavior produces `OrderPlaced`, the event should only be published after the corresponding changes have been successfully persisted. If a message is sent before commit and the transaction subsequently fails, another system may receive an event describing a state that never existed.

A common approach is to store Domain Events or Integration Events in an Outbox within the same transaction as the Aggregate, and then have a separate process publish messages after commit. For smaller applications, an appropriate transaction synchronization mechanism can be used. Choose a mechanism that guarantees no success notification is dispatched before business data is committed.

## 6. Step 5: Define the Transaction Boundary

A use case that modifies an Aggregate typically needs a transaction wrapping loading, mutating, and saving the Aggregate. The goal is to ensure operations commit atomically within the chosen persistence boundary.

Conceptual flow:

```mermaid
sequenceDiagram
    participant U as PlaceOrderUseCase
    participant R as OrderRepository
    participant A as Order Aggregate
    participant DB as Database

    U->>DB: Begin transaction
    U->>R: findById(orderId)
    R->>DB: SELECT Order + OrderLines
    DB-->>R: Data
    R-->>U: Order Aggregate
    U->>A: place()
    A->>A: Check invariants and transition state
    U->>R: save(order)
    R->>DB: UPDATE Order / persist changes
    U->>DB: Commit
    DB-->>U: Success
```

The diagram uses a database for illustration; another repository might use a transaction manager or corresponding storage mechanism.

### 6.1. Transactions Wrap the Use Case

A common implementation in Spring places the transaction boundary on the Application Service:

```java
@Service
public class PlaceOrderUseCase {
    private final OrderRepository orders;

    public PlaceOrderUseCase(OrderRepository orders) {
        this.orders = orders;
    }

    @Transactional
    public void handle(PlaceOrderCommand command) {
        Order order = orders.findById(command.orderId())
            .orElseThrow(() ->
                new OrderNotFoundException(command.orderId())
            );

        order.place();
        orders.save(order);
    }
}
```

The annotation is a framework detail. A transaction decorator, interceptor, or Unit of Work can be used if you want the Application Layer to avoid direct Spring dependencies. Regardless of the approach, the transaction boundary still needs to enclose the relevant business operation.

### 6.2. Do Not Keep Transactions Open While Waiting on External Systems

Calling a Payment Gateway, sending an email, or waiting for a shipping carrier can take significant time and fail independently. Do not keep a database transaction open by default throughout an HTTP call or messaging wait.

If a use case needs to coordinate multiple systems, design an asynchronous workflow, intermediate states, an Outbox, a Process Manager, or a Saga as needed. Each short transaction protects one consistent change; long-running processes are managed through states and events.

### 6.3. Flush Is Not the Same as Commit

In an ORM, `flush` synchronizes changes from the persistence context to the database, yet the transaction may still be uncommitted. Only `commit` finalizes the transaction according to database semantics.

This means:

- `save()` may only register or prepare changes.
- `flush()` may cause SQL to execute and surface certain errors.
- `commit()` confirms the transaction succeeded.
- Only after commit do changes become visible to other transactions according to the configured isolation level.

Never return an "order placed successfully" message or publish an Integration Event before knowing the transaction has committed.

## 7. Error Handling in the Use Case Flow

A load-invoke-save flow can fail at multiple points. Classifying errors helps the application respond accurately and avoids turning every error into a generic message.

| Stage | Error example | Commonly appropriate handling |
|---|---|---|
| Receive Command | Malformed ID or parameter | Reject input at the boundary |
| Load Aggregate | Order not found | Return an appropriate business error, usually not found |
| Invoke behavior | Order is not in an allowed status | Domain rejects the state transition |
| Save changes | Unique constraint or invalid data | Adapter translates persistence error per contract |
| Commit | Deadlock, timeout, or connection error | Roll back and apply retry if safe |
| Post-commit | Message or notification delivery fails | Retry via Outbox or durable delivery mechanism |

### 7.1. Aggregate Not Found

If `findById` returns empty, the use case cannot proceed with behavior on the Aggregate. The application can throw `OrderNotFoundException` or return a typed error result.

Do not let `NullPointerException` serve as the representation for missing data.

### 7.2. Domain Rejects the Behavior

If the `Order` is in Cancelled status, calling `place()` may throw a domain error or return a rejection result. The application translates that error into a protocol-appropriate response, but should never alter state on its own to "work around" the error.

### 7.3. Persistence Errors and Rollbacks

If writing data fails, the transaction must roll back so partial changes are not left behind. Across multiple tables in the same database transaction, the transaction mechanism protects the atomicity of those changes.

If the use case already called an external system before the database rolled back, the external side effect is not automatically undone. This is why side effects should be separated from the transaction or handled via compensating workflows.

### 7.4. Retry Only When the Action Is Safe

Deadlocks or transient errors can be retried. However, do not blindly retry every exception.

Consider:

- Is the error truly transient?
- Has the previous transaction definitely rolled back?
- Can the use case run again without producing duplicate side effects?
- Is there an idempotency key or business key to identify duplicate requests?
- Could an optimistic locking conflict occur because another user updated the Aggregate?

A retry must start in a fresh transaction and reload the latest Aggregate. Never hold onto a stale object and repeat the operation on outdated state.

## 8. Handling Multiple Aggregates in One Use Case

A use case sometimes needs to work with multiple Aggregates. For example, placing an order might involve `Order`, `Inventory`, and `Payment`. However, do not merge them into a single Aggregate just because they participate in the same workflow.

### 8.1. Distinguishing Internal Invariants from Coordinated Workflows

If a rule must be protected immediately within one Aggregate, place it inside that Aggregate.

For example:

- `Order` protects whether the order can be placed.
- `Inventory` protects the quantity available to reserve.
- `Payment` protects the state of the payment transaction.

The Application Service coordinates operations in sequence. If `Inventory` reserves stock successfully but `Payment` fails, the workflow must release the reservation or transition to a pending state according to policy.

### 8.2. Do Not Directly Update Multiple Aggregates via Fields

Avoid patterns like:

```java
order.setStatus(PLACED);
inventory.setAvailableQuantity(inventory.getAvailableQuantity() - quantity);
payment.setStatus(AUTHORIZED);
```

This breaks each Aggregate's authority to protect its own invariants. Instead, each Aggregate exposes appropriate behavior through its Root:

```java
order.place();
inventory.reserve(reservationRequest);
payment.recordAuthorization(authorizationResult);
```

These behaviors must still be called within the proper workflow and transaction boundaries. If the Aggregates belong to different Bounded Contexts or databases, coordination typically requires messages/events and eventual consistency.

### 8.3. Using a Process Manager or Saga for Long Workflows

An order placement workflow might include:

1. Order is created.
2. Stock is reserved.
3. Payment is authorized.
4. Order is confirmed.
5. Shipment is created.

If a step fails, the workflow may need compensating actions. A Process Manager or Saga tracks workflow state and issues subsequent commands. This is a long-running orchestration responsibility, not an invariant of a single Aggregate.

Not every use case needs a Saga. For short operations within one database and one Aggregate, a regular transaction is usually sufficient.

## 9. Optimistic Locking and Concurrent Requests

When two users act on the same Aggregate concurrently, both may load the same version of data. Without protection, the second write can overwrite the first write's changes.

For example:

- Staff member A loads Order version 4.
- Staff member B also loads Order version 4.
- A places the order and saves version 5.
- B cancels the order based on version 4 and tries to save.

Optimistic locking detects that the version has changed and rejects the stale write.

### 9.1. Version on the Aggregate

A persistence model can include a version column:

```java
@Entity
public class OrderJpaEntity {
    @Id
    private UUID id;

    @Version
    private long version;

    private String status;
}
```

When updating, the ORM uses the version to verify whether the data changed since it was read. If the version no longer matches, the operation fails with an optimistic locking exception.

`@Version` is a persistence detail. The domain does not necessarily need to depend on this annotation; the adapter maps it and handles errors appropriately.

### 9.2. On Conflict, Reload and Re-Evaluate

Do not simply bump the version and overwrite. When a conflict occurs:

1. Roll back the current transaction.
2. Start a new transaction.
3. Reload the latest Aggregate.
4. Re-check whether the behavior is still valid.
5. Re-execute only if business rules still allow it.

For example, if someone already cancelled the order, another user must not automatically re-place it just because of a retry. The domain must evaluate the new state.

## 10. Idempotency and Handling Duplicate Requests

In systems with HTTP retries or at-least-once message delivery, the same Command can arrive multiple times. Without an identification mechanism, the use case might execute the action twice.

Idempotency means that re-processing the same request is recognized and does not cause unintended duplicate business effects.

You can use:

- A Request ID or idempotency key.
- A business key with a unique constraint.
- Aggregate state to reject repeated state transitions.
- A table storing command execution results.
- Inbox/Outbox when communicating via messages.

For example, calling `order.place()` a second time might be rejected because the `Order` is already in Placed status. That protects the invariant, though it may not suffice for every HTTP retry scenario: the client may need to receive the original success result rather than a state-transition error. In that case, the application can store the idempotency key and its corresponding result.

Idempotency should be designed around the semantics of each use case, not solely on whether a domain method can be called multiple times.

## 11. Complete Example: PlaceOrderUseCase

The preceding parts can be combined into a simple use case:

```java
public record PlaceOrderCommand(OrderId orderId) {
    public PlaceOrderCommand {
        Objects.requireNonNull(orderId);
    }
}

public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}

public final class PlaceOrderUseCase {
    private final OrderRepository orders;

    public PlaceOrderUseCase(OrderRepository orders) {
        this.orders = Objects.requireNonNull(orders);
    }

    // Transaction boundary is configured at the application boundary.
    public PlaceOrderResult handle(PlaceOrderCommand command) {
        Order order = orders.findById(command.orderId())
            .orElseThrow(() ->
                new OrderNotFoundException(command.orderId())
            );

        order.place();

        orders.save(order);

        return new PlaceOrderResult(
            order.id(),
            order.status()
        );
    }
}

public record PlaceOrderResult(
    OrderId orderId,
    OrderStatus status
) {}
```

The code shows the main sequence:

- The use case receives a Command.
- The Repository loads the Aggregate.
- The Aggregate executes behavior and protects invariants.
- The Repository saves the changes.
- The use case returns a meaningful result.

In production, a transaction boundary must wrap the `handle` method or be applied via an equivalent decorator. If `save` only registers changes in an ORM, `commit` performs the final write. If the adapter uses JDBC, the repository executes SQL within the active transaction.

### 11.1. What Should Not Appear in This Use Case?

The use case should not:

- Set `order.status` directly.
- Modify the `order.lines` collection directly.
- Recompute invariants that belong to `Order`.
- Execute SQL directly.
- Construct JPA objects in place of Aggregates.
- Publish Integration Events before commit.
- Load full `Customer`, `Product`, `Shipment`, and `Payment` objects when not needed for the behavior.
- Catch all exceptions and return a fake success result.

The use case should be clear and read like a business sequence.

## 12. Testing the Load, Invoke, and Save Flow

Domain behavior and application orchestration should be tested separately.

### 12.1. Unit Tests for the Aggregate

Verify that `Order` protects its own invariants:

```java
@Test
void cannotPlaceAnEmptyOrder() {
    Order order = Order.draft(
        new OrderId(UUID.randomUUID()),
        List.of()
    );

    assertThrows(
        EmptyOrderException.class,
        order::place
    );
}
```

This test requires no repository, database, or framework. It verifies a rule belonging to the Aggregate.

### 12.2. Application Tests with an InMemory Repository

Use a fake to verify that the use case loads and saves the Aggregate:

```java
@Test
void placesExistingOrder() {
    InMemoryOrderRepository repository =
        new InMemoryOrderRepository();

    Order order = TestOrders.draftWithOneLine();
    repository.save(order);

    PlaceOrderUseCase useCase =
        new PlaceOrderUseCase(repository);

    useCase.handle(new PlaceOrderCommand(order.id()));

    Order saved = repository.findById(order.id()).orElseThrow();

    assertEquals(OrderStatus.PLACED, saved.status());
}
```

The fake must have accurate semantics. If it holds the same mutable reference, the test could still pass even if the use case forgets to call `save`. You can use copies/snapshots or verify save interactions if calling `save` is part of the behavior under test.

### 12.3. Integration Tests for the Real Repository

Integration tests should verify:

- The Aggregate is loaded completely and mapped accurately.
- State changes are written to the database.
- Relationships with child parts of the Aggregate are persisted properly.
- Transactions roll back when errors occur.
- Optimistic locking works under concurrent updates.
- Constraints and migrations align with the schema.

Fakes cannot replace these checks.

### 12.4. Testing Use Case Transactions

You can simulate a failure after the Aggregate mutates but before the transaction commits, then verify that the database retains the previous state after rollback. Tests should run through the real transaction manager and persistence adapter.

Do not only assert that an exception is thrown; verify the persisted state after the transaction finishes.

## 13. Common Mistakes

**Letting the Controller call the Repository directly.** The Controller becomes the use case coordinator and may bypass domain behavior. Move the sequence into an Application Service.

**Letting the Repository execute business behavior.** Methods like `placeOrder(id)` hide loading the Aggregate and invoking behavior. Repositories should focus on loading and saving.

**Application Service mutating Aggregate fields.** This scatters invariants. Invoke meaningful domain methods instead.

**Loading the entire object graph.** Loading unrelated Aggregates increases query overhead and crosses consistency boundaries. Load only what is needed.

**Calling `save()` and assuming data is committed.** ORMs may defer SQL until flush/commit. Understand the transaction boundary and handle errors at the right stage.

**Publishing events before commit.** Other systems may receive notifications for a rolled-back change. Use an Outbox or a post-commit mechanism.

**Holding transactions open while calling external services.** Long wait times hold locks and resources. Split workflows or use asynchronous mechanisms.

**Grouping multiple Aggregates into one large transaction without reason.** Technical transactions do not replace invariant boundaries. For long processes, use intermediate states and eventual consistency when appropriate.

**Retrying on a stale Aggregate after an optimistic lock conflict.** Stale state is no longer reliable. Reload the Aggregate and re-evaluate behavior in a new transaction.

**Not handling duplicate Commands.** HTTP retries or message redeliveries can create duplicate effects. Define idempotency per use case.

**Testing only with fakes.** Application tests may pass while real SQL, mapping, constraints, or transactions fail. Write integration tests for adapters.

## 14. Checklist for Designing a Use Case That Mutates an Aggregate

Before finalizing a use case, review:

**Inputs and orchestration**

- Does the Command accurately express business intent?
- Does the use case have one clear goal?
- Does the Controller only translate protocols and invoke the use case?
- Are structural checks, access checks, and invariants placed in the right layers?

**Loading the Aggregate**

- Is the right Aggregate Root loaded?
- Does the Repository return the Aggregate in a valid state?
- Are enough components loaded to protect invariants?
- Are unnecessary Aggregates being loaded that the use case does not need?
- Is the not-found case handled explicitly?

**Domain behavior**

- Does the use case invoke a method with business meaning?
- Does the Aggregate check invariants and control state transitions itself?
- Are internal fields or collections being mutated directly?
- Do rules spanning multiple objects need a Domain Service or Policy?

**Saving and transactions**

- Does the Repository contract have clear semantics?
- Are changes persisted within an appropriate transaction?
- Is the difference between `save`, `flush`, and `commit` understood?
- Does rollback protect changes when an operation fails?
- Is optimistic locking or an appropriate concurrency mechanism in place?

**Events and side effects**

- Are Domain Events recorded in the right place?
- Are Integration Events published after commit or via an Outbox?
- Are transactions kept open while waiting on external APIs?
- Have retries and idempotency been considered?

**Testing**

- Are invariants unit tested directly on the Aggregate?
- Does the application flow have tests with appropriate fakes?
- Does the real Repository have integration tests?
- Have transaction rollback, mapping, constraints, and concurrency been verified where needed?

## 15. Conclusion

The load-Aggregate, invoke-behavior, save-changes flow is the core structure of a state-mutating use case in DDD. The Application Service receives a Command and coordinates; the Repository loads the Aggregate Root; the Aggregate protects its invariants and executes behavior; the Repository saves changes within an appropriate transaction.

The transaction boundary should wrap the changes that must commit together. While an ORM may use dirty checking, `save`, `flush`, and `commit` remain distinct concepts. Events and side effects should be handled after changes commit or via an Outbox. When a use case coordinates multiple Aggregates, each Aggregate must retain authority over its own rules; the Application or Process Manager manages the overall workflow.

A well-crafted use case reads like a concise business sequence in which each step invokes the component responsible for it. This keeps business rules in the domain model, orchestration flow in the application layer, and persistence details in infrastructure.

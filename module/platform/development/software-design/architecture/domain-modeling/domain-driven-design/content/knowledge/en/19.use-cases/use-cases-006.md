# Managing Transactions in the Application Layer

In Domain-Driven Design (DDD), the Application Layer coordinates use cases: receiving external intent, loading the required Aggregates, invoking domain behavior, persisting changes, and returning results. A key responsibility of this layer is defining the **transaction boundary** so changes that must remain consistent are committed or rolled back as a single unit.

A transaction should not be opened arbitrarily around individual repository statements, nor should it span an entire business process lasting minutes or crossing multiple systems. An appropriate boundary typically starts when a use case needs to read authoritative state and ends once changes within one consistency unit have been saved successfully.

The Application Layer decides which operations a use case coordinates and what the transaction encloses. The Domain Model remains responsible for protecting invariants; Repositories and Unit of Work handle persistence; Infrastructure provides the concrete transaction manager. This separation keeps business meaning intact without tying the domain to a database or framework.

## 1. What Is a Transaction in a DDD Application?

A transaction is a unit of work with commit or rollback rules. With relational databases, transactions typically rely on ACID properties:

- **Atomicity:** changes within the transaction either all succeed or are all aborted together.
- **Consistency:** a transaction transitions data from one valid state to another valid state according to enforced constraints.
- **Isolation:** concurrent transactions do not see or overwrite data in ways that violate the chosen isolation level.
- **Durability:** once committed successfully, data is persisted durably according to system guarantees.

In DDD, you must decide which consistency unit a transaction serves. A database transaction is typically used to persist the changes of one use case, especially when the use case mutates one Aggregate or a small set of Aggregates within a defined consistency boundary.

Transactions do not define business rules themselves. They only provide the technical mechanism to persist changes consistently. For example, a database transaction can ensure that order status updates and line-item updates commit together, yet the Aggregate must still verify whether the order is allowed to change.

### A Transaction Is Not Synonymous with an Entire Business Process

An order placement workflow might include:

1. Receiving an order placement request.
2. Validating and confirming the order.
3. Capturing payment through a payment provider.
4. Requesting the warehouse to reserve inventory.
5. Creating a shipment.
6. Sending a notification to the customer.

This is a business process that can be long-running and cross multiple systems. Do not hold a single database transaction open from step 1 through step 6. Steps outside the database have network latency, can fail independently, and cannot be rolled back with ordinary SQL commands.

Distinguish between:

| Concept | Scope | Example |
|---|---|---|
| Database transaction | A read/write unit within a single resource manager | Saving Order and an outbox record in the same commit |
| Application use case | A single capability exposed by the application | ConfirmOrder |
| Business process | A sequence of business activities that may be long-running | Ordering, paying, fulfilling, and shipping |
| Saga / Process Manager | Coordinates a business process across multiple transactions | Payment succeeds, then requests warehouse stock reservation |

A use case may contain one short database transaction. A business process may span multiple use cases and multiple transactions.

## 2. Why Does the Application Layer Usually Define the Transaction Boundary?

The Application Layer knows which use case is executing and which steps need coordination. It can determine:

- Which Aggregates must be loaded.
- Which domain behaviors will be invoked.
- Which Repositories must persist changes.
- Which changes must commit together.
- When a Unit of Work begins and ends.
- Which result is returned after commit.
- Which events must be forwarded after data has committed.

The Domain Layer should not open database transactions itself or depend on `EntityManager`, JDBC connections, or framework annotations. The Domain expresses only behavior and invariants.

The Infrastructure Layer implements transactions using concrete technology. The Application Layer uses abstractions or framework configuration to define the use case boundary.

A simple mental model:

    Interface / Adapter
          |
          v
    Application Use Case
       begin transaction
          |
          +--> load Aggregate
          |
          +--> invoke domain behavior
          |
          +--> save Aggregate
          |
          +--> commit
          |
          v
    Result to caller

The transaction boundary typically encloses the entire portion of processing that must remain consistent in the use case, rather than wrapping each individual write statement separately.

## 3. Transaction Boundaries and Aggregate Boundaries

An Aggregate is the consistency boundary of the domain model. The Aggregate Root protects invariants within that boundary. This forms the primary basis for transaction decisions.

For instance, the `Order` Aggregate contains `OrderLine`. When updating the quantity of a line item, the system may need to:

- Verify that `Order` is still in an editable status.
- Verify that the `OrderLine` belongs to `Order`.
- Validate the new quantity.
- Recalculate the total amount.
- Ensure the total amount and order limits remain valid.

Because this data belongs to the same Aggregate, a use case should load `Order`, invoke behavior on the root, and save the Aggregate in an appropriate transaction.

    OrderRepository.findById(orderId)
        -> order.changeLineQuantity(lineId, quantity)
        -> OrderRepository.save(order)
        -> commit

Do not open one transaction for `OrderLine` and another for `Order` if those changes must remain consistent together.

### A Transaction Does Not Always Contain Only One Aggregate

DDD encourages small Aggregates and confining immediate-consistency invariants within a single Aggregate. Nonetheless, a use case may need to update multiple Aggregates within the same database transaction if business and architectural requirements demand that atomicity.

For example, transferring funds between two accounts in the same bounded context may require debiting the source account and crediting the destination account in a single transaction so there is never a state where money is deducted without being credited.

However, frequently updating multiple Aggregates in the same transaction can signal that:

- Related invariants sit outside Aggregate boundaries.
- Aggregates may be poorly partitioned.
- The use case actually calls for a multi-step workflow with eventual consistency.
- Transactions are growing too broad and prone to contention.

Do not treat "one transaction may write to strictly one Aggregate" as an absolute law. Identify the business consistency requirements and keep transactions as small as possible while still satisfying those requirements.

## 4. How Application Services Coordinate Transactions

An Application Service or command handler is usually the entry point of a use case. It loads data, invokes domain behavior, saves changes, and returns a result.

For example:

    public final class ConfirmOrderHandler {
        private final OrderRepository orders;

        public ConfirmOrderHandler(OrderRepository orders) {
            this.orders = orders;
        }

        public ConfirmOrderResult handle(ConfirmOrderCommand command) {
            Order order = orders.findById(command.orderId())
                    .orElseThrow(OrderNotFoundException::new);

            order.confirm();

            orders.save(order);

            return ConfirmOrderResult.confirmed(order.id());
        }
    }

In this example, the handler expresses the application-level business sequence. Transactions can be applied via a decorator, interceptor, transaction runner, or annotation on the application entry point depending on the stack.

Key points:

- The Application Service should not rewrite `Order`'s invariants itself.
- The Aggregate Root executes `confirm()` and rejects invalid state transitions.
- The Repository is responsible for saving the Aggregate.
- The transaction manager guarantees changes commit or roll back.
- Success outcomes should only be announced after commit succeeds.

### Do Not Let the Application Service Hold All Domain Logic

A handler packed with conditionals and direct mutations of entity fields is usually a sign that the domain model lacks behavior.

Bad example:

    if (order.status() == DRAFT && !order.lines().isEmpty()) {
        order.setStatus(CONFIRMED);
    }

This duplicates rules in the application layer and can be bypassed by another use case. Instead, call:

    order.confirm();

The Application Layer coordinates; the Domain Layer decides whether the behavior is valid.

## 5. Where Should Transactions Be Placed in Code?

There are multiple implementation approaches depending on framework and architecture.

### Annotations on the Use Case

In Spring, an application service can use `@Transactional`:

    @Service
    public class ConfirmOrderService {
        private final OrderRepository orders;

        public ConfirmOrderService(OrderRepository orders) {
            this.orders = orders;
        }

        @Transactional
        public ConfirmOrderResult handle(ConfirmOrderCommand command) {
            Order order = orders.findById(command.orderId())
                    .orElseThrow(OrderNotFoundException::new);

            order.confirm();
            orders.save(order);

            return ConfirmOrderResult.confirmed(order.id());
        }
    }

Placing the annotation on the use case shows that the transaction boundary aligns with an application capability. Domain objects do not need to know about Spring.

You must understand framework proxy behavior. Under Spring's default proxy configuration, self-invocation within the same object may bypass the proxy, so annotations on internally called methods may not trigger transactions as expected. Method visibility, proxy mode, and transaction propagation must also match actual configuration.

Do not mechanically put `@Transactional` on every repository method. If every repository call opens and commits an independent transaction, the use case can lose atomicity across operations.

### Transaction Runner or Unit of Work Abstraction

If you want the Application Layer to have minimal framework coupling, define an abstraction:

    public interface TransactionRunner {
        <T> T execute(Supplier<T> work);
    }

The application handler uses the abstraction:

    public final class ConfirmOrderHandler {
        private final TransactionRunner transactions;
        private final OrderRepository orders;

        public ConfirmOrderHandler(
                TransactionRunner transactions,
                OrderRepository orders
        ) {
            this.transactions = transactions;
            this.orders = orders;
        }

        public ConfirmOrderResult handle(ConfirmOrderCommand command) {
            return transactions.execute(() -> {
                Order order = orders.findById(command.orderId())
                        .orElseThrow(OrderNotFoundException::new);

                order.confirm();
                orders.save(order);

                return ConfirmOrderResult.confirmed(order.id());
            });
        }
    }

Infrastructure can implement `TransactionRunner` with Spring's transaction manager, JTA, or another suitable mechanism.

This is a conceptual example. In a real project, explicitly specify exception propagation, rollback rules, read-only transactions, and transaction propagation. Avoid creating an abstraction if the current framework already provides a simple, testable boundary without coupling the domain to it.

## 6. How Do Unit of Work and Repositories Work Together?

A Unit of Work tracks changes during a unit of work and coordinates persisting them to storage. In many ORMs, the Unit of Work is implemented implicitly via a persistence context or session.

A typical flow:

1. Start a transaction and create a persistence context.
2. Repository loads the Aggregate.
3. Application invokes domain behavior.
4. The ORM tracks changes or the repository marks the Aggregate as dirty/to be saved.
5. On flush/commit, changes are written to the database.
6. If an error occurs, the transaction rolls back.

There are two common styles:

- **Explicit save:** application calls `repository.save(aggregate)` after mutating.
- **Change tracking:** ORM tracks entities in the persistence context and flushes automatically upon commit.

Both can work well. Pick a clear convention and understand when data is actually written.

`save()` does not necessarily mean data has committed. Some ORMs only synchronize changes into the transaction during flush; commit happens later. Never broadcast an external success notification simply because `save` returned.

### Repositories Should Not Create Independent Transactions per Operation

If `findById()` opens and closes its own transaction and `save()` opens another, the use case may lose a consistent snapshot or a unified rollback unit. Repositories usually participate in the transaction defined by the use case or orchestration layer.

A repository method may run independently for a simple standalone task, but that should be a deliberate choice rather than an accidental side effect of every method.

## 7. Read-Only Transactions for Query Use Cases

Not every use case mutates state. Read use cases can be marked read-only to express intent and allow the framework/database to apply appropriate optimizations.

For example:

    @Transactional(readOnly = true)
    public OrderDetails getOrder(OrderId id) {
        return queries.findOrderDetails(id);
    }

Read-only transactions can help:

- Keep multiple reads within a consistent transaction.
- Prevent accidental flushes in some frameworks.
- Make explicit that the use case has no write intent.
- Allow the database or ORM to apply suitable optimizations.

However, `readOnly = true` is not always a strict security barrier preventing every write operation. Exact behavior depends on the transaction manager, driver, and database. If strict write prevention is required, use database permissions or a dedicated read-only API.

With CQRS, query handlers can read projections/read models instead of reconstituting full Aggregates. Query transactions still need appropriate isolation levels matching the consistency requirements of the screen or report.

## 8. Transactions and Domain Events

A domain behavior may produce a Domain Event, such as `OrderConfirmed`. The event represents what happened in the domain. Yet the event should not be published to a broker before the transaction saving the Aggregate commits successfully.

A common mistake:

    order.confirm();
    eventBus.publish(new OrderConfirmed(order.id()));
    orderRepository.save(order);

If save or commit fails, external systems have already received an event even though the Order was never durably confirmed.

A safer approach is recording events in the same Unit of Work and dispatching them only after commit. Still, a simple after-commit callback can lose events if the process crashes right after commit and before publishing.

### Transactional Outbox

Transactional Outbox bridges the gap between database commit and message publishing:

1. Application invokes domain behavior.
2. Transaction writes Aggregate changes.
3. Same transaction inserts an outbox record containing the event.
4. Database commits both atomically.
5. A separate publisher reads the outbox and dispatches messages to the broker.
6. The publisher marks records as sent or tracks retry state.

~~~mermaid
sequenceDiagram
    participant App as Application
    participant DB as Database
    participant Outbox as Outbox Publisher
    participant Broker as Message Broker

    App->>DB: Update Aggregate
    App->>DB: Insert Outbox Event
    DB-->>App: Commit
    Outbox->>DB: Read pending events
    DB-->>Outbox: Event records
    Outbox->>Broker: Publish event
    Broker-->>Outbox: Acknowledge
    Outbox->>DB: Mark event as published
~~~

Because the outbox record and Aggregate update commit together, you avoid the state where the database changed without recording the event to send.

The publisher might send duplicates if it crashes after the broker receives the event but before marking it sent. Therefore, consumers need idempotency or deduplication. The Outbox guarantees publish intent is not lost upon successful commit; it does not by itself guarantee exactly-once delivery.

### Internal Events and Integration Events

Domain Events serve the domain model and may carry internal data types. Integration Events form contracts exchanged across bounded contexts or external systems. Do not publish raw domain objects or every internal event to the broker by default.

Application/Infrastructure can translate Domain Events into stable, versioned integration events containing only necessary data.

## 9. Do Not Hold Database Transactions Open While Calling External Services

A use case may need to call a payment provider, shipping API, or identity service. These calls introduce latency and can fail independently of the database.

Example of what to avoid:

    begin database transaction
    load Order
    order.confirm()
    call payment provider (several seconds)
    call shipping provider
    save Order
    commit

If the external service is slow, database connections and locks are held for too long. If the payment succeeds yet the database transaction rolls back, the system ends up inconsistent across two resources.

A common alternative approach:

1. A short transaction records intent or transitions status to `PAYMENT_PENDING`.
2. Commit and emit an integration event/command via the outbox.
3. A worker calls the payment provider outside the initial database transaction.
4. The outcome arrives via message or callback.
5. A new use case opens a transaction, loads the Aggregate, and updates state based on the result.

Each step has its own transaction and can be retried. The overall workflow must model intermediate states and handle failures.

### When Is Calling an External Service Inside a Transaction Still Acceptable?

Some very fast, controlled operations may be called inside a transaction due to specific requirements. However, you must evaluate wait times, timeout risk, retryability, and consistency. By default, avoid holding database transactions across network waits.

## 10. Multi-Step Workflows: Saga and Process Manager

When a business process coordinates multiple bounded contexts or multiple resource managers, a single database transaction generally cannot wrap the whole workflow.

A Saga splits the process into local transaction steps. Each step commits data within its context and can emit events to trigger the next step. If a later step fails, the workflow can run compensating actions according to business rules.

Order placement example:

    OrderPlaced
        |
        v
    ReserveInventory
        |
        +--> InventoryReserved
        |        |
        |        v
        |    RequestPayment
        |        |
        |        +--> PaymentAuthorized
        |        |        |
        |        |        v
        |        |    ConfirmOrder
        |        |
        |        +--> PaymentFailed
        |                 |
        |                 v
        |             ReleaseInventory
        |
        +--> InventoryUnavailable
                 |
                 v
             CancelOrder

Each step—reserving inventory, authorizing payment, or confirming the order—is a use case with a local transaction. The Saga/Process Manager tracks progress and decides the next step.

Compensation is not a database rollback. If payment was captured, compensation might be a refund; if stock was reserved, compensation might be releasing the reservation. These actions carry their own business semantics and may themselves fail or require retries.

Not every workflow needs a Saga framework. A simple process manager or workflow orchestration may suffice. Choose based on complexity and operational needs.

## 11. Transaction Isolation and Concurrency

Isolation levels affect how concurrent transactions see and modify data. Common levels include:

| Isolation level | General characteristics | Issues to watch for |
|---|---|---|
| Read Uncommitted | May read uncommitted data in some DBMSs | Dirty reads |
| Read Committed | Reads only committed data | Non-repeatable reads can still occur |
| Repeatable Read | Keeps read data stable per DBMS definition | Phantoms and specific behavior depend on DBMS |
| Serializable | Aims for outcomes equivalent to serial execution | Can reduce throughput and increase retries |

Isolation level names do not guarantee identical implementation across all databases. Check documentation for your DBMS and test under realistic workloads.

Isolation levels do not replace domain invariants. If `Order` must not be confirmed without line items, the Aggregate must still check that condition. Database constraints and transaction isolation add extra layers of protection for data.

### Optimistic Concurrency

With optimistic locking, an Aggregate or persistence record carries a version. When saving, the repository updates only if the version still matches the expected version that was read.

    UPDATE orders
    SET status = ?, version = version + 1
    WHERE id = ?
      AND version = ?

If zero rows are updated, a concurrent modification may have occurred. The application must handle this per policy: reload the Aggregate, re-evaluate the command, or return a conflict so the user can decide.

Do not retry on a stale object. Every retry must use fresh state and re-evaluate invariants.

### Pessimistic Locking

Pessimistic locking locks records or resources during a transaction to prevent competing modifications. It can fit high-contention, narrow-scope updates, but avoid holding locks for long periods, acquiring locks in inconsistent orders, or causing deadlocks.

Do not default to the highest isolation level or lock all data by habit. Choose mechanisms based on invariants and actual contention.

## 12. Retries and Rollbacks

When an operation fails, distinguish the cause:

- Domain rule violated: do not automatically retry on failure alone.
- Optimistic concurrency conflict: can reload and re-evaluate.
- Deadlock: can retry the entire transaction with a fresh transaction per policy.
- Network timeout to external service: requires dedicated retry with idempotency.
- Database connection failure: depending on when it failed, commit outcome may be unknown; handle carefully.
- Validation error: input needs fixing; retrying will not help.

Transaction rollback only reverts changes within that transactional resource. It cannot automatically unsend an email, reverse a payment already accepted by a provider, or unpublish a message.

Therefore, every retry must account for side effects and idempotency. Do not wrap an entire business process inside a generic retry loop.

### Rollback Rules

Frameworks may distinguish which exceptions trigger rollback. For example, in Spring, transactions roll back by default on unchecked exceptions and `Error`, while checked exceptions follow different rules unless configured. Define explicit rollback rules for business exceptions and technical errors; never assume all exceptions roll back identically.

## 13. Idempotency in Transactional Use Cases

Clients may resend the same request due to timeouts or repeated button clicks. If a use case creates orders, charges payments, or reserves stock, repeated processing can cause duplicate side effects.

An idempotency key helps identify the same intent:

    command:
      idempotencyKey = "REQ-2026-001"
      customerId = C-42
      amount = 500000

A common implementation pattern:

1. Receive key and check whether a result is already stored.
2. If already completed, return the previous result.
3. If not present, record the key in a transaction with an appropriate unique constraint.
4. Perform business mutations and persist the result.
5. Commit.
6. If the request arrives again, read back the result by key.

Idempotency should be designed around business scope and retention window. Do not check keys solely in memory because multiple instances can receive the same request.

With external providers, pass the provider's idempotency key if supported, or use an appropriate reconciliation mechanism. A local database transaction alone does not guarantee an external provider executes only once.

## 14. Transaction Propagation and Nested Use Cases

One use case may invoke another service. If both declare transactions, the framework must decide how transactions nest or join the existing transaction.

Common Spring propagation modes:

- `REQUIRED`: join the current transaction or create a new one if none exists.
- `REQUIRES_NEW`: suspend the current transaction and create an independent transaction.
- `MANDATORY`: require an active transaction to already exist.
- `SUPPORTS`: join if active; otherwise execute non-transactionally.
- `NOT_SUPPORTED`: suspend the current transaction and run non-transactionally.
- `NEVER`: require that no transaction is currently active.

Do not pick a propagation mode just to make an error disappear. For example, using `REQUIRES_NEW` to write part of the same Aggregate can cause that part to commit even when the outer use case rolls back. This can break the atomicity the business requires.

When one use case calls another, clarify:

- Are they truly one shared transaction?
- Can the inner part commit independently?
- If the outer part rolls back, is the inner result allowed to persist?
- Should they be split into a business process using events/sagas instead?

Never let propagation modes become an accidental way of deciding consistency.

## 15. Long Transactions and User-Edited Data

A form may stay open for several minutes. A user loads an `Order`, edits it in the UI, and clicks Save. Do not hold a database transaction and locks open while the user thinks.

Instead:

1. When opening the form, read the data along with its version.
2. The user edits on the client.
3. On submit, open a new transaction.
4. Load or update using the expected version.
5. If the version has changed, return a conflict so the app can display differences or ask the user to decide.
6. Commit when changes are valid.

This is optimistic concurrency at the request boundary. The database transaction exists only while handling the submit request.

Do not confuse a database transaction with a user conversation or long-running workflow. A long business process needs durable state and continuation mechanisms, not a continuously open transaction.

## 16. Managing Transactions in Testing

Transactions can influence how integration tests are written.

### Domain Unit Tests

Domain unit tests typically do not need database transactions. They verify:

- Aggregate behavior.
- Invariants.
- State transitions.
- Emitted Domain Events.
- Cases where the domain rejects an action.

If a domain unit test needs to boot a Spring context or database just to test a rule, examine the domain model's dependencies.

### Application Tests

Application tests can use fake repositories and a fake transaction runner to test use case sequencing. However, fakes do not prove database rollback actually works.

### Repository/Transaction Integration Tests

Integration tests should verify:

- Multiple changes belonging to a use case commit together.
- If a write step fails, earlier changes roll back.
- Outbox records and Aggregate updates share the same transaction.
- Optimistic locking detects version conflicts.
- Transaction propagation matches configuration.
- Read-only behavior matches the database/framework in use.
- Retries open a fresh transaction and reload fresh data.

Example scenarios:

| Scenario | Expected outcome |
|---|---|
| `ConfirmOrder` succeeds | Order is saved in `CONFIRMED` status |
| Domain method rejects | No changes are committed |
| Saving Aggregate fails | Transaction rolls back |
| Outbox insert fails | Aggregate update also rolls back |
| Two requests write with the same old version | One succeeds; the other receives a conflict |
| Duplicate request with same idempotency key | No duplicate business effect |
| Consumer handles duplicate event | No repeated side effect per idempotency policy |

Tests should use a database or environment close to production when isolation, locking, and constraints are the focus. In-memory databases can have different semantics from production DBMSs.

## 17. Common Mistakes

### Opening Transactions Too Broadly

Holding transactions during HTTP calls, waiting for users, or executing long multi-step flows prolongs connection and lock retention.

### Opening Transactions Too Narrowly

Having every repository method auto-commit causes a use case to persist partial changes and fail on others.

### Putting Transactions Inside Domain Entities

Entities calling transaction managers or depending on ORMs couple the domain to infrastructure. Let Application coordinate and Infrastructure implement.

### Letting Application Services Hold Invariants

Transactions do not replace Aggregate behavior. A transaction can happily commit an invalid business state if the domain fails to protect invariants.

### Publishing Events Before Commit

Consumers can process an event for a change that was never persisted. Use an outbox or a guaranteed after-commit mechanism.

### Assuming Rollback Undoes All Side Effects

Database rollback does not recall payments, emails, or published messages. Those effects need compensation, idempotency, or dedicated workflows.

### Using `REQUIRES_NEW` Without Reason

An independent transaction can commit partial work even if the outer use case fails. Clarify business semantics before using it.

### Retrying Every Exception

Business rejections, validation failures, optimistic conflicts, and network timeouts have different causes. They require distinct policies.

### Ignoring Ambiguous Commit Outcomes

If the connection drops right at commit time, the client may not know whether the transaction succeeded. Idempotency keys and status lookup capabilities help handle this safely.

### Using Transactions Instead of a Saga

One database transaction cannot keep independent services atomic. Distributed processes need local transactions, events, and compensation.

## 18. Workflow for Designing Transactions for a Use Case

Use the following steps when designing an application use case:

1. **Describe intent:** define the command/query and business outcome to achieve.
2. **Identify Aggregates:** list roots to load and invariants to protect.
3. **Define consistency requirements:** which data must strictly commit together?
4. **Draw the transaction boundary:** start before reading authoritative state and end after saving atomic changes.
5. **Place domain behavior:** invoke Aggregate behavior rather than mutating fields directly.
6. **Identify events:** which events arise from changes and must be stored in the same transaction?
7. **Handle external interactions:** move network calls to asynchronous steps or appropriate workflows when possible.
8. **Choose concurrency strategy:** optimistic/pessimistic locking, isolation level, and retry policy based on contention.
9. **Define idempotency:** could duplicate requests create duplicate side effects?
10. **Test commit/rollback:** verify transaction behavior against real persistence.

## 19. Transaction Boundary Checklist

Before finishing a use case, verify:

- Is the transaction boundary clearly tied to the use case?
- Does the Aggregate Root protect its own invariants?
- Are changes requiring consistency inside the same transaction?
- Is the transaction kept short and free of network waits?
- Do Repositories participate in the use case's transaction rather than committing piecemeal?
- Are Unit of Work and flush/commit timing clearly understood?
- Are Domain Events recorded in the same transaction or dispatched safely after commit?
- Is an Outbox needed to avoid losing integration events?
- Do consumers and side effects enforce idempotency?
- Do optimistic conflicts, deadlocks, and timeouts have separate retry policies?
- Does transaction propagation match business semantics?
- Does a multi-step business process need a Saga/Process Manager?
- Do read-only use cases have appropriate boundaries?
- Do integration tests verify rollback, locking, and outbox behavior?

## 20. Conclusion

The Application Layer manages transaction boundaries because it knows which actions a use case coordinates and which changes must commit together. The Aggregate Root remains the guardian of invariants; Repositories and Unit of Work coordinate persistence; Infrastructure supplies the transaction manager and storage mechanisms.

A good transaction is wide enough to guarantee required consistency, yet short enough not to hold resources while waiting on external systems or long-running business processes. When workflows cross multiple bounded contexts, combine local transactions with events, an outbox, idempotency, and a Saga/Process Manager rather than stretching a single database transaction.

Clearly separating use cases, Aggregate boundaries, transaction boundaries, and business processes lets an application handle state changes reliably while keeping the domain model independent of specific storage and orchestration technologies.

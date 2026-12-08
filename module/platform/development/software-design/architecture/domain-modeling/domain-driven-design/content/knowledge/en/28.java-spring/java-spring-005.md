# Placing @Transactional Along Chosen Use Case Boundaries

In Domain-Driven Design (DDD), a use case typically performs several related steps: loading aggregates, checking permissions, invoking domain behavior, saving changes, and recording events to publish. If one step succeeds while another fails, state can be left incomplete. Transactions group operations belonging to the same unit of work so they commit together or roll back together within a defined boundary.

With Spring, the `@Transactional` annotation is commonly placed on the application service or command handler to express the transaction boundary of a use case. This placement makes clear how far atomicity must reach for a business action. The domain model still decides which behaviors are valid; Spring manages transactions and persistence resources; infrastructure adapters handle storage or message delivery according to the chosen contract.

Not every method needs its own transaction, nor does a single annotation automatically turn multiple external systems into one atomic transaction. You must determine which data must commit together, which operations are read-only, which errors must roll back, and which steps should move into an asynchronous workflow.

## After This Lesson

You will be able to:

- Choose transaction boundaries based on the goals and invariants of a use case.
- Place `@Transactional` at the application layer in a clear, testable way.
- Understand Spring's proxy mechanism and the limitations of self-invocation.
- Choose propagation, isolation, timeout, and `readOnly` settings as needed.
- Understand default rollback rules and how to handle checked exceptions.
- Avoid swallowing exceptions or continuing processing after a transaction is marked rollback-only.
- Write aggregates and outbox entries in the same transaction.
- Avoid keeping transactions open while waiting on HTTP calls, brokers, or asynchronous work.
- Test transactions with Spring integration tests and verify actual rollbacks.

## 1. A Transaction Boundary Is the Boundary of a Unit of Work

A transaction boundary determines which group of operations must commit or roll back together. This boundary should come from the use case and business invariants, not merely from table structure or the number of repositories.

For example, the confirm-order use case:

1. Load the `Order` aggregate.
2. Verify the actor is authorized to confirm the order.
3. Call `order.confirm()` to enforce invariants.
4. Save the aggregate.
5. Append Integration Events to the outbox.
6. Commit the transaction.

If saving the order succeeds but writing the outbox fails, the system could end up with a confirmed order without a message for other contexts to continue processing. Therefore, if both live in the same database transaction, they must commit together.

~~~mermaid
flowchart TD
    A[ConfirmOrder use case]
    B[Load Order aggregate]
    C[Check authorization]
    D[order.confirm]
    E[Save Order]
    F[Append Outbox message]
    G{Transaction commit?}
    H[All changes visible]
    I[Rollback all local changes]
    A --> B --> C --> D --> E --> F --> G
    G -->|Yes| H
    G -->|No| I
~~~

### A Transaction Boundary Is Not Just Any Arbitrary Method

A repository method may save only a single aggregate, whereas the use case may need to save that aggregate together with an outbox record or business audit entry. Placing separate transactions on each repository method can cause steps to commit independently and leave inconsistent state.

Conversely, opening one broad transaction spanning an entire request, every query, HTTP calls, and long-running tasks can hold connections and locks for too long. Boundaries should be wide enough to protect required atomicity, yet short enough not to hold resources while waiting on external systems.

## 2. Why Is @Transactional Usually Placed on Application Services?

An Application Service orchestrates a specific user or system goal. It knows which operations belong to the same use case and must complete within one unit of work.

Example:

~~~java
@Service
public class ConfirmOrderHandler {
    private final OrderRepository orders;
    private final OrderAccessPolicy accessPolicy;
    private final IntegrationEventTranslator translator;
    private final IntegrationEventOutbox outbox;
    private final Clock clock;

    public ConfirmOrderHandler(
        OrderRepository orders,
        OrderAccessPolicy accessPolicy,
        IntegrationEventTranslator translator,
        IntegrationEventOutbox outbox,
        Clock clock
    ) {
        this.orders = orders;
        this.accessPolicy = accessPolicy;
        this.translator = translator;
        this.outbox = outbox;
        this.clock = clock;
    }

    @Transactional
    public ConfirmOrderResult handle(ConfirmOrder command) {
        Order order = orders.findById(command.orderId())
            .orElseThrow(() -> new OrderNotFoundException(command.orderId()));

        accessPolicy.ensureCanConfirm(command.actorId(), order);
        order.confirm(clock.instant());
        orders.save(order);

        List<IntegrationEvent> events =
            translator.translate(order.pullDomainEvents());
        outbox.append(events);

        return new ConfirmOrderResult(order.id(), order.status());
    }
}
~~~

Helper types are simplified in the example. The handler defines a transaction spanning loading the aggregate, executing behavior, saving changes, and appending to the outbox. The aggregate does not need to know about Spring or transaction annotations.

### The Domain Layer Should Not Depend on Spring Transactions

Do not put `@Transactional` on entities or aggregates simply because a domain behavior mutates state. Domain objects typically only change state in memory; persistence transactions belong at the application/infrastructure boundary.

For example, `order.confirm()` should check state and record Domain Events. It should not open transactions, call `EntityManager`, or publish messages. The Application Service coordinates operations that must commit together.

### Repositories Should Not Decide Transactions for the Entire Use Case

Repositories typically provide operations to load/save aggregates. Repositories or Spring Data may carry default transaction settings, yet the transaction boundary of a use case should be declared at the application layer. When the caller has already opened a transaction, the repository joins that transaction according to the configured propagation.

If every repository opens independent transactions, the use case can lose atomicity across multiple operations.

## 3. @Transactional Works Through Proxies

In Spring's default proxy mode, `@Transactional` is enforced when a call passes through a Spring proxy. The proxy begins or joins a transaction before invoking the target method, then commits or rolls back after the method completes.

~~~mermaid
sequenceDiagram
    participant Caller
    participant Proxy as Spring Transaction Proxy
    participant Service as Application Service
    participant DB as Database
    Caller->>Proxy: handle(command)
    Proxy->>DB: Begin or join transaction
    Proxy->>Service: Invoke target method
    Service->>DB: Read/write
    Service-->>Proxy: Return or throw
    alt Normal return
        Proxy->>DB: Commit
    else Rollback rule matches
        Proxy->>DB: Rollback
    end
    Proxy-->>Caller: Result or exception
~~~

This has an important consequence: calling a `@Transactional` method from another method inside the same object generally bypasses the proxy.

### Self-Invocation Does Not Trigger a New Transaction

~~~java
@Service
public class OrderService {
    public void process() {
        confirm(); // Direct call on this
    }

    @Transactional
    public void confirm() {
        // Not intercepted by the proxy when called internally as above.
    }
}
~~~

If `process()` is called externally through the proxy, `process()`'s transaction can encompass the internal call. However, the annotation on `confirm()` is not applied as an independent proxy invocation; propagation, isolation, or timeout declared there will not take effect for self-invocation.

### A Clearer Way to Organize

Place the transaction on the use case method invoked by external adapters:

~~~java
@Service
public class ConfirmOrderHandler {
    @Transactional
    public void handle(ConfirmOrder command) {
        // Entire unit of work for the use case.
    }
}
~~~

If a genuinely different transaction boundary is required, extract it into another bean with a clear responsibility:

~~~java
@Service
public class OrderWorkflow {
    private final OrderStep orderStep;

    public void run(ConfirmOrder command) {
        orderStep.confirmInNewTransaction(command);
    }
}

@Service
public class OrderStep {
    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void confirmInNewTransaction(ConfirmOrder command) {
        // Independent transaction per explicit requirement.
    }
}
~~~

Do not split beans merely to work around a framework detail. Split when transaction boundaries truly differ and carry meaning in the use case.

### Proxy Modes and Class/Method Restrictions

Spring can use JDK dynamic proxies or class-based proxies. JDK proxies are interface-based; class-based proxies generate subclasses. Specific constraints depend on configuration and version, so keep in mind:

- Methods must be interceptable by the proxy mechanism in use.
- With class-based proxies, `final` classes or `final` methods cannot be overridden for standard subclass interception.
- `private` methods are not suitable proxy interception points.
- Self-calls via `this` bypass the proxy.
- Do not rely on calling objects instantiated directly with `new` and expecting annotations to work.

Use dependency injection to invoke beans through the Spring container and place annotations on appropriate public/use-case boundary methods.

## 4. Propagation: Join or Create a New Transaction?

Propagation determines behavior when a transactional method is called while an existing transaction is already active.

| Propagation | Behavior | Common Use Case |
| --- | --- | --- |
| REQUIRED | Joins the existing transaction; creates a new one if none exists | Appropriate default for most use cases and repositories. |
| REQUIRES_NEW | Suspends the current transaction and starts a new transaction | An operation needing independent commit, after carefully evaluating consequences. |
| SUPPORTS | Joins if a transaction exists; otherwise runs non-transactionally | Operations that can run either inside or outside a transaction. |
| MANDATORY | Requires caller to already have a transaction; throws an error otherwise | Components valid only within a caller-owned transaction. |
| NOT_SUPPORTED | Suspends the current transaction and runs non-transactionally | Work that should not hold a transaction open. |
| NEVER | Rejects execution if a transaction is active | Ensuring an operation does not run inside a transaction. |
| NESTED | Uses nested transactions/savepoints if supported by the transaction manager | Partial work that can roll back to a savepoint, not an independent transaction. |

### REQUIRED Is Usually a Sensible Default

When a command handler calls a repository, the repository normally joins the handler's transaction. If no transaction exists yet, the method can create a new one.

~~~java
@Service
public class PlaceOrderHandler {
    @Transactional
    public OrderId handle(PlaceOrder command) {
        Order order = Order.place(command, clock.instant());
        orders.save(order);
        return order.id();
    }
}
~~~

Repositories called within this transaction participate under `REQUIRED` unless configured otherwise.

### REQUIRES_NEW Has Distinct Consequences

`REQUIRES_NEW` creates an independent transaction. The outer transaction is suspended; the inner transaction can commit even if the outer transaction later rolls back.

This is useful for certain technical audit logs or tasks that must persist independently, but very dangerous if used casually for business data that must commit together. For instance, if `Order` is written in the outer transaction while `OrderConfirmed` is written in `REQUIRES_NEW`, the event could exist even if the order rolls back.

`REQUIRES_NEW` can also require an additional database connection while the outer transaction still holds its connection. Overusing it can exhaust the connection pool or cause deadlocks under load.

### NESTED Is Not the Same as REQUIRES_NEW

`NESTED` typically relies on savepoints within the same physical transaction if the transaction manager supports it. Rolling back the nested portion reverts to the savepoint, yet nested commits are not independent of the outer transaction; if the outer transaction rolls back, nested changes also roll back.

Not all transaction managers or JPA setups support `NESTED` identically. Verify your actual transaction manager's capabilities before using it.

## 5. Spring's Default Rollback Rules

By default, Spring rolls back a transaction when a method exits with a `RuntimeException` or `Error`. Checked exceptions do not automatically trigger rollback under traditional defaults.

Example:

~~~java
@Transactional
public void placeOrder(PlaceOrder command) throws InventoryFileException {
    Order order = createOrder(command);
    orders.save(order);
    throw new InventoryFileException("Could not read inventory file");
}
~~~

If `InventoryFileException` is a checked exception, the transaction may commit under default rollback rules even though the method throws an exception. If the business requires rollback, declare it explicitly:

~~~java
@Transactional(rollbackFor = InventoryFileException.class)
public void placeOrder(PlaceOrder command) throws InventoryFileException {
    // ...
}
~~~

Or convert the error into an unchecked exception with appropriate semantics if that matches application conventions.

### noRollbackFor

`noRollbackFor` can specify an exception type that should not trigger rollback even if it belongs to the default rollback group. Use this only when the business genuinely wants changes prior to that exception to commit. This setting is surprising to readers who expect all exceptions to roll back.

### Caught and Swallowed Exceptions

~~~java
@Transactional
public void handle(Command command) {
    try {
        performWork(command);
    } catch (RuntimeException ex) {
        log.warn("Work failed", ex);
        // Not rethrown and not marked rollback-only.
    }
}
~~~

If an exception is caught and does not exit the method, the interceptor may see normal method completion and commit the transaction. If an inner transactional call or resource already marked the transaction rollback-only, the outer commit can raise `UnexpectedRollbackException`. Do not rely on swallowing exceptions to control transaction outcome.

If an error means the use case failed, rethrow the exception or explicitly mark rollback-only via an appropriate mechanism. If the error represents a normal business outcome where you still want to commit, model that outcome explicitly instead of throwing and swallowing an exception.

### Do Not Turn Technical Errors into Fake Success Results

A handler must not catch a database error, log it, and return `SUCCESS`. Callers need to know whether the transaction committed. If you want to return a business rejection while committing some data such as an attempt record, design separate transactions and explicit result types for that scenario.

## 6. Isolation: Controlling Interaction Between Transactions

Isolation levels determine how one transaction sees concurrent changes from other transactions. Common JDBC/database levels include:

| Isolation | General Characteristics |
| --- | --- |
| READ_UNCOMMITTED | May read uncommitted data if supported by the database. |
| READ_COMMITTED | Reads only committed data; repeating the same query may see different results later. |
| REPEATABLE_READ | Read data has repeatability guarantees per database definition; phantom behavior varies across engines. |
| SERIALIZABLE | Attempts to produce effects equivalent to serial execution; may increase locks, conflicts, or retries. |

Isolation level names do not guarantee identical behavior across all databases. Understand your database engine, MVCC, locking, and how the transaction manager applies settings.

### Choosing Isolation According to Invariants

For example, two staff members confirm the same order concurrently. Both might load the Aggregate in the `ACCEPTED` state. If both write, the system must prevent concurrent updates from causing unintended duplicate effects.

One option is optimistic locking with a version field:

~~~java
@Entity
public class OrderEntity {
    @Id
    private UUID id;

    @Version
    private long version;
}
~~~

The version detects a transaction writing against stale state. The application can reload and re-evaluate, or return a conflict so the caller refreshes. Do not automatically retry commands with external side effects unless idempotency is in place.

### Isolation Does Not Replace Domain Invariants

Even with `SERIALIZABLE`, code must still express rules such as "cannot confirm a cancelled order." Isolation coordinates interaction between transactions; aggregates describe business meaning and conditions.

### Isolation Attributes May Not Change an Existing Transaction

With `REQUIRED` propagation, a method may join a transaction opened by the caller. An isolation level declared on the inner method does not necessarily alter the isolation of the existing transaction. When specific isolation guarantees are needed, design transaction boundaries and transaction manager configuration carefully and test against the real database.

## 7. Timeout and readOnly

### Timeout

Timeout limits how long a transaction is allowed to run according to transaction manager/resource support. Example:

~~~java
@Transactional(timeout = 5)
public void confirmOrder(ConfirmOrder command) {
    // Unit of work must finish within the chosen limit.
}
~~~

Timeout is not a mechanism that cancels every HTTP call or stops threads immediately. Configure separate timeouts on HTTP clients, JDBC statements, brokers, and other resources. A transaction timeout may mark the transaction rollback-only or fail persistence operations depending on the provider.

Set timeouts based on target latency and real workload. Short database transactions should generally have clear bounds; do not use long timeouts to mask a use case waiting on external services.

### readOnly

For query use cases, you can use:

~~~java
@Transactional(readOnly = true)
public Optional<OrderDetailsView> handle(GetOrderDetails query) {
    return orderQueries.findDetails(query.orderId());
}
~~~

`readOnly = true` is a hint to the transaction manager and persistence provider. It can optimize flush behavior or database routing, but it is not a security enforcement mechanism guaranteeing writes cannot happen. Some providers may ignore or interpret it differently.

If a query must not mutate business state, enforce it by design: read-only query ports, no mutating domain behaviors, and no write repositories. Do not rely solely on `readOnly` to protect invariants.

### Does Every Query Need a Transaction?

Not necessarily. Simple queries can run via repositories with Spring Data-managed transactions or without a wide application transaction. Use read-only transactions when you need a consistent read snapshot across multiple queries, bounded lazy loading, or appropriate persistence optimizations. Avoid opening transactions out of habit when unnecessary.

## 8. Transaction Boundaries When a Use Case Calls Multiple Repositories

Suppose an internal money transfer use case must debit a source account and credit a destination account. Both changes must commit together:

~~~java
@Service
public class TransferMoneyHandler {
    private final AccountRepository accounts;

    @Transactional
    public void handle(TransferMoney command) {
        Account source = accounts.findById(command.sourceId())
            .orElseThrow(SourceAccountNotFoundException::new);
        Account target = accounts.findById(command.targetId())
            .orElseThrow(TargetAccountNotFoundException::new);

        source.debit(command.amount());
        target.credit(command.amount());

        accounts.save(source);
        accounts.save(target);
    }
}
~~~

The example assumes both accounts belong to the same bounded context and are stored in the same transaction manager/database. Domain objects must verify currency, balance, account status, and related invariants.

If source commits while target rolls back, money could vanish. The transaction boundary must cover both updates. In addition, concurrency control is required so concurrent transfers cannot produce an unauthorized negative balance.

### Should One Transaction Span Multiple Aggregates?

DDD generally recommends keeping aggregates small and protecting invariants within each aggregate. That does not forbid a use case from updating multiple aggregates in the same local transaction when business rules genuinely require it. However, if aggregates frequently require atomic updates together, revisit consistency boundaries and invariant ownership.

Do not turn every related operation into one large transaction. Overly broad transactions increase lock contention, connection hold time, and coupling across parts of the model.

## 9. Transactional Outbox: Writing State Changes and Messages Together

If a use case needs to publish an Integration Event after commit, do not call the broker directly mid-database transaction:

~~~java
@Transactional
public void confirm(ConfirmOrder command) {
    Order order = orders.get(command.orderId());
    order.confirm(clock.instant());
    orders.save(order);
    broker.publish(new OrderConfirmedMessage(order.id())); // Dual-write risk
}
~~~

If the broker receives the message but the database rolls back, consumers may act on an uncommitted fact. If the database commits but the broker fails, the message is lost.

Transactional Outbox writes Integration Events within the same database transaction:

~~~java
@Transactional
public void confirm(ConfirmOrder command) {
    Order order = orders.get(command.orderId());
    order.confirm(clock.instant());
    orders.save(order);

    List<IntegrationEvent> events =
        translator.translate(order.pullDomainEvents());
    outbox.append(events);
}
~~~

A separate publisher reads the outbox after commit and sends messages to the broker. If sending fails, the publisher retries. Messages can be delivered more than once, so consumers need an Inbox/deduplication and idempotency.

### @TransactionalEventListener Does Not Replace Outbox

Spring can invoke listeners in the `AFTER_COMMIT` phase:

~~~java
@Component
public class OrderNotificationListener {
    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void on(OrderConfirmed event) {
        // Runs after the transaction has committed.
    }
}
~~~

This ensures the listener runs only after commit according to the Spring transaction lifecycle. However, if the process terminates right after commit before the listener finishes, the in-memory event may not be durably processed. `AFTER_COMMIT` does not provide durable delivery by itself. For critical integration messages, write an outbox record inside the transaction and publish via a durable worker.

### Avoid Writing Outbox in REQUIRES_NEW If It Must Commit Atomically

If the outbox writes in an independent transaction, it could commit even if the aggregate transaction rolls back. That breaks dual-write consistency. Aggregate and outbox must participate in the same physical transaction when atomic commit or rollback is required.

## 10. Do Not Hold Transactions Open While Calling External Systems

A use case may need to call a payment provider, shipping API, or identity service. Network calls have latency and can time out. Keeping a database transaction open while waiting increases connection/lock hold duration and can exhaust the pool.

### Separating Preparation and Integration Steps

A commonly suitable flow:

1. Within a local transaction, save pending request state and an outbox command/event.
2. Commit the transaction.
3. A worker calls the external system.
4. Upon receiving the response, open a new transaction to update the aggregate and append follow-up outbox events.
5. On error, retry or transition to a state needing resolution.

~~~mermaid
sequenceDiagram
    participant App as Application
    participant DB as Database + Outbox
    participant Worker
    participant Provider as External Provider
    App->>DB: Save PaymentPending + Outbox
    DB-->>App: Commit
    Worker->>DB: Read pending outbox
    Worker->>Provider: Authorize payment
    Provider-->>Worker: Result / timeout
    Worker->>DB: Save result in a new transaction
    DB-->>Worker: Commit
~~~

If the provider times out, the outcome may be undetermined. Use a stable idempotency key and the ability to query by operation reference. Do not treat a timeout as proof that a transaction failed.

### Sagas for Multi-Context Processes

If a workflow spans Inventory, Payment, and Shipping, each context should commit its local transaction. A Process Manager/Saga tracks state, issues next commands, and runs compensation when needed. Do not use a long-lived database transaction trying to hold multiple external services in a single ACID unit.

## 11. Transactions and Asynchronous Execution

Traditional Spring transactions are typically bound to the current thread. When code launches asynchronous work, the new thread does not automatically join the calling thread's transaction.

~~~java
@Transactional
public void placeOrder(PlaceOrder command) {
    orders.save(Order.place(command));
    executor.execute(() -> sendConfirmationEmail());
}
~~~

The task on the executor may run before the transaction commits or even if the transaction later rolls back. Nor does it inherit the original thread's persistence context or transaction.

### Do Not Use @Async as a Way to Extend a Transaction

If post-commit work is needed, use an `AFTER_COMMIT` listener for best-effort work or an outbox for work requiring durable delivery. Workers open their own transactions when updating data.

~~~java
@Service
public class OrderProjectionWorker {
    @Transactional
    public void apply(OrderConfirmed event) {
        // Worker's own transaction.
    }
}
~~~

If using a reactive stack, transaction context propagates via Reactor Context rather than assuming thread-bound semantics like imperative Spring. Use the appropriate reactive transaction manager and reactive APIs; do not mix imperative `@Transactional` arbitrarily into reactive chains.

## 12. Transaction Boundaries for Queries and Commands

Command use cases usually need a write transaction:

~~~java
@Transactional
public ConfirmOrderResult handle(ConfirmOrder command) {
    // Load aggregate, call behavior, save and append outbox.
}
~~~

Query use cases can use a read-only transaction:

~~~java
@Transactional(readOnly = true)
public OrderDetailsView handle(GetOrderDetails query) {
    return queries.findDetails(query.orderId())
        .orElseThrow(OrderNotFoundException::new);
}
~~~

Do not put a broad write transaction on controllers for all endpoints. A controller is a protocol adapter; the application handler owns the use case. Clean separation also lets message consumers, schedulers, or CLIs invoke the same use case with the same transaction policy.

### Read-Only Does Not Mean Absolute Consistency

A read-only transaction still depends on the isolation level and database. If a query runs multiple SQL statements under `READ_COMMITTED`, separate statements can observe different commits. If a consistent snapshot is needed, choose appropriate isolation and test against your actual database.

### Do Not Use Transactions to Hide Inefficient Queries

Transactions do not prevent N+1 queries, make projections faster, or load associations properly on their own. Optimize queries/fetch plans separately and keep transactions short.

## 13. Common Mistakes When Placing @Transactional

- **Placing the annotation on controllers:** transactions get tied to transport protocols instead of use cases, easily wrapping serialization or unnecessary work.
- **Placing it on every repository method:** steps can commit separately rather than sharing the use case transaction.
- **Placing it on domain entities:** the domain model depends on frameworks and transaction boundaries become unclear.
- **Self-invocation:** internal calls prevent proxies from applying the annotation on the target method.
- **Instantiating objects with `new`:** objects are not managed by Spring proxies, so annotations are ignored.
- **Swallowing `RuntimeException`:** the method may exit normally and commit unless already marked rollback-only.
- **Using checked exceptions while forgetting `rollbackFor`:** transactions may commit by default.
- **Arbitrary `REQUIRES_NEW`:** secondary data may commit even when primary data rolls back.
- **Unsupported `NESTED`:** assuming savepoints work when the transaction manager/provider does not support them as expected.
- **Making HTTP calls inside long transactions:** holds connections/locks while waiting on networks.
- **Publishing directly to brokers before commit:** creates dual-write inconsistencies.
- **Assuming `AFTER_COMMIT` guarantees durable delivery:** processes can stop before the listener completes.
- **Using `readOnly` as a security barrier:** providers may treat it as a hint and still permit writes.
- **Starting async work assuming the transaction carries over to new threads:** tasks execute outside the original transaction.
- **Not testing commit-time exceptions:** constraint/flush errors may only surface at flush or commit time.

## 14. Testing Transactions Properly

Unit tests for handlers verify orchestration, yet they do not prove Spring proxies and the transaction manager actually commit or roll back as intended. Integration tests are needed for critical transaction rules.

### Testing Rollback

A test can:

1. Invoke the use case through the injected Spring bean.
2. Cause a step after saving the aggregate to throw a `RuntimeException`.
3. Read the data back in an appropriate transaction/test context.
4. Verify neither the aggregate change nor the outbox entry exists.

Note: test frameworks often open a transaction per test method and roll it back at the end. That can mask whether the service's transaction actually committed. Control test transactions, flush/clear the persistence context, and read back from an appropriate transaction/connection to verify real behavior.

### Testing Propagation

- `REQUIRED` joins the outer transaction.
- `REQUIRES_NEW` commits independently in designed cases.
- `NESTED` rolls back to the savepoint if supported by the transaction manager.
- `MANDATORY` rejects calls without an active transaction.
- Self-invocation does not apply separate propagation the way proxy calls do.

### Testing Rollback Rules

- `RuntimeException` rolls back by default.
- Checked exceptions are verified against configured `rollbackFor`.
- `noRollbackFor` commits only per policy.
- Caught/swallowed exceptions do not accidentally report use case success.

### Testing Outbox

- Aggregate and outbox commit together.
- If appending outbox fails, the aggregate rolls back.
- If the transaction rolls back, no outbox messages are published.
- The publisher can retry after broker failures.
- Consumers are idempotent when messages are redelivered.

### Testing Concurrency and Isolation

Use a database engine compatible with production when testing important locking, isolation, and optimistic locking behavior. In-memory databases can have different semantics and miss real issues.

## 15. Workflow for Choosing Use Case Transaction Boundaries

When implementing a new use case, follow this sequence:

1. **State the use case goal:** what outcome is the actor trying to achieve?
2. **List invariants:** what must never be violated when the operation completes?
3. **Identify data that must commit together:** which aggregates, related tables, and outbox entries must sit in one transaction?
4. **Place the boundary on the application handler:** which method is called via Spring proxy and represents the unit of work?
5. **Choose propagation:** usually `REQUIRED`; use other modes only with clear justification.
6. **Choose rollback rules:** which checked exceptions must roll back, and which business outcomes may commit?
7. **Choose isolation/concurrency control:** which optimistic/pessimistic locks or constraints protect invariants?
8. **Set timeouts:** how long may the transaction hold resources?
9. **Define read-only paths:** do queries need transactions and consistent read snapshots?
10. **Separate external I/O:** can HTTP/broker/email work run post-commit via outbox/workers?
11. **Define async semantics:** do new tasks have their own transactions and idempotency?
12. **Test:** rollback, propagation, self-invocation, outbox, and concurrency.

## Review Checklist

- [ ] The transaction boundary represents a clear use case or unit of work.
- [ ] Invariants to protect are identified before choosing transactions.
- [ ] `@Transactional` is placed at an appropriate application/use-case boundary.
- [ ] Methods are invoked through Spring bean proxies.
- [ ] Self-invocation is not relied upon to trigger separate propagation or isolation.
- [ ] The domain model does not depend on Spring transactions.
- [ ] `REQUIRED` is used as the default where appropriate.
- [ ] `REQUIRES_NEW`/`NESTED` have clear justification and evaluated consequences.
- [ ] Rollback rules for checked exceptions are defined explicitly.
- [ ] Exceptions are not swallowed causing unintended commits.
- [ ] Isolation/concurrency control fits invariants and the real database.
- [ ] `timeout` and `readOnly` are understood accurately as provider policies/hints.
- [ ] Aggregate and outbox share a transaction when atomic commit is needed.
- [ ] External systems are not called inside long-running transactions.
- [ ] Async workers open their own transactions and handle messages idempotently.
- [ ] Integration tests verify real rollback, propagation, and commit behavior.

## Conclusion

Placing `@Transactional` along use case boundaries aligns transactions with the business unit of work that must commit or roll back together. Application Services coordinate transactions; aggregates protect invariants; repositories store state; outboxes record messages to publish within the same transaction. To ensure configuration works reliably, understand Spring proxies and self-invocation, propagation, rollback rules, isolation, timeouts, and `readOnly`. External calls and asynchronous tasks generally belong post-commit in separate transactions using outboxes, retries, and idempotency as needed. Good boundaries start from invariants and business consequences, then get expressed through Spring annotations and configuration.

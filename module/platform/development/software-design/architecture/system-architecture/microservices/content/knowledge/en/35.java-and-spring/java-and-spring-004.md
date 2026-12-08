# Managing Data and Local Transactions Within Each Service

> **Domain:** Software Design / Software Architecture / System Architecture / Microservices  
> **Knowledge Group:** Java and Spring  
> **Goal:** Design data boundaries and transactions within each microservice using Java/Spring; ensure every service controls the data it owns with short, correct local transactions while coordinating with other services via APIs, events, outboxes, or sagas without assuming a single database transaction can span the entire system.

## 1. Why Does Each Service Need to Manage Its Own Data and Transactions?

A microservice typically owns one slice of business state: Order manages orders, Inventory manages stock and reservations, and Payment manages payment transactions. A service must take responsibility for the schemas, invariants, transactions, migrations, backups, and publication of data changes within that domain.

If services read and write directly to a shared database schema, deployment boundaries reduce to mere process boundaries. Order might inadvertently depend on Inventory tables; an Inventory migration breaks Order; an Order transaction holds locks on data owned by Inventory. Teams struggle to evolve independently, and failures in one flow cascade into others.

**Database per service** is an ownership principle: each service is the sole write owner of its domain's data. This does not mandate a dedicated physical database server per service. Multiple databases/schemas can reside on the same cluster as long as access privileges, ownership, and contracts are strictly enforced.

~~~text
                  Order Service
                 +-------------+
                 | Order API   |
                 | Order Logic |
                 +------+------+
                        |
                 Local Transaction
                        |
                 +------v------+
                 | Order DB    |
                 | orders      |
                 | order_items |
                 +-------------+

Inventory Service                 Payment Service
+------------------+               +------------------+
| Inventory Logic  |               | Payment Logic    |
+--------+---------+               +--------+---------+
         |                                  |
  Local Transaction                  Local Transaction
         |                                  |
+--------v---------+               +--------v---------+
| Inventory DB     |               | Payment DB       |
| stock            |               | payment_attempts |
| reservations     |               | transactions     |
+------------------+               +------------------+
~~~

Each service guarantees atomicity within transactions of the database it manages. When a business process spans multiple services, each commits its own transaction; end-to-end consistency is built through contracts, events, idempotency, sagas, and reconciliation.

## 2. What Do Local Transactions Guarantee?

A database transaction is a unit of work possessing ACID properties:

- **Atomicity:** changes inside the transaction commit together or roll back together.
- **Consistency:** the transaction moves data from one valid state to another according to enforced constraints and invariants.
- **Isolation:** concurrent transactions do not observe or overwrite data in violation of the database's isolation level and semantics.
- **Durability:** once committed successfully, data persists according to database/infrastructure guarantees.

ACID does not automatically guarantee business correctness. A transaction can be atomic yet record the wrong price, deduct stock twice, or make an invalid state transition. Business invariants must be enforced in the domain/application and backed by database constraints/locking/versioning where needed.

### 2.1. Transaction Scope Is a Single Database Resource

For instance, a transaction in Order DB might:
1. Insert the order.
2. Insert order items.
3. Record initial state.
4. Write the OrderCreated outbox event.
5. Commit.

When all operations share one transaction manager and database transaction, they commit or roll back atomically.

However, calling Inventory API or Payment API inside the same Java method does not make Order DB's transaction span the other service's database. A local transaction manager cannot roll back a commit that already happened in Payment DB.

~~~text
Order DB transaction
   BEGIN
     insert order
     insert order_items
     insert outbox event
   COMMIT
        |
        v
   Outbox relay publishes event
        |
        v
Inventory DB transaction
   BEGIN
     create reservation
     update available quantity
   COMMIT
~~~

The two transactions have two independent commit points. If Inventory fails after Order commits, the workflow needs pending states, retries, or compensation. Do not pretend that rolling back Order DB erases a reservation already committed in Inventory.

### 2.2. Consistency Has Multiple Levels

- **Strong consistency within a service:** invariants and transactions are protected inside the owner's database.
- **Read-your-writes:** the caller sees its own just-committed changes per contract.
- **Eventual consistency:** projections/other services receive updates after a bounded delay per SLO.
- **Causal consistency:** causally related changes are observed in an appropriate order.
- **Business consistency:** the overall workflow eventually reaches a valid business state, potentially across multiple transactions and compensations.

Not every screen needs primary reads or instantaneous visibility. Yet critical decisions—such as confirming payment, holding stock, or ledger posting—require clear semantics rather than relying on stale caches/projections that could violate invariants.

## 3. Data Ownership Boundaries in Microservices

Each service must define:

1. Which data is the service's source of truth?
2. Which invariants only this service has the authority to enforce?
3. Who may write, and who may only read via contracts?
4. What data may be copied to other services and for what purpose?
5. How are schemas and events versioned?
6. How are migrations, backups, restores, retention, and deletion handled?
7. When the service is down, what behavior do callers observe?
8. Who owns resolving inconsistencies and replays?

Examples:
- Order owns order status, order lines, and finalized order totals per contract.
- Inventory owns stock, reservations, and anti-oversell rules.
- Payment owns payment attempts and authorization/capture/refund states.
- Customer owns profiles and contact information.
- Fulfillment owns shipments and tracking states.

Another service must never UPDATE tables managed by the owner merely because it technically has database access. Database permissions must be restricted so architectural boundaries hold in practice.

### 3.1. Use References Instead of Copying Entities

Order can store customerId and snapshots needed at order placement, such as recipient name or shipping address, if business contracts require them. There is no need to copy the entire Customer entity, password hashes, preferences, and unrelated fields into Order DB.

Snapshots differ semantically from read-through profiles:
- **Reference:** an identifier pointing to a resource owned by another service.
- **Snapshot:** values captured at a point in time to preserve business history.
- **Projection:** a minimal copy optimized for reads, updated via events.
- **Cache:** a temporary copy with a TTL/freshness contract.

Each requires an explicit purpose, retention, versioning, and deletion policy. Do not label every copy a "cache" to avoid governance responsibilities.

### 3.2. Shared Database Clusters Do Not Mean Shared Ownership

Multiple schemas may run on the same PostgreSQL cluster for operational efficiency. Still, you must:
- Assign an owner per schema/table.
- Provision separate database roles per service.
- Restrict cross-schema write privileges.
- Avoid sharing a single superuser credential across applications.
- Manage migrations by owner.
- Monitor pools, queries, and resource budgets per service.
- Plan ahead for physically splitting databases when needed.

If every service shares one database user with write access to every table, database-per-service exists only on paper.

## 4. Organizing Transaction Boundaries in the Domain

A transaction should wrap a single business change requiring atomicity within the same ownership boundary. Do not wrap a controller or an entire request in a transaction arbitrarily when it includes slow external steps.

Example order creation:
- Validate inputs and policies.
- Compute required data.
- Inside Order DB transaction: insert order, order items, write outbox.
- Commit.
- Publish event post-commit via outbox relay.
- Other services process in their own transactions.

~~~text
HTTP request
    |
    v
Application command handler
    |
    +-- validate / authorize
    |
    v
@Transactional local unit of work
    |
    +-- save order aggregate
    +-- save order items
    +-- save outbox message
    |
    v
COMMIT
    |
    v
Return accepted/pending result
    |
    v
Outbox relay -> broker -> consumers
~~~

Do not keep DB transactions open while waiting on user input, calling external HTTP APIs, or waiting on message brokers. Those waits hold connections, locks, and snapshots longer than necessary.

### 4.1. Transactions Must Protect Invariants

Example invariant: a reservation is confirmed only if sufficient available quantity remains.

One enforcement mechanism is a conditional update:

~~~sql
UPDATE inventory_stock
SET available_quantity = available_quantity - :quantity,
    reserved_quantity = reserved_quantity + :quantity,
    version = version + 1
WHERE sku = :sku
  AND available_quantity >= :quantity;
~~~

If affected row count equals 1, stock reservation succeeded; if 0, either the SKU does not exist or stock is insufficient per defined logic. Distinguish these two cases if business rules require it.

Conditional updates prevent races where two concurrent requests read the old quantity and then both write. Still, verify your DB engine, indexes, transaction isolation, and actual semantics. Never read quantity into Java and issue an unconditional UPDATE.

### 4.2. Aggregate Boundaries and Transactions

DDD generally advises one transaction protecting invariants within one aggregate. If an operation modifies multiple aggregates or bounded contexts, revisit:
- Is there an invariant genuinely requiring atomicity?
- Can reservations/state transitions replace committing everything at once?
- Is eventual consistency with reconciliation acceptable?
- Is orchestration/saga needed?
- Should two parts be merged if they must always change together?

Do not split aggregates merely so every table has its own repository; equally, do not build massive aggregates that lock excessive data.

## 5. How Does Spring Transaction Management Work?

Spring provides transaction abstraction via PlatformTransactionManager/TransactionManager and the **@Transactional** annotation. With JDBC/JPA, the appropriate transaction manager manages the transaction lifecycle and binds transaction resources to the execution context per framework mechanics.

Example:

~~~java
@Service
public class OrderApplicationService {
    private final OrderRepository orders;
    private final OrderItemRepository items;
    private final OutboxRepository outbox;

    public OrderApplicationService(
            OrderRepository orders,
            OrderItemRepository items,
            OutboxRepository outbox
    ) {
        this.orders = orders;
        this.items = items;
        this.outbox = outbox;
    }

    @Transactional
    public OrderId placeOrder(PlaceOrderCommand command) {
        Order order = Order.create(command);
        orders.save(order);
        items.saveAll(order.items());

        outbox.save(OutboxMessage.orderCreated(order));

        return order.id();
    }
}
~~~

If all three repositories use the same datasource/transaction manager and join the same transaction, the order, items, and outbox commit together. If a rollback-triggering error occurs before commit, the entire group rolls back.

### 5.1. The Transaction Manager Must Match the Resource

- JDBC typically uses DataSourceTransactionManager or the appropriate Spring Boot transaction manager.
- JPA typically uses JpaTransactionManager and EntityManagerFactory.
- R2DBC uses a reactive transaction manager with reactive contexts.
- Multiple datasources require explicitly configured transaction managers per resource.
- Simply adding @Transactional does not combine two independent databases into one local atomic transaction.

If an application uses multiple datasources, specify the exact manager, e.g., **@Transactional("orderTransactionManager")** per actual configuration. Never let a method accidentally use a default manager different from the repositories it invokes.

### 5.2. Proxies and Self-Invocation

In standard Spring proxy-based configuration, @Transactional applies when calls pass through the proxy. Calling another transactional method via this.method() inside the same object usually bypasses the proxy, so the annotation on the target method does not take effect as expected.

Misleading example:

~~~java
@Service
public class OrderService {
    public void process() {
        saveOrder(); // self-invocation; usually bypasses the Spring proxy
    }

    @Transactional
    public void saveOrder() {
        // Developer may incorrectly assume a transaction is active.
    }
}
~~~

A cleaner design puts transaction boundaries on public application service methods invoked from another bean, or splits responsibilities across beans. AspectJ weaving can be configured in special setups, but do not rely on it when using default proxies.

### 5.3. Method Visibility and Proxy Types

How Spring applies transactions to methods depends on the proxy mechanism, configuration, and version. Across interface/class proxies and different visibilities, do not rely on annotations on private methods to establish boundaries. Prefer public methods on Spring-managed beans and test actual transaction behavior.

### 5.4. Checked Exceptions and Rollback Rules

By Spring's traditional defaults, RuntimeException and Error trigger rollbacks, while checked exceptions do not automatically roll back unless configured. Declare explicitly when needed:

~~~java
@Transactional(rollbackFor = BusinessPersistenceException.class)
public void updateOrder() throws BusinessPersistenceException {
    // local transactional work
}
~~~

Conversely, noRollbackFor can be specified for an exception type when semantics are well understood. Avoid catching and swallowing exceptions inside a transaction because Spring may not know to roll back, or the transaction may already be marked rollback-only and throw UnexpectedRollbackException at commit.

Defaults can change across versions/configurations; check the Spring documentation for your version and test rollback behavior for actual exception types.

## 6. Propagation: Joining or Starting a New Transaction?

Propagation determines how a method behaves when a transaction already exists.

| Propagation | General Behavior | When to Consider |
|---|---|---|
| REQUIRED | Joins existing transaction, or creates a new one if none exists | Common default for a unit of work |
| REQUIRES_NEW | Suspends existing transaction and starts an independent one | Independent audit/record when separate semantics are genuinely required |
| SUPPORTS | Joins if present, otherwise runs non-transactionally | Read operations valid in either context |
| MANDATORY | Requires caller to already have a transaction, else errors | Internal operations only valid inside a unit of work |
| NOT_SUPPORTED | Suspends transaction and runs non-transactionally | Work that should not hold an existing transaction |
| NEVER | Requires no active transaction | Guards operations forbidden inside transactions |
| NESTED | Nested transaction via savepoints if supported by resource manager | Partial rollback within the same physical transaction |

### 6.1. REQUIRED Is Often a Sensible Default

~~~java
@Transactional
public void createOrder() {
    saveHeader();
    saveLines();
}
~~~

If saveHeader and saveLines are also REQUIRED transactional methods invoked via proper proxies, they join the active transaction. If one fails, the whole unit of work can roll back.

There is no need to put @Transactional on every repository/service method once application boundaries are clear. Too many tiny boundaries obscure transaction ownership.

### 6.2. REQUIRES_NEW Is Not a Way to "Build Microservice Transactions"

~~~java
@Transactional
public void placeOrder() {
    orders.save(...);
    auditService.recordAttempt();
}
~~~

If recordAttempt uses REQUIRES_NEW, the audit transaction can commit even if the outer order transaction rolls back. That may be desired for audit attempts, yet not every event/audit should exist independently.

Remember also that REQUIRES_NEW may acquire a second connection while the outer transaction still holds one. With small pools and high concurrency, this can exhaust the connection pool or deadlock waiting for connections.

### 6.3. NESTED Differs from REQUIRES_NEW

NESTED typically uses savepoints inside the same physical transaction when supported; committing the nested part is not an independent database commit. If the outer transaction rolls back, nested changes still roll back. REQUIRES_NEW creates an independent transaction that can commit even if the outer transaction fails.

Never choose propagation by name alone. Determine the exact outcome required when the outer transaction commits, rolls back, or times out.

## 7. Isolation Levels and Concurrency Control

Isolation determines how concurrent transactions observe or affect each other. Common SQL levels:

| Isolation | General Meaning | Phenomena Still Possible Depending on Engine |
|---|---|---|
| READ UNCOMMITTED | Can read uncommitted changes | Dirty reads possible if engine supports it |
| READ COMMITTED | Each statement reads committed data | Non-repeatable reads/phantoms depending on engine |
| REPEATABLE READ | Stable snapshot/row reads per engine semantics | Phantom/serialization behavior varies |
| SERIALIZABLE | Behavior equivalent to a valid serial execution order | May abort/retry transactions due to serialization conflicts |

**Isolation level names alone are insufficient to infer every detail.** PostgreSQL, MySQL/InnoDB, and other databases differ in implementation and semantics. Read engine documentation, test under real workloads, and never assume all REPEATABLE READ implementations behave identically.

### 7.1. Dirty Reads, Non-Repeatable Reads, and Phantoms

- **Dirty read:** a transaction reads uncommitted data from another transaction.
- **Non-repeatable read:** the same row read twice inside one transaction yields different values because another transaction committed.
- **Phantom:** the same predicate query returns a different set of rows because another transaction inserted/deleted/updated matching rows.
- **Lost update:** two transactions read the same value and overwrite each other, losing one update.
- **Write skew:** transactions read the same snapshot and update disjoint rows, together violating an overall invariant.

An isolation level may prevent certain anomalies but not all. Complex invariants require constraints, locking, or serializable transactions with retries.

### 7.2. Optimistic Locking with JPA @Version

Optimistic locking fits when conflicts are infrequent. Entities hold a version:

~~~java
@Entity
public class InventoryItem {
    @Id
    private String sku;

    private int availableQuantity;

    @Version
    private long version;

    public void reserve(int quantity) {
        if (quantity <= 0 || availableQuantity < quantity) {
            throw new InsufficientStockException();
        }
        availableQuantity -= quantity;
    }
}
~~~

On update, JPA uses version to detect whether another transaction modified the row. One transaction receives OptimisticLockException/ObjectOptimisticLockingFailureException instead of silently overwriting.

The caller must decide between bounded retries and returning conflict. Retries must re-read fresh state and re-evaluate business rules from scratch; never replay a stale write as if no contention occurred.

### 7.3. Pessimistic Locking

To serialize operations on a row, use SELECT FOR UPDATE or JPA LockModeType.PESSIMISTIC_WRITE. The row remains locked until the transaction finishes.

Advantages: prevents other transactions from updating locked rows per engine semantics. Drawbacks:
- Long locks increase contention.
- Deadlocks occur if lock acquisition order differs.
- Lock timeouts must be configured.
- Does not protect invariants spanning unlocked rows.
- Easily creates hot-row bottlenecks.

Keep transactions short and acquire locks in a consistent order to minimize deadlocks.

### 7.4. Database Constraints Are the Last Line of Defense

If emails must be unique, add a unique constraint in the DB rather than checking with SELECT before INSERT. Two concurrent requests can both see "not found"; only a database constraint enforces uniqueness at the commit boundary.

Similarly, CHECK constraints, foreign keys, NOT NULL, and conditional updates protect foundational invariants. Domain validation is still needed to return clear business errors.

## 8. Transactions in Spring Data JPA

Spring Data repositories have default transaction semantics depending on method type; however, application services should normally define clear use-case boundaries so multiple repository calls join the same unit of work.

### 8.1. Entity Lifecycle and Flush

In JPA:
- New entities start transient.
- persist/save puts entities into the persistence context.
- Managed entities undergo dirty checking.
- flush synchronizes changes to the database but **does not mean commit**.
- commit ends the transaction and flushes if needed.
- rollback discards transaction changes per resource semantics.

~~~java
@Transactional
public void renameOrder(OrderId id, String newName) {
    OrderEntity order = repository.findById(id)
        .orElseThrow(OrderNotFoundException::new);

    order.setDisplayName(newName);
    // JPA dirty checking persists the change at flush/commit.
}
~~~

Explicitly calling save on a managed entity inside a transaction is not strictly necessary. Still, repository abstractions and specific mappings may behave differently; understand the persistence context to avoid redundant queries.

### 8.2. Flush Can Detect Errors Before Commit

Some constraint violations surface only at flush/commit rather than at save. If you need to catch errors at a specific point, flush intentionally; remember that flush neither makes changes durable nor releases locks before commit.

### 8.3. Lazy Loading and Transaction Boundaries

Lazy relationships can fail when accessed outside the persistence context, or trigger N+1 queries if entities are serialized in controllers. Build DTOs/projections inside the application boundary and query needed data intentionally. Do not hold long transactions just to keep EntityManager open for rendering or network responses.

### 8.4. Open Session in View

Open Session in View can keep the persistence context open through the web response, allowing controllers/views to touch lazy fields and fire SQL outside explicit service transactions. This makes query behavior hard to measure and can hold resources longer than intended. For APIs, consider disabling OSIV and using DTOs/projections, though verify all use cases before changing it.

## 9. Read-Only Transactions and Transaction Timeouts

**@Transactional(readOnly = true)** signals read intent and lets frameworks/providers optimize. With JPA/Hibernate, depending on configuration, it can alter flush modes or dirty-checking behavior. It is not a security guarantee blocking all database writes.

Example:

~~~java
@Transactional(readOnly = true)
public Optional<OrderSummary> findOrder(OrderId id) {
    return repository.findSummaryById(id);
}
~~~

If writes must truly be prevented, enforce database privileges, read replicas, or other appropriate safeguards.

### 9.1. Timeouts

Transaction timeout limits how long a transaction may remain active as supported by the transaction manager/driver/database. It does not replace:
- HTTP request deadlines.
- JDBC query timeouts.
- Connection acquisition timeouts.
- Lock wait timeouts.
- Downstream client timeouts.

Establish an end-to-end time budget and propagate remaining deadlines. If an HTTP client already timed out while the transaction still holds locks or connections, the system wastes resources doing unnecessary work.

### 9.2. Do Not Make Network Calls Inside Transactions

Risky pattern:

~~~java
@Transactional
public void placeOrder(PlaceOrderCommand command) {
    Order order = orders.save(...);
    paymentClient.authorize(order); // network call while DB tx is open
    order.markAuthorized();
}
~~~

If Payment takes 4 seconds, the Order DB transaction can hold connections/locks for 4 seconds. If Payment succeeds but Order commit fails, the two services diverge. If the caller retries, duplicate payment attempts can occur.

Split into a clear workflow:
1. Save Order as PENDING_PAYMENT along with an outbox command/event in a local transaction.
2. Commit.
3. Worker calls Payment with an idempotency key.
4. Payment manages its own transaction.
5. Outcome is emitted via event or callback.
6. Order updates status in its own transaction.
7. On failure or expiry, workflow performs retries/compensation/reconciliation.

Not every business flow needs to be async; if a synchronous API is chosen, you still need timeouts, idempotency, and handling for unknown states. The crucial point is never holding a local DB transaction open across network calls.

## 10. Transactions and Multiple Datasources

A service might use multiple databases for legacy reasons or read/write separation. In that case:
- Identify which datasource owns which data.
- Create explicit transaction managers per resource.
- Do not assume a single default @Transactional spans all datasources.
- Consider distributed transactions only when semantics and infrastructure truly demand and support them.
- Prefer ownership/consistency designs that minimize the need for cross-database atomic commits.

Example of two independent datasources:

~~~java
@Transactional("orderTransactionManager")
public void saveOrder(Order order) {
    orderRepository.save(order);
}

@Transactional("auditTransactionManager")
public void recordAudit(AuditRecord audit) {
    auditRepository.save(audit);
}
~~~

These two methods have separate transactions. Calling both inside one method does not make their commits atomic. Coordination requires workflows, outboxes, or properly configured transaction coordinators.

### 10.1. Is JTA/XA Always the Answer?

XA/JTA can coordinate distributed transactions across supporting resources, but introduces:
- Transaction coordinators and recovery logs.
- Driver/resource compatibility constraints.
- Operational complexity.
- Longer locks and transaction durations.
- Complex failure/recovery modes.
- Difficulty scaling across independent services and third parties.

XA may fit certain controlled applications/infrastructures, yet it is not the default way to connect every microservice. External payment providers or message brokers typically cannot join an application's XA transaction.

## 11. Transactional Outbox: Committing Data and Events Together

A common bug when publishing events:

~~~text
BEGIN DB transaction
  INSERT order
COMMIT
publish OrderCreated to broker
~~~

If the process crashes after commit but before publish, the order exists without an event emitted. If published before commit and the transaction rolls back, consumers receive an event for a nonexistent order.

**Transactional Outbox** solves dual writes by saving business data and an outbox record in the same local transaction.

~~~text
Order Service transaction
  BEGIN
    INSERT order
    INSERT order_items
    INSERT outbox(event_id, event_type, payload, status)
  COMMIT
             |
             v
       Outbox Relay
             |
             v
          Broker
             |
        +----+----+
        |         |
        v         v
    Inventory   Notification
~~~

### 11.1. Illustrative Outbox Schema

~~~sql
CREATE TABLE outbox_messages (
    event_id UUID PRIMARY KEY,
    aggregate_type VARCHAR(100) NOT NULL,
    aggregate_id VARCHAR(100) NOT NULL,
    aggregate_version BIGINT,
    event_type VARCHAR(200) NOT NULL,
    payload JSONB NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL,
    published_at TIMESTAMPTZ,
    attempts INTEGER NOT NULL DEFAULT 0
);
~~~

This schema is illustrative. Production requires considering indexes, partitioning, payload size, classification, retention, locking strategies, polling efficiency, and cleanup. Never let the outbox grow unbounded.

### 11.2. Relay and Delivery Semantics

The relay can:
- Poll batches using published_at/row locks.
- Use CDC from the transaction log.
- Publish messages then mark published.
- Retry transient failures with backoff.
- Route overdue messages to alerting/DLQ per policy.

A relay can publish successfully and crash before marking published. On restart, it publishes a duplicate. Thus outbox typically provides **at-least-once delivery**, not exactly-once by default.

Events need stable eventIds and consumers need idempotency/dedup. Marking published before broker confirmation risks losing events; marking after confirmation can create duplicates. Accept and properly handle the delivery semantics.

### 11.3. Ordering and Aggregate Version

If events for the same aggregate require ordering, attach aggregateId and aggregateVersion, publish using an appropriate partition/key, and check versions at consumers. Multiple workers polling the same outbox can publish out of order without proper ownership/locking.

Never assume system-wide timestamps represent exact ordering. Use sequences/versions generated in the source transaction when semantics require it.

### 11.4. Outbox Does Not Replace Event Contracts

Payloads still need schemas/versions, owners, semantics, data classification, consumers, retention, and compatibility. Outbox guarantees only that business state and event intent are recorded in the same transaction; it does not guarantee consumers succeed or business processes complete.

## 12. Inbox and Idempotent Consumers

Consumers can receive the same event multiple times due to broker redeliveries, relay retries, or consumer crashes. If handlers repeat side effects, state corrupts.

An **inbox/dedup table** stores processed eventIds:

~~~sql
CREATE TABLE processed_messages (
    consumer_name VARCHAR(150) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Inside one local transaction:
1. Insert eventId into processed_messages.
2. On unique conflict, the event was already processed; skip per policy.
3. If new, update domain state.
4. Commit both the inbox marker and domain changes together.
5. Ack the broker only after the transaction commits.

~~~java
@Transactional
public void handle(OrderCreated event) {
    boolean firstDelivery = inbox.tryRegister(
        "inventory-consumer", event.eventId());

    if (!firstDelivery) {
        return;
    }

    inventory.reserve(event.orderId(), event.items());
}
~~~

This is pseudocode; unique constraint race handling and transaction exceptions must match your DB/repository implementation. If inbox insertion and domain updates are not in the same transaction, crashes can produce "marked as processed yet unprocessed" or "processed yet unmarked" states.

### 12.1. Business-Level Idempotency

Deduplicating by eventId stops the same message from being applied twice, yet two events with different IDs can represent the same business command. For example, a client sends POST /payments twice with different request IDs for the same order. Payment still needs business-operation idempotency keys, unique constraints, and attempt states.

### 12.2. Inbox Retention

Deleting processed_messages too early while the broker can still replay old events allows duplicates to be reprocessed. Retention must align with broker retention, replay policies, business idempotency, and recovery capabilities. Version/aggregate state checks can provide extra protection.

## 13. Saga: Coordinating Multiple Local Transactions

An order workflow might proceed through:
1. Order creates a PENDING order.
2. Inventory reserves stock.
3. Payment authorizes.
4. Order confirms.
5. Fulfillment starts.

Each step commits its own transaction. If Payment fails after Inventory reserved, the system must release the reservation. This is a **Saga**, a sequence of local transactions with compensating steps when needed.

~~~text
Create Order
    |
    v
Reserve Inventory
    |
    +-- failure --> Reject Order
    |
    v
Authorize Payment
    |
    +-- failure --> Release Inventory
    |                |
    |                v
    |             Cancel Order
    |
    v
Confirm Order
    |
    v
Request Fulfillment
~~~

### 13.1. Choreography vs. Orchestration

- **Choreography:** services emit events and others react; no central coordinator holds the entire flow.
- **Orchestration:** a saga orchestrator manages state and decides next steps, timeouts, retries, and compensations.

Choreography suits short flows with few steps and clear semantics. When flows are long, branch heavily, or involve complex timeouts/compensations, orchestration makes state and ownership clearer. Both require idempotency, durable state, and observability.

### 13.2. Compensation Is Not a Database Rollback

Rollback cancels uncommitted changes within one transaction. Compensation is a **new business action** bringing the system back to an acceptable state after an earlier step has committed.

Examples:
- Release inventory reservation.
- Void payment authorization.
- Issue refund if already captured.
- Cancel shipment if not yet dispatched.

A refund does not erase the charge history; it creates a new transaction. Compensation can fail or restore only partially. Sagas need pending/manual review states and reconciliation when compensation does not complete cleanly.

### 13.3. Saga State Machine

A workflow might have states:
- STARTED
- INVENTORY_RESERVED
- PAYMENT_AUTHORIZED
- ORDER_CONFIRMED
- COMPENSATING
- COMPENSATED
- FAILED_REQUIRES_REVIEW
- COMPLETED

Every transition needs:
- Valid preconditions.
- Version/optimistic locking.
- Idempotency keys.
- Timeouts and retry policies.
- Emitted events.
- Crash recovery mechanics.
- Auditing and correlation IDs.

Never store saga state only in worker memory. After a restart, the system must recover in-flight steps and know which operations have committed.

## 14. Java/Spring: Organizing Transactions by Application Service

A common pattern:
- Controller accepts requests, validates basic inputs, and calls a use case.
- Application service defines the transaction boundary.
- Domain model enforces invariants.
- Repository saves aggregates.
- Outbox repository writes event intent in the same transaction.
- Workers/relays execute external work outside the transaction.

~~~java
@Service
public class CreateOrderHandler {
    private final OrderRepository orders;
    private final OutboxRepository outbox;

    public CreateOrderHandler(
            OrderRepository orders,
            OutboxRepository outbox
    ) {
        this.orders = orders;
        this.outbox = outbox;
    }

    @Transactional
    public OrderResult handle(CreateOrderCommand command) {
        Order order = Order.create(command);
        orders.save(order);

        outbox.append(OrderCreated.from(order));

        return new OrderResult(order.id(), order.status());
    }
}
~~~

Controllers should not manage EntityManagers or call commit directly. Application services express a single use case with a clear transaction boundary.

### 14.1. Do Not Put Broad Transactions on Controllers

If a controller method invokes multiple application services with different transaction semantics, a controller-level @Transactional can hold resources too long and make propagation unpredictable. Place boundaries near use cases/application services, where it is clear which invariants must commit together.

### 14.2. Do Not Return Managed Entities Outward

Return DTOs/value objects after the transaction ends. Avoid lazy loading inside JSON serializers and avoid exposing internal persistence models.

### 14.3. Separate Read and Write Transactions When Appropriate

Read queries can use projections, read-only transactions, or read replicas if consistency allows. Write commands must protect invariants and target the primary/transactional store. CQRS can be valuable, yet avoid overcomplicating every simple CRUD service with two models.

## 15. Transaction Propagation and Event Publishing Pitfalls in Spring

### 15.1. @TransactionalEventListener

Spring can handle application events at phases like AFTER_COMMIT, AFTER_ROLLBACK, or BEFORE_COMMIT. AFTER_COMMIT ensures the listener runs only after a successful commit, yet an in-process listener still risks process crashes between commit and listener completion. It does not replace a durable outbox when losing events is unacceptable.

Example:

~~~java
@Component
public class OrderEventListener {
    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void on(OrderCreatedLocalEvent event) {
        // Trigger a best-effort in-process action.
    }
}
~~~

Suitable for recoverable side effects or those not requiring strict durability. For cross-service events where intent must never be lost, write an outbox record inside the source transaction.

### 15.2. BEFORE_COMMIT Does Not Commit the Broker with the DB

If a message is published to a broker in BEFORE_COMMIT, the broker may receive the message while the DB transaction subsequently rolls back. The two resources remain independent unless properly configured transaction coordination exists and is supported. Outbox avoids dual writes by recording message intent in the same database transaction.

### 15.3. Transactional Event Listeners with REQUIRES_NEW

A listener running after commit and writing an audit record in a new transaction can make sense, provided connections, retries, and listener errors are accounted for. If the listener fails post-commit, the business transaction has already completed; retry/durable processing is needed for mandatory side effects.

## 16. Deadlocks, Lock Timeouts, and Prevention

Deadlocks occur when:
- Transaction A holds row 1 and waits for row 2.
- Transaction B holds row 2 and waits for row 1.

~~~text
Transaction A                Transaction B
-------------                -------------
LOCK row 1                   LOCK row 2
WAIT row 2                   WAIT row 1
       \                     /
        +---- DEADLOCK -----+
~~~

Databases typically detect deadlocks and abort one transaction to break them. Applications should classify the error and perform bounded retries if the operation is idempotent/safe to re-execute.

Mitigations:
- Acquire locks in a consistent order.
- Keep transactions short.
- Query using proper indexes to avoid overly wide range locks.
- Never make network calls while holding locks.
- Update as few rows as possible.
- Use optimistic locking under low contention.
- Configure lock timeouts and monitor deadlock metrics.
- Inspect query plans and transaction durations.

Never retry deadlocks infinitely. Backoff/jitter and retry budgets prevent transactions from repeatedly colliding.

## 17. Connection Pools and Transaction Duration

A transaction normally occupies a connection for as long as the resource needs it. If 100 requests/s hold connections for 2 seconds on average, average concurrent connection demand by Little's Law is roughly 200, before bursts.

A 50 ms transaction and a 3-second transaction have vastly different impacts even when running the exact same UPDATE statement. Therefore:
- Do not call external APIs inside transactions.
- Do not wait on user input or sleep.
- Avoid N+1 queries inside units of work.
- Do not serialize large responses while holding a connection.
- Use appropriate batching while avoiding massive transactions.
- Track active/idle/pending connections, acquisition latency, and transaction duration.
- Calculate total pool size across all replicas during autoscaling and rolling deployments.

Pool size is not a DB capacity target. Too many active connections increase contention and reduce throughput. Size pools from benchmarks and DB budgets.

## 18. Transactions in Batch Processing

Batch jobs may process millions of rows. A single monolithic transaction:
- Holds locks for long periods.
- Consumes excessive undo/redo/WAL.
- Carries massive rollback overhead.
- Ties up connections long.
- Causes replication lag.
- Is hard to resume after errors.

Split into checkpointed batches:
1. Fetch a slice of records in a stable order.
2. Process within a bounded transaction.
3. Save checkpoint/cursor or processed status in the same transaction if needed.
4. Commit.
5. Repeat.
6. Design idempotency for crash recovery.

### 18.1. Spring Batch

Spring Batch provides job/step/chunk processing and chunk-level transaction boundaries. Chunk size trades off memory, lock duration, commit overhead, and restartability. Choose by measurement—there is no universal optimal number.

### 18.2. Avoid Offset Pagination for All Batches

When data changes concurrently, large OFFSET/LIMIT queries can be slow and skip or duplicate rows depending on the query. Keyset pagination or ID/version checkpoints can work better. Define snapshot semantics and how new/updated rows are handled during execution.

### 18.3. Batch Side Effects

If each row calls an external API, do not keep the chunk's DB transaction open during network calls. Create durable work items/outboxes and process externally, or design chunks/workers with clear timeouts, retries, and idempotency.

## 19. Reactive Spring and Transaction Context

With Spring WebFlux/R2DBC, transaction contexts typically attach to the Reactor context rather than imperative ThreadLocals. Therefore:
- Use the corresponding reactive transaction manager.
- Keep pipelines reactive; avoid arbitrary blocking.
- Configure TransactionalOperator or reactive annotations properly.
- Avoid switching threads casually in ways that drop context.
- Avoid transactions spanning non-terminating publishers.
- Cancellation and backpressure can affect lifecycles.
- Test rollback on reactive chain errors/cancellations.

Illustrative example:

~~~java
Mono<Order> createOrder(Order order) {
    return transactionalOperator.transactional(
        orderRepository.save(order)
            .flatMap(saved -> outboxRepository.save(
                OutboxMessage.orderCreated(saved))
                .thenReturn(saved))
    );
}
~~~

This is pseudocode; return types and repositories must match Spring Data R2DBC. Never blindly apply ThreadLocal/JPA patterns to a reactive stack.

## 20. Transaction Boundaries and Security

Transactions ensure atomic data changes, not caller authorization. Authorization must be checked in use cases and tenant/resource restrictions enforced appropriately.

Principles:
- Authenticate identity before executing commands.
- Verify permissions on specific resources, not just endpoints.
- Obtain tenant ID from verified identity/context, never trust client-supplied fields.
- Include tenant predicates in read/write paths.
- Never log payloads/credentials inside transaction errors.
- Audit critical changes with actor, action, resource, and correlation.
- Retain audit records per policy with clear failure semantics.

A request may be authorized initially yet lose permissions before commit. For high-risk use cases, determine when authorization must hold and whether versioning/locking is needed to protect the decision.

## 21. Schema Migrations While Services Are Running

Services normally run multiple instances with old and new versions coexisting during rollouts. Migrations need backward/forward compatibility.

Expand-and-contract pattern:

~~~text
1. EXPAND
   Add nullable column/table/index; old code still works.

2. DEPLOY COMPATIBLE CODE
   New code can read old/new representation.
   Writes follow a controlled strategy.

3. BACKFILL
   Migrate historical rows in bounded batches.
   Track progress and reconcile.

4. SWITCH
   New code reads/writes the new representation.
   Verify counts, constraints and business results.

5. CONTRACT
   Remove old column/path only after no active version needs it.
~~~

Dual writes can cause mismatches if one write succeeds while the other fails. Use outboxes, reconciliation, or a single source of truth per phase. Never run destructive migrations while old code versions still depend on that schema.

### 21.1. Flyway/Liquibase

Migration tools help version schema changes and execute them safely. Migrations should:
- Be versioned and reviewed.
- Be idempotent or have clear tool-tracked states.
- Be tested against representative data.
- Have rollback or forward-fix strategies.
- Avoid unvetted full-table blocking operations.
- Have owners and runbooks.
- Be compatible with rolling deployments.

DDL rollbacks are not always feasible or safe; sometimes forward-fix is the right strategy. Check table locking behavior and execution duration on the real engine.

## 22. Testing Transaction Behavior

Unit tests mocking repositories do not prove transactions commit/roll back properly. Integration tests against a real database are required, usually via Testcontainers or equivalent test environments.

Critical tests:
- If inserting an order item fails, the order header rolls back.
- If outbox insertion fails, the order does not commit without event intent.
- RuntimeExceptions/checked exceptions roll back per rules.
- Constraint violations are handled properly.
- Two competing requests do not oversell.
- Optimistic locking conflicts are detected and handled.
- Duplicate events produce no repeated side effects.
- Transaction timeouts/deadlocks are observed.
- Schema migrations work with old/new versions during rollouts.
- Multi-tenant queries never read/write across tenants.
- Read-only paths do not emit unexpected writes.

### 22.1. Illustrative Rollback Test

~~~java
@Test
void orderAndOutboxAreRolledBackTogether() {
    assertThatThrownBy(() -> orderService.placeOrder(commandThatFails()))
        .isInstanceOf(RuntimeException.class);

    assertThat(orderRepository.findAll()).isEmpty();
    assertThat(outboxRepository.findAll()).isEmpty();
}
~~~

Tests must run with transaction and database configs equivalent to the application. Spring's test framework can auto-open a test transaction and roll it back at the end, so pay close attention to which boundary actually commits/rolls back. Never let a test transaction mask real service transaction behavior.

### 22.2. Testing Concurrent Invariants

For example, stock has only 5 units, and two concurrent requests want to reserve 4 units:
- Both must not succeed if invariants forbid overselling.
- Total reserved must not exceed 5.
- One request receives a clear business rejection/conflict.
- Retries do not duplicate reservations.
- Final data aligns with the source of truth.

Concurrency tests must coordinate via barriers/latches to create real overlap rather than invoking two methods sequentially.

## 23. Observability for Local Transactions

Monitor:
- Transaction counts and outcomes (commit/rollback).
- Transaction duration p50/p95/p99.
- Active transactions/connection pools.
- Connection acquisition waits and timeouts.
- Lock waits, deadlocks, serialization failures.
- Query latency/slow queries.
- Affected rows and constraint violations.
- Outbox backlog age, publish attempts, and failures.
- Inbox duplicate counts and processing lag.
- Saga state age, timeouts, and compensation failures.
- Projection lag and reconciliation mismatches.

Never put raw customer IDs, emails, payment tokens, or full SQL parameters into metric labels/logs. Use aggregate dimensions and controlled correlation IDs. Error logs must suffice for diagnosis without exposing sensitive payloads.

### 23.1. Transaction Duration Is a Key Signal

A transaction averaging 40 ms yet hitting 8 seconds at p99 can cause pool starvation and lock contention. Break down by use case/transaction name while keeping cardinality bounded. Traces should show queries, external calls, and connection wait times; if a network call occurs inside a transaction, make sure it stands out.

### 23.2. Post-Commit Business Outcomes

A successful database commit does not mean the workflow finished. Track:
- Orders stuck in PENDING_PAYMENT too long.
- Unpublished outbox events.
- Consumer lag.
- Pending saga compensations.
- Unreleased reservations.
- Unreconciled payment results.
- Projections lagging behind SLO.

A dashboard showing only SQL commit rates can look green while customers are stuck.

## 24. Troubleshooting Transaction and Data Incidents

### 24.1. Connection Pool Exhaustion

Symptoms: connection acquisition timeouts, growing pending threads, DB showing many active connections or long transactions.

Investigate:
1. Active/idle/pending pool counts per service.
2. Transaction durations and query latencies.
3. Connection leaks or code holding streams/result sets open.
4. Network calls inside transactions.
5. Autoscaling pushing total pools past DB budgets.
6. REQUIRES_NEW creating extra connection demand.
7. Deadlocks/lock waits preventing transactions from finishing.

Mitigate by shedding unnecessary load, bounding concurrency, fixing long transactions/queries, and adjusting pool budgets. Never blindly raise maxPoolSize when the DB is already saturated.

### 24.2. Deadlocks Spiking After a Release

- Identify contending query fingerprints and tables/rows.
- Inspect lock acquisition order in new code.
- Check whether index changes widened scan/lock ranges.
- Determine if transactions hold locks during network waits.
- Add bounded retries for transient errors on safe operations.
- Roll back the release if necessary.
- Add concurrency tests to reproduce.

### 24.3. Growing Outbox Backlog

- Check broker availability/quotas.
- Check relay errors, credentials, and schema compatibility.
- Check DB polling/locking and batch sizes.
- Measure oldest unpublished message age.
- Scale relay concurrency within broker and DB budgets.
- Never delete messages just to turn dashboards green.
- Reconcile unpublished aggregates/events if loss is possible.

### 24.4. Stuck Sagas

- Locate saga state and the last committed step.
- Check idempotency keys and event history.
- Determine whether it is a true timeout or delayed events.
- Retry the step if safe, or run compensation.
- If Payment outcome is undetermined, query/reconcile the provider before retrying side effects.
- Record audits and manual review states when auto-recovery fails.
- Verify customer-facing status matches reality.

Never manually edit multiple service databases to "force everything into the desired state" without owners and audit trails.

## 25. Example Order Creation Workflow with Spring, Outbox, and Saga

An illustrative design:

**Step 1 — Order receives the command.** Authenticate caller, check idempotency key, validate items, and persist Order PENDING along with Outbox OrderPlaced in one Order DB transaction.

**Step 2 — Relay publishes.** The outbox relay sends OrderPlaced with eventId and aggregateVersion. If the relay publishes and crashes before marking, the event may be sent again.

**Step 3 — Inventory consumes.** Inbox and reservation update sit in the same Inventory DB transaction. If the event is duplicate, the consumer ignores it. If stock is short, Inventory emits ReservationRejected.

**Step 4 — Payment consumes command.** Payment uses an idempotency key tied to the order/payment attempt. Payment persists PENDING/AUTHORIZED/DECLINED in a local transaction.

**Step 5 — Order updates.** Order receives InventoryReserved and PaymentAuthorized events and updates saga/order state in its own transaction.

**Step 6 — Complete or compensate.** If Payment is declined, the saga asks Inventory to release the reservation and transitions Order accordingly. If callbacks are lost, reconciliation discovers undetermined transactions.

~~~text
Order DB                    Inventory DB                 Payment DB
--------                    ------------                 ----------
PENDING order               (no reservation)             (no payment)
outbox OrderPlaced
   | commit
   v
publish event
   |
   +-----------------------> reserve stock
                              inbox + stock + reservation
                              commit
                                  |
                                  v
                              InventoryReserved
   <------------------------------+
   |
   v
Order saga state update
outbox AuthorizePayment
   |
   +---------------------------------------------------->
                                               inbox/idempotency
                                               payment attempt
                                               commit
                                                       |
                                                       v
                                                PaymentAuthorized
   <---------------------------------------------------+
   |
   v
Order CONFIRMED + outbox OrderConfirmed
   |
   v
Fulfillment starts
~~~

The diagram omits timeout/rejection branches to highlight transaction boundaries. In practice, every message handler needs its own outbox when emitting further events and must record local state alongside event intent atomically.

### 25.1. Idempotency Keys and Unique Constraints

Store:
- client-sent requestKey.
- operation type.
- resource/order reference.
- generated outcome.
- processing status.
- expiration time per policy.

Place unique constraints over the appropriate key scope. If a key is reused with a different payload, return conflict instead of returning a stale mismatched result. Do not use a global idempotency key without tenant/client scoping when isolation is required.

### 25.2. Reconciliation Is Part of the Design

Callbacks and events cannot be guaranteed to arrive strictly once. Reconciliation jobs can find:
- Payments stuck PENDING too long.
- Reservations without an active order.
- PENDING orders whose Payments are already authorized.
- Outbox items unpublished past SLA.
- Inbox processing errors.
- Sagas stuck COMPENSATING too long.

Reconciliation must be idempotent, rate-limited, audited, and owned. It should not be a manual script only the original author knows how to run.

## 26. Common Mistakes

**One transaction wrapping the whole request and all API calls.** Holds DB connections/locks during network waits and provides zero atomicity across other databases.

**Using @Transactional and assuming all repositories share one transaction.** Multiple datasources/transaction managers can operate independently.

**Calling transactional methods via self-invocation.** Bypasses proxies so transactions may not start as expected.

**Swallowing exceptions inside transactional methods.** Spring misses the error to roll back, or marks rollback-only and fails at commit.

**Using REQUIRES_NEW for every audit/event.** Creates unintended independent commits, increases connection pressure, and can log audits for rolled-back business actions.

**Using SERIALIZABLE isolation for every query.** Increases contention/serialization aborts; choose per invariant and benchmark workloads.

**Validating only via SELECT before INSERT.** Race conditions persist; use unique constraints or conditional writes.

**Reading stock and deducting from stale values.** Causes lost updates/overselling; use atomic conditional updates or locking/versioning.

**Publishing events before DB commit.** Consumers may process events for data that does not exist or will roll back.

**Committing DB then publishing directly without an outbox.** Crashes between steps lose events.

**Believing outbox guarantees exactly-once.** Relays can publish duplicates; consumers need idempotency.

**Marking inbox processed before committing domain updates.** Crashes can skip messages permanently despite incomplete business work.

**Keeping transactions open during HTTP calls.** Increases lock duration and pool pressure without creating distributed atomicity.

**Using transaction rollback to undo committed Payments.** Requires compensation like void/refund; you cannot roll back another service's committed transaction.

**Sharing database credentials across all services.** Fails to enforce ownership and blast radius.

**Running entire batches in one transaction.** Increases locks, logs, and rollback costs; split into chunks/checkpoints.

**Skipping concurrency tests.** Sequential unit tests miss lost updates, duplicate reservations, and deadlocks.

**Relying on automatic test transaction rollback to prove service rollback.** Framework-managed test transactions can mask real boundaries.

**Purging outbox/inbox arbitrarily after N days.** Breaks replays, deduplication, or audits; align retention with delivery/recovery policies.

**Using stale caches/projections for final transaction decisions.** Read models lag; verify at the owner when invariants demand it.

## 27. Case Study Exercise

A Commerce system has Order, Inventory, and Payment services. Each has its own database running on a shared PostgreSQL cluster.

- The Order endpoint starts a @Transactional method.
- The method saves Order PENDING.
- It makes an HTTP call to Inventory to reserve stock.
- Inventory commits the reservation.
- It calls Payment to authorize.
- Payment authorizes successfully and commits.
- Order updates to CONFIRMED, yet the Order DB transaction times out before commit.
- The client receives 504 and retries POST /orders.
- The system creates a new order and calls Payment again.

### Questions

1. Why couldn't Order's @Transactional roll back Inventory's reservation or Payment's authorization?
2. Why does keeping Order's transaction open across two HTTP calls risk pools/locks?
3. If Payment authorized yet Order timed out, which business states are now undetermined?
4. What idempotency keys should Order and Payment use to avoid duplicate transactions?
5. How do you design Outbox so Order state and publish intent commit atomically?
6. Which changes must Inventory/Payment inbox tables commit in the same transaction with?
7. What compensation does the saga need when Payment fails after Inventory reserved?
8. When Payment times out and you do not know whether the provider authorized, should you query/reconcile or retry blindly?
9. Which metrics detect pending orders, outbox backlogs, and orphan reservations?
10. Which concurrency and failure-injection tests are needed?

### Solution Direction

- Split each service into local transactions.
- Order creates PENDING and an outbox command in one short transaction.
- Relay publishes events/commands post-commit.
- Inventory processes reservations with inbox/idempotency in its own transaction.
- Payment uses idempotency keys and durably persists payment attempts.
- Order receives outcomes and updates saga state in a new transaction.
- Compensation releases inventory or voids/refunds depending on completed steps.
- Timeouts create UNKNOWN/PENDING states requiring reconciliation, never assuming failure.
- Add unique constraints, appropriate optimistic/pessimistic locking, and workflow tests.

## 28. Transaction Design Checklist for a Java/Spring Service

1. **Ownership:** which tables/aggregates does the service own and where does it have write privileges?
2. **Invariants:** which business rules must hold at commit?
3. **Boundaries:** which use cases form a single local unit of work?
4. **Transaction manager:** configured for the right datasource/JPA/JDBC/R2DBC resource?
5. **Proxies:** is @Transactional invoked through the Spring proxy as expected?
6. **Propagation:** do REQUIRED/REQUIRES_NEW/NESTED provide the needed semantics?
7. **Rollback:** are checked/unchecked exceptions and catch behavior explicit?
8. **Isolation:** does the isolation level protect invariants, verified on the real engine?
9. **Concurrency:** are constraints, optimistic/pessimistic locks, or conditional updates suitable?
10. **Duration:** are transactions short, without waiting on network/users/brokers?
11. **Pools:** do total connections across max replicas/rollouts stay within DB budgets?
12. **JPA:** are flushing, lazy loading, OSIV, and entity serialization controlled?
13. **Outbox:** are state and event intent written in the same transaction when needed?
14. **Inbox:** do dedup markers and domain updates commit together?
15. **Saga:** do cross-service workflows have durable state, timeouts, retries, compensation, and recovery?
16. **Idempotency:** are side-effecting commands protected against client/broker retries?
17. **Migrations:** are schema changes compatible with old/new code during rollouts?
18. **Security:** are authorization/tenant isolation and auditing placed at proper boundaries?
19. **Observability:** tracking transaction duration, rollbacks, locks, pools, backlogs, and saga age?
20. **Testing:** integration, concurrency, failure, rollback, and recovery tests?
21. **Retention:** do outbox/inbox/audits have retention matching replay and policies?
22. **Reconciliation:** is there a mechanism to detect and heal unknown/orphan states?
23. **Runbooks:** who handles deadlocks, pool exhaustion, backlogs, and stuck sagas?
24. **Correctness:** do API responses reflect business truth rather than reporting false success?

## 29. Key Takeaways

- **Each microservice owns its write data and domain invariants.** Database clusters can be shared, yet ownership and access controls must be explicit.
- **@Transactional only manages transactions for the configured resource/transaction manager.** It does not create atomic commits across databases or HTTP services.
- **Wrap transactions around short, local use cases with clear invariants.** Never hold connections/locks while making network calls or waiting externally.
- **Propagation, isolation, rollback rules, and Spring proxy semantics directly affect behavior.** Understand and test them rather than merely adding annotations.
- **Constraints, conditional updates, and optimistic/pessimistic locking** protect data under concurrency; unconditional read-then-write easily causes lost updates/overselling.
- **Outbox** writes business state and event intent in the same transaction; **inbox/idempotency** handles duplicate deliveries and repeated side effects.
- **Sagas** coordinate local transactions; compensation is a new business action, not rolling back a database transaction committed in another service.
- **Migrations, batches, reactive flows, and connection pools** each have transaction lifecycles that must be managed.
- **Observability and reconciliation** uncover unknown states, backlogs, lock contention, and inconsistent data.
- **A service is trustworthy only when business state remains correct across successes, timeouts, retries, crashes, and recovery**, not merely when requests return HTTP 200.
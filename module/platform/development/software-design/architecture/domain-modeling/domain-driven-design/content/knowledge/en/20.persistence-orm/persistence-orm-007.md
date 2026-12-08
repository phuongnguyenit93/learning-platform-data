# Persistence Context Scope and Transaction Boundaries

In Domain-Driven Design (DDD), the domain model protects business rules, while persistence is responsible for storing and restoring state. When using an ORM such as JPA/Hibernate, these two sides commonly meet through the **persistence context** and **database transactions**.

These two concepts are closely related yet not synonymous. The persistence context manages the entities an ORM is tracking within a unit of work. The transaction defines the scope of data changes committed or rolled back in the database. Without understanding their boundaries, applications easily run into detached entities, lazy loading failures, unintended updates, premature writes, or long-running transactions.

The practical principle is to **place the transaction around a meaningful use case, let the persistence context serve that unit of work, and keep aggregate changes within the required consistency boundary**. You need to know clearly when the ORM tracks objects, when SQL is sent, and when data is actually committed.

## 1. Distinguishing Persistence Context, Transaction, and Unit of Work

### 1.1. What is a persistence context?

In JPA, a persistence context is a set of managed entity instances. `EntityManager` provides APIs to persist, find, merge, remove, and synchronize entities; changes on managed entities are typically tracked through dirty checking.

A persistence context usually handles:

- Tracking entities in the managed state.
- Maintaining an identity map so one database identity corresponds to one managed object in the context.
- Detecting entity changes via dirty checking.
- Coordinating synchronization of object state with the database on flush.
- Managing relationships and data loading mechanisms such as lazy loading.

In Hibernate, `Session` is the core API corresponding to this working concept; JPA's `EntityManager` is typically implemented on top of `Session`.

### 1.2. What is a database transaction?

A transaction is a unit of work in the database consisting of one or more SQL statements committed or rolled back according to transactional properties.

Transactions ensure data changes adhere to ACID properties to the extent provided by the database and transaction configuration:

- **Atomicity:** changes in the transaction succeed together or roll back together.
- **Consistency:** constraints are upheld before and after the transaction.
- **Isolation:** concurrent transactions observe data according to the chosen isolation level.
- **Durability:** committed changes are durably stored per database configuration.

Transactions do not know the business rules of `Order`, `Customer`, or `Payment`. Business invariants must be protected by the domain model and supported by appropriate transactions and constraints.

### 1.3. What is a Unit of Work?

Unit of Work is a design pattern that groups changes within a scope of work to track and write them as a single unit. ORMs typically provide most of this mechanism through the persistence context and transaction integration.

You can think of it as:

- The persistence context tracks entities and their modifications.
- The transaction decides whether to commit or roll back changes in the database.
- Unit of Work expresses the scope of work the application wants to complete as a single unit.

In many JPA applications, an application service opens a transaction, repositories use the `EntityManager` participating in the corresponding persistence context, and when the use case finishes, the transaction commits or rolls back.

### 1.4. Three distinct concepts

| Concept | Primary Responsibility | Question It Answers |
|---|---|---|
| Persistence context | Manages entity instances and modifications | Which objects is the ORM currently tracking? |
| Database transaction | Ensures a group of data operations commit/roll back together | Which SQL changes are confirmed together? |
| Unit of Work | Groups changes for a scope of work | Which changes must this use case complete as one unit? |

In common configurations, the persistence context is transaction-scoped, so the two scopes often align in practice. Still, they remain distinct concepts; JPA also supports extended persistence contexts that outlive a single transaction.

## 2. Entity Lifecycle in JPA

JPA defines four main entity states: new/transient, managed, detached, and removed.

### 2.1. New or transient

An entity freshly created with the `new` operator and not yet managed by a persistence context:

~~~java
Order order = new Order(orderId, buyerId);
~~~

At this point, the ORM does not track changes to the object and has no obligation to save it to the database. Calling setters or domain behaviors only modifies the in-memory object.

### 2.2. Managed

An entity becomes managed when registered with a persistence context, e.g., via `persist`, `find`, or a query returning entities:

~~~java
entityManager.persist(order);

Order loaded = entityManager.find(Order.class, orderId);
~~~

While an entity remains managed, the ORM tracks modifications. With dirty checking, the application generally does not need to call a separate update method after every field change.

### 2.3. Detached

An entity becomes detached when it is no longer managed by a persistence context, for example:

- `EntityManager` is closed.
- `entityManager.detach(entity)` is called.
- `entityManager.clear()` detaches all managed entities.
- The persistence context ends.

Modifying a detached entity affects only the in-memory object. The ORM does not automatically detect or persist those changes.

### 2.4. Removed

An entity is in the removed state when marked for deletion via `entityManager.remove(entity)`. The SQL `DELETE` statement is typically executed on flush, and the change is confirmed when the transaction commits.

### 2.5. Lifecycle diagram

~~~mermaid
stateDiagram-v2
    [*] --> New
    New --> Managed: persist
    Managed --> Removed: remove
    Managed --> Detached: detach / clear / close
    Detached --> Managed: merge (returns managed instance)
    Removed --> [*]: flush and commit
    Managed --> [*]: context ends
~~~

The diagram illustrates common state transitions. Exact SQL execution timing and rollback outcomes depend on the provider and transaction state.

## 3. Persistence Context and Identity Map

### 3.1. One identity, one managed instance per context

The persistence context maintains an identity map. If the same entity is fetched multiple times by the same type and primary key within one context, JPA guarantees those lookups return the same managed instance.

~~~java
Order first = entityManager.find(Order.class, orderId);
Order second = entityManager.find(Order.class, orderId);

assert first == second;
~~~

This is object identity within a persistence context. Another persistence context may load the same record into a different Java object.

This prevents a single context from managing two objects representing the same database row with conflicting states.

### 3.2. First-level cache

The persistence context also acts as a first-level cache:

- If an entity is already in the context, the ORM can return the managed object instead of re-querying the database.
- Unflushed changes are visible through that same managed instance.
- Another context does not automatically see uncommitted changes of the current context.

First-level cache is scoped to the persistence context, not a shared application-wide cache. It does not replace distributed caching or domain caching.

### 3.3. Do not equate object identity with business identity

Two Java objects can represent the same Entity across two different persistence contexts. Conversely, the same class can hold multiple Entities with different business identities.

Therefore:

- Do not rely on the `==` operator to compare Entities across application layers.
- Design `equals`/`hashCode` around business identity or rules matching the ID lifecycle.
- Avoid using mutable fields in `hashCode` if Entities are placed into a `HashSet` or used as `HashMap` keys.
- Do not assume an ORM proxy always has the same runtime class as the concrete entity class.

An identity map guarantees object identity within one context; it does not design equality for the domain model.

## 4. Dirty Checking: How Does the ORM Detect Changes?

### 4.1. Modifying a managed entity

When an entity is managed, the ORM can compare current state against a snapshot or use change-tracking mechanisms to determine which fields changed.

~~~java
Order order = entityManager.find(Order.class, orderId);
order.confirm();

// No need to call entityManager.update(order).
// The ORM detects changes upon flush.
~~~

This is dirty checking. On flush, the ORM generates the SQL needed to synchronize managed entity state with the database inside the current transaction.

### 4.2. Modifying a detached entity is not dirty checked

~~~java
Order order = loadOrderInPreviousTransaction();
order.changeDeliveryAddress(newAddress);
~~~

If the object is detached, the ORM does not track changes to it. Updating fields in memory does not mean the database is updated.

This is why transaction and persistence context boundaries must wrap the use case clearly.

### 4.3. No need to call save for every managed change

In JPA, if an entity is already managed, its changes are synchronized on flush. Some repository abstractions still expose a `save` method, yet calling `save` again on a managed entity is usually unnecessary for dirty checking to work.

Understand your framework's semantics:

- `persist` is for new entities.
- `merge` copies state from a detached or new entity into a managed instance per JPA semantics.
- `remove` marks a managed entity for deletion.
- Dirty checking tracks modifications on managed entities.

Spring Data JPA's `save` typically chooses `persist` or `merge` based on new-entity detection. Therefore, do not treat `save` as a direct SQL `UPDATE` statement or assume it always returns the exact input reference.

## 5. Flush Is Not Commit

This is one of the most important points when working with an ORM.

### 5.1. What does flush do?

Flush synchronizes changes managed by the persistence context down to the database using SQL `INSERT`, `UPDATE`, or `DELETE` statements. The SQL statements execute within the current transaction, yet the transaction has not necessarily committed.

~~~java
order.confirm();
entityManager.flush();

// SQL has been sent to the database inside the transaction.
// The transaction can still roll back afterward.
~~~

### 5.2. What does commit do?

Commit successfully finishes the transaction and confirms changes per database mechanics. At commit, the JPA provider normally flushes the persistence context beforehand if needed.

If a transaction rolls back after a flush, the database undoes the changes belonging to that transaction. However, in-memory objects do not automatically revert to their pre-modification state.

After a rollback, entity state and the persistence context may no longer be safe to continue using as before. End that unit of work and reload data in a fresh transaction/context rather than reusing objects from a failed transaction.

### 5.3. When does flush happen?

Flush can happen:

- When the application calls `entityManager.flush()`.
- Before transaction commit.
- Before a query in `AUTO` flush mode if the provider determines pending changes could affect query results.
- At synchronization points specified by the provider.

Do not assume SQL is emitted strictly at commit time. A query can trigger a flush earlier.

### 5.4. Constraint violations may appear at flush time

A `persist` call might only register a new entity in the persistence context. Unique constraint or foreign key errors may surface only when SQL runs during flush or commit.

To surface database errors earlier within a use case:

~~~java
entityManager.persist(order);
entityManager.flush();
~~~

Early flushing can help pinpoint error locations, though it does not replace domain validation. Nor does it commit the transaction.

### 5.5. Comparing milestones

| Milestone | Object in Persistence Context | Database |
|---|---|---|
| Construct new object | New/transient | No record yet |
| Call persist | Managed | SQL may not have run yet |
| Modify managed entity | ORM records modification | May not be synchronized yet |
| Flush | Still managed | SQL executed inside transaction |
| Commit | Transaction ends; context may end or continue per scope | Changes confirmed |
| Rollback | Do not continue relying on in-memory entity state | Transaction changes undone |

## 6. Persistence Context Scope in Applications

### 6.1. Transaction-scoped persistence context

This is the most common mode: the persistence context is bound to the transaction. When the transaction ends, entities in the context typically become detached unless another context manages them.

In Spring with JPA, the transaction manager typically binds an `EntityManager` to the thread executing the transaction. Repositories participating in the same transaction share that persistence context.

~~~mermaid
sequenceDiagram
    participant C as Controller
    participant A as Application Service
    participant R1 as Order Repository
    participant R2 as Payment Repository
    participant DB as Database
    C->>A: confirmOrder()
    Note over A,DB: Open transaction and persistence context
    A->>R1: findById()
    R1->>DB: SELECT Order
    DB-->>R1: Order row
    R1-->>A: Managed Order
    A->>R2: recordPayment()
    R2-->>A: Managed Payment
    Note over A,DB: Dirty checking, flush SQL, and commit
    DB-->>A: Commit succeeds
    A-->>C: Use case result
~~~

Repositories participating in the same transaction should not open an independent transaction per call if the use case requires shared atomicity.

### 6.2. Extended persistence context

JPA supports extended persistence contexts, usually tied to a stateful component in an appropriate environment and capable of spanning multiple transactions.

It can be useful for multi-step conversational workflows, yet carries risks:

- Managed entities live long and retain substantial state in memory.
- Data may become stale relative to other transactions.
- Harder to control changes and concurrency.
- Long-lived contexts are unsuitable for holding arbitrary web requests or user sessions.

Do not use extended contexts just to avoid detached entities. For ordinary web applications, short transactions paired with DTOs or commands between requests are easier to control.

### 6.3. Open Session in View (OSIV)

Some web applications keep the persistence context open across the entire HTTP request lifecycle so views can access lazy relationships after the application service finishes.

OSIV can reduce out-of-transaction lazy loading errors in some cases, yet introduces risks:

- Database queries can fire while serializing responses or rendering views.
- Controllers inadvertently trigger N+1 queries.
- Business transaction boundaries become obscured.
- Persistence contexts stay open longer than necessary.
- Performance depends on how views traverse the object graph.

If using OSIV, proactively bound loaded data and monitor queries. A clearer option for many use cases is fetching needed projections or DTOs inside the transaction and returning those outward.

### 6.4. `EntityManager` must not be shared across threads

`EntityManager` and Hibernate `Session` are not designed for concurrent access by multiple threads. Never store an `EntityManager`/`Session` in static fields, arbitrary singletons, or share them across requests.

Each thread of work needs a persistence context tied to its own transaction and thread. For asynchronous processing, open a fresh transaction and context on the worker side.

## 7. Placing Transaction Boundaries at Application Use Cases

### 7.1. A transaction wraps one business action

The application service is usually the proper place to define transaction boundaries because it coordinates the entire use case.

~~~java
@Service
public class ConfirmOrderService {
    private final OrderRepository orders;

    public ConfirmOrderService(OrderRepository orders) {
        this.orders = orders;
    }

    @Transactional
    public void confirm(OrderId orderId) {
        Order order = orders.findById(orderId)
            .orElseThrow(() -> new OrderNotFound(orderId));

        order.confirm();
    }
}
~~~

When the method executes inside a transaction, the repository loads `Order` as a managed entity. Domain behavior mutates state; dirty checking synchronizes changes at flush. If no error occurs, the transaction manager commits upon method completion according to transaction rules.

The example omits authorization checks, inventory reservation, and error handling to focus on the transaction boundary.

### 7.2. Repositories should not commit individual operations on their own

A repository is responsible for loading and saving aggregates. It generally should not open/commit a separate transaction per operation when called inside a use case requiring atomic multi-step updates.

If each repository commits independently, a use case can hit this state:

1. `Order` updates and commits successfully.
2. `Payment` recording fails.
3. The system leaves business state half-completed.

Transaction boundaries at the application service group database operations belonging to the same unit of work.

### 7.3. Spring transaction propagation

Spring supports several propagation modes. Common modes include:

| Propagation | General Behavior | Use Case |
|---|---|---|
| `REQUIRED` | Joins current transaction or creates a new one if none exists | Appropriate default for many use cases |
| `REQUIRES_NEW` | Suspends current transaction and creates an independent transaction | Intentionally recording an independent unit of work |
| `MANDATORY` | Requires an active transaction | Guards services that must only be called within a transaction |
| `SUPPORTS` | Joins if active, otherwise executes non-transactionally | Read operations where transactions are optional |
| `NOT_SUPPORTED` | Suspends current transaction | Work intentionally executed outside a transaction |
| `NEVER` | Rejects if a transaction is active | Ensures an operation never runs inside a transaction |

Do not use `REQUIRES_NEW` merely to bypass transaction errors. It can commit partial changes even when the outer transaction rolls back, altering the use case's atomic semantics.

### 7.4. Watch out for `@Transactional` proxies

In Spring's standard proxy-based configuration, calling a transactional method from another method within the same instance (self-invocation) may bypass the proxy, so the annotation does not take effect as expected.

Place transaction boundaries on public application service methods invoked through the Spring bean proxy, or use programmatic transaction mechanisms suited to your architecture. Never assume every internal call automatically starts a transaction.

### 7.5. Rollback rules

With Spring's default configuration, transactions typically roll back when a `RuntimeException` or `Error` escapes the method; checked exceptions do not automatically trigger rollback by default. If a use case must roll back on checked exceptions, configure appropriate rollback rules such as `rollbackFor`.

### 7.6. `readOnly` does not mean writes are impossible

`@Transactional(readOnly = true)` expresses read-only intent and may allow framework/provider optimizations. It is not an independent guarantee that the database will strictly reject write statements. Use it properly and rely on database permissions or transaction configuration if hard enforcement is required.

## 8. Aggregate Boundaries and Transactions in DDD

### 8.1. An aggregate is an invariant boundary

An aggregate defines a group of objects that must maintain consistent invariants. The Aggregate Root is the entry point for mutating internal state.

For example:

- `Order` owns `OrderLine` and ensures totals, quantities, and order status remain consistent.
- `InventoryItem` or `Stock` aggregate protects reservation rules and available stock counts.
- `Payment` aggregate manages payment transaction state.

A database transaction is typically the tool that enforces consistent changes for an aggregate within a use case.

### 8.2. One transaction can update multiple aggregates, with good reason

There is no technical law stating a transaction may touch only one aggregate. A database transaction can modify multiple aggregates if the business requires atomicity and all reside within an appropriate shared storage boundary.

However, if multiple aggregates must constantly be loaded and updated together to protect one invariant, revisit aggregate boundaries. They may be split wrongly, or the rule may belong to a different aggregate root.

DDD typically recommends designing consistent invariants inside aggregates and coordinating across aggregates via domain events or eventual consistency processes when appropriate. That is a design guideline to reduce coupling, not a limitation of SQL transactions.

### 8.3. Do not stretch transactions across bounded contexts for convenience

Ordering, Inventory, and Payment may be separate Bounded Contexts. If they have independent databases or services, a local ACID transaction cannot automatically span them all.

An order confirmation workflow might:

1. Ordering creates a reservation request.
2. Inventory processes the reservation in its own transaction.
3. Payment processes payment in a separate transaction.
4. Ordering updates the result and confirms the order.

If a step fails, the workflow needs retries, compensating actions, or a Saga per policy. Do not hold a database transaction open while waiting on a remote service.

## 9. Detached Entities and Merge

### 9.1. Why do entities become detached?

A service may load an entity inside a transaction and return the object outward. Once the transaction-scoped persistence context ends, the object usually becomes detached.

~~~java
Order order = loadOrderInPreviousTransaction();
// Transaction ends here.
order.changeDeliveryAddress(newAddress);
// Change lives only in the detached object.
~~~

If another repository method is called later in a new transaction, do not assume the old object automatically reattaches to the new context.

### 9.2. `merge` does not reattach the input reference itself

In JPA, `merge(detachedEntity)` copies the input object's state into a corresponding managed instance and returns that managed instance.

~~~java
Order managed = entityManager.merge(detachedOrder);

// managed is the instance tracked by the persistence context.
// detachedOrder remains the original detached object.
~~~

This is a common pitfall: use the object returned from `merge` if you genuinely need to keep working with the managed instance.

### 9.3. Risks of merging an entire graph

If an old detached object arrives from a client or has been held long in a session, its state may be stale. `merge` can copy stale fields over the managed entity and overwrite newer changes depending on mapping and supplied state.

Risks include:

- Fields omitted from the request get overwritten with null or defaults.
- Stale collections overwrite current relationships.
- Aggregate state gets mutated outside business behaviors.
- Optimistic locking detects conflicts late.
- Callers do not know which fields were actually updated.

### 9.4. A usually clearer approach: load and apply a command

Instead of receiving a detached Entity and merging the whole graph, the application service can:

1. Receive a command expressing the intent to change.
2. Load the aggregate inside the current transaction.
3. Invoke domain behavior to validate invariants.
4. Let dirty checking save changes.

~~~java
@Transactional
public void changeDeliveryAddress(
        OrderId orderId,
        ShippingAddress newAddress) {
    Order order = orders.findById(orderId)
        .orElseThrow(() -> new OrderNotFound(orderId));

    order.changeDeliveryAddress(newAddress);
}
~~~

This keeps rules inside the aggregate and mutates only the fields permitted by domain behavior.

## 10. Lazy Loading, N+1, and the DTO Boundary

### 10.1. Lazy associations require a persistence context

The ORM can defer loading relationships until accessed:

~~~java
Order order = orders.findById(orderId).orElseThrow();
List<OrderLine> lines = order.lines();
~~~

If `lines` is mapped lazily and not yet loaded, the ORM needs a persistence context to run the query. Accessing it after the context closes can cause `LazyInitializationException` in Hibernate or the equivalent provider error.

### 10.2. N+1 queries

A query loading a list of 100 Orders followed by reading customer or lines per order can generate 1 + N queries.

To address this:

- Use fetch joins when the use case needs related data.
- Use `EntityGraph` to declare fetch plans.
- Use projections/DTOs for screens needing only a specific set of fields.
- Use batch fetching when appropriate.
- Inspect real SQL using logs, profilers, or tests.

Do not change every relationship to EAGER to cure N+1. EAGER can over-fetch data and trigger unnecessary queries in other use cases.

### 10.3. Convert to DTOs before leaving the transaction

Controllers or serializers should not accidentally decide database queries by traversing an entity graph. For responses needing well-defined data, query and build DTOs inside the transaction:

~~~java
@Transactional(readOnly = true)
public OrderDetailsView getOrderDetails(OrderId id) {
    Order order = orders.findDetailsById(id)
        .orElseThrow(() -> new OrderNotFound(id));

    return new OrderDetailsView(
        order.id(),
        order.status(),
        order.lines().stream()
            .map(line -> new OrderLineView(
                line.productId(),
                line.quantity(),
                line.unitPrice()
            ))
            .toList()
    );
}
~~~

DTOs hold data already prepared for the use case. Once created, they no longer depend on lazy proxies or the persistence context.

## 11. Concurrency and Data Locking

Transaction boundaries define the scope of changes, yet do not automatically prevent conflicts when multiple users update the same entity.

### 11.1. Optimistic locking with `@Version`

Optimistic locking fits when conflicts are infrequent. The entity carries a version:

~~~java
@Entity
public class OrderEntity {
    @Id
    private UUID id;

    @Version
    private long version;

    // Other persistence fields.
}
~~~

When updating, the ORM uses the version to detect whether another transaction already modified the row. If the version no longer matches, the transaction may fail with an optimistic locking exception.

The application layer must decide whether to return a conflict, reload and re-evaluate, or retry the entire use case when safe. Do not blindly retry the SQL `UPDATE` while bypassing business rules.

### 11.2. Pessimistic locking

Pessimistic locking locks rows or resources via database mechanisms, such as JPA `LockModeType.PESSIMISTIC_WRITE`. It can help when contention is high and operations must be serialized.

Trade-offs:

- Transactions may have to wait on locks.
- Holding locks long lowers throughput.
- Deadlock risk arises if lock ordering is inconsistent.
- Timeouts and policies for lock acquisition failures are needed.

Use it only with evidence of strong serialization requirements or high contention.

### 11.3. Database constraints remain necessary

Validation in the domain model protects rules at the application level, yet database constraints provide an essential safety net against race conditions and alternative write paths:

- `UNIQUE` for values that must be unique.
- `NOT NULL` for required data.
- `FOREIGN KEY` for referential relationships.
- `CHECK` for database-enforceable data conditions.

Do not rely on a pre-insert check alone to guarantee uniqueness. Two concurrent transactions can both observe the value does not yet exist. A unique constraint is the final mechanism protecting that condition in the database.

## 12. Domain Events and Transactions

### 12.1. Do not publish events before commit

Suppose `Order` is confirmed inside a transaction and the application sends `OrderConfirmed` to a message broker immediately. If the database transaction subsequently rolls back, consumers receive an event for a change that never committed.

That causes inconsistency between the database and the message broker.

### 12.2. Publishing after commit has limitations

You can register handlers to run after transaction commit. This avoids sending events for rolled-back transactions, yet if the process crashes after commit and before publishing, the event can be lost.

### 12.3. Transactional Outbox

Transactional Outbox persists business changes and event records in the same database transaction:

1. The aggregate changes state.
2. The application layer saves the aggregate.
3. In the same transaction, write an outbox record.
4. After commit, a publisher reads the outbox and dispatches messages.
5. The publisher marks records as sent or applies an appropriate retry mechanism.

~~~mermaid
sequenceDiagram
    participant A as Application Service
    participant DB as Database
    participant P as Outbox Publisher
    participant B as Message Broker
    A->>DB: UPDATE Order
    A->>DB: INSERT OutboxEvent
    Note over DB: Same transaction
    DB-->>A: Commit
    P->>DB: Read unsent events
    P->>B: Publish event
    B-->>P: Acknowledge
    P->>DB: Mark as sent
~~~

The publisher may send duplicates if it fails after the broker receives the message and before the outbox is marked sent. Consumers must be idempotent or use event IDs for deduplication.

Outbox prevents losing event intent between database commit and publication more reliably, though it does not magically produce system-wide exactly-once delivery.

## 13. Common Mistakes

**Equating persistence context with transaction.** They are related yet have distinct responsibilities. Define both entity-tracking scope and commit/rollback scope.

**Holding a persistence context open too long.** Long-lived contexts make entities stale, retain many objects, and complicate concurrency. Prefer short use-case-scoped contexts.

**Opening transactions on individual repository methods.** Operations within the same use case can commit separately and lose shared atomicity. Place transaction boundaries on application services when appropriate.

**Assuming `persist` means SQL has executed.** `persist` usually moves an entity into managed state; SQL may run only at flush or commit.

**Assuming flush means commit.** Flush only synchronizes SQL within the transaction. The transaction can still roll back.

**Mutating a detached entity and expecting the ORM to save it.** The ORM does not track detached objects. Reload the aggregate inside a new transaction and apply a command.

**Blindly merging client-supplied objects.** `merge` can copy an entire graph and overwrite newer data. Prefer loading the aggregate and invoking domain behavior.

**Using OSIV to mask all lazy loading errors.** It pushes queries outside business transactions and causes N+1. Define explicit fetch plans or DTOs.

**Switching every relationship to EAGER.** That can over-fetch data and produce unpredictable performance. Choose fetching per use case.

**Holding transactions open across HTTP or message broker calls.** Network waits keep locks and connections held too long. Separate remote communication outside transactions or into asynchronous workflows.

**Assuming a transaction solves all conflicts.** Choose appropriate isolation, optimistic/pessimistic locking, and constraints per scenario.

**Publishing events before commit.** Consumers can see rolled-back changes. Use post-commit publishing or Outbox based on reliability needs.

## 14. Process for Designing Persistence Boundaries

1. Identify the use case and data changes that must succeed or fail together.
2. Identify the aggregate root and invariants to protect.
3. Choose the appropriate application service as the transaction boundary.
4. Ensure repositories join the active transaction rather than committing independently.
5. Determine which entities must remain managed during the use case.
6. Choose fetch plans to avoid out-of-context lazy loading and N+1.
7. Distinguish flush from commit; flush early only with good reason.
8. Determine how detached entities, DTOs, and `merge` are handled.
9. Choose optimistic/pessimistic locking and database constraints as needed.
10. When emitting events, decide how to keep the database and broker consistent.
11. Keep transactions short; avoid remote calls while holding locks or connections.
12. Test boundaries with database integration tests, flush, and reload.

~~~mermaid
flowchart TD
    A["Use case starts"] --> B["Application Service opens transaction"]
    B --> C["Repository loads aggregate into persistence context"]
    C --> D["Aggregate executes behavior and protects invariants"]
    D --> E["ORM dirty checking"]
    E --> F["Flush SQL"]
    F --> G{"Error or conflict?"}
    G -->|Yes| H["Rollback and handle error"]
    G -->|No| I["Commit transaction"]
    I --> J["Return DTO/result"]
    I --> K["Publish Outbox events if any"]
~~~

## 15. Testing Persistence Contexts and Transactions

Domain model unit tests verify invariants and behavior. Integration tests must verify the ORM accurately synchronizes data with the database.

### 15.1. Testing dirty checking

A test should:

1. Create and save an `Order`.
2. Flush to send SQL.
3. Clear the persistence context to evict managed objects from memory.
4. Reload the `Order` from the database.
5. Verify the persisted state.

~~~java
entityManager.persist(order);
entityManager.flush();
entityManager.clear();

Order reloaded = entityManager.find(Order.class, order.id());
assertEquals(OrderStatus.SUBMITTED, reloaded.status());
~~~

Without clearing and reloading, the test might merely read the same managed object from the first-level cache without proving data was persisted accurately.

### 15.2. Testing rollback

Create a use case updating multiple records in a transaction, intentionally trigger an error after one update, and verify the database does not retain the rolled-back partial changes.

Note that test frameworks may auto-rollback test transactions at the end. Inspect state using a fresh transaction or persistence context when verifying post-rollback outcomes.

### 15.3. Testing optimistic locking

Open two separate transactions loading the same entity at version N. The first updates and commits. The second updates the stale copy and must receive a conflict upon flush or commit.

Tests should verify the application layer translates the conflict into an appropriate outcome, such as asking to reload or signaling the user to retry.

### 15.4. Checking query count and lazy loading

For use cases returning a list of Orders, measure query count and verify required data is loaded inside the transaction. Avoid relying solely on tests passing while OSIV is enabled.

## 16. Checklist Before Finalizing Transaction Boundaries

**Persistence context**

- Which entities are managed during the use case?
- Is the context short-lived and predictable?
- Are any entities used after becoming detached?
- Are `EntityManager` or `Session` instances ever shared across threads?
- Are lazy relationships accessed after the context ends?

**Transaction**

- Which use cases must commit/roll back together?
- Are transaction boundaries placed on the right application services?
- Do repositories inadvertently commit independently?
- Are transactions held open during remote service calls?
- Are propagation, isolation, and rollback rules understood?

**ORM**

- Are `persist`, `merge`, `remove`, `flush`, and `commit` clearly distinguished?
- Are stale graphs or client-supplied objects being merged?
- Are there N+1 queries or excessive EAGER fetching?
- Do tests flush, clear, and reload to verify the database?

**DDD and consistency**

- Do aggregate roots protect invariants?
- Are cross-aggregate updates justified?
- Does each Bounded Context own its own data?
- Are optimistic/pessimistic locking or database constraints needed?
- Are events published after commit or via an Outbox?

The persistence context lets the ORM track objects; the transaction lets the database confirm a set of changes; the application service defines the use case completed as a unit. Distinguishing these three scopes helps teams preserve aggregate invariants, prevent unintended updates, and build persistence flows that are easy to test and operate.

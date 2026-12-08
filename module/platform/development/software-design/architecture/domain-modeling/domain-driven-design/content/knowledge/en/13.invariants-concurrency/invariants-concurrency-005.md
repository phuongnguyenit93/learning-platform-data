# Pessimistic Locking: Conditions for Use and Costs

In Domain-Driven Design (DDD), an Aggregate protects business invariants that must hold when an action completes. However, checking invariants in memory is not enough when multiple transactions can read and modify the same data concurrently. Two concurrent requests may both observe valid state, pass checks together, and write results that leave the final state violating the rule.

**Pessimistic locking** is a concurrency control approach in which a transaction acquires a lock on data before reading or modifying it. Competing transactions must wait, fail, or skip the resource depending on the selected mechanism. This approach is useful when conflicts occur frequently, resources are scarce, and invariants must be decided immediately at a single point of record.

Pessimistic locking also carries costs: transactions hold locks for a period of time, other requests can be blocked, throughput drops under high contention, and the system can encounter deadlocks or timeouts. Therefore, the decision to use locking should be based on contention levels, transaction duration, conflict consequences, and whether alternatives such as optimistic locking, conditional updates, or reservations are viable.

## 1. What is Pessimistic Locking?

Pessimistic locking assumes conflicts are likely and should be prevented before a transaction modifies data. A transaction requests a lock on one or more data rows; once the lock is granted, the transaction reads the necessary state, validates conditions, updates, and commits. Another transaction requesting a conflicting lock must wait until the lock is released or receive a timeout/deadlock error.

In relational databases, a common pattern is reading rows with `SELECT ... FOR UPDATE`. This statement instructs the database to lock the selected rows according to the DBMS's semantics. Once the transaction commits or rolls back, the transaction locks are released.

For example, a warehouse has 5 units available. Two orders simultaneously request to reserve 4 units each. If both transactions simply read the quantity without locking or an atomic update mechanism, both can see 5 and both confirm. With pessimistic locking on the inventory row, the first transaction acquires the lock and proceeds; the second transaction must wait. After the first transaction commits, the second transaction reads the fresh state and sees only 1 unit available.

### 1.1. Locking is a coordination mechanism between transactions

Pessimistic locking does not replace invariants in the domain model. The Aggregate must still enforce business conditions, such as requiring a positive requested quantity and ensuring reserved quantity does not exceed available stock. Database locks add a mechanism so competing transactions do not make decisions based on stale state.

You can distinguish:

- **Domain rule:** what is permitted to happen according to the business.
- **Aggregate behavior:** where rules are checked and enforced in the domain model.
- **Transaction:** the scope of data changes committed or rolled back together.
- **Lock:** the mechanism coordinating concurrent access while a transaction is active.

A sound design usually requires both domain rules and an appropriate storage mechanism. Adding `FOR UPDATE` without checking business conditions can still allow an invalid action; checking only in Java without controlling concurrent writes can still produce a race condition.

## 2. How Pessimistic Locking Handles Contention

Consider the inventory invariant:

\[
available = onHand - reserved
\]

subject to:

\[
onHand \geq 0,\quad reserved \geq 0,\quad reserved \leq onHand
\]

Suppose `onHand = 5`, `reserved = 0`. Two transactions A and B both want to reserve 4 units.

```mermaid
sequenceDiagram
    participant A as Transaction A
    participant DB as Database
    participant B as Transaction B
    A->>DB: SELECT stock FOR UPDATE
    DB-->>A: onHand=5, reserved=0 (lock granted)
    B->>DB: SELECT stock FOR UPDATE
    Note over B,DB: B waits for A's lock
    A->>DB: UPDATE reserved=4
    A->>DB: COMMIT
    DB-->>B: Lock granted after A commits
    DB-->>B: Read latest state: reserved=4
    B->>B: available=1; requested=4 is rejected
    B->>DB: ROLLBACK
```

Crucially, transaction B must evaluate the state after acquiring the lock. It must never read before locking and then use the stale value after waiting. The proper order is: acquire the lock, read protected data, check invariants, update, and finish the transaction.

## 3. Common Types of Locks

Exact names and detailed semantics depend on the database, driver, and ORM. Some common concepts:

| Lock type | General purpose | Notes |
|---|---|---|
| Shared/read lock | Allows multiple transactions to read under locking while restricting conflicting writes | Interaction with other lock types depends on the DBMS |
| Exclusive/write lock | Protects data being written | Other transactions wanting to write typically must wait |
| Row-level lock | Locks selected rows | Narrows blocking scope compared to table locks when queries are selective |
| Table-level lock | Locks at table scope | Can block many unrelated operations |
| Predicate/range/gap lock | Protects a predicate or key range | May relate to isolation levels and how the database executes queries |
| Advisory lock | Locks an application-defined logical key | Typically database-specific; the application must agree on usage conventions |

In business applications, `SELECT ... FOR UPDATE` is commonly used to acquire write locks on specific rows. Do not assume every database locks identically. Some systems use MVCC, others use different range locks; isolation levels, indexes, and query plans can alter which data is locked.

## 4. When Should Pessimistic Locking Be Used?

Pessimistic locking is suitable when there is sufficient reason to prioritize serializing competing operations on the same resource.

### 4.1. High conflict rates

If multiple users or processes frequently update the same row or resource, optimistic locking can trigger many failures and retries. Pessimistic locking can serialize upfront, avoiding situations where many transactions compute work only to detect a conflict later.

Examples:

- Multiple orders simultaneously reserving the last units of a SKU at the same warehouse.
- Multiple staff members processing the same dossier awaiting approval.
- Multiple commands updating an account's limit or balance.
- Multiple workers claiming a job that must be processed by only one worker at a time.

Conflict rates should be measured from production metrics such as optimistic conflict counts, lock waits, deadlocks, timeouts, and concurrent requests targeting the same key.

### 4.2. Scarce resources and high cost of inconsistency

When a resource has finite capacity, two transactions confirming simultaneously can cause overselling, overallocation, or duplicate usage. If the business consequences are severe and an immediate decision is required, locking the authoritative resource is a strong option.

Examples: reserving the last seat on a flight, booking the last room, reserving inventory, or allocating a remaining quota. You must identify the exact row or logical key representing the resource to protect.

### 4.3. Short transactions with clear lock scope

Pessimistic locking works better when transactions:

- Execute quickly and finish in a short time.
- Lock only a small number of rows with proper indexes.
- Do not wait for user input.
- Do not call slow APIs or network services while holding locks.
- Acquire locks in a consistent order when locking multiple rows.

A short transaction reduces how long other transactions wait and lowers deadlock probability.

### 4.4. Need to serialize a business decision

Sometimes what matters is not only detecting conflicts, but ensuring decisions are made sequentially against the latest state. Pessimistic locking makes the serialization point explicit: whichever transaction acquires the lock first proceeds first within the bounds of what the database provides. However, do not assume wait queues are strictly fair or reflect business priority; if priority order matters, model it explicitly.

## 5. When Should Pessimistic Locking NOT Be Used?

Pessimistic locking is generally unsuitable when:

- Conflicts are rare and optimistic locking achieves high success rates.
- Transactions are long-running or require user confirmation minutes later.
- The system is read-heavy with few updates.
- An operation must call external services or wait for messages while the transaction is open.
- A hot row is locked by hundreds or thousands of concurrent requests, forming a long queue.
- Real business rules permit asynchronous handling via reservations, events, or compensation.
- The data needing locks cannot be clearly scoped, or not all write paths follow the same protocol.

Never hold database locks while a customer fills out a form, awaits payment confirmation, calls a shipping carrier, or waits for an external system response. Instead, create a time-bounded reservation or pending state, commit quickly, and continue the workflow in subsequent steps.

## 6. SQL Example: Reserving Stock with SELECT FOR UPDATE

Suppose table `stock_item` has one row per SKU and location pair:

```sql
CREATE TABLE stock_item (
    sku             VARCHAR(64) NOT NULL,
    location_id     VARCHAR(64) NOT NULL,
    on_hand         INTEGER NOT NULL CHECK (on_hand >= 0),
    reserved        INTEGER NOT NULL CHECK (reserved >= 0),
    PRIMARY KEY (sku, location_id),
    CHECK (reserved <= on_hand)
);
```

The reservation transaction can be implemented in the following sequence. `FOR UPDATE` syntax is common in PostgreSQL and many other relational databases, though locking details and syntax can vary across systems.

```sql
BEGIN;

SELECT on_hand, reserved
FROM stock_item
WHERE sku = :sku
  AND location_id = :location_id
FOR UPDATE;

-- Application checks quantity > 0 and
-- quantity <= on_hand - reserved on the locked row.

UPDATE stock_item
SET reserved = reserved + :quantity
WHERE sku = :sku
  AND location_id = :location_id;

INSERT INTO stock_reservation (
    reservation_id, sku, location_id, quantity, status
)
VALUES (
    :reservation_id, :sku, :location_id, :quantity, 'ACTIVE'
);

COMMIT;
```

In a real implementation, the application executes `UPDATE` and `INSERT` only if the quantity check succeeds. If stock is insufficient, the transaction rolls back or finishes without writing changes. `stock_item` and `stock_reservation` must be updated within the same database transaction if the invariant depends on both. If they reside on independent resources, design another consistency mechanism.

### 6.1. Why lock before reading?

If you read `on_hand` and `reserved` with a normal query and acquire the lock afterward, another transaction can alter the data between the two steps. The application would then be validating against a stale snapshot.

The safe order for this pattern is:

1. Begin transaction.
2. Acquire lock on the inventory row representing the resource.
3. Read state after the lock is granted.
4. Check invariants.
5. Update stock and insert reservation.
6. Commit quickly to release the lock.

### 6.2. What if the inventory row does not exist yet?

`SELECT ... FOR UPDATE` cannot normally lock a row that does not yet exist. Two transactions can both find no row and both try to insert a new one. Protect this case with an appropriate mechanism, such as:

- A unique constraint on `(sku, location_id)` to prevent duplicate records.
- `INSERT ... ON CONFLICT` or an appropriate database upsert mechanism.
- Locking an existing parent row or logical key.
- An advisory lock on the SKU/location key if the database supports it and all writers obey the same convention.
- Appropriate isolation levels and range/gap locking if the database provides those semantics.

Never assume that a `SELECT FOR UPDATE` returning zero rows has locked the "empty space" where a row will be inserted. Predicate and gap behavior depends on the DBMS, indexes, and isolation level.

## 7. Spring Data JPA Example

In a Java application using Spring Data JPA, a repository can request a write lock when querying an Aggregate:

```java
public interface StockItemRepository
        extends JpaRepository<StockItemEntity, StockItemId> {

    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("""
        select s
        from StockItemEntity s
        where s.id.sku = :sku
          and s.id.locationId = :locationId
        """)
    Optional<StockItemEntity> findForUpdate(
            String sku,
            String locationId
    );
}
```

The application service opens a transaction and keeps it active throughout reading, checking, and saving:

```java
@Service
public class ReserveStockHandler {
    private final StockItemRepository repository;

    public ReserveStockHandler(StockItemRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void handle(ReserveStockCommand command) {
        StockItemEntity stock = repository.findForUpdate(
                command.sku(), command.locationId())
            .orElseThrow(StockItemNotFoundException::new);

        if (command.quantity() <= 0) {
            throw new InvalidQuantityException();
        }

        int available = stock.getOnHand() - stock.getReserved();
        if (command.quantity() > available) {
            throw new InsufficientStockException();
        }

        stock.setReserved(stock.getReserved() + command.quantity());
        repository.save(stock);
    }
}
```

This example illustrates acquiring a lock and holding a transaction; a complete DDD application should map the data to a domain Aggregate, invoke the `reserve` behavior, and save through the repository instead of letting the application service mutate persistence entity fields directly. Placing `@Transactional` at the right boundary is also essential: the transaction must be active when the locking query executes and remain open until changes commit.

### 7.1. Locking in JPA does not lock every operation

`PESSIMISTIC_WRITE` asks the JPA provider to acquire an appropriate database write lock. Exact behavior depends on the dialect, provider, and database. Another query that does not request a lock may still read data via MVCC in some DBMSs, whereas conflicting writes usually must wait or fail. Verify behavior against the real database rather than relying solely on unit tests with mocks.

### 7.2. Lock timeouts

JPA can pass hints such as `jakarta.persistence.lock.timeout`, though interpretation and support vary by provider and database. Explicitly define how long the application is willing to wait, which error it receives on timeout, and whether to retry or return a temporary failure to the caller.

Do not set overly long timeouts just to suppress visible errors. Long waits can exhaust connection pools and build up upstream request queues.

## 8. Lock Scope and Query Impact

Pessimistic locking can block more than intended if a query fails to target the right rows or forces the database to scan a wide range.

### 8.1. Lock the right resource

If an invariant is defined per SKU at a warehouse, lock the row representing that `(SKU, location)` pair. Do not lock the entire inventory table just because a query is convenient to write.

Proper indexes on filter columns help the database locate the exact row efficiently. Broad locks, multi-row scans, or missing indexes increase query duration and contention scope. Inspect execution plans and lock monitoring on the real database engine.

### 8.2. Locking one row does not automatically protect all related data

If an invariant depends on multiple tables or multiple rows, locking an arbitrary row will not necessarily protect it. For example, locking one reservation does not stop another transaction from inserting a new reservation if the write protocol does not lock the same representative resource.

Every write path capable of affecting the invariant must follow the same protection mechanism or be constrained by the database. If a background job, operational script, or another consumer writes directly to the table without acquiring locks, the invariant can be broken.

### 8.3. Predicates and phantom rows

A query locking existing rows does not necessarily lock new rows that could be inserted to satisfy the predicate. For example, locking all active reservations of a customer does not guarantee another transaction cannot insert a new reservation. To protect rules over a set or range of values, you must understand your database's isolation levels, range/gap locks, predicate locking, or lock an appropriate representative parent row.

This is why you must design from invariants and actual queries, rather than simply appending `FOR UPDATE` to a SQL query and assuming the rule is safe.

## 9. Costs of Pessimistic Locking

Pessimistic locking trades concurrency for serialization on contended resources. Costs grow with lock duration, number of competing transactions, and lock scope.

### 9.1. Wait latency and reduced throughput

When a transaction holds a lock for a long time, other transactions must wait. One hot row can become a bottleneck even when the rest of the system has plenty of capacity. Throughput for that resource is bounded by the rate at which serialized transactions complete.

### 9.2. Deadlocks

Deadlocks happen when transactions hold locks that other transactions need, forming a wait cycle. Example:

1. Transaction A locks row X and waits for row Y.
2. Transaction B locks row Y and waits for row X.
3. Neither transaction can proceed.

Databases typically detect deadlocks and abort one transaction as the victim. The application must handle the error and may retry the entire transaction if the operation is idempotent and policy allows.

### 9.3. Lock timeouts and request timeouts

A transaction may wait for a lock longer than the request SLA allows. On timeout, the application must roll back and release resources. If an HTTP-level timeout fires before the database finishes, the caller may not know whether the transaction committed; use a request ID or outcome-lookup mechanism to avoid duplicate execution.

### 9.4. Connection and transaction overhead

Transactions holding locks also hold database connections and resources. If the application opens many transactions waiting on locks, the connection pool can be exhausted, slowing down unrelated requests as well.

### 9.5. Reduced horizontal scalability

Multiple application instances can still coordinate via locks in a shared database, yet all compete for the same database resources. Adding more instances does not make a hot row process faster; sometimes it increases competing transactions and wait overhead.

## 10. Deadlocks: Causes and Mitigation

Not every deadlock can be eliminated completely, but design can reduce probability and limit impact.

### 10.1. Acquire locks in a deterministic order

If a transaction must lock multiple rows, sort the keys in a deterministic order, such as ascending ID. All other transactions must use the same ordering. This reduces the chance of A locking X then Y while B locks Y then X.

### 10.2. Keep transactions short

- Perform only essential work while holding locks.
- Prepare input data before opening the transaction if safe.
- Never make HTTP calls, send emails, or wait for messages inside a transaction.
- Never wait for user confirmation.
- Commit or roll back immediately once the decision is made.

### 10.3. Lock the exact rows needed with proper indexes

Queries should filter by identifying keys and appropriate indexes. Avoid locking a large list when only one resource needs updating. Check execution plans and lock waits to see what queries are actually locking.

### 10.4. Bounded retries

When the database picks a transaction as a deadlock victim, the application can retry the entire transaction with a bounded attempt count and short backoff. Retry only if:

- The previous transaction rolled back completely or its outcome is known.
- The command can be re-executed safely or carries an idempotency key.
- State is reloaded and invariants are re-evaluated.
- External side effects that occurred outside the transaction are not repeated.

Do not retry indefinitely and do not retry business errors such as out-of-stock. Excessive retries can worsen congestion.

## 11. NOWAIT and SKIP LOCKED

Some databases offer variants to adjust behavior when a row is already locked. Exact syntax and semantics are not fully portable.

### 11.1. NOWAIT

`NOWAIT` instructs the query to fail immediately if the lock cannot be acquired, instead of waiting. This suits cases where the application prefers to return "resource is currently busy" or retry at another time.

Example syntax in PostgreSQL:

```sql
SELECT *
FROM stock_item
WHERE sku = :sku AND location_id = :location_id
FOR UPDATE NOWAIT;
```

The application must distinguish failure to acquire a lock from insufficient stock. Those two situations have different meanings.

### 11.2. SKIP LOCKED

`SKIP LOCKED` skips rows currently locked by other transactions. It is useful for job queues: multiple workers can pick up different jobs without waiting on the same job.

Example:

```sql
SELECT id
FROM job_queue
WHERE status = 'READY'
ORDER BY created_at
LIMIT 10
FOR UPDATE SKIP LOCKED;
```

Do not mechanically apply `SKIP LOCKED` to inventory or balance queries where the caller needs the complete authoritative state. Skipping a locked row could cause the application to conclude a resource does not exist when it is actually being processed by another transaction. Use it only when business semantics allow skipping busy records.

## 12. Comparing Pessimistic Locking and Optimistic Locking

The two approaches resolve contention in different ways.

| Criterion | Pessimistic Locking | Optimistic Locking |
|---|---|---|
| Assumption | Conflicts are likely to happen | Conflicts are relatively rare |
| Detection timing | Acquires lock before processing | Detects at write/commit if version changed |
| Contention behavior | Transactions wait, fail, or skip | Conflicting transaction fails and must reload/retry |
| Primary cost | Lock wait, deadlocks, holding connections/transactions | Retries, recomputation, and conflict handling |
| Best suited for | Scarce resources, hot rows, short transactions | Read-heavy workloads, low write contention, simple transactions |
| Risk | Cascading blocking and reduced throughput | Retry storms or forcing users to resolve conflicts |

There is no single best choice for every system. Measure conflict rates and wait times on realistic workloads. Some use cases fit optimistic locking; others fit pessimistic locking; still others can use conditional atomic updates.

## 13. Conditional Atomic Updates as an Alternative

If an invariant can be expressed as a conditional `UPDATE` statement, the database can perform the check and update atomically without the application reading and explicitly locking separately.

Example:

```sql
UPDATE stock_item
SET reserved = reserved + :quantity
WHERE sku = :sku
  AND location_id = :location_id
  AND :quantity > 0
  AND on_hand - reserved >= :quantity;
```

The application checks the affected row count:

- `1` row: reservation request accepted.
- `0` rows: resource not found or condition unsatisfied; distinguish the two cases if the business requires it.

This approach is concise and can shorten explicit lock hold times. The database still takes internal locks to perform the update; this is not a "lock-free" mechanism. The difference is that check and update are combined in one atomic operation, eliminating the application-level gap between reading and writing.

If an additional reservation record must be inserted in the same transaction, write it after the update succeeds and roll back if the insert fails. If the rule depends on multiple datasets or complex domain logic, a single conditional update operation may not be enough.

## 14. Pessimistic Locking in Aggregate Design

An Aggregate defines the logical boundary that protects invariants; pessimistic locking is one way to implement concurrency control for that boundary in the persistence layer.

One way to organize responsibilities:

1. The application service opens a transaction.
2. The repository loads the Aggregate using a locking method.
3. The Aggregate Root executes behavior and checks invariants.
4. The repository saves changes.
5. The transaction commits and the database releases the lock.

Repository interface example:

```java
public interface StockItemRepository {
    Optional<StockItem> getForUpdate(Sku sku, LocationId locationId);
    void save(StockItem stockItem);
}
```

The name `getForUpdate` makes it explicit that the use case needs an Aggregate loaded in locked mode. The implementation can use JPA pessimistic locks or specific SQL. The domain model does not need to know which locking mechanism the database uses.

### 14.1. Ensure all write paths comply

If one flow uses `getForUpdate` while another loads the Aggregate normally and overwrites data, protection may fail to hold as intended. Every command capable of altering the invariant must use the same mechanism or a compatible one.

This applies to REST APIs, message consumers, batch jobs, admin tasks, and operational scripts. Restrict direct table writes and test all critical entry points.

### 14.2. Keep the Aggregate Root independent of lock APIs

The domain model should express behaviors like `reserve`, `release`, or `adjustQuantity`. Repositories and transaction boundaries decide how to load and synchronize. This keeps the domain model decoupled from JPA, SQL dialects, or specific locking APIs.

## 15. A Reservation Is Not a Long-Held Lock

A common design mistake is using a database lock to hold a resource across a long-running workflow, such as from the moment a customer starts checkout until payment completes. A database transaction must never remain open for minutes waiting on users or external systems.

Instead, model a time-bounded reservation:

1. A short transaction locks the inventory Aggregate.
2. Checks invariants and creates a reservation with status `ACTIVE` and an expiration timestamp.
3. Updates reserved quantity and commits.
4. Payment takes place outside the inventory transaction.
5. When payment succeeds, the workflow confirms the reservation or continues order processing.
6. When payment fails or expires, a separate action releases the reservation.

The database lock is held only during the short transaction that creates or modifies the reservation. A reservation is a domain concept with state and expiration; a lock is a transient technical mechanism protecting an update. The two must not be confused.

## 16. Observe and Measure Before Choosing Locking

The decision to use pessimistic locking should be data-driven. You can monitor:

- Average and high-percentile (p95/p99) lock wait times.
- Number of transactions timing out while acquiring locks.
- Number of deadlocks and database-aborted transactions.
- Optimistic conflict rates if versioning is currently in use.
- Transaction lock hold durations.
- Which rows or resources experience frequent contention.
- Throughput and latency per use case.
- Connection pool utilization and queued requests.
- Business error rates due to exhausted or already-processed resources.

Logs and traces should carry correlation IDs, Aggregate IDs, or relevant business keys to pinpoint hot resources. Avoid logging unnecessary sensitive data.

When experimenting with locking strategies, compare them on representative workloads. One mechanism may cut conflicts at the cost of higher p99 latency; another may boost throughput while requiring more retries. Evaluate both correctness and user experience.

## 17. Testing Pessimistic Locking Behavior

Aggregate unit tests verify invariants in a single thread. They do not prove that two concurrent transactions cannot break an invariant. Integration tests against a database with the same engine or locking semantics as production are essential.

### 17.1. Testing two competing transactions

Setup:

- Initial stock is 5.
- Two independent transactions both request to reserve 4.
- Both run concurrently on two separate connections.

Expected outcome:

- Only one reservation request succeeds.
- The other request waits and is then rejected, or receives a lock-acquisition failure according to policy.
- Final `reserved` is 4, not 8.
- The reservation record accurately reflects the winning request.

### 17.2. Testing timeouts and rollbacks

Hold a lock in transaction A, then have transaction B request the same row with a short timeout. Verify B receives the expected error, its transaction rolls back, and its connection is released. Once A finishes, a new request can proceed.

### 17.3. Testing deadlocks and retries

Create two transactions locking multiple rows in opposite orders to verify deadlock handling. Then update the implementation to acquire locks in a deterministic order and verify deadlock occurrences drop. Do not rely solely on mock repositories because mocks cannot simulate real database locking behavior.

### 17.4. Testing alternative write paths

Audit message consumers, batch jobs, or administrative operations capable of altering the same invariant. If they bypass the locking protocol, adjust them or enforce protection at the database level.

## 18. Decision Checklist for Using Pessimistic Locking

Before implementing, verify:

- [ ] The invariant to protect is clearly documented with concrete contention examples.
- [ ] The exact rows or resources requiring locks have been identified.
- [ ] There is evidence of high conflict rates or severe consequences without serialization.
- [ ] Transactions are short enough and never wait on users or network calls.
- [ ] Queries use proper indexes and lock scope has been verified.
- [ ] Every related write path obeys the same protection mechanism.
- [ ] Missing rows and concurrent creation are handled if applicable.
- [ ] Timeouts and failure handling when locks cannot be acquired are defined.
- [ ] Lock acquisition ordering across multiple locks has been addressed to reduce deadlocks.
- [ ] Retries are bounded and apply only when safe/idempotent.
- [ ] Optimistic locking and conditional updates have been evaluated.
- [ ] Metrics track lock waits, deadlocks, timeouts, and latency.
- [ ] Integration tests exist against an appropriate database.

## 19. Connecting with Other DDD Concepts

Invariants define the conditions an Aggregate Root must protect. Repositories load and persist Aggregates; transactions define commit/rollback scope; pessimistic locking can serialize operations on resources owned by an Aggregate. Domain Events announce committed changes, while process managers or sagas coordinate long-running steps spanning multiple Aggregates or bounded contexts.

Pessimistic locking fits best when an invariant needs immediate protection on a lockable resource, conflicts occur frequently enough, and transactions can stay short. When workflows span long durations, multiple contexts, or external systems, use reservations and asynchronous coordination rather than holding database locks across the entire workflow.

The ultimate goal is not locking as much as possible to feel safe. The goal is protecting the right invariants with the smallest lock scope and shortest hold time possible, while measuring costs to choose the mechanism suited to real load.

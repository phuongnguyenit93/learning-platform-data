# Update Contention and Lost Update Scenarios

In a system where multiple users or processes operate simultaneously, two requests can read and modify the same data nearly at the same time. Each request may be valid in isolation, yet their combined outcome can lose an update or violate a business rule. This phenomenon commonly occurs when a system executes a read-compute-write sequence without checking whether another transaction modified the data in the meantime.

A classic example is a **lost update**: two transactions read the same stale value, each computes a new value, and the later write overwrites the result of the earlier write. The system may still return success for both requests, even though one change has vanished.

In Domain-Driven Design (DDD), update contention relates directly to invariants, aggregates, and consistency boundaries. The aggregate root is responsible for protecting the aggregate's rules, yet concurrent transactions modifying the same aggregate still require concurrency control at the persistence or database layer. This lesson explains lost updates, other concurrency anomalies, and how to select a data protection strategy.

## 1. What is Update Contention?

**Concurrent update contention** occurs when multiple transactions or processes read, validate, or modify related data over overlapping time windows. Those transactions may run across multiple threads, multiple application instances, or multiple servers. Therefore, using `synchronized` inside a single JVM is insufficient to protect data accessed concurrently by multiple instances.

For example, a warehouse has only 1 unit of a product left. Two customers almost simultaneously order 1 unit each. Both requests read the remaining quantity as 1 and conclude the order can be placed. Without coordination, the system may confirm two orders when only one unit exists.

Another example is an account balance. The initial balance is 1,000,000 VND. Two independent transactions each withdraw 100,000 VND. If both read the initial balance and write a new balance of 900,000 VND, the system reflects only one withdrawal despite accepting both transactions.

The issue is not that requests arrive at the exact same instant. As long as their read-and-write windows overlap, a transaction can make a write decision based on stale data.

## 2. Lost Update: One Change Overwrites Another

Lost updates typically happen in read-modify-write operations: reading the current value, computing a new value in the application, and writing back the entire new value.

Suppose initial inventory quantity is 10. Two transactions A and B both want to decrement the quantity by 1.

| Time | Transaction A | Transaction B | Value in database |
| --- | --- | --- | ---: |
| 1 | Read quantity = 10 | | 10 |
| 2 | | Read quantity = 10 | 10 |
| 3 | Compute new quantity = 9 | | 10 |
| 4 | | Compute new quantity = 9 | 10 |
| 5 | Write quantity = 9 | | 9 |
| 6 | | Write quantity = 9 | 9 |

The final result is 9, whereas two decrements should have brought the quantity to 8. B's write overwrote the result that A had just saved.

```text
Initial: quantity = 10

Transaction A                 Transaction B
-------------                 -------------
READ 10                       READ 10
CALCULATE 9                   CALCULATE 9
WRITE 9                       WRITE 9
       \                       /
        +---- final = 9 ------+

Expected result if both decrements were preserved: 8
```

The dangerous aspect is that both transactions can finish without any technical error. If the application does not check for conflicts, logs may show two successful requests while the final data reflects only one change.

### 2.1. Lost updates do not occur only with addition and subtraction

This phenomenon can happen across many kinds of data:

- Two staff members edit the same customer profile, and the second save overwrites the address or phone number the first person just updated.
- Two processes update an order's status based on the same stale status.
- Two transactions adjust an account limit or balance.
- A background task updates an entire record from a stale snapshot, losing a field that was just modified by another request.
- Two users edit the same document content or configuration concurrently.

Not every overwrite is a lost update. If the business explicitly specifies "latest value wins," overwriting earlier edits may be the intended behavior. A lost update is a problem when a change that should have been preserved is lost due to missing concurrency control.

## 3. Distinguishing Lost Updates from Other Concurrency Anomalies

Lost updates are one form of concurrency issue, but not the only one. Identifying the exact phenomenon helps select the right protection mechanism.

| Phenomenon | Description | Example |
| --- | --- | --- |
| Lost update | A write based on stale data overwrites another transaction's change | Two inventory decrements both read 10 and both write 9 |
| Dirty read | A transaction reads uncommitted data from another transaction | B reads a balance updated by A, and then A rolls back |
| Non-repeatable read | The same query reads a row multiple times and sees different values because another transaction committed | A reads order status as `PENDING`, B changes it to `CONFIRMED`, A reads again and sees `CONFIRMED` |
| Phantom read | The same query predicate returns a different set of rows between reads | A counts pending orders, B inserts a new order, A recounts and sees the count increased |
| Write skew | Transactions read the same dataset and write different rows, violating a shared invariant | Two doctors each see the other is on call so each goes off call, leaving nobody on call |

Different database management systems and isolation levels handle these anomalies differently. Never assume that choosing an isolation level with the same name produces identical behavior across every database. Consult the documentation for your specific database engine and test with realistic concurrent transaction schedules.

## 4. Why Checking Invariants Inside the Domain Model Alone Is Insufficient

Suppose the `InventoryItem` aggregate has the following method:

```java
public void reserve(int quantity) {
    if (quantity <= 0) {
        throw new IllegalArgumentException("Quantity must be positive");
    }
    if (available < quantity) {
        throw new InsufficientStockException();
    }
    available -= quantity;
}
```

This method protects the invariant during a single execution on the state held by that aggregate instance. However, two requests can load two separate instances from the same database version. Both instances see `available = 1`; both calls to `reserve(1)` succeed in memory. If the repository saves without detecting that one instance is stale, both can write `available = 0`.

Therefore, distinguish among:

- **Domain invariant:** the business rule the aggregate must protect, such as available quantity never being negative.
- **Concurrency control:** the mechanism that detects or prevents competing transactions from causing stored state to violate rules.
- **Transaction boundary:** the scope of changes that commit or roll back together.

The aggregate root provides the change gateway and checks rules. The database or persistence adapter must ensure that change cannot be overwritten by a competing transaction without conflict detection.

## 5. Optimistic Concurrency: Detecting Conflicts on Save

**Optimistic concurrency control** assumes conflicts occur relatively rarely. A transaction can read and process data without holding long locks, but when writing it must confirm that the data is still at the version it read.

A common implementation adds a `version` field to the aggregate or record. Each successful update increments the version. When saving, the repository updates only if the current version in the database still equals the version that was read.

### 5.1. Illustration using version

Suppose an inventory record has `available = 10` and `version = 4`.

| Time | Transaction A | Transaction B |
| --- | --- | --- |
| 1 | Read `available=10, version=4` | |
| 2 | | Read `available=10, version=4` |
| 3 | Compute `available=9` | Compute `available=9` |
| 4 | Update where `version=4`, increment version to 5 | |
| 5 | Succeeds | Update where `version=4` |
| 6 | | Zero rows updated: conflict |

Transaction B is not allowed to silently overwrite A's result. The application can reload the latest state, re-evaluate the request and retry, or return a conflict error for the caller to decide.

### 5.2. SQL using version

```sql
UPDATE inventory_item
SET available = :new_available,
    version = version + 1
WHERE id = :id
  AND version = :expected_version;
```

The application must check the number of updated rows:

- `1`: update succeeded; version matched.
- `0`: record does not exist or version changed; distinguish between the two cases if the business requires it.

The version predicate turns the write into an atomic check-and-update in the database. It does not require holding a pessimistic lock while the application computes.

### 5.3. JPA `@Version`

With JPA, you can declare a version field so the provider automatically adds the check condition on update:

```java
@Entity
public class InventoryItemEntity {
    @Id
    private UUID id;

    private int available;

    @Version
    private long version;
}
```

When two transactions both load version 4, the transaction that saves first increments the version. The transaction saving later with the stale version encounters an optimistic locking failure, typically surfaced as `OptimisticLockException` or a corresponding Spring-translated exception.

Do not manually increment the `version` field inside the domain model if JPA already manages it via `@Version`. Clarify whether the version is a persistence detail or part of the concurrency contract at the application layer.

### 5.4. Conflict handling and retry

When a conflict is detected, do not simply replay the write statement with the same stale data. Instead:

1. Roll back the current transaction.
2. Reload the latest aggregate in a new transaction.
3. Re-validate the command and invariants against the fresh state.
4. Re-execute the behavior if still valid.
5. If conditions no longer hold, return the appropriate business outcome.

For example, two customers simultaneously try to buy the last item. The losing request must reload inventory, see quantity equal to 0, and receive an out-of-stock result; it must not automatically apply the decrement on stale data.

Retries must have a bounded limit and appropriate backoff to avoid creating retry loops when the system is overloaded. For operations with external side effects, design idempotency or decouple side effects from the retryable transaction so payments or notifications are not sent multiple times.

## 6. Pessimistic Concurrency: Locking Before Modifying

**Pessimistic concurrency control** assumes conflicts are likely and locks data so other transactions must wait or are blocked from modifying the same data range during the lock duration.

In relational databases, a common approach uses `SELECT ... FOR UPDATE` inside a transaction:

```sql
BEGIN;

SELECT available
FROM inventory_item
WHERE id = :id
FOR UPDATE;

-- Application checks quantity and performs update.
UPDATE inventory_item
SET available = available - :quantity
WHERE id = :id;

COMMIT;
```

Another transaction trying to lock the same row must wait until the current transaction commits or rolls back. Once allowed to proceed, the subsequent transaction must read the state according to database semantics and re-check conditions.

### 6.1. When should pessimistic locking be used?

Consider it when:

- Update conflicts happen frequently.
- Retry cost is high or the operation is difficult to re-run.
- A resource experiences high contention and operations need serialization.
- The business requires locking a row or dataset within a short transaction.

### 6.2. Costs and risks

Locking reduces parallelism. If a transaction holds a lock too long, other requests must wait, throughput drops, and timeouts rise. Locking multiple rows in inconsistent orders can cause deadlocks. The system must handle deadlocks by rolling back and performing controlled retries when appropriate.

Never hold database locks while calling external APIs or waiting for user input. Transactions should be short and include only the necessary database operations.

## 7. Atomic Updates via a Conditional Single Statement

Some lost updates can be avoided by moving the computation into the database so it executes as an atomic operation. Rather than reading the quantity, subtracting in Java, and writing the new value, the application asks the database to decrement directly if sufficient stock remains.

```sql
UPDATE inventory_item
SET available = available - :quantity
WHERE id = :id
  AND available >= :quantity;
```

After the statement, inspect the number of updated rows:

- `1`: the requested quantity was reserved.
- `0`: the item was not found or stock was insufficient; query further to distinguish if needed.

The database evaluates the predicate and performs the update in one operation, so two requests cannot both consume the last unit in stock by reading the same old value and overwriting.

### 7.1. Advantages and limitations

The advantage of a conditional update is that the operation is short, reduces round trips, and avoids loading the full aggregate when the rule can be safely expressed in a single statement.

However, do not push all domain behavior into SQL. If the behavior needs to validate multiple invariants, emit domain events, update internal child objects, or apply complex policies, the team still needs a domain model and an appropriate transaction. Conditional updates are well suited for operations with clear conditions that can be atomically enforced at the database.

## 8. Isolation Levels and the Role of the Database

Transaction isolation defines the degree to which a transaction is isolated from changes made by other transactions. Databases commonly provide levels such as `READ UNCOMMITTED`, `READ COMMITTED`, `REPEATABLE READ`, and `SERIALIZABLE`, though exact semantics and implementation mechanisms vary.

| Isolation level | General meaning | Points to watch |
| --- | --- | --- |
| Read Uncommitted | May allow reading uncommitted data | Risk of dirty reads; rarely suitable for business operations requiring high reliability |
| Read Committed | Reads only committed data | Does not automatically prevent all lost updates or write skew across all databases |
| Repeatable Read | Keeps read results stable according to database semantics | Handling of phantoms and lost updates depends on the DBMS, which may use snapshots or locks |
| Serializable | Outcome equivalent to some serial execution order | Can raise serialization failures; application must handle retries |

Do not treat isolation levels as the sole solution for every invariant. For example, a business invariant may span multiple aggregates or multiple systems; a single database transaction cannot on its own enforce rules across an external payment gateway.

Teams must understand the semantics of their chosen database, use database constraints where suitable, and test concurrent transaction schedules. Higher isolation levels typically incur costs in locking, retries, or reduced concurrency.

## 9. Write Skew: Each Transaction Is Valid, Yet the Combined Outcome Is Wrong

Lost updates usually overwrite the same row. **Write skew** is more subtle: two transactions read the same dataset and each writes to a different row, so there is not necessarily a write conflict on the same row. Yet the combined result violates a shared invariant.

For example, a hospital requires at least one doctor on call at all times. Currently two doctors, A and B, are on call. Two transactions both read the state and see two doctors on call:

- Transaction A sees that B is still on call, so it allows A to leave the shift and sets `A.on_call = false`.
- Transaction B sees that A is still on call, so it allows B to leave the shift and sets `B.on_call = false`.

The two transactions write two different rows. If the isolation level and design fail to detect conflicts over the shared invariant, both can commit, leaving zero doctors on call.

```text
Initial state: A.on_call = true, B.on_call = true

Transaction A                 Transaction B
-------------                 -------------
Read A=true, B=true           Read A=true, B=true
Set A=false                   Set B=false
Write row A                   Write row B
Commit                        Commit

Final state: A=false, B=false  -> invariant violated
```

### 9.1. Why per-aggregate versioning may not be enough

If A and B are two separate aggregates, the optimistic version of aggregate A only detects another transaction concurrently modifying A. The same applies to B. Since the two transactions modify different aggregates, neither version conflicts—even though the invariant "at least one doctor on call" involves both.

This is a sign that the invariant may lie outside the current aggregate boundary or require a stronger coordination mechanism.

### 9.2. Ways to handle it

Depending on the business domain, you can:

- Consolidate the decision data into a single aggregate or a coordination record sharing the same invariant.
- Lock a row representing the on-call schedule before checking and updating.
- Use `SERIALIZABLE` transactions and handle serialization failures.
- Use database-enforced constraints or data structures if the invariant can be expressed that way.
- Design a single coordination process to grant state-change authorization.

It is not always right to merge all doctors into one giant aggregate. Consider change frequency, business scope, and how schedules are organized. What matters is identifying the shared invariant and choosing an explicit mechanism to protect it.

## 10. Aggregate Boundaries and Concurrency Control in DDD

An aggregate defines a logical consistency boundary. When a command modifies an aggregate, the root checks invariants and the repository persists the change. To protect invariants against concurrent requests, however, the system must coordinate three parts:

1. **Domain model:** defines invariants and exposes only valid behaviors.
2. **Application/repository:** manages transactions, loads aggregates, saves changes, and translates conflicts.
3. **Database or storage engine:** enforces atomic updates, version checks, locks, or appropriate isolation.

A typical flow:

```text
Command
   |
   v
Application Service
   |
   v
Repository loads Aggregate + Version
   |
   v
Aggregate Root checks invariant
   |
   v
Repository saves with version/lock condition
   |
   +---- success ----> Commit
   |
   +---- conflict ---> Rollback / reload / retry or reject
```

### 10.1. One command typically modifies one aggregate

DDD design generally aims for one write transaction per aggregate. This keeps invariant boundaries clear and minimizes conflicts between unrelated operations.

If a use case needs to update multiple aggregates, consider whether it can be split into steps using domain events or a saga and accept eventual consistency. If the business requires an immediate invariant across multiple aggregates, provide an explicit protection mechanism such as appropriate transaction isolation, a coordination lock, or model redesign.

### 10.2. Is version a technical detail or domain data?

In many systems, `version` serves only optimistic locking and belongs to the persistence/application layer. It does not need to appear in the ubiquitous business language.

However, some public APIs use version or ETag for clients to send update preconditions, such as `If-Match`. In that case, version becomes part of the technical contract at the boundary, though still not necessarily a business attribute of the entity.

## 11. Choosing the Right Strategy

No single concurrency mechanism is best for every case. The choice depends on conflict frequency, transaction duration, invariant complexity, and retry feasibility.

| Strategy | How it works | Best suited when | Cost or limitation |
| --- | --- | --- | --- |
| Optimistic locking/version | Checks version on save, rejects stale writes | Conflicts are relatively rare, transactions are short | Requires conflict handling and retry |
| Pessimistic locking | Locks data during the transaction | Contention is high, operations need serialization | Lock wait, deadlocks, lower throughput |
| Atomic conditional update | Checks condition and updates in one statement | Simple rules expressible at the database | Complex logic is hard to put wholly in SQL |
| Unique/check constraint | Database rejects states violating constraints | Invariants expressible as constraints | Cannot express all cross-object rules |
| Serializable transaction | Database guarantees outcome equivalent to serial order | Invariants span multiple rows in one database | May abort and need retries; higher overhead |
| Coordination record/aggregate | Serializes decisions through a shared point | Multiple objects share an invariant | Can create hot spots and requires throughput design |

In practice, strategies can be combined. For example, use optimistic locking for aggregates, unique constraints for business codes, conditional updates for inventory counts, and idempotency keys for partner requests.

## 12. Idempotency, Retry, and Handling Duplicate Commands

Retries are commonly used to handle optimistic conflicts or transient errors. However, retrying can cause the same request to execute multiple times. Distinguish among:

- **Concurrency control** protects data when multiple operations compete.
- **Idempotency** ensures resending the same request does not produce unintended extra side effects.
- **Deduplication** identifies and discards duplicate messages or commands using a key or policy.

These three mechanisms complement one another without replacing one another. A version check does not prevent a webhook from being processed twice across two sequential transactions. Nor does an idempotency key prevent two different commands from concurrently consuming the last unit of inventory.

For example, an order placement API accepts an `Idempotency-Key` header. The system stores the key alongside the processing outcome. If the client resends the same key after a timeout, the system returns the recorded outcome instead of creating another order. Meanwhile, the inventory aggregate still requires concurrency control so two different customers cannot both order the last item.

## 13. How to Test Lost Updates and Concurrency

Concurrency tests must intentionally create overlap between transactions. Simply calling an operation twice sequentially usually will not reproduce race conditions.

### 13.1. Identify the invariants first

Examples:

- Inventory quantity is never negative.
- A contract code is issued to at most one contract within its defined scope.
- An account balance never drops below the allowed limit.
- At least one person is always on call per shift.
- An order cannot be both canceled and confirmed by two competing flows.

### 13.2. Run two concurrent transactions

Use two independent connections or transactions. Barriers or latches can be used in tests to ensure both transactions read the same version before proceeding to write.

Lost update test scenario:

1. Seed initial inventory equal to 1.
2. Start two transactions, each requesting to reserve 1 item.
3. Coordinate so both read state before writing when testing optimistic/pessimistic behavior.
4. Release both transactions to proceed.
5. Assert that only one transaction succeeds.
6. Assert that final inventory equals 0, is non-negative, and only one valid reservation exists.

### 13.3. Test both outcomes and side effects

Do not inspect only database values. Verify:

- How many commands were accepted?
- How many domain events or integration events were recorded?
- Were any payments or notifications sent twice?
- Did the losing request receive a conflict error or an out-of-stock outcome?
- Did retries reload data and re-evaluate invariants?

### 13.4. Test against the real database engine

Locking and isolation behavior can differ across H2, PostgreSQL, MySQL, SQL Server, and other database systems. If an application runs on a specific database in production, run integration tests against that same DBMS or an equivalent environment to verify critical semantics.

## 14. Common Mistakes

| Mistake | Consequence | How to improve |
| --- | --- | --- |
| Assuming invariant checks in Java suffice against concurrency | Two stale instances can both pass checks and overwrite each other | Combine domain rules with versioning, locking, or atomic updates |
| Using only `synchronized` in a multi-instance application | Each JVM has its own lock and does not protect the shared database | Use database-level concurrency control or suitable distributed coordination |
| Overwriting entire objects from stale snapshots | Changes from another request are lost | Use optimistic versioning or conditional atomic updates |
| Retrying with the same stale data | Repeated conflicts or writing invalid state | Roll back, reload, and re-execute the command on fresh data |
| Holding pessimistic locks during external API calls | Long locks, timeouts, and deadlocks | Keep transactions short; coordinate external calls via workflows |
| Assuming `READ COMMITTED` always prevents lost updates | Behavior varies across databases and statements | Check actual semantics and use versioning or atomic updates when needed |
| Versioning only individual aggregates for cross-aggregate invariants | Write skew can still occur | Protect shared invariants via constraints, locks, serializable isolation, or better boundaries |
| Confusing idempotency with concurrency control | Duplicate requests are handled safely, yet distinct requests still race | Apply each mechanism to the problem it solves |
| Testing only sequentially | Race conditions go undetected | Write tests with concurrent transactions and connections |
| Ignoring side effects on retry | Payments, emails, or messages may be sent multiple times | Use idempotency, outbox, and separate side effects from retryable transactions |

## 15. Workflow for Resolving Update Contention

When lost data or violated invariants appear under multi-request load, teams can analyze the problem in sequence:

### Step 1: Identify the affected invariant

Describe which state must always remain true and which operations can change it. Distinguish data corruption bugs from permitted business behavior.

### Step 2: Capture the transaction schedule

Trace the order of reads, computations, locks, writes, and commits across transactions. Check whether they read the same version or dataset, write the same rows, and trigger external side effects.

### Step 3: Determine the invariant's scope

Check whether the invariant lies within one aggregate, across multiple aggregates in the same database, or across multiple systems. This scope dictates which concurrency mechanisms apply.

### Step 4: Choose a protection mechanism

Select optimistic versioning, pessimistic locking, atomic conditional updates, constraints, or serializable transactions based on conflict frequency and business requirements. Avoid adding locks if a simple atomic statement suffices.

### Step 5: Define conflict handling

Decide whether on conflict the system automatically retries, asks the user to reload, rejects the command, or runs an alternative business workflow. Retries must operate on fresh state and be bounded.

### Step 6: Protect side effects

If the command sends a payment, email, or message, define how to prevent duplicate execution on retry. Consider idempotency keys, outbox, inbox, or reconciliation depending on architecture.

### Step 7: Test with concurrent transactions

Reproduce the schedule causing the bug, run it against the target database, and verify that invariants, command outcomes, and side effects are all correct.

### Step 8: Monitor after deployment

Track optimistic conflict rates, lock waits, deadlocks, retries, constraint violations, and processing times. These metrics expose hot aggregates or boundaries that need adjustment.

## 16. Practical Principles

When designing and operating systems with concurrent updates, remember:

- **Start from invariants.** Define what must never happen before choosing locking technology.
- **Spot read-modify-write patterns.** Sequences of reading, computing, and writing are prime spots for lost updates.
- **Do not rely solely on in-memory checks.** State may already have changed in another transaction before saving.
- **Use optimistic locking when conflicts are infrequent.** Versioning detects stale reads and allows re-evaluation on fresh state.
- **Use pessimistic locking when serialization is required.** Keep transactions short and manage deadlocks.
- **Use atomic conditional updates for simple rules.** Combine condition check and update in a single database operation.
- **Understand actual database isolation.** Never infer semantics solely from isolation level names.
- **Watch for write skew.** Per-aggregate versions may not protect shared cross-aggregate invariants.
- **Separate concurrency control from idempotency.** One protects competing updates; the other protects duplicate delivery of the same request.
- **Design controlled retries.** Roll back, reload, re-check rules, and avoid duplicating side effects.
- **Test with concurrent transactions.** Reproduce realistic read/write schedules against the target database.

Lost updates are the consequence of a transaction writing based on stale state without detecting intervening changes. In DDD, aggregates and invariants define what must be protected; optimistic locking, pessimistic locking, atomic updates, constraints, and isolation provide the enforcement mechanisms. When invariant scope, concurrency strategy, and conflict handling are designed together, a system maintains correctness even when many users and processes update concurrently.

## 17. Self-Check Questions

1. What is a lost update? Describe a transaction schedule where two inventory decrements end up recorded as only one.
2. Why is an aggregate method checking `available >= quantity` insufficient to stop two requests from reserving the last item?
3. Distinguish among lost update, dirty read, non-repeatable read, phantom read, and write skew.
4. How does optimistic locking use a version field to detect conflicts?
5. When an optimistic conflict occurs, why must you roll back and reload the aggregate before retrying?
6. In which scenarios is pessimistic locking suitable, and what costs does it carry?
7. How does a SQL conditional update protect an inventory decrement operation?
8. Why should you not assume `READ COMMITTED` prevents every lost update across all databases?
9. How can write skew happen when two transactions modify two different aggregates?
10. Why might per-aggregate versioning fail to protect an invariant spanning multiple aggregates?
11. Distinguish concurrency control from idempotency and deduplication.
12. Design a test with two transactions updating the last unit of a resource, specifying the invariant, protection mechanism, and expected outcomes.

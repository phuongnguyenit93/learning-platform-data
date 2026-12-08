# Version-Based Optimistic Locking and Conflict Handling

In an inventory management system, two staff members may simultaneously open an item record when the available quantity is 10. The first staff member reserves 7 units. Almost at the same time, the second staff member also requests to reserve 6 units based on the information they read earlier. If both operations overwrite the quantity using stale data, the system can record conflicting commitments and sell beyond actual stock on hand.

This is a form of concurrent update error, commonly called a **lost update** when one change is overwritten by another. In Domain-Driven Design (DDD), an Aggregate must protect its invariants even when multiple requests act on its state concurrently. A common way to detect conflicts is **optimistic locking** using a *version* field.

The idea is that each time the application reads an Aggregate, it receives the state along with a version. When writing, the application updates only if the version in the database still equals the version it read. If another transaction updated first, the version no longer matches and the current write is rejected. The application must then read the fresh state and re-decide according to business rules.

After this lesson, you will be able to:

- Explain lost updates and why concurrent updates must be controlled.
- Describe how optimistic locking uses a version to detect conflicts.
- Implement version checks using SQL and JPA/Hibernate.
- Distinguish technical conflicts from business conflicts.
- Choose an appropriate resolution strategy: reload, retry, merge, or ask the user to confirm.
- Identify the limits of version locking when invariants span multiple Aggregates.

## 1. The Concurrent Update Problem

A system can receive multiple requests simultaneously. Two requests may read the same state, compute independently, and then write their results. If the later write does not check whether the state has changed, it can overwrite the result of the earlier write.

Suppose a product has `availableQuantity = 10`:

| Time | Staff A | Staff B | Database |
|---|---|---|---|
| T1 | Read quantity 10 | | 10 |
| T2 | | Read quantity 10 | 10 |
| T3 | Compute 10 - 7 = 3 | | 10 |
| T4 | | Compute 10 - 6 = 4 | 10 |
| T5 | Write quantity 3 | | 3 |
| T6 | | Write quantity 4 | 4 |

The final result is 4. A's change was overwritten, and the system does not accurately reflect both reservation requests. If the business treats both requests as successful, 13 units have been reserved even though the warehouse only had 10.

The problem is not the subtraction itself. Each request computed accurately on the data it read. The problem is that the data was already stale at write time (*stale state*), yet the application allowed the write as if it were still current.

### Lost updates compromise invariants

An Inventory invariant might be:

> Reserved quantity must not exceed sellable quantity.

If two concurrent operations are uncontrolled, each individual operation may observe the invariant as satisfied while their combined outcome violates it. Therefore, in-memory business validation after reading data is not enough. Writing must ensure that the state validated is still the state upon which the update relies.

## 2. What is Optimistic Locking?

Optimistic locking assumes write conflicts occur infrequently. Instead of locking data while users read and edit, the system lets multiple requests work on copies of the state. On write, it checks whether the original record changed since it was read.

A `version` field is persisted alongside the Aggregate. For example:

```text
stock_item
-----------------------------------------------
id          sku       available_quantity version
101         SKU-01    10                  4
```

On read, the application receives `availableQuantity = 10` and `version = 4`. On update, the application sends both the ID and the version it read. The database updates the row only if `version` is still 4. If successful, the version increments to 5.

```sql
UPDATE stock_item
SET available_quantity = 3,
    version = version + 1
WHERE id = 101
  AND version = 4;
```

The application checks the affected row count:

- `1 row affected`: update succeeded, version was incremented.
- `0 rows affected`: row is no longer at version 4 or does not exist; determine the cause and handle the conflict.

The `WHERE version = 4` predicate causes the check and update to execute atomically at the database. If another request already incremented the version to 5, the statement above cannot overwrite the newer state.

### What is a version?

A version is the version number of concurrency-managed state. It is typically an integer incremented after each successful update. The version is not necessarily the user edit count, product revision, or schema version. It is a marker used to detect stale reads.

Versions typically have these characteristics:

- Persisted alongside the data of the Aggregate or controlled object.
- Read together with the state.
- Sent back on update.
- Incremented only when the change commits successfully.
- Compared in the update predicate to detect conflicts.

You can use `long`, `BIGINT`, or another version token. Monotonically increasing integers are straightforward and less clock-dependent than timestamps.

## 3. How Compare-and-Swap Works

Optimistic locking is commonly implemented via *compare-and-swap* (CAS): write the new value only if the current value/version still equals what the caller expects.

General flow:

```text
1. Read Aggregate and version = v
2. Validate command against read state
3. Compute new state
4. UPDATE ... WHERE id = ? AND version = v
5. If exactly 1 row: success, version becomes v + 1
6. If 0 rows: conflict or record does not exist
```

Crucially, step 4 must verify the version within the same write statement or an equivalent atomic mechanism. If the application performs two separate operations:

1. `SELECT version` to check.
2. `UPDATE` without a version condition.

then another request can still update between the two steps. That is a race condition, and the check no longer protects the write.

### Complete SQL illustration

```sql
UPDATE stock_item
SET available_quantity = :new_quantity,
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE id = :id
  AND version = :expected_version;
```

If the statement updates 0 rows, the application must not treat it as success. It can query again to distinguish whether the record was deleted, the version changed, or another condition failed.

A variant can include business predicates in the same statement:

```sql
UPDATE stock_item
SET available_quantity = available_quantity - :requested,
    reserved_quantity = reserved_quantity + :requested,
    version = version + 1
WHERE id = :id
  AND version = :expected_version
  AND available_quantity >= :requested;
```

Here both version and sufficient stock are checked at update time. However, when the statement returns 0 rows, the cause could be a version conflict, insufficient stock, or a missing ID. If you need to distinguish them to return an appropriate business message, the application must re-read the state in a safe flow.

## 4. Simulating Two Concurrent Update Requests

Initially:

```text
available_quantity = 10
version = 4
```

Two requests A and B both read version 4.

```text
Request A                         Request B
---------                         ---------
Read quantity=10, version=4       Read quantity=10, version=4
Reserve 7                         Reserve 6
UPDATE ... version=4
  -> 1 row updated
  quantity=3, version=5
                                  UPDATE ... version=4
                                    -> 0 rows updated
                                  Conflict detected
```

Request B is prevented from writing the outcome computed against quantity 10. It must reload the Aggregate. After reading version 5, B sees only 3 units available. Domain rules reject the request to reserve 6 units.

<badge color="success">Correct outcome</badge> Only request A is accepted. The invariant "do not reserve beyond available quantity" remains protected.

Optimistic locking does not by itself decide how B should be notified or whether the quantity can be adjusted. It merely detects that B's initial assumption is stale. The next decision belongs to the application flow and domain policy.

## 5. Optimistic Locking and Aggregates in DDD

An Aggregate is a *consistency boundary* protecting a group of invariants. When a command changes Aggregate state, version control is typically placed on the Aggregate Root.

For example, `StockItem` is the Aggregate Root managing reservations for a SKU at a warehouse. Every reservation request must go through the root's behavior:

```java
public class StockItem {
    private final StockItemId id;
    private int availableQuantity;
    private int reservedQuantity;

    public void reserve(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
        if (availableQuantity < quantity) {
            throw new InsufficientStockException();
        }

        availableQuantity -= quantity;
        reservedQuantity += quantity;
    }
}
```

The `reserve()` method protects the invariant in the Aggregate's memory. The repository and persistence mechanism ensure the change is persisted only if the version still matches what was read. The two parts complement each other:

- The domain model enforces business rules on the state being processed.
- Optimistic locking prevents stale state from overwriting newer state.

Having `@Version` without domain validation can still allow a domain-invalid command. Having in-memory validation without concurrency control can still suffer lost updates.

### Version is usually placed on the Aggregate Root

If child Entities are modified only through the Aggregate Root, the root's version can represent the consistent version of the entire Aggregate. Any change affecting Aggregate invariants should cause the version to change.

Avoid letting other code update child tables directly while bypassing the root and version. If a direct update can break an invariant without incrementing the version, optimistic locking will fail to detect that conflict.

## 6. Using `@Version` with JPA and Hibernate

JPA supports optimistic locking through the `@Version` annotation. The provider manages the version when the entity is updated. Example:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Version;

@Entity
public class StockItemEntity {
    @Id
    private Long id;

    private String sku;
    private int availableQuantity;
    private int reservedQuantity;

    @Version
    private long version;

    protected StockItemEntity() {
    }

    public void reserve(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
        if (availableQuantity < quantity) {
            throw new InsufficientStockException();
        }
        availableQuantity -= quantity;
        reservedQuantity += quantity;
    }
}
```

When the entity is loaded, Hibernate keeps the version that was read. When changes are flushed, the provider emits a conditional update filtering by ID and the old version, then increments the version. If zero rows are updated, the provider detects an optimistic locking conflict and throws an appropriate exception, usually `OptimisticLockException` or a framework-wrapped exception.

Application service example:

```java
import jakarta.persistence.EntityManager;
import jakarta.transaction.Transactional;

public class ReserveStockService {
    private final EntityManager entityManager;

    public ReserveStockService(EntityManager entityManager) {
        this.entityManager = entityManager;
    }

    @Transactional
    public void reserve(Long stockItemId, int quantity) {
        StockItemEntity stock = entityManager.find(
            StockItemEntity.class, stockItemId
        );

        if (stock == null) {
            throw new StockItemNotFoundException();
        }

        stock.reserve(quantity);
        // Dirty checking and version check occur on flush/commit.
    }
}
```

This code illustrates JPA usage. In a DDD application that separates domain and persistence models, the JPA Entity may live in a persistence adapter while the domain Aggregate is mapped via a repository. You do not need to put JPA annotations on domain objects if doing so couples the domain to infrastructure.

### Conflicts can surface at flush or commit time

The exception does not always appear right on the `save()` call line. With ORMs using dirty checking, SQL may only be dispatched at transaction flush or commit. Thus, a `try/catch` around `entityManager.find()` or around a `save()` call will not necessarily catch the conflict.

If you need to detect it within the transaction body, you can call `flush()` explicitly, though the transaction can still fail on commit due to other constraints. Exception handling must align with the framework's actual transaction boundary.

After an optimistic locking exception, the current transaction is usually marked rollback-only or is no longer safe to continue. End that transaction and start a new one to reload and re-process.

## 7. Optimistic Locking with Repositories

The domain interface does not necessarily need to expose how the version is stored. The repository can expose Aggregate persistence, and the persistence adapter enforces the version check.

```java
public interface StockItemRepository {
    Optional<StockItem> findById(StockItemId id);
    void save(StockItem stockItem);
}
```

In some architectures, the repository may return the version or an update result carrying conflict details. How you design it depends on whether the version is a technical detail or part of the application layer contract.

What matters is that the repository must never silently overwrite newer state with a stale Aggregate. If the persistence adapter uses custom SQL statements, it must include the expected version in the update predicate and verify the affected row count.

### Direct updates with JPQL or SQL

Bulk JPQL/SQL updates typically bypass dirty checking and may not apply versioning automatically as expected. When using bulk updates, explicitly:

- check the expected version in the `WHERE` clause,
- increment the version in the same statement,
- verify the updated row count,
- synchronize or clear the persistence context if necessary.

Example:

```sql
UPDATE stock_item
SET available_quantity = :quantity,
    version = version + 1
WHERE id = :id
  AND version = :expectedVersion;
```

If one write path bypasses the version, paths relying on `@Version` may fail to detect that the state has changed. Every write path touching the same Aggregate must follow the same rule.

## 8. Distinguishing Technical Conflicts from Business Conflicts

An optimistic locking conflict indicates that the version changed since the read. It does not prove by itself that the user's command is invalid.

For example:

- Staff A updates the delivery note.
- Staff B updates the item quantity.
- Both read version 7.
- A saves first, advancing the version to 8.
- B saves later and hits a conflict.

The two changes may not conflict semantically. However, because they belong to the same Aggregate and the version is managed at the root, the system still detects a conflict. The application can reload the state and re-apply B's change if the behavior remains valid.

Conversely, two requests may encounter no version conflict yet still create a business conflict if the invariant lies outside the versioned scope. For instance, two different Aggregates concurrently claim the last remaining seat. Each Aggregate has its own version so both updates succeed, yet the invariant "one seat per person" is violated. That scenario requires another mechanism such as a unique constraint, an adjusted Aggregate boundary, transaction isolation, or a reservation process.

| Issue type | Meaning | Example | Resolution |
|---|---|---|---|
| Version conflict | State changed after read | Two requests edit the same `StockItem` | Reload and re-evaluate command |
| Business rule rejection | Current state disallows the behavior | After reloading, stock is insufficient | Return business error |
| Cross-aggregate conflict | Invariant spans multiple Aggregates | Two orders book the last seat | Review boundaries, constraints, or coordination |
| Duplicate command | Same request sent multiple times | Client retries after timeout | Idempotency and deduplication |

Do not lump everything under a generic "concurrent update" error message. Proper handling depends on the root cause.

## 9. Strategies for Handling Conflicts

When the version no longer matches, the application has several options. No single strategy fits every command.

### Reload and retry

The application loads the latest Aggregate, executes the command against the fresh state, and attempts to save again. This works when the command's intent remains clear and can be automatically re-evaluated.

For example, the command `IncreaseReservedQuantityBy(2)` can be re-applied to fresh state if enough stock remains. By contrast, a command `SetAvailableQuantityTo(5)` intends to write an absolute value; re-applying it automatically may overwrite someone else's decision.

### Reload and merge changes

If two changes are independent, the application can merge them according to explicit rules. For example, one user updates an internal note while another updates the shipping address. If the domain confirms the two parts are independent, each change can be re-applied after reading fresh state.

Do not merge simply because different fields were edited. One field may affect the invariants or policies of another field. For example, changing the shipping address may change tax or shipping zone calculations.

### Ask the user to resolve

For decisive edits or content the user should review, the system can notify the user that the data changed and prompt them to reload or confirm. This is usually the safest choice for profile editors, contracts, or critical configurations.

### Reject based on business rules

After reloading, the command may no longer be valid. For instance, a request to reserve 6 units is rejected because only 3 remain. This is a business outcome, not an infrastructure failure to keep retrying.

## 10. Retries Must Execute in a New Transaction

A safe retry flow typically consists of:

1. Transaction 1 reads the Aggregate, applies the command, and attempts to commit.
2. If an optimistic conflict is detected, Transaction 1 rolls back.
3. The application starts a new transaction.
4. Loads the latest Aggregate.
5. Re-evaluates the command against the fresh state.
6. If still valid, saves and commits; otherwise returns the business outcome.

Do not retain the old Entity and call `save()` repeatedly. It still holds the old version and stale state. With JPA, the persistence context of a failed transaction must also not be reused to continue logic.

### Limit retry attempts

Unbounded retries can create loops when an Aggregate is under constant updates. Set a retry limit, record metrics, and respond appropriately when attempts are exhausted.

Example:

```java
public ReserveResult reserveWithRetry(
        StockItemId id,
        int quantity,
        int maxAttempts) {

    for (int attempt = 1; attempt <= maxAttempts; attempt++) {
        try {
            return transactionRunner.execute(() -> {
                StockItem stock = repository.findById(id)
                    .orElseThrow(StockItemNotFoundException::new);
                stock.reserve(quantity);
                repository.save(stock);
                return ReserveResult.success();
            });
        } catch (OptimisticConflictException conflict) {
            if (attempt == maxAttempts) {
                return ReserveResult.concurrentModification();
            }
        }
    }

    throw new IllegalStateException("Unreachable");
}
```

This is pseudocode illustrating transaction boundary placement. `transactionRunner.execute()` must open a fresh transaction per invocation and return only after commit. Do not catch all exceptions and retry; retry only conflict types designated as retryable.

Under high contention, short backoff or jitter may be needed so requests do not repeatedly collide. However, retrying does not reduce underlying contention. If an Aggregate is constantly hit by bursts of updates, re-examine data partitioning, workflows, or synchronization mechanisms.

## 11. Do Not Blindly Retry External Side Effects

Suppose a command both updates an Order and calls a payment gateway. If the database transaction fails due to a version conflict after the gateway already charged the card, retrying the entire command could charge the card a second time.

Do not place external side effects inside a retry loop without protection. You can use:

- **Idempotency keys:** identical payment requests share the same key so the provider recognizes retries.
- **Transactional Outbox:** persist outgoing events/commands in the same transaction as domain changes, then have a publisher dispatch them after commit.
- **Process Manager/Saga:** coordinate long-running steps across contexts with compensating actions when needed.
- **Reconciliation:** reconcile state with external systems when request outcomes are uncertain.

Optimistic locking protects Aggregate updates within a transaction. It does not by itself guarantee that an HTTP call, email, transfer, or message occurs exactly once.

## 12. Returning Conflicts to APIs and User Interfaces

Versions can also be used at the HTTP boundary. The server returns a version or ETag when the client reads a resource. On update, the client sends back the precondition it read.

Example:

```http
GET /orders/ORD-2026-00125
```

Response:

```http
HTTP/1.1 200 OK
ETag: "order-v7"
Content-Type: application/json
```

The client submits an update with:

```http
PUT /orders/ORD-2026-00125
If-Match: "order-v7"
Content-Type: application/json
```

The server applies the change only if the current version still matches. For HTTP conditional requests, a failed `If-Match` precondition is typically answered with `412 Precondition Failed`. An API may use `409 Conflict` for business conflicts or custom conflict conventions. Choose status codes consistent with the API contract and explain how clients recover.

A conflict response can carry helpful details:

```json
{
  "code": "VERSION_CONFLICT",
  "message": "The order was updated by another operation.",
  "currentVersion": 8,
  "action": "RELOAD_AND_REVIEW"
}
```

Internal version numbers do not necessarily have to be exposed publicly. An ETag can be an opaque token. The client simply sends back the validator issued by the server.

### How should the UI handle it?

For editing forms, when the server returns a conflict, the UI can:

- notify the user that the data changed,
- load the latest version,
- highlight changed fields for the user to compare,
- allow re-applying non-conflicting edits,
- require confirmation before overwriting a critical value.

Do not automatically swap the old version for the new version and resend the entire payload if the payload represents a full record. That turns a conflict warning into silently overwriting the latest data.

## 13. Version Differs from Timestamp

Some systems use `updated_at` or a timestamp to detect modified data. While useful for auditing or APIs, timestamps are not always reliable concurrency tokens.

Potential issues:

- Timestamp resolution may be coarser than update frequency.
- Clocks across nodes may skew.
- Two updates may produce identical timestamps.
- Timestamps may be altered by migrations or external data imports.
- Time comparisons do not directly reflect the sequential version order of an Aggregate.

An incrementing integer version is usually simpler for change detection. Timestamps remain valuable for audits, display, and time-based queries, but should not replace versions by default.

## 14. Optimistic Locking Does Not Replace All Concurrency Mechanisms

Optimistic locking fits well when conflicts are relatively rare and can be handled upon detection. However, it does not solve every concurrency anomaly.

### Invariants within a single Aggregate

If an Aggregate Root protects invariants and all changes go through the root with a version check, optimistic locking can be a strong choice.

### Invariants spanning multiple Aggregates

For example, a theater has one last seat and two different `Booking` Aggregates concurrently try to reserve it. Each Booking has its own version. Both updates may succeed because they do not modify the same Aggregate.

Options include:

- Moving ownership of the seat/slot into an Aggregate that can enforce the invariant.
- Using a database unique constraint to ensure a seat has only one active reservation per time slot.
- Using an appropriate transaction isolation level if the invariant is checked within one database transaction.
- Using a reservation/lease mechanism with explicit expiration and status.
- Using process coordination or a Saga when the workflow spans multiple systems.

Avoid creating a massive Aggregate just to lock everything. Consider change frequency, consistency boundaries, and coordination cost.

### When pessimistic locking is needed

Pessimistic locking locks a record or resource during transaction processing, causing other transactions to wait or fail depending on configuration. It can be appropriate when:

- conflicts happen very frequently,
- retry cost is high,
- operations are short and locks can be held for bounded durations,
- the domain needs to serialize access to a specific resource.

The downside is that transactions may wait, causing contention, deadlocks, or reduced throughput. Do not use pessimistic locking for a workflow where a user opens a form and thinks for several minutes; a database transaction must not hold locks across that duration.

| Criterion | Optimistic locking | Pessimistic locking |
|---|---|---|
| Assumption | Conflicts are rare | Conflicts are likely to occur frequently |
| Mechanism | Checks version on write | Locks resource to prevent concurrent updates |
| On conflict | Detects and handles/retries | Other transactions wait or are rejected |
| Best suited for | Read-heavy workloads, low write collision | High contention, short transactions |
| Risk | Retries and conflict responses | Lock contention, deadlocks, wait latency |

## 15. Versioning in Event Sourcing

In Event Sourcing, an Aggregate is reconstructed from an event stream. When appending new events, the event store typically requires an expected version or expected sequence number.

For example, the Aggregate is currently at version 12. A command reads version 12 and decides to emit `StockReserved`. On append, the event store accepts the event only if the current stream version is still 12. If another command already appended an event and raised the version to 13, the stale append is rejected.

```text
Append events:
  aggregateId = STOCK-01
  expectedVersion = 12
  events = [StockReserved]

If stream is still at version 12:
  append succeeds -> version 13

If stream is already at version 13:
  concurrency conflict -> reload and re-decide
```

This is also optimistic concurrency control. The expected version protects the append order of events for one Aggregate. It does not automatically enforce invariants spanning multiple streams or multiple Aggregates.

## 16. Common Implementation Mistakes

**Reading the version without checking it on write.** Reading `version` has no effect if the `UPDATE` statement lacks a version predicate or the provider does not manage versioning.

**Checking the version with two separate statements.** `SELECT version` followed by an unconditional `UPDATE` still leaves a race window. Use atomic compare-and-swap.

**Leaving write paths that bypass version checks.** Bulk SQL, batch jobs, or another service updating the table without incrementing the version can defeat conflict detection.

**Placing the version at the wrong boundary.** If a change affects an Aggregate invariant without changing the root's version, optimistic locking does not protect that invariant.

**Catching the exception and continuing in the same transaction.** After a conflict, the transaction or persistence context may no longer be valid. Roll back and use a new transaction.

**Retrying with the same stale object.** The old object still holds a stale version and stale state. You must reload fresh state.

**Retrying every exception.** Validation errors, missing data, connection failures, or business rejections should not be retried blindly.

**Retrying external side effects.** Doing so can double-charge or send duplicate commands. Use idempotency, an outbox, or reconciliation processes.

**Automatically overwriting after a conflict.** Swapping the version in a request and resending the full payload can erase another user's edits.

**Assuming version protects all invariants.** Version typically protects one Aggregate or row; cross-Aggregate invariants require separate design.

## 17. Workflow for Designing Conflict Handling

When adding optimistic locking to an Aggregate, follow these steps in order:

**Step 1: Identify invariants.** Write down clearly which conditions must always hold and which Aggregate owns them.

**Step 2: Map all write paths.** Include APIs, message consumers, batch jobs, admin tools, and direct SQL. All write paths must adhere to the version protocol.

**Step 3: Choose the version field.** Pick a sufficiently large data type, initial value, and storage location. With an ORM, use the framework's built-in version support.

**Step 4: Ensure atomic compare-and-swap.** The write statement must verify the expected version while updating and incrementing the version simultaneously.

**Step 5: Define conflict behavior.** Which commands can be automatically re-applied? Which require user review? Which may be rejected by the domain after reloading?

**Step 6: Design transaction boundaries.** Retries must open a new transaction and reload the Aggregate. Never keep a transaction open while awaiting user input.

**Step 7: Protect side effects.** Use idempotency keys, outbox, or appropriate coordination when a command sends messages or calls external systems.

**Step 8: Define the API contract.** Decide whether to place the version in the payload, use ETag/`If-Match`, or use another mechanism; specify status codes and recovery steps.

**Step 9: Test real contention.** Have two transactions read the same version and attempt to write. Verify that only one write succeeds.

## 18. Testing Optimistic Locking

A unit test for `StockItem.reserve()` only tests the invariant in memory. It does not prove that the database catches two concurrent transactions. At least one integration test against a real database or persistence provider is necessary.

A test scenario:

1. Create a `StockItem` with `availableQuantity = 10`, `version = 1`.
2. Transaction A loads the entity.
3. Transaction B loads the same entity.
4. A reserves 7 and commits.
5. B reserves 6 based on its read snapshot and attempts to commit.
6. Verify B receives an optimistic conflict.
7. Reload state and verify quantity is 3; B must not have overwritten it to 4.

Pseudo test:

```java
StockItemEntity a = transactionA.load(stockId);
StockItemEntity b = transactionB.load(stockId);

a.reserve(7);
transactionA.commit();

b.reserve(6);
assertThrows(OptimisticLockException.class, transactionB::commit);

StockItemEntity latest = repository.findById(stockId).orElseThrow();
assertEquals(3, latest.getAvailableQuantity());
```

Tests must run across separate transactions and persistence contexts. Using a single persistence context or sequential transactions fails to simulate genuine stale state. Also keep in mind that the exception may be wrapped by the framework and surface only at commit time.

### Additional scenarios to test

- Two updates changing different fields on the same Aggregate.
- A request hitting a conflict, reloading, and succeeding.
- After reloading, the command is rejected because the invariant no longer holds.
- The record is deleted while a request is in flight.
- Whether bulk updates increment the version properly.
- Two different Aggregates contending for a shared resource.
- Retries not triggering side effects twice.
- API returning `409` or `412` as defined by the contract.

## 19. Production Readiness Checklist

- [ ] The Aggregate has clearly documented invariants.
- [ ] The version sits at the right consistency boundary.
- [ ] Every read fetches both state and version.
- [ ] Every write atomically verifies the expected version.
- [ ] The version increments on successful updates.
- [ ] No write path bypasses the version protocol.
- [ ] Conflicts are distinguished from business rejections.
- [ ] Retries use a fresh transaction and reload the latest Aggregate.
- [ ] Retry attempts are bounded.
- [ ] Commands are re-evaluated against fresh state.
- [ ] External side effects use idempotency or reliable delivery mechanisms.
- [ ] Clients have clear guidance for handling version conflicts.
- [ ] Integration tests exist using two independent transactions.
- [ ] Cross-Aggregate invariants have dedicated protection mechanisms.

## 20. Self-Check Exercise

A booking system has a `RoomAvailability` Aggregate with `availableSlots = 1` and `version = 12`. Two guests A and B simultaneously request to book the last slot. Both read version 12.

Answer the following:

1. Which condition must the update statement include so only one request writes successfully?
2. If A updates first and the version becomes 13, what should B do upon receiving a conflict?
3. If B reloads and sees `availableSlots = 0`, is this a version conflict or a business rejection?
4. If each `Booking` is a separate Aggregate and both book a room, is `Booking`'s version enough to protect the invariant "one slot has at most one booking"?
5. What unique constraint could be used, or how might the Aggregate boundary change to protect the slot?
6. If the client resends the same command after a timeout, how do you prevent creating two bookings?
7. When should `412 Precondition Failed` be returned, and when should `409 Conflict` be returned?

Hints:

- Update with `WHERE id = ? AND version = 12`, incrementing version in the same statement.
- B reloads fresh state in a new transaction and re-executes domain rules.
- When the slot is gone, B's request is rejected by business rules; the conflict was only the signal prompting B to re-evaluate.
- Per-Booking versions do not protect a shared slot if two separate Aggregates create bookings concurrently. You need an Aggregate owning the slot, a unique constraint, or an appropriate reservation/coordination mechanism.
- An idempotency key or unique request reference helps identify redelivered commands.
- `412` fits conditional requests such as `If-Match` no longer matching; `409` can be used for business state conflicts according to the API contract.

## Conclusion

Version-based optimistic locking detects when an operation is attempting to write based on stale state. On reading an Aggregate, the application keeps the version; on writing, the database accepts the update only if the version still matches and increments the version in the same operation. This protects concurrent updates within the exact consistency boundary represented by the version.

Detecting a conflict is only the first step. The application must roll back the failed transaction, load fresh state, and decide whether to retry, merge, ask the user for confirmation, or reject according to business rules. Retries must be bounded and must never blindly repeat external side effects. Finally, remember that a single Aggregate's version does not automatically protect invariants spanning multiple Aggregates; those cases require appropriate boundaries, constraints, or coordination mechanisms.

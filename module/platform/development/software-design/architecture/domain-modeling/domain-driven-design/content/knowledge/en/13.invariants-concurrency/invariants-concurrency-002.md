# Distinguishing Pre-Operation Checks from Write-Time Invariant Protection

In Domain-Driven Design (DDD), checking conditions before executing an action and protecting invariants at write time are two related activities that cannot substitute for one another. Pre-operation checks catch invalid requests early and provide clear feedback to users. Write-time protection preserves correctness even when multiple requests read the same state and concurrently attempt to modify it.

A check can hold true at read time yet become false before the data is written. Therefore, if a business rule must always hold under concurrent load, the system needs an atomic protection mechanism at the update boundary: optimistic locking, pessimistic locking, conditional update statements, or database constraints. In DDD, the Aggregate Root remains the place where domain rules are expressed and validated; the persistence mechanism protects those rules against contention and alternative write paths.

## 1. Two Checkpoints Serve Different Purposes

Distinguish between two questions:

- **Before the operation:** Given the state I am currently observing, does this request appear valid?
- **At write time:** Given the current authoritative state and competing updates, can the system safely accept this change?

Pre-operation checks typically include:

- Is the input data complete and properly formatted?
- Is the requested quantity greater than 0?
- Does the user have permission to perform the action?
- Is the order in a state that permits modification?
- Based on the data just read, is stock sufficient to fulfill the request?

Write-time protection focuses on keeping invariants unbroken during the update:

- Stock must never become negative even when multiple orders reserve simultaneously.
- A unique invoice number must never be issued to two invoices.
- An order must not be confirmed twice by two competing updates.
- A balance or limit must not be exceeded by two transactions consuming it concurrently.

These two layers complement each other. Pre-operation checks produce understandable error messages and avoid unnecessary work. Write-time mechanisms serve as the final arbiter for invariants that must hold when data is persisted.

## 2. How Do Pre-Operation Checks Help?

Pre-operation checks are typically based on data loaded from a repository or passed into an Aggregate Root behavior. They help detect errors early, produce clear domain messages, and avoid invoking downstream steps when preconditions already fail.

For example, when a user wants to reserve 3 items, the domain model may check:

```java
public void reserve(int quantity) {
    if (quantity <= 0) {
        throw new InvalidQuantity(quantity);
    }
    if (availableQuantity < quantity) {
        throw new InsufficientInventory();
    }

    availableQuantity -= quantity;
}
```

This snippet expresses two key rules: the requested quantity must be positive, and available quantity must be sufficient. If only one request acts on the Aggregate at a time, this check may suffice to protect in-memory state. In a multi-request system, however, two instances of `Inventory` can be loaded concurrently with the same stale value.

Pre-operation checks remain essential. They distinguish bad input from out-of-stock situations, help the UI render appropriate messages, and keep business rules close to the model. What must be understood is that the check result reflects only the snapshot that was read; it does not lock the data or guarantee that the state will remain unchanged at commit time.

## 3. Race Conditions: Valid Check, Invalid Write Outcome

Suppose the warehouse currently has 5 items available. Two customers simultaneously request to reserve 4 items. Both requests read a quantity of 5 and both pass the `availableQuantity >= 4` check.

**What happens when only checking and writing based on the read value**

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant DB as Inventory Store
    A->>DB: Read available = 5
    B->>DB: Read available = 5
    A->>A: Check 5 >= 4: valid
    B->>B: Check 5 >= 4: valid
    A->>DB: Write available = 1
    B->>DB: Write available = 1 (based on stale snapshot)
```

If both requests write the absolute value `1`, the system may record only one reservation even though it accepted both. If they decrement non-atomically or update separate records without adequate protection, total reserved quantity can exceed stock on hand. This is a form of **race condition**: the outcome depends on the ordering and timing of concurrent operations.

This problem is commonly known as **TOCTOU (Time Of Check to Time Of Use)**: a condition holds when checked, yet no longer holds when used or written. An ordinary transaction does not automatically eliminate this issue. Under isolation levels like Read Committed, two transactions can still read the same value before either writes.

## 4. Protecting Invariants Directly at Write Time

To keep stock non-negative, decrementing stock must be checked and updated as a single atomic action. The system must not split checking the condition and writing the outcome into two unprotected steps.

Common mechanisms:

| Mechanism | How it protects | Best suited when |
| --- | --- | --- |
| Optimistic locking | Writes only if the version has not changed | Conflicts are relatively rare, and detecting/handling conflicts is desired |
| Pessimistic locking | Locks the record or resource before reading and modifying | Conflicts are frequent and updates must be serialized |
| Conditional update | A single write statement succeeds only if the condition still holds | The rule can be expressed as an atomic update predicate |
| Database constraint | The database rejects violating data | The invariant can be expressed via unique, check, foreign key, or suitable constraints |

No single mechanism fits every situation. Choose based on the type of invariant, data scope, conflict frequency, and user experience requirements.

## 5. Optimistic Locking: Detecting Modified Data

Optimistic locking assumes conflicts happen infrequently. When reading the Aggregate, the system retains its version. When writing, the system updates only if the version in the database still matches the version that was read. If another transaction wrote first, the current update fails rather than overwriting newer data.

Example with JPA:

```java
@Entity
public class Inventory {
    @Id
    private UUID id;

    @Version
    private long version;

    @Column(nullable = false)
    private int availableQuantity;

    public void reserve(int quantity) {
        if (quantity <= 0) {
            throw new InvalidQuantity(quantity);
        }
        if (availableQuantity < quantity) {
            throw new InsufficientInventory();
        }
        availableQuantity -= quantity;
    }
}
```

The application service loads the Aggregate, invokes domain behavior, and persists within a transaction:

```java
@Transactional
public void reserve(InventoryId id, int quantity) {
    Inventory inventory = repository.findById(id.value())
        .orElseThrow(() -> new InventoryNotFound(id));

    inventory.reserve(quantity);
    // JPA detects changes and writes on flush/commit.
}
```

With `@Version`, the ORM typically generates a conditional update statement similar to:

```sql
UPDATE inventory
SET available_quantity = ?, version = version + 1
WHERE id = ? AND version = ?;
```

If another transaction has incremented the version, the update statement matches zero rows and the ORM raises an optimistic locking failure. One transaction succeeds; the other must roll back.

Crucially, after a conflict, you must not simply replay the write statement with stale data. Reload the Aggregate in a new transaction, re-run the business checks, and decide whether the request is still valid. In the inventory example, the second request—after re-reading a quantity of 1—will receive `InsufficientInventory`.

In JPA, the exception may surface only at flush or commit time, not necessarily at the line calling `save`. Therefore, catching the error and retrying must sit outside the rolled-back transaction, typically in a retry coordinator with a bounded attempt limit. Never continue using a persistence context that has entered a rollback state.

Optimistic locking prevents lost updates on an Aggregate with a managed version. It does not automatically solve invariants spanning multiple Aggregates or multiple rows not governed by that same version.

## 6. Conditional Update: Checking and Writing in One Statement

For a straightforward rule like decrementing stock when enough units remain, you can use a conditional update statement:

```sql
UPDATE inventory
SET available_quantity = available_quantity - ?
WHERE id = ?
  AND available_quantity >= ?;
```

Before executing the statement, the application still checks `quantity > 0` to return a clear input error. The update statement decrements the quantity only if sufficient stock remains at the moment the database performs the update.

The application checks the number of affected rows:

```java
if (quantity <= 0) {
    throw new InvalidQuantity(quantity);
}

int updated = jdbcTemplate.update(sql, quantity, inventoryId, quantity);

if (updated == 0) {
    throw new InsufficientInventory();
}
```

If two requests simultaneously reserve 4 items out of 5, one statement decrements successfully, leaving 1. The second statement evaluates the predicate against the current value, no longer matches, and updates 0 rows. The database has performed both check and update as an atomic write. A result of 0 rows may mean either the warehouse record was not found or stock was insufficient; if the business needs to distinguish those two cases, the application can re-read the state to classify the outcome, while keeping the reservation decision anchored to the atomic update.

Conditional updates are particularly useful when the behavior can be expressed concisely in a single statement. However, if the Aggregate has multiple rules to coordinate or must emit domain events with full domain state, consider how to keep the model and persistence consistent. A direct SQL statement should not silently bypass behaviors that the Aggregate Root is responsible for enforcing.

## 7. Pessimistic Locking: Serializing Updates

Pessimistic locking locks a resource before reading and modifying it. For example, a transaction can read an inventory row using `SELECT ... FOR UPDATE` so other transactions must wait when attempting to lock the same row.

```sql
SELECT available_quantity
FROM inventory
WHERE id = :inventory_id
FOR UPDATE;
```

While holding the lock, the transaction checks the quantity and updates it. Once the transaction commits or rolls back, the lock is released. The next request can then proceed and observe the updated state.

Pessimistic locking can suit hot resources with frequent contention, but keep these points in mind:

- Keep transactions short; never call external APIs or wait for user input while holding a lock.
- Lock rows in a consistent order when multiple rows are needed to reduce deadlock risk.
- Configure timeouts and handle lock acquisition failures.
- Lock only the minimal scope required to avoid degrading throughput.
- Understand the locking and isolation behavior of the specific database management system in use.

Pessimistic locking does not replace business validation. After acquiring the lock, the Root must still check conditions and reject invalid actions.

## 8. Database Constraints as the Final Line of Defense

Certain invariants can and should be enforced directly in the schema so that all write paths must comply, including batch jobs, administrative scripts, or other applications.

Examples:

```sql
ALTER TABLE inventory
ADD CONSTRAINT ck_inventory_available_non_negative
CHECK (available_quantity >= 0);

ALTER TABLE invoice
ADD CONSTRAINT uq_invoice_number
UNIQUE (invoice_number);
```

`CHECK` prevents negative stock; `UNIQUE` prevents two records from sharing the same invoice number. The database can enforce these constraints reliably under contention.

However, database constraints do not replace the domain model:

- Constraints usually express data-level conditions rather than full business meaning.
- A `CHECK` constraint typically applies to a single row; invariants aggregated across multiple rows require a different design.
- Constraint violation messages are technical and must be mapped to appropriate business outcomes.
- Some rules require data or decisions from outside the database.

Keep validation in Value Objects and Aggregate Roots so the codebase expresses domain semantics. Use constraints to safeguard conditions enforceable at the storage layer, especially against write paths outside the main application flow.

## 9. Transactions Alone Do Not Automatically Solve Every Race Condition

Transactions group operations into an atomic commit or rollback unit. However, simply opening a transaction does not make every read-then-write sequence safe under contention.

For example, two transactions running at Read Committed can both read `available_quantity = 5`, both verify that requesting 4 is valid, and then overwrite each other. Isolation levels, SQL statements, locks, and constraints determine how competing operations are handled.

Some databases provide a `Serializable` isolation level so that transaction results are equivalent to a serial execution order. When conflicts arise, the database may abort one transaction for the application to retry. This is a strong guarantee, though it can increase overhead, abort rates, and retry requirements. Always verify the specific behavior of your database rather than assuming identically named isolation levels behave the same across engines.

## 10. Aggregate Root Checks Rules, Write Mechanism Protects Against Contention

In DDD, the Aggregate Root is where Aggregate behaviors and invariants are executed. When a command arrives, the application service loads the Root, invokes the domain method, and saves the Aggregate within a transaction.

Two layers of responsibility must work together:

1. **Domain model:** validates request semantics, current state, and business rules; returns clear outcomes such as `InsufficientInventory` or `OrderCannotBeConfirmed`.
2. **Write-time consistency mechanism:** protects updates against contention via versioning, locking, conditional updates, or constraints; detects conflicts and prevents invalid overwrites.

With only the first layer, two requests can pass checks on stale snapshots simultaneously. With only the second layer, the database may reject bad data, yet the domain model cannot explain why the action was invalid or what the user should do next.

For example, the Root can check `availableQuantity >= quantity` to raise a clear business error. The repository uses optimistic locking to guard the version. The schema enforces `CHECK (available_quantity >= 0)` to block negative quantities if another write path bypasses the application. All three mechanisms play distinct, complementary roles.

## 11. When an Invariant Spans Multiple Aggregates

Aggregates are normally designed so that invariants requiring immediate consistency sit within the same consistency boundary. If a rule spans multiple Aggregates, checking each Root individually may not be enough.

For instance, suppose a customer has a total credit limit of 100 million VND and multiple orders are processed concurrently. Each order individually may see sufficient remaining credit, yet the combined total of accepted orders can exceed the limit.

Possible approaches include:

- Modeling a dedicated credit-limit Aggregate or resource to serialize credit allocation.
- Performing an atomic credit reservation operation before confirming orders.
- Using a conditional update on the credit-limit record so credit is allocated only when sufficient balance remains.
- If the business permits eventual consistency, using a coordination workflow and compensating actions when aggregation detects an over-limit condition.

Avoid opening a long-running distributed transaction just to force every Aggregate into synchronous lockstep. Identify the level of consistency the business truly requires, the boundary that owns the rule, and how to recover when a step fails.

## 12. Retries Must Reload and Re-Evaluate Business Rules

When encountering an optimistic lock exception, deadlock, or serialization failure, the application may need to retry. A genuine retry, however, does not mean re-issuing the exact same write statement against stale data.

A safe retry typically involves:

1. Rolling back the failed transaction.
2. Starting a new transaction and loading the current state.
3. Re-checking preconditions and invariants against the fresh data.
4. Re-executing the domain behavior if still valid.
5. Persisting with the same concurrency mechanism.
6. Stopping after a bounded number of attempts and returning a handleable outcome if conflicts persist.

Do not blindly retry business errors such as insufficient stock, locked accounts, or expired quotes. Those failures require the user or business workflow to adjust the input. For commands that may be re-delivered by a message broker or client, use an idempotency key to avoid executing the same intent twice.

If the operation triggers external side effects such as charging a card or sending an email, never execute those side effects before knowing the Aggregate write transaction succeeded. You can use the transactional outbox pattern to persist outgoing events within the same transaction, letting a separate worker publish messages and handle redelivery safely.

## 13. Distinguishing Failure Types for Proper Responses

Not every write failure means the same thing. Distinguish among them:

| Failure type | Example | Typical handling |
| --- | --- | --- |
| Input validation | Quantity is 0 | Return input error, ask caller to fix data |
| Business rule violation | Canceled order cannot be confirmed | Return business outcome, do not auto-retry |
| Concurrency conflict | Version has changed | Roll back, reload, re-evaluate, and optionally retry |
| Constraint violation | Duplicate invoice number | Map constraint to a domain error or resolve identifier conflict |
| Infrastructure failure | Database timeout or connection drop | Classify commit uncertainty, apply controlled retry and idempotency |

A commit timeout can leave the client in an uncertain state: the transaction may have committed even though the response was lost. For critical operations, use a command ID or idempotency key and provide a way to query the outcome rather than assuming a timeout means rollback.

## 14. End-to-End Example: Safe Inventory Reservation

A reservation flow can be designed as follows:

```mermaid
sequenceDiagram
    participant Client
    participant App as Application Service
    participant Root as Inventory Aggregate
    participant DB as Database
    Client->>App: ReserveInventory(id, quantity, commandId)
    App->>App: Validate input and idempotency key
    App->>DB: Load Inventory + version
    DB-->>App: Current snapshot
    App->>Root: reserve(quantity)
    Root->>Root: Check quantity > 0 and sufficient stock
    Root-->>App: Mutate state in memory
    App->>DB: UPDATE with version/condition
    alt Write succeeds
        DB-->>App: Commit
        App-->>Client: Reservation accepted
    else Conflict or insufficient stock
        DB-->>App: Conflict / 0 rows updated
        App-->>Client: Reload and re-evaluate or report out of stock
    end
```

In practice, the concrete implementation depends on whether you use an ORM, raw SQL, or another persistence technology. Regardless of the choice, the result must ensure two requests cannot both consume more stock than is currently available.

## 15. Write-Time Invariant Protection Checklist

Before shipping a critical write operation to production, ask yourself:

- Which business rules must always hold after the write completes?
- Which snapshot are pre-operation checks based on, and could that snapshot be stale?
- Could two concurrent requests pass the pre-check at the same time?
- Which mechanism protects the update: version, lock, conditional update, or constraint?
- Does the transaction cover the exact Aggregate and operations that must be consistent?
- When a write fails due to conflict, does the system reload and re-run business checks?
- Are retries bounded and do they distinguish business errors from technical errors?
- Are commands and side effects idempotent when messages are redelivered?
- Are non-application write paths constrained by appropriate database constraints?
- Does the invariant span multiple Aggregates and require a dedicated coordination model?

## 16. Core Principles to Remember

Pre-operation checks catch invalid requests against observed state and produce clear feedback. They do not lock state, prevent other requests from modifying data, or guarantee that conditions still hold at write time.

To protect invariants under concurrent load, keep rules in the domain model and use an appropriate atomic write mechanism: optimistic locking, pessimistic locking, conditional updates, or database constraints. On conflict, roll back, reload state, and re-evaluate business rules before retrying. Designing both checkpoints properly keeps the system both responsive to users and consistent when multiple processes run concurrently.

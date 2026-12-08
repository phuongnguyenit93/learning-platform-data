# Optimistic Locking Versions and Translating Persistence Errors into Appropriate Outcomes

In Domain-Driven Design (DDD), the Aggregate Root protects business invariants, while the Repository and persistence layer handle storing the Aggregate consistently. When multiple requests concurrently read and update the same Aggregate, checking rules in memory alone is not enough: two requests can both operate on a stale snapshot and overwrite each other's changes.

**Optimistic locking** detects that situation using a version value. On write, the system accepts the update only if the version in the database still matches the version the request read. If a competing update occurred, the operation fails and the application must decide whether to reload, retry, or return a conflict outcome. Errors from the ORM and database must be translated into appropriate outcomes at the application boundary; users or consumers should not depend on exceptions, SQL, or table names.

## 1. Why Control Concurrent Updates?

Suppose an `Inventory` Aggregate has 10 available units. Two requests read the quantity 10 at the same time:

- Request A wants to reserve 7 units.
- Request B wants to reserve 6 units.

Both succeed when checking against the data they read. If the system overwrites the remaining quantity based on stale snapshots, one update may be lost or more units may be reserved than actually exist.

This is the **lost update** or race condition problem. Transactions group operations into a commit/rollback unit, yet isolation levels and write conditions determine whether concurrent read-modify-write operations are safe.

Optimistic locking fits when conflicts can occur but are not frequent enough to justify locking on every read. The system lets multiple requests read concurrently and detects conflicts at write time.

## 2. How Does Versioning Work?

Each record or Aggregate carries a version. When loaded, the application keeps the read version. When saving, the ORM issues a conditional update matching both the ID and the old version while incrementing to the new version.

For example, initial data:

| id | available_quantity | version |
| --- | ---: | ---: |
| `INV-01` | 10 | 4 |

Two transactions both read version `4`. Transaction A updates successfully, reducing stock to 3 and incrementing version to `5`. Transaction B still holds version `4`, so its update no longer matches the current row and is rejected.

```mermaid
sequenceDiagram
    participant A as Transaction A
    participant B as Transaction B
    participant DB as Database
    A->>DB: Read quantity=10, version=4
    B->>DB: Read quantity=10, version=4
    A->>A: reserve(7)
    B->>B: reserve(6)
    A->>DB: UPDATE ... WHERE version=4
    DB-->>A: 1 row updated, version=5
    B->>DB: UPDATE ... WHERE version=4
    DB-->>B: 0 rows updated
    Note over B: Optimistic lock conflict; transaction rolls back
```

The purpose of a version is to detect that data changed since it was read. It does not decide on its own whether request B should be accepted, retried, or rejected with a conflict; that is the application layer's decision based on command semantics.

## 3. Using `@Version` in JPA

JPA supports optimistic locking via the `@Version` annotation. The version attribute can be a numeric type or a timestamp type supported by the provider. Numeric types are usually easier to track and avoid depending on timestamp precision.

```java
@Entity
@Table(name = "inventory")
public class Inventory {
    @Id
    private UUID id;

    @Version
    private long version;

    @Column(nullable = false)
    private int availableQuantity;

    protected Inventory() {
        // For JPA.
    }

    public void reserve(int quantity) {
        if (quantity <= 0) {
            throw new InvalidQuantity(quantity);
        }
        if (availableQuantity < quantity) {
            throw new InsufficientInventory();
        }
        availableQuantity -= quantity;
    }

    public long version() {
        return version;
    }
}
```

In this example, `Inventory` serves as both Aggregate Root and JPA entity for conciseness. A design that separates the domain model and persistence model uses the exact same mechanism: the persistence adapter manages the version and translates ORM conflicts into outcomes at the repository/application boundary.

When an entity is managed in a persistence context, the JPA provider tracks changes and checks the version on update. For detached entities or merge operations, the provider must still enforce versioning per JPA rules; the application must understand entity lifecycles and never set the version manually like an ordinary data field.

## 4. Conditional Update Statements

An equivalent SQL statement typically looks like:

```sql
UPDATE inventory
SET available_quantity = ?,
    version = version + 1
WHERE id = ?
  AND version = ?;
```

If no other transaction updated the version, one row is modified. If the version has already advanced, zero rows match the condition. The ORM detects the unexpected affected-row count and throws an optimistic locking error.

Applications should not rewrite the version manually in ordinary update statements or omit the version condition to "get past" errors. Doing so disables lost-update detection.

## 5. Conflicts Can Surface at Flush or Commit

An easily overlooked detail is that `save()` or a repository method call is not necessarily when the database executes the `UPDATE` statement.

In JPA, changes may remain buffered in the persistence context and synchronize to the database only when:

- The application calls `EntityManager.flush()`.
- A query requires a flush according to the flush mode.
- The transaction commits and the provider performs an automatic flush.

Thus, a service method can execute its entire body without detecting a conflict. The error surfaces only when the transaction interceptor commits after the method returns.

```java
@Transactional
public void updateInventory(InventoryId id, int quantity) {
    Inventory inventory = repository.findById(id.value())
        .orElseThrow(() -> new InventoryNotFound(id));

    inventory.reserve(quantity);
    // Optimistic lock may be detected only on flush/commit.
}
```

Catching exceptions inside the method above may miss errors occurring after the method returns. Place error translation at the boundary wrapping the entire transaction, where commit has completed or failed.

## 6. Distinguishing Version Conflicts from Business Errors

The two error types carry different meanings:

- **Business error:** given the state read, the action is not permitted. For example, requested quantity exceeds stock, the order is already cancelled, or the user lacks permission.
- **Concurrency conflict:** the action appeared valid on the snapshot read, yet another transaction modified the data before write time.

For instance, if `availableQuantity` is 2 and a command requests reserving 5, `Inventory.reserve()` should yield the business outcome `InsufficientInventory`. If quantity was 10 when read yet another transaction reduced it to 2 before save, optimistic locking detects a conflict. The application can reload and re-evaluate; the fresh evaluation will conclude stock is insufficient.

Do not convert every optimistic lock error into `InsufficientInventory`. Another attribute might have changed, or the request might simply need a retry. Reload state and apply domain rules to determine the outcome.

## 7. Concurrent Updates and Stale Data from the UI

Optimistic locking inside a transaction protects the window from when the server loads the Aggregate to when it writes. A different case arises when a user opens a form, keeps data open for several minutes, and submits after someone else already updated it.

If the handler simply loads the latest version upon receiving the request and overwrites all fields with old values from the form, `@Version` may not detect that the user submitted data based on a stale snapshot: the server read the fresh version.

For updates based on data the user viewed, commands should carry `expectedVersion` or the ETag read earlier:

```java
public record ChangeShippingAddress(
    OrderId orderId,
    long expectedVersion,
    ShippingAddress newAddress
) {}
```

The application service compares the expected version against the current version before applying changes. If they do not match, return a stale-data outcome so the user reloads or merges changes. After that check, `@Version` is still required to guard the window between the current load and the write.

These two protection layers address two different time windows:

1. `expectedVersion` protects intent based on the snapshot the client viewed.
2. JPA `@Version` protects concurrent updates between when the server loads and saves the Aggregate.

## 8. Optimistic Locking with Aggregates Having Child Entities

If an invariant spans multiple objects inside an Aggregate, all changes capable of affecting that invariant must be covered by an appropriate concurrency mechanism.

For example, `Order` is the Aggregate Root containing multiple `OrderLine` items. Two transactions may modify different lines simultaneously while both affecting the total amount or line-count limit. If only a child table is versioned, or only the root's version is checked while the write does not bump the root version, the system may miss certain conflicts.

In JPA, do not assume every change in a collection or child Entity automatically bumps the Root's version the way you expect. Behavior depends on mapping, ownership, and provider. Test your actual mapping and consider forcing a Root version increment when an operation affects an Aggregate-level invariant, for example:

```java
entityManager.lock(orderEntity, LockModeType.OPTIMISTIC_FORCE_INCREMENT);
```

`OPTIMISTIC_FORCE_INCREMENT` requests incrementing the locked entity's version. This can be used when all changes related to the Aggregate must contend on the same version token. In other models, you can version the participating records appropriately or choose tighter Aggregate boundaries.

## 9. When Should You Retry?

Retrying fits commands whose semantics allow re-evaluation on fresh state. For instance, "reserve 1 item if in stock" can be retried after reloading inventory.

Retrying is usually inappropriate when:

- The user is editing a form based on a stale version and needs to review new data.
- Business rules already rejected the command.
- The command triggers non-idempotent side effects such as charging a card or sending an email without safeguards.
- Continuous conflicts indicate a hotspot in the design or an overly contended Aggregate.

A safe retry policy should have a bounded attempt limit, backoff with jitter where appropriate, and always rerun the entire read and business check inside a fresh transaction. Never retry on a rolled-back persistence context or transaction.

## 10. Example Retry Using `TransactionTemplate`

In Spring, `TransactionTemplate.execute()` wraps both execution and transaction commit. When optimistic locking occurs at commit, the exception is thrown out of `execute()`, where a retry loop can catch it.

```java
public final class ReserveInventoryHandler {
    private static final int MAX_ATTEMPTS = 3;

    private final TransactionTemplate transactionTemplate;
    private final InventoryRepository repository;

    public ReserveInventoryHandler(
        TransactionTemplate transactionTemplate,
        InventoryRepository repository
    ) {
        this.transactionTemplate = transactionTemplate;
        this.repository = repository;
    }

    public ReservationResult handle(ReserveInventory command) {
        for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
            try {
                return transactionTemplate.execute(status -> {
                    Inventory inventory = repository.findById(command.inventoryId())
                        .orElseThrow(() -> new InventoryNotFound(command.inventoryId()));

                    inventory.reserve(command.quantity());
                    return new ReservationResult.Accepted(command.inventoryId());
                });
            } catch (OptimisticLockingFailureException conflict) {
                if (attempt == MAX_ATTEMPTS) {
                    return new ReservationResult.Conflict();
                }
                pauseBeforeRetry(attempt);
            }
        }
        throw new IllegalStateException("Unreachable retry state");
    }
}
```

This example follows Spring and assumes the repository returns entities managed in the transaction. `pauseBeforeRetry()` is an illustrative helper for bounded backoff; its implementation depends on the application's retry policy. `TransactionTemplate.execute()` completes commit before returning, so concurrency exceptions at flush/commit are caught outside the transaction. Each iteration starts a new transaction and loads fresh data.

Do not place a retry loop inside a single `@Transactional` method and continue using the failed entity. After an optimistic lock exception, the current transaction has usually rolled back or been marked rollback-only; the persistence context is no longer valid to continue processing.

The example above only retries optimistic lock errors. Deadlocks or serialization failures may be retried under a separate policy if the database and command semantics allow. Business errors such as `InsufficientInventory` must not be automatically retried.

## 11. Translating Persistence Errors into Outcomes at the Application Boundary

The domain model should not depend on `OptimisticLockException`, `ConstraintViolationException`, or Hibernate-specific exceptions. Those errors belong to persistence. The application layer must translate them into meaningful outcomes for callers.

A result contract can use a sealed interface or equivalent result type:

```java
public sealed interface ReservationResult {
    record Accepted(InventoryId inventoryId) implements ReservationResult {}
    record Rejected(String reason) implements ReservationResult {}
    record Conflict() implements ReservationResult {}
    record TemporarilyUnavailable() implements ReservationResult {}
}
```

Mapping examples:

| Error or Scenario | Application Meaning | Appropriate Outcome |
| --- | --- | --- |
| Aggregate not found | Object does not exist within requested scope | `NotFound` or equivalent outcome |
| Domain rule rejects | Action invalid under business rules | `Rejected` with a stable reason code |
| Optimistic lock conflict | Data changed since snapshot | `Conflict` or bounded retry |
| Stale `expectedVersion` | Client is editing stale data | Prompt to reload/merge |
| Known unique constraint | A unique business value is already taken | `AlreadyExists` or `Conflict` |
| Database temporarily unavailable | Operation cannot complete due to infrastructure | `TemporarilyUnavailable` |
| Uncertain commit outcome | Client does not know whether operation committed | Look up by idempotency key or command ID |

Do not convert every `DataIntegrityViolationException` into `AlreadyExists`. It might be a foreign key, check constraint, not-null, or unique constraint error. Only map it when you can identify the specific constraint and its corresponding business meaning.

## 12. Placing Error Translation at the Right Transaction Boundary

Because errors can occur at flush or commit, error translation must wrap the entire transaction. You can use:

- `TransactionTemplate` with `try/catch` outside `execute()`.
- A non-`@Transactional` application facade calling another bean annotated with `@Transactional`, catching exceptions after the proxy finishes the transaction.
- A dedicated transaction manager or adapter translating persistence exceptions into application error types.

Example separating beans:

```java
@Service
public class UpdateOrderTransaction {
    private final OrderRepository repository;

    public UpdateOrderTransaction(OrderRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void execute(ChangeOrder command) {
        Order order = repository.findById(command.orderId())
            .orElseThrow(() -> new OrderNotFound(command.orderId()));
        order.apply(command);
    }
}

@Service
public class UpdateOrderHandler {
    private final UpdateOrderTransaction transaction;

    public UpdateOrderHandler(UpdateOrderTransaction transaction) {
        this.transaction = transaction;
    }

    public UpdateOrderResult handle(ChangeOrder command) {
        try {
            transaction.execute(command);
            return UpdateOrderResult.updated();
        } catch (OptimisticLockingFailureException conflict) {
            return UpdateOrderResult.conflict();
        }
    }
}
```

Two separate classes ensure calls pass through Spring's transaction proxy. Calling `this.execute()` within the same bean can bypass the proxy depending on proxy-based transaction management mechanics. In practice, define explicit transaction boundaries and ensure exceptions are caught after commit/rollback completes.

## 13. Mapping Application Outcomes to HTTP/APIs

Application results should not contain HTTP status codes or ORM details. API adapters map application outcomes to the appropriate protocol.

Common examples:

| Application Outcome | Possible HTTP Status | What Caller Should Do |
| --- | ---: | --- |
| Updated | `200` or `204` | Show success |
| Not found | `404` | Verify identifier or redirect |
| Business rejection | `409` or `422` per API semantics | Display reason and request proper action |
| Concurrency conflict | `409` | Reload or merge changes |
| `If-Match` no longer valid | `412` | Fetch fresh representation and resubmit conditionally |
| Temporary infrastructure failure | `503` | Retry later per client policy |

If the API uses HTTP conditional requests, ETag can represent the version. Clients send `If-Match` when updating; if the representation changed, the server returns `412 Precondition Failed`. Without precondition headers, `409 Conflict` commonly expresses a resource-level update conflict.

This mapping is a reference guide, not a fixed rule for every API. API contracts should establish consistent status codes, error payloads, and retry capabilities.

## 14. Distinguishing Transient Failures from Uncertain Commit Outcomes

Not every connection error means the transaction failed to commit. For example, the database may have committed while the connection dropped before the client received the response. The caller then does not know whether the operation succeeded or failed.

For commands with significant consequences, use a unique `commandId` or idempotency key. The server stores the processing outcome of that key within the same appropriate consistency mechanism. When the client resends the same key, the server can return the recorded outcome instead of executing side effects a second time.

Typical flow:

1. Client sends command with an idempotency key.
2. Application checks whether the key was already processed.
3. Inside the transaction, update the Aggregate and persist the command outcome/outbox appropriately.
4. If the client times out, it resends the same key.
5. Server looks up the stored outcome and returns it without repeating the operation.

Never retry a charge, invoice issuance, or payout command solely because the client timed out. Look up the outcome by key or transaction ID first. For external integrations, transactional outbox and consumer/provider idempotency enable safe handling of duplicate messages.

## 15. Versions and Domain Events

When an Aggregate mutates and raises Domain Events, saving the new state and recording events must stay consistent. If saving the Aggregate succeeds yet publishing the event fails, consumers never learn the change occurred. If the event publishes first and the transaction rolls back, consumers receive a fact that never committed.

Transactional outbox typically solves this by persisting Aggregate updates and an outbox record in the same transaction. A separate publisher reads the outbox and dispatches messages. Events may be delivered multiple times, so consumers need idempotency.

Aggregate versions are also useful for event ordering. Events can carry `aggregateId` and `aggregateVersion` so consumers recognize duplicates, stale events, or out-of-order arrivals. Timestamps alone do not guarantee causal ordering across machines.

If a modification occurs only in a child Entity, ensure the version protecting the Aggregate and event ordering increments consistently. Do not assume every ORM automatically increments the Root version for all collection changes; test the mapping and provider.

## 16. Optimistic Locking Does Not Protect Every Kind of Invariant

An Aggregate's version only detects competing updates on that versioned resource. It does not automatically protect:

- An invariant spanning multiple different Aggregates.
- Two independent rows not updated through a shared version token.
- A write operation bypassing the repository and skipping version checks.
- Side effects outside the database, such as calling a payment gateway or sending emails.
- A client submitting stale data when the server only loads the latest version and does not check `expectedVersion`.

For invariants crossing multiple Aggregates, consider placing the rule under one Aggregate, using conditional updates, reservations, appropriate locks, or orchestrated workflows with compensation. Never add `@Version` to one entity and assume the entire system is safe.

## 17. Common Mistakes

**Assuming `@Transactional` prevents lost updates.** Transactions do not automatically make read-modify-write sequences safe. Versions, locks, conditional updates, or suitable isolation are required.

**Catching errors inside the method body before commit.** Optimistic locking can surface only when the transaction interceptor flushes/commits. Translate errors at the boundary surrounding the transaction.

**Retrying inside a rolled-back transaction.** The persistence context may no longer be usable. Each retry must start a new transaction and load a fresh Aggregate.

**Retrying all error types.** Business errors will not vanish on retry. Only retry bounded concurrency/transient errors aligned with command semantics.

**Failing to distinguish stale clients from write-time conflicts.** `@Version` does not replace `expectedVersion` or ETag when operations rely on a snapshot the user viewed earlier.

**Translating every database exception into a conflict.** Data errors, timeouts, connection drops, and constraint violations mean different things. Classify by cause and known constraints.

**Letting ORM exceptions leak into the domain model or API.** The domain model should use business rules and outcomes; adapters/application translate persistence errors into stable contracts.

**Overlooking child Entity changes.** Ensure the version token truly covers every modification tied to Aggregate invariants.

**Retrying non-idempotent side effects.** Timeouts do not prove an operation did not occur. Use idempotency keys and outcome lookup mechanisms.

## 18. Process for Designing and Handling Optimistic Locking

1. **Identify invariants to protect:** select Aggregates and data vulnerable to competing updates.
2. **Place versions properly:** version the Root or invariant-owning resource; ensure related child Entity updates are covered.
3. **Load and mutate via the Root:** verify business rules before mutating in memory.
4. **Save within a transaction:** let the ORM or repository verify the version on flush/commit.
5. **Place the exception boundary outside the transaction:** catch errors after commit/rollback finishes.
6. **Classify errors:** separate business rejections, optimistic conflicts, stale clients, constraint violations, and infrastructure failures.
7. **Decide on retries:** retry only appropriate commands; use a fresh transaction, reload, and re-evaluate each time.
8. **Guard duplicate commands:** use idempotency keys for commands and side effects that may be resent.
9. **Return stable outcomes:** application results contain no ORM exceptions; API adapters map them to HTTP or message contracts.
10. **Test concurrency:** verify one of two conflicting updates fails, no data is lost, and returned outcomes are meaningful.

## 19. Review Checklist

- Which Aggregate owns the invariant being protected?
- Is the version checked in the write statement?
- Do all modifications affecting the invariant advance the appropriate version token?
- Are stale clients distinguished from in-transaction conflicts?
- Are flush/commit errors caught at the proper transaction boundary?
- Do retries start a fresh transaction and reload data?
- Are retries bounded and separated between business errors and transient errors?
- Do database constraints guard critical data conditions as the final layer?
- Are application results stable and free of leaked SQL/ORM exceptions?
- Does the API provide proper error codes and guidance for conflict/precondition failures?
- Do commands with side effects have idempotency keys or outcome lookup?
- Are Domain Events and outbox records persisted consistently alongside Aggregate updates?

## 20. Key Principles to Remember

Optimistic locking uses a version to detect that an Aggregate has changed since it was read. JPA `@Version` typically accomplishes this via conditional update statements; conflicts may appear only at flush or commit. For operations based on data a user previously viewed, add `expectedVersion` or ETag to detect stale snapshots before applying updates.

When persistence fails, translate errors into appropriate outcomes at the application boundary: business errors are explained in domain terms, concurrency conflicts can be retried or prompt reloading, infrastructure failures are treated as transient conditions, and uncertain commit outcomes require idempotency/lookup. Retries must use a new transaction and re-evaluate against fresh data. This design preserves Aggregate consistency while keeping application contracts clear and stable.

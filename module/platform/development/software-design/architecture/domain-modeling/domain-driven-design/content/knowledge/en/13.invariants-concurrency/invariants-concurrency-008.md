# Analyzing Booking, Inventory, and Credit Limit Scenarios Under Concurrent Requests

In business systems, a rule may hold when requests are processed individually yet break when multiple requests arrive simultaneously. Two customers booking the last available seat, two orders deducting the last item in stock, or two transactions drawing against the remaining credit limit are classic scenarios.

Domain-Driven Design (DDD) requires the domain model to express and enforce **invariants**. Under concurrency, simply writing checks inside an entity is not enough: two transactions can read the same valid state and both proceed with decisions. The domain model must be combined with aggregate boundaries, transactions, locking or atomic updates, and database constraints to keep invariants true under real load.

This lesson analyzes three common examples: capacity-limited booking, finite-quantity inventory, and accounts with credit limits. Through them, we examine how to identify invariants, locate contention points, pick concurrency mechanisms, and handle retries, timeouts, or multi-service coordination.

## 1. Business Invariants in a Concurrent Environment

An **invariant** is a condition that must always hold for valid business state. An operation should be accepted only if the post-operation state still satisfies all relevant invariants.

Examples:

| Business area | Invariant to protect |
|---|---|
| Booking | Held and confirmed seats must not exceed capacity |
| Inventory | Sellable quantity is non-negative; total reserved does not exceed allocatable stock |
| Credit limit | Total exposure computed per policy does not exceed granted limit |
| Specific seat | A seat in a showing may be assigned to at most one valid booking |
| Order placement | A single business request is not recorded as multiple transactions on retry |

Invariants differ from input validation. Checking `quantity > 0` is basic validation; checking "after subtracting the quantity, stock remains non-negative" is an invariant that must be protected against concurrent updates.

### 1.1. Why ordinary checks can fail

Suppose a meeting room has only one seat left. Two requests A and B arrive nearly simultaneously. Both transactions execute:

1. Read remaining seats: `1`.
2. Check `remaining >= 1`: true.
3. Create booking.
4. Write remaining seats as `0`.

Without proper synchronization, both requests can succeed while the system records only one seat deducted. Both customers receive confirmations for the exact same seat.

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant DB as Database
    A->>DB: Read remaining = 1
    B->>DB: Read remaining = 1
    A->>A: Check 1 >= 1
    B->>B: Check 1 >= 1
    A->>DB: Create booking A, write remaining = 0
    B->>DB: Create booking B, write remaining = 0
    Note over A,DB: Both may be confirmed even though only one seat exists
```

This is a **race condition**. The outcome depends on the interleaving order of operations. Each transaction may be valid in isolation, yet their combination produces an invalid state.

### 1.2. Distinguishing concurrency phenomena

| Phenomenon | Description | Possible consequence |
|---|---|---|
| Lost update | Two transactions read a value, compute independently, and the later write overwrites the earlier write | One change is lost |
| Write skew | Two transactions read related data and write different rows, breaking a global invariant | Each individual row looks valid while overall state is invalid |
| Duplicate request | Client resends the same request due to timeout or missing response | Creates two bookings or charges twice |
| Double booking | Two requests claim the same resource or slot | Oversells capacity or assigns the same seat twice |
| Overselling | Multiple orders consume the last remaining inventory units | Negative stock or inability to fulfill orders |

Not every problem is solved with the same type of lock. First determine where the invariant lives, which data transactions contend over, and what consistency level the system requires.

## 2. Identifying Invariant Ownership with Aggregates

In DDD, an **Aggregate** is the consistency boundary for a group of domain objects; the **Aggregate Root** is the primary entry point for mutating that group's state. Invariants requiring immediate enforcement within an aggregate must be checked through the root's behavior.

Examples of potential aggregates:

| Aggregate Root | Scope of state protected | Example invariant |
|---|---|---|
| `EventSession` or `RoomSlot` | Capacity and reserved seats of a session/event/room | Reserved seats do not exceed capacity |
| `InventoryItem` or `StockBalance` | Stock quantity for one SKU at one warehouse | Available quantity is non-negative |
| `CreditAccount` | Credit limit and current credit exposure of a customer | Exposure does not exceed credit limit |

These are illustrative modeling choices. Actual aggregates depend on how the enterprise defines resources, warehouses, stock units, customers, and credit policies.

### 2.1. Invariants within one aggregate

If all changes affecting an invariant pass through the same aggregate root, the system can protect state with one transaction and one concurrency mechanism tied to that root. For instance, a `CreditAccount` can own `creditLimit` and `usedAmount`; every credit reservation must be serialized on that account.

Do not let multiple use cases read and update aggregate fields independently. If a controller, a batch job, and a message consumer can all modify `availableQuantity` directly, the invariant ends up depending on every caller remembering to check it.

### 2.2. Invariants spanning multiple aggregates

A rule may involve multiple aggregates. For example, confirming an order requires reserving warehouse stock, reserving credit limit, and confirming a delivery booking. Do not lump everything into a single giant aggregate by default just to get one transaction. Large aggregates increase contention, loading overhead, and change scope.

Distinguish:

- Invariants that must hold immediately and can reside within one aggregate or one local transaction.
- Multi-aggregate coordination rules that can run within a single database transaction if scope and load allow.
- Workflows spanning multiple services or databases, which typically require reservations, sagas/process managers, retries, and compensation. Intermediate states must be modeled explicitly.

If an invariant genuinely requires atomic guarantees across multiple data items, the team must choose appropriate data boundaries and transaction mechanisms. You cannot simply emit a domain event and assume every side updates fast enough to prevent violations.

## 3. Example 1: Booking with Finite Capacity

Suppose a workshop session has 100 seats. Many people can submit requests simultaneously. The invariant is:

\[
0 \leq reserved + confirmed \leq capacity
\]

In a simple model, `reserved` is the number of seats temporarily held and `confirmed` is the number of confirmed seats. The system must clearly define how long a hold lasts, when a hold becomes confirmed, and when seats are released.

### 3.1. Booking state model

A booking reservation can have these states:

```mermaid
stateDiagram-v2
    [*] --> HELD: Seat hold succeeded
    HELD --> CONFIRMED: Confirmed before expiry
    HELD --> EXPIRED: Hold expired
    HELD --> CANCELLED: User canceled
    CONFIRMED --> CANCELLED: Canceled per policy
    EXPIRED --> [*]
    CANCELLED --> [*]
```

`HELD` is a temporary state. A hold needs `reservationId`, `sessionId`, seat count, expiration time, and status. When confirming or expiring, only one valid state transition may win.

### 3.2. Weak solution: read, check, then write

The following pseudocode is unsafe when multiple transactions run concurrently:

```java
Session session = sessionRepository.findById(sessionId).orElseThrow();

if (session.availableSeats() >= requestedSeats) {
    session.reserve(requestedSeats);
    sessionRepository.save(session);
    bookingRepository.save(booking);
}
```

Two transactions can read the same `availableSeats` before either writes. The check in Java evaluates only the snapshot visible to that transaction. It does not automatically establish mutual exclusion across requests.

### 3.3. Approach 1: conditional atomic update

When a slot or session stores capacity in a single row, the database can check and decrement seats in one atomic statement:

```sql
UPDATE event_session
SET remaining_seats = remaining_seats - :requested
WHERE id = :session_id
  AND :requested > 0
  AND remaining_seats >= :requested;
```

The application inspects the affected row count:

- `1`: the requested seats were reserved.
- `0`: the session does not exist, seats are insufficient, or the condition no longer holds; distinguish cases if the use case needs detailed messages.

The `UPDATE` statement locks the target row per database semantics and evaluates the predicate when performing the update. Two transactions contending for this row are coordinated by the database; the second succeeds only if the condition still holds.

To avoid deducting seats without creating a reservation record, perform the capacity update and reservation insert within the same database transaction:

```text
BEGIN
  UPDATE event_session ... WHERE remaining_seats >= requested
  if affected_rows = 0 then report sold out
  INSERT INTO booking_reservation (..., status = 'HELD')
COMMIT
```

If the insert fails, transaction rollback reverts the seat deduction as well. Never deduct seats in one transaction and create the booking in another without an explicit compensating process.

### 3.4. Approach 2: pessimistic locking

With `SELECT ... FOR UPDATE`, the transaction locks the session row before reading and modifying:

```sql
BEGIN;

SELECT capacity, reserved_seats
FROM event_session
WHERE id = :session_id
FOR UPDATE;

-- Check reserved_seats + requested <= capacity
-- Create reservation and update seat counts

COMMIT;
```

Another transaction trying to lock the same row must wait. This approach is straightforward when reading multiple fields, checking multiple conditions, and updating the same aggregate. However, holding locks too long increases wait times and deadlock risk. Never call external services or wait for users while holding database locks.

### 3.5. Approach 3: unique constraint for specific seats

If each seat or slot has a fixed identifier, a unique constraint can serve as the final guard:

```sql
CREATE TABLE seat_booking (
    session_id BIGINT NOT NULL,
    seat_number VARCHAR(20) NOT NULL,
    booking_id UUID NOT NULL,
    PRIMARY KEY (session_id, seat_number)
);
```

Two transactions cannot both insert the same `session_id` and `seat_number`. The application catches the unique constraint violation and translates it into "seat already taken."

If seats need to be reused after cancellation, the design must reflect valid state. You can keep booking history separately and maintain a current seat allocation table, or use a partial unique index covering only active bookings if supported by the database. Never delete history arbitrarily just to free up a unique key.

For arbitrary time ranges instead of discrete slots, a unique key on the start time will not prevent overlapping intervals. Use database range exclusion constraints, resource locks, or a normalized slot model. The "two intervals do not overlap" condition must be protected where it can be enforced atomically.

## 4. Hold Lifecycle and the Race Between Confirmation and Expiration

Temporary holds usually expire after a window, such as 10 minutes for payment. Running a background job every minute to release expired holds is not enough: a customer might confirm right as the expiration job runs.

Let the database arbitrate the state transition with a conditional update:

```sql
-- Confirm while reservation is still valid
UPDATE booking_reservation
SET status = 'CONFIRMED', confirmed_at = CURRENT_TIMESTAMP
WHERE id = :reservation_id
  AND status = 'HELD'
  AND expires_at > CURRENT_TIMESTAMP;
```

```sql
-- Expire while reservation is still held and past deadline
UPDATE booking_reservation
SET status = 'EXPIRED'
WHERE id = :reservation_id
  AND status = 'HELD'
  AND expires_at <= CURRENT_TIMESTAMP;
```

Both statements require the current status to be `HELD`, while their time predicates are mutually exclusive. When the two operations compete, one succeeds in transitioning the status; the other no longer satisfies the condition. The application must inspect the affected row count to see whether its operation won.

Transitioning `HELD` to `EXPIRED` must also release the capacity in the same transaction or through a recoverable consistent mechanism. If the background job updates status without returning capacity, the system holds seats forever. If it updates capacity without changing status, another job might release the seats a second time. One local transaction must cover both updates when they share a database.

Expiration timestamps must be evaluated using a single consistent time source, typically database time or a controlled clock policy. Avoid letting each application instance judge using its own local machine clock if clock skew could alter business outcomes.

## 5. Example 2: Inventory and Preventing Overselling

Suppose warehouse A has 5 units of product P. Two orders both request 4 units. The inventory balance invariant is:

\[
availableQuantity \geq 0
\]

If the system allows reserving stock before order confirmation, you can also express:

\[
onHand = available + reserved
\]

where `onHand` is the recorded physical quantity, `reserved` is the quantity held for orders, and `available` is the quantity open for further allocation. The exact formula depends on policies for damaged goods, stock under audit, in-transit stock, and safety stock.

### 5.1. Race condition when two orders read stock concurrently

If both transactions read `available = 5`, both see enough for 4 units. Both then create reservations. The system could accept 8 units even though only 5 exist.

Checking `available >= requested` inside a domain method does not stop this when two transactions operate on independently loaded copies of state. Quantity mutations must be protected at the authoritative storage point.

### 5.2. Atomic inventory update

A conditional statement can deduct stock in the same operation as checking it:

```sql
UPDATE inventory_balance
SET available_quantity = available_quantity - :quantity,
    reserved_quantity = reserved_quantity + :quantity
WHERE warehouse_id = :warehouse_id
  AND sku_id = :sku_id
  AND :quantity > 0
  AND available_quantity >= :quantity;
```

With only 5 units and two requests deducting 4 each, the database serializes updates on the inventory row. One statement can succeed; the other waits and then sees `available_quantity >= 4` is false, updating 0 rows.

In the same transaction, create the reservation with a unique identifier:

```sql
INSERT INTO inventory_reservation (
    reservation_id, warehouse_id, sku_id, quantity, status, expires_at
) VALUES (
    :reservation_id, :warehouse_id, :sku_id, :quantity, 'HELD', :expires_at
);
```

If inserting the reservation fails, the transaction must roll back the balance change. A unique constraint on `reservation_id` prevents duplicate recording of the same reservation identifier.

### 5.3. Behavioral model of the Inventory aggregate

The domain model still needs to protect internal conditions and express domain language:

```java
public final class InventoryItem {
    private final SkuId skuId;
    private final WarehouseId warehouseId;
    private int available;
    private int reserved;

    public InventoryItem(SkuId skuId, WarehouseId warehouseId,
                         int available, int reserved) {
        if (available < 0 || reserved < 0) {
            throw new IllegalArgumentException("Inventory quantities cannot be negative");
        }
        this.skuId = skuId;
        this.warehouseId = warehouseId;
        this.available = available;
        this.reserved = reserved;
    }

    public void reserve(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
        if (available < quantity) {
            throw new InsufficientInventoryException(skuId, quantity);
        }
        available -= quantity;
        reserved += quantity;
    }
}
```

The `reserve` method clarifies the invariant and prevents invalid state within a single aggregate instance. However, if two instances are loaded from a stale snapshot, the domain method alone cannot resolve the conflict. The repository adapter must coordinate with the database via optimistic locking, pessimistic locking, or atomic update statements.

### 5.4. Optimistic locking with version

When conflicts are relatively infrequent, optimistic locking can be used. The inventory row carries a `version` column. When reading the aggregate, the application fetches the current version; when writing, the database updates only if the version has not changed.

JPA example:

```java
@Entity
public class InventoryJpaEntity {
    @Id
    private Long id;

    private int available;

    @Version
    private long version;
}
```

If two transactions read version 7, the first updates it to version 8. The second trying to write with version 7 hits an optimistic locking conflict. The application must handle the conflict by reloading fresh state, re-evaluating the request, and returning an appropriate result or retrying within bounds.

Never blindly retry by resending the same write statement on stale state. You must reload data and re-run the business decision. With JPA bulk update queries, `@Version` is not applied automatically as with managed entity updates; when using bulk updates, explicitly manage version predicates and increments.

## 6. Example 3: Credit Limits and Total Exposure

A customer has a credit limit of 100 million VND. Current usage is 70 million. Two new orders each request to reserve 20 million. If each transaction reads usage as 70 million, both see 30 million remaining and both can be accepted. The resulting 110 million exceeds the limit.

The invariant can be expressed as:

\[
usedCredit + requestedCredit \leq creditLimit
\]

Critically, `usedCredit` must be defined according to real business policy. It may include unpaid invoices, approved orders, temporary holds, pending transactions, or other risk exposures. If two use cases calculate exposure differently, the written invariant becomes meaningless.

### 6.1. Making CreditAccount the owner of the limit

A `CreditAccount` can contain:

- `customerId`.
- `creditLimit`.
- `usedAmount` or `currentExposure`.
- Account status and currency.
- Rules for increasing/decreasing exposure.

Every request to reserve additional credit must go through a behavior like `reserveCredit(amount)`. When debt is settled, canceled, or released, the aggregate updates exposure per policy.

Never let individual orders read a customer's limit and decide independently. Credit limit is a shared resource across orders, requiring a synchronization point keyed by `customerId` or credit account.

### 6.2. Conditional update at the database

```sql
UPDATE credit_account
SET used_amount = used_amount + :amount
WHERE customer_id = :customer_id
  AND currency = :currency
  AND :amount > 0
  AND used_amount + :amount <= credit_limit;
```

If 1 row is updated, the credit was reserved successfully. If 0 rows are updated, the account does not exist, currency mismatches, or credit is insufficient. An additional query can distinguish causes if needed, yet the conditional update outcome remains the authoritative decision.

In the same transaction, persist a `CreditReservation` or exposure record tied to the order so it can later be released or converted into formal usage. If saving the reservation fails, the `used_amount` change must roll back.

### 6.3. Concurrent limit changes

Suppose a credit officer lowers the limit while an order is requesting more credit. Both operations affect the invariant. If reserving credit and adjusting the limit both update the same `credit_account` row inside transactions, the database can serialize them. Define which order is acceptable and how to handle cases where a new limit falls below existing exposure.

One policy may permit lowering the limit below current exposure while blocking all new requests until exposure drops. Another policy may require approval or exception handling. Do not assume `used_amount <= credit_limit` must always hold after every mutation if the business permits over-limit accounts in approved situations. Invariants must reflect actual policy.

### 6.4. Time-bounded credit holds

If the system checks credit before payment, avoid letting an abandoned workflow hold credit forever. Use time-bounded reservations with explicit states:

```text
REQUESTED -> HELD -> CAPTURED
                 \-> RELEASED
                 \-> EXPIRED
```

`HELD` temporarily increases exposure; `CAPTURED` converts it into formal usage; `RELEASED` or `EXPIRED` frees the held portion. State transitions must be conditional and idempotent so retries never double-add or double-subtract exposure.

## 7. Choosing the Right Concurrency Mechanism

No single mechanism is best for every scenario. Base the choice on conflict frequency, invariant scope, lock hold times, retry feasibility, and consistency requirements.

### 7.1. Comparing key mechanisms

| Mechanism | How it works | Best suited when | Key considerations |
|---|---|---|---|
| Conditional atomic update | Checks condition and mutates data in one statement | One row contains enough data for the decision (stock, credit, capacity) | Must inspect affected rows and manage transactions |
| Unique/check constraint | Database rejects states violating constraints | Rules expressible as data constraints | Does not replace multi-row or cross-service rules |
| Optimistic locking | Writes with version; rejects if version changed | Rare conflicts, short transactions, reload-and-retry is feasible | Conflicts are normal outcomes to handle; retries must re-evaluate business rules |
| Pessimistic locking | Locks data before reading and mutating | Frequent conflicts or multiple fields must be evaluated together | Can cause waits, deadlocks, and reduced throughput |
| Serializable transaction | Database ensures outcome matches a serial order or aborts conflicting transactions | Complex invariants hard to protect via a single row or constraint | Can abort; requires bounded retries and DBMS-specific verification |
| Distributed lock | Coordinates access across multiple processes | Only when no atomic storage mechanism fits and carefully evaluated | Leases can expire while old process continues; requires fencing tokens and recovery |

### 7.2. Optimistic locking

Optimistic locking assumes conflicts are rare. A transaction reads the version, mutates the object, and updates conditionally on the version remaining unchanged. If another transaction wrote first, the operation fails rather than overwriting newer data.

Processing flow:

1. Load aggregate along with version `v`.
2. Execute domain behavior on the loaded state.
3. Save aggregate with condition `version = v`.
4. If successful, increment version.
5. On conflict, reload state and re-decide; if business rules no longer permit it, return an appropriate error.

Never retry infinitely. Use a maximum attempt cap, short jittered backoff if suitable, and metrics to spot hot spots.

### 7.3. Pessimistic locking

Pessimistic locking locks rows or resources before reading. It helps when contention is high and recomputing after conflict is costly. However:

- Keep transactions as short as possible.
- Avoid calling external APIs, sending emails, or waiting for users while holding locks.
- When locking multiple rows, always lock in a consistent order to reduce deadlocks.
- Set timeouts and treat lock timeouts as expected possible outcomes.
- Monitor wait times, deadlocks, and throughput.

### 7.4. Isolation levels are not magic

`READ COMMITTED`, `REPEATABLE READ`, and `SERIALIZABLE` have DBMS-specific behaviors. Never infer that simply selecting `REPEATABLE READ` eliminates all write skew or double booking. Some databases implement `REPEATABLE READ` via snapshot isolation, which allows transactions modifying different rows to commit even when they violate a combined invariant.

`SERIALIZABLE` offers stronger protection per database semantics, yet transactions may be aborted to avoid non-serializable schedules. Applications must recognize serialization errors and retry entire transactions on fresh data. Read your database documentation and test against the exact engine and version deployed.

## 8. Database Constraints as the Final Guard

The domain model expresses rules and rejects invalid behavior. Database constraints protect data across diverse write paths, including batch jobs or other services sharing the database.

Useful constraints include:

```sql
ALTER TABLE inventory_balance
ADD CONSTRAINT ck_inventory_non_negative
CHECK (available_quantity >= 0 AND reserved_quantity >= 0);
```

```sql
ALTER TABLE event_session
ADD CONSTRAINT ck_session_capacity
CHECK (remaining_seats >= 0 AND remaining_seats <= capacity);
```

```sql
ALTER TABLE seat_booking
ADD CONSTRAINT uq_session_seat
UNIQUE (session_id, seat_number);
```

Constraints must fit the storage model. A `CHECK` constraint generally inspects values on the current row; it does not automatically protect aggregate invariants spanning multiple rows or tables. For instance, total bookings across a child table cannot always be enforced by a simple per-row `CHECK` on each booking row. In that case, you need an atomically updated capacity row, specialized database triggers/constraints, or appropriate transactions/locking.

Never rely solely on application validation since other writers may bypass the application. Conversely, do not dump all business logic into triggers or stored procedures without a clear domain model. The domain model expresses meaning; database constraints protect storage-level integrity.

## 9. Idempotency: Handling Retries and Resends

Concurrency does not involve only two different users. One client may send the same request multiple times due to timeouts, dropped connections, or missing responses even after the server committed.

For example, a request to reserve 2 seats succeeds, yet the response is lost. The client resends the request. If the server treats it as a new request, the system may reserve 4 seats for the same intent.

An **idempotency key** identifies repeated delivery of a single intent:

1. Client sends a unique key for a business operation.
2. Server records the key in the same transaction as the business outcome, protected by a suitably scoped unique constraint such as `(customer_id, idempotency_key)`.
3. If the key already exists with the same request payload, return the stored outcome.
4. If the key exists with a different payload, reject it because one key must not serve two different intents.
5. If the prior transaction rolled back, the key and business changes roll back together when persisted in the same transaction.

Idempotency does not replace invariant protection. Two different customers can still contend for the last seat; idempotency only allows one customer to retry the same intent safely without creating extra holds.

## 10. When Workflows Span Multiple Services: Reservations and Sagas

Suppose booking a trip requires reserving a seat in a transport system, a room in a lodging system, and charging payment through an external provider. No simple single database transaction spans all those services.

A workflow can be organized as follows:

```mermaid
flowchart TD
    A[Receive trip booking request] --> B[Reserve seat]
    B --> C[Reserve room]
    C --> D[Authorize payment]
    D --> E{All steps succeeded?}
    E -->|Yes| F[Confirm trip booking]
    E -->|No| G[Compensate: release reservations]
    G --> H[Mark failed or ask to retry]
```

This is a **Saga**: a sequence of local transactions with compensating actions when a step fails. Each service protects the invariants of its own resources. An orchestrator or process manager tracks progress and decides the next step.

### 10.1. Intermediate states must be modeled

Never display a request as "confirmed" when only part of the resources have been held. Use explicit states:

```text
PENDING
  -> RESOURCES_HELD
  -> PAYMENT_AUTHORIZED
  -> CONFIRMED

PENDING / RESOURCES_HELD / PAYMENT_AUTHORIZED
  -> COMPENSATING
  -> FAILED or EXPIRED
```

State names and ordering depend on the business domain. What matters is that users and participating services understand whether a request is pending, holding resources, or completed.

### 10.2. Compensation is not an instant rollback

A compensating action is a new business operation. For instance, refunding after a successful payment is not like rolling back an uncommitted SQL statement. It can fail, be delayed, or require manual intervention.

Therefore:

- Each step needs an idempotency key or command identifier.
- Reservations need expiration deadlines so resources are not held indefinitely.
- Compensation must be safely retryable without releasing twice.
- Late responses must be handled, such as a payment succeeding after a reservation already expired.
- Saga progress must be persisted and resumable after process restarts.
- Exception states and operational tooling are needed when compensation fails.

If the business cannot tolerate any temporary state exceeding limits, stronger invariant ownership and coordination mechanisms must be designed. Sagas typically provide eventual consistency rather than an atomic transaction spanning all services.

## 11. Domain Events, Outbox, and Event Consistency

When a reservation is created, the domain can raise an event such as `SeatReserved`, `InventoryReserved`, or `CreditReserved`. An event states what happened, not an unaccepted request.

If the application commits to the database and then publishes a message, the process can crash between the two steps: data committed while the event went unsent. If it publishes first and the transaction rolls back, consumers receive an event for a change never saved.

The **Transactional Outbox** closes this gap by persisting business changes and an outbox record in the same transaction:

```text
BEGIN
  UPDATE inventory_balance ...
  INSERT inventory_reservation ...
  INSERT outbox_event(event_id, event_type, payload, created_at)
COMMIT
```

A publisher reads the outbox and dispatches events to the broker. The publisher may redeliver if unsure whether a previous send succeeded; therefore, consumers must be idempotent, typically by storing processed `event_id` values with a unique constraint.

Eventual consistency fits updating reports, notifications, or projections. However, if remaining seats are an immediate invariant, you cannot deduct seats only in a delayed projection and wait for events to propagate. Reservation decisions must happen at the authoritative aggregate or store.

## 12. Handling Errors, Retries, and Contention Outcomes

A request competing for a resource may fail due to sold-out capacity, optimistic lock conflict, unique constraint violation, lock timeout, or serialization failure. Never lump all of these into an opaque server error.

| Outcome | Typical handling |
|---|---|
| Sold out / out of stock / over credit limit | Return a clear business outcome; do not auto-retry infinitely |
| Optimistic lock conflict | Reload state, re-evaluate request; retry with limits if still valid |
| Unique constraint conflict | Determine whether it is a duplicate idempotency key or a resource already claimed by someone else |
| Deadlock | Database may abort one transaction; retry the full transaction with bounds and jitter |
| Lock timeout | Return a retryable error or queue per SLA; do not block requests indefinitely |
| Network timeout after commit | Client uses idempotency key to query or retrieve the prior outcome |
| Late external service response | Check reservation state and apply late-response policy |

A retry is safe only when the operation is idempotent or prior executions can be recognized. Otherwise, retries can duplicate bookings, stock deductions, or credit holds.

## 13. Testing Invariants Under Concurrent Load

Domain unit tests are essential yet insufficient to prove concurrency behavior. Two `InventoryItem` instances created in separate unit tests do not simulate two transactions writing concurrently to one database.

Combine test types:

### 13.1. Unit tests for domain rules

- Forbid reserving zero or negative quantities.
- Forbid confirming an expired reservation.
- Forbid exceeding credit limits per policy.
- Forbid invalid state transitions.

### 13.2. Integration tests with multiple real transactions

Example testing 5 units in stock with two concurrent requests of 4 units each:

```java
ExecutorService pool = Executors.newFixedThreadPool(2);
CountDownLatch ready = new CountDownLatch(2);
CountDownLatch start = new CountDownLatch(1);

Callable<Boolean> reserveFour = () -> {
    ready.countDown();
    start.await();
    return inventoryService.reserve(skuId, warehouseId, 4);
};

Future<Boolean> first = pool.submit(reserveFour);
Future<Boolean> second = pool.submit(reserveFour);

ready.await();
start.countDown();

int successCount = (first.get() ? 1 : 0) + (second.get() ? 1 : 0);
assertEquals(1, successCount);
assertEquals(1, inventoryRepository.availableQuantity(skuId, warehouseId));
```

This is a pseudo-test illustrating how to synchronize two threads to maximize contention. In real tests, each call must execute in its own transaction and connection; avoid wrapping the whole test in a single outer transaction that hides committed state unlike production. Run against the actual database engine and isolation level used in deployment.

### 13.3. Scenarios to test

- Multiple requests reserving the last remaining unit of a resource.
- Two requests with the same idempotency key and identical payload.
- Two requests with the same key but different payloads.
- Confirming a reservation racing with expiration cleanup.
- Transaction rollback after updating balance yet before inserting reservation.
- Optimistic lock conflict and retry after reloading state.
- Deadlock or lock timeout when locking multiple aggregates.
- Outbox publisher redelivering and consumer receiving duplicate events.
- Payment response arriving after reservation expiration.
- Credit limit changing concurrently with a credit hold request.

Beyond final counts, verify reservation history, total held amounts, transition counts, and emitted events. A system with the right final balance but corrupt history can still break reconciliation or operations.

## 14. Design Selection Guide by Scenario

| Scenario | Invariant owner | Typically suitable mechanism | Points to verify |
|---|---|---|---|
| A slot with fixed seat capacity | `EventSession` / `RoomSlot` | Conditional update or row lock; optional unique constraint | Capacity, hold states, expiry, and cancellation policy |
| A specific numbered seat | Seat allocation record | Unique constraint on session and seat | Whether canceled seats are reused and how history is stored |
| SKU quantity at a warehouse | `InventoryItem` / `StockBalance` | Conditional atomic decrement or optimistic/pessimistic lock | Damaged goods, held stock, safety stock, and units of measure |
| Customer credit limit | `CreditAccount` | Conditional atomic update or account lock | Exposure components, currency, holds, and over-limit policy |
| Multi-provider trip booking | Per-service reservations and saga/process manager | Local transactions, idempotency, outbox, and compensation | Intermediate states, expiry, timeouts, and late responses |

A practical rule is to start from the invariant and the authoritative data point. If a conditional update statement or constraint expresses the rule, it is often clear and verifiable. If multiple conditions on the same aggregate must be evaluated, consider locks or optimistic versioning. If the rule spans multiple services, model reservations and coordination workflows rather than assuming a global transaction.

## 15. Common Mistakes

**Checking only in Java and assuming it is safe.** Two transactions can both validate against valid snapshots. An atomic or synchronized mechanism is needed at the data write point.

**Using `synchronized` to protect shared data across multiple instances.** A JVM monitor synchronizes threads only within one process and one object. It does not protect multiple pods, multiple servers, or external writers connecting directly to the database.

**Using a distributed lock as the first choice.** A distributed lock's lease can expire while an old process keeps running. If you must use one, use fencing tokens and have the storage system reject writes from stale owners; prefer constraints or atomic operations at the authoritative data store whenever possible.

**Assuming default isolation levels protect every invariant.** Isolation semantics depend on the database and do not replace identifying contention points. Verify with integration tests and engine documentation.

**Retrying every error.** Out-of-stock is a business outcome, not a transient error. Blind retries amplify load and cause erratic behavior. Retry only recoverable errors with limits.

**Updating balances and reservations in separate transactions.** This opens an inconsistency window if one step succeeds and the other fails. Use the same local transaction or an explicit compensating workflow.

**Relying on background jobs as the sole expiration mechanism.** Background jobs can lag or run concurrently. Every transition needs conditional predicates and idempotency; confirmation itself must also check expiration.

**Lumping all data into one huge aggregate.** This reduces some coordination yet creates hot spots and makes aggregates hard to load and evolve. Scope aggregates strictly to genuine invariants and consistency boundaries.

**Using eventual-consistency events to guard scarce resources.** A delayed projection cannot be the sole arbiter of whether a seat can be sold or stock deducted. Hold decisions must occur at the authoritative aggregate or store.

## 16. Design and Operations Checklist

Before releasing a resource-contended flow, check:

- Are invariants written as clear, testable conditions?
- Who owns the data and which aggregate holds decision authority?
- Do all writers pass through the invariant guard or database constraints?
- Are checks and updates performed atomically?
- Which changes belong to the transaction, and does rollback revert everything?
- Were optimistic locking, pessimistic locking, conditional updates, or serializable isolation chosen based on realistic load?
- How are conflicts, deadlocks, lock timeouts, and serialization failures handled?
- Are retries bounded, and do they reload state and re-evaluate business rules?
- Do repeated requests carry idempotency keys and matching unique constraints?
- Do reservations have explicit states, expirations, and release workflows?
- Do multi-service steps have sagas, outbox, and idempotent compensation?
- Do consumers handle duplicate and late-arriving events?
- Have integration tests executed concurrent real transactions on the target database?
- Do metrics and logs monitor conflict rates, lock waits, deadlocks, expired holds, and failed compensations?

## 17. Self-Check Questions

1. Why can two transactions that both pass `available >= 1` still cause double booking?
2. Where should an aggregate's invariant be protected, and why is checking inside the entity insufficient with concurrent instances?
3. When is a conditional atomic update more suitable than optimistic locking?
4. Why does `@Version` require reloading state and re-evaluating business rules before retrying?
5. How can a unique constraint stop two customers from reserving the same specific seat?
6. Which state conditions should resolve the race between reservation confirmation and expiration?
7. How must `usedCredit` or `exposure` be defined for credit limits before writing the invariant?
8. Why is a Saga not equivalent to an atomic rollback in a single database?
9. What class of errors does an idempotency key solve, and why does it not replace overselling protection?
10. Why are integration tests with multiple real transactions needed rather than domain unit tests alone?

## Conclusion

To protect invariants under concurrent requests, clearly identify scarce resources, authoritative state, and the aggregate owning the rule. Place checks and updates at a single atomic point using conditional updates, constraints, or appropriate locks; use optimistic locking when conflicts are rare and recomputation is feasible; use reservations, idempotency, outbox, and sagas when workflows span multiple steps or services. The domain model clarifies business meaning and behavior, while transactions and storage mechanisms prevent concurrent processes from driving the system into an invalid state.

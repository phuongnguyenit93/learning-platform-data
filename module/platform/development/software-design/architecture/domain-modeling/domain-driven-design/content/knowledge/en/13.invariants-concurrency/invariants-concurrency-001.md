# Business Invariants in Individual Objects and Within an Aggregate

In Domain-Driven Design (DDD), the domain model must ensure that business rules always hold at the boundaries where the business commits to consistency. These conditions are called **invariants**. An invariant may belong to a Value Object, an Entity, or an entire Aggregate. Identifying its proper scope helps place the rule in the right spot and prevents multiple components from modifying data in inconsistent ways.

Invariants become especially critical when multiple requests are processed concurrently. Two customers may simultaneously place an order for the last unit in stock; two staff members may approve the same dossier at the same time; two transactions may draw against the same credit limit concurrently. If the model only checks data on read without controlling concurrent updates, each individual request may appear valid while the combined outcome violates the business rule.

This lesson explains how to identify invariants within individual objects and within an Aggregate, how the Aggregate Root protects the consistency boundary, and how to handle update contention using transactions, optimistic locking, pessimistic locking, and database-level safeguards. A running example of reserving warehouse inventory is used to illustrate the rule that commitments must not exceed actual stock on hand.

## 1. What is an Invariant?

### 1.1. An invariant is a condition that must always hold true

An invariant is a condition that the domain model must guarantee throughout an object's lifecycle or at the consistency boundary for which an Aggregate is responsible.

Examples:

- The quantity on an order line must be greater than 0.
- The amount of a payment must not be negative.
- The end date of a date range must be after its start date.
- An account must not spend beyond its available limit.
- The total reserved quantity must not exceed the quantity currently on hand.
- A shipped order cannot revert to Draft status.

An invariant is not merely a validation check in the user interface. It must be enforced regardless of whether an action originates from a REST API, a batch job, a message consumer, an administrative task, or any other processing flow.

### 1.2. Distinguishing invariants from validation and business rules

These concepts are related but not identical:

| Concept | Role | Example |
|---|---|---|
| Input validation | Checks whether input data has a valid format and structure | Order code must not be blank |
| Business rule | A rule that determines a business action or outcome | Only eligible customers may purchase on installments |
| Invariant | A condition that must always be maintained within the model's scope | Total reserved quantity must not exceed stock on hand |
| Authorization | Checks whether the actor has permission to perform the action | Only a manager may approve a refund request |
| Process rule | A rule coordinating multiple steps or multiple participants | Only initiate shipment after the order is confirmed |

A business rule can be implemented as an invariant if it must always hold within a single object or Aggregate. Other rules apply only when a specific action occurs, or require coordinating multiple Aggregates, so they cannot all be placed into a single Entity.

### 1.3. At which boundary are invariants evaluated?

Within a method, the model may perform multiple internal update steps. Intermediate states may temporarily exist during execution, provided those states are never observed from the outside and the action completes successfully with all invariants satisfied. If an error occurs, the changes must be rolled back or not persisted.

For an Aggregate, what matters is that its invariants hold when a business operation finishes and the Aggregate is saved. External objects must never observe an Aggregate in a half-updated state.

For example, when confirming a stock reservation, the system may create a Reservation and update the reserved quantity. These two changes must be treated as one consistent operation. If only the Reservation is created without updating the quantity, or vice versa, the model may record an invalid commitment.

## 2. Invariants in Individual Objects

An object should protect the conditions that belong to its own meaning and state. DDD typically uses Value Objects and Entities to express these responsibilities.

### 2.1. Value Objects protect value validity

A Value Object is defined by the attributes that constitute its value and is usually immutable. Validity conditions should be checked when the object is created.

For example, `Quantity` represents a non-negative quantity:

~~~java
public record Quantity(int value) {

    public Quantity {
        if (value < 0) {
            throw new IllegalArgumentException(
                "Quantity cannot be negative"
            );
        }
    }

    public Quantity add(Quantity other) {
        return new Quantity(
            Math.addExact(value, other.value)
        );
    }

    public Quantity subtract(Quantity other) {
        if (other.value > value) {
            throw new IllegalArgumentException(
                "Quantity cannot become negative"
            );
        }

        return new Quantity(value - other.value);
    }
}
~~~

`Quantity` protects the non-negative value invariant itself. Callers do not have to remember to check for negative numbers everywhere.

However, a requested reservation quantity typically must be greater than 0. That is a stricter concept than a non-negative `Quantity`. You can use a dedicated Value Object such as `PositiveQuantity`, or check the greater-than-0 condition in the business behavior that receives the request. Which approach to choose depends on whether that condition has independent domain meaning and is reused across the domain.

### 2.2. Entities protect valid state and transitions

An Entity has an identity and a lifecycle. It typically protects the state transitions within its own responsibility.

For example, a `Reservation` may have three states:

- ACTIVE: actively holding stock.
- RELEASED: stock has been released.
- FULFILLED: stock has been dispatched against the reservation.

A released Reservation cannot be released again as if it were still active. A fulfilled Reservation cannot revert to the active holding state.

~~~java
public enum ReservationStatus {
    ACTIVE,
    RELEASED,
    FULFILLED
}
~~~

~~~java
public final class Reservation {

    private final String id;
    private final int quantity;
    private ReservationStatus status;

    public Reservation(String id, int quantity) {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException(
                "Reservation id is required"
            );
        }

        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "Reservation quantity must be positive"
            );
        }

        this.id = id;
        this.quantity = quantity;
        this.status = ReservationStatus.ACTIVE;
    }

    public void release() {
        ensureActive();
        status = ReservationStatus.RELEASED;
    }

    public void fulfill() {
        ensureActive();
        status = ReservationStatus.FULFILLED;
    }

    public boolean isActive() {
        return status == ReservationStatus.ACTIVE;
    }

    public int quantity() {
        return quantity;
    }

    private void ensureActive() {
        if (!isActive()) {
            throw new IllegalStateException(
                "Only an active reservation can change"
            );
        }
    }
}
~~~

`Reservation` protects its own state transition rules. However, it cannot by itself guarantee that total reserved quantity in the warehouse does not exceed stock on hand, because that condition depends on multiple Reservations and the warehouse's stock level. That overall rule must be protected at a broader scope.

### 2.3. Constructors and factories are the starting point, not the entire solution

A constructor or factory should create objects in a valid state. After creation, every public behavior must continue to preserve invariants.

If an Entity exposes a public setter for its status, external code can bypass valid transition steps. If a Value Object holds a mutable collection and returns that collection directly, callers can mutate the values after the constructor has already validated them.

You also need to pay attention to loading data from the database. An ORM may use constructors, reflection, or custom mapping mechanisms. Regardless of how objects are hydrated, the model still needs to detect invalid legacy data and prevent subsequent actions from corrupting the state further.

## 3. Aggregate-Level Invariants

### 3.1. An Aggregate is a consistency boundary

An Aggregate is a cluster of domain objects treated as a single unit of consistency. The Aggregate Root is the root object through which external code requests changes to the cluster.

The Aggregate Root is responsible for protecting invariants that involve its internal components. Child objects should not be modified directly from the outside, so that rules across the entire cluster cannot be bypassed.

For example, an Order Aggregate may consist of:

- `Order` as the Aggregate Root.
- `OrderLine` as the internal components.
- `Order` checks whether the order has any lines before confirming.
- `Order` controls adding, updating, and removing lines.
- Individual `OrderLine` instances must not be mutated independently in ways that make the order total or status inconsistent.

### 3.2. The Aggregate Root is the entry point for change

External code should invoke behavior on the Aggregate Root:

~~~java
order.changeQuantity(productId, 3);
order.confirm();
~~~

Rather than fetching an order line and mutating it directly:

~~~java
orderLine.setQuantity(3);
~~~

The second approach can bypass conditions such as allowing edits only on Draft orders, requiring positive quantities, or recalculating the order total.

The Aggregate Root needs to control references to child objects. Never return mutable collections or allow external objects to hold a modifiable reference to internal state.

### 3.3. Include in an Aggregate only what must be consistent together

Do not lump every object involved in a workflow into one large Aggregate. Ask:

- Which data must change together?
- Which invariants must be guaranteed within a single operation?
- If one part changes while another has not updated yet, is that acceptable to the business?
- Who owns the decision?
- Is update contention high?

The larger the Aggregate, the more data each operation must load and potentially lock. It also increases the likelihood of multiple users updating the same Root concurrently. Conversely, an Aggregate that is too small can fragment invariants and require complex coordination.

A good boundary is one that protects the necessary invariants at a reasonable coordination cost.

## 4. Example: Reserving Warehouse Stock Without Exceeding Stock on Hand

Suppose a warehouse has 10 units of an item. Some units may already be reserved for customers, while the remainder is available for new requests.

Definitions:

- `onHand`: the actual quantity currently recorded in the warehouse.
- `reserved`: the total quantity currently held by active Reservations.
- `available`: the quantity available for additional reservations.

We have:

\[
available = onHand - reserved
\]

The core invariant:

\[
0 \le reserved \le onHand
\]

And every new reservation request must satisfy:

\[
requestedQuantity > 0
\]

\[
requestedQuantity \le available
\]

If two customers simultaneously request the last remaining units, checking only against read data can allow both to be accepted. The concurrency aspects will be analyzed in the later sections.

### 4.1. Choosing an Aggregate by inventory unit

Suppose the business manages inventory by SKU and physical warehouse. You can define one `Stock` Aggregate per `(SKU, Warehouse)` pair.

Examples:

- `Stock(SKU-01, HCM-WH)`: inventory of product `SKU-01` at the HCM warehouse.
- `Stock(SKU-01, DN-WH)`: inventory of the same product at the Da Nang warehouse.

This partitioning lets each Aggregate own the reservation rules for one item type at one warehouse. If an order contains multiple SKUs, reserving stock may involve multiple Aggregates; in that case, an appropriate coordination process is required if the business demands an all-or-nothing outcome.

### 4.2. Modeling the Stock Aggregate

~~~java
public final class Stock {

    private final String sku;
    private final String warehouseId;
    private int onHand;

    private final Map<String, Reservation> reservations =
        new HashMap<>();

    public Stock(
        String sku,
        String warehouseId,
        int initialOnHand
    ) {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("SKU is required");
        }

        if (warehouseId == null || warehouseId.isBlank()) {
            throw new IllegalArgumentException(
                "Warehouse is required"
            );
        }

        if (initialOnHand < 0) {
            throw new IllegalArgumentException(
                "Initial stock cannot be negative"
            );
        }

        this.sku = sku;
        this.warehouseId = warehouseId;
        this.onHand = initialOnHand;
    }

    public void reserve(String reservationId, int quantity) {
        requirePositive(quantity);

        if (reservationId == null || reservationId.isBlank()) {
            throw new IllegalArgumentException(
                "Reservation id is required"
            );
        }

        if (reservations.containsKey(reservationId)) {
            throw new IllegalArgumentException(
                "Reservation already exists"
            );
        }

        if (availableQuantity() < quantity) {
            throw new InsufficientStockException();
        }

        reservations.put(
            reservationId,
            new Reservation(reservationId, quantity)
        );

        ensureInvariant();
    }

    public void release(String reservationId) {
        Reservation reservation =
            requireReservation(reservationId);

        reservation.release();
        ensureInvariant();
    }

    public void fulfill(String reservationId) {
        Reservation reservation =
            requireReservation(reservationId);

        int quantity = reservation.quantity();

        reservation.fulfill();
        onHand -= quantity;

        ensureInvariant();
    }

    public void receive(int quantity) {
        requirePositive(quantity);
        onHand = Math.addExact(onHand, quantity);
        ensureInvariant();
    }

    public int onHand() {
        return onHand;
    }

    public int reservedQuantity() {
        long total = reservations.values().stream()
            .filter(Reservation::isActive)
            .mapToLong(Reservation::quantity)
            .sum();

        return Math.toIntExact(total);
    }

    public int availableQuantity() {
        return onHand - reservedQuantity();
    }

    private Reservation requireReservation(String id) {
        Reservation reservation = reservations.get(id);

        if (reservation == null) {
            throw new IllegalArgumentException(
                "Reservation does not exist"
            );
        }

        return reservation;
    }

    private void ensureInvariant() {
        int reserved = reservedQuantity();

        if (onHand < 0 || reserved < 0 || reserved > onHand) {
            throw new IllegalStateException(
                "Stock invariant was violated"
            );
        }
    }

    private static void requirePositive(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be positive"
            );
        }
    }
}
~~~

In the implementation, make `Reservation` a private nested class inside `Stock` so external code cannot mutate its state directly:

~~~java
private static final class Reservation {

    private final String id;
    private final int quantity;
    private ReservationStatus status =
        ReservationStatus.ACTIVE;

    public Reservation(String id, int quantity) {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException(
                "Reservation id is required"
            );
        }

        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be positive"
            );
        }

        this.id = id;
        this.quantity = quantity;
    }

    public void release() {
        ensureActive();
        status = ReservationStatus.RELEASED;
    }

    public void fulfill() {
        ensureActive();
        status = ReservationStatus.FULFILLED;
    }

    public boolean isActive() {
        return status == ReservationStatus.ACTIVE;
    }

    public int quantity() {
        return quantity;
    }

    private void ensureActive() {
        if (!isActive()) {
            throw new IllegalStateException(
                "Reservation is no longer active"
            );
        }
    }
}
~~~

Status enum:

~~~java
public enum ReservationStatus {
    ACTIVE,
    RELEASED,
    FULFILLED
}
~~~

The example omits imports and the constructor of `InsufficientStockException`. In a real implementation, `Reservation` should be nested or access-restricted so external code cannot modify it outside the Aggregate Root. Internal collections must also never be returned in mutable form.

### 4.3. Invariants protected by Stock

| Invariant | Scope | Protection mechanism |
|---|---|---|
| Actual stock on hand is non-negative | Stock | Constructor and `receive`/`fulfill` |
| Reservation quantity must be positive | Reservation | Constructor |
| Reservation can only transition from ACTIVE | Reservation | `release`/`fulfill` status check |
| Each Reservation ID appears only once per Stock | Stock | `reserve` checks duplicate ID |
| Total reserved quantity does not exceed stock on hand | Stock Aggregate | `reserve` and `ensureInvariant` |
| Available quantity is non-negative | Stock Aggregate | Computed as `onHand` minus `reserved` |

The condition that total reserved quantity must not exceed stock on hand is an Aggregate-level invariant because it depends on multiple Reservations and the `Stock` quantity. An individual `Reservation` does not have enough information to enforce that condition on its own.

### 4.4. An operation must update consistently

When fulfilling a Reservation, two changes must happen together:

1. `Reservation` transitions from `ACTIVE` to `FULFILLED`.
2. `onHand` decreases by the dispatched quantity.

Once the operation completes, the reserved quantity decreases accordingly and actual stock on hand also decreases. Available quantity is recalculated from the updated data.

In the persistence layer, changing the `Reservation` status and updating `onHand` must be committed in the same transaction for the `Stock` Aggregate. If one write succeeds while the other fails, the data can violate the invariant.

## 5. Distinguishing Object Invariants from Aggregate Invariants

| Level | Condition protected | Example | Protector |
|---|---|---|---|
| Value Object | Individual value is valid | `Quantity` is non-negative, `Money` has currency | Value Object constructor and behaviors |
| Entity | Valid state and lifecycle | `Reservation` can only be released while ACTIVE | Entity |
| Aggregate | Relationships across multiple components remain valid | Sum of ACTIVE Reservations does not exceed `onHand` | Aggregate Root |
| Multiple Aggregates | Coordination rules across independent consistency units | An order is fulfilled only once all items have been reserved | Application Service, Process Manager, or coordination policy |

Do not push a cross-Aggregate invariant into a single Entity just to have one place to check it. Identify who owns each decision and what level of consistency is genuinely needed.

## 6. Why Pre-Write Checks Are Not Enough Under Concurrency

### 6.1. What is a race condition?

A race condition occurs when the outcome depends on the order or timing of concurrent operations.

Suppose a warehouse has 3 units available. Two requests A and B both want to reserve 2 units.

~~~text
Time          Request A                  Request B
---------------------------------------------------------
T1            Read available = 3
T2                                       Read available = 3
T3            Check 2 <= 3
T4                                       Check 2 <= 3
T5            Write reserved = 2
T6                                       Write reserved = 2
---------------------------------------------------------
Expected result: only one request reserves 2 units.
If overwritten or added incorrectly: the system may overcommit beyond stock.
~~~

Both A and B checked accurately against the data they read. However, that data became stale by the time the other operation committed. Checking in isolated application code does not protect invariants against concurrent updates.

### 6.2. Lost update and overselling

One failure happens when both transactions read the same value and overwrite each other's result. This is a lost update.

Another failure happens when the system records two independent Reservations—each valid against its own snapshot—such that total reserved quantity exceeds stock on hand. This is overselling.

Contention must be controlled at the persistence layer and at the Aggregate boundary, not only in the UI or application service.

### 6.3. Invariants must be re-evaluated on the latest state

When an operation detects a conflict, it must not blindly proceed with results computed from stale data.

The proper handling flow is typically:

1. Detect that the transaction can no longer update the version it read.
2. Abort the current transaction.
3. Reload the latest Aggregate.
4. Re-execute the behavior and check invariants.
5. If the condition no longer holds, return a business rejection.

Retries must be bounded and must distinguish transient contention errors from business failures. Do not loop indefinitely when the warehouse genuinely lacks sufficient stock.

## 7. Optimistic Locking

### 7.1. Core idea

Optimistic locking assumes conflicts are infrequent. Multiple transactions may read the same Aggregate, but at write time the system verifies whether the data version still matches the version that was read.

An Aggregate can include a `version` field:

~~~java
public class StockRecord {
    private long version;
    // Persisted stock attributes
}
~~~

With an ORM such as JPA, you can use:

~~~java
@Version
private long version;
~~~

When saving, the ORM generates an update equivalent to:

~~~sql
UPDATE stock
SET on_hand = ?, reserved = ?, version = version + 1
WHERE stock_id = ? AND version = ?;
~~~

If another transaction has already updated the version, the remaining transaction's statement updates zero rows. The ORM raises an optimistic locking exception.

### 7.2. Execution flow when two requests reserve concurrently

Suppose both A and B read `Stock` at version 7:

- A reserves stock and commits successfully, incrementing the version to 8.
- B attempts to save with the condition that version is still 7.
- Zero rows match version 7, so B encounters a conflict.
- B rolls back and reloads `Stock` at version 8.
- B retries the reservation; the Aggregate checks the new available quantity and may reject it.

Optimistic locking prevents an update from overwriting a version modified by another transaction. The domain behavior executed after reloading is what decides whether the request is still valid.

### 7.3. When is it appropriate?

Optimistic locking is generally suitable when:

- Update conflicts are relatively rare.
- Transactions are short.
- The operation can reload and retry.
- Users do not have to wait on locks for long periods.
- The Aggregate can be updated with versioning.

It does not eliminate conflicts. It detects them and requires the application to handle them.

### 7.4. Do not retry blindly

A reservation encountering a conflict does not mean simply resending the previous SQL statement. After reloading the Aggregate, the available quantity may have changed.

A retry must re-invoke domain behavior against the latest state. If the condition no longer holds, the outcome must be a business rejection rather than continuing to write.

## 8. Pessimistic Locking

### 8.1. Core idea

Pessimistic locking locks a record or resource while a transaction is processing. Other transactions attempting to update the same resource must wait or fail depending on configuration.

In relational databases, a query can use `SELECT ... FOR UPDATE` to lock rows:

~~~sql
SELECT stock_id, on_hand, reserved
FROM stock
WHERE stock_id = ?
FOR UPDATE;
~~~

The transaction loads the data and holds the lock until commit or rollback. Other transactions needing to lock the same row must wait.

### 8.2. When is it appropriate?

Pessimistic locking can be suitable when:

- Conflicts occur frequently.
- The resource experiences high contention.
- Retry cost is high.
- Operations on an Aggregate need to be serialized.
- Transactions are short and lock duration can be kept under control.

For instance, a warehouse with a very scarce item receiving many concurrent requests may require an appropriate locking mechanism to avoid constant retries.

### 8.3. Risks of pessimistic locking

Locking reduces concurrency. If a transaction holds a lock for too long, other requests must wait, throughput drops, and deadlocks can occur.

You should:

- Keep transactions short.
- Avoid calling external services while holding database locks whenever possible.
- Lock resources in a consistent order when locking multiple rows.
- Configure appropriate timeouts.
- Monitor lock wait times and deadlocks.
- Have a retry strategy for deadlocks or transient lock errors.

Do not use pessimistic locking merely to hide an Aggregate designed with overly broad boundaries.

## 9. Comparing Optimistic and Pessimistic Locking

| Criterion | Optimistic Locking | Pessimistic Locking |
|---|---|---|
| How it works | Detects conflicts at write time | Prevents other transactions from modifying locked resources |
| Common mechanism | Version / compare-and-swap | Row lock, `SELECT FOR UPDATE` |
| On conflict | Transaction may roll back and retry | Other transactions wait or time out |
| Best suited for | Low-to-moderate contention, short transactions | High contention or when explicit serialization is needed |
| Cost | May have to redo work | May increase wait times and reduce throughput |
| Risk | Incorrect retry may reuse stale data | Deadlocks, lock contention, holding locks too long |

There is no single best mechanism for every system. Measure contention levels, transaction duration, and business consequences before choosing.

## 10. The Database as an Additional Layer of Protection

### 10.1. Constraints help protect data against concurrency bugs

Some invariants can be expressed using constraints:

~~~sql
ALTER TABLE stock
ADD CONSTRAINT chk_stock_non_negative
CHECK (on_hand >= 0);

ALTER TABLE stock
ADD CONSTRAINT chk_reserved_non_negative
CHECK (reserved >= 0);

ALTER TABLE stock
ADD CONSTRAINT chk_reserved_not_over_on_hand
CHECK (reserved <= on_hand);
~~~

Constraints act as a last line of defense allowing the database to reject invalid states. They do not replace the domain model because database constraints cannot fully express business reasons, behaviors, permissions, or events to be emitted.

### 10.2. Unique constraints protect uniqueness

If each Reservation ID must be unique within a Stock, the database can enforce a unique constraint on the `(stock_id, reservation_id)` pair.

Checking duplicates in code provides user-friendly messages, but two concurrent transactions can both pass the pre-write check. A unique constraint resolves the race at the storage layer.

### 10.3. Conditional updates

For simpler models, an atomic conditional update statement can be used:

~~~sql
UPDATE stock
SET reserved = reserved + :quantity
WHERE stock_id = :stockId
  AND on_hand - reserved >= :quantity;
~~~

If 1 row is updated, the reservation request was accepted at the data level. If 0 rows are updated, the condition no longer holds or the record does not exist.

This approach must be integrated carefully with creating the `Reservation` and updating the Aggregate's version within the same transaction. If the quantity update succeeds but the Reservation fails to save, the data can still become inconsistent. A single SQL statement must not be treated as a complete solution for every Aggregate invariant.

### 10.4. Avoid multiple uncoordinated direct write paths

If an API, a batch job, and a message consumer all update the `reserved` column directly in different ways, the rules become fragmented. Establish a clear owner for reservation behavior and ensure all write paths follow that contract.

## 11. Transactions and Aggregate Consistency

### 11.1. An Aggregate operation should be persisted atomically

When a behavior modifies multiple components within an Aggregate, those changes must commit or roll back together.

For example, fulfilling a Reservation:

- Transition `Reservation` from `ACTIVE` to `FULFILLED`.
- Decrease `onHand`.
- Ensure `reserved` does not exceed `onHand`.
- Record the corresponding business event if needed.

If only part of the change is saved, the Aggregate state can become inconsistent.

### 11.2. Transaction boundaries usually enclose one Aggregate

DDD encourages treating an Aggregate as the consistency boundary for invariants that must be protected synchronously. A use case typically loads one Aggregate, invokes a behavior, and persists it within one transaction.

Do not hold a transaction open across calls to external services. Network communication can be slow, time out, or fail; holding database locks during that time easily causes bottlenecks.

### 11.3. Do not confuse a database transaction with a long-running business process

An order may require reserving stock, authorizing payment, confirming the order, and creating a shipment. That is a process spanning multiple Aggregates or Bounded Contexts.

It is not necessary to lock all data and maintain a single transaction for the entire process. Instead, each Aggregate protects its own invariants; a Process Manager or Saga coordinates the steps and runs compensating actions when needed.

## 12. Cross-Aggregate Invariants and Eventual Consistency

### 12.1. When a rule crosses Aggregate boundaries

Suppose an order contains three SKUs across two warehouses. Each `Stock` Aggregate can reserve inventory independently. However, the business wants the entire order confirmed only if all order lines are reserved.

This is a cross-Aggregate coordination rule. `Order` should not directly mutate `Stock` data; `Stock` should not confirm commercial orders either.

A coordination process can:

1. Send reservation requests to each `Stock` Aggregate.
2. Collect the reservation outcomes.
3. If all succeed, proceed to confirm the order.
4. If some fail, release the Reservations already created according to policy.
5. Record the final outcome of the process.

### 12.2. Eventual consistency can be appropriate

When Aggregates update independently, there can be a window during which one side has changed while another side has not yet received the update.

This is eventual consistency if the system has mechanisms for delivery, retry, and event processing so that projections or related states converge over time.

You must define:

- What does the pending state mean?
- How long until an outcome must be reached?
- How is an unresponsive step handled?
- Can it be canceled or compensated?
- What status does the user see while waiting?

Eventual consistency does not mean accepting corrupt data indefinitely. The process must take responsibility for handling stuck states and late-arriving outcomes.

### 12.3. Use a Saga or Process Manager to coordinate

A Saga or Process Manager tracks multi-step progress, dispatches the next command, and handles compensating actions.

For example, if stock is reserved at warehouse A but fails at warehouse B, the Process Manager can request releasing the Reservation at warehouse A. Releasing is itself a business behavior and may require retry handling.

A Saga does not create an atomically enforced global invariant. It manages progress so the system reaches a consistent outcome over time according to defined policies.

## 13. Common Mistakes

### Checking invariants only in the UI

Another API or job can bypass the UI. Invariants must be protected in the model and at the appropriate storage layer.

### Putting every rule inside the Aggregate Root

The Aggregate Root protects invariants of its Aggregate, but it does not need to contain every business rule of the enterprise. Rules coordinating multiple Aggregates may belong in an Application Service, Domain Service, or Process Manager.

### Overly large Aggregates

An Aggregate that is too large increases lock contention, data loading overhead, and conflict probability. Group only the objects that must remain consistent together.

### Overly small Aggregates

If an invariant requires multiple objects that are split across multiple Aggregates, the system must perform complex coordination and may expose intermediate states unacceptable to the business.

### Assuming transactions automatically solve all race conditions

Transactions provide isolation and atomic commits, but the outcome depends on isolation levels, queries, and locking strategies. Two transactions can still read the same valid snapshot and write conflicting changes without proper controls.

### Retrying without reloading data

Retrying a command based on stale state can repeat the same error or break invariants. You must reload the Aggregate and invoke behavior on fresh data.

### Holding pessimistic locks across an entire workflow

Holding locks while calling a payment gateway or shipping service can stall the system. Keep transactions short and coordinate external steps using messages or a process manager.

### Assuming database constraints replace the domain model

Constraints protect data, but they do not express domain language and behavior. The domain model still needs to own the decision.

### Publishing events before transaction commit

If an event is published but the transaction saving the Aggregate rolls back, external systems may believe something occurred even though the data was never persisted. You need a safe post-commit event publishing mechanism, often via the Transactional Outbox.

## 14. Testing Invariants and Concurrency

### 14.1. Unit tests for object invariants

Verify that Value Objects reject invalid values:

~~~java
@Test
void quantityCannotBeNegative() {
    assertThrows(
        IllegalArgumentException.class,
        () -> new Quantity(-1)
    );
}
~~~

Verify that `Reservation` cannot transition state a second time:

~~~java
@Test
void releasedReservationCannotBeFulfilled() {
    Reservation reservation = new Reservation("R-1", 2);

    reservation.release();

    assertThrows(
        IllegalStateException.class,
        reservation::fulfill
    );
}
~~~

### 14.2. Unit tests for Aggregate invariants

~~~java
@Test
void stockCannotReserveMoreThanAvailable() {
    Stock stock = new Stock("SKU-1", "WH-HCM", 5);

    stock.reserve("R-1", 3);

    assertThrows(
        InsufficientStockException.class,
        () -> stock.reserve("R-2", 3)
    );

    assertEquals(5, stock.onHand());
    assertEquals(3, stock.reservedQuantity());
    assertEquals(2, stock.availableQuantity());
}
~~~

This test verifies observable behavior: the second request is rejected and `Stock` remains in a valid state.

### 14.3. Integration testing concurrency

Sequential unit tests do not prove the system is safe when two transactions run concurrently. Integration tests with a real database and real transactions are needed to verify:

- Two transactions read the same version.
- One transaction commits first.
- The other transaction hits an optimistic lock conflict or waits on a lock.
- After reloading, invariants still hold.
- Total reserved quantity never exceeds stock on hand.
- The losing request returns a clear outcome.

You can use two threads and a barrier/latch to synchronize the read phase, then have both invoke `reserve`. Verify the final state in the database, not just the in-memory state of each thread.

### 14.4. Property-based testing

For quantity invariants, you can generate random sequences of operations such as `receive`, `reserve`, `release`, and `fulfill`. After each successful operation, verify:

\[
onHand \ge 0
\]

\[
0 \le reserved \le onHand
\]

Invalid operations must be rejected without leaving corrupted state. Property-based testing is useful when there are many combinations of behaviors and states.

## 15. Hands-On Exercise: Protecting E-Wallet Limits

An e-wallet has an available balance and pending transactions. Assumed policies:

- Available balance must not be negative.
- A spending transaction must have a positive amount.
- Total held amount for pending transactions must not exceed the current balance.
- A hold may be released or captured only once.
- Two concurrent spend requests must not both consume the remaining balance.

Perform the following tasks:

1. Identify the invariants belonging to `Money`, `Transaction`, and the `Wallet` Aggregate.
2. Determine whether `Wallet` is the Aggregate Root or if a different boundary is needed.
3. Describe the `hold`, `release`, and `capture` behaviors.
4. Draw the state transition diagram for a hold.
5. Describe the race condition when two requests concurrently spend the remaining balance.
6. Choose optimistic locking or pessimistic locking and explain why.
7. Identify database constraints that can help protect the data.
8. Write unit tests for invariants and integration tests for two concurrent requests.

### 15.1. Analysis hints

One possible breakdown:

| Component | Responsibility |
|---|---|
| `Money` | Monetary amount and valid currency |
| `Wallet` | Balance and total held amount |
| `Transaction` | Lifecycle of a spend request |
| `Wallet` Aggregate Root | Ensures held amount does not exceed balance |
| Application Service | Loads `Wallet`, invokes `hold`/`release`/`capture`, and persists the transaction |
| Database | Version, constraints, and transactions to protect concurrent updates |

If multiple Wallets or multiple payment systems participate in a single transaction, avoid forcing them all into one Aggregate. Design a coordination process, pending states, and compensation according to policy.

## 16. Invariant and Concurrency Design Checklist

Before finalizing an Aggregate, verify:

- Invariants have been enumerated from ubiquitous language and business examples.
- Each invariant has clear ownership and scope.
- Value Objects enforce value validity upon creation.
- Entities protect state and valid transitions.
- The Aggregate Root acts as the entry point for changes to child objects.
- Mutable collections or references are not exposed in ways that break encapsulation.
- Changes that must be consistent together are persisted within one transaction.
- The possibility of concurrent requests targeting the same Aggregate has been evaluated.
- Optimistic or pessimistic locking has been chosen based on contention levels.
- Retries always reload data and re-evaluate invariants.
- Database constraints reinforce conditions expressible at the storage layer.
- Cross-Aggregate rules have coordination and compensation mechanisms.
- Events are published safely only after commit.
- Both invariant unit tests and concurrency integration tests exist.

## Conclusion

Invariants define the conditions that the domain model must always uphold. Value Objects protect individual values, Entities protect lifecycle and state, and Aggregate Roots protect rules spanning multiple objects within one consistency boundary.

When concurrent requests arrive, checking conditions against read data is not enough. The system needs transactions, appropriate versioning or locking, database constraints, and retry logic evaluated on the latest state. For rules spanning multiple Aggregates, use coordination and eventual consistency according to business policy instead of holding a long-running transaction across the entire workflow.

Good design starts with three questions: what must always be true, who is responsible for protecting it, and at what point does the system commit the outcome? Answering those clearly enables the team to choose the right Aggregate boundaries and concurrency mechanisms for the business.

# Verifying Concurrent Updates and Business Conflicts

In Domain-Driven Design, concurrent updates and business conflicts arise when multiple actors act on a model around the same time. The two issues are related yet must be identified in two different languages: **concurrent update** is a concurrency and write-integrity issue; **business conflict** means the new state no longer satisfies business rules at processing time.

This practice places both issues in a single workflow. The goal is to build a domain model with clear consistency boundaries, detect concurrent modifications at the point of write, express business rejections in domain language, and verify behavior with reproducible tests. Within the Domain-Driven Design module, this approach bridges tactical design and practical implementation: Entities and Aggregates define which states must be consistent together; Repositories control persistence; Application Services orchestrate use cases; Domain Events publish outcomes after valid changes.

## 1. Starting from a Scenario with Two Concurrent Updaters

Suppose there is an `Order` Aggregate with states `DRAFT`, `CONFIRMED`, and `CANCELLED`. Two staff members simultaneously open an order currently at version 7.

Person A confirms the order. Concurrently, Person B cancels the order.

If both read version 7 and write back the entire record without concurrency checks, the second write can unintentionally overwrite the first write's result. This is a **lost update**.

If the system uses version control, the first write advances version 7 to 8. The second write still sends `expectedVersion=7`, so the system detects that the data has changed. This is a **concurrency conflict**.

However, after detecting the new version, the system must ask another question: is Person B's operation still valid according to business rules? If the order has already been confirmed, policy may forbid cancellation after handoff to shipping. In that case, the result is a **business conflict** or **business rule violation**, not merely a technical version error.

| Situation | Question to Answer | Issue Type |
|---|---|---|
| Two requests both read version 7 | Which write is allowed to succeed? | Concurrent update |
| Request sends version 7 while DB is at version 8 | Will data be overwritten? | Concurrency conflict |
| Order is already confirmed so cannot be cancelled | Is the action still valid in the domain? | Business conflict |
| Two users both apply the last coupon code | How is the remaining-count rule preserved? | Concurrency + invariant |
| Two requests create the same unique identifier | Who gets to create it? | Constraint + concurrency |
| Another context changed, but read model hasn't received the event | What data can decisions rely on? | Cross-context consistency |

A sound DDD system does not try to collapse all cases into one generic error. Each kind of conflict should be represented at the appropriate layer so callers can handle it properly.

## 2. Distinguishing Stale Read, Lost Update, and Business Conflict

These three concepts are often conflated.

A **stale read** occurs when an actor holds an outdated representation of an Aggregate. Stale data by itself is not an error; it becomes a problem only when the actor uses that data to make a change requiring validation.

A **lost update** occurs when a write based on old state overwrites a change already accepted from another actor. This is a data integrity bug if the system lacks concurrency control.

A **business conflict** occurs when an action is technically executable yet no longer valid under domain rules.

For example:

- A and B both read `quantity=1`.
- A buys the product and writes `quantity=0`.
- B also writes `quantity=0`.

Looking solely at the final value, the system might not notice anything abnormal. Yet two sales consumed a single unit of inventory. This is an invariant violation, even though the `quantity` column still holds a valid value.

Therefore, concurrency verification must protect **state transitions**, not just check whether the final data looks valid.

## 3. Aggregate as the Consistency Boundary of Decisions

The Aggregate is one of the primary mechanisms for bounding the scope where a business decision must be immediately consistent.

For example, if `Order` must guarantee that:

- only an order in `DRAFT` can be confirmed;
- total amount must match line items;
- an order transitions to `CONFIRMED` at most once;
- confirming must emit `OrderConfirmed`;

then these rules should be enforced inside the `Order` Aggregate.

A small Aggregate keeps each write's scope clear. An overly large Aggregate increases contention because unrelated operations fight over the same version. An overly small Aggregate pushes invariants across multiple transactions or contexts and makes verification harder.

You can use these questions when determining boundaries:

1. Which rules must hold true immediately after a single commit?
2. Which states must be inspected together?
3. Who owns the decision?
4. If two commands occur concurrently, which Aggregate decides the winning command?
5. Which parts can become eventually consistent via Domain Events?

Aggregate boundaries should derive from invariants and business behaviors first, and only then pick the appropriate locking or versioning mechanism.

## 4. Optimistic Concurrency Control via Version

For many business systems, optimistic concurrency control is a practical choice when conflicts happen occasionally rather than constantly.

Each Aggregate has a version. When a client reads the Aggregate at version 7, the command carries the expectation that the write operates on version 7.

Basic flow:

1. Read the Aggregate and current version.
2. Build a command from the user's intent.
3. Load the Aggregate by identity.
4. Validate the command inside the Aggregate.
5. Save the Aggregate on condition that the version still equals the version read.
6. If the condition holds, commit the change and increment the version.
7. If the condition fails, return a concurrency conflict.
8. Only after a successful commit, publish Domain Events externally.

The write condition can be visualized as:

```text
UPDATE orders
SET state = :newState,
    version = version + 1
WHERE id = :orderId
  AND version = :expectedVersion
```

If affected rows equals 1, the write won.

If affected rows equals 0, the Aggregate changed since being read. The persistence adapter must raise a concurrency conflict instead of overwriting.

Critically, `version` is not a business rule. It is a technical mechanism protecting the application of a business decision against the exact version that decision observed.

## 5. Putting Expected Version in the Repository

The Application Service orchestrates the use case, while the Repository should hide persistence details.

A simple contract might be:

~~~java
public interface OrderRepository {
    Order get(OrderId id);

    void save(Order order, long expectedVersion);
}
~~~

The Aggregate carries the version it was loaded with:

~~~java
public final class Order {
    private final OrderId id;
    private OrderState state;
    private long version;

    public Order(OrderId id, OrderState state, long version) {
        this.id = id;
        this.state = state;
        this.version = version;
    }

    public void confirm() {
        if (state != OrderState.DRAFT) {
            throw new OrderBusinessConflict(
                "Only orders in DRAFT state can be confirmed"
            );
        }

        state = OrderState.CONFIRMED;
    }

    public OrderId id() {
        return id;
    }

    public long version() {
        return version;
    }

    public OrderState state() {
        return state;
    }
}
~~~

The repository adapter can perform version checks at the persistence layer:

~~~java
public final class JdbcOrderRepository implements OrderRepository {
    private final OrderStore store;

    @Override
    public Order get(OrderId id) {
        return store.findById(id);
    }

    @Override
    public void save(Order order, long expectedVersion) {
        int updated = store.updateWithExpectedVersion(
            order.id(),
            order.state(),
            expectedVersion
        );

        if (updated == 0) {
            throw new ConcurrentAggregateUpdate(
                "Order was modified by another transaction"
            );
        }
    }
}
~~~

In this example, `ConcurrentAggregateUpdate` is not a business error. It informs the application layer that the command was constructed against a stale version.

If using JPA, `@Version` can provide optimistic locking in the persistence adapter. The domain model should keep its own business language, while `@Version` mapping belongs to the persistence model when the architecture separates the two models.

## 6. Commands Should Express Intent, Not Carry a Full Aggregate Snapshot

An error-prone API pattern accepts the entire Aggregate state from the client and saves it back. This raises the risk of lost updates because clients may resubmit outdated data.

Instead, commands should express intent:

~~~java
public record ConfirmOrder(
    OrderId orderId,
    long expectedVersion
) {}
~~~

Application Service:

~~~java
public final class ConfirmOrderHandler {
    private final OrderRepository orders;
    private final DomainEventPublisher events;

    public void handle(ConfirmOrder command) {
        Order order = orders.get(command.orderId());

        order.confirm();

        orders.save(order, command.expectedVersion());

        events.publish(new OrderConfirmed(order.id()));
    }
}
~~~

In production implementations, event emission must be tied to the transaction or a transactional outbox to avoid committed state with lost events. The exact pattern depends on infrastructure, yet the DDD principle remains: publish only outcomes accepted by the Aggregate and confirmed by persistence.

You can alternatively let the Repository read the expected version from the loaded Aggregate instead of the command. When doing so, ensure the request has verified that the client is acting on the intended version. Which API shape to choose is an architectural decision; what must hold is never letting persistence silently overwrite a different version.

## 7. HTTP APIs Can Use ETag to Carry Version

If a UI reads an order and later sends a command, HTTP can carry the version via ETag.

Example:

~~~text
GET /orders/42

ETag: "order-42-v7"
~~~

When the user confirms:

~~~text
POST /orders/42/confirmation

If-Match: "order-42-v7"
~~~

If the version has moved to 8, the API can return `412 Precondition Failed` because the client's precondition is no longer met.

Another API might use `409 Conflict` to represent a concurrency conflict at the application business level. What matters is contract consistency so clients know what to do next.

You can distinguish:

| HTTP | Common Meaning |
|---|---|
| 400 | Structurally invalid command |
| 404 | Aggregate does not exist |
| 409 | State or concurrency conflict requiring handling |
| 412 | Precondition such as `If-Match` no longer holds |
| 422 | Syntactically valid data failing business rules, if API adopts this semantics |

Do not make clients guess error types from free-form messages. Provide stable error codes.

Example:

~~~json
{
  "code": "CONCURRENT_UPDATE",
  "message": "The order has changed. Please reload before confirming.",
  "resource": "Order",
  "resourceId": "42"
}
~~~

For business conflicts:

~~~json
{
  "code": "ORDER_ALREADY_CONFIRMED",
  "message": "The order is already confirmed and cannot transition again.",
  "resource": "Order",
  "resourceId": "42"
}
~~~

## 8. Concurrency Conflicts and Business Conflicts Must Have Separate Paths

Suppose a user submits `ConfirmOrder` with version 7.

### Case A: Version Has Already Become 8

Persistence rejects the update because `expectedVersion=7`.

Outcome:

~~~text
CONCURRENT_UPDATE
~~~

The client should reload the latest state and ask the user to decide again if the action cannot be automatically merged.

### Case B: Version Is Still 7, but State No Longer Permits Confirmation

The Aggregate can reject:

~~~text
ORDER_CANNOT_BE_CONFIRMED
~~~

This is a business conflict.

### Case C: Version Became 8 and the New State Also Disallows Confirmation

Both conditions may apply, yet if persistence detects the version mismatch before the Aggregate evaluates against the new state, the application layer must decide its strategy.

A safe strategy is not to automatically retry business commands on concurrency conflicts. You can reload the Aggregate and let the user or a business policy decide whether to re-run the intent.

This point is crucial: **retrying a command is not always safe**.

For instance, `IncreaseQuantity(1)` may retain clear intent after a reload. However, `SetPrice(100)` could overwrite someone else's new pricing decision. `ConfirmOrder` could become nonsensical after the order was cancelled.

## 9. Never Rely Solely on a Pre-Check to Protect an Invariant

A common mistake is checking a condition before writing:

~~~text
if remainingSeats > 0
    create reservation
~~~

Two requests can simultaneously read `remainingSeats = 1`.

Both see the condition as true.

Both create a reservation.

The pre-check was true at read time yet false at commit time.

Invariants must be enforced at the write boundary.

Three common ways:

1. Group state and behavior inside one Aggregate with optimistic concurrency.
2. Use constraints or atomic updates at the persistence boundary.
3. Use appropriate locking if the invariant demands stricter locking.

Atomic update example:

~~~text
UPDATE inventory
SET remaining = remaining - 1
WHERE sku = :sku
  AND remaining > 0
~~~

If updated rows equals 0, the request cannot claim another unit. This is persistence protecting a technical invariant.

If rules are more complex, revisit the Aggregate boundary instead of adding scattered check queries.

## 10. Unique Constraints Are Part of the Concurrency Strategy

Suppose the business requires `email` or `externalReference` to be unique.

Checking:

~~~text
SELECT COUNT(*) FROM customers WHERE email = :email
~~~

and then inserting still has a race condition.

Both transactions can observe zero rows.

A safer approach is adding a unique constraint in the database and translating constraint violations into meaningful error codes in the adapter.

~~~text
CREATE UNIQUE INDEX ux_customer_email
ON customer(email)
~~~

In DDD, database constraints do not replace the domain model. They are the final guardrail for an invariant that persistence can enforce directly.

A layered rule distribution might look like:

| Rule | Primary Enforcement Point |
|---|---|
| Order status permits confirmation | Aggregate |
| Total amount is non-negative | Value Object/Aggregate |
| ID unique across entire database | Persistence constraint |
| One reservation belongs to one order | Aggregate or persistence depending on ownership |
| Does not exceed credit limit | Aggregate or Domain Service with needed data |
| Do not double-book the same slot | Aggregate/persistence depending on model |
| Another context's state changed | Integration policy/read model/process |

## 11. Pessimistic Locking Fits Only When Contention and Retry Costs Are High

Optimistic concurrency works well when transactions rarely collide.

If a resource experiences very high contention, continuous retries can cost more than holding a short-lived lock.

Pessimistic locking can use:

~~~text
SELECT ...
FROM inventory
WHERE sku = :sku
FOR UPDATE
~~~

The transaction holds the lock until commit or rollback.

Advantages:

- Clearer serialization of decisions in high-contention spots.
- Fewer transaction failures caused by conflicts.
- Useful for scarce, heavily contested resources.

Costs:

- Long locks reduce throughput.
- Deadlocks can occur.
- Long-running locked transactions easily bottleneck the system.
- Unsuitable when transactions must wait on networks or external service calls.

Never hold database locks while calling APIs from another context. If a use case coordinates multiple contexts, consider a process manager, Saga, or eventual consistency instead of stretching transactions.

## 12. Do Not Use Distributed Locks to Hide an Unclear Aggregate Boundary

When multiple services edit the same resource, a common reflex is adding a distributed lock.

Locks can help in certain infrastructure scenarios, but they do not answer the business question:

> Who owns the invariant?

If `Order`, `Inventory`, and `Payment` all need the same lock for one operation to finish, the Aggregate boundaries or bounded context boundaries may not be clearly modeled yet.

For example:

- Sales owns order decisions.
- Inventory owns available stock.
- Payment owns authorization.

A `ConfirmOrder` action can emit events or commands so each context acts under its own responsibility. If the business requires rolling back everything as a single distributed transaction, prove that it is genuinely an immediate invariant rather than a workflow that can converge eventually.

Distributed locks should be an intentional choice, not a substitute for a domain model.

## 13. Business Conflicts Should Appear in Domain Language

Never return a generic error like:

~~~text
IllegalStateException
~~~

and force the UI to guess what it means.

Define domain errors:

~~~java
public final class OrderBusinessConflict extends RuntimeException {
    public OrderBusinessConflict(String message) {
        super(message);
    }
}
~~~

Conflict types can carry stable codes:

| Code | Meaning |
|---|---|
| `ORDER_ALREADY_CONFIRMED` | Order is already confirmed |
| `ORDER_ALREADY_CANCELLED` | Order is already cancelled |
| `ORDER_CANNOT_BE_CONFIRMED` | Current state does not permit confirmation |
| `CREDIT_LIMIT_EXCEEDED` | Insufficient credit limit |
| `RESERVATION_UNAVAILABLE` | Resource no longer available |
| `PROMOTION_EXHAUSTED` | Promotion quota exhausted |
| `CONCURRENT_UPDATE` | Aggregate changed since observed version |

This establishes a Ubiquitous Language across code, APIs, and tests.

## 14. Retries Must Depend on Command Semantics

Not every concurrency conflict should be retried automatically.

You can categorize:

| Command | Auto-Retry After Reload | Rationale |
|---|---|---|
| `IncrementCounter(1)` | Possibly | Intent may still remain valid |
| `AddLine(product, quantity)` | Possibly, if policy allows | Intent is relatively independent |
| `ConfirmOrder` | Usually no | New state may change the decision |
| `SetPrice(100)` | Usually no | Risks overwriting newer decisions |
| `CancelOrder` | Depends on rules | May no longer be valid |
| `ReserveSlot(slotId)` | Should not auto-retry | Slot may already be taken by someone else |

If retrying, cap attempts and avoid repeating side effects.

A safe flow:

~~~text
read version 7
        |
        v
apply command
        |
        v
save expectedVersion=7
        |
   +----+----+
   |         |
 success   conflict
   |         |
   v         v
commit     reload
event      evaluate policy
              |
        +-----+------+
        |            |
      retry        reject
~~~

Retries should remain an application-layer policy. The Aggregate must still enforce rules every time a command is applied.

## 15. Idempotency and Concurrency Solve Two Different Problems

Idempotency handles the same command being delivered multiple times.

Concurrency control prevents two valid updates based on the same version from overwriting each other.

For example, a client sends:

~~~text
POST /payments
Idempotency-Key: pay-7f31
~~~

A request timeout causes the client to resend with the same key.

If the server already processed the first request, the second request should return the stored outcome or an equivalent result per contract.

However, if two users genuinely send two distinct commands, two different idempotency keys do not solve concurrency.

Thus a payment use case may need all of:

- idempotency key at the application/API boundary;
- optimistic concurrency on the Payment Aggregate;
- unique constraint on provider transaction ID;
- business rule preventing capture from exceeding authorization.

## 16. Verifying Conflicts Inside the Aggregate

Unit tests should prove invariants and state transitions.

Example:

~~~java
class OrderTest {

    @Test
    void cannot_confirm_cancelled_order() {
        Order order = Order.cancelled(
            new OrderId("42"),
            7
        );

        assertThatThrownBy(order::confirm)
            .isInstanceOf(OrderBusinessConflict.class)
            .hasMessageContaining("cannot be confirmed");
    }

    @Test
    void confirmation_changes_state() {
        Order order = Order.draft(
            new OrderId("42"),
            7
        );

        order.confirm();

        assertThat(order.state())
            .isEqualTo(OrderState.CONFIRMED);
    }
}
~~~

This test does not touch a database. It proves the rule belongs to the Aggregate.

## 17. Verifying Optimistic Concurrency in the Repository Adapter

Integration tests should prove two transactions on the same version cannot both commit.

You can simulate:

~~~java
@Test
void second_update_with_stale_version_is_rejected() {
    Order first = repository.get(new OrderId("42"));
    Order second = repository.get(new OrderId("42"));

    first.confirm();
    repository.save(first, 7);

    second.cancel();

    assertThatThrownBy(() -> repository.save(second, 7))
        .isInstanceOf(ConcurrentAggregateUpdate.class);
}
~~~

This test needs real persistence or a suitable adapter test to prove that `WHERE version = expectedVersion` is actually enforced.

If you merely mock the Repository and configure the mock to throw an exception, the test does not verify database concurrency behavior.

## 18. Verifying Business Conflicts After Reload

An important test is ensuring reload is not blindly assumed to succeed.

Example:

~~~java
@Test
void reload_after_concurrency_conflict_can_reveal_business_conflict() {
    Order first = repository.get(new OrderId("42"));
    Order second = repository.get(new OrderId("42"));

    first.confirm();
    repository.save(first, 7);

    assertThatThrownBy(() -> repository.save(second, 7))
        .isInstanceOf(ConcurrentAggregateUpdate.class);

    Order latest = repository.get(new OrderId("42"));

    assertThatThrownBy(latest::confirm)
        .isInstanceOf(OrderBusinessConflict.class);
}
~~~

In practice, if `second` were a `CancelOrder` command, the reload outcome might differ. Retry policies must depend on **intent** and the latest state.

## 19. Using Concurrent Two-Transaction Tests Instead of Sequential Calls Only

A stronger test spawns two transactions running concurrently.

~~~java
ExecutorService executor = Executors.newFixedThreadPool(2);

Future<?> first = executor.submit(() ->
    confirm(orderId, 7)
);

Future<?> second = executor.submit(() ->
    cancel(orderId, 7)
);

List<Result> results = List.of(
    getResult(first),
    getResult(second)
);

assertThat(results)
    .filteredOn(Result::isSuccess)
    .hasSize(1);

assertThat(results)
    .filteredOn(Result::isConcurrencyConflict)
    .hasSize(1);
~~~

Control the test so it does not rely excessively on random timing. The aim is establishing a clear barrier: both transactions read the same version before either is allowed to write.

A test pattern can use latches:

~~~java
CountDownLatch loaded = new CountDownLatch(2);
CountDownLatch release = new CountDownLatch(1);
~~~

Each worker signals that it loaded version 7, then both are released together. The test becomes much more meaningful because it deliberately reproduces the race condition.

## 20. Sequence Diagram for Optimistic Concurrency

~~~mermaid
sequenceDiagram
    participant A as User A
    participant B as User B
    participant API as Application
    participant DB as Order Repository

    A->>API: ConfirmOrder(order=42, expectedVersion=7)
    B->>API: CancelOrder(order=42, expectedVersion=7)

    API->>DB: Load Order 42 version 7
    DB-->>API: Order version 7

    API->>DB: Load Order 42 version 7
    DB-->>API: Order version 7

    API->>DB: Save Confirm, expectedVersion=7
    DB-->>API: Success, version=8

    API->>DB: Save Cancel, expectedVersion=7
    DB-->>API: 0 rows updated

    API-->>B: CONCURRENT_UPDATE
    API-->>A: OrderConfirmed
~~~

The diagram shows that conflicts are detected at the point of write. You do not have to predict beforehand which request wins; the database or persistence mechanism determines which transaction commits first.

## 21. When Multiple Aggregates Participate in One Use Case

A use case may touch multiple Aggregates:

~~~text
PlaceOrder
  |
  +-- Order
  +-- Inventory
  +-- CustomerCredit
~~~

Do not merge everything into one big Aggregate just to avoid concurrency conflicts.

If `Order` can only be confirmed when:

- Inventory has enough stock;
- Credit has sufficient limit;
- Payment is authorized;

determine which parts are immediate invariants of one Aggregate and which parts form a cross-context workflow.

One direction could be:

~~~mermaid
flowchart LR
    C[Confirm Order] --> O[Order Aggregate]
    O --> E[OrderConfirmed]
    E --> I[Inventory]
    E --> P[Payment]
    I --> IE[InventoryReserved]
    P --> PE[PaymentAuthorized]
    IE --> W[Process Policy]
    PE --> W
    W --> F[Order Fulfillment Ready]
~~~

Here, contexts can reach final states via events. If a step fails, a policy can execute appropriate compensation.

This differs from using concurrency locks to force three Aggregates into one large transaction.

## 22. Cross-Context Business Conflicts Need Dedicated Contracts

For example, Sales sends a stock reservation request to Inventory.

Sales may know:

~~~text
OrderConfirmed
~~~

Inventory may reply:

~~~text
ReservationRejected
reason=OUT_OF_STOCK
~~~

Sales should not directly read Inventory's internal state and decide on Inventory's behalf.

Contracts should use stable integration language:

~~~json
{
  "type": "ReservationRejected",
  "reservationId": "R-42",
  "orderId": "O-42",
  "reason": "OUT_OF_STOCK"
}
~~~

Then Sales applies its own policy:

~~~text
ReservationRejected
        |
        v
Order = WaitingForInventoryFailure
        |
        v
Notify customer / cancel / manual review
~~~

Inventory's conflict does not turn into a cross-context exception. It becomes a contracted business outcome.

## 23. Cross-Context Consistency Cannot Be Solved with a Single Version

Each Aggregate can have its own version.

For example:

~~~text
Order version = 12
InventoryReservation version = 4
PaymentAuthorization version = 9
~~~

There is no reason to treat these three numbers as one system-wide version.

If you need to track workflow progress, use process state:

~~~text
OrderFulfillmentProcess
    orderId
    reservationStatus
    paymentStatus
    fulfillmentStatus
~~~

Process state represents business progress, whereas each Aggregate's version protects concurrency at that Aggregate's boundary.

These are two distinct concepts and should be named differently in code.

## 24. Do Not Treat Version as Something Users Must Understand

Version is a concurrency control mechanism.

The UI can display:

~~~text
"This order was updated by someone else. Please reload to see the latest changes."
~~~

There is no need to display:

~~~text
"ExpectedVersion 7 did not match ActualVersion 8"
~~~

However, logs and telemetry should preserve technical details:

~~~text
resource=Order
id=42
expectedVersion=7
actualVersion=8
command=ConfirmOrder
correlationId=...
~~~

This helps investigate contention without leaking persistence details into the user's domain language.

## 25. Monitoring Contention to Detect Aggregate Boundary Issues

Rising concurrency conflicts can be a signal to revisit the model.

Useful metrics:

| Metric | Question |
|---|---|
| Concurrency conflicts / Aggregate | Which Aggregate experiences high contention? |
| Retry rate | Is the retry policy too aggressive? |
| Business conflict rate | Which rule rejects most frequently? |
| Transaction duration | Are transactions holding resources too long? |
| Lock wait | Is pessimistic locking causing bottlenecks? |
| Unique constraint violations | Is there a race condition or UX causing duplicates? |
| Event processing delay | Is cross-context state too stale? |

If a very large Aggregate has a high conflict rate, multiple use cases may not truly need the same transaction boundary.

If conflict rates are low while business conflicts are high, the issue may lie in the workflow or UX.

Metrics help separate the two root causes.

## 26. Verification Workflow from Command to Persistence

You can apply the following steps for any use case with concurrency risk:

### Step 1: Write the Invariants

Example:

~~~text
An Order can be Confirmed only once.
A Cancelled Order cannot be Confirmed.
~~~

### Step 2: Identify the Aggregate Owner

~~~text
Order Aggregate
~~~

### Step 3: Define the Command

~~~text
ConfirmOrder(orderId, expectedVersion)
~~~

### Step 4: Check Domain Rules

The Aggregate decides whether the command is valid on the loaded state.

### Step 5: Check Concurrency

The Repository saves using the expected version.

### Step 6: Check Persistence Constraints

If there is a unique invariant that the database can protect, add a constraint.

### Step 7: Commit and Emit Events

Publish outcomes only after persistence confirms the change.

### Step 8: Test Failure Paths

Test at least:

- stale version;
- invalid state;
- duplicate requests;
- unique constraint races;
- retries;
- cross-context rejections if the use case integrates externally.

## 27. Decision Table for a Use Case

| Condition | Action |
|---|---|
| Aggregate does not exist | Return Not Found |
| Matching version + valid command | Commit |
| Version mismatch | Concurrency Conflict |
| Matching version + invalid business rule | Business Conflict |
| Unique constraint fails | Translate into conflict with stable code |
| Timeout after commit before response | Use idempotency or status query |
| Event publish fails after commit | Use outbox or reliable publication mechanism |
| Other context rejects | Transition into process state/event per contract |
| Retrying command could change intent | Do not auto-retry; ask for fresh decision |

## 28. Complete Example: Confirm Order

A handler can be structured as:

~~~java
public final class ConfirmOrderHandler {
    private final OrderRepository orders;
    private final Outbox outbox;

    public ConfirmOrderResult handle(ConfirmOrder command) {
        Order order = orders.get(command.orderId());

        order.confirm();

        orders.save(
            order,
            command.expectedVersion()
        );

        outbox.appendAll(order.pullDomainEvents());

        return ConfirmOrderResult.success(
            order.id(),
            order.version()
        );
    }
}
~~~

The persistence adapter performs the optimistic check:

~~~java
public int updateWithExpectedVersion(
    Order order,
    long expectedVersion
) {
    return jdbc.update("""
        UPDATE orders
        SET state = ?, version = version + 1
        WHERE id = ?
          AND version = ?
        """,
        order.state().name(),
        order.id().value(),
        expectedVersion
    );
}
~~~

If the result is 0:

~~~java
throw new ConcurrentAggregateUpdate(
    order.id(),
    expectedVersion
);
~~~

If the result is 1:

~~~text
Order state changed
version incremented
domain event stored
transaction committed
~~~

This makes the concurrency verification point explicit and testable.

## 29. Avoid Holding Transactions Across Network Calls

A dangerous flow is:

~~~text
BEGIN DB TRANSACTION
    load Order
    lock Order
    call Payment API
    wait
    call Inventory API
    wait
    update Order
COMMIT
~~~

The database transaction may hold locks for the entire network duration.

If Payment or Inventory slows down, contention rises.

An alternative is splitting the workflow:

~~~text
ConfirmOrder
    |
    v
Order -> PendingFulfillment
    |
    +--> Payment command
    |
    +--> Inventory command
    |
    v
Domain Events
    |
    v
Process Policy
    |
    v
Order -> Confirmed / Failed
~~~

The right design depends on business requirements. If immediate atomicity is genuinely needed, prove that the changes belong to the same consistency boundary and accept the corresponding transaction cost.

## 30. Common Mistakes

### 30.1 Checking Version Only in the UI

The UI can send the version, yet persistence must still enforce the write condition. Clients cannot be trusted to guarantee concurrency.

### 30.2 Simply Reading and Writing the Whole Row

This easily causes lost updates without a version or atomic condition.

### 30.3 Auto-Retrying Every Conflict

Retries can turn an old decision into a new decision the user never approved.

### 30.4 Using Technical Exceptions as Ubiquitous Language

`OptimisticLockException` makes sense to a persistence adapter. `CONCURRENT_UPDATE` is a better contract for the application/API layer.

### 30.5 Pulling Every Aggregate into One Transaction

This bloats Aggregates and increases contention merely to avoid workflow modeling.

### 30.6 Checking Uniqueness via SELECT Then INSERT

Race conditions still occur. If the database can protect uniqueness, use a unique constraint.

### 30.7 Holding Locks While Calling External Services

Long locks raise contention and can cause deadlocks or lower throughput.

### 30.8 Not Actually Testing Two Concurrent Transactions

Unit tests prove domain rules, not that the database prevents lost updates.

### 30.9 Lacking Idempotency on Retry-Prone Requests

Timeouts can cause clients to resend commands and trigger duplicate side effects.

### 30.10 Letting Another Context Decide the Owning Context's Invariants

Sales must not infer Inventory's internals on its own. Integration contracts must return outcomes authorized by the owning context.

## 31. Review Checklist

### Domain Model

- [ ] Are invariants written in business language?
- [ ] Is the Aggregate owner of each invariant clear?
- [ ] Do business conflicts carry stable error codes?
- [ ] Do commands express intent rather than full Aggregate snapshots?

### Concurrency

- [ ] Does the Aggregate have a version or equivalent mechanism?
- [ ] Does save check expected version at write time?
- [ ] Are lost updates covered by tests?
- [ ] Is a retry policy defined per command?
- [ ] Has idempotency been evaluated?

### Persistence

- [ ] Do unique invariants have database constraints where appropriate?
- [ ] Does the adapter translate persistence conflicts into proper contracts?
- [ ] Are there integration tests proving atomic updates/optimistic locking?
- [ ] Do transactions avoid holding locks across network calls?

### Cross-Context

- [ ] Does each context have a clear owner for its invariants?
- [ ] Do integration contracts use stable language?
- [ ] Is eventual consistency modeled as process state?
- [ ] Are failure/compensation paths tested?

### API and Operations

- [ ] Are HTTP statuses and error codes consistent?
- [ ] Does the UI guide users on handling stale data?
- [ ] Do logs capture correlation IDs and expected/actual versions where needed?
- [ ] Are metrics tracked for concurrency conflicts and business conflicts?

## 32. Choosing Mechanisms by Conflict Type

You can use the following table as a starting point:

| Problem | Preferred Mechanism |
|---|---|
| Two commands modifying the same Aggregate | Optimistic concurrency |
| An extremely contested resource | Consider pessimistic locking |
| Unique value | Database unique constraint |
| Request may be resent | Idempotency |
| Multi-context workflow | Domain Events + process policy |
| Invariant within a single Aggregate | Aggregate method |
| Invariant spanning multiple Aggregates | Revisit boundaries or use Domain Service/process |
| Side effect after commit | Outbox or reliable publication |
| Read data may be stale | Version/ETag + stale-state policy |

No single mechanism solves every form of concurrency. Every mechanism must tie back to the invariant or failure mode it protects.

## 33. Practice Exercise

Design the `ReserveSeat` use case for a booking system.

Assumptions:

- A `Seat` can be held by only one active reservation.
- Two users can both see the seat as available.
- Reservations expire after a set duration.
- Requests may be resent due to timeouts.
- Booking and Payment reside in different Bounded Contexts.

Answer:

1. Which Aggregate owns the invariant that a seat cannot be reserved twice?
2. Where is the version placed?
3. What fields does the command carry?
4. What happens when expected version is stale?
5. Is a unique constraint needed?
6. What does the idempotency key protect?
7. If payment fails after the seat is reserved, how does the workflow handle it?
8. Which test proves two concurrent requests cannot both win?
9. Which error code represents `SEAT_ALREADY_RESERVED`?
10. Should a database lock be held while calling Payment?

A strong answer explains **why** each mechanism is chosen rather than merely listing technologies.

## 34. A Mental Model for Reviewing Changes

When reviewing a command with concurrency risk, walk through the chain:

~~~text
User Intent
      |
      v
Command
      |
      v
Aggregate Owner
      |
      v
Business Invariant
      |
      v
State Transition
      |
      v
Expected Version
      |
      v
Atomic Persistence Check
      |
      v
Commit
      |
      v
Domain Event
      |
      v
Cross-Context Policy
~~~

If any step lacks a clear answer, that signals a need to clarify the model before adding locks or retries.

## Conclusion

Verifying concurrent updates in DDD begins by identifying **which decisions require consistency** and **which Aggregate owns those decisions**. Optimistic concurrency with versions prevents a command from overwriting a version it never observed. Business conflicts, by contrast, must be expressed by the Aggregate in business language.

When both problems are clearly separated, persistence focuses on write integrity, the domain model focuses on invariants, the application layer decides retries and idempotency, and the integration layer manages outcomes across Bounded Contexts.

A well-designed system does not try to eliminate all contention. It makes contention detectable, testable, and gives each conflict type a clear handling path.

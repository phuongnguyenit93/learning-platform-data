# Resource Contention in Ordering, Inventory, and Payments

## Lesson Objectives

In e-commerce and microservices systems, multiple requests frequently operate on the same finite dataset concurrently: two customers buying the last item, a user clicking Pay twice, two workers processing the same event, or a cancellation request running simultaneously with payment confirmation. Individual requests may each be valid, yet **the interleaving order between them** causes business errors.

This problem area encompasses **concurrency, race conditions, atomicity, and idempotency**. For a system to be reliable, testing endpoints sequentially is not enough. Critical business invariants must be protected right at the data owner, while also preparing for retries, timeouts, duplicate messages, and late responses across services.

This lesson focuses on three tightly coupled resources:

- **Order:** one checkout intent does not create two Orders; statuses never regress illegally.
- **Inventory:** no overselling when two users reserve the last units; never deduct or release stock twice.
- **Payment:** one payment intent does not authorize/capture/refund multiple times illegally; `UNKNOWN` outcomes must be verified.

After this lesson, you can:
1. Identify race conditions using timelines and business invariants.
2. Distinguish unsafe read-modify-write from conditional atomic updates.
3. Choose appropriately among optimistic locking, pessimistic locking, unique constraints, and serialization.
4. Design idempotent reservations, expirations, releases, and payment state machines.
5. Combine local transactions with Sagas, outboxes, inboxes, and reconciliation in Microservices.
6. Build controlled concurrency tests, fault injection, and observability for critical flows.

## 1. What Is a Race Condition?

A race condition occurs when the outcome depends on the ordering/timing of concurrent operations, while the system fails to control that ordering according to protected invariants.

Example when stock has 1 left:

~~~text
Time             Customer A                  Customer B
-------------------------------------------------------------
t0               Read stock = 1
t1                                           Read stock = 1
t2               Check 1 >= 1: OK
t3                                           Check 1 >= 1: OK
t4               Create reservation A
t5                                           Create reservation B
t6               Write stock = 0
t7                                           Write stock = 0
-------------------------------------------------------------
Result: two people were promised the same last unit.
~~~

The bug is not that reading `1` was wrong; each request read accurately at that moment. The bug is that **checking the condition and modifying state** were not executed as one atomic action.

Buggy pseudocode:

~~~java
Stock stock = repository.findBySku(sku);
if (stock.available() >= quantity) {
    stock.setAvailable(stock.available() - quantity);
    repository.save(stock);
    return RESERVED;
}
return OUT_OF_STOCK;
~~~

If two requests read the same version, both can pass the check. Depending on ORM/isolation, bugs manifest as lost updates, over-allocation, or duplicate reservations.

### 1.1. Common Failure Modes

| Failure | Description | Example |
| --- | --- | --- |
| Lost update | Later write overwrites earlier write | Two updates computing from same stale stock |
| Check-then-act race | Check and action are interleaved | Two checkouts both see stock available |
| Duplicate side effect | Same intent executed multiple times | Two payment captures |
| Write skew | Two transactions update different rows based on the same aggregate condition | Workers each claim quota exceeding shared constraint |
| TOCTOU | Condition true when checked, false when used | Price, quota, or order status changed |
| Stale event | Old message acts upon newer state | Cancel event arrives after Confirm |
| Double release | Compensation/release applied twice | Restoring stock twice |
| Concurrent transition | Two state changes compete | `CancelOrder` and `ConfirmOrder` |
| Deadlock | Multiple transactions lock resources in opposite orders | Multi-SKU cart checkout |
| Hot row contention | Many requests contend for one row | Flash-sale SKU, inventory counter |

These failures can happen inside a single service with one DB, and across multiple services when messaging/networks do not guarantee single delivery.

## 2. Start with Business Invariants

Do not pick locking technologies before identifying what **must never go wrong**.

Examples:

**Ordering**
- One checkout intent creates at most one Order.
- A `CONFIRMED` Order must have valid business evidence.
- A `CANCELLED` Order must not automatically revert to `CONFIRMED` via an old callback.

**Inventory**
- `available` quantity is non-negative for stock-tracked items.
- Total active reservations do not exceed allocatable inventory under the defined model.
- One reservation business key must not hold the same stock twice.
- Releasing a reservation increments `available` at most once.

**Payments**
- One business payment intent does not capture money twice due to retries.
- Amount/currency/merchant reference of the same idempotency key must remain unchanged.
- Refunds must not exceed captured amount unless defined by explicit financial rules.
- Final states occur only with evidence from an authoritative source.

From the invariants, determine where to enforce them:
- Can checking/writing be atomic inside one local DB transaction?
- Are unique constraints, row locks, or state-transition guards needed?
- Does the invariant span services and allow temporary asynchrony?
- Can reservations, compensation, and reconciliation converge?
- If intermediate states are unacceptable, should tightly coupled decisions stay in one bounded context?

### 2.1. Never Trust Client-Side Checks

Mobile/Web may show "1 item left" at 10:00:00, yet by 10:00:05 when Place Order is clicked, stock has changed. Client UI is purely informational; stock confirmation must happen at the Inventory owner via concurrency-safe operations.

Similarly, disabling the Pay button after one click helps UX, but is **not** backend double-charge protection. Users can refresh, open two tabs, networks can auto-retry, proxies can replay, or callbacks can arrive multiple times.

## 3. Layers Requiring Concurrency Protection

~~~text
Client / UI
   |   Disable duplicate click, stable checkout ID
   v
API Gateway / BFF
   |   Auth, quotas, deadline, correlation ID
   v
Order Service
   |   Unique checkout key, guarded Order state
   v
Inventory Service
   |   Atomic stock update + unique reservation
   v
Payment Service
   |   Unique payment intent + PSP idempotency
   v
External Payment Provider
       Merchant reference, status inquiry, webhook
~~~

Each layer handles a different part:

- UI reduces duplicate user actions.
- Gateway throttles load, but cannot tell whether every side effect committed.
- Order owns order identity and lifecycle.
- Inventory is the authoritative source for allocatable quantities.
- Payment owns money, references, and PSP reconciliation.
- Databases enforce local transactions/unique constraints.
- Workflow coordinators/Sagas bridge states across owners.

Never offload all concurrency protection onto the gateway or client. **The invariant owner** must enforce protection even when requests arrive by another path.

## 4. Overselling: Two People Buying the Last Unit

Consider `SKU-100` with `available=1`. Two concurrent requests A and B order `quantity=1`. The following code is unsafe:

~~~sql
SELECT available
FROM inventory
WHERE sku = 'SKU-100';

-- Both A and B read available = 1.

UPDATE inventory
SET available = 0
WHERE sku = 'SKU-100';
~~~

The stock predicate is not attached to the `UPDATE`, so both requests can be recorded as successful by the application.

### 4.1. Atomic Conditional Update

A straightforward approach is letting the database check the condition and mutate in **one atomic UPDATE statement**:

~~~sql
UPDATE inventory
SET available = available - :quantity,
    reserved = reserved + :quantity,
    version = version + 1
WHERE sku = :sku
  AND available >= :quantity;
~~~

Then inspect affected rows:
- 1 row: the update satisfied the condition; proceed to write the reservation in the same transaction.
- 0 rows: insufficient stock or SKU does not exist; classify via an appropriate query/contract.
- Never consider the request reserved if the transaction containing the `UPDATE` later rolls back.

This uses atomic writes and conditional predicates at the database, so two requests fighting over `stock=1` cannot **both** decrement `available` to `-1` under standard database row-update semantics.

### 4.2. Never Split Stock Update and Reservation Insert Into Two Transactions

Wrong:

~~~text
Transaction 1:
  UPDATE inventory stock -= quantity
  COMMIT

Transaction 2:
  INSERT reservation
  (unique constraint error)
  ROLLBACK
~~~

When the reservation insert fails, stock was already deducted with no tracking record left to release.

Right in principle:

~~~text
BEGIN local transaction
  Atomic conditional stock decrement
  INSERT unique Reservation(orderId, sku, purpose)
  INSERT Outbox(InventoryReserved), if needed
COMMIT
~~~

If the reservation insert fails and the transaction rolls back, the stock decrement rolls back too. This is an example of local ACID correctly enforcing an invariant inside the Inventory service.

### 4.3. SQL Constraints as the Last Line of Defense

You can add:

~~~sql
ALTER TABLE inventory
ADD CONSTRAINT chk_inventory_available_nonnegative
CHECK (available >= 0);
~~~

A `CHECK` constraint prevents negative `available` even if a code path has a bug. However, it does not prevent **two duplicate reservations** if stock stays non-negative due to a lost update. Both unique business keys and atomic transitions are needed.

Also define quantity units: item, gram, package, or serial number; avoid uncontrolled floating-point types for exact quantities.

## 5. Reservation Model Instead of Untracked Stock Deduction

An inventory model often tracks:
- `on_hand`: physical quantity per authoritative source.
- `reserved`: quantity held for active intents.
- `available`: quantity free to promise to new requests.
- `allocated`/`shipped`: quantity allocated/shipped per workflow.

Exact formulas depend on the domain. For example, if `available = on_hand - reserved - other_holds`, every change must preserve the invariant per the chosen schema. Never both manually edit `available` and inconsistently recompute it from `reserved`.

Illustrative tables:

~~~sql
CREATE TABLE inventory (
    sku VARCHAR(100) PRIMARY KEY,
    available BIGINT NOT NULL CHECK (available >= 0),
    reserved BIGINT NOT NULL CHECK (reserved >= 0),
    version BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE reservations (
    reservation_id VARCHAR(120) PRIMARY KEY,
    tenant_id VARCHAR(80) NOT NULL,
    order_id VARCHAR(120) NOT NULL,
    sku VARCHAR(100) NOT NULL,
    purpose VARCHAR(50) NOT NULL,
    quantity BIGINT NOT NULL CHECK (quantity > 0),
    status VARCHAR(30) NOT NULL,
    expires_at TIMESTAMP,
    version BIGINT NOT NULL DEFAULT 0,
    UNIQUE (tenant_id, order_id, sku, purpose)
);
~~~

Illustrative unique constraint: if an order allows multiple line items of the same SKU or multiple fulfillment attempts, choose an appropriate business key rather than mechanically using `orderId+sku`.

### 5.1. Reservation States

~~~text
REQUESTED
    |
    +--> RESERVED ------> CONFIRMED/ALLOCATED
    |        |
    |        +----------> RELEASED
    |        |
    |        +----------> EXPIRED
    |
    +--> REJECTED
~~~

Not every business needs `REQUESTED`; many cases can decide `RESERVED`/`REJECTED` inside the same local transaction. What matters is guarded transitions where only one path may alter reserved quantity.

### 5.2. Releases Must Be Idempotent

Unsafe release:

~~~java
inventory.setAvailable(
    inventory.available() + reservation.quantity());
reservation.setStatus(RELEASED);
~~~

If two release requests both read `status=RESERVED` and execute the addition, `available` can increment twice.

Use a transaction with a **conditional state transition**:

~~~sql
UPDATE reservations
SET status = 'RELEASED',
    version = version + 1
WHERE reservation_id = :id
  AND status = 'RESERVED';
~~~

Only when `affected rows = 1` do you update `available`/`reserved` in **the same local transaction**:

~~~sql
UPDATE inventory
SET available = available + :quantity,
    reserved = reserved - :quantity,
    version = version + 1
WHERE sku = :sku
  AND reserved >= :quantity;
~~~

If already `RELEASED`, return an idempotent/no-op outcome. If `CONFIRMED`, `EXPIRED`, or absent, never blindly add stock; handle per the state machine.

### 5.3. Competing Release vs. Confirm

An expiration worker calls `EXPIRE` just as Order receives `PaymentAuthorized` and wants to `CONFIRM`:

~~~text
Worker A: EXPIRE Reservation R
Worker B: CONFIRM Reservation R
~~~

If both merely read `status=RESERVED` and write unguarded, you could both restore stock and mark the Order `CONFIRMED`.

Use a single decisive state-transition model, for example:

~~~sql
UPDATE reservations
SET status = 'CONFIRMED',
    version = version + 1
WHERE reservation_id = :id
  AND status = 'RESERVED'
  AND expires_at > CURRENT_TIMESTAMP;
~~~

or `EXPIRE` from `RESERVED` with a time predicate. The winner is whichever performs the valid transition first under the chosen transaction isolation. The loser must read the true state and run compensation/reconciliation if needed.

Never rely on two application nodes' clocks as the sole authority for a competing timeout; establish clear time authority and expiration semantics.

## 6. Multi-SKU Carts and Deadlocks

An order has `SKU-A` and `SKU-B`; two transactions lock in opposite orders:

~~~text
Transaction A:
  Lock SKU-A
  Wait SKU-B

Transaction B:
  Lock SKU-B
  Wait SKU-A

=> Deadlock
~~~

Ways to reduce risk:
- Sort SKUs in a deterministic order before updating.
- Keep transactions short; never call PSPs while holding row locks.
- Set lock wait timeouts.
- Catch and retry **the entire local transaction** when the DB reports deadlock/serialization failure, with a retry budget.
- Avoid locking unnecessary records.
- If reservations span multiple warehouses/owners, evaluate transaction boundaries and compensation.

### 6.1. Must Multi-SKU Orders Be All-or-Nothing or Partial?

This is a business decision:
- If an Order requires all items to be accepted, multiple lines can be reserved in one Inventory DB transaction if they share an ownership boundary.
- If split across independent warehouses, the overall reservation may need a Saga/compensation.
- If partial fulfillment is allowed, each line needs its own state and the API must reflect partial outcomes.

Never "try to roll back via HTTP" a reservation in another service and treat it as local ACID. Compensation itself can fail and must be tracked.

## 7. Optimistic Locking: Record Versioning Against Lost Updates

Optimistic locking fits when conflicts are relatively rare and retry cost is acceptable.

Example: an `orders` table with `version`. Two requests both read `version=5`:

~~~text
Request A reads status=PENDING, version=5
Request B reads status=PENDING, version=5

A updates status=CONFIRMED if version=5
A succeeds, version becomes 6

B updates status=CANCELLED if version=5
B affects 0 rows (conflict)
~~~

SQL:

~~~sql
UPDATE orders
SET status = :new_status,
    version = version + 1
WHERE id = :order_id
  AND version = :expected_version
  AND status = :expected_status;
~~~

`affected rows = 0` means the precondition no longer holds or the row does not exist; the service must re-read state and decide, not blindly auto-retry every transition.

In JPA:

~~~java
@Entity
@Table(name = "orders")
public class OrderEntity {
    @Id
    private String id;

    @Enumerated(EnumType.STRING)
    private OrderStatus status;

    @Version
    private long version;
}
~~~

If an entity is loaded/updated inside a transaction under JPA optimistic locking, `@Version` detects conflicts at flush/commit. Distinguish this exception from business rejections and retry the whole transaction properly if appropriate.

### 7.1. Optimistic Locking Alone Does Not Prevent Double Charges

If two threads handle the same Payment, each calling the PSP first and only saving the version afterward, both can already trigger side effects. A database version conflict after a PSP call cannot roll back the PSP.

**Proper order:** claim/persist the payment intent with a stable identity protected by a local transaction before sending to the PSP, then query/reconcile the provider if the outcome is ambiguous.

## 8. Pessimistic Locking: Locking Before Modifying

Pessimistic locking fits when multiple local operations must be protected under contention or conflicts are very costly.

~~~sql
BEGIN;

SELECT available
FROM inventory
WHERE sku = :sku
FOR UPDATE;

-- Check conditions and write reservation/stock in the same transaction.

COMMIT;
~~~

`FOR UPDATE` typically locks the row until commit/rollback in many relational DBs, though syntax, lock scope, isolation, and timeouts depend on the engine.

Pros:
- Serializes competing operations on the same row via DB mechanisms.
- Easy to protect a sequence of local checks/updates when designed properly.

Cons:
- Wait/lock contention rises on hot SKUs.
- Deadlocks if multiple rows are locked out of order.
- Long-held transactions degrade throughput.
- Database locks cannot span across PSPs/networks to create distributed ACID.

### 8.1. Choosing Optimistic, Pessimistic, or Atomic SQL?

| Scenario | Usually Appropriate Choice |
| --- | --- |
| Decrementing one `available` counter conditionally | Atomic conditional `UPDATE` |
| Entity with rich edits, low contention | Optimistic locking/version |
| Multiple local rows checked in one transaction | Ordered row locks or suitable isolation |
| Very hot SKU | Consider contention, partitioning/buckets, queues/serialization |
| Command with external side effects | Durable intent + idempotency + reconciliation |
| Unique business intent | Unique constraint/atomic claim |
| State transition | Conditional `UPDATE` + version/status guard |

No single lock type is optimal for every endpoint. Prefer simple invariants expressed directly in the database; measure contention and deadlocks before adding complex mechanisms.

## 9. Transaction Isolation Is Not "Just Use SERIALIZABLE"

Isolation levels allow different anomalies depending on the database engine. `READ COMMITTED` can fit conditional atomic updates; `REPEATABLE READ` does not necessarily eliminate all write skew; `SERIALIZABLE` usually offers the strongest within-DB isolation yet can abort/retry transactions.

A write-skew example: two on-call staff; rule requires at least one person always on duty. Two transactions both see two people on duty and each turns off their own status on two different rows. Without protecting the predicate invariant using appropriate isolation/constraints/locking, zero staff may remain on duty.

In e-commerce, aggregate invariants like "total reserved across buckets does not exceed total capacity" also need proper concurrency design; atomic `UPDATE` on a single bucket does not protect the sum across multiple buckets.

Even with `SERIALIZABLE` in Inventory DB, it **does not cover Payments DB, brokers, or PSPs**. Local transaction isolation does not replace Sagas/reconciliation for distributed workflows.

## 10. Ordering: One Checkout Intent Does Not Create Two Orders

Common scenario:
1. User clicks Place Order.
2. Request hits Order Service.
3. Order commits, yet response is lost.
4. User clicks again.
5. Client sends a new request.

If Order Service generates a random ID on every `POST` without recognizing checkout intent, two Orders can be created for the same cart.

The fix is a **stable checkout/idempotency key**:

~~~http
POST /orders
Idempotency-Key: checkout-cart-471-submit-v1
Content-Type: application/json

{
  "cartId": "cart-471",
  "shippingAddressId": "addr-91"
}
~~~

The server scopes the key by tenant/user or account ownership and operation type, compares payload fingerprint, and atomically claims it.

### 10.1. Operation Idempotency Table

~~~sql
CREATE TABLE api_operations (
    tenant_id VARCHAR(80) NOT NULL,
    operation_type VARCHAR(80) NOT NULL,
    idempotency_key VARCHAR(180) NOT NULL,
    request_hash VARCHAR(128) NOT NULL,
    status VARCHAR(30) NOT NULL,
    resource_id VARCHAR(120),
    result_json TEXT,
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL,
    PRIMARY KEY (tenant_id, operation_type, idempotency_key)
);
~~~

Local flow:
- Claim key via `INSERT` with unique constraint.
- Verify fingerprint when key already exists.
- If operation already `SUCCEEDED`, return the old Order ID.
- If `PENDING`, return operation status; do not create a new Order.
- If same key with different payload, return conflict.
- When creating the Order, record the operation and Order in the same transaction if in the same DB.

### 10.2. Do Not Rely Only on Existence Checks

Wrong:

~~~java
if (!operationRepository.existsByKey(key)) {
    createNewOrder();
    operationRepository.save(key);
}
~~~

Two threads can both check and see the key missing. You must enforce DB constraints/atomic inserts and handle conflicts properly.

### 10.3. One Key for One Intent, Not Every Submission

If the checkout intent is identical and needs retry, use the same key. If the user intentionally creates a second order, use a different operation identity. Never reuse the same key with a different payload or unclear scope.

An idempotency key is not a password and does not replace authorization. Knowing someone else's key must never allow reading/receiving another tenant's Order.

## 11. Orders Need a State Machine, Not Arbitrary Status Columns

Illustrative state machine:

~~~text
CREATED
   |
   v
PENDING_INVENTORY
   |
   +------------------------> CANCELLED
   |
   v
PENDING_PAYMENT
   |
   +----------> CANCELLING ---> CANCELLED
   |
   v
CONFIRMED
   |
   v
FULFILLING ---> SHIPPED

PENDING_PAYMENT --timeout--> NEEDS_RECONCILIATION
~~~

Conditions:
- `CONFIRMED` only with inventory and payment evidence per business contract.
- `CANCELLED` must never revert to `PENDING_PAYMENT` from a stale event.
- If `PaymentAuthorized` arrives after Cancel, a void/refund/reconcile policy is required.
- `SHIPPED` cannot be canceled like an unpacked order; a return workflow may be created instead.
- `UNKNOWN`/`RECONCILING` states must be tracked with owners.

### 11.1. Cancel vs. Confirm Race

~~~text
Thread A: PaymentAuthorized → ConfirmOrder
Thread B: User cancels      → CancelOrder
~~~

Both read `Order=PENDING_PAYMENT`. If code merely sets status and saves, the last transition can win uncontrollably.

Guarded SQL transitions:

~~~sql
UPDATE orders
SET status = 'CONFIRMED', version = version + 1
WHERE id = :id
  AND status = 'PENDING_PAYMENT'
  AND version = :expected_version;
~~~

~~~sql
UPDATE orders
SET status = 'CANCELLING', version = version + 1
WHERE id = :id
  AND status IN ('PENDING_INVENTORY','PENDING_PAYMENT')
  AND version = :expected_version;
~~~

Only the transition with `affected rows = 1` is considered to have occurred. The other must read the new state and decide appropriate compensation. This is business ordering at the Order owner, not guessing from timestamps of two HTTP requests.

## 12. Payments: Distinguish Intent, Authorization, Capture, and Refund

Never treat "payment" as a single `paid=true` boolean. A PSP typically involves steps/concepts:
- Payment intent/request.
- Authorization: holding/approving funds per provider contract.
- Capture: executing collection of funds per policy.
- Void/cancel authorization.
- Partial/full refund of captured funds.
- Settlement/reconciliation outside a single HTTP request.

Services need a state model matching the provider and domain:

~~~text
NEW
  |
  v
AUTHORIZING
  |           \
  v            v
AUTHORIZED    REJECTED
  |
  v
CAPTURING
  |          \
  v           v
CAPTURED      UNKNOWN
  |
  v
REFUNDING -> PARTIALLY_REFUNDED / REFUNDED
~~~

This is illustrative; many PSPs have different semantics and states. Do not force a rigid model if the provider supports direct sales, split captures, or other workflows.

### 12.1. Double Authorize/Capture from Concurrent Requests

Two requests with the same `orderId` both call PSP authorize. Without a payment intent identity, the PSP treats them as independent requests.

Required:
1. Stable payment operation ID.
2. Unique constraint per tenant/merchant/order/operation role.
3. Atomic claim in Payments DB.
4. Send the same provider idempotency key/merchant reference if supported by the PSP.
5. For duplicate requests, return `PENDING` or the prior result.
6. Query the PSP by old reference on timeouts.
7. Never generate a new operation ID to "retry to be safe".

### 12.2. Local DB Transaction Does Not Roll Back PSP

~~~text
Payment Service                    PSP
   |
   | Commit Payment(PENDING)
   |
   | -- authorize(key=K) --------->|
   |                               | AUTHORIZED
   | <------ response lost -- X    |
   |
   ? Local Payment remains UNKNOWN.
~~~

You cannot roll back a local database to make a PSP forget an authorization that occurred. When a call times out, the outcome is `UNKNOWN` until an authoritative source confirms.

Never "catch exception and retry with a new UUID" for money. Always use stable references and reconciliation.

## 13. Designing Payment Operation Storage

Illustrative schema:

~~~sql
CREATE TABLE payment_operations (
    operation_id VARCHAR(140) PRIMARY KEY,
    tenant_id VARCHAR(80) NOT NULL,
    order_id VARCHAR(120) NOT NULL,
    action_type VARCHAR(40) NOT NULL,
    amount_minor BIGINT NOT NULL,
    currency VARCHAR(3) NOT NULL,
    request_hash VARCHAR(128) NOT NULL,
    provider_reference VARCHAR(180),
    status VARCHAR(40) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL,
    UNIQUE (tenant_id, order_id, action_type, operation_id)
);
~~~

Unique constraints must reflect business semantics: for example, if partial captures are permitted, multiple capture operations with distinct amounts and references can exist; do not mechanically put `UNIQUE(orderId, CAPTURE)` if the domain allows multiple captures.

### 13.1. Claim Before Side Effect

A use case should:
- Receive a stable `operationId` generated by the coordinator or deterministically derived.
- Validate amount/currency and permissions.
- Atomically claim the operation in a local DB transaction.
- Commit the intent before the PSP call.
- Call the PSP using a stable provider reference.
- Persist the authoritative result in a new transaction.
- On lost response, keep `UNKNOWN` and query back using the old reference.

### 13.2. Concurrent Webhook and Synchronous Response

The PSP may deliver an `AUTHORIZED` webhook before the synchronous HTTP response reaches the Payment Service. Two handlers can update the Payment simultaneously.

Required:
- Verify signature/provenance and prevent replay on webhooks.
- Use provider `eventId` and state version/final-state guards.
- Enforce unique constraints on provider references in the proper scope.
- Accept matching outcomes from both sources as an idempotent transition.
- Never allow a late `PENDING` event to overwrite `AUTHORIZED`/`CAPTURED`.
- If the two sources conflict, route to reconciliation rather than arbitrary last-write-wins.

## 14. Refunds: Contention Between Multiple Refund Requests

Suppose 100,000 minor units were captured; two support agents simultaneously submit refunds of 70,000, or a client retries a refund after timeout.

If each request merely reads `refundable=100,000` and creates a 70,000 refund, 140,000 total can be requested before either state syncs.

An authoritative refund-limit model is needed:
- Total captured, refunded, and outstanding refund intents.
- Atomic claim/decrement of remaining refundable or locking the ledger row.
- Unique refund operation IDs.
- PSP idempotency/reference and reconciliation.
- Release quota reservations only when a refund authoritatively failed.
- Never report refund succeeded while the provider is still `PENDING`/`UNKNOWN`.

Example refund-limit guard inside the same local DB:

~~~sql
UPDATE payment_balances
SET refundable_reserved =
      refundable_reserved + :refund_amount,
    version = version + 1
WHERE payment_id = :payment_id
  AND captured_minor - refunded_minor
      - refundable_reserved >= :refund_amount;
~~~

Verify `affected rows = 1` before creating `RefundOperation` in **the same transaction**. Once the PSP confirms, update `refunded_minor` and decrement `refundable_reserved` per the state machine. If the PSP times out, the quota may need to remain held until reconciliation; never immediately release it and fire a new refund.

## 15. Order, Inventory, and Payment Are Three Transaction Boundaries

A checkout may have these local commits:

~~~text
Order DB:
  Create Order(PENDING) + Outbox(OrderCreated)
  COMMIT

Inventory DB:
  ReserveStock + Reservation + Outbox(InventoryReserved)
  COMMIT

Payment DB:
  Save PaymentIntent(PENDING)
  COMMIT
  Call PSP (side effect outside local transaction)
  Save PaymentResult + Outbox(PaymentAuthorized)
  COMMIT

Order DB:
  Confirm Order + Outbox(OrderConfirmed)
  COMMIT
~~~

There is no single `@Transactional` spanning all of them. Each service protects its own invariants via local transactions. Global coordination happens through a Saga/workflow and events/commands with identities.

### 15.1. Why Not Hold SQL Transactions Open Across the PSP?

If Inventory holds stock locks while waiting 10 seconds on a PSP, other checkouts for the same SKU get blocked. A PSP timeout also does not mean side effects rolled back. Long transactions increase lock waits, connection pressure, and deadlocks.

Keep local transactions short:
- Reserve inventory and commit.
- Payment authorization uses durable intent and dedicated references.
- Workflow decides `CONFIRMED`, `RELEASE`, or `NEEDS_RECONCILIATION` afterward.

### 15.2. What If Immediate Strong Atomicity Is Required?

Some invariants cannot tolerate any intermediate state and have no valid compensation. In that case, re-evaluate bounded contexts: tightly coupled decisions may belong in one service/database transaction rather than being forced across three services. Microservices are not an end in themselves; consistency models must stem from business needs.

## 16. Sagas and Compensation Under Contention

A Saga orchestrates local transactions into a long-running workflow:

~~~text
Create Order
    |
    v
Reserve Inventory
    |
    v
Authorize Payment
    |
    +---- AUTHORIZED ----> Confirm Order
    |
    +---- REJECTED ------> Release Inventory
                                   |
                                   v
                               Cancel Order
    |
    +---- UNKNOWN -------> Reconcile Payment
~~~

Compensation **is not ACID rollback**. Releasing a reservation or voiding a payment is a new business operation, which can fail and has its own operation identity.

### 16.1. Race Between Order Cancellation and Late Payment

The Order has moved to `CANCELLING`, yet a `PaymentAuthorized` event arrives afterward.

One handling approach:
- Order does not jump straight to `CONFIRMED` if the state guard forbids it.
- Coordinator issues a void authorization request if the provider allows and business rules require it.
- Track void outcome; if void times out, hold `UNKNOWN`/`RECONCILING`.
- Transition to final `CANCELLED` only when compensation conditions are met per contract.
- If already captured, a refund may be needed rather than an invalid void.

### 16.2. Compensation Can Be Requested Twice

A `ReleaseReservation` command can be delivered twice via broker redelivery. Inventory must handle it via state guards; `RELEASED` status must never increment `available` again. The same goes for payment refunds: one refund ID must never create two provider refunds on retries.

## 17. Transactional Outbox and Consumer Inbox

If Order DB commits yet the event is never published, Inventory does not know to hold stock. Transactional outbox closes the failure window between **business DB commit** and **message intent**:

~~~text
BEGIN
  INSERT Order(PENDING)
  INSERT Outbox(OrderCreated, stable eventId)
COMMIT

Outbox relay -> Broker -> Inventory consumer
~~~

Brokers/relays can emit duplicate events. Inventory consumers need two levels of idempotency:
1. Message dedup by `eventId`/inbox record.
2. Business dedup by reservation key for Order/SKU/purpose.

### 17.1. Inbox Handling Duplicates in the Same Local Transaction

~~~sql
CREATE TABLE consumer_inbox (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(140) NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

One local transaction can claim the inbox, reserve stock, and write output events together. If a crash happens before commit, broker redelivery re-runs it; if a crash happens after commit before ACK, the consumer sees the inbox record and avoids reserving again.

Never record the inbox in transaction A and reserve stock in transaction B without a recovery protocol: crashing in between makes retries think it was processed when stock was never reserved.

### 17.2. Event Ordering

`OrderCreated` v1 and `OrderCancelled` v2 can arrive out of order. State transitions should carry aggregate versions/sequences and local guards. Kafka partition-key ordering helps within a partition, yet does not eliminate duplicates, retries, or side effects outside the broker.

## 18. Unknown Outcomes on Network Failures

A timeout never proves failure:

~~~text
Client/Order                      Inventory/Payment
    |                                   |
    | --- POST operation K -----------> |
    |                                   | COMMIT / PSP side effect
    | <----- response lost ------ X     |
    |                                   |
    | Timeout                           |
    ? Did K execute or not?             |
~~~

A reliable API should support:
- Stable idempotency key or client operation ID.
- `PENDING`/`UNKNOWN` responses while no final conclusion exists.
- Status lookup by operation ID/key.
- Key retention long enough for retries/recovery.
- Reconciliation from the authoritative owner/provider.

If `GET` status returns 404 from a lagging read replica, never assume the operation does not exist. Understand the consistency semantics of status endpoints.

### 18.1. Retrying Without Idempotency Is Dangerous

Wrong:

~~~java
for (int i = 0; i < 3; i++) {
    paymentClient.capture(UUID.randomUUID().toString(), cmd);
}
~~~

Each attempt carries a different identity, so the PSP can treat them as independent captures.

Right in principle:

~~~java
String stableOperationId = checkout.captureOperationId();
paymentClient.capture(stableOperationId, cmd);
~~~

Keeping the key alone is still not enough: the provider/service must **actually enforce idempotency**, along with retry budgets and verification of ambiguous outcomes.

## 19. Spring Boot: Reserving Stock via Atomic SQL

A Spring Data JDBC/JPA repository can run a conditional update. Example:

~~~java
public interface InventoryRepository
        extends JpaRepository<InventoryEntity, String> {

    @Modifying
    @Query(value = """
        UPDATE inventory
        SET available = available - :quantity,
            reserved = reserved + :quantity,
            version = version + 1
        WHERE sku = :sku
          AND available >= :quantity
        """, nativeQuery = true)
    int tryReserve(
        @Param("sku") String sku,
        @Param("quantity") long quantity);
}
~~~

Use case:

~~~java
@Service
public class ReserveStockUseCase {
    private final InventoryRepository inventory;
    private final ReservationRepository reservations;
    private final OutboxRepository outbox;

    public ReserveStockUseCase(
            InventoryRepository inventory,
            ReservationRepository reservations,
            OutboxRepository outbox) {
        this.inventory = inventory;
        this.reservations = reservations;
        this.outbox = outbox;
    }

    @Transactional
    public ReservationResult reserve(ReserveCommand cmd) {
        Reservation existing =
            reservations.findByBusinessKey(cmd.operationId());

        if (existing != null) {
            return ReservationResult.from(existing);
        }

        int updated = inventory.tryReserve(
            cmd.sku(), cmd.quantity());

        if (updated != 1) {
            return ReservationResult.rejected("OUT_OF_STOCK");
        }

        Reservation reservation =
            reservations.save(Reservation.reserved(cmd));

        outbox.save(OutboxEvent.inventoryReserved(reservation));
        return ReservationResult.reserved(reservation.id());
    }
}
~~~

**This is an illustration, not a compile-ready application**: Command, repositories, entities, outbox factory, and error handling must be implemented. In production you must:
- Validate `quantity > 0`, tenant/SKU, and permissions.
- Enforce a unique business-key constraint on `reservations`; read-then-insert alone does not prevent races.
- If insert fails due to duplicate, roll back the entire transaction and re-read the committed outcome in an appropriate transaction.
- Distinguish non-existent SKU from out-of-stock if the API contract requires it.
- Keep stock update, reservation insert, and outbox insert in **the same local DB transaction**.
- Never catch an exception and return success when the transaction may be marked rollback-only.
- Account for native update effects on the persistence context/cache; avoid reading stale entities in the same session.
- Never call PSPs or slow networks inside this transaction.

### 19.1. Concurrent Duplicate Requests

Two threads with the same `operationId`:
- Both can read `existing=null`.
- One thread reserves and inserts successfully.
- The other waits on the row lock, then updates stock if remaining.
- When inserting the same unique business key, one thread hits a constraint conflict.

If all steps share **the same transaction**, the conflicting transaction must roll back its stock update. After rollback, the service returns the existing operation's outcome rather than treating the constraint violation as a permanent system error.

Even better is atomically claiming the operation/reservation key before touching stock, avoiding unnecessary updates. Ensure claim and stock effects have clear transaction/recovery semantics.

## 20. Spring Boot: Guarded Order Transitions

Order service transitions state only when preconditions hold:

~~~java
public interface OrderRepository
        extends JpaRepository<OrderEntity, String> {

    @Modifying
    @Query(value = """
        UPDATE orders
        SET status = 'CONFIRMED',
            version = version + 1
        WHERE id = :orderId
          AND status = 'PENDING_PAYMENT'
          AND version = :expectedVersion
        """, nativeQuery = true)
    int confirmIfPending(
        @Param("orderId") String orderId,
        @Param("expectedVersion") long expectedVersion);
}
~~~

Application layer:

~~~java
@Transactional
public ConfirmResult confirm(
        String orderId, long expectedVersion,
        PaymentEvidence payment, ReservationEvidence stock) {

    if (!payment.isAuthorized()
            || !stock.isReserved()) {
        return ConfirmResult.notReady();
    }

    int count = orders.confirmIfPending(orderId, expectedVersion);

    if (count == 1) {
        outbox.save(OutboxEvent.orderConfirmed(orderId));
        return ConfirmResult.confirmed();
    }

    return ConfirmResult.conflictOrAlreadyProcessed();
}
~~~

This snippet illustrates only part of the workflow. `PaymentEvidence` and `ReservationEvidence` must come from authoritative sources or state reliably processed by Order service; never from user-supplied claims. When `count=0`, read the actual state to distinguish:
- Already `CONFIRMED` for the same intent → return idempotent success.
- Already `CANCELLED` → reject transition and handle late effects.
- Stale version yet status still `PENDING` → decide retry/refresh.
- Order does not exist → 404/business error.

Never emit `OrderConfirmed` when the SQL update did not actually transition the state.

## 21. Payment Adapter and Durable Intent

Boundary patterns:

~~~java
public record CaptureCommand(
    String paymentId,
    String captureOperationId,
    long amountMinor,
    String currency
) {}

public enum CaptureStatus {
    NEW, SUBMITTED, CAPTURED, REJECTED, UNKNOWN
}

public interface PaymentProviderPort {
    ProviderCaptureResult capture(CaptureCommand command);
    ProviderCaptureResult findCapture(String operationId);
}
~~~

A use case can:
1. Claim `CaptureOperation` in the DB with unique key, amount, and currency.
2. Commit the durable intent.
3. Call the PSP with `captureOperationId` as the stable provider idempotency key if supported by contract.
4. On final outcome, record state and outbox event in a local transaction.
5. On timeout, save `UNKNOWN` and schedule a status inquiry.
6. If a webhook arrives concurrently, update state with version/status guards.
7. Retry the command only if idempotent by contract and within retry budget.

Never keep an SQL transaction open while waiting on the PSP just to "stretch ACID over the network". It does not enlist the PSP in the local transaction and increases lock/connection contention.

## 22. Business Uniqueness vs. Message Uniqueness

An `eventId` can be re-emitted, yet a business intent can also be emitted twice under two different `eventId`s if upstream bugs or user retries misbehave.

Example:
- `evt-101`: `ReserveInventory(order-471, SKU-A)`.
- `evt-102`: `ReserveInventory(order-471, SKU-A)`.

An `eventId` inbox treats these as two new messages. Without a unique reservation business key, stock can be held twice.

Protect all of:
- `eventId` unique per relayed/replayed message.
- `operationId` unique per requested business operation.
- Resource/transaction constraints upholding final invariants.
- Request fingerprints so the same key cannot represent two different payloads.

This is why **exactly-once business effect** should be proved using business identity and database constraints, not merely a broker's "exactly-once" label.

## 23. Hot SKUs and High-Load Modeling Choices

A flash-sale item gets thousands of requests/sec for the exact same inventory row. Atomic `UPDATE` preserves consistency yet can cause contention on the hot row.

Strategies:
- Queue/serialize reservations by SKU to pace load, using a durable queue.
- Partition stock by warehouse/location when business allows.
- Bounded reservation tokens or escrow-like allocation with reconciliation.
- Pre-allocate capacity across buckets/partitions with a clear sum invariant.
- Admission control/rate limiting to curb bursts beyond processing capacity.
- Cache display availability, yet confirm stock at the authoritative owner.
- Measure lock waits/deadlocks and combine with bounded retries.

### 23.1. Stock Sharding Is Not Automatically Safe

If splitting 100 units into 10 buckets, ensure total `available` across buckets never exceeds `on_hand` or gets double-allocated during rebalancing. Moving stock between buckets is also an operation needing proper atomicity/locking/idempotency.

Never boost throughput by copying `stock=100` into every bucket and letting each bucket sell 100. That just scales overselling massively.

### 23.2. Queues Do Not Eliminate Duplicates on Their Own

Queues can serialize requests by key in some configurations, yet brokers can redeliver; consumers crash after commit before ACK; partition keys change; multiple workers scale out. Even with queues, Inventory still needs atomic business constraints.

## 24. Races in Vouchers, Quotas, and Payment Limits

The same check-then-act bugs appear beyond stock:

**100-use voucher:** two transactions both read `used=99` and both issue vouchers. Use atomic conditional updates on `remaining` or an appropriate unique entitlement/claim table.

**Per-customer purchase limit:** two requests both read `customerBought=0` and each orders `quantity=1`; if the business rule caps at 1, use a unique/conditional claim on `(customerId, promotionId)`.

**Promotion budget:** multiple orders spend from the budget concurrently. Never cache budget values only on clients; use an owner with authoritative atomic allocation.

**Refund quota:** two agents both see 100 refundable and each requests 70. Reserve/validate remaining refundable inside the same local transaction.

General lesson: **rules over shared data must be enforced at the authoritative allocation point**, not via a read query prior to writing.

## 25. HTTP Semantics and Client Responses

Distinguish outcomes:
- `201 Created`: resource created per contract, with ID.
- `200 OK`: idempotent operation processed with corresponding result.
- `202 Accepted`: system accepted intent; final work may still be `PENDING`.
- `409 Conflict`: state conflict, key reuse conflict, or unsuitable business precondition depending on API design.
- `422 Unprocessable Content`: used by some systems for business validation rejections.
- `429 Too Many Requests`: load shedding, often with `Retry-After` when appropriate.
- `500`/`502`/`503`/`504` or timeout: side-effect outcome may be `UNKNOWN`, does not prove rollback.

Example returning operation status:

~~~http
POST /checkout
Idempotency-Key: checkout-471-v1

{"cartId":"cart-471"}
~~~

~~~http
HTTP/1.1 202 Accepted
Location: /checkout-operations/op-471

{"operationId":"op-471","status":"PENDING_PAYMENT"}
~~~

When the client misses even the `202` response, there must be a way to query the operation via idempotency key or a client-generated `operationId`. If the only known ID was generated inside a lost response, the client cannot recover it.

### 25.1. UI Must Reflect Ambiguous States

If payment times out, UI should not definitively display "Failed, pay again right now". Display "Verifying" and provide an authoritative status-check path. Retries must reuse the same identity, never creating a new payment.

## 26. Common Misconceptions

**"Only one server, so no races."** False; multiple threads/requests on the same instance still run concurrently.

**"With `@Transactional`, check-then-update is always safe."** Insufficient; isolation, locking, and query structure determine whether races occur.

**"Putting `synchronized` in Java solves it."** Locks only inside one JVM/process; multiple pods/instances still run in parallel. Restarts and distributed events also bypass it.

**"Redis locks absolutely prevent overselling."** Not guaranteed if lock leases expire, stale workers keep running, failovers occur, or fencing is absent. DB invariants/atomic updates remain crucial.

**"Use `SELECT` before `UPDATE` to confirm stock."** `SELECT` does not freeze values against concurrent updates; use atomic guards or proper locking.

**"`SERIALIZABLE` makes HTTP Payments roll back too."** Isolation levels apply only to the local database; PSPs do not join that transaction.

**"A new idempotency key on each retry is safer."** Wrong for the same business intent: new keys can trigger duplicate side effects.

**"One unique `eventId` stops all duplicates."** Insufficient if the same intent is emitted across multiple distinct `eventId`s.

**"Message broker exactly-once means PSP captures exactly once."** Not the same guarantee scope. Protect provider operation identity and reconciliation.

**"Timeouts mean business failure."** Incorrect; the server/PSP may have committed while the response was lost.

**"Releasing inventory just means adding quantity back."** Insufficient; releases must depend on reservation state and occur at most once.

**"Adding database/gateway replicas automatically fixes races."** Replicas change topology; without correctness constraints, races can worsen.

**"On optimistic locking conflict, retry infinitely."** Can cause starvation/retry storms; use budgets, backoff, and business-state classification.

**"If an Order is `CANCELLED`, late `PaymentAuthorized` can just be ignored."** The PSP may already hold funds; void/refund/reconciliation per policy is required.

## 27. Observability and Signs of Contention

Metrics to track:

| Group | Examples |
| --- | --- |
| Stock correctness | Oversell incidents, negative `available`, inventory discrepancies |
| DB contention | Lock waits, deadlocks, serialization failures, hot row updates |
| Conditional updates | `affected-row=0` rate, insufficient stock vs. stale version |
| Idempotency | Duplicate requests blocked, key fingerprint conflicts |
| Reservation lifecycle | `RESERVED` age, `EXPIRED`/`RELEASED` transitions, stuck holds |
| Payment | `UNKNOWN` captures, duplicated provider references, reconciliation age |
| Retries | Attempts per intent, retry amplification, conflict retry rate |
| Saga | `PENDING`/`CANCELLING`/`RECONCILING` age, compensation failures |
| Broker | Redelivery rate, consumer inbox dedup counts, DLQ, lag |
| Performance | p95/p99 checkout latency, stock lock time, DB connection wait |
| Business invariants | Confirmed orders lacking reserved stock/payment evidence |

Logs/traces should correlate:
- `checkoutOperationId`.
- `orderId` and `tenantId`.
- `reservationId`, `SKU`, `quantity`.
- `paymentOperationId`, provider reference.
- `eventId`/`correlationId`.
- Status/version before and after transitions.
- Errors, retry count, and `nextReconcileAt`.

Do not use `orderId` or `userId` as unbounded-cardinality metric labels. Do not log card details, tokens, or unnecessary PII. Logs should aid investigating an intent, not become an expanded store of sensitive data.

## 28. Controlled Race-Condition Testing

Sequential tests are insufficient. Deliberately fire concurrent requests simultaneously and assert invariants in a real database.

### Case 1 — Two Buyers for the Last Item

Stock `available=1`. Two threads reserve `quantity=1` simultaneously with different `operationId`s.

Expected:
- At most one `RESERVED` reservation.
- `available=0`, `reserved` increments by 1.
- One request receives `OUT_OF_STOCK`/conflict per contract.
- No negative stock.

### Case 2 — Two Requests with the Same Business Key

Two threads use the same `reservationKey` for the same Order/SKU.

Expected:
- Only one reservation.
- One stock deduction.
- The other request returns an idempotent result or waits for the old result.
- Never allow a constraint exception to leave deducted stock committed.

### Case 3 — Duplicate Request with Different Payload

Two requests share an idempotency key with `quantity` 1 and `quantity` 2.

Expected: fingerprint conflict; never silently alter the claimed operation's quantity.

### Case 4 — Concurrent Confirm and Release

Reservation is `RESERVED`; one thread `CONFIRM`s, one thread `RELEASE`s.

Expected: only one transition succeeds; if `RELEASE` wins, the Order must not be `CONFIRMED` with that reservation.

### Case 5 — Concurrent Cancel and Payment Authorized

Order is `PENDING_PAYMENT`; `CancelOrder` and `PaymentAuthorized` arrive simultaneously.

Expected: state machine picks a valid transition; never leave an Order `CANCELLED` with an orphaned PSP authorization.

### Case 6 — Double Capture

Two capture commands with the same `operationId` hit Payments on two pods.

Expected: only one provider capture effect; the other returns `PENDING`/old result; test with a PSP simulator enforcing idempotency semantics.

### Case 7 — Lost PSP Response

Provider captures, response is dropped.

Expected: Payment stays `UNKNOWN` then reconciles via stable reference; no new capture created.

### Case 8 — Concurrent Refunds

`Captured=100`, two valid refund operations concurrently request 70 each.

Expected: `reserved + refunded` never exceeds 100; at least one request is rejected/queued per policy.

### Case 9 — Broker Redelivery

Inventory processes `OrderCreated`, commits, and crashes before ACK; broker redelivers.

Expected: inbox/business constraints prevent deducting stock twice.

### Case 10 — Reservation Expiry Race

Expiry worker and Order confirmation update the same reservation right around the deadline.

Expected: guarded transitions, accurate `available`; Order handles the case where the reservation is no longer valid.

### Case 11 — Multi-SKU Deadlock

Two orders reserve SKUs A and B in reverse order.

Expected: system detects deadlocks and retries local transactions within bounds without leaving stock half-held.

### Case 12 — Multi-Version Rollout

App v1 and v2 run concurrently; a v1 event arrives late.

Expected: all instances enforce state guards, operation identities, and schema compatibility consistently across the compatibility window.

### 28.1. Using Barriers to Create Real Contention

In Java, use `CountDownLatch` or `CyclicBarrier` so threads start together; test against a real database (e.g., Testcontainers) rather than only mocking repositories.

~~~java
int workers = 2;
CountDownLatch start = new CountDownLatch(1);

ExecutorService pool = Executors.newFixedThreadPool(workers);

Future<ReservationResult> first =
    pool.submit(() -> {
        start.await();
        return api.reserve("op-A", "SKU-100", 1);
    });

Future<ReservationResult> second =
    pool.submit(() -> {
        start.await();
        return api.reserve("op-B", "SKU-100", 1);
    });

start.countDown();

ReservationResult r1 = first.get();
ReservationResult r2 = second.get();
~~~

This snippet illustrates only concurrent call orchestration; real tests need setup/teardown, timeouts, exception handling, DB resets, and assertions after both complete.

**Final assertions should check database invariants**, not just the two HTTP responses. A timed-out request may have committed, so tests must query the actual resource/operation afterward.

### 28.2. Property-Based and Stress Testing

Generate controlled random sequences:
- Reserve, confirm, release, expire.
- Create order, cancel, confirm.
- Authorize, capture, refund, and duplicate webhooks.
- Network resets, delayed events, service restarts.

After each sequence, assert invariants such as `available >= 0`, no double captures, valid state transitions, and no reservation released twice. Stress tests uncover rare races, while deterministic fault-injection reproduces specific bugs.

## 29. End-to-End Typical Scenario

Suppose stock `SKU-X` has 1 left; customers A and B check out simultaneously while the network to the PSP is flaky.

~~~text
A: CreateOrder(op-A) -> Order A PENDING
B: CreateOrder(op-B) -> Order B PENDING

A: Reserve(SKU-X,1) -> atomic update succeeds
B: Reserve(SKU-X,1) -> atomic update affects 0 rows

A: PaymentAuthorize(pay-A) -> PSP approves but response lost
A: Payment remains UNKNOWN; reconcile using pay-A
B: Order cancelled/rejected due to no stock

A: PSP status returns AUTHORIZED
A: Order confirms after authoritative inventory/payment evidence
~~~

Here correctness holds across **multiple clearly scoped layers of protection**:
- A and B have distinct checkout identities.
- Inventory atomic update lets only one request hold stock.
- Payment preserves provider identity, never authorizing twice on timeout.
- Order transitions to `CONFIRMED` only with sufficient evidence.
- Events and retries have idempotency/ordering.
- UI shows `PENDING`/`UNKNOWN` rather than lying.

If A's payment is `REJECTED` instead of `AUTHORIZED`, the Saga releases A's reservation. The release has its own identity and guarded transition so `available` increments once, letting another checkout buy the item if conditions remain valid.

## 30. Production Implementation Checklist

- [ ] Defined invariants for orders, stock, and money?
- [ ] Every invariant has a clear service/database owner?
- [ ] Do not rely on client/UI to block duplicates or overselling?
- [ ] Stock decrements use atomic conditional `UPDATE` or proper locking?
- [ ] Affected row counts checked and transactions roll back cleanly on insert failure?
- [ ] Reservations have domain-appropriate business unique keys?
- [ ] Reserve/confirm/release/expire have guarded state transitions?
- [ ] Protected against double releases and expiration races?
- [ ] Multi-SKU transactions lock in deterministic order when needed?
- [ ] Contention limits and bounded retries on deadlock/serialization failures?
- [ ] Order creation uses stable checkout/idempotency keys?
- [ ] Same key + different payload returns conflict?
- [ ] Order cancel/confirm have version/status guards?
- [ ] Payment authorize/capture/refund each have separate operation identities?
- [ ] PSP idempotency and status inquiry verified per provider contract?
- [ ] Timeouts not treated immediately as business failures?
- [ ] `UNKNOWN` payments have a reconciliation timer/owner?
- [ ] Refund quotas and partial refunds protected atomically?
- [ ] Local DB transactions not held open across long external PSP calls?
- [ ] Sagas have compensation and state machines for late events?
- [ ] Domain state + outbox commit locally together?
- [ ] Inbox and business idempotency protect against event redeliveries?
- [ ] Metrics track lock waits, duplicates, `UNKNOWN`, oversells, and compensation failures?
- [ ] Tested concurrent requests, retries, rollbacks, network resets, and crashes?
- [ ] Authorization/tenant scope enforced on all operation IDs?

## 31. Case Study Exercises

### Exercise 1 — Lost Update on the Last Unit

Two requests both read `available=1`, both write `available=0`, and create two reservations.

**Question:** Why is a basic transaction insufficient? How do you fix it?

*Hint:* Check-then-act race; use atomic `UPDATE` with `WHERE available >= quantity` and insert the reservation in the same transaction, checking affected rows.

### Exercise 2 — Two Requests with the Same Idempotency Key

Two pods concurrently process `POST /orders` with `key=K`, and both see the key absent.

**Question:** Why is `if (!exists)` insufficient? What DB structure is needed?

*Hint:* Unique constraint/atomic claim inside a local transaction with conflict handling to return the same order ID.

### Exercise 3 — Double Release

Two compensation workers both receive `ReleaseReservation(R)` after payment rejection.

**Question:** How do you avoid adding stock twice?

*Hint:* Conditional transition `RESERVED -> RELEASED`; add stock back only when the transition wins and within the same transaction.

### Exercise 4 — Competing Cancel and Confirm

User clicks Cancel right as the `PaymentAuthorized` webhook is processed.

**Question:** Which state is right? Who decides?

*Hint:* The Order owner and its version-guarded state machine decide the transition; if Cancel wins while PSP authorized, void/reconcile is required.

### Exercise 5 — Double Charge Due to Timeout

PSP authorization succeeds, response is lost; backend generates a new UUID and authorizes again.

**Question:** Root cause and fix?

*Hint:* Lost stable provider reference; persist durable intent, retry/query with the same operation ID per contract, keep `UNKNOWN` until verified.

### Exercise 6 — An Extremely Hot SKU

Atomic `UPDATE` is correct, yet 20,000 requests/s locking one stock row spikes p99.

**Question:** How do you raise throughput without overselling?

*Hint:* Admission control, per-SKU queuing/serialization, allocation buckets with a sum invariant, measuring lock waits and recovery.

### Exercise 7 — Concurrent Refunds

Payment captured 100. Two valid refund operations concurrently request 70 each.

**Question:** Why is checking refundable balance via `SELECT` unsafe?

*Hint:* Need atomic reservation/guard on remaining refundable amount, with separate identities per payment operation.

### Exercise 8 — @Version When PSP Is Called First

Two payment threads both call PSP capture, then one hits `OptimisticLockException` saving to the DB.

**Question:** Did `@Version` prevent double capture?

*Hint:* No, the PSP side effect already happened. Claim the operation before calling the PSP and use provider idempotency/status lookups.

### Exercise 9 — Kafka Delivers Duplicate OrderCreated

Inventory consumer commits reservation and crashes before broker ACK; message is redelivered.

**Question:** Which layers must deduplicate?

*Hint:* Consumer inbox by `eventId` + reservation unique business key, in the same local transaction.

### Exercise 10 — Reservation Expires and Late Payment Arrives

Reservation just `EXPIRED`; PSP returns `AUTHORIZED` after a timeout.

**Question:** Can the Order be `CONFIRMED`?

*Hint:* Only if valid stock evidence exists per domain rules. Otherwise, void/refund/reconcile—never confirm an order lacking stock.

## 32. Conclusion

Resource contention in ordering, inventory, and payments is not a rare bug appearing only under massive traffic. A double-clicked button, a late callback, a broker redelivery, or two workers running nearly simultaneously is enough to expose race conditions.

The solution starts with **business invariants** and **data ownership**. Inventory needs atomic conditional updates and uniquely keyed reservations; ordering needs stable checkout identities and guarded state machines; payments need durable operation intents, provider-level idempotency, and reconciliation for unknown outcomes. Optimistic/pessimistic locking, unique constraints, local ACID transactions, outbox/inbox, Sagas, and retry budgets address different layers of the problem and cannot be arbitrarily swapped.

The most important rule: **never separate "checking the condition" from "mutating the resource" if another request can intervene between them; never treat a timeout as failure; and never initiate a new side effect while an old business intent lacks an authoritative conclusion.**

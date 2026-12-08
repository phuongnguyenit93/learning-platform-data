# Intermediate States and Invariants That Cannot Hold Immediately

## 1. Context: Why can an operation no longer complete in a single transaction?

In a monolithic application, creating an order, reserving stock, and recording payment are sometimes implemented within a single database. A local transaction can apply multiple changes and then `COMMIT` or `ROLLBACK` using the database's ACID mechanisms.

In a microservices architecture, capabilities have independent data owners:

    Client
       |
       v
    Order Service --------> Inventory Service
          |
          +--------------> Payment Service
          |
          +--------------> Shipping Service

Order owns the order lifecycle. Inventory decides whether stock can be reserved. Payment confirms charges. Shipping owns shipment state. An Order transaction **does not automatically** encompass the Inventory DB, Payment DB, and external payment providers.

Suppose Inventory succeeds in reserving stock, while Payment is waiting on a response from the payment gateway. The system cannot reasonably conclude immediately that the entire order is complete, nor should it erase the fact that "stock was reserved." It needs states representing **processing, awaiting verification, or requiring compensation**.

**Intermediate states** are business-meaningful states during the coordination of multiple local transactions. They do not imply corrupted data. A sound distributed system must specify explicitly what is allowed to be temporarily out of sync, what must never be violated, and how the workflow is guaranteed to reach a valid outcome.

### Learning Objectives

After this lesson, you will be able to:
1. Distinguish local invariants that must hold immediately from workflow-wide conditions that can converge later.
2. Design a state machine exposing `PENDING`, `RESERVED`, `CONFIRMING`, `COMPENSATING`, `FAILED`, and `NEEDS_RECONCILIATION`.
3. Understand why Saga, reservations, TCC, outbox, idempotency, and reconciliation solve different problems.
4. Identify **undetermined** outcomes on timeouts: the caller does not know whether the receiver committed.
5. Define each service's responsibilities and avoid using stale aggregated state to make invariant-breaking decisions.
6. Identify the limits of compensation, especially for payments, emails, delivered goods, or external effects.
7. Design API behavior, UX, monitoring, and fault-injection tests suited to distributed transactions.

---

## 2. Distinguishing immediate correctness from workflow convergence

An **invariant** is a condition that must hold within a defined scope and at defined times. You cannot say "it's eventual consistency so any invariant can be temporarily wrong." First classify invariants by impact and authoritative source.

### 2.1. Local invariants that must hold immediately

Examples:
- Inventory must not grant active reservations exceeding allocatable stock per policy.
- Payment must not refund more than the refundable amount of the source transaction.
- One `seatId` cannot belong to two active reservations simultaneously under an exclusive-seat policy.
- Order cannot transition directly from `CANCELLED` to `CONFIRMED` when forbidden by the state machine.
- An idempotent operation must not create extra side effects when a caller retries the same request.
- A user must not execute commands against resources they do not own.

These must be enforced at **the service owning the decision**, backed by local transactions, atomic updates, unique constraints, locks, or appropriate concurrency control.

Violations of these conditions must never be dismissed as "temporarily acceptable because the saga will fix it later." If two tickets were issued for the same seat simultaneously, refunding one person afterward does not make the double-sale valid.

### 2.2. Workflow-wide conditions that can be pending

Conditions such as:
- "A `CONFIRMED` order must have evidence of valid stock reservation and payment."
- "A cancelled order must eventually release any still-releasable reservation."
- "A successful payment must be reflected in the order and notified to the customer."
- "A refund workflow must synchronize Order, Payment, and reporting states."
- "Shipped goods must update Shipping and Order statuses."

These can span multiple steps, messaging/HTTP hops, and uncertain durations. The system must keep **incomplete** conditions under explicit states rather than pretending they are already satisfied.

For example, `Order=PENDING_PAYMENT` while `Inventory=RESERVED` is not inherently a bug. It is a valid combination when reservation deadlines, retries, reconciliation, and terminal paths are defined.

### 2.3. Safety and liveness

Two useful properties:
- **Safety:** Nothing forbidden ever happens. E.g., never confirm an order lacking a valid charge, never reserve negative stock.
- **Liveness:** Valid work eventually progresses, completes, or reaches an actionable terminal state.

A system can preserve safety by keeping all orders in `PENDING` forever, but it fails liveness. Conversely, confirming every order immediately for speed may violate safety.

Good design requires **both**: protecting what must never break while ensuring intermediate states cannot stay stuck indefinitely.

### 2.4. State invariants with explicit time scopes

Vague statement: "An Order must always have a payment."

Clearer statements:
- "An Order in `CONFIRMED` must have a `paymentAttempt` verified as `CAPTURED` by Payment with matching amount, currency, and scope."
- "An Order in `PENDING_PAYMENT` may not yet have a capture; it must not emit `OrderConfirmed`."
- "If Payment captured funds yet Order is cancelled, the workflow must create a refund/reconciliation obligation per policy; never delete the charge history."

The timing and state qualifiers determine whether an "intermediate state" is valid or a violation.

---

## 3. Why can't local transactions guarantee everything instantaneously?

Each service has its own transaction:

    Order DB:    create order=PENDING       -> COMMIT
    Inventory DB: reserve stock            -> COMMIT
    Payment DB: record charge              -> COMMIT
    Order DB:    set order=CONFIRMED        -> COMMIT

Between COMMITs:
- Networks can fail.
- Services can crash.
- Messages can be delayed, duplicated, or out of order.
- One database may be unavailable while another keeps running.
- A payment provider may accept a command yet fail to return a response in time.
- A user may submit `CancelOrder` concurrently with a `PaymentCaptured` event.

There is no simple COMMIT moment where all databases, message brokers, and external providers atomically reverse together by default.

### 3.1. Two conclusions not to draw

**Mistake A:** "Each service has ACID transactions, so the whole system is ACID."

No. Order's ACID transaction does not cause a statement in Payment DB to roll back when Order rolls back.

**Mistake B:** "Because we use microservices, all data must be eventual."

No. Hard invariants inside each owning source must still be protected with strong concurrency controls and transactions. Only workflow-wide conditions designed to tolerate time gaps converge later.

### 3.2. An example of inconsistent yet valid state

At a given moment:

    Order       = PENDING_PAYMENT
    Inventory   = RESERVED (reservationId=res-77)
    Payment     = PROCESSING (paymentAttemptId=pay-88)
    Notification = NOT_SENT

If the contract allows waiting up to a payment window, this combination is valid. The system must not label it `Order CONFIRMED` or "Paid" just to hide intermediate states.

If the deadline expires while Payment's outcome remains uncertain, the workflow can transition to `NEEDS_RECONCILIATION`, never concluding `PaymentFailed` without evidence.

---

## 4. Classifying invariants to design handling paths

| Category | Example | When It Must Hold | Common Mechanisms |
|---|---|---|---|
| Hard local invariant | Non-negative available stock; one seat held once | At owner commit | Atomic conditional update, unique constraint, locks, transaction |
| State transition invariant | Never CONFIRM a CANCELLED order | On every command/event | State machine, version/CAS |
| Authorization invariant | Caller is allowed to refund this capture | At decision time | AuthN/AuthZ at owner and tenant scope |
| Monetary invariant | Refunds never exceed refundable amount | At Payment commit | Ledger/transaction/constraints |
| Workflow-wide condition | Order CONFIRMED requires stock and payment confirmation | Before Order confirms | Saga, authoritative evidence, state machine |
| Deferred obligation | Cancelled order must release stock | After cancel per SLO and policy | Outbox, retries, compensation, reconciliation |
| Projection consistency | Order dashboard reflects PaymentCaptured | Within acceptable lag | Event consumers, versions, monitoring |
| Operational target | Email sent within SLA window | Per SLO/terms | Queues, retries, alerts, manual support |

Two constraints can touch the same object with different strictness. For instance, "never refund more than allowed" is a hard invariant in Payment, whereas "Order shows refunded within a few seconds" is a read-model convergence target.

### 4.1. Aggregate and transaction boundaries

An Aggregate in domain design is typically the boundary where invariants requiring immediate consistency can be enforced in a single local transaction. Having a foreign key between two tables does not automatically require sharing an aggregate, nor do two operations sharing `customerId` always belong in the same transaction.

If a critical rule truly cannot be preserved across two separate services, reconsider ownership boundaries before forcing a Saga. Sometimes **placing fields that must commit atomically inside the same service** is far better than building complex distributed orchestration.

### 4.2. Express conditions concretely

Instead of "orders must be consistent," write:
- Every reduction in available stock must have a unique `reservationId`.
- No `OrderConfirmed` event may be emitted before Payment confirms the corresponding charge.
- An expired reservation must not be assumed released until Inventory confirms it.
- A `PaymentCaptured` arriving late after `CancelOrder` must never automatically move Order from `CANCELLED` to `CONFIRMED`.
- Beyond a maximum acceptable threshold, every overdue pending operation must be monitored/reconciled.

Concrete conditions guide proper mechanism selection and test design.

## 5. State machine: intermediate states must be first-class states

A general diagram for Order:

    DRAFT
      |
      | SubmitOrder
      v
    PENDING_STOCK
      |                     \
      | Reserved             \ Rejected
      v                       v
    PENDING_PAYMENT          REJECTED
      |        \
      |         \ Payment unknown/timeout
      |          v
      |     VERIFYING_PAYMENT
      |         |       \
      | Captured|        \ Business policy expires
      v         |         v
    CONFIRMED <-+      COMPENSATING
      |                      |
      |                      +--> CANCELLED
      |                      |
      |                      +--> REVIEW_REQUIRED
      v
    FULFILLING -> COMPLETED

This is an illustrative model. A real system may need `PAYMENT_DECLINED`, `RESERVATION_EXPIRED`, `REFUND_PENDING`, or `PARTIALLY_FULFILLED`. Do not cram every flow into one giant enum if states belong to different aggregates/owners.

### 5.1. Meaning of the states

**PENDING_STOCK:** Order has durably accepted the intent but lacks an authoritative reservation result. Do not promise the user that stock is guaranteed.

**PENDING_PAYMENT:** Stock reservation conditions are satisfied per policy; Payment has not yet confirmed the final outcome. Do not label it "paid."

**VERIFYING_PAYMENT:** A Payment command was issued whose outcome is unobserved due to timeout, network loss, or delayed provider processing. Never blindly retry with a new key.

**CONFIRMED:** Required evidence has been verified, and Order commits a valid transition. From here, `OrderConfirmed` may be emitted.

**COMPENSATING:** One or more steps took effect and now require compensating actions. Does not mean rollback has finished.

**CANCELLED:** The order has been cancelled in Order's lifecycle. A refund obligation may still exist if the workflow passed a point that cannot be undone immediately; do not conflate statuses if the business requires "refund completed" before considering it fully cancelled.

**REVIEW_REQUIRED:** The system cannot conclude or recover safely on its own; reconciliation/manual handling is required. This is a meaningful operational state when managed, not a dumping ground that passes failures to users and forgets them.

### 5.2. Never derive states solely from network responses

HTTP 200 or 202 does not automatically mean the business process completed. 202 only means the request was accepted per contract; HTTP 504 means the gateway did not receive a timely response, not `PaymentFailed`.

Order state is determined by **outcome semantics** from owners and Order's state machine, not by whether a socket stayed open.

---

## 6. Saga: coordinating multiple local transactions

Saga is a model for coordinating a sequence of local transactions with forward steps and compensation/recovery capabilities on failure. It can be structured via:
- **Orchestration:** A coordinator tracks state and issues commands to each service.
- **Choreography:** Services react to events without a single central coordinator.

### 6.1. Sample Saga orchestration

    OrderSaga
       |
       +-- ReserveStock(orderId, requestKey) -> Inventory
       |       | RESERVATION_CREATED / REJECTED / UNKNOWN
       |
       +-- ChargePayment(orderId, requestKey) -> Payment
       |       | CAPTURED / DECLINED / UNKNOWN
       |
       +-- ConfirmOrder(orderId) -> Order
       |
       +-- Publish OrderConfirmed
       |
       +-- On failure: ReleaseStock / Refund per obligations

The coordinator must persist state durably or reconstruct it from events; never keep progress purely in RAM where a process crash erases it.

### 6.2. Sample choreography

    OrderSubmitted
        |
        v
    Inventory -> StockReserved / StockRejected
        |
        v
    Payment -> PaymentCaptured / PaymentDeclined
        |
        v
    Order -> OrderConfirmed / OrderRejected

This reduces central coordination, but with many branches it easily obscures "who is ultimately accountable" and risks event loops. Event contracts, correlation IDs, state machines, and end-to-end observability are required.

### 6.3. Sagas do not create global ACID

Each step has its own transaction. If Payment captured funds and `ReserveStock` fails, compensation may be `RefundPayment`. A refund is **a new transaction**, not an automatic `ROLLBACK` of the initial capture.

A refund can be temporarily declined by the provider, incur fees, or settle later; the system must persist the obligation and continue handling it. You cannot simply run a Java method "in reverse" and pretend the Saga never happened.

### 6.4. Choosing orchestration vs. choreography

Orchestration is useful when:
- There is a clear business sequence with multiple failure branches.
- An overall operation and deadlines must be tracked.
- Complex compensation policies are needed.
- Tasks need manual support, audits, and controlled replays.

Choreography fits when:
- Reactions are independent, with few steps and few reverse interactions.
- Events are natural business facts.
- Ownership of each reaction is clear.
- Tooling exists for observability and duplicate/ordering handling.

Do not choose solely by service count. What matters is dependency depth, decision authority, and recoverability.

---

## 7. Reservation and escrow: avoiding hard invariant violations while waiting

A tough question: If payment has not been collected yet, should inventory be decremented immediately?

If Inventory merely reads `available` via `GET` and Order decides "in stock," two users can oversell. The system needs **an enforceable right to hold stock**, not just a read snapshot.

### 7.1. Reservation as a business state

An inventory model:

    available = 10
    reserved  = 0

Order A requests holding 3:

    available = 7
    reserved  = 3
    Reservation(res-A, qty=3, state=ACTIVE, expiresAt=...)

If Order B concurrently requests holding 8, Inventory rejects because `available` is only 7. This is an atomic decision at the owning service.

Reservations allow Order to sit in `PENDING_PAYMENT` while **the no-overselling invariant still holds**.

### 7.2. Atomic conditional update

Illustrative SQL example:

~~~sql
UPDATE inventory_stock
SET available = available - :qty,
    reserved  = reserved + :qty,
    version   = version + 1
WHERE tenant_id = :tenantId
  AND sku = :sku
  AND available >= :qty;
~~~

Important conditions:
- `qty` must be a valid positive number.
- Check affected rows.
- Create the reservation and update stock within the same local transaction.
- Enforce unique constraints/idempotency so the same intent cannot reserve twice.
- Release must transition state once rather than blindly adding stock on arbitrary events.
- Transaction isolation and lock scope must be verified against the real datastore.

Such a SQL statement protects the quantity invariant at the point of write. For multiple SKUs, specific seats, or multiple warehouses, design an appropriate structure to preserve invariants.

### 7.3. Reservations have expiration times

A reservation should include:
- `reservationId`.
- Associated Order/request ID.
- Principal or tenant scope.
- Quantity or seat.
- `expiresAt` based on policy and a trusted time source.
- States `ACTIVE`, `COMMITTED`, `RELEASED`, `EXPIRED`, or equivalent.
- `version` to guard against competing commands.

If the Order does not complete before the deadline, Inventory can expire the reservation and restore stock per rules. However, "reaching `expiresAt`" does not mean a cron job updated the row in that exact microsecond; distinguish **policy expiration of the right to commit** from physical cleanup execution.

### 7.4. Expiration racing with Commit

Suppose `CommitReservation` and `ExpireReservation` run concurrently. If both simply read `ACTIVE` and overwrite blindly, the system could both treat stock as sold and return it to `available`.

A solution uses conditional state transitions:

~~~sql
UPDATE reservations
SET state = 'COMMITTED',
    version = version + 1
WHERE reservation_id = :reservationId
  AND state = 'ACTIVE'
  AND expires_at > :decisionTime;
~~~

The Expire command likewise transitions `ACTIVE` to `EXPIRED` only when eligible. They must contend on a single authoritative state so **at most one valid transition wins**. Related stock or allocation updates must share the appropriate transaction.

### 7.5. Escrow / quota partitioning

In some large distributed systems, allocation rights can be pre-partitioned by shard/zone—for example, zone A may allocate up to 40 of 100 seats and zone B up to 60. Each zone protects its local quota to avoid global synchronization on every operation.

This limits decision authority to preserve global invariants via **bounded delegation**, with a trade-off: zone A can exhaust its quota while zone B still has spare capacity. Rebalancing quotas must be carefully coordinated to prevent double allocation during partitions.

---

## 8. Try–Confirm–Cancel (TCC) and compensating Sagas

TCC is typically expressed as:
1. **Try:** Reserve or logically lock resources without final effect.
2. **Confirm:** Confirm the reserved resources once conditions complete.
3. **Cancel:** Release when the workflow does not proceed.

Seat-booking example:

    TryReserveSeat   -> Reservation ACTIVE
    ConfirmSeat      -> Reservation COMMITTED
    CancelSeat       -> Reservation RELEASED

TCC fits when resources can be **safely pre-reserved** and the owning service provides confirm/cancel operations. It requires:
- Idempotent Try/Confirm/Cancel.
- Expiry and race control.
- Stable IDs per step.
- Timeout/unknown outcome handling.
- Ability to find and recover stalled Try holds.

Not every side effect supports TCC. Sending emails, shipping parcels, or collecting funds through a provider may lack a rollback-like Try/Cancel phase. In those cases, use Sagas, explicit states, and compensations aligned with real-world behavior.

### 8.1. Do not equate "Cancel" with "Absolute Undo"

An order cancelled after shipping may require a return workflow. Funds already transferred may require a new refund transaction. A sent email cannot be "unsent" with another message.

Compensation contracts must state explicitly **which business outcomes** they restore, which impacts are irrevocable, and how long they may take.

---

## 9. Payment: an undetermined outcome is not a failure

Payment is a classic example because callers can time out after the provider executed the side effect.

Timeline:

    T0       Order sends ChargePayment(order=123, key=K)
    T0+100   Payment writes attempt=PENDING
    T0+250   Payment calls provider with dedup key
    T0+800   Order times out, stops waiting
    T0+1200  Provider captures funds successfully
    T0+1300  Payment commits CAPTURED
    T0+1350  Payment sends result, but response is lost

From Order's view: timeout. From Payment's view: `CAPTURED`. Both are accurate from their respective vantage points.

**Never automatically move Order to `PAYMENT_FAILED` on timeout.** You need:
- Durable `paymentAttemptId`/`operationId`.
- Stable idempotency key for the same charge intent.
- Status lookup API or `PaymentCaptured`/`PaymentDeclined` events.
- `VERIFYING_PAYMENT` or `NEEDS_RECONCILIATION` state on Order.
- Provider reconciliation when Payment itself cannot conclude.

### 9.1. Authorize, capture, void, refund

Some providers separate:
- **Authorize:** Places a hold on funds per policy.
- **Capture:** Collects or settles the payment.
- **Void:** Cancels an uncaptured authorization while still eligible.
- **Refund:** Creates a refund transaction after capture.

Exact steps and validity depend on provider, payment method, and region. Do not treat an HTTP cancel as equivalent to void/refund, nor fake simple rollbacks if the provider does not support them.

### 9.2. Payment invariants must hold immediately

Examples:
- One charge intent must never produce two independent charges within the idempotency scope.
- Total accepted refunds must never exceed the refundable amount.
- A capture must never transition arbitrarily in violation of contract.
- Only authorized callers may request refunds.
- Ledger and operation history must follow an accurate accounting model.

Meanwhile, updating the Order UI's paid indicator after `PaymentCaptured` can lag per contract. That is eventual consistency of a projection, not permission for Payment to write an inconsistent ledger.

### 9.3. Persist refund obligations instead of forgetting failures

If an Order was cancelled yet `PaymentCaptured` arrives late, the system can:
1. Verify `PaymentCaptured` belongs to the matching `paymentAttempt`/order.
2. Keep Order from transitioning from `CANCELLED` to `CONFIRMED`.
3. Record a `RefundRequired` obligation or set `REFUND_PENDING`.
4. Issue an idempotent `RefundPayment` per contract.
5. Track until the owner confirms the refund.
6. If failures persist, open `RECONCILIATION`/`REVIEW_REQUIRED`.

Never delete Order or Payment logs to pretend everything rolled back cleanly.

---

## 10. Intermediate states need an owner

A common mistake is every service having a "status" field and independently interpreting overall state:

    Order.status = PAID
    Payment.status = CAPTURED
    Inventory.status = RESERVED
    Shipping.status = PENDING

The question "who decides an order is complete?" must have one clear answer. Payment owns payment validity; Inventory owns reservations; Shipping owns fulfillment; Order owns the order lifecycle.

### 10.1. Events are evidence, not cross-service ownership

Order receives `PaymentCaptured` from Payment. Order may use that as evidence for its own state transition, but:
- Must never mutate `Payment.status` itself.
- Must verify the event matches the right `paymentAttempt`, amount, and currency if required.
- Must verify Order is currently in an eligible state to transition.
- Must never use an old event to reverse `CANCELLED`.
- Must tolerate redelivered events.

Similarly, Payment should not mark Order `CONFIRMED` by directly updating Order's database just because it captured funds.

### 10.2. Lag between truth and projection

A dashboard might show:

    Payment authoritative status = CAPTURED
    Order read model status = PENDING_PAYMENT

for a few seconds due to consumer lag. If the system documents this, slightly delayed display is normal. However, a critical business command should never rely solely on a stale read model to validate a hard invariant.

### 10.3. "PENDING" needs specific categorization

An overly generic `PENDING` enum leaves operations blind to:
- Command not yet sent?
- Sent, awaiting response?
- Committed locally, awaiting publish?
- Waiting for an event?
- Overdue and needing reconciliation?
- Compensating?

Use statuses and metadata clear enough to act on. Public API statuses can be simplified for users while internal states carry finer granularity, as long as the mapping remains consistent.

---

## 11. Transactional outbox: keeping local truth with publish intent

A dual-write bug:

    1. Order COMMIT status=CONFIRMED in DB
    2. Order publishes OrderConfirmed to broker

If the service crashes between the two steps, state changed yet the event may never be sent.

Reversing the order to publish before COMMIT risks consumers acting on an event whose DB transaction later rolls back.

**Transactional outbox**:
1. Inside the same local transaction, update Order and insert an outbox record.
2. Commit.
3. A publisher reads the outbox, emits the event, and marks it sent.
4. Consumers handle events idempotently because the publisher can emit duplicates.

~~~sql
BEGIN;

UPDATE orders
SET status = 'CONFIRMED',
    version = version + 1
WHERE tenant_id = :tenantId
  AND order_id = :orderId
  AND status = 'PENDING_PAYMENT'
  AND version = :expectedVersion;

-- Insert outbox only if the state transition above succeeded.
INSERT INTO outbox (
  event_id, aggregate_id, event_type, payload, created_at
) VALUES (
  :eventId, :orderId, 'OrderConfirmed', :payload, CURRENT_TIMESTAMP
);

COMMIT;
~~~

This SQL is illustrative. Real logic must check the `UPDATE` row count, enforce unique event IDs, and roll back the entire transaction if the transition is invalid.

### 11.1. Outbox does not create cross-service transactions

Order atomically updates its DB and outbox inside Order. It does not make Payment, Inventory, and Notification commit together. Consumers must still be built for at-least-once delivery, duplicates, ordering, lag, and replay.

### 11.2. Late events are a normal case

If `OrderConfirmed` is emitted while Notification is offline for 10 minutes, the email sends later. Overall state is `Order=CONFIRMED`, `Notification=PENDING`. The workflow is not necessarily broken; however, if an SLA requires emailing within two minutes, an SLO breach occurred and needs alerting/recovery.

**Convergence SLOs must be measured**, not merely labeled "eventual" on a diagram.

---

## 12. Idempotency: retries must not multiply effects

Over distributed networks, timeouts, broker redeliveries, and worker crashes are normal. Commands with side effects need durable intent identities.

Examples:

    CreateOrder:     idempotencyKey=checkout-123
    ReserveStock:    idempotencyKey=reserve-order-123
    ChargePayment:   idempotencyKey=charge-order-123-attempt-1
    ReleaseStock:    idempotencyKey=release-reservation-777
    RefundPayment:   idempotencyKey=refund-payment-888-reason-X

Retries of **the same intent** must reuse the matching key. Generating a new key on every timeout risks reserving stock, charging, or refunding multiple times.

### 12.1. An idempotency record

Illustrative table:

~~~sql
CREATE TABLE idempotency_request (
    tenant_id        VARCHAR(64) NOT NULL,
    operation_type   VARCHAR(64) NOT NULL,
    request_key      VARCHAR(128) NOT NULL,
    request_hash     VARCHAR(128) NOT NULL,
    operation_id     VARCHAR(128) NOT NULL,
    status           VARCHAR(32) NOT NULL,
    PRIMARY KEY (tenant_id, operation_type, request_key)
);
~~~

When receiving the same key and payload, the service returns the recorded state or in-progress status. Same key with a different payload must return a conflict per contract.

**Never simply `SELECT` first and `INSERT` without uniqueness protection.** Two concurrent requests can both read "not found" and both execute the side effect. The datastore needs constraints/transactions/locking to protect uniqueness.

### 12.2. Idempotent consumer

For events:

~~~text
receive Event X
begin transaction
  if Event X already processed:
      commit
      ACK
      return

  validate aggregate version and business transition
  apply local state change
  insert processed_event(eventId)
commit
ACK
~~~

Unique constraints and transactions are required to prevent two consumers processing in parallel. When the effect calls an external provider outside the DB, add provider-level idempotency or reconciliation, since local transactions do not cover network calls.

### 12.3. At-least-once does not mean executing business effects twice

A broker may deliver an event multiple times. Consumers must tolerate this. Platform "exactly-once" guarantees often cover only internal processing scopes, not external emails or payment charges.

---

## 13. Ordering, versions, and stale events

A distributed process may receive:

    PaymentCaptured(paymentAttempt=A, version=8)
    PaymentPending(paymentAttempt=A, version=7)

If a consumer blindly overwrites in arrival order, a projection can regress from `CAPTURED` to `PENDING`.

### 13.1. Version guards

For events carrying full state snapshots:

~~~sql
UPDATE payment_projection
SET status = :newStatus,
    source_version = :incomingVersion
WHERE payment_attempt_id = :attemptId
  AND source_version < :incomingVersion;
~~~

Consumers must also handle missing rows, duplicates, version gaps, and tombstones. If events are **deltas** (e.g., add 10 points), skipping a missing version corrupts totals; replay or wait per contract.

### 13.2. Never rely on arrival timestamps for business order

An event with an earlier `occurredAt` traversing a slow network link can arrive later. Machine clocks can skew. Arrival order does not substitute for aggregate versions or authoritative sequences where ordering matters.

### 13.3. Events arriving after terminal states

Order is `CANCELLED`, then `StockReserved` arrives late. Order must not jump to `PENDING_PAYMENT` just because the event arrived. It must:
1. Identify which saga/attempt the event belongs to.
2. Check the current state machine.
3. If the reservation is still active, emit a release obligation per policy.
4. Never blindly mutate terminal states.
5. Emit metrics/audits to spot frequent races.

Late events are not blindly discarded if they carry evidence of an effect needing compensation.

---

## 14. Compensation: business undoing is not technical rollback

Compensation is a new business action executed to address the impact of an earlier step.

Examples:
- `ReserveStock` is compensated by `ReleaseReservation`.
- `ChargePayment` is compensated by `RefundPayment` or `VoidAuthorization`, depending on state.
- `CreateShipmentLabel` may be compensated by `CancelLabel` if the carrier allows.
- `CreateAccount` may be handled via `DeactivateAccount` per policy.

### 14.1. Three categories of impact

**Near-equivalent reversal:** An unused `ACTIVE` reservation can be released, returning stock to `available`.

**Compensatable, but not restoring original state:** A captured payment can be refunded, yet incurs delays, fees, risks, and a two-transaction history rather than zero transactions.

**Cannot be fully retracted:** A delivered email, handed-over parcel, or data processed by third parties. Corrective actions can be taken, but you cannot turn the world back to before the event happened.

For irreversible steps, workflows should execute them **after** prerequisites are met and mark the no-cancel boundary clearly.

### 14.2. Compensations need idempotency

If `ReleaseStock` runs twice and increments `available` a second time, the system can oversell afterward. Inventory must enforce:

    ACTIVE -> RELEASED : +qty available once
    RELEASED -> RELEASED : no further increment
    COMMITTED -> RELEASED : rejected or handled under separate rules

Never let a coordinator issue raw `UPDATE inventory_stock SET available=available+qty`. It may only ask the owner to perform a domain-meaningful command.

### 14.3. Compensations can also fail

A refund hits a network partition or provider rate limit. The Saga cannot declare the entire workflow "rolled back" simply because a refund command was sent.

Explicit states are needed:

    REFUND_REQUIRED
        |
        v
    REFUND_PENDING
       / \
      /   \
 REFUNDED  NEEDS_RECONCILIATION

Track bounded retries, dedicated deadlines, idempotency, reconciliation, and manual support. When automatic compensation fails, an owner must ensure the obligation is never forgotten.

---

## 15. Timeouts and undetermined outcomes

A timeout is the caller's observation that no response arrived in time. It does not prove the receiver never processed or rolled back.

A `POST /payments` call can land in any of these states:
- Request failed before reaching the wire.
- Sent, receiver has not read it yet.
- Receiver persisted `attempt=PENDING`.
- Provider captured, Payment has not received the response.
- Payment committed `CAPTURED`, response was lost.
- Order cancelled while Payment was still processing.

### 15.1. `UNKNOWN` differs from `FAILED`

**FAILED/DECLINED** requires authoritative evidence that the operation was rejected or cannot take effect per contract.

**UNKNOWN/VERIFYING** means the caller lacks enough information to conclude. It is a valid intermediate state in distributed systems, not an exception to hide behind fake success or failure.

### 15.2. Status query API

A suitable API for long-running operations:

~~~http
POST /payments/operations
Idempotency-Key: charge-order-123-attempt-1
Content-Type: application/json

{
  "orderId": "ord-123",
  "amountMinor": 500000,
  "currency": "VND"
}
~~~

~~~http
HTTP/1.1 202 Accepted
Location: /payments/operations/payop-456
Content-Type: application/json

{
  "operationId": "payop-456",
  "status": "PROCESSING"
}
~~~

Callers can `GET` `operationId` or consume outcome events. If the `POST` response is lost, look up by idempotency key per contract. Never create a new charge solely because 202 was missed.

### 15.3. HTTP deadlines vs. business lifecycles

HTTP may enforce a 2-second deadline while a Payment workflow needs longer to verify. If an outcome cannot reliably return within 2 seconds, durably record the intent and return 202 with `operationId`, rather than tying up threads/connections waiting minutes for a provider.

Going async does not make transactions correct by itself: you still need state machines, idempotency, outboxes, and stop/compensation rules.

---

## 16. Cancellation and expiration with in-flight steps

Suppose an order waits 10 minutes for payment. At minute 10, Order wants to cancel. However, `PaymentAttempt` was sent to the provider at 9:59 and is still pending.

If Order assumes Payment did not collect because no event arrived, marks `CANCELLED`, and releases stock, a late `PaymentCaptured` leaves an unhandled refund obligation.

One design:
1. Order's deadline triggers an expiration request.
2. Order transitions to `CANCELLING`/`VERIFYING_PAYMENT` if an attempt outcome is unknown.
3. Inventory is asked to release the reservation per policy; races with confirm may occur.
4. Payment queries the provider or determines authoritative status.
5. If not captured and safe to void, void it.
6. If captured, record a refund obligation.
7. Order reaches a terminal state with metadata about remaining obligations, or holds an intermediate state until policy conditions complete.

### 16.1. Expiration is not an instantaneous system-wide write

`expiresAt` defines when a reservation's validity ends per policy. Physical cleanup, downstream notifications, and projection updates can happen later.

Therefore, never use "clock passed expiry" to add stock back inside Order Service. Inventory owns reservation state and performs conditional release/expiry.

### 16.2. Cancel racing with confirm

A `ConfirmOrder` and `CancelOrder` run concurrently. To prevent both succeeding, Order needs a state machine and conditional/versioned updates:

~~~sql
UPDATE orders
SET status = 'CONFIRMED',
    version = version + 1
WHERE order_id = :orderId
  AND status = 'PENDING_PAYMENT'
  AND version = :expectedVersion;
~~~

If 0 rows update, the command must reload and resolve the conflict; never emit `OrderConfirmed` as if it succeeded. Likewise, `Cancel` must guard its transition.

---

## 17. Java/Spring design: Order's local transactions

Pseudocode illustrating Order Service's responsibilities:

~~~java
@Service
public class OrderWorkflowService {

    private final OrderRepository orders;
    private final OutboxRepository outbox;
    private final OperationRepository operations;

    @Transactional
    public OrderId submit(SubmitOrderCommand command) {
        // Verify caller/tenant, payload, and request key.
        // Unique constraint prevents two concurrent Submits with same intent.
        Operation op = operations.getOrCreate(command.requestKey());

        if (op.hasOrder()) {
            return op.orderId();
        }

        Order order = Order.pendingStock(command);
        orders.insert(order);
        operations.attachOrder(op.id(), order.id());

        outbox.append(CommandEnvelope.reserveStock(
            order.id(), command.requestKey()
        ));

        return order.id();
    }

    @Transactional
    public void onStockReserved(StockReservedEvent event) {
        Order order = orders.lockById(event.orderId());

        if (order.isCancelled()) {
            outbox.append(CommandEnvelope.releaseStock(
                event.reservationId(),
                "release-" + event.reservationId()
            ));
            return;
        }

        order.recordReservation(event.reservationId());
        order.transitionToPendingPayment();
        orders.save(order);

        outbox.append(CommandEnvelope.chargePayment(
            order.id(), order.paymentIntentKey()
        ));
    }
}
~~~

This is **architecture-oriented pseudocode**, lacking full imports, transaction isolation, unique constraints, event deduplication, version guards, retry logic, and error handling for production.

Key takeaways:
- Order persists saga progress in its local DB.
- Outbox records outbound commands/events within the same transaction.
- Inventory and Payment still make their own business decisions.
- If `StockReserved` arrives after Order cancels, Order does not revert to `PENDING`; it creates a release obligation.
- Never make network calls to Payment inside a long-locked Order transaction.
- Add `eventId` deduplication, optimistic/pessimistic concurrency, and authorization.

### 17.1. Separate domain decisions from transport

An HTTP controller calls `SubmitOrder`, while transition logic lives in a tested domain module. A Kafka listener uses the exact same transition rules rather than bypassing invariants because events came from a broker.

### 17.2. Never use `@Transactional` as cross-microservice transactions

Spring `@Transactional` applies to its configured transaction manager/resources; it does not make an HTTP call to Payment and an Inventory update commit together with Order. Distributed transaction technologies exist, but require explicit participants, coordinators, and constraints—they do not materialize automatically from an annotation.

### 17.3. Domain state machine

Example:

~~~java
enum OrderStatus {
    PENDING_STOCK,
    PENDING_PAYMENT,
    VERIFYING_PAYMENT,
    CONFIRMED,
    COMPENSATING,
    CANCELLED,
    REVIEW_REQUIRED
}

void confirm(PaymentEvidence evidence, InventoryEvidence reservation) {
    if (status != OrderStatus.PENDING_PAYMENT &&
        status != OrderStatus.VERIFYING_PAYMENT) {
        throw new InvalidTransitionException(status);
    }

    if (!evidence.capturedFor(this.id, this.amount, this.currency)) {
        throw new MissingPaymentEvidenceException();
    }

    if (!reservation.validFor(this.id)) {
        throw new InvalidReservationException();
    }

    this.status = OrderStatus.CONFIRMED;
}
~~~

All evidence must be verified against authoritative contracts and versions rather than trusting arbitrary status strings from clients. Persisting transitions still requires concurrency control.

---

## 18. A table for tracking saga progress

A coordinator must store durable progress, not just an in-memory boolean.

Example logical schema:

| Field | Meaning |
|---|---|
| `saga_id` | Workflow identifier |
| `order_id` | Primary aggregate |
| `current_step` | Current step or stage |
| `workflow_status` | `RUNNING` / `COMPENSATING` / `COMPLETED` / `REVIEW_REQUIRED` |
| `stock_operation_id` | Intent/operation at Inventory |
| `payment_operation_id` | Intent/operation at Payment |
| `reservation_id` | Owner-confirmed reservation right |
| `attempt_count` | Number of attempts per policy |
| `next_retry_at` | Next safe continuation timestamp |
| `deadline_at` | Processing or reconciliation cutoff |
| `last_error_category` | Error classification, not proof of zero effect |
| `version` | Concurrency guard |
| `updated_at` | For observability |

State updates and outbox command creation should be protected by a local transaction. If a worker crashes, another worker can resume from the persisted record and command IDs.

### 18.1. Distinguish "sent" from "accepted"

Publishing an outbox command does not mean Inventory reserved stock. A broker ACK does not mean Payment captured funds. Coordinators should track distinct milestones:
- `COMMAND_RECORDED`.
- `COMMAND_DISPATCHED`.
- `ACCEPTED_FOR_PROCESSING`.
- `BUSINESS_SUCCEEDED`.
- `BUSINESS_REJECTED`.
- `OUTCOME_UNKNOWN`.

Blurring these leads to treating "sent" as "succeeded."

### 18.2. Avoid busy polling

If every pending saga hits Payment with `GET` every 50 ms, a slow provider can be flooded. Use retry schedules with backoff/jitter, event-driven completion where possible, max attempts, and rate-limit budgets.

---

## 19. Consistency windows and wait bounds

Not all eventual consistency is identical. Define:

**Expected convergence window:** After `PaymentCaptured`, how quickly does the Order read model typically update?

**Business limit:** How long may an order wait on stock? How long may a reservation hold capacity?

**Alert threshold:** At what pending age is investigation required?

**Legal/operational deadline:** Within what window must refund or return obligations resolve per policy?

### 19.1. Targets are not absolute SLAs

"95% of events applied within 5 seconds" is a conditional SLO, not a guarantee that every single event converges in 5 seconds. Mandatory obligations must have reconciliation when targets are exceeded.

### 19.2. Bounded inconsistency

Bounds can be set by:
- **Time:** Intermediate states never linger past alert thresholds.
- **Count:** At most N pending reservations.
- **Value:** Total monetary exposure in unverified states capped below a risk limit.
- **Resources:** Held inventory quota capped within limits.
- **Scope:** Only a subset of features permitted to read stale data.

These bounds make risk manageable instead of waving hands at "eventually consistent."

### 19.3. When is stronger coordination required?

If an invariant cannot tolerate violation even briefly, and cannot be expressed via reservations/quotas at one owner, options include:
- Consolidating data and decisions into one transaction boundary.
- Using locks/serializable transactions inside the authoritative source.
- Pre-allocating rights/quotas to minimize runtime coordination.
- Using a stronger commit coordination protocol when all participants support it and availability trade-offs are acceptable.
- Adjusting the business process so intermediate states become valid.

Do not defend existing microservice boundaries at all costs if they make hard invariants impossible to enforce.

---

## 20. 2PC and Saga: choosing for the right problem

**Two-Phase Commit (2PC)** coordinates distributed transactions when resources support protocol-level prepare and commit. A coordinator asks participants to `PREPARE`, then decides `COMMIT` or `ROLLBACK`.

Key points:
- 2PC carries coordination overhead and can hold locks/resources while waiting.
- On coordinator or network failures, participants can block waiting on a decision.
- Many HTTP APIs and payment providers do not support XA/2PC.
- 2PC does not eliminate latency, availability, or external business side-effect issues.

**Saga** lets local transactions commit and applies compensations when needed. In return, intermediate states are explicit, and compensation may not exactly undo every effect.

| Criterion | 2PC | Saga |
|---|---|---|
| Scope | Protocol-supporting transaction participants | Business steps with local transactions |
| State between steps | Attempts atomic commit across participants | Exposes partially committed states |
| Failure mechanism | Protocol commit/rollback coordination | Retries, compensation, reconciliation |
| Cost | Locking, coordinator, blocking risk | State machine, compensation logic, observability complexity |
| External providers | Usually hard or unsupported | Modeled via operations/compensations |
| Correctness | Within protocol and participant limits | Depends on owner invariants and business protocols |

Neither "Saga is always better than 2PC" nor "2PC is always wrong in microservices" is true. Evaluate real transactions and participants. Many business workflows involving external systems require Sagas or state machines because system-wide ACID rollback does not exist.

---

## 21. UX: intermediate states must be explained accurately

Users should not be forced to understand "eventual consistency," yet the UI must tell the truth.

Examples:
- "Confirming reservation" while the reservation is unconfirmed.
- "Processing payment" while Payment has a `PENDING` operation.
- "Payment received, confirming order" when payment evidence exists before Order finishes the next step.
- "Cancellation received, processing refund" while the refund lacks a final outcome.
- "Needs further verification" when reconciliation is inconclusive, with guidance and transaction ID.

Avoid:
- Showing "Order succeeded" simply on HTTP 202.
- Showing "Payment failed" solely on timeout.
- Letting users repeatedly click Pay to generate new `paymentAttempt`/keys while the previous operation's outcome is unknown.
- Deleting intermediate state history so support cannot see where progress stalled.

### 21.1. Status APIs and polling

An API might return:

~~~http
GET /orders/ord-123/status
~~~

~~~json
{
  "orderId": "ord-123",
  "status": "VERIFYING_PAYMENT",
  "statusVersion": 7,
  "lastUpdatedAt": "2026-11-12T10:02:00Z",
  "operationId": "checkout-op-77",
  "nextAction": "WAIT"
}
~~~

Document the source of truth and potential lag of the endpoint. If reading a projection, `statusVersion`/`sourceVersion` helps consumers recognize fresh updates.

### 21.2. Disabling buttons does not replace idempotency

The UI can disable Submit after the first click, yet users can refresh, open a second tab, or send direct requests. The owning service must still prevent duplicate effects.

### 21.3. Display after expiration

When past deadline with an unknown payment result, show "Verifying transaction, please do not retry payment for this order" where appropriate. Provide a support/operation ID and policy-backed update window instead of an endless spinner.

---

## 22. Typical incidents and action matrix

| Incident | What May Have Happened | What NOT to Do | Remediation Path |
|---|---|---|---|
| Inventory timeout | Reservation may have committed | Send new Reserve with different key | Query reservation/key; idempotent retry |
| Payment timeout | Provider may have charged | Assume failed and re-charge immediately | `VERIFYING`, status query, reconciliation |
| Order crashes after commit | Order exists, event unpublished | Assume no order exists | Outbox and idempotent retry |
| Broker delivers duplicate event | Consumer sees same fact twice | Create two shipments or uncontrolled duplicate emails | `eventId` dedup, business idempotency |
| `PaymentCaptured` arrives after `CancelOrder` | Charge may be valid | Auto-`CONFIRM` cancelled order | Record refund/reconciliation obligation |
| `ReleaseStock` timeout | Stock may already be released | Increment stock directly in Order | Query Inventory state, retry same key |
| Reservation expires concurrently with Confirm | Race at Inventory | Let both transitions succeed | State CAS/transaction/lock |
| Consumer receives out-of-order events | Projection could regress | Overwrite by arrival time | Version guard, replay/gap handling |
| Refund provider unavailable | Refund obligation remains | Mark `REFUNDED` prematurely | `REFUND_PENDING`, retry/reconcile |
| Message lands in DLQ | A step was never applied | Clear DLQ to make dashboard green | Investigate, controlled replay |
| All workers restart | Pending sagas remain in DB | Lose state in RAM | Durable state, leases/claiming |
| Customer clicks cancel repeatedly | Multiple requests for same intent | Emit distinct compensations | Idempotency and state machine |

### 22.1. Retries must have boundaries

Safe retries require:
- Retryable error classification.
- Stable idempotency key.
- Exponential backoff/jitter and attempt caps.
- Never resetting overall deadlines infinitely.
- Respecting rate limits/downstream capacity.
- Never retrying non-idempotent side-effect commands when outcomes are unknown.
- Escalation to reconciliation/manual review past limits.

Independent retries across gateway, service, workflow engine, and provider SDK can cause retry storms. Designate the semantically appropriate layer to own retries.

---

## 23. Monitoring and operating intermediate states

If a system monitors only HTTP 500s and CPU, a saga can stall for 24 hours with zero request errors.

Key metrics to track:

| Metric | Why It Matters |
|---|---|
| Saga instances by state | How many are `PENDING`, `VERIFYING`, `COMPENSATING`? |
| Pending age p50/p95/p99 and max | Are workflows stuck beyond limits? |
| Time-to-terminal-state | How long do completions/cancellations take? |
| Compensation requested/completed/failed | Are compensations actually finishing? |
| Payment `UNKNOWN` outcome count | Unreconciled financial exposure |
| Payment reconciliation backlog and age | Work awaiting provider confirmation |
| Inventory reservation active/expired/committed | Is stock held without release? |
| Duplicate commands/events | Rate of replays and retries |
| Idempotency hits/conflicts | Dedup effectiveness and key misuse |
| Outbox backlog and oldest age | Are events failing to publish? |
| Consumer lag, DLQ size, replay failures | Are projections/steps delayed or dropped? |
| Optimistic lock/serialization conflicts | Races and contention |
| Deadlines exceeded by step | Which step regularly exceeds budget? |
| Terminal state mismatch count | Invalid transitions or missing evidence |
| Sum of pending monetary value | Total undetermined monetary exposure |
| Manual-review queue | Capacity to handle non-auto-recoverable cases |
| User-visible status lag | How long users wait for updates |

### 23.1. Practical alerts

- Orders stuck in `VERIFYING_PAYMENT` beyond threshold.
- Overdue `ACTIVE` reservations not yet processed by Inventory per policy.
- Rising count of incomplete refund obligations.
- Outbox oldest age exceeding limits.
- Hard invariant violations detected, such as negative available stock or duplicate seat allocation (high priority).
- Zero active saga workers/coordinators.
- Reconciliation backlog exceeding processing capacity.
- Abnormal percentage of `PaymentCaptured` arriving after `CancelOrder`.

Do not treat every `PENDING` state as an incident; it is normal within allowed bounds. Alert on **age, monetary value, rate, and impact**.

### 23.2. End-to-end tracing

Services can use `correlationId`, `sagaId`, `orderId`, `reservationId`, and `paymentAttemptId`. Each serves a distinct purpose:
- `correlationId` links traces/logs.
- `sagaId` tracks workflow progress.
- `orderId` identifies the order.
- `reservationId` belongs to Inventory.
- `paymentAttemptId` belongs to Payment.
- `eventId` identifies one event.
- Idempotency keys identify the same intent.

Never replace business operation IDs with a fresh trace ID per retry; doing so breaks duplicate protection.

---

## 24. Reconciliation: resolving undetermined states

**Reconciliation** compares internal states against authoritative sources, spots gaps/divergences, and drives appropriate recovery.

A Payment reconciliation job can:
1. Find `paymentAttempt` records `PENDING`/`UNKNOWN` past a threshold.
2. Query the provider using `providerOperationId`/idempotency key.
3. Validate returned data per contract.
4. If `CAPTURED`, record authoritative status and emit the event.
5. If safely confirmed `DECLINED`/`NOT_EXECUTED`, update accordingly.
6. If still undetermined, keep `NEEDS_RECONCILIATION` and schedule next check/handoff.
7. Never blindly issue a new `Charge` just to "see if it works."
8. Audit every reconciliation check and outcome.

### 24.1. Reconciliation must not bypass ownership

Order must not edit Payment's database upon seeing a provider transaction. If reconciliation belongs to Payment, Order queries/receives outcomes from Payment; Payment verifies with the provider and publishes state.

### 24.2. Tracking outstanding obligations

A Saga at terminal `CANCELLED` may still have an unfinished `RefundRequired`. Depending on state definitions:
- Either Order stays `REFUND_PENDING` until refund finishes,
- Or `Order=CANCELLED` while an independent `RefundOperation` remains `PENDING` and strictly tracked.

Both are valid if **the contract never equates cancelled with refunded** and dashboards never ignore outstanding obligations.

### 24.3. Manual intervention must be safe

When support staff intervene, ensure:
- Role-based authorization and audit trails.
- Visibility of evidence sources.
- Hard invariants cannot be arbitrarily overridden.
- Idempotency for manual operations.
- Persisted decisions and rationale.
- Safe resumption of automation afterward without duplicate side effects.

A "Force success" button that ignores Payment evidence is a severe risk.

---

## 25. Testing: proving correctness when steps fail

Happy-path unit tests of a saga are insufficient. Test interleavings and recovery of local transactions.

### 25.1. Failure test matrix

1. Inventory reserve commits, response is lost.
2. Inventory reserve commits, Order crashes before saving the result.
3. Payment provider captures successfully, HTTP times out.
4. Order receives `PaymentCaptured` after `Cancelled`.
5. `ConfirmOrder` and `CancelOrder` run concurrently.
6. Reservation expires concurrently with `ConfirmReservation`.
7. Message broker redelivers `StockReserved` three times.
8. Newer `PaymentCaptured` version arrives before an older version.
9. Outbox publisher crashes after publish and before mark-sent.
10. Consumer commits local state and crashes before ACK.
11. Refund command sent twice with the same key.
12. Extended broker outage while DB remains healthy.
13. Saga coordinator restarts mid-`COMPENSATING`.
14. Multiple workers pick up the same pending saga.
15. Manual review completes just as a retry job fires.
16. Read model displays stale data while user submits a new command.
17. Payment amount/currency in event mismatches order.
18. Dependency recovers after business deadline expired.
19. Reconciliation job finds provider outcome contradicting local state.
20. Thousands of pending sagas exhausting connections/queues.

### 25.2. Invariants to assert

Do not assert only HTTP 200:
- Available stock never goes negative where disallowed.
- Same reservation never takes release effect twice.
- Same payment intent creates at most one valid charge per policy.
- `CONFIRMED` orders always link to valid Inventory and Payment evidence.
- Terminal orders are never rolled backward by stale events.
- Total refunds never exceed refundable amounts.
- No compensation obligations are lost after a crash.
- Idempotent retries return consistent states.
- Every overdue operation is detectable, monitorable, and actionable.

### 25.3. Integration tests against real datastores

Transaction isolation, unique constraints, and locking behave differently across DB engines. Never rely solely on mocked repositories to conclude concurrent requests are safe.

For Inventory, run two transactions competing for the last seat; verify only one wins per authoritative store. For Order, run concurrent Confirm/Cancel and check versions, statuses, and side effects.

### 25.4. Controlled fault injection

Simulate network partitions, header/body delays, dropped responses after commit, worker crashes, broker pauses, and skewed event arrivals. For Payment, use sandboxes/mock providers—never real financial charges.

A high-value test is "Order timeout after Payment commit":
- Payment recorded `CAPTURED`.
- Order hits timeout and moves to `VERIFYING_PAYMENT`.
- Retry with same key creates no second charge.
- Events or status queries drive Order to the right state.
- If Order already `CANCELLED`, the workflow creates a tracked refund obligation.
- No order is `CONFIRMED` without satisfying preconditions.

### 25.5. Model-based testing

For critical state machines, generate diverse command/event sequences:
- `StockReserved`.
- `PaymentCaptured`.
- `CancelRequested`.
- `ReservationExpired`.
- `Retry`.
- `WorkerCrash`.
- `PaymentStatusUnknown`.

Verify every transition stays valid and hard invariants hold. This uncovers subtle races missed by happy-path suites.

---

## 26. Common misconceptions

**"Intermediate states mean corrupted data."** No. They can be valid, published, and managed states.

**"Eventual consistency allows every invariant to break temporarily."** False. Conditions that must never fail must be enforced at the owner via transactions or proper reservations/rights.

**"Each service having transactions makes the whole saga atomic."** False. Each transaction only covers the resources it manages.

**"Saga rolls everything back on failure."** False. Compensation is a new business operation; not every effect is reversible.

**"Payment timeout means no money was taken."** False. Capture may have succeeded with a lost response.

**"HTTP 202 means completed."** False. It typically means the request was accepted per contract; the outcome follows later.

**"The broker delivers once, so consumers don't need idempotency."** Never assume that. Redelivery and guarantee boundaries vary across platforms.

**"Just accepting the latest event is right."** False. Events can arrive out of order or late after terminal states.

**"Generate a new key on retry to avoid duplicate request ID errors."** On the contrary, that creates duplicate side effects.

**"A boolean `orderPaid` is enough."** Insufficient for `PROCESSING`, `CAPTURED`, `REFUNDED`, `UNKNOWN`, and outstanding obligations.

**"Compensate by deleting records."** False. Audits, sources of truth, and state evidence are mandatory.

**"Just put `@Transactional` on the coordinator method."** It does not create ACID transactions across HTTP and separate DBs.

**"Keeping everything in one long locked transaction is simpler."** It causes blocking, timeouts, and fails with external providers.

**"Any `PENDING` over 10 seconds is a bug."** Not necessarily. Thresholds depend on workflow, SLOs, and risk.

**"Once `Order=CANCELLED`, no obligations remain."** Refunds, releases, or reconciliation may still be needed depending on terminal state semantics.

**"Stale read models can decide stock reservations."** Not if invariants forbid overselling; read from the owner or use valid reservations.

---

## 27. Distributed transaction design process

### Step 1 — List truths that must hold immediately

Write each hard invariant as a measurable/testable statement. Identify the owning service and protecting transaction mechanism.

### Step 2 — List conditions allowed to converge

For example, reporting reflecting `PaymentCaptured` or cancelled orders eventually running `ReleaseReservation`. Define target windows and measurement instead of boundless "eventual."

### Step 3 — Model intermediate states

State names must express what the system genuinely knows: `PENDING_STOCK`, `VERIFYING_PAYMENT`, `REFUND_PENDING`, `REVIEW_REQUIRED`. Avoid `SUCCESS` when only a command was accepted.

### Step 4 — Choose evidence sources

Define where to verify whether a reservation or charge took effect, lookup IDs, and trusted results. Never base hard-invariant decisions on stale caches/projections.

### Step 5 — Design owner-aligned commands

`ReserveStock`/`ReleaseReservation` belong to Inventory; `Charge`/`Refund` to Payment; `Confirm`/`CancelOrder` to Order. Each command needs authorization, idempotency, and transition guards.

### Step 6 — Choose coordination style

Orchestration or choreography based on complexity and visibility requirements. Persist progress durably to resume after crashes.

### Step 7 — Design compensations and limits

For each committed step, if the workflow fails, what can be done? Where undoing is impossible, what is the remediation, who owns it, and in what timeframe?

### Step 8 — Design transport resilience

Outbox/inbox, duplicate handling, ordering, retry policies, DLQs, deadlines, unknown-outcome states, and overload limits.

### Step 9 — Design UX and APIs

Which states users see, whether they can retry, which `operationId` to use, and when support intervenes. Never display unconfirmed outcomes.

### Step 10 — Test and observe

Test races, crashes, duplicates, timeouts before/after commit, compensation failures, and reconciliation. Add metrics for pending age, outstanding obligations, and hard invariants.

---

## 28. Practice exercise: ticket booking with payment and refund

A ticketing platform has:
- **TicketInventory:** Owns available seats and reservations.
- **Checkout:** Owns ticket purchase sessions and order states.
- **Payment:** Owns `paymentAttempt` and `refundOperation`.
- **TicketIssuer:** Issues tickets only after sufficient evidence.
- **Notification:** Sends emails after outcomes.

Assumptions:
- Event has 100 seats; 99 already held/sold.
- Two users simultaneously request the last seat.
- One `ReserveSeat` request succeeds, yet its response is lost.
- Payment gateway captures successfully after Checkout times out.
- Users can click Cancel while Payment is `PROCESSING`.
- Broker can redeliver `PaymentCaptured`.
- Reservations have a 10-minute TTL.
- A `RefundOperation` can take hours for the provider to finalize.
- Read models lag by a few seconds.

### Requirements

1. Write at least four hard invariants and four time-bounded convergence conditions. Name the owning services.
2. Explain why TicketInventory must check and reserve seats atomically instead of Checkout reading availability and subtracting.
3. Build a state machine for Checkout with `PENDING_SEAT`, `PENDING_PAYMENT`, `VERIFYING_PAYMENT`, `CONFIRMED`, `CANCELLING`, `REFUND_PENDING`, `CANCELLED`, and `REVIEW_REQUIRED`.
4. Design the `ReserveSeat` command, `reservationId`, expiration policy, and idempotency key per intent.
5. Explain how to prevent two users from reserving the last seat concurrently.
6. Analyze the race when `ConfirmSeat` and `ExpireSeat` arrive nearly simultaneously.
7. When `ReserveSeat` times out after committing, what must Checkout do before sending another reserve command?
8. When `PaymentCaptured` arrives after `CancelRequested`, how do you guard Order state and create `RefundRequired`?
9. When the broker redelivers `PaymentCaptured` three times, which unique keys/versions must be checked?
10. Explain why refund is compensation rather than a rollback of charge.
11. If the provider fails refunds for 2 hours, what state should users see and what metrics does ops need?
12. Write three integration tests: last-seat contention, timeout after Payment commit, and cancel/confirm race.
13. Design a dashboard tracking pending age, refund obligations, and outbox lag.
14. Propose how to handle a case where TicketIssuer issued tickets before Checkout detected an invalid payment outcome.
15. Write a short ADR choosing Saga vs. TCC/reservation for this scenario.

### Thinking hints

TicketInventory must enforce "never allocate seats past quota" at write time. Checkout may wait on Payment with explicit intermediate states; it must never `CONFIRM` without payment evidence. Payment timeouts require `VERIFYING_PAYMENT` and status queries/idempotency rather than defaulting to `FAILED`.

When Payment captured yet Checkout was cancelled, refund is a new business obligation that may still be pending. While pending, communicate accurately to customers and support instead of immediately marking "refunded." Duplicate or late events must be handled via versions, attempt IDs, and state machines.

---

## 29. ADR template: invariants and intermediate states

~~~text
ADR: Distributed transactions for <business process>

Business goals and risks:
Services and data owners:
Local invariants required immediately:
Workflow-wide conditions allowed to converge:
Conditions that must never break temporarily:
Convergence windows/SLOs and pending limits:

State machine:
  Intermediate states:
  Terminal states:
  Unknown/reconciliation states:
  Forbidden transitions:

Commands and evidence:
  Operation IDs, idempotency keys:
  Authoritative APIs/events:
  Authorization/tenant scope:
  Versioning, ordering, and duplicate handling:

Consistency controls:
  Local transactions/aggregates:
  Unique/conditional updates/locks:
  Reservations/quotas/TTLs:
  TCC/Saga/2PC: chosen approach and trade-offs:

Failure recovery:
  Timeouts before/after commit:
  Retries/backoff/max attempts:
  Outbox/inbox:
  Compensation and reversal limits:
  Manual review and reconciliation:
  Irreversible impacts:

UX:
  Status APIs and user messaging:
  Cancellation policy:
  Support/audit:

Observability:
  Pending age, stuck operations:
  Outbox/DLQ/reconciliation:
  Monetary/risk exposure:
  Alerts and runbooks:

Tests:
  Concurrent updates:
  Network partitions, crashes, duplicates:
  Late events/terminal states:
  Compensation failures:

Owner, decision date, residual risks, and review triggers:
~~~

## 30. Key Takeaways

1. **Intermediate states are a valid part of distributed business modeling** when explicitly defined with completion and recovery paths.
2. **Hard invariants must never break just because eventual consistency is used.** Protect them at the owner via transactions and concurrency control.
3. **Workflow-wide conditions can converge later**, provided bounds, SLOs, states, and reconciliation exist.
4. **Sagas coordinate local transactions** without creating global ACID; compensations may not completely reverse side effects.
5. **Reservations/TCC** hold resources prior to finalization without violating quotas, yet still require expiry, confirm/cancel race, and retry handling.
6. **Timeouts do not mean failure**: funds may be captured or reservations committed; handle unknown outcomes and status queries.
7. **Outbox, idempotency, and event versioning** complement each other to prevent lost events, duplicate effects, and state regressions from late messages.
8. **Order state is not Payment/Inventory state.** Each service asserts only what it owns, and consumers rely on versioned evidence.
9. **Compensations must be tracked to completion**, even when routed to manual review; never erase obligations just to close a saga.
10. **Sound designs prove safety and liveness under network faults, crashes, retries, and concurrency**, while communicating state honestly to users.
